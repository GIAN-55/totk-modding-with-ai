#!/usr/bin/env python3
"""Descubrimiento empírico de offsets del oráculo (M2): UNA sola sesión de
juego ejecuta cuatro experimentos funcionales y diff de memoria.

Experimentos:
  A. baseline en reposo
  B. sprint (stick+B): stamina baja, velocidad != 0, posición cambia
  C. salto (X): velocidad Y spikéa en el aire
  D. mapa (minus): estado de juego cambia; diff de structs de la cadena
     completa busca flags de estado que flippan y vuelven al cerrar

La metodología es la prueba funcional de pos_probe llevada a todo el
struct: lo que cambia coherentemente con una acción física conocida ES
esa magnitud, no una conjetura.

Salida: results/oracle_<hora>/ con snapshots hex y analysis.json + log.
Los resultados validados se hornean luego en oracle.py como constantes.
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
from oracle import Oracle, RecontinuingGuard, diff_floats, diff_u32s, region_floats
from rtroot import require_portable_user

REGION_START = 0x0
REGION_LEN = 0x400   # 1 KB del struct del jugador
HOP_LEN = 0x100      # ventana en cada hop intermedio de la cadena


def main() -> int:
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"oracle_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    log("[disc] lanzando eden (gdbstub+dsu)...")
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    server = DSUServer(port=26760)
    server.start()
    report = {"ok": False}
    guard = None
    try:
        log("[disc] conectando GDB...")
        g = RSP(timeout_conn=40)
        g.cont()
        guard = RecontinuingGuard(g).start()
        log("[disc] guardian activo")

        boot = Bootstrap(out, skip_map=True)
        ok = boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime))
        if not ok:
            log("[disc] FALLO: no se llego a gameplay")
            return 1
        log("[disc] gameplay confirmado; settle 12s")
        time.sleep(12.0)

        oracle = Oracle(g)
        oracle.resolve_textseg()
        base = oracle.walk_player_chain(log=log)
        if not base:
            log("[disc] FALLO: cadena no resolvio")
            return 1
        log(f"[disc] final_base={base:#x}")
        report["final_base"] = hex(base)
        report["hops"] = {k: hex(v) if isinstance(v, int) else v
                          for k, v in oracle.hops.items()}

        def sample_player(tag) -> bytes | None:
            mem = oracle.player_region(REGION_START, REGION_LEN)
            if mem:
                (out / f"player_{tag}.hex").write_bytes(mem)
                pos = oracle.player_position()
                log(f"[disc] sample {tag}: {len(mem)} bytes, pos={pos}")
            else:
                log(f"[disc] sample {tag}: FALLO lectura")
            return mem

        def sample_hops(tag) -> dict:
            """Ventanas en los structs intermedios de la cadena."""
            res = {}
            for name, addr in oracle.hops.items():
                if isinstance(addr, int) and addr >= 0x10000:
                    mem = g.read_mem(addr, HOP_LEN)
                    if mem:
                        res[name] = mem
                        (out / f"hop_{name}_{tag}.hex").write_bytes(mem)
            return res

        # ---- Fase A: baseline reposo ----
        log("[disc] FASE A: baseline reposo")
        s0 = sample_player("s0_reposo")
        hops_s0 = sample_hops("s0")
        if not s0:
            return 1

        # ---- Fase B: sprint ----
        log("[disc] FASE B: sprint 4s (stick adelante + B)")
        server.state.set_stick("lstick", 128, 255)
        server.state.press("b")
        time.sleep(3.5)
        s1 = sample_player("s1_sprint")
        server.state.release("b")
        server.state.set_stick("lstick", 128, 128)
        time.sleep(1.0)
        s2 = sample_player("s2_stop1s")
        time.sleep(6.0)
        s3 = sample_player("s3_regen")

        # ---- Fase C: salto ----
        log("[disc] FASE C: salto")
        server.state.press("x")
        time.sleep(0.35)
        s4 = sample_player("s4_aire")
        server.state.release("x")
        time.sleep(1.2)
        s5 = sample_player("s5_suelo")

        # ---- Fase D: mapa ----
        log("[disc] FASE D: abrir mapa (minus), settle 6s")
        server.state.tap("minus")
        time.sleep(6.0)
        s6 = sample_player("s6_mapa")
        hops_s6 = sample_hops("s6")
        log("[disc] cerrar mapa (b), settle 3s")
        server.state.tap("b")
        time.sleep(3.0)
        s7 = sample_player("s7_vuelta")
        hops_s7 = sample_hops("s7")

        # ---- análisis ----
        log("[disc] ANALISIS")
        analysis = {}

        def fscan(tag, pre, post, min_delta=0.01):
            if pre and post:
                d = diff_floats(pre, post, base_off=REGION_START, min_delta=min_delta)
                analysis[tag] = d
                log(f"[disc] {tag}: {len(d)} floats cambiaron")
                for c in d[:20]:
                    log(f"    +{c['off']:03x}: {c['pre']} -> {c['post']} (d {c['delta']})")
            else:
                log(f"[disc] {tag}: muestras incompletas")

        fscan("sprint_reposoVsSprint", s0, s1, min_delta=0.05)
        fscan("sprint_stopVsRegen", s2, s3, min_delta=0.01)
        fscan("salto_sueloVsAire", s5, s4, min_delta=0.05)
        fscan("mapa_gameplayVsMapa", s5, s6, min_delta=0.005)
        fscan("mapa_mapaVsVuelta", s6, s7, min_delta=0.005)

        # u32 diffs para flags de estado (mapa)
        for tag, pre, post in [("u32_mapa_abrir", s5, s6), ("u32_mapa_cerrar", s6, s7)]:
            if pre and post:
                d = diff_u32s(pre, post, base_off=REGION_START)
                small = [c for c in d if c["pre"] < 0x1000 and c["post"] < 0x1000]
                analysis[tag] = small
                log(f"[disc] {tag}: {len(small)} u32 pequeños cambiaron (de {len(d)})")
                for c in small[:24]:
                    log(f"    +{c['off']:03x}: {c['pre']} -> {c['post']}")

        # diffs en hops (flags de managers)
        for name in hops_s0:
            if name in hops_s6 and name in hops_s7:
                d1 = diff_u32s(hops_s0[name], hops_s6[name], base_off=0)
                d2 = diff_u32s(hops_s6[name], hops_s7[name], base_off=0)
                small1 = [c for c in d1 if c["pre"] < 0x10000 and c["post"] < 0x10000]
                log(f"[disc] hop {name}: abrir-mapa cambió {len(small1)} u32 pequeños")
                for c in small1[:12]:
                    rev = any(x["off"] == c["off"] for x in d2)
                    log(f"    +{c['off']:03x}: {c['pre']} -> {c['post']} {'(revierte al cerrar)' if rev else ''}")
                analysis[f"hop_{name}_mapa"] = small1

        report["analysis"] = analysis
        report["ok"] = True
        log("[disc] COMPLETO")
    except Exception as e:
        import traceback
        traceback.print_exc()
        log(f"[disc] EXCEPCION: {e}")
        report["error"] = str(e)
    finally:
        if guard:
            guard.stop()
        enf.stop()
        server.stop()
        if proc.poll() is None:
            proc.kill()
        (out / "analysis.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
