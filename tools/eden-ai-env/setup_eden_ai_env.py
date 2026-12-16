#!/usr/bin/env python3
"""Configure the machine-local isolated Eden test runtime.

This script does not download Eden and does not touch the user's normal Eden
profile. It validates user-provided paths, creates the portable runtime
skeleton, copies runtime executables/DLLs and writes the ignored local.json
configuration consumed by the harness.

Example:
    python tools/eden-ai-env/setup_eden_ai_env.py \
      --eden-exe "C:/Emulation/Eden/eden.exe" \
      --game "C:/Games/TOTK.nsp" \
      --eden-home "%APPDATA%/eden"
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL_CONFIG = HERE / "local.json"


def default_runtime() -> Path:
    if os.environ.get("EDEN_TEST_RUNTIME"):
        return Path(os.environ["EDEN_TEST_RUNTIME"]).expanduser()
    localapp = os.environ.get("LOCALAPPDATA")
    if localapp:
        return Path(localapp) / "eden-ai-env" / "runtime"
    return Path.home() / ".local" / "share" / "eden-ai-env" / "runtime"


def expand(value: str | None) -> Path | None:
    if not value:
        return None
    return Path(os.path.expandvars(value)).expanduser()


def resolve_existing_file(label: str, value: Path | None) -> Path:
    if value is None:
        raise ValueError(f"missing --{label}")
    path = value.resolve()
    if not path.is_file():
        raise ValueError(f"{label} does not exist or is not a file: {path}")
    return path


def copy_runtime_files(eden_exe: Path, runtime: Path) -> list[str]:
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / "user").mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    sources = [eden_exe]
    sources.extend(sorted(eden_exe.parent.glob("*.dll")))
    for src in sources:
        dst = runtime / src.name
        if (not dst.exists() or dst.stat().st_size != src.stat().st_size
                or int(dst.stat().st_mtime) != int(src.stat().st_mtime)):
            shutil.copy2(src, dst)
            copied.append(src.name)
    return copied


def main() -> int:
    ap = argparse.ArgumentParser(description="Configure the isolated Eden test runtime.")
    ap.add_argument("--eden-exe", default=os.environ.get("EDEN_EXE"))
    ap.add_argument("--game", default=os.environ.get("TOTK_GAME"))
    ap.add_argument("--eden-home", default=os.environ.get("EDEN_HOME") or os.environ.get("EDEN_ROAMING"))
    ap.add_argument("--runtime", default=str(default_runtime()))
    ap.add_argument("--print-only", action="store_true", help="validate and print the configuration without writing files")
    args = ap.parse_args()

    try:
        eden_exe = resolve_existing_file("eden-exe", expand(args.eden_exe))
        game = resolve_existing_file("game", expand(args.game))
        eden_home_value = args.eden_home
        if not eden_home_value:
            appdata = os.environ.get("APPDATA")
            eden_home_value = str(Path(appdata) / "eden") if appdata else None
        eden_home = expand(eden_home_value)
        if eden_home is None or not eden_home.is_dir():
            raise ValueError(f"eden-home does not exist or is not a directory: {eden_home}")
        eden_home = eden_home.resolve()
        runtime = expand(args.runtime)
        if runtime is None:
            raise ValueError("missing runtime path")
        runtime = runtime.resolve()

        config = eden_home / "config" / "qt-config.ini"
        if not config.is_file():
            raise ValueError(f"Eden config not found: {config}")
        if not (eden_home / "keys").is_dir():
            print("warning: keys directory not found in eden-home; boot will fail until keys exist", file=sys.stderr)

        data = {
            "eden_exe": str(eden_exe),
            "game": str(game),
            "eden_home": str(eden_home),
            "runtime_root": str(runtime),
        }
        if args.print_only:
            print(json.dumps(data, indent=2))
            return 0

        copied = copy_runtime_files(eden_exe, runtime)
        LOCAL_CONFIG.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(f"configured isolated Eden runtime: {runtime}")
        print(f"portable user directory: {runtime / 'user'}")
        print(f"local config: {LOCAL_CONFIG}")
        print("copied runtime files: " + (", ".join(copied) if copied else "already up to date"))
        print("next: python tools/eden-ai-env/edenctl.py doctor")
        return 0
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        print("install Eden first, run it once so its config exists, then rerun with correct paths", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
