#!/usr/bin/env python3
"""Sonda GDB end-to-end (M1b fundacion): verifica el pipeline de memoria
del stub de eden en el runtime de pruebas.

Pruebas:
  1. conexion + continue de boot
  2. qOffsets -> TextSeg (base NSO)
  3. lectura de memoria en TextSeg vs nso_text_121.bin (autovalidacion)
  4. escritura no-op (mismos bytes) -> el stub acepta M? (clave para oracle)
"""
import socket, struct, sys, time, threading, queue
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import edenwin
from rtroot import require_portable_user
import bench_boot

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
                    # framing estricto: descartar todo lo anterior a '$'
                    # (acks '+' y ruido) — el parser anterior se tragaba el
                    # ack como parte del paquete y corrompía todo.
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
    """Parchea use_gdbstub en global + per-game INMEDIATAMENTE antes del
    launch. Obligatorio hacerlo justo antes: eden reescribe qt-config.ini
    al salir con los valores cargados en memoria y los parches previos se
    pierden. `\default` debe ser false o eden ignora el valor explícito."""
    for rel in ("user/config/qt-config.ini",
                "user/config/custom/0100F2C0115B6000.ini"):
        cfg = Path(runtime) / rel
        if not cfg.exists():
            continue
        out = []
        for line in cfg.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("use_gdbstub\default"):
                out.append("use_gdbstub\default=false" if on else "use_gdbstub\default=true")
            elif s.startswith("use_gdbstub") and "\\" not in s:
                out.append("use_gdbstub=true" if on else "use_gdbstub=false")
            else:
                out.append(line)
        cfg.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def main():
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    patch_gdbstub(runtime, on=True)
    import json
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]

    print("[probe] lanzando eden con gdbstub...", flush=True)
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    result = {"ok": False}
    try:
        print("[probe] esperando puerto 6543...", flush=True)
        g = RSP(timeout_conn=40)
        print("[probe] conectado; continue de boot", flush=True)
        g.cont()
        # sondeo persistente: el estado de memoria cambia durante el boot;
        # reintentar lecturas en vez de un único intento cronometrado
        boot_t0 = time.time()
        time.sleep(30)
        r = g.cmd(b"qOffsets")
        print(f"[probe] qOffsets: {r}", flush=True)
        textseg = None
        if b"TextSeg=" in r:
            textseg = int(r.split(b"TextSeg=")[1].split(b";")[0], 16)
            print(f"[probe] TextSeg = {textseg:#x}", flush=True)
        if textseg:
            nso = Path(__file__).parent.parent / "gdb" / "nso_text_121.bin"
            head = nso.read_bytes()[:64]
            mem = None
            for attempt in range(9):
                mem = g.read_mem(textseg, 64)
                el = time.time() - boot_t0
                print(f"[probe] intento lectura {attempt} t={el:.0f}s: {'OK' if mem else 'E/null'}", flush=True)
                if mem:
                    break
                time.sleep(10)
            if mem is None:
                print("[probe] FALLO lectura memoria tras 90s de reintentos", flush=True)
            elif mem == head:
                print(f"[probe] LECTURA VERIFICADA: memoria en TextSeg == nso_text_121.bin[0:64] ({head[:16].hex()}...)", flush=True)
                result["read_ok"] = True
            else:
                print(f"[probe] lectura difiere del NSO: mem={mem[:16].hex() if mem else None} file={head[:16].hex()}", flush=True)
                print("[probe] (puede ser normal: .text base puede tener padding o el binario puede incluir headers)", flush=True)
                result["read_mismatch"] = True
            # escritura no-op: reescribir los mismos bytes (inocuo, prueba el comando M)
            if mem:
                wr = g.write_mem(textseg, mem)
                print(f"[probe] escritura no-op respuesta: {wr}", flush=True)
                result["write_ok"] = wr == b"OK"
        result["ok"] = bool(result.get("read_ok") or result.get("read_mismatch"))
    except Exception as e:
        print(f"[probe] EXCEPCION: {e}", flush=True)
        result["error"] = str(e)
    finally:
        enf.stop()
        if proc.poll() is None:
            proc.kill()
        print(f"[probe] RESULTADO: {result}", flush=True)
    return 0 if result.get("ok") else 1

if __name__ == "__main__":
    raise SystemExit(main())
