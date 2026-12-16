#!/usr/bin/env python3
"""package_knowledge.py — bundle docs/knowledge-base/ for distribution.

Two scopes:

- ``full`` (default): everything under docs/knowledge-base/, including the
  datasheet CSV export, soundtrack table and hand-verified stats.
  Private use only: bulk game-derived data, never portable to main.
- ``--public``: only the portable subset safe for the public branch:
  markdown indexes plus small hand-curated mechanic tables. Excludes
  everything under ``datasets/`` (bulk or verbatim game-derived data)
  and any ``tables/`` entry that is not a curated JSON table.

Output: ``knowledge_bundle.zip`` (full) or
``knowledge_bundle.public.zip`` at the repo root by default. Both are
gitignored in ``full``; the public zip is the artifact the exporter commits
to ``main`` under ``docs/knowledge-base/`` together with the bootstrap
script.

Usage:
    python docs/knowledge-base/scripts/package_knowledge.py [--public] [--out PATH]
"""

import argparse
import copy
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "docs" / "knowledge-base"

PUBLIC_TABLES = {
    "buttons.json",
    "controls.json",
    "ui_flows.json",
    "languages.json",
    "zonai_devices.json",
    "weapon_fuse_properties.json",
    "cooking_effects.json",
}



def public_index(data: dict) -> dict:
    """Return a self-consistent index for the public subset.

    Bulk datasheet CSVs are omitted from the public zip. The public branch
    carries the source spreadsheet separately under docs/game-data/, so task
    routes point there instead of referencing files that do not exist.
    """
    idx = copy.deepcopy(data)
    spreadsheet = "docs/game-data/Data Spreadsheet for Tears of the Kingdom (1.4.0).xlsx"
    for task in idx.get("tasks", []):
        tables = task.get("tables", [])
        omitted = [rel for rel in tables if rel.startswith("datasets/")]
        if omitted:
            task["tables"] = [rel for rel in tables if not rel.startswith("datasets/")]
            task["external_reference"] = {
                "path": spreadsheet,
                "note": "Bulk datasheet CSVs are omitted from the public knowledge bundle. Consult the spreadsheet or export it locally when exact rows are needed.",
                "omitted_tables": omitted,
            }
    if isinstance(idx.get("files"), dict):
        idx["files"].pop("datasets/", None)
    idx["public_subset"] = {
        "datasets_included": False,
        "bulk_reference": spreadsheet,
        "note": "Markdown files may mention dataset CSVs that exist only in the private full knowledge tree or after a local export.",
    }
    return idx


def iter_files(scope: str):
    for path in sorted(SRC.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(SRC).as_posix()
        if rel.startswith("scripts/"):
            continue
        if scope == "public":
            if rel == "README.md":
                continue
            if rel.startswith("datasets/"):
                continue
            if rel.startswith("tables/") and (
                not rel.endswith(".json")
                or Path(rel).name not in PUBLIC_TABLES
            ):
                continue
        yield path, rel


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--public", action="store_true",
                    help="portable subset only (safe for main)")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    scope = "public" if args.public else "full"
    out = args.out or ROOT / (
        "knowledge_bundle.public.zip" if args.public else "knowledge_bundle.zip")

    files = list(iter_files(scope))
    if not files:
        print("error: docs/knowledge-base/ is empty or missing", file=__import__("sys").stderr)
        return 1

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path, rel in files:
            arcname = f"docs/knowledge-base/{rel}"
            if scope == "public" and rel == "index.json":
                data = json.loads(path.read_text(encoding="utf-8"))
                zf.writestr(arcname, json.dumps(public_index(data), indent=2) + "\n")
            else:
                zf.write(path, arcname)

    size = out.stat().st_size
    print(f"{scope} bundle: {len(files)} files -> {out} ({size / 1024:.0f} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
