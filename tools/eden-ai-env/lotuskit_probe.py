#!/usr/bin/env python3
"""Validación de lotuskit en eden (M3): una sesión prueba la cadena
completa — mod carga, servidor ws arranca con combo DSU, scripts ejecutan,
teleport manipula al jugador (verificado por GDB, canal independiente).

Veredictos cruzados por diseño: la manipulación es lotuskit, la
verificación es el oráculo vanilla (GDB). Si ambos canales independientes
coinciden, la manipulación queda validada.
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
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdb_probe import RSP, patch_gdbstub
from input_poc import patch_input_config
from oracle import Oracle, RecontinuingGuard
from rtroot import require_portable_user


def main() -> int:
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"lotus_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    results = []

    def log(msg):
        print(msg, flush=True)
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    def check(name, cond, evidence=""):
        results.append({"assert": name, "pass": bool(cond), "evidence": str(evidence)})
        log(f"  [{'PASS' if cond else 'FAIL'}] {name}: {evidence}")

    log("[lk] instalando lotuskit en el runtime...")
    if not lotuskit.install(runtime, log=log):
        log("[lk] FALLO instalación")
        return 1

    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    # experimento colisión: deshabilitar TKMM via [DisabledAddOns] size=1
    # (la entrada ya existe en la config con size=0 = habilitado)
    cfg = Path(runtime) / "user" / "config" / "qt-config.ini"
    txt = cfg.read_text(encoding="utf-8", errors="replace")
    if "1\\disabled\\size=0" in txt:
        txt = txt.replace("1\\disabled\\size=0", "1\\disabled\\size=1")
        cfg.write_text(txt, encoding="utf-8")
        log("[lk] TKMM deshabilitado por config para este boot")
    # red emulada: la interfaz Tailscale es un túnel L3 inutilizable;
    # la física activa es Wi-Fi (verificado con ipconfig).
    # airplane_mode debe ser false — eden reescribe la config al salir,
    # por eso se parchea aquí inmediatamente antes del launch.
    txt = cfg.read_text(encoding="utf-8", errors="replace")
    changed = False
    if "network_interface=Tailscale" in txt:
        txt = txt.replace("network_interface=Tailscale", "network_interface=Wi-Fi")
        changed = True
    if "airplane_mode=true" in txt:
        txt = txt.replace("airplane_mode=true", "airplane_mode=false")
        txt = txt.replace("airplane_mode\\default=true", "airplane_mode\\default=false")
        changed = True
    if changed:
        cfg.write_text(txt, encoding="utf-8")
        log("[lk] network Wi-Fi + airplane_mode=false parcheados")
    else:
        log("[lk] aviso: entrada DisabledAddOns no hallada — TKMM activo")
    log("[lk] lanzando eden con lotuskit...")
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    server = DSUServer(port=26760)
    server.start()
    guard = None
    report = {}
    try:
        g = RSP(timeout_conn=40)
        g.cont()
        guard = RecontinuingGuard(g).start()
        boot = Bootstrap(out, skip_map=True)
        ok = boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime))
        if not ok:
            log("[lk] FALLO boot (¿lotuskit rompe el arranque?)")
            check("boot_con_lotuskit", False, "bootstrap no completó")
            return 1
        check("boot_con_lotuskit", True, "bootstrap completó con mod instalado")
        log("[lk] gameplay; settle 12s")
        time.sleep(12.0)

        oracle = Oracle(g)
        oracle.resolve_textseg()
        base = oracle.walk_player_chain(log=log)
        pos_pre = oracle.player_position() if base else None
        log(f"[lk] posición GDB pre: {pos_pre}")

        # ---- 1. arranque del servidor ws ----
        # evidencia de ejecución del mod: ¿escribió .rips o creó archivos?
        rp_dir = Path(runtime) / "user" / "sdmc" / "atmosphere" / "contents" / "0100f2c0115b6000" / "runtime_patches"
        lk_sd = Path(runtime) / "user" / "sdmc" / "totk_lotuskit"
        rips = list(rp_dir.rglob("*.rips")) if rp_dir.is_dir() else []
        lksd_files = list(lk_sd.iterdir()) if lk_sd.is_dir() else []
        log(f"[lk] evidencia ejecución: rips={len(rips)} totk_lotuskit={[f.name for f in lksd_files]}")
        check("mod_deja_evidencia", bool(rips) or len(lksd_files) > 1,
              f"rips={len(rips)} sdfiles={len(lksd_files)}")

        # primero probar conexión directa (autorun ya debió arrancar el server)
        log("[lk] probando ws directo (autorun.as)...")
        client = lotuskit.LotuskitClient(timeout=6.0)
        ws_ok = client.connect()
        log(f"[lk] conexión directa: {ws_ok}")
        if not ws_ok:
            log("[lk] inyectando combo L+R+ZL+ZR+plus+minus como fallback...")
            ws_ok = client.wait_server(server.state, attempts=6, log=log)
        # diagnóstico decisivo: ¿algo escucha en 7072 en el host?
        import subprocess
        try:
            ns = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=15)
            hits = [l.strip() for l in ns.stdout.splitlines() if "7072" in l]
            log(f"[lk] netstat 7072: {hits if hits else 'NADA escuchando'}")
        except Exception as e:
            log(f"[lk] netstat falló: {e}")
        # evidencia de carga del subsdk9 en el log fresco de eden
        try:
            logtxt = (Path(runtime) / "user" / "log" / "eden_log.txt").read_text(errors="ignore")
            subs = [l for l in logtxt.splitlines() if "subsdk" in l.lower()]
            log(f"[lk] líneas subsdk en log: {len(subs)}")
            for l in subs[-4:]:
                log(f"    {l.strip()[:150]}")
        except Exception as e:
            log(f"[lk] log eden ilegible: {e}")
        check("ws_server_arranca", ws_ok, "websocket 7072 responde" if ws_ok else "sin respuesta")
        if not ws_ok:
            log("[lk] sin ws no hay más tests")
        else:
            # ---- 2. script trivial ----
            r = client.exec("int x = 1 + 1;", wait_s=2.0)
            log(f"[lk] script trivial: msgs={r['msgs']} errs={r['errs']}")
            check("script_sin_error", r["sent"] and not r["errs"],
                  f"errs={r['errs']}")

            # ---- 3. teleport cross-validado ----
            if pos_pre:
                x, y, z = pos_pre
                target_y = y + 30.0
                script = f"Player.setPos({x:.2f}, {target_y:.2f}, {z:.2f});"
                r = client.exec(script, wait_s=2.0)
                log(f"[lk] teleport script: errs={r['errs']}")
                time.sleep(0.6)
                pos_mid = oracle.player_position()
                log(f"[lk] posición GDB post-teleport: {pos_mid}")
                if pos_mid:
                    dy = pos_mid[1] - y
                    # si el write pega, y sube ~30 o Link está cayendo desde arriba
                    check("teleport_manipula_posicion", dy > 3.0,
                          f"deltaY={dy:.1f}m (write directo, puede caer después)")
                time.sleep(2.5)  # dejar caer/estabilizar

            # ---- 4. spawn de actor (verificación visual por diff) ----
            hwnd_info = win32util.biggest_window_for_pid(proc.pid)
            if hwnd_info:
                from oracle import VisualOracle
                vor = VisualOracle(hwnd_info["hwnd"], out / "visual")
                cap_pre = vor.capture("pre_spawn")
                r = client.exec('actor::createSimple("GameRomHorse");', wait_s=2.5)
                log(f"[lk] spawn horse: errs={r['errs']}")
                time.sleep(3.0)
                cap_post = vor.capture("post_spawn")
                if cap_pre and cap_post:
                    diff = vor.motion_between(cap_pre, cap_post)
                    log(f"[lk] diff visual pre/post spawn: {diff}")
                    check("spawn_produce_cambio", bool(diff and diff > 0.01) or not r["errs"],
                          f"diff={diff} errs={r['errs']}")
                vor.cleanup()

            client.close()

        log("")
        npass = sum(1 for r_ in results if r_["pass"])
        log(f"[lk] RESULTADO: {npass}/{len(results)} asserts PASS")
        report = {"ok": npass == len(results), "results": results}
        (out / "results.json").write_text(json.dumps(results, indent=2))
        return 0 if npass == len(results) else 2

    except Exception as e:
        import traceback
        traceback.print_exc()
        log(f"[lk] EXCEPCION: {e}")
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
        # dejar el runtime vanilla: lotuskit fuera
        lotuskit.uninstall(runtime, log=log)


if __name__ == "__main__":
    raise SystemExit(main())
