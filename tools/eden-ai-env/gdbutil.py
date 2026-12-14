#!/usr/bin/env python3
"""Shared GDB stub utilities for the isolated Eden test environment."""
from __future__ import annotations

import queue
import socket
import threading
import time
from pathlib import Path

HOST, PORT = "127.0.0.1", 6543

class RSP:
    def __init__(self, timeout_conn=30):
        t0 = time.time()
        while True:
            try:
                self.s = socket.create_connection((HOST, PORT), timeout=10)
                break
            except OSError:
                if time.time() - t0 > timeout_conn:
                    raise
                time.sleep(0.5)
        self.s.settimeout(None)
        self.buf = b""
        self.lock = threading.Lock()
        self.q = queue.Queue()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        try:
            while True:
                c = self.s.recv(8192)
                if not c:
                    break
                self.buf += c
                while True:
                    # strict framing: discard everything before '$'
                    # (acks '+' and noise). The previous parser swallowed the
                    # ack as part of the packet and corrupted everything.
                    d = self.buf.find(b"$")
                    if d < 0:
                        self.buf = self.buf[-1:] if self.buf.endswith(b"$") else b""
                        break
                    if d > 0:
                        self.buf = self.buf[d:]
                    i = self.buf.find(b"#")
                    if i < 0 or len(self.buf) < i + 3:
                        break
                    pkt = self.buf[1:i]
                    self.buf = self.buf[i + 3:]
                    if pkt[:1].isdigit() and b":" in pkt[:4]:
                        pkt = pkt[pkt.find(b":") + 1:]
                    self.q.put(pkt)
        except OSError:
            pass

    def _send(self, data: bytes):
        cs = sum(data) & 0xFF
        self.s.sendall(b"$" + data + b"#" + f"{cs:02x}".encode())

    def cmd(self, data: bytes, timeout=15):
        with self.lock:
            while not self.q.empty():
                try:
                    self.q.get_nowait()
                except queue.Empty:
                    break
            self._send(data)
            return self.q.get(timeout=timeout)

    def cont(self):
        with self.lock:
            while not self.q.empty():
                try:
                    self.q.get_nowait()
                except queue.Empty:
                    break
            self._send(b"c")

    def read_mem(self, addr, n):
        r = self.cmd(b"m" + f"{addr:x},{n:x}".encode())
        if r.startswith(b"E"):
            return None
        try:
            return bytes.fromhex(r.decode())
        except ValueError:
            return None

    def write_mem(self, addr, data: bytes):
        return self.cmd(b"M" + f"{addr:x},{len(data):x}".encode() + b":" + data.hex().encode())


def patch_gdbstub(runtime: Path, on: bool = True) -> None:
    """Patch use_gdbstub in global and per-game config immediately before launch.

    Eden rewrites qt-config.ini on clean exit, so callers must apply this just
    before launching. The companion default key must be false or Eden ignores the
    explicit value.
    """
    for rel in ("user/config/qt-config.ini",
                "user/config/custom/0100F2C0115B6000.ini"):
        cfg = Path(runtime) / rel
        if not cfg.exists():
            continue
        out = []
        for line in cfg.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("use_gdbstub\\default"):
                out.append("use_gdbstub\\default=false" if on else "use_gdbstub\\default=true")
            elif s.startswith("use_gdbstub") and "\\" not in s:
                out.append("use_gdbstub=true" if on else "use_gdbstub=false")
            else:
                out.append(line)
        cfg.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
