#!/usr/bin/env python3
"""Build Tkmm.CLI from upstream source with the merge command patch.

Clones TKMM-Team/Tkmm (pinned ref) into a temp dir, applies
tkmm-merge-cli.patch (adds `mods profiles` and `mods merge <profile> <output>`),
and builds with `dotnet build`. Requires git and a .NET 10 SDK; use
SETUP/setup_dotnet10.py first if none is installed.

Usage:
  python tools/tkmm-ai-env/build_tkmm_cli.py --check     # report SDK status
  python tools/tkmm-ai-env/build_tkmm_cli.py              # build and copy into the external mirror home
  python tools/tkmm-ai-env/build_tkmm_cli.py --dest <dir> # copy exe+dlls to a custom mirror home
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_URL = "https://github.com/TKMM-Team/Tkmm.git"
PINNED_REF = "c51e258e1fbca5a4ffa724307065e03769474655"
PATCH_FILE = Path(__file__).resolve().parent / "tkmm-merge-cli.patch"
TKSHARP_PATCH_FILE = Path(__file__).resolve().parent / "tksharp-byml-verbatim.patch"
from tkmm_paths import tkmm_home

PROJECT = "src/Tkmm.CLI/Tkmm.CLI.csproj"
CONFIG = "Release"


def dotnet_env() -> dict:
    env = dict(os.environ)
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "dotnet10"
    if (local / "dotnet.exe").is_file() and "DOTNET_ROOT" not in env:
        env["DOTNET_ROOT"] = str(local)
        env["PATH"] = str(local) + os.pathsep + env.get("PATH", "")
    return env


def find_dotnet() -> str | None:
    env = dotnet_env()
    for candidate in [str(Path(env.get("DOTNET_ROOT", "")) / "dotnet.exe"), "dotnet"]:
        if candidate != "dotnet" and Path(candidate).is_file():
            return candidate
    if shutil.which("dotnet", path=env["PATH"]):
        return "dotnet"
    return None


def sdk_ok(dotnet: str) -> bool:
    try:
        out = subprocess.run([dotnet, "--list-sdks"], capture_output=True,
                             text=True, env=dotnet_env(), timeout=60)
        return any(line.strip().startswith("10.") for line in out.stdout.splitlines())
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--dest", type=Path, default=tkmm_home(),
                        help="copy built binaries into this mirror home")
    parser.add_argument("--workdir", type=Path, default=None,
                        help="keep the clone here instead of a temp dir")
    args = parser.parse_args()

    dotnet = find_dotnet()
    ok = dotnet is not None and sdk_ok(dotnet)
    if args.check:
        print(json.dumps({"dotnet": dotnet, "sdk10": ok}))
        return 0 if ok else 1
    if not ok:
        print("error: .NET 10 SDK not found. Run SETUP/setup_dotnet10.py first.",
              file=sys.stderr)
        return 2

    work = args.workdir or Path(tempfile.mkdtemp(prefix="tkmm-build-"))
    repo = work / "Tkmm"
    if not (repo / ".git").exists():
        subprocess.run(["git", "clone", REPO_URL, str(repo)], check=True)
    subprocess.run(["git", "fetch", "--depth", "1", "origin", PINNED_REF],
                   cwd=repo, check=True)
    subprocess.run(["git", "checkout", "FETCH_HEAD"], cwd=repo, check=True)
    subprocess.run(["git", "reset", "--hard", "FETCH_HEAD"], cwd=repo, check=True)
    subprocess.run(["git", "submodule", "update", "--init", "--depth", "1"],
                   cwd=repo, check=True)
    # TkSharp submodule patch: keep loose .bgyml/.byml bytes verbatim
    # instead of round-tripping them through BymlLibrary (which corrupts
    # dump-derived files on WriteBinary). Reset first so rebuilds are
    # idempotent on a reused workdir.
    tksharp = repo / "lib" / "TkSharp"
    subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=tksharp, check=True)
    subprocess.run(["git", "apply", str(TKSHARP_PATCH_FILE)], cwd=tksharp, check=True)
    subprocess.run(["git", "apply", str(PATCH_FILE)], cwd=repo, check=True)

    subprocess.run([dotnet, "build", PROJECT, "-c", CONFIG],
                   cwd=repo, env=dotnet_env(), check=True)

    out_dir = repo / "src" / "Tkmm.CLI" / "bin" / CONFIG / "net10.0"
    print(f"Built: {out_dir}")
    if args.dest:
        args.dest.mkdir(parents=True, exist_ok=True)
        for f in out_dir.iterdir():
            if f.suffix in (".exe", ".dll", ".json"):
                shutil.copy2(f, args.dest / f.name)
        print(f"Copied binaries to {args.dest}")
    if args.workdir is None:
        print("Note: temp clone will be removed; pass --workdir to keep it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
