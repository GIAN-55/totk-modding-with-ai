#!/usr/bin/env python3
"""Run the machine-local mirror's Tkmm.CLI.exe with the per-user .NET 10 SDK.

Resolves dotnet from %LOCALAPPDATA%/dotnet10 (SETUP/setup_dotnet10.py) or
PATH, then runs Tkmm.CLI.exe from the external mirror home so it picks up the
mirror .data2. Usage: python tools/tkmm-ai-env/tkmmcli.py mods profiles
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from tkmm_paths import tkmm_home

HOME = tkmm_home()
EXE = HOME / "Tkmm.CLI.exe"


def dotnet() -> str:
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "dotnet10" / "dotnet.exe"
    if local.is_file():
        return str(local)
    found = shutil.which("dotnet")
    if found:
        return found
    raise SystemExit("error: dotnet not found; run SETUP/setup_dotnet10.py")


def main() -> int:
    if not EXE.is_file():
        raise SystemExit(f"error: Tkmm.CLI.exe not found in {HOME}; run setup_tkmm_ai_env.py and build_tkmm_cli.py --dest <mirror home>")
    env = dict(os.environ)
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "dotnet10"
    if (local / "dotnet.exe").is_file():
        env.setdefault("DOTNET_ROOT", str(local))
        env["PATH"] = str(local) + os.pathsep + env.get("PATH", "")
    # Isolation: Tkmm shares %LOCALAPPDATA%/tkmm2 config with the real
    # install, whose MergeOutput points at the user's real Eden load dir.
    # Force every merge side effect into a mirror-local dir unless the
    # caller explicitly overrides TKMM_MERGE_OUTPUT.
    env.setdefault("TKMM_MERGE_OUTPUT", str(HOME / "Merged-cli"))
    proc = subprocess.run([str(EXE), *sys.argv[1:]], cwd=HOME, env=env)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
