#!/usr/bin/env python3
"""Eden process/window management for the non-intrusive test environment.

Enforcement engine: a thread that every ~25 ms forces process windows to the
target position/size (or hides them in logic mode), never activating them.
Honest metrics: visibility timeline, focus events with timestamps, accumulated
visible time and monitor placement.

See tutorial.md. The goal is that the user does not notice Eden running.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import subprocess
import threading
import time
from pathlib import Path

from win32util import enum_windows_for_pid, foreground_window, user32

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
HWND_BOTTOM = -1

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SW_SHOWMINNOACTIVE = 7
GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
STARTF_USESHOWWINDOW = 0x1
STARTF_USEPOSITION = 0x4

DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
NORMAL_PRIORITY_CLASS = 0x00000020
IDLE_PRIORITY_CLASS = 0x00000040
PROCESS_SET_INFORMATION = 0x0200
PROCESS_QUERY_INFORMATION = 0x0400

MONITOR_DEFAULTTONEAREST = 2


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD), ("szDevice", ctypes.c_wchar * 32)]


def list_monitors() -> list[dict]:
    """Enumerate monitors: device, full rect and work area."""
    MONITORENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC,
                                         ctypes.POINTER(wt.RECT), wt.LPARAM)
    mons = []

    @MONITORENUMPROC
    def cb(hmon, hdc, lprect, lparam):
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(MONITORINFOEXW)
        user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
        mons.append({
            "device": mi.szDevice,
            "primary": bool(mi.dwFlags & 1),
            "rect": [mi.rcMonitor.left, mi.rcMonitor.top, mi.rcMonitor.right, mi.rcMonitor.bottom],
            "work": [mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom],
        })
        return True

    user32.EnumDisplayMonitors(0, 0, cb, 0)
    return mons


def find_vscode_monitor() -> dict | None:
    """Monitor containing the main VS Code window."""
    WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    result: list[dict] = []

    @WNDENUMPROC
    def cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        if "Visual Studio Code" in buf.value and "Extension Development Host" not in buf.value:
            hmon = user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
            mi = MONITORINFOEXW()
            mi.cbSize = ctypes.sizeof(MONITORINFOEXW)
            user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
            result.append({
                "device": mi.szDevice,
                "rect": [mi.rcMonitor.left, mi.rcMonitor.top, mi.rcMonitor.right, mi.rcMonitor.bottom],
                "work": [mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom],
            })
            return False  # the first one is enough
        return True

    user32.EnumWindows(cb, 0)
    return result[0] if result else None


def target_rect_on_monitor(mon: dict, width: int = 464, height: int = 254,
                           margin: int = 8) -> list[int]:
    """Bottom-right corner of the chosen monitor work area."""
    work = mon["work"]
    x1 = work[2] - width - margin
    y1 = work[3] - height - margin
    return [x1, y1, x1 + width, y1 + height]


def choose_target_monitor() -> dict:
    """Preference: VS Code monitor, then non-primary monitor, then primary."""
    vsc = find_vscode_monitor()
    if vsc:
        return vsc
    mons = list_monitors()
    for m in mons:
        if not m["primary"]:
            return m
    return mons[0] if mons else {"work": [0, 0, 1280, 760], "device": "fallback"}


def set_process_priority(pid: int, priority_class: int = BELOW_NORMAL_PRIORITY_CLASS) -> bool:
    handle = ctypes.windll.kernel32.OpenProcess(PROCESS_SET_INFORMATION | PROCESS_QUERY_INFORMATION,
                                                False, pid)
    if not handle:
        return False
    ok = ctypes.windll.kernel32.SetPriorityClass(handle, priority_class)
    ctypes.windll.kernel32.CloseHandle(handle)
    return bool(ok)


def get_process_priority(pid: int) -> int:
    handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_INFORMATION, False, pid)
    if not handle:
        return -1
    pc = ctypes.windll.kernel32.GetPriorityClass(handle)
    ctypes.windll.kernel32.CloseHandle(handle)
    return pc


class WindowEnforcer:
    """Force process windows to a target rectangle (or hide them).

    Metrics:
      - vis_events: first visible appearance of each hwnd (t, rect, title).
      - fg_events: every system foreground-window change.
      - vis_time_s / vis_primary_s: accumulated time with any window visible,
        total and on the primary monitor.
      - enforce_count: applied position corrections.
      - eden_fg_count: times an Eden window reached the foreground.
    """

    def __init__(self, pid: int, mode: str = "visual",
                 target: list[int] | None = None, interval: float = 0.025,
                 primary_right: int = 1280):
        self.pid = pid
        self.mode = mode  # "visual" | "logic"
        self.target = target  # [x1,y1,x2,y2] o None (logic)
        self.interval = interval
        self.primary_right = primary_right
        self.vis_events: list[dict] = []
        self.fg_events: list[dict] = []
        self.vis_time_s = 0.0
        self.vis_primary_s = 0.0
        self.enforce_count = 0
        self.hidden_count = 0
        self.bottom_count = 0
        self.eden_fg_count = 0
        self._seen: set[int] = set()
        self._eden_hwnds: set[int] = set()
        self._resized: set[int] = set()
        self._main_hwnd: int = 0
        self._main_area: int = 0
        self.yielded = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._t0 = 0.0
        self._last_fg_hwnd = None
        self._last_good_fg = None
        self.fg_repairs = 0

    def start(self):
        self._t0 = time.perf_counter()
        fg = foreground_window()
        self._last_fg_hwnd = fg["hwnd"]
        self._last_good_fg = fg["hwnd"]  # pre-launch foreground = restore target
        self.fg_events.append({"t": 0.0, "hwnd": fg["hwnd"], "pid": fg["pid"],
                               "title": "INITIAL:" + fg["title"][:60]})
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def yield_control(self) -> None:
        """User handoff: enforcement stops acting. The window remains where it is
        and the user can move/resize/use it without the harness fighting them.
        Foundation for interaction modes 3-4."""
        self.yielded = True

    def resume_control(self) -> None:
        """Resume enforcement after a handoff."""
        self.yielded = False

    def _repair_foreground(self) -> None:
        """Best-effort: hand foreground back to the last non-Eden window.

        Eden/Qt can activate itself at startup despite NOACTIVATE flags.
        SetForegroundWindow is privilege-restricted, so attach this thread
        to the foreground thread's input queue first (standard workaround).
        The steal is still counted honestly in eden_fg_count; this only
        reduces how long the user actually loses focus.
        """
        target = self._last_good_fg
        if not target or not user32.IsWindow(wt.HWND(target)):
            return
        try:
            u32 = user32
            k32 = ctypes.windll.kernel32
            my_tid = k32.GetCurrentThreadId()
            # Attach to the CURRENT foreground thread's input queue (the
            # standard SetForegroundWindow workaround). Attaching to the
            # target window's thread does NOT satisfy the check and the
            # call silently fails (observed: fg_repairs stayed 0 while
            # eden_fg_count grew).
            cur_fg = foreground_window()
            fg_tid = u32.GetWindowThreadProcessId(cur_fg["hwnd"], None)
            if not fg_tid or fg_tid == my_tid:
                return
            attached = u32.AttachThreadInput(my_tid, fg_tid, True)
            try:
                for _ in range(5):
                    if u32.SetForegroundWindow(wt.HWND(target)):
                        self.fg_repairs += 1
                        return
                    time.sleep(0.05)
            finally:
                if attached:
                    u32.AttachThreadInput(my_tid, fg_tid, False)
        except Exception:
            pass

    def _loop(self):
        last_tick = time.perf_counter()
        while not self._stop.is_set():
            now = time.perf_counter()
            t = now - self._t0
            dt = now - last_tick
            last_tick = now
            # system focus
            fg = foreground_window()
            if fg["hwnd"] != self._last_fg_hwnd:
                is_eden = fg["pid"] == self.pid or fg["hwnd"] in self._eden_hwnds
                self.fg_events.append({"t": round(t, 3), "hwnd": fg["hwnd"],
                                       "pid": fg["pid"], "title": fg["title"][:70],
                                       "eden": is_eden})
                if is_eden:
                    self.eden_fg_count += 1
                    self._repair_foreground()
                else:
                    self._last_good_fg = fg["hwnd"]
                self._last_fg_hwnd = fg["hwnd"]
            if self.yielded:
                # active handoff: keep recording focus but do not touch windows
                time.sleep(self.interval)
                continue
            # process windows
            any_vis = False
            any_vis_primary = False
            for w in enum_windows_for_pid(self.pid):
                self._eden_hwnds.add(w["hwnd"])
                if not w["visible"]:
                    continue
                width = w["rect"][2] - w["rect"][0]
                height = w["rect"][3] - w["rect"][1]
                # Note: minimized windows report a small rectangle at (-32000,-32000),
                # so restore them BEFORE applying the size filter.
                if w["iconic"]:
                    if self.mode == "visual" and self.target and width >= 50 \
                       and self._is_main_candidate(w):
                        # they are born minimized with SW_SHOWMINNOACTIVE. Position BEFORE
                        # restoring: restoring first leaves them briefly at
                        # the default position (primary monitor).
                        tr = self.target
                        user32.SetWindowPos(
                            wt.HWND(w["hwnd"]), 0,
                            tr[0], tr[1], tr[2] - tr[0], tr[3] - tr[1],
                            SWP_NOACTIVATE | SWP_NOZORDER)
                        user32.ShowWindow(wt.HWND(w["hwnd"]), SW_SHOWNOACTIVATE)
                        self.enforce_count += 1
                        w["iconic"] = False
                    elif self.mode == "logic":
                        continue  # minimized is already out of view
                if width < 50 or height < 30:
                    continue  # Qt message/invisible windows
                if w["hwnd"] not in self._seen:
                    self._seen.add(w["hwnd"])
                    self.vis_events.append({"t": round(t, 3), "hwnd": w["hwnd"],
                                            "rect": list(w["rect"]), "title": w["title"][:50],
                                            "iconic": w["iconic"]})
                if self.mode == "logic":
                    user32.ShowWindow(wt.HWND(w["hwnd"]), SW_HIDE)
                    self.hidden_count += 1
                    continue
                # visual: only the main game window remains visible; splash/loading/
                # auxiliary dialogs are hidden so they never flash on the
                # primary monitor during boot.
                if not self._is_main_candidate(w):
                    if not w["iconic"]:
                        user32.ShowWindow(wt.HWND(w["hwnd"]), SW_HIDE)
                        self.hidden_count += 1
                    continue
                any_vis = True
                cx = (w["rect"][0] + w["rect"][2]) / 2
                if 0 <= cx < self.primary_right:
                    any_vis_primary = True
                if self.target and not w["iconic"]:
                    tr = self.target
                    cur = w["rect"]
                    # WS_EX_NOACTIVATE + WS_EX_TOOLWINDOW: the window
                    # cannot be activated by clicks and stays out of
                    # the taskbar and alt-tab, so user input elsewhere
                    # on the PC cannot reach the game and the window
                    # cannot be raised into view. Programmatic
                    # SetForegroundWindow by the app may still fire;
                    # _repair_foreground covers that case.
                    try:
                        hwnd = wt.HWND(w["hwnd"])
                        ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
                        want = ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
                        if ex != want:
                            user32.SetWindowLongPtrW(
                                hwnd, GWL_EXSTYLE, want)
                    except Exception:
                        pass
                    # Position only, not size: Qt imposes a minimum height on the main
                    # window (about 318 px), and fighting the resize never
                    # converges (measured: endless thousands of corrections).
                    if abs(cur[0] - tr[0]) > 4 or abs(cur[1] - tr[1]) > 4:
                        user32.SetWindowPos(
                            wt.HWND(w["hwnd"]), 0,
                            tr[0], tr[1], 0, 0,
                            SWP_NOACTIVATE | SWP_NOZORDER | SWP_SHOWWINDOW | SWP_NOSIZE)
                        self.enforce_count += 1
                    # resize once when the position is already stable
                    if w["hwnd"] not in self._resized and \
                       abs(cur[0] - tr[0]) <= 4 and abs(cur[1] - tr[1]) <= 4 and \
                       (cur[2] - cur[0]) > (tr[2] - tr[0]):
                        user32.SetWindowPos(
                            wt.HWND(w["hwnd"]), 0,
                            0, 0, tr[2] - tr[0], tr[3] - tr[1],
                            SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOMOVE)
                        self._resized.add(w["hwnd"])
                    # keep the test window BEHIND everything else: Eden/Qt
                    # can raise itself at startup despite NOACTIVATE flags,
                    # and an intermittent foreground flash was observed.
                    # HWND_BOTTOM + NOACTIVATE re-sinks it every tick.
                    user32.SetWindowPos(
                        wt.HWND(w["hwnd"]), HWND_BOTTOM,
                        0, 0, 0, 0,
                        SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE)
                    self.bottom_count += 1
            if any_vis:
                self.vis_time_s += dt
            if any_vis_primary:
                self.vis_primary_s += dt
            time.sleep(self.interval)

    def _is_main_candidate(self, w: dict) -> bool:
        """Main game window heuristic.

        The real emulator window is titled 'Eden Nightly | ...'; it always
        wins and replaces the provisional candidate. Until it appears, use
        the largest-area window (the initial splash) so nothing is left visible.
        """
        width = w["rect"][2] - w["rect"][0]
        height = w["rect"][3] - w["rect"][1]
        area = width * height
        # Only the actual emulator window ('Eden Nightly | ...') deserves to be
        # shown. The loading splash and auxiliary windows are NOT candidates:
        # hiding them is exactly what prevents boot flashes.
        if "eden nightly" in w["title"].lower():
            if self._main_hwnd != w["hwnd"]:
                self._main_hwnd = w["hwnd"]
                self._main_area = area
            return True
        return False

    def summary(self) -> dict:
        return {
            "vis_time_s": round(self.vis_time_s, 2),
            "vis_primary_s": round(self.vis_primary_s, 2),
            "n_windows_seen": len(self._seen),
            "enforce_count": self.enforce_count,
            "hidden_count": self.hidden_count,
            "bottom_count": self.bottom_count,
            "eden_fg_count": self.eden_fg_count,
            "fg_repairs": self.fg_repairs,
            "first_vis": self.vis_events[0] if self.vis_events else None,
            "eden_fg_events": [e for e in self.fg_events if e.get("eden")],
        }


def launch_eden(runtime: Path, game: str, mode: str = "visual",
                show_mode: int | None = None,
                priority: int = NORMAL_PRIORITY_CLASS,
                enforcer_interval: float = 0.025) -> tuple[subprocess.Popen, WindowEnforcer]:
    """Launch eden -g game with enforcement active from t=0.

    visual mode: fixed small window on the VS Code monitor.
    logic mode: windows hidden as soon as they appear.
    """
    runtime = Path(runtime)
    if not (runtime / "user").is_dir():
        raise RuntimeError(f"portable user/ does not exist in {runtime}; aborted "
                           "(without portable mode Eden would write to %APPDATA%)")
    mon = choose_target_monitor()
    target = target_rect_on_monitor(mon) if mode == "visual" else None
    kw = {"cwd": str(runtime), "creationflags": DETACHED, "close_fds": True}
    if show_mode is not None:
        si = subprocess.STARTUPINFO()
        si.dwFlags = STARTF_USESHOWWINDOW
        si.wShowWindow = show_mode
        if target:
            si.dwFlags |= STARTF_USEPOSITION
            si.dwX = target[0]
            si.dwY = target[1]
        kw["startupinfo"] = si
    proc = subprocess.Popen([str(runtime / "eden.exe"), "-g", str(game)], **kw)
    if priority:
        set_process_priority(proc.pid, priority)
    enf = WindowEnforcer(proc.pid, mode=mode, target=target,
                         interval=enforcer_interval)
    enf.start()
    enf.monitor_info = mon  # type: ignore[attr-defined]
    return proc, enf
