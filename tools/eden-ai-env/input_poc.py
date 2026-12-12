#!/usr/bin/env python3
"""Prueba de concepto M0.5: input Switch end-to-end vía DSU/cemuhook UDP.

Diseño del experimento (controlado, reversible, en runtime aislado):
1. Prepara el runtime como bench_boot y parchea la config AISLADA:
   enable_udp_controller=true + player_0 mapeado al engine cemuhookudp
   (guid de 127.0.0.1). Nunca toca la config real.
2. Arranca un servidor DSU local (127.0.0.1:26760) desde este proceso.
3. Bootea TOTK en modo visual con ventana gestionada (pequeña, esquina,
   NOACTIVATE) y espera el endpoint save_open.
4. Captura la ventana cada ~4 s hasta que los píxeles se estabilicen
   (título en reposo). Captura baseline.
5. Modo --inject: pulsa A varias veces por UDP; modo --control: no envía nada.
6. Compara el diff de píxeles baseline→final entre ambos modos. Si inject
   produce una transición grande y control no, el input llegó al juego.

Evidencia: BMPs + reporte JSON en results/input-poc/ (ignorado por git).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bench_boot
import dsu_server
import win32util

SCRIPT_DIR = Path(__file__).resolve().parent

# Mapeo Switch->DSU según GetButtonMappingForDevice de udp_client.cpp.
# button = valor enum PadButton de Eden (bitmask, no índice de bit).
GUID_LOOPBACK = "00000000-0000-0000-0000-00007f000001"
DSU_BUTTON_VALUES = {
    "button_a": 0x2000, "button_b": 0x4000, "button_x": 0x1000, "button_y": 0x8000,
    "button_plus": 0x0008, "button_minus": 0x0001,
    "button_dleft": 0x0080, "button_dup": 0x0010, "button_dright": 0x0020, "button_ddown": 0x0040,
    "button_l": 0x0400, "button_r": 0x0800, "button_zl": 0x0100, "button_zr": 0x0200,
    "button_lstick": 0x0002, "button_rstick": 0x0004,
    "button_home": 0x40000, "button_screenshot": 0x80000,
    "button_slleft": 0x0100, "button_srleft": 0x0200,
    "button_slright": 0x0100, "button_srright": 0x0200,
}


def udp_param(**extra) -> str:
    parts = [f"engine:cemuhookudp", f"guid:{GUID_LOOPBACK}", "port:26760", "pad:0"]
    parts += [f"{k}:{v}" for k, v in extra.items()]
    return ",".join(parts)


def patch_input_config(config_path: Path) -> None:
    """Reescribe el mapeo de player_0 al engine cemuhookudp en la config aislada."""
    text = config_path.read_text(encoding="utf-8", errors="replace")
    text = bench_boot.force_setting(text, "Controls", "enable_udp_controller", "true")
    text = bench_boot.force_setting(text, "Controls", "udp_input_servers", "127.0.0.1:26760")
    text = bench_boot.force_setting(text, "Controls", "player_0_connected", "true")
    for key, value in DSU_BUTTON_VALUES.items():
        text = bench_boot.force_setting(text, "Controls", f"player_0_{key}", udp_param(button=value))
    # Sticks analógicos directos del pad UDP.
    text = bench_boot.force_setting(text, "Controls", "player_0_lstick", udp_param(axis_x=0, axis_y=1))
    text = bench_boot.force_setting(text, "Controls", "player_0_rstick", udp_param(axis_x=2, axis_y=3))
    # Motion por UDP (no necesario para navegar menús, pero queda consistente).
    text = bench_boot.force_setting(text, "Controls", "player_0_motionleft", udp_param(motion=0))
    text = bench_boot.force_setting(text, "Controls", "player_0_motionright", udp_param(motion=0))
    config_path.write_text(text, encoding="utf-8", newline="\n")


def find_game_window(pid: int) -> dict | None:
    """La ventana de render del juego tiene por título la ruta del juego; si no, la principal."""
    windows = [w for w in win32util.enum_windows_for_pid(pid) if w["visible"] and not w["iconic"]]
    for w in windows:
        if w["title"].startswith("C:") or "TOTK" in w["title"]:
            return w
    return windows[0] if windows else None


def capture(hwnd: int, out: Path) -> dict:
    return win32util.capture_window_screen(hwnd, out, inset=8)


def run_poc(args: argparse.Namespace) -> dict:
    runtime = Path(args.runtime).resolve()
    results = Path(args.results).resolve()
    eden_exe = Path(args.eden_exe)
    eden_home = Path(args.eden_home)
    game = Path(args.game)

    if bench_boot.eden_processes():
        raise RuntimeError("Hay un eden.exe abierto. Ciérralo antes del PoC.")

    bench_boot.prepare_runtime(eden_exe, eden_home, runtime, "optimized", keep_cache=True)
    config_path = runtime / "user" / "config" / "qt-config.ini"
    patch_input_config(config_path)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    label = "inject" if args.inject else "control"
    evidence_dir = results / "input-poc" / f"{stamp}-{label}"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    server = dsu_server.DSUServer()
    server.start()

    user_log = runtime / "user" / "log" / "eden_log.txt"
    env = os.environ.copy()
    DETACHED = 0x00000008 | 0x00000200
    started = time.perf_counter()
    proc = subprocess.Popen(
        [str(runtime / "eden.exe"), "-g", str(game)],
        cwd=str(runtime), creationflags=DETACHED, close_fds=True, env=env,
    )

    timeline: list[dict] = []
    endpoint_wall = None
    error = None
    captures: dict[str, dict] = {}
    report: dict = {"label": label, "inject": args.inject}

    try:
        # Fase 1: esperar endpoint save_open mientras gestionamos la ventana.
        deadline = started + args.timeout
        while time.perf_counter() < deadline and endpoint_wall is None:
            for w in win32util.enum_windows_for_pid(proc.pid):
                if w["visible"] and not w["iconic"]:
                    win32util.move_window_noactivate(w["hwnd"], args.window_x, args.window_y, args.window_w, args.window_h)
            if user_log.exists():
                try:
                    text = user_log.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    text = ""
                if bench_boot.EVENT_PATTERNS["save_open"] in text:
                    endpoint_wall = time.perf_counter() - started
            if proc.poll() is not None:
                error = f"Eden terminó antes del endpoint (exit={proc.returncode})"
                break
            time.sleep(0.25)
        if endpoint_wall is None and error is None:
            error = "timeout esperando save_open"

        if error is None:
            timeline.append({"event": "save_open", "t": round(endpoint_wall, 2)})

            # Fase 2: espera fija calibrada hasta el título. El spinner de
            # carga engaña a la detección por estabilidad (mayoría píxeles
            # negros); medido: el título aparece ~40-45s tras save_open.
            game_win = None
            for _ in range(40):
                game_win = find_game_window(proc.pid)
                if game_win:
                    break
                time.sleep(0.5)
            if not game_win:
                error = "no se encontró la ventana del juego"
            else:
                time.sleep(args.title_wait)
                timeline.append({"event": "title_wait_end", "t": round(time.perf_counter() - started, 2)})

                # Fase control: sin input, el título NO debe transicionar solo.
                base = capture(game_win["hwnd"], evidence_dir / "baseline.bmp")
                captures["baseline"] = base
                timeline.append({"event": "baseline", "t": round(time.perf_counter() - started, 2)})
                control_diffs = []
                for i in range(args.control_probes):
                    time.sleep(3.0)
                    cap = capture(game_win["hwnd"], evidence_dir / f"control{i}.bmp")
                    diff = win32util.bmp_difference_metric(Path(base["path"]), Path(cap["path"]))
                    control_diffs.append(diff.get("diff_ratio"))
                timeline.append({"event": "control_end", "t": round(time.perf_counter() - started, 2), "diffs": control_diffs})
                report["control_diffs"] = control_diffs

                # Fase inject: taps de A hasta detectar transición o agotar intentos.
                inject_diffs = []
                transition_tap = None
                if args.inject:
                    for i in range(args.press_count):
                        server.state.tap("a", hold_s=0.1)
                        tap_t = round(time.perf_counter() - started, 2)
                        time.sleep(1.6)
                        cap = capture(game_win["hwnd"], evidence_dir / f"inject{i}.bmp")
                        diff = win32util.bmp_difference_metric(Path(base["path"]), Path(cap["path"]))
                        ratio = diff.get("diff_ratio")
                        inject_diffs.append(ratio)
                        timeline.append({"event": "tap_a", "t": tap_t, "diff": ratio})
                        if ratio is not None and ratio > args.transition_threshold and transition_tap is None:
                            transition_tap = i + 1
                            timeline.append({"event": "transition_detected", "t": round(time.perf_counter() - started, 2), "after_taps": transition_tap, "diff": ratio})
                            break
                time.sleep(args.post_wait)
                final = capture(game_win["hwnd"], evidence_dir / "final.bmp")
                captures["final"] = final
                timeline.append({"event": "final", "t": round(time.perf_counter() - started, 2)})
                report["inject_diffs"] = inject_diffs
                report["transition_after_taps"] = transition_tap
                report["baseline_final_diff"] = win32util.bmp_difference_metric(Path(base["path"]), Path(final["path"]))
    finally:
        if proc.poll() is None:
            bench_boot.kill_process_tree(proc.pid)
        bench_boot.wait_no_eden(timeout_s=8)
        server.stop()

    report.update({
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "endpoint_wall_s": round(endpoint_wall, 2) if endpoint_wall else None,
        "error": error,
        "timeline": timeline,
        "dsu_stats": dict(server.stats),
        "evidence_dir": str(evidence_dir),
        "captures": captures,
    })
    (evidence_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> int:
    local = bench_boot.load_json(bench_boot.DEFAULT_LOCAL_CONFIG)
    parser = argparse.ArgumentParser(description="PoC input DSU/cemuhook end-to-end")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--inject", action="store_true", help="Enviar taps de A por UDP")
    group.add_argument("--control", action="store_true", help="No enviar input (control)")
    parser.add_argument("--eden-exe", default=local.get("eden_exe"))
    parser.add_argument("--game", default=local.get("game"))
    parser.add_argument("--eden-home", default=local.get("eden_home", str(Path.home() / "AppData" / "Roaming" / "eden")))
    parser.add_argument("--runtime", default=str(bench_boot.DEFAULT_RUNTIME))
    parser.add_argument("--results", default=str(bench_boot.DEFAULT_RESULTS))
    parser.add_argument("--timeout", type=float, default=100.0)
    parser.add_argument("--title-wait", type=float, default=42.0, help="Espera fija tras save_open hasta el título")
    parser.add_argument("--control-probes", type=int, default=6, help="Capturas de control sin input (3s c/u)")
    parser.add_argument("--transition-threshold", type=float, default=0.15)
    parser.add_argument("--press-count", type=int, default=10)
    parser.add_argument("--press-gap", type=float, default=2.0)
    parser.add_argument("--post-wait", type=float, default=12.0)
    parser.add_argument("--window-x", type=int, default=20)
    parser.add_argument("--window-y", type=int, default=20)
    parser.add_argument("--window-w", type=int, default=480)
    parser.add_argument("--window-h", type=int, default=270)
    args = parser.parse_args()

    for label, value in [("eden_exe", args.eden_exe), ("game", args.game), ("eden_home", args.eden_home)]:
        if not value or not Path(value).exists():
            print(f"No existe {label}: {value}", file=sys.stderr)
            return 2

    try:
        report = run_poc(args)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({
        "label": report["label"],
        "error": report["error"],
        "endpoint_wall_s": report["endpoint_wall_s"],
        "dsu_stats": report["dsu_stats"],
        "baseline_final_diff": report.get("baseline_final_diff"),
        "timeline": report["timeline"],
    }, ensure_ascii=False, indent=2))
    return 0 if not report["error"] else 1


if __name__ == "__main__":
    sys.exit(main())
