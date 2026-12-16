#!/usr/bin/env python3
"""Write guard: enforce file classification before mutating operations.

Agents and tools must check a path before writing, deleting, renaming or
installing into it. Policy:

  dump        -> block (read-only game reference, never written)
  installed   -> block unless --allow-installed (load dirs, .data2)
  temporary   -> allow with warning
  generated   -> allow (backups, merge outputs)
  work        -> allow
  unknown     -> allow with warning (outside known roots; confirm intent)

Usage:
  python projects/utils/write_guard.py <path> [--op write|delete|rename|install]
  python projects/utils/write_guard.py <path> --allow-installed

Exit 0 = allowed, 3 = blocked, 2 = usage error. JSON on stdout.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fileclass import classify  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--op", default="write",
                    choices=["write", "delete", "rename", "install"])
    ap.add_argument("--allow-installed", action="store_true")
    args = ap.parse_args()

    cls = classify(args.path)
    verdict = "allow"
    reason = ""
    if cls == "dump":
        verdict, reason = "block", "dump is read-only game reference; use a project/work path"
    elif cls == "installed" and not args.allow_installed:
        verdict, reason = "block", "installed path (load dir / mirror db); deploy through the proper installer, not direct writes"
    elif cls == "temporary":
        reason = "temporary path; ensure this is intentional scratch space"
    elif cls == "unknown":
        reason = "unclassified path outside known roots; verify intent"

    print(json.dumps({"path": args.path, "class": cls, "op": args.op,
                      "verdict": verdict, "reason": reason}, ensure_ascii=False))
    return 3 if verdict == "block" else 0


if __name__ == "__main__":
    sys.exit(main())
