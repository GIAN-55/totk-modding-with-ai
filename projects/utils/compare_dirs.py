#!/usr/bin/env python3
"""Compare two directories recursively. JSON report on stdout.

Usage: python projects/utils/compare_dirs.py <dirA> <dirB>
Exit 0 when identical, 1 when differences found, 2 on error.
Report: {"identical": bool, "only_a": [...], "only_b": [...], "differ": [...],
         "counts": {"a": n, "b": n}}
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def snapshot(root: Path) -> dict[str, str]:
    out = {}
    for f in sorted(root.rglob("*")):
        if f.is_file():
            rel = f.relative_to(root).as_posix()
            out[rel] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def main() -> int:
    if len(sys.argv) != 3:
        print(json.dumps({"error": "usage: compare_dirs.py <dirA> <dirB>"}))
        return 2
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    if not a.is_dir() or not b.is_dir():
        print(json.dumps({"error": "both arguments must be directories"}))
        return 2
    sa, sb = snapshot(a), snapshot(b)
    only_a = sorted(set(sa) - set(sb))
    only_b = sorted(set(sb) - set(sa))
    differ = sorted(k for k in set(sa) & set(sb) if sa[k] != sb[k])
    identical = not only_a and not only_b and not differ
    print(json.dumps({
        "identical": identical,
        "only_a": only_a[:200], "only_b": only_b[:200], "differ": differ[:200],
        "counts": {"a": len(sa), "b": len(sb),
                   "only_a": len(only_a), "only_b": len(only_b), "differ": len(differ)},
    }, indent=2))
    return 0 if identical else 1


if __name__ == "__main__":
    sys.exit(main())
