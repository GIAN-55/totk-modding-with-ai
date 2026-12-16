#!/usr/bin/env python3
"""Unit tests for projects/utils/write_guard.py. Self-asserting; exit 0 on success."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WG = ROOT / "projects" / "utils" / "write_guard.py"
FAILED = []

CASES = [
    ("C:/dump/game/file.byml", [], 3, "block"),
    ("tools/tkmm-ai-env/.data2/contents/x/m.bin", ["--op", "install"], 3, "block"),
    ("tools/tkmm-ai-env/.data2/contents/x/m.bin", ["--op", "install", "--allow-installed"], 0, "allow"),
    ("projects/mymod/romfs/a.byml", ["--op", "write"], 0, "allow"),
    ("tests/results/r/manifest.json", ["--op", "write"], 0, "allow"),
    ("C:/random/path/file.txt", ["--op", "write"], 0, "allow"),
]


def main() -> int:
    for path, extra, want_code, want_verdict in CASES:
        proc = subprocess.run([sys.executable, str(WG), path, *extra],
                              capture_output=True, text=True)
        out = json.loads(proc.stdout)
        ok = proc.returncode == want_code and out["verdict"] == want_verdict
        print(("  ok  " if ok else "  FAIL") + f" {path} {extra} -> {out['verdict']} (exit {proc.returncode})")
        if not ok:
            FAILED.append(path)
    if FAILED:
        print("FAILED:", FAILED)
        return 1
    print("all write_guard tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
