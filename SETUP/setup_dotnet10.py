#!/usr/bin/env python3
"""Install the .NET 10 SDK per-user (no admin required).

Downloads the official SDK zip from aka.ms and extracts it to
%LOCALAPPDATA%/dotnet10. The system-wide dotnet on PATH is untouched;
consumers set DOTNET_ROOT and prepend the directory to PATH, or invoke
<dir>/dotnet.exe directly.

Usage:
  python SETUP/setup_dotnet10.py --check    # report status
  python SETUP/setup_dotnet10.py            # install if missing
  python SETUP/setup_dotnet10.py --force    # reinstall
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
import zipfile
from pathlib import Path

SDK_URL = "https://aka.ms/dotnet/10.0/dotnet-sdk-win-x64.zip"
INSTALL_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "dotnet10"
DOTNET_EXE = INSTALL_DIR / "dotnet.exe"


def sdk_version() -> str | None:
    if not DOTNET_EXE.is_file():
        return None
    try:
        out = subprocess.run([str(DOTNET_EXE), "--list-sdks"],
                             capture_output=True, text=True, timeout=60)
        for line in out.stdout.splitlines():
            if line.strip().startswith("10."):
                return line.split()[0]
    except Exception:
        pass
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ver = sdk_version()
    if args.check:
        print(json.dumps({"installed": ver is not None, "version": ver,
                          "path": str(INSTALL_DIR)}))
        return 0 if ver else 1

    if ver and not args.force:
        print(f"Already installed: .NET SDK {ver} at {INSTALL_DIR}")
        return 0

    INSTALL_DIR.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dotnet10-sdk-") as tmp:
        zip_path = Path(tmp) / "sdk.zip"
        print(f"Downloading {SDK_URL} ...")
        urllib.request.urlretrieve(SDK_URL, zip_path)
        print(f"Extracting to {INSTALL_DIR} ...")
        if INSTALL_DIR.exists():
            shutil.rmtree(INSTALL_DIR)
        INSTALL_DIR.mkdir(parents=True)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(INSTALL_DIR)

    ver = sdk_version()
    if not ver:
        print("error: extraction finished but dotnet.exe did not report a .NET 10 SDK",
              file=sys.stderr)
        return 2
    print(json.dumps({"installed": True, "version": ver, "path": str(INSTALL_DIR)}))
    print("Use: DOTNET_ROOT=<path> and prepend <path> to PATH, or call dotnet.exe directly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
