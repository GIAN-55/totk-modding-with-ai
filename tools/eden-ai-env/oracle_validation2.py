#!/usr/bin/env python3
"""Validación integral FINAL del oráculo M2 (v2: todos los canales): UNA sesión ejercita cada assert de
la biblioteca y produce una tabla PASS/FAIL con evidencia.

Estructura del oráculo (híbrida de tres canales):
  - memoria: posición, velocidad, movimiento, airborne (struct de físicas)
  - visual: loading/mapa/pausa/gameplay (bandas de brillo+motion de M1/M2)
  - estado derivado: posición congelada como señal de pausa del mundo

Bonus de investigación (misma sesión, sin costo extra de boot):
  - exploración del ActorMgr singleton (main+0x4722920): layout inicial
    para el assert de actores vivos (M3).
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
import win32util
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdb_probe import RSP, patch_gdbstub
from input_poc import patch_input_config
from oracle import (Oracle, RecontinuingGuard, VisualOracle, region_u32s,
                    ActorWalk, resolve_player_component, read_stamina)
import save_oracle
from rtroot import require_portable_user

ACTORMGR_STATIC = 0x4722920


def main() -> int:
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"oraval_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    results = []

    def log(msg):
        print(msg, flush=True)
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    def check(name, cond, evidence=""):
        results.append({"assert": name, "pass": bool(cond), "evidence": str(evidence)})
        log(f"  [{'PASS' if cond else 'FAIL'}] {name}: {evidence}")

    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    log("[val] lanzando eden...")
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    server = DSUServer(port=26760)
    server.start()
    guard = None
    try:
        g = RSP(timeout_conn=40)
        g.cont()
        guard = RecontinuingGuard(g).start()
        boot = Bootstrap(out, skip_map=True)
        ok = boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime))
        if not ok:
            log("[val] FALLO boot")
            return 1
        log("[val] gameplay; settle 12s")
        time.sleep(12.0)

        oracle = Oracle(g)
        oracle.resolve_textseg()
        base = oracle.walk_player_chain(log=log)
        if not base:
            log("[val] cadena no resolvio")
            return 1
        hwnd_info = win32util.biggest_window_for_pid(proc.pid)
        vor = VisualOracle(hwnd_info["hwnd"], out / "visual") if hwnd_info else None

        log("[val] == canal memoria: reposo ==")
        pos = oracle.player_position()
        vel = oracle.player_velocity()
        check("position_readable", pos is not None, pos)
        spawn_ok = pos and abs(pos[0] + 292) < 30 and abs(pos[2] + 136) < 30
        check("position_spawn_plausible", spawn_ok,
              f"pos={tuple(round(p, 1) for p in pos)}" if pos else "sin pos")
        check("velocity_zero_at_rest", vel and all(abs(v) < 0.5 for v in vel),
              tuple(round(v, 2) for v in vel) if vel else None)
        check("is_moving_false_at_rest", oracle.is_moving(0.5) is False)

        log("[val] == canal memoria: sprint ==")
        server.state.set_stick("lstick", 128, 255)
        time.sleep(2.0)
        vel2 = oracle.player_velocity()
        sp = oracle.speed()
        check("velocity_nonzero_when_sprinting", sp is not None and sp > 3.0,
              f"speed={round(sp, 2) if sp else None}")
        moving = oracle.is_moving(0.6)
        server.state.set_stick("lstick", 128, 128)
        check("is_moving_true_when_sprinting", moving is True)
        pos2 = oracle.player_position()
        disp = sum((a - b) ** 2 for a, b in zip(pos, pos2)) ** 0.5 if pos and pos2 else 0
        check("position_displaced_after_sprint", disp > 3.0, f"displacement={round(disp, 1)}m")

        log("[val] == canal visual: gameplay ==")
        if vor:
            st = vor.state()
            check("visual_state_gameplay", st == "gameplay", st)

        log("[val] == híbrido: mapa ==")
        time.sleep(1.5)
        server.state.tap("minus")
        time.sleep(6.0)
        if vor:
            st_map = vor.state()
            bright = vor.brightness(vor.capture("mapchk"))
            check("visual_state_map", st_map == "map", f"{st_map} brightness={bright}")
        pos_m1 = oracle.player_position()
        time.sleep(0.8)
        pos_m2 = oracle.player_position()
        frozen = pos_m1 == pos_m2 and pos_m1 is not None
        check("position_frozen_in_map", frozen, f"{pos_m1} vs {pos_m2}")
        server.state.tap("b")
        time.sleep(3.0)
        if vor:
            st_back = vor.state()
            check("visual_back_to_gameplay", st_back == "gameplay", st_back)

        log("[val] == híbrido: pausa (inventario) ==")
        server.state.tap("plus")
        time.sleep(4.0)
        if vor:
            cap = vor.capture("pausechk")
            bright = vor.brightness(cap)
            check("visual_pause_brightness_band", 70 < bright < 100,
                  f"brightness={bright} (calibración: pausa~81, mapa~54, gameplay~128)")
        server.state.tap("b")
        time.sleep(2.5)

        log("[val] == canal memoria: walk de actores ==")
        walk = ActorWalk(oracle)
        if walk.resolve(log=log):
            check("actor_walk_resuelve", True, f"{len(walk.actors)} residentes")
            check("player_actor_presente", walk.player_actor is not None,
                  hex(walk.player_actor) if walk.player_actor else "ausente")
            cons = walk.positions_consistent()
            check("posicion_canales_consistentes", cons is True,
                  f"cross-check actor vs físicas: {cons}")
        else:
            check("actor_walk_resuelve", False, "no resolvió")
            walk.player_actor = None

        log("[val] == canal memoria: stamina (funcional) ==")
        pc = None
        if walk.player_actor:
            pc = resolve_player_component(oracle, walk.player_actor, log=log)
        check("playercomponent_resuelto", pc is not None,
              hex(pc) if pc else "backptr no validó")
        if pc:
            s1 = read_stamina(oracle, pc)
            server.state.press("y")
            time.sleep(3.5)
            s2 = read_stamina(oracle, pc)
            server.state.release("y")
            ok_s = s1 is not None and s2 is not None and s2 < s1 - 30
            check("stamina_drena_con_carga", ok_s, f"{s1} -> {s2}")
            check("stamina_max_plausible", s1 is not None and s1 > 900,
                  f"reposo={s1} (save MaxStamina=3000)")
            time.sleep(4.0)

        log("[val] == canal memoria: vida ==")
        q = None
        if walk.player_actor:
            o600 = oracle.read_u64(walk.player_actor + 0x600)
            l248 = oracle.read_u64(o600 + 0x248) if o600 else None
            qmem = oracle.read(l248 + 0x298, 4) if l248 else None
            import struct as st
            q = st.unpack("<i", qmem)[0] if qmem else None
            check("vida_quarter_hearts", q is not None and 4 <= q <= 400 and q % 4 == 0,
                  f"q={q} (save mirror: 152)")

        log("[val] == canal save: GameData en disco ==")
        try:
            sav = save_oracle.newest_progress(Path(runtime))
            if sav:
                life = sav.get_int("PlayerStatus.Life")
                maxlife = sav.get_int("PlayerStatus.MaxLife")
                rupees = sav.get_int("PlayerStatus.CurrentRupee")
                maxstam = sav.get_float("PlayerStatus.MaxStamina")
                check("save_life_legible", life is not None and life % 4 == 0 and life > 0,
                      f"life={life} max={maxlife}")
                check("save_rupees_legible", rupees is not None and 0 <= rupees < 9999999,
                      f"rupees={rupees}")
                check("save_maxstamina_legible", maxstam is not None and 1000 <= maxstam <= 5000,
                      f"maxstamina={maxstam}")
                if q is not None and life is not None:
                    check("vida_memoria_coincide_save", q == life,
                          f"mem={q} save={life}")
            else:
                check("save_life_legible", False, "sin progress.sav")
        except Exception as e:
            check("save_life_legible", False, f"error: {e}")

        log("[val] == TABLA FINAL ==")
        npass = sum(1 for r in results if r["pass"])
        log(f"[val] {npass}/{len(results)} asserts PASS")
        for r in results:
            log(f"  {'PASS' if r['pass'] else 'FAIL'}  {r['assert']}")
        report = {"ok": npass == len(results), "results": results,
                  "actor_research": {}}
        vor.cleanup() if vor else None
    except Exception as e:
        import traceback
        traceback.print_exc()
        log(f"[val] EXCEPCION: {e}")
        report = {"ok": False, "error": str(e), "results": results}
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
