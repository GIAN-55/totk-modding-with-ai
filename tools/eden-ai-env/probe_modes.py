#!/usr/bin/env python3
"""Probe M0.5: modos de ejecución de Eden (headless/no-focus/ventana).

Lanza el runtime aislado (mismo que bench_boot) en distintos modos y registra:
- si el boot alcanza el endpoint del log (save_open por defecto);
- qué ventanas crea el proceso (cuándo, tamaño, visibilidad);
- si la ventana roba el foco respecto a la ventana activa antes del lanzamiento;
- si el frontend escribe fuera del runtime aislado (monitor de seguridad sobre
  la config real de %APPDATA%/eden — no debería tocarse nunca).

Resultados: results/mode_results.jsonl (ignorado por git). Ver tutorial.md.

Ejemplos:
  python probe_modes.py --mode cli-null
  python probe_modes.py --mode qt-visual-managed --window-x 20 --window-y 20
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bench_boot
import win32util

SCRIPT_DIR = Path(__file__).resolve().parent

# Definición de modos. exe se copia desde la instalación real al runtime
# aislado; args_extra se insertan antes de "-g game"; env extra opcional.
MODES = {
    "qt-visual": {
        "exe": "eden.exe",
        "args": [],
        "env": {},
        "manage_window": False,
        "desc": "Control: Qt normal con renderer real, sin gestión de ventana",
    },
    "qt-visual-managed": {
        "exe": "eden.exe",
        "args": [],
        "env": {},
        "manage_window": True,
        "desc": "Qt normal + harness moviendo/encogiendo ventana con SWP_NOACTIVATE",
    },
    "qt-null": {
        "exe": "eden.exe",
        "args": ["--null-render"],
        "env": {},
        "manage_window": False,
        "desc": "Qt con backend Null (¿acepta el flag? ¿crea ventana?)",
    },
    "qt-null-hidden": {
        "exe": "eden.exe",
        "args": ["--null-render"],
        "env": {},
        "manage_window": False,
        "hide_window": True,
        "desc": "Qt null-render + harness ocultando ventanas (SW_HIDE) — candidato logic sin flash persistente",
    },
    "qt-null-offscreen": {
        "exe": "eden.exe",
        "args": ["-platform", "offscreen", "--null-render"],
        "env": {},
        "manage_window": False,
        "desc": "Qt platform offscreen + backend Null (candidato logic)",
    },
    "qt-offscreen": {
        "exe": "eden.exe",
        "args": ["-platform", "offscreen"],
        "env": {},
        "manage_window": False,
        "desc": "Qt platform offscreen con Vulkan (se espera fallo; documentar)",
    },
    "cli-null": {
        "exe": "eden-cli.exe",
        "args": ["--null-render"],
        "env": {},
        "manage_window": False,
        "desc": "eden-cli SDL con backend Null (candidato logic)",
    },
    "cli-null-dummy": {
        "exe": "eden-cli.exe",
        "args": ["--null-render"],
        "env": {"SDL_VIDEODRIVER": "dummy"},
        "manage_window": False,
        "desc": "eden-cli null-render + SDL_VIDEODRIVER=dummy",
    },
    "cli-visual": {
        "exe": "eden-cli.exe",
        "args": [],
        "env": {},
        "manage_window": False,
        "desc": "eden-cli con renderer real (control; se sospecha fallo Vulkan)",
    },
}


def snapshot_tree_state(root: Path) -> dict:
    """Snapshot ligero (ruta relativa -> (size, mtime)) para detectar escrituras."""
    state = {}
    if not root.exists():
        return state
    for path in root.rglob("*"):
        if path.is_file():
            try:
                st = path.stat()
                state[str(path.relative_to(root))] = (st.st_size, int(st.st_mtime))
            except OSError:
                pass
    return state


def diff_tree_state(before: dict, after: dict) -> dict:
    changed = [k for k in after if k not in before or before[k] != after[k]]
    removed = [k for k in before if k not in after]
    return {"modified_or_created": sorted(changed), "removed": sorted(removed)}


def copy_cli_if_needed(runtime: Path, eden_exe_real: Path) -> None:
    src = eden_exe_real.with_name("eden-cli.exe")
    dst = runtime / "eden-cli.exe"
    if src.exists():
        bench_boot.copy_if_stale(src, dst)


def run_mode(args: argparse.Namespace) -> dict:
    mode = MODES[args.mode]
    runtime = Path(args.runtime).resolve()
    results = Path(args.results).resolve()
    eden_exe_real = Path(args.eden_exe)
    eden_home = Path(args.eden_home)
    game = Path(args.game)

    if bench_boot.eden_processes():
        raise RuntimeError("Hay un eden.exe abierto. Ciérralo antes del probe para no interferir.")

    bench_boot.prepare_runtime(
        eden_exe_real,
        eden_home,
        runtime,
        "optimized",
        keep_cache=True,
    )
    copy_cli_if_needed(runtime, eden_exe_real)

    # eden-cli lee sdl2-config.ini (NO qt-config.ini). El formato INI es el
    # mismo; sembrarlo como copia del qt-config preparado le da al frontend
    # SDL las mismas rutas aisladas, perfil optimized y mapeo de input. Sin
    # esto, el primer arranque genera paths vacíos y muere al inicializar.
    if mode["exe"] == "eden-cli.exe":
        qt_cfg = runtime / "user" / "config" / "qt-config.ini"
        sdl_cfg = runtime / "user" / "config" / "sdl2-config.ini"
        sdl_cfg.write_text(qt_cfg.read_text(encoding="utf-8", errors="replace"), encoding="utf-8", newline="\n")

    exe_path = runtime / mode["exe"]
    if not exe_path.exists():
        raise FileNotFoundError(f"No existe {exe_path} en el runtime")

    user_log = runtime / "user" / "log" / "eden_log.txt"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_log = results / "logs" / f"{stamp}-{args.mode}.log"
    raw_log.parent.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)

    # Monitor de seguridad: la config real jamás debería cambiar.
    real_config_snapshot = snapshot_tree_state(eden_home / "config")

    env = os.environ.copy()
    env.update(mode["env"])
    cmd = [str(exe_path), *mode["args"], "-g", str(game)]

    baseline_fg = win32util.foreground_window()
    DETACHED = 0x00000008 | 0x00000200
    started = time.perf_counter()
    proc = subprocess.Popen(cmd, cwd=str(runtime), creationflags=DETACHED, close_fds=True, env=env)

    events: dict[str, dict] = {}
    window_samples: list[dict] = []
    focus_events: list[dict] = []
    last_fg_hwnd = baseline_fg["hwnd"]
    managed = {"first_seen_s": None, "moves": 0}
    endpoint_wall_s = None
    error = None
    deadline = started + args.timeout
    last_sample = 0.0

    try:
        while time.perf_counter() < deadline:
            now = time.perf_counter()
            # Muestreo de ventanas/foco a ~4 Hz.
            if now - last_sample >= 0.25:
                last_sample = now
                elapsed = round(now - started, 2)
                windows = win32util.enum_windows_for_pid(proc.pid)
                fg = win32util.foreground_window()
                window_samples.append({"t": elapsed, "windows": windows, "fg_pid": fg["pid"], "fg_title": fg["title"][:80]})
                if fg["hwnd"] != last_fg_hwnd:
                    focus_events.append({
                        "t": elapsed,
                        "new_fg_pid": fg["pid"],
                        "new_fg_title": fg["title"][:80],
                        "ours": fg["pid"] == proc.pid,
                    })
                    last_fg_hwnd = fg["hwnd"]
                if mode.get("hide_window") and windows:
                    if managed["first_seen_s"] is None:
                        managed["first_seen_s"] = elapsed
                    for w in windows:
                        if w["visible"]:
                            win32util.user32.ShowWindow(w["hwnd"], 0)  # SW_HIDE
                            managed["moves"] += 1
                if mode["manage_window"] and windows:
                    if managed["first_seen_s"] is None:
                        managed["first_seen_s"] = elapsed
                    target = [w for w in windows if w["visible"] and not w["iconic"]]
                    for w in target or windows:
                        win32util.move_window_noactivate(
                            w["hwnd"], args.window_x, args.window_y, args.window_w, args.window_h
                        )
                        managed["moves"] += 1

            if user_log.exists():
                try:
                    lines = user_log.read_text(encoding="utf-8", errors="replace").splitlines()
                except OSError:
                    lines = []
                for line in lines:
                    emu_t = bench_boot.parse_emu_time(line)
                    for name, needle in bench_boot.EVENT_PATTERNS.items():
                        if name not in events and needle in line:
                            events[name] = {"emu_s": emu_t, "wall_detect_s": round(time.perf_counter() - started, 3), "line": line[:300]}
                if args.endpoint in events and endpoint_wall_s is None:
                    endpoint_wall_s = time.perf_counter() - started
                    break
            if proc.poll() is not None and args.endpoint not in events:
                error = f"Proceso terminó antes del endpoint (exit={proc.returncode})"
                break
            time.sleep(0.1)

        if args.endpoint not in events and error is None:
            error = f"Timeout de {args.timeout}s esperando {args.endpoint}"
        if args.endpoint in events:
            time.sleep(args.settle)
    finally:
        if proc.poll() is None:
            bench_boot.kill_process_tree(proc.pid)
        bench_boot.wait_no_eden(timeout_s=8)
        # eden-cli no aparece en eden_processes() (filtra eden.exe); matar por nombre propio.
        if mode["exe"] != "eden.exe":
            subprocess.run(["taskkill", "/IM", mode["exe"], "/F"], capture_output=True)

    if user_log.exists():
        try:
            shutil.copy2(user_log, raw_log)
        except OSError:
            pass

    final_log = raw_log if raw_log.exists() else user_log
    if final_log.exists():
        for line in final_log.read_text(encoding="utf-8", errors="replace").splitlines():
            emu_t = bench_boot.parse_emu_time(line)
            for name, needle in bench_boot.EVENT_PATTERNS.items():
                if name not in events and needle in line:
                    events[name] = {"emu_s": emu_t, "wall_detect_s": None, "line": line[:300]}
        if args.endpoint in events:
            error = None

    safety_diff = diff_tree_state(real_config_snapshot, snapshot_tree_state(eden_home / "config"))

    focus_steals = [e for e in focus_events if e["ours"]]
    max_windows = max((len(s["windows"]) for s in window_samples), default=0)
    any_visible = any(any(w["visible"] for w in s["windows"]) for s in window_samples)
    loginfo = bench_boot.analyze_log(final_log)
    endpoint_emu_s = events.get(args.endpoint, {}).get("emu_s")

    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "desc": mode["desc"],
        "cmd": cmd,
        "success": endpoint_emu_s is not None and not error,
        "endpoint": args.endpoint,
        "endpoint_emu_s": endpoint_emu_s,
        "endpoint_wall_detect_s": round(endpoint_wall_s, 3) if endpoint_wall_s else None,
        "events": events,
        "error": error,
        "windows": {
            "max_count": max_windows,
            "any_visible": any_visible,
            "managed": managed if mode["manage_window"] else None,
            "sample_count": len(window_samples),
            "first_windows": next((s for s in window_samples if s["windows"]), None),
            "last_sample": window_samples[-1] if window_samples else None,
        },
        "focus": {
            "baseline_title": baseline_fg["title"][:80],
            "baseline_pid": baseline_fg["pid"],
            "events": focus_events,
            "steal_count": len(focus_steals),
            "stole_focus": len(focus_steals) > 0,
        },
        "real_config_writes": safety_diff,
        "log": loginfo,
        "raw_log": str(raw_log) if raw_log.exists() else None,
    }

    # Guardar muestras completas aparte (son grandes) y referenciarlas.
    samples_path = results / "logs" / f"{stamp}-{args.mode}-windows.json"
    samples_path.write_text(json.dumps(window_samples, ensure_ascii=False), encoding="utf-8")
    record["window_samples_file"] = str(samples_path)

    results_file = results / "mode_results.jsonl"
    with results_file.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return record


def print_record(record: dict) -> None:
    state = "PASS" if record["success"] else "FAIL"
    endpoint = record.get("endpoint_emu_s")
    endpoint_text = f"{endpoint:.2f}s" if isinstance(endpoint, (int, float)) else "sin endpoint"
    w = record["windows"]
    f = record["focus"]
    print(f"[{state}] {record['mode']}: boot={endpoint_text} ventanas(max={w['max_count']} visible={w['any_visible']}) foco_robado={f['stole_focus']} ({f['steal_count']} eventos)")
    if record.get("error"):
        print(f"  error: {record['error']}")
    if record["real_config_writes"]["modified_or_created"] or record["real_config_writes"]["removed"]:
        print(f"  ALERTA escrituras en config real: {record['real_config_writes']}")
    else:
        print("  config real intacta")


def main() -> int:
    local = bench_boot.load_json(bench_boot.DEFAULT_LOCAL_CONFIG)
    parser = argparse.ArgumentParser(description="Probe M0.5 de modos de ejecución de Eden")
    parser.add_argument("--mode", choices=list(MODES), required=True)
    parser.add_argument("--eden-exe", default=local.get("eden_exe"))
    parser.add_argument("--game", default=local.get("game"))
    parser.add_argument("--eden-home", default=local.get("eden_home", str(Path.home() / "AppData" / "Roaming" / "eden")))
    parser.add_argument("--runtime", default=str(bench_boot.DEFAULT_RUNTIME))
    parser.add_argument("--results", default=str(bench_boot.DEFAULT_RESULTS))
    parser.add_argument("--timeout", type=float, default=110.0)
    parser.add_argument("--endpoint", choices=list(bench_boot.EVENT_PATTERNS), default=bench_boot.ENDPOINT)
    parser.add_argument("--settle", type=float, default=2.0)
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
        record = run_mode(args)
        print_record(record)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0 if record["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
