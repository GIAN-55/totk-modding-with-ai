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
import re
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
# eden_log.txt milestone oracle (deterministic, structural)
# ---------------------------------------------------------------------------

class EdenLog:
    """Watches runtime/user/log/eden_log.txt for boot milestones.

    Eden rotates/truncates the log at launch, so scanning is anchored on
    the fresh 'Eden Version' banner of THIS run; bytes belonging to a
    previous session are ignored. The file also buffers writes, so a
    quiet period is measured by file growth, not by marker absence."""

    BANNER = "Eden Version:"
    MARKERS = {
        "romfs_patch": "PatchRomFS: Patching RomFS",
        "audio1": "ADSP_RenderStream-1",
        "save_open": "OpenSaveDataFileSystem",
        "game_running": "ResolveCallerProgramId",
        "notify_running": "NotifyRunning",
    }
    # Boot has TWO ResolveCallerProgramId signals (user-verified
    # 2026-12-15): a burst when the game finishes loading and shows the
    # TITLE screen, then the same warning REPEATED every ~40 emulated
    # seconds once the game is actually in gameplay. Title != gameplay:
    # gameplay is confirmed by two occurrences >= RCPI_GAP emulated
    # seconds apart. Worst-case fallback stays visual (Link on screen).
    RCPI_GAP = 20.0
    RCPI_RE = re.compile(
        r"\[\s*(\d+(?:\.\d+)?)\][^\n]*ResolveCallerProgramId")

    def __init__(self, runtime: Path):
        self.path = Path(runtime) / "user" / "log" / "eden_log.txt"
        self._size = 0
        self._buf = ""
        self._anchored = False
        self._last_growth = time.perf_counter()
        self.markers: dict[str, float] = {}
        self.rcpi_times: list[float] = []

    @property
    def title_t(self) -> float | None:
        """Emulated time of the first ResolveCallerProgramId burst
        (game loaded, title screen)."""
        return self.rcpi_times[0] if self.rcpi_times else None

    @property
    def gameplay_t(self) -> float | None:
        """Emulated time of the occurrence that confirmed gameplay
        (a repeat >= RCPI_GAP after the previous one), else None."""
        for a, b in zip(self.rcpi_times, self.rcpi_times[1:]):
            if b - a >= self.RCPI_GAP:
                return b
        return None

    @property
    def gameplay_confirmed(self) -> bool:
        return self.gameplay_t is not None

    def _read_new(self) -> str:
        try:
            st = self.path.stat()
        except OSError:
            return ""
        if st.st_size < self._size:  # rotated or truncated: resync
            self._size = 0
            self._buf = ""
            self._anchored = False
        if st.st_size == self._size:
            return ""
        try:
            with self.path.open("rb") as f:
                f.seek(self._size)
                data = f.read()
        except OSError:
            return ""
        self._size = st.st_size
        self._last_growth = time.perf_counter()
        return data.decode("utf-8", errors="replace")

    def poll(self) -> None:
        text = self._read_new()
        if not text:
            return
        self._buf += text
        idx = self._buf.rfind(self.BANNER)
        if idx >= 0:
            self._buf = self._buf[idx:]
            self._anchored = True
        if not self._anchored:
            return
        now = time.perf_counter()
        for name, needle in self.MARKERS.items():
            if name not in self.markers and needle in self._buf:
                self.markers[name] = now
        for m in self.RCPI_RE.finditer(text):
            self.rcpi_times.append(float(m.group(1)))
        if len(self._buf) > 1_000_000:
            self._buf = self._buf[-200_000:]

    def quiet_for(self) -> float:
        """Seconds since the log file last grew (buffering-aware stall
        signal: the guest may be alive while writes are pending)."""
        return time.perf_counter() - self._last_growth

    def wait(self, name: str, timeout: float,
             stall_timeout: float | None = None) -> str:
        """Block until marker `name` appears. Returns 'ok', 'timeout' or
        'stall' (log went quiet for stall_timeout while anchored)."""
        deadline = time.perf_counter() + timeout
        while time.perf_counter() < deadline:
            self.poll()
            if name in self.markers:
                return "ok"
            if (stall_timeout is not None and self._anchored
                    and self.quiet_for() > stall_timeout):
                return "stall"
            time.sleep(0.5)
        self.poll()
        return "ok" if name in self.markers else "timeout"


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
        self.markers: dict = {}  # eden_log milestones seen this run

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
        from gdbutil import RSP, patch_gdbstub
        from oracle import RecontinuingGuard
        patch_gdbstub(runtime, on=True)

        server = DSUServer(port=26760)
        server.start()
        self.log("dsu_up")

        proc, enf = edenwin.launch_eden(
            runtime, game, mode="visual",
            show_mode=edenwin.SW_SHOWMINNOACTIVE)
        self.log("eden_launched", pid=proc.pid)
        report: dict = {"pid": proc.pid, "ok": False}
        g = guard = None
        try:
            g = RSP(timeout_conn=40)
            g.cont()
            guard = RecontinuingGuard(
                g, connect=lambda: RSP(timeout_conn=40)).start()
            ok = self._sequence(proc, server, timeout_boot, Path(runtime),
                                rsp=g)
            report["ok"] = ok
            report["markers"] = self.markers
        finally:
            if guard is not None:
                guard.stop()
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

    def _sequence(self, proc, server: DSUServer, timeout_boot: float,
                  runtime: Path, rsp) -> bool:
        # GDB+log-driven boot: no pixel gates. Eden emits TWO
        # ResolveCallerProgramId signals: a burst when the game finishes
        # loading (TITLE screen) and the same warning REPEATED ~every 40
        # emulated seconds once gameplay starts. Title is NOT gameplay:
        # the loop keeps driving A (title -> save select -> load) until
        # BOTH the gdb player chain resolves AND the log confirms the
        # repeat pattern. Without the stub, the log repeat alone decides.
        # Extra A presses are harmless (jump/action in-game).
        from oracle import Oracle
        use_gdb = rsp is not None
        oracle = Oracle(rsp) if use_gdb else None
        if oracle is not None:
            try:
                oracle.resolve_textseg()
            except Exception:
                pass
        log = EdenLog(runtime)  # live milestone oracle (see EdenLog)
        hwnd = self.game_hwnd(proc.pid)

        deadline = self.t() + timeout_boot
        last_a = -10.0
        a_count = 0
        fb = None
        while self.t() < deadline:
            log.poll()
            if oracle is not None:
                try:
                    if not oracle.textseg:
                        oracle.resolve_textseg()
                    fb = oracle.walk_player_chain(retries=1, wait=0.1,
                                                   log=lambda m: None)
                except Exception as e:
                    self.log("oracle_error", error=str(e))
            if log.gameplay_confirmed and (fb or not use_gdb):
                break
            if self.t() - last_a >= 6.0 and a_count < 40:
                server.state.tap("a")
                last_a = self.t()
                a_count += 1
                self.log("A_injected", n=a_count)
            time.sleep(2.0)
        log.poll()
        self.markers = dict(log.markers)
        self.markers["rcpi_count"] = len(log.rcpi_times)
        self.markers["title_t"] = log.title_t
        self.markers["gameplay_t"] = log.gameplay_t
        ok = log.gameplay_confirmed and (bool(fb) or not use_gdb)
        if not ok:
            self.log("FAIL_gameplay_timeout", a_presses=a_count,
                     markers=sorted(log.markers),
                     rcpi_count=len(log.rcpi_times),
                     gameplay_confirmed=log.gameplay_confirmed)
            return False
        self.log("gameplay_detected",
                 channel="gdb+log" if use_gdb else "log",
                 final_base=hex(fb) if fb else None,
                 title_t=log.title_t, gameplay_t=log.gameplay_t,
                 a_presses=a_count, t=round(self.t(), 1))
        if hwnd is not None:
            self.capture(hwnd, "gameplay_evidence")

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
