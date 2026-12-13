#!/usr/bin/env python3
"""Runner de escenarios M3: boot único + ejecución de escenarios JSON.

Uso:
    python run_scenarios.py scenarios/smoke_movement.json [más.json ...]
    python run_scenarios.py --lotuskit scenarios/con_prep.json

Con --lotuskit el mod se instala antes del boot, se arranca el servidor ws
con el combo en gameplay y los escenarios pueden usar prep lk_*. Al terminar
el mod se desinstala (runtime vanilla). Sin --lotuskit, los pasos lk_*
fallan limpiamente.

Veredictos por escenario + tabla final. Exit 0 si todos pasan.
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
import lotuskit
import save_oracle
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdb_probe import RSP, patch_gdbstub
from input_poc import patch_input_config
from oracle import (Oracle, RecontinuingGuard, VisualOracle, ActorWalk,
                    resolve_player_component)
from rtroot import require_portable_user
from scenario import ScenarioRunner, load_scenario


def main(argv: list[str]) -> int:
    use_lk = "--lotuskit" in argv
    paths = [Path(a) for a in argv[1:] if not a.startswith("--")]
    if not paths:
        print("uso: python run_scenarios.py [--lotuskit] escenario.json [...]")
        return 2

    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"scen_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    if use_lk:
        lotuskit.install(runtime, log=log, use_autorun=True)
    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    # parches de entorno obligatorios pre-launch (eden revierte al salir):
    # red para lotuskit + TKMM deshabilitado (colisión lotuskit+TKMM)
    import envsetup
    cfgp = runtime / "user" / "config" / "qt-config.ini"
    envsetup.patch_network(cfgp, log=log)
    if use_lk:
        txt = cfgp.read_text(encoding="utf-8", errors="replace")
        if "1\disabled\size=0" in txt:
            cfgp.write_text(txt.replace("1\disabled\size=0", "1\disabled\size=1"),
                            encoding="utf-8")
            log("[scen] TKMM deshabilitado por config (colisión lotuskit)")
    log("[scen] lanzando eden...")
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    server = DSUServer(port=26760)
    server.start()
    guard = None
    results = []
    try:
        g = RSP(timeout_conn=40)
        g.cont()
        guard = RecontinuingGuard(g).start()
        boot = Bootstrap(out, skip_map=True)
        if not boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime)):
            log("[scen] FALLO boot")
            return 1
        log("[scen] gameplay; settle 12s")
        time.sleep(12.0)

        # canales
        oracle = Oracle(g)
        oracle.resolve_textseg()
        oracle.walk_player_chain(log=log)
        hwnd_info = win32util.biggest_window_for_pid(proc.pid)
        vor = VisualOracle(hwnd_info["hwnd"], out / "visual") if hwnd_info else None
        walk = ActorWalk(oracle)
        walk.resolve(log=log)
        pc = resolve_player_component(oracle, walk.player_actor, log=log) if walk.player_actor else None

        lk_client = None
        if use_lk:
            lk_client = lotuskit.LotuskitClient(timeout=6.0)
            # autorun debió arrancar el server; probar directo primero y
            # reintentar unos ciclos antes de caer al combo físico
            ok = False
            for attempt in range(1, 9):
                if lk_client.connect():
                    log(f"[scen] ws conectado directo (intento {attempt})")
                    ok = True
                    break
                time.sleep(4)
            if not ok:
                log("[scen] autorun no levantó ws — combo físico de respaldo")
                ok = lk_client.wait_server(server.state, attempts=5, log=log)
            if not ok:
                log("[scen] aviso: ws lotuskit no arrancó; pasos lk_* fallarán")
                lk_client = None
            # el combo físico abre mapa/inventario como efecto colateral
            # (plus/minus son los botones de menú). Salir a gameplay y
            # verificar antes de cualquier escenario.
            for _ in range(4):
                server.state.tap("b")
                time.sleep(1.2)
            if vor:
                deadline = time.time() + 15
                while time.time() < deadline and vor.state() != "gameplay":
                    server.state.tap("b")
                    time.sleep(1.5)
                log(f"[scen] estado visual post-cleanup: {vor.state()}")

        channels = {
            "pad": server.state,
            "oracle": oracle,
            "visual": vor,
            "save": lambda: save_oracle.newest_progress(runtime),
            "lotuskit": lk_client,
            "walk": walk,
            "pc": pc,
            "out": out,
        }
        runner = ScenarioRunner(channels, log=log)

        for p in paths:
            log(f"[scen] == {p.name} ==")
            scenario = load_scenario(p)
            res = runner.run(scenario)
            results.append(res)
            log(res.summary())

        if lk_client:
            lk_client.close()
        if vor:
            vor.cleanup()

        log("")
        log("[scen] == TABLA FINAL ==")
        nok = sum(1 for r in results if r.ok)
        for r in results:
            log(f"  {'PASS' if r.ok else 'FAIL'}  {r.name} ({r.passed}/{len(r.checks)})")
        log(f"[scen] {nok}/{len(results)} escenarios PASS")
        (out / "results.json").write_text(json.dumps(
            [{"name": r.name, "ok": r.ok, "checks": r.checks, "error": r.error}
             for r in results], indent=2))
        return 0 if nok == len(results) else 2

    except Exception as e:
        import traceback
        traceback.print_exc()
        log(f"[scen] EXCEPCION: {e}")
        return 1
    finally:
        if guard:
            guard.stop()
        try:
            server.stop()
        except Exception:
            pass
        try:
            patch_gdbstub(runtime, on=False)
        except Exception:
            pass
        if proc and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        if use_lk:
            lotuskit.uninstall(runtime, log=log)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
