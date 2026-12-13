#!/usr/bin/env python3
"""Descubrimiento de FLAGS DE ESTADO (M2 iteración 2): metodología de
doble-flip con exclusión de ruido y verdad visual en cada muestra.

Problema de la iteración 1: un diff de una sola transición no separa
flags de estado de timers/contadores, y sin captura visual no hay certeza
de qué estado era real.

Diseño:
  - Dos muestras en el MISMO estado (2 s aparte): todo lo que cambie es
    ruido (timers, contadores de frame) -> conjunto de exclusión.
  - mapa abierto/cerrado DOS veces + pausa una vez: un flag verdadero
    flippa consistentemente en AMBAS transiciones y revierte.
  - Captura PrintWindow en cada muestra: verdad visual del estado real.
  - Regiones: struct jugador (0x400) + hops de la cadena (0x300 c/u) +
    exploración del singleton estático main+0x462e3e8 (de la descompilación
    de calcStaminaRecovery: posible manager global de estado).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import bench_boot
import edenwin
import win32util
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdb_probe import RSP, patch_gdbstub
from input_poc import patch_input_config
from oracle import Oracle, RecontinuingGuard, region_u32s
from rtroot import require_portable_user

PLAYER_LEN = 0x400
HOP_LEN = 0x300
STATIC_OFF = 0x462E3E8   # singleton visto en calcStaminaRecovery


def main() -> int:
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"oracle2_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    log("[d2] lanzando eden...")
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
        ok = boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime))
        if not ok:
            log("[d2] FALLO boot")
            return 1
        log("[d2] gameplay; settle 12s")
        time.sleep(12.0)

        oracle = Oracle(g)
        oracle.resolve_textseg()
        base = oracle.walk_player_chain(log=log)
        if not base:
            log("[d2] cadena no resolvio")
            return 1
        log(f"[d2] final_base={base:#x}")
        hwnd_info = win32util.biggest_window_for_pid(proc.pid)
        hwnd = hwnd_info["hwnd"] if hwnd_info else None

        # regiones a muestrear: nombre -> (addr, len)
        regions = {"player": (base, PLAYER_LEN)}
        for name, addr in oracle.hops.items():
            if isinstance(addr, int) and addr >= 0x10000 and name != "at_30":
                regions[f"hop_{name}"] = (addr, HOP_LEN)
        # singleton estático de la descompilación
        sp = oracle.read_u64(oracle.textseg + STATIC_OFF)
        if sp and sp >= 0x10000:
            regions["static_obj"] = (sp, HOP_LEN)
            inner = oracle.read_u64(sp)
            if inner and inner >= 0x10000:
                regions["static_inner"] = (inner, HOP_LEN)
                inner58 = oracle.read_u64(inner + 0x58)
                if inner58 and inner58 >= 0x10000:
                    regions["static_58"] = (inner58, HOP_LEN)
        log(f"[d2] regiones: {list(regions)}")

        def sample(tag):
            win32util.capture_window_printwindow(hwnd, out / f"cap_{tag}.bmp") if hwnd else None
            snap = {}
            for name, (addr, ln) in regions.items():
                mem = g.read_mem(addr, ln)
                if mem:
                    snap[name] = mem
                    (out / f"{name}_{tag}.hex").write_bytes(mem)
            pos = oracle.player_position()
            vel = oracle.player_velocity()
            log(f"[d2] {tag}: pos={tuple(round(p,1) for p in pos) if pos else None} "
                f"vel={tuple(round(v,2) for v in vel) if vel else None}")
            return snap

        snaps = {}
        # exclusión de ruido: mismo estado dos veces
        snaps["base1"] = sample("base1")
        time.sleep(2.0)
        snaps["base2"] = sample("base2")
        time.sleep(1.0)
        # ciclo mapa dos veces
        server.state.tap("minus"); time.sleep(6.0)
        snaps["map1"] = sample("map1")
        server.state.tap("b"); time.sleep(3.0)
        snaps["game1"] = sample("game1")
        server.state.tap("minus"); time.sleep(6.0)
        snaps["map2"] = sample("map2")
        server.state.tap("b"); time.sleep(3.0)
        snaps["game2"] = sample("game2")
        # pausa (inventario) una vez
        server.state.tap("plus"); time.sleep(4.0)
        snaps["pause1"] = sample("pause1")
        server.state.tap("b"); time.sleep(3.0)
        snaps["game3"] = sample("game3")

        # ---- análisis ----
        log("[d2] ANALISIS")
        analysis = {}
        for name in regions:
            def u(s):
                m = snaps.get(s, {}).get(name)
                return region_u32s(m) if m else None

            noise = set()
            for pair in [("base1", "base2"), ("game1", "game2"), ("game2", "game3")]:
                a, b = u(pair[0]), u(pair[1])
                if a and b:
                    for i, (x, y) in enumerate(zip(a, b)):
                        if x != y:
                            noise.add(i)

            def flip_consistent(before_states, after_states):
                """Offsets que cambian game->map consistentemente en ambos
                ciclos y revierten al cerrar, excluyendo ruido."""
                cand = {}
                a1, m1, gv1, m2 = u("base2"), u("map1"), u("game1"), u("map2")
                if not all([a1, m1, gv1, m2]):
                    return cand
                for i in range(len(a1)):
                    if i in noise:
                        continue
                    # cambio consistente en ambos ciclos de apertura
                    if a1[i] != m1[i] and gv1[i] != m2[i]:
                        # y el valor en mapa es el mismo en ambas aperturas
                        if m1[i] == m2[i]:
                            cand[i] = {"game": a1[i], "map": m1[i],
                                       "game2val": gv1[i]}
                return cand

            fc = flip_consistent(None, None)
            if fc:
                analysis[name] = {f"+{i*4:03x}": v for i, v in fc.items()}
                log(f"[d2] {name}: {len(fc)} flags de mapa consistentes")
                for i, v in list(fc.items())[:16]:
                    log(f"    +{i*4:03x}: game={v['game']} map={v['map']} postclose={v['game2val']}")
            else:
                log(f"[d2] {name}: sin flags de mapa consistentes")

            # pausa: diff game2->pause1 excluyendo ruido y los flags de mapa
            a, p = u("game2"), u("pause1")
            if a and p:
                pc = {}
                for i in range(len(a)):
                    if i in noise or i in fc:
                        continue
                    if a[i] != p[i]:
                        pc[i] = {"game": a[i], "pause": p[i]}
                if pc:
                    analysis[f"{name}_pausa"] = {f"+{i*4:03x}": v for i, v in pc.items()}
                    log(f"[d2] {name}: {len(pc)} candidatos de pausa (un solo ciclo, debil)")
                    for i, v in list(pc.items())[:10]:
                        log(f"    +{i*4:03x}: game={v['game']} pause={v['pause']}")

        report["analysis"] = analysis
        report["ok"] = bool(analysis)
        log("[d2] COMPLETO")
    except Exception as e:
        import traceback
        traceback.print_exc()
        log(f"[d2] EXCEPCION: {e}")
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
