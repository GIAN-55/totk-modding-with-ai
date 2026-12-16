#!/usr/bin/env python3
"""Unit tests for projects/utils/fileclass.py. Self-asserting; exit 0 on success."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FC = ROOT / "projects" / "utils" / "fileclass.py"
FAILED = []

CASES = [
    ("C:/dump/totk/game/Pack/Actor/X.pack.zs", "dump"),
    ("totk-dump/romfs/UI/icon.bntx", "dump"),
    ("C:/emu/load/0100F2C0115B6000/romfs/mod/file.byml", "installed"),
    ("tools/tkmm-ai-env/.data2/contents/abc/mod.bin", "installed"),
    ("projects/mymod/romfs/file.byml", "work"),
    ("tools/eden-ai-env/oracle.py", "work"),
    ("tests/results/run1/manifest.json", "temporary"),
    ("C:/tmp/scratch/out.tkcl", "temporary"),
    ("C:/Users/x/mods/project_backup/file.byml", "generated"),
    ("C:/out/Merged/romfs/x.byml", "generated"),
    ("C:/random/path/file.txt", "unknown"),
]


def main() -> int:
    for path, expected in CASES:
        proc = subprocess.run([sys.executable, str(FC), path],
                              capture_output=True, text=True)
        got = json.loads(proc.stdout.strip())["class"]
        if got == expected:
            print(f"  ok   {path} -> {got}")
        else:
            FAILED.append(path)
            print(f"  FAIL {path}: expected {expected}, got {got}")
    if FAILED:
        print(f"FAILED: {FAILED}")
        return 1
    print("all fileclass tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
