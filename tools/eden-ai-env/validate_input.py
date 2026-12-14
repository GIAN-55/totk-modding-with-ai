"""Controlled end-to-end validation of DSU/cemuhook input in isolated Eden.

The inject mode presses A over UDP after boot; the control mode sends no input.
Comparing visual transitions between both modes proves whether input reaches
the game. Evidence is written under results/input-validation/ (gitignored).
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
from input_config import patch_input_config

SCRIPT_DIR = Path(__file__).resolve().parent

def find_game_window(pid: int) -> dict | None:
    """The game render window is normally titled with the game path; otherwise use the main window."""
    windows = [w for w in win32util.enum_windows_for_pid(pid) if w["visible"] and not w["iconic"]]
    for w in windows:
        if w["title"].startswith("C:") or "TOTK" in w["title"]:
            return w
    return windows[0] if windows else None


def capture(hwnd: int, out: Path) -> dict:
    return win32util.capture_window_screen(hwnd, out, inset=8)


def run_validation(args: argparse.Namespace) -> dict:
    runtime = Path(args.runtime).resolve()
    results = Path(args.results).resolve()
    eden_exe = Path(args.eden_exe)
    eden_home = Path(args.eden_home)
    game = Path(args.game)

    if bench_boot.eden_processes():
        raise RuntimeError("An eden.exe process is already open. Close it before the validation run.")

    bench_boot.prepare_runtime(eden_exe, eden_home, runtime, "optimized", keep_cache=True)
    config_path = runtime / "user" / "config" / "qt-config.ini"
    patch_input_config(config_path)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    label = "inject" if args.inject else "control"
    evidence_dir = results / "input-validation" / f"{stamp}-{label}"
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
        # Phase 1: wait for the save_open endpoint while managing the window.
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
                error = f"Eden exited before the endpoint (exit={proc.returncode})"
                break
            time.sleep(0.25)
        if endpoint_wall is None and error is None:
            error = "timeout waiting for save_open"

        if error is None:
            timeline.append({"event": "save_open", "t": round(endpoint_wall, 2)})

            # Phase 2: calibrated fixed wait until the title. The loading spinner
            # defeats stability detection (mostly black pixels); measured:
            # the title appears about 40-45 seconds after save_open.
            game_win = None
            for _ in range(40):
                game_win = find_game_window(proc.pid)
                if game_win:
                    break
                time.sleep(0.5)
            if not game_win:
                error = "game window not found"
            else:
                time.sleep(args.title_wait)
                timeline.append({"event": "title_wait_end", "t": round(time.perf_counter() - started, 2)})

                # Control phase: without input, the title must NOT transition by itself.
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

                # Inject phase: tap A until a transition is detected or attempts run out.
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
    group.add_argument("--inject", action="store_true", help="Send A taps over UDP")
    group.add_argument("--control", action="store_true", help="Do not send input (control)")
    parser.add_argument("--eden-exe", default=local.get("eden_exe"))
    parser.add_argument("--game", default=local.get("game"))
    parser.add_argument("--eden-home", default=local.get("eden_home", str(Path.home() / "AppData" / "Roaming" / "eden")))
    parser.add_argument("--runtime", default=str(bench_boot.DEFAULT_RUNTIME))
    parser.add_argument("--results", default=str(bench_boot.DEFAULT_RESULTS))
    parser.add_argument("--timeout", type=float, default=100.0)
    parser.add_argument("--title-wait", type=float, default=42.0, help="Fixed wait after save_open until the title")
    parser.add_argument("--control-probes", type=int, default=6, help="Control captures without input (3 seconds each)")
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
            print(f"Missing {label}: {value}", file=sys.stderr)
            return 2

    try:
        report = run_validation(args)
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
