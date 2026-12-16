#!/usr/bin/env python3
"""knowledge_bootstrap.py — install the knowledge base from a bundle.

On branches where docs/knowledge-base/ is not committed as loose files (main),
the repo carries a single ``knowledge_bundle*.zip`` at the root instead.
This script extracts it into ``docs/knowledge-base/`` so agents get the same
layout as on ``full``.

Usage:
    python docs/knowledge-base/scripts/knowledge_bootstrap.py [bundle.zip]

With no argument it picks the newest ``knowledge_bundle*.zip`` at the
repo root. Safe to re-run: it overwrites files present in the bundle
but does NOT delete docs/knowledge-base/ files that are absent from it (a public
bundle installed over a full checkout leaves the private tables in
place; remove docs/knowledge-base/ manually for a clean public install).
"""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEST = ROOT / "docs" / "knowledge-base"


def pick_bundle() -> Path | None:
    candidates = []
    for base in (ROOT / "docs" / "knowledge-base", ROOT):
        if base.is_dir():
            candidates.extend(base.glob("knowledge_bundle*.zip"))
    candidates = sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def main() -> int:
    bundle = Path(sys.argv[1]) if len(sys.argv) > 1 else pick_bundle()
    if bundle is None or not bundle.is_file():
        print("error: no knowledge_bundle*.zip found at repo root or docs/knowledge-base", file=sys.stderr)
        return 1

    with zipfile.ZipFile(bundle) as zf:
        names = zf.namelist()
        if not any(n.startswith("docs/knowledge-base/") for n in names):
            print(f"error: {bundle} does not contain a docs/knowledge-base/ tree",
                  file=sys.stderr)
            return 1
        zf.extractall(ROOT)

    count = sum(1 for n in names if not n.endswith("/"))
    print(f"installed {count} files from {bundle.name} -> {DEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
