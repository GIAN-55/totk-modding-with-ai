#!/usr/bin/env python3
"""Servidor DSU/cemuhook UDP en Python puro (stdlib) para input de Eden.

Eden actúa como cliente cemuhook (ver udp_client.cpp de Eden): registra pads
contra un servidor UDP y recibe PadData. Este servidor responde los tres tipos
de mensaje y streamea el estado del pad 0 a ~100 Hz. El estado se controla
desde Python (press/release/tap/sticks) — input Switch completo sin AutoHotkey,
sin foco de ventana y sin modificar Eden.

Protocolo (little-endian), header de 20 bytes:
  magic u32 | protocol_version u16 | payload_length u16 | crc32 u32 | id u32 | type u32
payload_length incluye 4 bytes del type. crc32 (zlib) se calcula sobre el
mensaje completo con el campo crc en cero.

Bits de digital_button (u16): 0 Share/Minus, 1 L3, 2 R3, 3 Options/Plus,
4 Up, 5 Right, 6 Down, 7 Left, 8 L2/ZL, 9 R2/ZR, 10 L1/L, 11 R1/R,
12 Triangle/X, 13 Circle/A, 14 Cross/B, 15 Square/Y.
"""
from __future__ import annotations

import socket
import struct
import threading
import time
import zlib

CLIENT_MAGIC = 0x43555344  # 'DSUC' LE
SERVER_MAGIC = 0x53555344  # 'DSUS' LE
PROTOCOL_VERSION = 1001

TYPE_VERSION = 0x00100000
TYPE_PORTINFO = 0x00100001
TYPE_PADDATA = 0x00100002

# Bits del protocolo DSU (índices de bit, no máscaras enum de Eden).
BIT = {
    "minus": 0, "lstick": 1, "rstick": 2, "plus": 3,
    "dup": 4, "dright": 5, "ddown": 6, "dleft": 7,
    "zl": 8, "zr": 9, "l": 10, "r": 11,
    "x": 12, "a": 13, "b": 14, "y": 15,
}


def _header(msg_type: int, payload: bytes, sender_id: int) -> bytes:
    """Header con crc calculado sobre header+payload con crc=0."""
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
    """Estado thread-safe del pad. Botones por nombre, sticks 0-255 (127 centro)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buttons = 0
        self._home = 0
        self._screenshot = 0  # byte touch_hard_press del protocolo — Eden lo mapea
                              # a NativeButton::Screenshot (udp_client.cpp:421 aprox.)
        self._sticks = {"lx": 127, "ly": 127, "rx": 127, "ry": 127}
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
        # tolerante: "l", "lstick", "left" -> stick izquierdo; resto -> derecho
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
    # Botones analógicos: presión 255 si el botón digital está activo (R2/L2 importan para ZR/ZL).
    analog = []
    analog_bit_order = [7, 6, 5, 4, 15, 14, 13, 12, 11, 10]  # dleft,ddown,dright,dup,square(y),cross(b),circle(a),triangle(x),r1,l1
    for bit in analog_bit_order:
        analog.append(255 if buttons & (1 << bit) else 0)
    analog.append(255 if buttons & (1 << 9) else 0)   # trigger r2
    analog.append(255 if buttons & (1 << 8) else 0)   # trigger l2
    payload += bytes(analog)
    # touch 1 y touch 2: inactivos por defecto
    is_active, touch_id, tx, ty = touch
    payload += struct.pack("<BBHH", is_active, touch_id, tx, ty)
    payload += struct.pack("<BBHH", 0, 0, 0, 0)
    payload += struct.pack("<Q", int(time.time() * 1_000_000))
    # acelerómetro en reposo apuntando -Z? valores neutros; giroscopio en cero
    payload += struct.pack("<fff", 0.0, 0.0, 0.0)
    payload += struct.pack("<fff", 0.0, 0.0, 0.0)
    return _header(TYPE_PADDATA, payload, sender_id) + payload


class DSUServer:
    """Servidor UDP que streamea PadData a los clientes registrados (Eden)."""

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
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self.host, self.port))
        self._sock.settimeout(0.002)  # 2 ms — el loop itera rápido y el streaming va a rate_hz real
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
            # recv no-bloqueante: el timeout corto manda — el streaming no puede
            # quedar rate-limited por los 50 ms del recv (bug medido: ~18 pkt/s
            # en vez de 100, los taps de 90 ms casi no generan paquetes).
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
                        # piden info de hasta 4 puertos; reportamos el pad 0 conectado
                        self._sock.sendto(build_portinfo(0), addr)
                    elif hdr["type"] == TYPE_PADDATA:
                        self._clients[addr] = time.perf_counter()
                        self.stats["clients_seen"] = len(self._clients)

            now = time.perf_counter()
            if now >= next_send:
                # catch-up: si nos atrasamos, saltar al siguiente slot en vez
                # de acumular deuda de paquetes
                next_send = now + interval
                # expirar clientes sin registro en ~5s (spec DSU)
                for addr in list(self._clients):
                    if now - self._clients[addr] > 5.0:
                        del self._clients[addr]
                for addr in self._clients:
                    self._counter = (self._counter + 1) & 0xFFFFFFFF
                    try:
                        self._sock.sendto(build_paddata(self.state, self._counter), addr)
                        self.stats["tx_paddata"] += 1
                    except OSError:
                        pass


if __name__ == "__main__":
    # Demo manual: servidor + taps de A cada 2s. Ctrl+C para salir.
    server = DSUServer()
    server.start()
    print(f"DSU server en {server.host}:{server.port} — Ctrl+C para salir")
    try:
        while True:
            time.sleep(2)
            server.state.tap("a")
            print("tap A", server.stats)
    except KeyboardInterrupt:
        server.stop()
