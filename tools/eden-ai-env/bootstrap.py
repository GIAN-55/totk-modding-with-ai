#!/usr/bin/env python3
"""Reactive TOTK bootstrap (M1): title -> save -> gameplay -> map.

State machine that launches the isolated runtime in visual mode, injects
input through DSU/cemuhook and detects state transitions by analyzing
PrintWindow captures (temporary screen oracle until a memory oracle exists).
BMP evidence is written at each transition plus a JSON report.

Usage:
    python bootstrap.py [--timeout-boot 240] [--skip-map]
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import bench_boot
import edenwin
import win32util
from dsu_server import DSUServer
from input_config import patch_input_config
from rtroot import require_portable_user

# ---------------------------------------------------------------------------
# BMP capture analysis
# ---------------------------------------------------------------------------

def analyze_bmp(path: Path) -> dict:
    """Average brightness by region of a BMP (bottom-up, 24/32bpp)."""
    data = Path(path).read_bytes()
    off = struct.unpack("<I", data[10:14])[0]
    w, h = struct.unpack("<ii", data[18:26])
    bpp = struct.unpack("<H", data[28:30])[0] // 8
    payload = data[off:]
    stride = w * bpp

    def region(x0, y0, x1, y1):
        total = cnt = 0
        for y in range(y0, min(y1, h)):
            row = (h - 1 - y) * stride
            for x in range(x0, min(x1, w), 3):
                idx = row + x * bpp
                if idx + 2 < len(payload):
                    total += (payload[idx] + payload[idx + 1] + payload[idx + 2]) / 3
                    cnt += 1
        return total / max(1, cnt)

    return {
        "w": w, "h": h,
        "full": round(region(0, 0, w, h), 1),
        "top_left": round(region(0, 0, w // 4, h // 4), 1),
        "top_right": round(region(3 * w // 4, 0, w, h // 4), 1),
        "bot_right": round(region(3 * w // 4, 3 * h // 4, w, h), 1),
        "bot_left": round(region(0, 3 * h // 4, w // 4, h), 1),
        "center": round(region(w // 3, h // 3, 2 * w // 3, 2 * h // 3), 1),
    }


# ---------------------------------------------------------------------------
# bootstrap
# ---------------------------------------------------------------------------

class Bootstrap:
    """Reactive title->save->gameplay->map sequence with evidence."""

    def __init__(self, out_dir: Path, skip_map: bool = False):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.skip_map = skip_map
        self.events: list[dict] = []
        self.t0 = time.perf_counter()
        self.frames: list[dict] = []  # per-frame brightness diagnostics

    # -- internal utilities -----------------------------------------------

    def t(self) -> float:
        return time.perf_counter() - self.t0

    def log(self, name: str, **extra) -> None:
        ev = {"t": round(self.t(), 1), "event": name}
        ev.update(extra)
        self.events.append(ev)
        print(f"[{self.t():7.1f}s] {name} {extra if extra else ''}", flush=True)

    def capture(self, hwnd: int, tag: str) -> dict | None:
        out = self.out_dir / f"{tag}_{int(self.t())}s.bmp"
        res = win32util.capture_window_printwindow(hwnd, out)
        if res is None:
            return None
        stats = analyze_bmp(out)
        stats["file"] = out.name
        self.frames.append({"t": round(self.t(), 1), "tag": tag,
                            **{k: stats[k] for k in ("full", "center", "bot_right", "top_left")}})
        return stats

    def game_hwnd(self, pid: int) -> int | None:
        w = win32util.biggest_window_for_pid(pid)
        return w["hwnd"] if w else None

    # -- calibrated detections --------------------------------------------

    @staticmethod
    def looks_like_title(stats: dict) -> bool:
        # calibrated 2026-12-12: full~44, center~33-37, bot_right~63-70
        return 35 < stats["full"] < 60 and stats["center"] < 50 and stats["bot_right"] > 50

    @staticmethod
    def looks_like_save_menu(stats: dict) -> bool:
        # calibrated: center jumps to 65+ because of the save panels
        return stats["center"] > 55

    @staticmethod
    def looks_like_loading(stats: dict) -> bool:
        return stats["full"] < 25

    # -- sequence ------------------------------------------------------------

    def run(self, runtime: Path, game: str, timeout_boot: float = 240.0) -> dict:
        require_portable_user(runtime)
        config = runtime / "user" / "config" / "qt-config.ini"
        patch_input_config(config)

        server = DSUServer(port=26760)
        server.start()
        self.log("dsu_up")

        proc, enf = edenwin.launch_eden(
            runtime, game, mode="visual",
            show_mode=edenwin.SW_SHOWMINNOACTIVE)
        self.log("eden_launched", pid=proc.pid)
        report: dict = {"pid": proc.pid, "ok": False}
        try:
            ok = self._sequence(proc, server, timeout_boot, Path(runtime))
            report["ok"] = ok
        finally:
            report["events"] = self.events
            report["frames"] = self.frames[-60:]  # recent tail only, to avoid bloat
            report["enforcer"] = enf.summary()
            enf.stop()
            server.stop()
            if proc.poll() is None:
                proc.kill()
            (self.out_dir / "report.json").write_text(
                json.dumps(report, indent=1), encoding="utf-8")
        return report

    def _wait_log_marker(self, runtime: Path, marker: str, timeout: float) -> bool:
        """Wait for a milestone in the runtime eden_log.txt (structural source,
        immune to pixel false positives during boot)."""
        log = Path(runtime) / "user" / "log" / "eden_log.txt"
        deadline = self.t() + timeout
        pos = 0
        while self.t() < deadline:
            if log.exists():
                try:
                    text = log.read_text(encoding="utf-8", errors="replace")
                    idx = text.find(marker, pos)
                    if idx >= 0:
                        return True
                    pos = max(0, len(text) - 4096)
                except OSError:
                    pass
            time.sleep(0.5)
        return False

    def _sequence(self, proc, server: DSUServer, timeout_boot: float, runtime: Path) -> bool:
        # --- phase 1: wait for the interactive title ---------------------------
        # Structural evidence first: save_open in the log (about 50 s). Pixel
        # checks before that milestone are common false positives (boot
        # splashes with brightness similar to the title).
        hwnd = None
        title_at = None
        save_open_at = None
        log_checked = False
        while self.t() < timeout_boot:
            if hwnd is None:
                hwnd = self.game_hwnd(proc.pid)
                time.sleep(1.0)
                continue
            if not log_checked:
                # non-blocking log check on every iteration
                log = runtime / "user" / "log" / "eden_log.txt"
                if log.exists():
                    try:
                        if "OpenSaveDataFileSystem" in log.read_text(encoding="utf-8", errors="replace"):
                            save_open_at = self.t()
                            log_checked = True
                            self.log("save_open_log", t=round(save_open_at, 1))
                    except OSError:
                        pass
            stats = self.capture(hwnd, "boot")
            if stats is None:
                time.sleep(1.0)
                continue
            # structural gate: the title does not exist before save_open+25 s
            time_gate_ok = log_checked and (self.t() - save_open_at) > 25
            if time_gate_ok and self.looks_like_title(stats):
                # confirm with a second capture about 2 seconds later
                time.sleep(2.0)
                stats2 = self.capture(hwnd, "title_confirm")
                if stats2 and self.looks_like_title(stats2):
                    title_at = self.t()
                    self.log("title_detected", **{k: stats2[k] for k in ("full", "center")})
                    break
            time.sleep(1.5)
        if title_at is None:
            self.log("FAIL_title_timeout")
            return False

        # --- phase 2: A -> save menu -------------------------------------------
        server.state.tap("a")
        self.log("A_injected_title")
        menu_at = None
        deadline = self.t() + 20
        while self.t() < deadline:
            time.sleep(1.2)
            stats = self.capture(hwnd, "menu_check")
            if stats and self.looks_like_save_menu(stats):
                menu_at = self.t()
                self.log("save_menu_detected", center=stats["center"])
                break
        if menu_at is None:
            self.log("FAIL_menu_timeout")
            return False

        # --- phase 3: A -> load the first save ---------------------------------
        # Verified real flow (run 2): A on the slot does NOT load directly, it
        # opens a confirmation dialog ("Are you sure you want to load this
        # data?") with "Load" preselected. A second A is required.
        server.state.tap("a")
        self.log("A_injected_load_save")
        time.sleep(2.0)
        server.state.tap("a")
        self.log("A_injected_confirm_load")

        # --- phase 4: wait for gameplay ----------------------------------------
        # Calibrated with real data (run 3): TOTK loading is the sepia map
        # (brightness about 53, motion about 0.001-0.005), NOT a dark screen.
        # On entering gameplay, inter-frame motion jumps to a sustained
        # 0.57-0.65, two orders of magnitude above loading. Threshold 0.1.
        gameplay_at = None
        deadline = self.t() + 180
        prev_stats = None
        motion_streak = 0
        while self.t() < deadline:
            time.sleep(2.0)
            stats = self.capture(hwnd, "load")
            if stats is None:
                continue
            motion = 0.0
            if prev_stats is not None and prev_stats.get("file") != stats.get("file"):
                d = win32util.bmp_difference_metric(
                    self.out_dir / prev_stats["file"], self.out_dir / stats["file"])
                motion = d.get("diff_ratio", 0.0) if d.get("comparable") else 0.0
            if motion > 0.1:
                motion_streak += 1
                if motion_streak >= 2:
                    gameplay_at = self.t()
                    self.log("gameplay_detected", motion=round(motion, 3),
                             **{k: stats[k] for k in ("full", "center", "bot_right")})
                    break
            else:
                motion_streak = 0
            prev_stats = stats
        if gameplay_at is None:
            self.log("FAIL_gameplay_timeout")
            return False

        # --- phase 5: Minus -> map/Purah Pad -----------------------------------
        if self.skip_map:
            self.log("DONE_skip_map")
            return True
        # Real control != high motion: the spawn intro moves the camera with input
        # blocked (run 4: minus at 161 s was eaten by the intro; HUD/control
        # arrived about 4 s later). Functional retry test: press minus and
        # verify motion COLLAPSES (game paused, static sepia map). Retry only
        # if motion remains high (map NOT open), so an already-open map is
        # never closed.
        pre = self.capture(hwnd, "pre_map")
        # Transition trap (run 5): the map zoom animates for several seconds.
        # Measuring too soon sees high motion even though the map opened, and
        # pressing minus again in that state CLOSES the map (sepia/gameplay
        # oscillation in the data). Rule: wait 6 s after minus before
        # measuring, and measure two frames 2.5 s apart.
        opened = False
        for attempt in range(1, 5):
            server.state.tap("minus")
            self.log("minus_injected", attempt=attempt)
            time.sleep(6.0)  # settle: the zoom transition must finish
            m1 = self.capture(hwnd, "map_check")
            time.sleep(2.5)
            m2 = self.capture(hwnd, "map_check")
            if not (m1 and m2):
                continue
            d = win32util.bmp_difference_metric(
                self.out_dir / m1["file"], self.out_dir / m2["file"])
            motion_map = d.get("diff_ratio", 1.0) if d.get("comparable") else 1.0
            self.log("map_evidence", attempt=attempt,
                     motion_in_map=round(motion_map, 4), full=m2["full"])
            # The interactive map is NOT static like the loading map: it has an
            # animated cursor/icons (motion about 0.15 versus 0.005 in
            # loading). The real discriminator is motion well below gameplay
            # (0.6) AND a strong sepia brightness drop from gameplay.
            sepia_drop = pre is not None and m2["full"] < pre["full"] * 0.7
            if motion_map < 0.3 and sepia_drop:
                self.log("DONE_full_sequence", attempts=attempt)
                opened = True
                break
            time.sleep(4.0)  # wait before the next real retry
        if not opened:
            self.log("FAIL_map_never_opened")
            return False
        return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runtime", default=str(bench_boot.DEFAULT_RUNTIME))
    ap.add_argument("--timeout-boot", type=float, default=240.0)
    ap.add_argument("--skip-map", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    local = json.loads((Path(__file__).parent / "local.json").read_text(encoding="utf-8"))
    out = Path(args.out) if args.out else \
        Path(__file__).parent / "results" / f"bootstrap_{time.strftime('%H%M%S')}"
    boot = Bootstrap(out, skip_map=args.skip_map)
    report = boot.run(Path(args.runtime), local["game"],
                      timeout_boot=args.timeout_boot)
    print("\nRESULTADO:", "OK" if report["ok"] else "FAIL")
    enf = report["enforcer"]
    print(f"steals={enf['eden_fg_count']} vis_primary={enf['vis_primary_s']:.2f}s "
          f"events={len(report['events'])}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
