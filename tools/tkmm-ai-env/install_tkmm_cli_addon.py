#!/usr/bin/env python3
"""Install the official tkvsc-tkmm-cli VS Code addon from upstream source.

The addon is not published on the VS Code marketplace. This script fetches
BladesawStudios/tkvsc-addons (shallow clone into a temp dir), builds the
tkmm-cli extension with npm + esbuild, and installs it into the user's VS
Code extensions directory as an unpacked extension. It never modifies an
existing installation unless --force is passed, and it never touches the
TKMM mirror itself.

Requires: git, node + npm on PATH. VS Code must be closed or restarted
afterwards for the extension to activate.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO_URL = "https://github.com/BladesawStudios/tkvsc-addons.git"
ADDON_DIR = "tkmm-cli"
EXT_SUBDIR = "bladesawstudios.tkvsc-tkmm-cli"
# Pinned upstream ref. Update deliberately after reviewing upstream changes.
PINNED_REF = "main"

COPY_ITEMS = [
    "package.json", "LICENSE", "README.md", "dist", "bin", "icons",
    "docs", "api_usage", "esbuild.js", "tsconfig.json",
]


def run(cmd: list[str], cwd: Path | None = None) -> None:
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


def extensions_dir() -> Path:
    return Path(os.environ.get("USERPROFILE", Path.home())) / ".vscode" / "extensions"


def installed_version(ext_root: Path) -> str | None:
    candidates = sorted(ext_root.glob(f"{EXT_SUBDIR}-*"), reverse=True)
    for cand in candidates:
        pkg = cand / "package.json"
        if pkg.is_file():
            try:
                return json.loads(pkg.read_text(encoding="utf-8"))["version"]
            except Exception:
                return cand.name.rsplit("-", 1)[-1]
    return None


def fetch_source(work: Path) -> Path:
    clone = work / "tkvsc-addons"
    run(["git", "clone", "--depth", "1", "--branch", PINNED_REF, REPO_URL, str(clone)])
    addon = clone / ADDON_DIR
    if not (addon / "package.json").is_file():
        raise RuntimeError(f"addon source not found at {addon}")
    return addon


def build(addon: Path) -> None:
    run(["npm", "ci", "--no-audit", "--no-fund"], cwd=addon)
    run(["node", "esbuild.js"], cwd=addon)
    if not (addon / "dist" / "extension.js").is_file():
        raise RuntimeError("build did not produce dist/extension.js")


def install(addon: Path, ext_root: Path, force: bool) -> Path:
    with open(addon / "package.json", encoding="utf-8") as f:
        version = json.load(f)["version"]
    target = ext_root / f"{EXT_SUBDIR}-{version}"
    if target.exists():
        if force:
            shutil.rmtree(target)
        else:
            print(f"Already installed: {target}")
            return target
    target.mkdir(parents=True)
    for item in COPY_ITEMS:
        src = addon / item
        if not src.exists():
            continue
        dst = target / item
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
    print(f"Installed: {target}")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="report install status without installing")
    parser.add_argument("--force", action="store_true", help="reinstall even if the same version exists")
    parser.add_argument("--ext-dir", type=Path, default=None, help="override VS Code extensions dir")
    args = parser.parse_args()

    ext_root = args.ext_dir or extensions_dir()
    if args.check:
        ver = installed_version(ext_root)
        if ver:
            print(json.dumps({"installed": True, "version": ver, "path": str(ext_root)}))
            return 0
        print(json.dumps({"installed": False, "path": str(ext_root)}))
        return 1

    for tool in ("git", "npm", "node"):
        if shutil.which(tool) is None:
            print(f"error: {tool} not found on PATH", file=sys.stderr)
            return 2

    with tempfile.TemporaryDirectory(prefix="tkmm-cli-addon-") as tmp:
        addon = fetch_source(Path(tmp))
        build(addon)
        install(addon, ext_root, args.force)

    print("Done. Restart VS Code (or run 'Developer: Reload Window') to activate.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
