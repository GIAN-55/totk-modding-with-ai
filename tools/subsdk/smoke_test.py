#!/usr/bin/env python3
"""Subsdk smoke test in Eden.

Deploys ``subsdk9`` and ``main.npdm`` into an explicitly supplied test load
directory, boots the game, inspects the log and cleans up only the test
folder created by this script. Paths come from arguments or environment
variables; no machine-specific path is hardcoded.

Historical validation: the exlaunch hello-world booted with zero exceptions,
zero unmapped-memory errors and ``[exlaunch|exlaunch]`` lines in the log.
"""
from __future__ import annotations

import argparse
import configparser
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

TEST_NAME = "agent-smoke-test"


def env_or_none(name: str) -> str | None:
    value = os.environ.get(name)
    return value if value else None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deploy_dir", help="directory containing subsdk9 and main.npdm")
    parser.add_argument("--wait-minutes", type=float, default=1.5, help="time to wait before reading the log")
    parser.add_argument("--eden-exe", default=env_or_none("EDEN_EXE"), help="path to eden.exe, or EDEN_EXE")
    parser.add_argument("--game", default=env_or_none("TOTK_GAME"), help="path to the game image, or TOTK_GAME")
    parser.add_argument("--load-dir", default=env_or_none("EDEN_TEST_LOAD_DIR"), help="isolated title load directory, or EDEN_TEST_LOAD_DIR")
    parser.add_argument("--log-file", default=env_or_none("EDEN_TEST_LOG"), help="isolated Eden log file, or EDEN_TEST_LOG")
    return parser.parse_args()


def require_path(value: str | None, label: str) -> Path:
    if not value:
        raise ValueError(f"missing {label}; pass the argument or set its environment variable")
    return Path(value).expanduser().resolve()


def main() -> int:
    args = parse_args()
    try:
        src = require_path(args.deploy_dir, "deploy directory")
        eden_exe = require_path(args.eden_exe, "Eden executable")
        game = require_path(args.game, "game image")
        load_dir = require_path(args.load_dir, "test load directory")
        log_file = require_path(args.log_file, "Eden log file")
        runtime = eden_exe.parent
        user = (runtime / "user").resolve()
        if not user.is_dir() or not user.is_relative_to(runtime):
            raise ValueError("Eden must have a portable user/ directory inside its runtime")
        if not load_dir.is_relative_to(runtime) or log_file != user / "log" / "eden_log.txt":
            raise ValueError("load and log paths must belong to the portable runtime")
        if args.wait_minutes <= 0:
            raise ValueError("wait-minutes must be positive")
        for required in (src / "subsdk9", src / "main.npdm", eden_exe, game):
            if not required.is_file():
                raise ValueError(f"required file not found: {required}")
        config = configparser.RawConfigParser(strict=False)
        config.read(user / "config" / "qt-config.ini", encoding="utf-8")
        configured_load = Path(config.get("Data%20Storage", "load_directory", fallback=str(user / "load")))
        if not configured_load.is_absolute():
            configured_load = runtime / configured_load
        if configured_load.resolve() != load_dir.parent:
            raise ValueError("load-dir does not match the portable configuration's title load directory")
        test_root = load_dir / TEST_NAME
        if test_root.exists() or test_root.is_symlink():
            raise ValueError(f"test directory already exists; refusing to overwrite: {test_root}")
    except (ValueError, OSError, configparser.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    def log_stamp():
        try:
            stat = log_file.stat()
            return stat.st_mtime_ns, stat.st_size
        except FileNotFoundError:
            return None

    old_stamp = log_stamp()
    proc = None
    test_root.mkdir(parents=True)
    try:
        exefs_dir = test_root / "exefs"
        exefs_dir.mkdir()
        for name in ("subsdk9", "main.npdm"):
            shutil.copy2(src / name, exefs_dir / name)
        print(f"[1/4] deployed test files to {exefs_dir}")
        creationflags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
        proc = subprocess.Popen([str(eden_exe), "-g", str(game)], cwd=runtime,
                                creationflags=creationflags, close_fds=True)
        print(f"[2/4] launched Eden pid={proc.pid}; waiting {args.wait_minutes} minutes")
        time.sleep(args.wait_minutes * 60)
        if log_stamp() is None or log_stamp() == old_stamp:
            print("[3/4] FAIL: no fresh Eden log was produced")
            return 1
        log = log_file.read_text(encoding="utf-8", errors="replace")
        exceptions = log.count("ExceptionRaised")
        unmapped = log.count("Unmapped")
        exlaunch_lines = log.count("[exlaunch|exlaunch]")
        ok = proc.poll() is None and exceptions == 0 and unmapped == 0 and exlaunch_lines > 0
        print(f"[3/4] exceptions={exceptions} unmapped={unmapped} exlaunch_lines={exlaunch_lines}")
        print("      verdict:", "PASS: module loaded cleanly" if ok else "FAIL: inspect the log/process")
        return 0 if ok else 1
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)
        shutil.rmtree(test_root)
        print("[4/4] stopped the test process and removed its newly created directory")


if __name__ == "__main__":
    raise SystemExit(main())
