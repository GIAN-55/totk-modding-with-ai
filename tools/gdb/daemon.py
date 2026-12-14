#!/usr/bin/env python3
"""Persistent Eden GDB-stub daemon driven by command files.

Run this script from a scratch directory. It watches ``cmd.txt`` in that
working directory, executes one command per file, and appends responses to
``res.txt``. The socket remains open for the whole session: closing it can
stop the emulator-side stub and freeze the guest.
"""
from __future__ import annotations

import os
import queue
import socket
import threading
import time
from pathlib import Path

HOST = "127.0.0.1"
PORT = 6543
COMMAND_FILE = Path(os.environ.get("GDB_CMD_FILE", Path.cwd() / "cmd.txt"))
RESULT_FILE = Path(os.environ.get("GDB_RES_FILE", Path.cwd() / "res.txt"))


class RSP:
    """Small remote-serial-protocol client with asynchronous packet collection."""

    def __init__(self, host: str = HOST, port: int = PORT) -> None:
        while True:
            try:
                self.sock = socket.create_connection((host, port), timeout=60)
                break
            except OSError:
                time.sleep(1)
        self.sock.settimeout(None)
        self.buffer = b""
        self.lock = threading.Lock()
        self.async_queue: queue.Queue[bytes] = queue.Queue()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self) -> None:
        try:
            while True:
                chunk = self.sock.recv(8192)
                if not chunk:
                    return
                self.buffer += chunk
                while True:
                    end = self.buffer.find(b"#")
                    if end < 0 or len(self.buffer) < end + 3:
                        break
                    packet = self.buffer[1:end]
                    self.buffer = self.buffer[end + 3:]
                    if packet[:1].isdigit() and b":" in packet[:4]:
                        packet = packet[packet.find(b":") + 1:]
                    self.async_queue.put(packet)
        except OSError:
            return

    def _send(self, data: bytes) -> None:
        checksum = sum(data) & 0xFF
        self.sock.sendall(b"$" + data + b"#" + f"{checksum:02x}".encode("ascii"))

    def _drain(self) -> None:
        while True:
            try:
                self.async_queue.get_nowait()
            except queue.Empty:
                return

    def cmd(self, data: bytes, timeout: float = 60) -> bytes:
        with self.lock:
            self._drain()
            self._send(data)
            try:
                self.sock.sendall(b"+")
            except OSError:
                pass
            return self.async_queue.get(timeout=timeout)

    def cont(self) -> None:
        with self.lock:
            self._drain()
            self._send(b"c")

    def wait_stop(self, timeout: float | None = None) -> bytes:
        return self.async_queue.get(timeout=timeout)

    def stop(self) -> bytes:
        self.sock.sendall(b"\x03")
        return self.async_queue.get(timeout=10)

    def read_mem(self, address: int, length: int) -> bytes | None:
        response = self.cmd(b"m" + f"{address:x},{length:x}".encode())
        if response.startswith(b"E"):
            return None
        return bytes.fromhex(response.decode())

    def breakpoint(self, address: int, enabled: bool = True, kind: int = 4) -> bytes:
        operation = "Z1" if enabled else "z1"
        return self.cmd(f"{operation},{address:x},{kind:x}".encode())

    def watchpoint(self, address: int, size: int = 4, enabled: bool = True) -> bytes:
        operation = "Z2" if enabled else "z2"
        return self.cmd(f"{operation},{address:x},{size:x}".encode())


def append_result(text: str) -> None:
    with RESULT_FILE.open("a", encoding="utf-8") as handle:
        handle.write(text)


def execute(rsp: RSP, line: str) -> None:
    parts = line.split()
    op = parts[0]
    if op == "m":
        result = rsp.read_mem(int(parts[1], 16), int(parts[2], 16))
    elif op == "bp":
        result = rsp.breakpoint(int(parts[1], 16))
    elif op == "rbp":
        result = rsp.breakpoint(int(parts[1], 16), enabled=False)
    elif op == "wp":
        result = rsp.watchpoint(int(parts[1], 16), int(parts[2], 16) if len(parts) > 2 else 4)
    elif op == "rwp":
        result = rsp.watchpoint(int(parts[1], 16), int(parts[2], 16) if len(parts) > 2 else 4, enabled=False)
    elif op == "c":
        rsp.cont()
        result = b"ok-continued"
    elif op == "stop":
        result = rsp.stop()
    elif op == "wait":
        result = rsp.wait_stop(timeout=int(parts[1]) if len(parts) > 1 else 300)
    elif op in {"q", "raw"}:
        result = rsp.cmd(parts[1].encode())
    else:
        result = b"unknown"
    rendered = result.hex() if isinstance(result, bytes) else str(result)
    append_result(f"[{op}] {rendered}\n")


def main() -> int:
    rsp = RSP()
    RESULT_FILE.write_text("connected\n", encoding="utf-8")
    rsp.cont()  # let the guest boot
    append_result("continued\n")

    while True:
        time.sleep(0.05)
        if not COMMAND_FILE.exists():
            continue
        try:
            line = COMMAND_FILE.read_text(encoding="utf-8").strip()
            COMMAND_FILE.unlink()
        except OSError:
            continue
        if not line:
            continue
        try:
            execute(rsp, line)
        except Exception as exc:  # keep the daemon alive on malformed commands
            append_result(f"ERR {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
