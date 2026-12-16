#!/usr/bin/env python3
"""Apply UI visibility policies to windows and processes (Windows only).

Generic helper for any tool with a UI or terminal window: VS Code, Eden,
GUI editors, consoles. Policy is data (JSON), applied after launch so the
user is not interrupted by focus-stealing or oversized windows.

Policy fields (all optional):
  position:  [x, y]               top-left corner in screen pixels
  size:      [w, h]               window size in pixels
  state:     "normal" | "minimized" | "noactivate" | "offscreen" | "hidden"
  topmost:   true | false
  priority:  "idle" | "below_normal" | "normal" | "above_normal" | "high"

"noactivate" shows the window without giving it focus.
"offscreen" parks it outside the visible desktop (still running).
"hidden" hides the window entirely (process keeps running).

Usage:
  python tools/tkvsc-aicli-bridge/window_policy.py --pid <pid> --title-contains <text> --policy '{...}'
  python tools/tkvsc-aicli-bridge/window_policy.py --pid <pid> --policy @policy.json

Windows are matched by PID first, then optionally by title substring.
Application is best-effort and retried briefly because windows appear
after process start.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import sys
import time
from pathlib import Path

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SW_SHOWMINNOACTIVE = 7
SWP_NOACTIVATE = 0x0010
SWP_NOZORDER = 0x0004
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2

OFFSCREEN_X = -32000
OFFSCREEN_Y = -32000

PRIORITY = {
    "idle": 0x00000040,          # IDLE_PRIORITY_CLASS
    "below_normal": 0x00004000,  # BELOW_NORMAL_PRIORITY_CLASS
    "normal": 0x00000020,        # NORMAL_PRIORITY_CLASS
    "above_normal": 0x00008000,  # ABOVE_NORMAL_PRIORITY_CLASS
    "high": 0x00000080,          # HIGH_PRIORITY_CLASS
}

EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def _all_windows() -> list[int]:
    found: list[int] = []

    @EnumWindowsProc
    def cb(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    return found


def _windows_for_pid(pid: int) -> list[int]:
    found = []
    for h in _all_windows():
        wpid = wt.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(wpid))
        if wpid.value == pid:
            found.append(h)
    return found


def _title(hwnd: int) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _wait_windows(pid: int | None, title_contains: str | None, timeout: float) -> list[int]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        wins = _all_windows() if pid is None else _windows_for_pid(pid)
        if title_contains:
            wins = [h for h in wins if title_contains.lower() in _title(h).lower()]
        if wins:
            return wins
        time.sleep(0.5)
    return []


def _set_priority(pid: int, name: str) -> bool:
    handle = kernel32.OpenProcess(0x0200 | 0x0400, False, pid)  # SET_INFORMATION | QUERY_LIMITED
    if not handle:
        return False
    try:
        return bool(kernel32.SetPriorityClass(handle, PRIORITY[name]))
    finally:
        kernel32.CloseHandle(handle)


def apply_policy(pid: int | None, policy: dict, title_contains: str | None = None,
                 wait: float = 15.0) -> dict:
    """Apply policy to matching top-level windows. pid=None searches all windows by title."""
    report: dict = {"pid": pid, "matched": 0, "actions": []}

    if pid is not None and policy.get("priority") in PRIORITY:
        ok = _set_priority(pid, policy["priority"])
        report["actions"].append({"priority": policy["priority"], "ok": ok})

    wins = _wait_windows(pid, title_contains, wait)
    report["matched"] = len(wins)
    if not wins:
        report["actions"].append({"error": "no matching visible window found"})
        return report

    state = policy.get("state", "normal")
    pos = policy.get("position")
    size = policy.get("size")
    topmost = policy.get("topmost")

    for hwnd in wins:
        if state == "hidden":
            user32.ShowWindow(hwnd, SW_HIDE)
        elif state == "minimized":
            user32.ShowWindow(hwnd, SW_SHOWMINNOACTIVE)
        elif state == "noactivate":
            user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
        elif state == "offscreen":
            user32.SetWindowPos(hwnd, HWND_NOTOPMOST, OFFSCREEN_X, OFFSCREEN_Y, 0, 0,
                                SWP_NOACTIVATE | SWP_NOZORDER)
        # "normal" or unset: just ensure visible without stealing focus
        elif state == "normal":
            user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)

        if pos or size:
            rect = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            x = pos[0] if pos else rect.left
            y = pos[1] if pos else rect.top
            w = size[0] if size else rect.right - rect.left
            h = size[1] if size else rect.bottom - rect.top
            user32.SetWindowPos(hwnd, HWND_NOTOPMOST, x, y, w, h,
                                SWP_NOACTIVATE | SWP_NOZORDER)

        if topmost is True:
            user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOZORDER)
        elif topmost is False:
            user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOZORDER)

    report["actions"].append({"windows": [str(h) for h in wins], "state": state})
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pid", type=int, default=None,
                        help="process id; omit to search all windows by title")
    parser.add_argument("--title-contains", default=None)
    parser.add_argument("--policy", required=True, help="JSON object or @path/to.json")
    parser.add_argument("--wait", type=float, default=15.0)
    args = parser.parse_args()

    raw = args.policy
    if raw.startswith("@"):
        raw = Path(raw[1:]).read_text(encoding="utf-8")
    policy = json.loads(raw)

    report = apply_policy(args.pid, policy, args.title_contains, args.wait)
    print(json.dumps(report, indent=2))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    sys.exit(main())
