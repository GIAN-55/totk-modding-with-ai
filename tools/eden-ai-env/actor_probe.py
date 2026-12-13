#!/usr/bin/env python3
"""Exploración del ActorMgr (investigación M2/M3): layout del singleton de
actores, contadores candidatos y la lista ligada de createInstance (+0x920).

No es validación funcional completa (eso requiere escenarios de M3); es
el mapa inicial de la estructura para el futuro assert de actores vivos.
Todas las lecturas con reintentos vía oracle.read.
"""
from __future__ import annotations

import json
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import bench_boot
import edenwin
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdb_probe import RSP, patch_gdbstub
from input_poc import patch_input_config
from oracle import Oracle, RecontinuingGuard, region_u32s
from rtroot import require_portable_user

ACTORMGR_STATIC = 0x4722920


def main() -> int:
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"actor_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    log("[act] lanzando eden...")
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    server = DSUServer(port=26760)
    server.start()
    report = {"ok": False}
    guard = None
    try:
        g = RSP(timeout_conn=40)
        g.cont()
        guard = RecontinuingGuard(g).start()
        boot = Bootstrap(out, skip_map=True)
        if not boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime)):
            log("[act] FALLO boot")
            return 1
        log("[act] gameplay; settle 12s")
        time.sleep(12.0)
        oracle = Oracle(g)
        oracle.resolve_textseg()
        if not oracle.walk_player_chain(log=log):
            return 1

        amgr = oracle.read_u64(oracle.textseg + ACTORMGR_STATIC)
        log(f"[act] ActorMgr sInstance -> {hex(amgr) if amgr else None}")
        if not amgr or amgr < 0x10000:
            return 1
        report["instance"] = hex(amgr)

        # lectura chunked: un read grande falla entero si CUALQUIER byte
        # cae fuera del objeto (el objeto puede ser menor que la ventana).
        def read_chunked(addr, total, chunk=0x40):
            buf = b""
            for off in range(0, total, chunk):
                part = oracle.read(addr + off, chunk, retries=3)
                if part is None or len(part) < chunk:
                    log(f"[act] chunk fallo en +{off:x}: objeto legible hasta ahi")
                    break
                buf += part
            return buf

        mem = read_chunked(amgr, 0x400)
        if len(mem) < 0x40:
            log("[act] FALLO lectura region mgr (ni el primer chunk)")
            return 1
        log(f"[act] region legible: {len(mem):#x} bytes")
        (out / "actormgr.hex").write_bytes(mem)
        words = region_u32s(mem)
        small = [(hex(i * 4), w) for i, w in enumerate(words) if 2 < w < 4000]
        log(f"[act] ints pequeños (posibles counts): {small[:24]}")
        report["small_ints"] = small
        ptrs = []
        for i in range(0, len(mem) - 8, 8):
            v = struct.unpack("<Q", mem[i:i + 8])[0]
            if 0x100000000 < v < 0x30000000000:
                ptrs.append((hex(i), hex(v)))
        log(f"[act] punteros heap: {len(ptrs)}; primeros: {ptrs[:10]}")
        report["heap_ptrs"] = ptrs[:30]

        # lista ligada de createInstance: this+0x920 es cabeza, nodos +0x918
        head = oracle.read_u64(amgr + 0x920)
        log(f"[act] mgr+0x920 = {hex(head) if head else None}")
        report["list_head"] = hex(head) if head else None
        nodes = []
        cur = head
        for depth in range(6):
            if not cur or cur < 0x10000:
                break
            hdr = oracle.read(cur, 0x40)
            if not hdr:
                log(f"[act] nodo {depth}: lectura fallo en {cur:#x}")
                break
            vals = struct.unpack("<8Q", hdr[:64])
            nodes.append({"addr": hex(cur),
                          "qwords": [hex(v) for v in vals[:6]]})
            log(f"[act] nodo {depth} @{cur:#x}: {[hex(v) for v in vals[:4]]}")
            # heurística: el link al siguiente suele estar en los primeros qwords
            nxt = None
            for v in vals[:6]:
                if 0x100000000 < v < 0x30000000000 and v != cur:
                    nxt = v
                    break
            if nxt is None or any(n["addr"] == hex(nxt) for n in nodes):
                break
            cur = nxt
            # nodo vinculado según createInstance está en +0x918 del objeto:
            # el objeto actor real estaría en cur - 0x918 si cur es el link
        report["list_nodes"] = nodes
        log(f"[act] nodos atravesados: {len(nodes)}")

        # segunda lectura 5s después: counts estables vs timers
        time.sleep(5.0)
        mem2 = read_chunked(amgr, len(mem))
        if mem2 and len(mem2) >= len(mem):
            w2 = region_u32s(mem2)
            stable = [(hex(i * 4), a) for i, (a, b) in enumerate(zip(words, w2))
                      if a == b and 2 < a < 4000]
            log(f"[act] ints estables en 5s (counts reales candidatos): {stable[:16]}")
            report["stable_counts"] = stable[:20]

        report["ok"] = True
        log("[act] COMPLETO")
    except Exception as e:
        import traceback
        traceback.print_exc()
        report["error"] = str(e)
    finally:
        if guard:
            guard.stop()
        enf.stop()
        server.stop()
        if proc.poll() is None:
            proc.kill()
        (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
