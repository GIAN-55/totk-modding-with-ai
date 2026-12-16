#!/usr/bin/env python3
"""File classification for the modding environment (stdlib only).

Classes: dump (read-only game reference), work (editable project files),
generated (build outputs, backups, merge results), temporary (test
results, scratch), installed (deployed into a load dir or mirror),
unknown (outside known roots).

Usage: python projects/utils/fileclass.py <path> [<path> ...]
Prints JSON lines: {"path": ..., "class": ...}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def classify(path: str) -> str:
    s = str(path).replace("\\", "/")
    low = s.lower()
    parts = [p.lower() for p in Path(low).parts]

    # Read-only game dump and dump extracts.
    if "totk-dump" in low or "_dump" in low or "/dump/" in low:
        return "dump"
    # Installed: emulator load dirs and TKMM mirror databases.
    if "/load/" in low or "contents/" in parts or ".data2" in parts:
        return "installed"
    # Generated: backups, merge outputs, build artifacts, test results.
    if "_backup" in parts or any("_backup" in p for p in parts) or low.endswith("/merged") or "/merged/" in low:
        return "generated"
    if "tests/results" in low or "/__pycache__/" in low or "/bin/" in low or "/obj/" in low or "/dist/" in low:
        return "generated" if "tests/results" not in low else "temporary"
    # Temporary: test results and OS temp.
    if "tests/results" in low or "/temp/" in low or "/tmp/" in low or "/appdata/local/temp/" in low:
        return "temporary"
    # Work: anything inside this repository (projects, tools, docs, test cases).
    try:
        Path(s).resolve().relative_to(ROOT)
        return "work"
    except (ValueError, OSError):
        pass
    return "unknown"


def main() -> int:
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: fileclass.py <path> [...]"}))
        return 2
    for arg in sys.argv[1:]:
        print(json.dumps({"path": arg, "class": classify(arg)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
