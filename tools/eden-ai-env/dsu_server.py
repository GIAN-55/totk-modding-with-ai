#!/usr/bin/env python3
"""Pure-Python (stdlib) DSU/cemuhook UDP server for Eden input.

Eden acts as a cemuhook client (see Eden udp_client.cpp): it registers pads
with a UDP server and receives PadData. This server answers the three
message types and streams pad 0 state at about 100 Hz. State is controlled
from Python (press/release/tap/sticks), giving complete Switch input without
AutoHotkey, without window focus and without modifying Eden.

Protocol (little-endian), 20-byte header:
  magic u32 | protocol_version u16 | payload_length u16 | crc32 u32 | id u32 | type u32
payload_length includes the 4-byte type. crc32 (zlib) is calculated over the
complete message with the crc field set to zero.

digital_button bits (u16): 0 Share/Minus, 1 L3, 2 R3, 3 Options/Plus,
4 Up, 5 Right, 6 Down, 7 Left, 8 L2/ZL, 9 R2/ZR, 10 L1/L, 11 R1/R,
12 Triangle/X, 13 Circle/A, 14 Cross/B, 15 Square/Y.
"""
from __future__ import annotations

import socket
import struct
import subprocess
import threading
import time
import zlib


def _find_pid_on_udp_port(port: int) -> int | None:
    """PID owning a UDP port on Windows via netstat. None if free."""
    try:
        out = subprocess.run(
            ["netstat", "-ano", "-p", "udp"],
            capture_output=True, text=True, timeout=10,
        ).stdout
    except Exception:
        return None
    for line in out.splitlines():
        parts = line.split()
        # UDP    127.0.0.1:26760    *:*    12345
        if len(parts) >= 4 and parts[0].upper() == "UDP":
            local = parts[1]
            if local.rsplit(":", 1)[-1] == str(port):
                try:
                    return int(parts[-1])
                except ValueError:
                    pass
    return None


def _pid_is_python(pid: int) -> bool:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=10,
        ).stdout.lower()
        return "python" in out
    except Exception:
        return False


def ensure_dsu_port_free(port: int = 26760, host: str = "127.0.0.1",
                         log=print) -> None:
    """Anti-zombie guard: the DSU port must be free before binding.

    Lesson learned 2026-12-13: a zombie harness that survived its session
    retained port 26760 for hours. UDP on Windows with SO_REUSEADDR allows
    duplicate binds, so the new server appeared to bind correctly while Eden
    packets were split between both processes and input was lost in the
    zombie. About 2 hours of session were lost sending input to a dead
    server.

    If the port is occupied by Python (almost certainly a zombie harness
    from this repo), kill it and log. If another process owns it, raise an
    error with instructions instead of failing silently mid-session.
    """
    pid = _find_pid_on_udp_port(port)
    if pid is None:
        return
    if _pid_is_python(pid):
        log(f"[dsu-guard] port {port} owned by zombie python pid={pid}; killing")
        subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                       capture_output=True, timeout=10)
        time.sleep(0.5)
        pid2 = _find_pid_on_udp_port(port)
        if pid2 is None:
            return
        raise RuntimeError(
            f"[dsu-guard] port {port} still occupied after killing pid={pid}"
        )
    raise RuntimeError(
        f"[dsu-guard] UDP port {port} is owned by pid={pid} (not Python). "
        f"Close that process or change the harness port."
    )

CLIENT_MAGIC = 0x43555344  # 'DSUC' LE
SERVER_MAGIC = 0x53555344  # 'DSUS' LE
PROTOCOL_VERSION = 1001

TYPE_VERSION = 0x00100000
TYPE_PORTINFO = 0x00100001
TYPE_PADDATA = 0x00100002

# DSU protocol bits (bit indices, not Eden enum masks).
BIT = {
    "minus": 0, "lstick": 1, "rstick": 2, "plus": 3,
    "dup": 4, "dright": 5, "ddown": 6, "dleft": 7,
    "zl": 8, "zr": 9, "l": 10, "r": 11,
    "x": 12, "a": 13, "b": 14, "y": 15,
}


def _header(msg_type: int, payload: bytes, sender_id: int) -> bytes:
    """Header with crc calculated over header+payload with crc=0."""
    payload_length = len(payload) + 4
    partial = struct.pack("<IHHI", SERVER_MAGIC, PROTOCOL_VERSION, payload_length, 0)
    partial += struct.pack("<II", sender_id, msg_type)
    crc = zlib.crc32(partial + payload) & 0xFFFFFFFF
    return struct.pack("<IHHI", SERVER_MAGIC, PROTOCOL_VERSION, payload_length, crc) + struct.pack("<II", sender_id, msg_type)


def build_version(sender_id: int = 0) -> bytes:
    payload = struct.pack("<H", PROTOCOL_VERSION)
    return _header(TYPE_VERSION, payload, sender_id) + payload


def build_portinfo(pad_id: int = 0, sender_id: int = 0) -> bytes:
    # id, state(2=connected), model(2=full gyro), conn(1=usb), mac[6], battery(5=full), active
    mac = bytes([0x02, 0x00, 0x00, 0x00, 0x00, pad_id])
    payload = struct.pack("<BBBB", pad_id, 2, 2, 1) + mac + struct.pack("<BB", 5, 1)
    return _header(TYPE_PORTINFO, payload, sender_id) + payload


class PadState:
    """Thread-safe pad state. Named buttons, sticks 0-255 (128 center)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buttons = 0
        self._home = 0
        self._screenshot = 0  # protocol touch_hard_press byte; Eden maps it to
                              # NativeButton::Screenshot (around udp_client.cpp:421)
        self._sticks = {"lx": 128, "ly": 128, "rx": 128, "ry": 128}
        self._touch = (0, 0, 0, 0)  # is_active, id, x, y  (solo touch 1)

    def press(self, name: str) -> None:
        with self._lock:
            if name == "home":
                self._home = 1
            elif name == "screenshot":
                self._screenshot = 1
            else:
                self._buttons |= 1 << BIT[name]

    def release(self, name: str) -> None:
        with self._lock:
            if name == "home":
                self._home = 0
            elif name == "screenshot":
                self._screenshot = 0
            else:
                self._buttons &= ~(1 << BIT[name])

    def tap(self, name: str, hold_s: float = 0.08) -> None:
        self.press(name)
        time.sleep(hold_s)
        self.release(name)

    def set_stick(self, which: str, x: int, y: int) -> None:
        # tolerant: "l", "lstick", "left" -> left stick; anything else -> right
        left = which in ("l", "lstick", "left")
        with self._lock:
            self._sticks["lx" if left else "rx"] = max(0, min(255, x))
            self._sticks["ly" if left else "ry"] = max(0, min(255, y))

    def snapshot(self) -> tuple:
        with self._lock:
            return self._buttons, self._home, self._screenshot, dict(self._sticks), self._touch


def build_paddata(state: PadState, counter: int, pad_id: int = 0, sender_id: int = 0) -> bytes:
    buttons, home, screenshot, sticks, touch = state.snapshot()
    mac = bytes([0x02, 0x00, 0x00, 0x00, 0x00, pad_id])
    info = struct.pack("<BBBB", pad_id, 2, 2, 1) + mac + struct.pack("<BB", 5, 1)
    payload = info
    payload += struct.pack("<I", counter & 0xFFFFFFFF)
    payload += struct.pack("<H", buttons & 0xFFFF)
    payload += struct.pack("<BB", home, screenshot)
    payload += struct.pack("<BBBB", sticks["lx"], sticks["ly"], sticks["rx"], sticks["ry"])
    # Analog buttons: pressure 255 when the digital button is active (R2/L2 matter for ZR/ZL).
    analog = []
    analog_bit_order = [7, 6, 5, 4, 15, 14, 13, 12, 11, 10]  # dleft,ddown,dright,dup,square(y),cross(b),circle(a),triangle(x),r1,l1
    for bit in analog_bit_order:
        analog.append(255 if buttons & (1 << bit) else 0)
    analog.append(255 if buttons & (1 << 9) else 0)   # trigger r2
    analog.append(255 if buttons & (1 << 8) else 0)   # trigger l2
    payload += bytes(analog)
    # touch 1 and touch 2: inactive by default
    is_active, touch_id, tx, ty = touch
    payload += struct.pack("<BBHH", is_active, touch_id, tx, ty)
    payload += struct.pack("<BBHH", 0, 0, 0, 0)
    payload += struct.pack("<Q", int(time.time() * 1_000_000))
    # resting accelerometer pointing -Z? neutral values; gyroscope zeroed
    payload += struct.pack("<fff", 0.0, 0.0, 0.0)
    payload += struct.pack("<fff", 0.0, 0.0, 0.0)
    return _header(TYPE_PADDATA, payload, sender_id) + payload


class DSUServer:
    """UDP server streaming PadData to registered clients (Eden)."""

    def __init__(self, host: str = "127.0.0.1", port: int = 26760, rate_hz: float = 100.0) -> None:
        self.host = host
        self.port = port
        self.rate_hz = rate_hz
        self.state = PadState()
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._clients: dict[tuple, float] = {}
        self._counter = 0
        self.stats = {"rx_requests": 0, "tx_paddata": 0, "clients_seen": 0}

    def start(self) -> None:
        ensure_dsu_port_free(self.port, self.host)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # No SO_REUSEADDR on purpose: on Windows UDP that flag ALLOWS duplicate
        # binds on the same port, exactly how a zombie silently stole input.
        # Exclusive bind = fail-fast.
        self._sock.bind((self.host, self.port))
        self._sock.settimeout(0.002)  # 2 ms: the loop iterates quickly and streaming keeps real rate_hz
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="dsu-server", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        if self._sock:
            self._sock.close()

    def _parse_header(self, data: bytes):
        if len(data) < 20:
            return None
        magic, version, length, crc, sender_id, msg_type = struct.unpack("<IHHI II".replace(" ", ""), data[:20])
        if magic != CLIENT_MAGIC:
            return None
        return {"type": msg_type, "id": sender_id, "length": length}

    def _loop(self) -> None:
        assert self._sock is not None
        interval = 1.0 / self.rate_hz
        next_send = time.perf_counter()
        while not self._stop.is_set():
            # non-blocking recv: the short timeout is authoritative; streaming must
            # not be rate-limited by a 50 ms recv (measured bug: about 18 pkt/s
            # instead of 100, and 90 ms taps generated almost no packets).
            for _ in range(4):
                try:
                    data, addr = self._sock.recvfrom(1500)
                except socket.timeout:
                    break
                except OSError:
                    return
                hdr = self._parse_header(data)
                if hdr:
                    self.stats["rx_requests"] += 1
                    if hdr["type"] == TYPE_VERSION:
                        self._sock.sendto(build_version(), addr)
                    elif hdr["type"] == TYPE_PORTINFO:
                        # clients request info for up to 4 ports; report pad 0 connected
                        self._sock.sendto(build_portinfo(0), addr)
                    elif hdr["type"] == TYPE_PADDATA:
                        is_new = addr not in self._clients
                        self._clients[addr] = time.perf_counter()
                        self.stats["clients_seen"] = len(self._clients)
                        self.stats["last_paddata_rx"] = time.time()
                        if is_new:
                            self.stats["registrations"] = self.stats.get("registrations", 0) + 1

            now = time.perf_counter()
            if now >= next_send:
                # catch-up: if we fall behind, jump to the next slot instead of
                # accumulating packet debt
                next_send = now + interval
                # no client expiration (2026-12-14) - UNVALIDATED CHANGE:
                # the DSU spec's roughly 5-second expiration was removed on
                # suspicion that it expired the Eden client and killed input
                # during gameplay. THAT HYPOTHESIS WAS REFUTED by the stats:
                # Eden resubscribes every 1-2 seconds, so the expiration could
                # never trigger. The real cause of input death remains UNKNOWN
                # (open suspicion: game-logic stall, never verified with a
                # liveness oracle). This change remains because it is harmless
                # on localhost (single client), but it is NOT a proven fix.
                for addr in self._clients:
                    self._counter = (self._counter + 1) & 0xFFFFFFFF
                    try:
                        self._sock.sendto(build_paddata(self.state, self._counter), addr)
                        self.stats["tx_paddata"] += 1
                    except OSError:
                        pass


if __name__ == "__main__":
    # Manual demo: server plus A taps every 2 seconds. Ctrl+C to exit.
    server = DSUServer()
    server.start()
    print(f"DSU server on {server.host}:{server.port} - Ctrl+C to exit")
    try:
        while True:
            time.sleep(2)
            server.state.tap("a")
            print("tap A", server.stats)
    except KeyboardInterrupt:
        server.stop()
