#!/usr/bin/env python3
"""Populate the isolated tkmm-ai-env mirror from a real TKMM installation.

The source installation is strictly read-only. The target is the machine-local
external mirror home and may be updated by this script.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from tkmm_paths import tkmm_home


def resolve_source(value: str) -> tuple[Path, Path]:
    """Return (exe, data_dir) for a source install path or exe path."""
    src = Path(value).expanduser().resolve()
    exe = src if src.is_file() else src / "Tkmm.exe"
    if not exe.is_file():
        raise FileNotFoundError(f"TKMM executable not found: {exe}")
    data = exe.parent / ".data2"
    if not data.is_dir():
        raise FileNotFoundError(f"TKMM portable data directory not found: {data}")
    return exe, data


def unsafe_overlap(a: Path, b: Path) -> bool:
    try:
        a.relative_to(b)
        return True
    except ValueError:
        pass
    try:
        b.relative_to(a)
        return True
    except ValueError:
        return False


def copy_data_robocopy(source: Path, target: Path, mirror: bool) -> int:
    args = [
        "robocopy", str(source), str(target),
        "/E", "/COPY:DAT", "/DCOPY:DAT", "/R:1", "/W:1",
        "/NFL", "/NDL", "/NJH", "/NJS",
    ]
    if mirror:
        args.insert(3, "/MIR")
    proc = subprocess.run(args)
    # Robocopy success codes are 0-7. Bit 8 or 16 means failure.
    if proc.returncode >= 8:
        raise RuntimeError(f"robocopy failed with exit code {proc.returncode}")
    return proc.returncode


def copy_data_python(source: Path, target: Path, mirror: bool) -> None:
    target.mkdir(parents=True, exist_ok=True)
    copied = 0
    for src_file in source.rglob("*"):
        if not src_file.is_file():
            continue
        rel = src_file.relative_to(source)
        dst_file = target / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        if not dst_file.exists() or src_file.stat().st_size != dst_file.stat().st_size or src_file.stat().st_mtime > dst_file.stat().st_mtime:
            shutil.copy2(src_file, dst_file)
            copied += 1
    if mirror:
        removed = 0
        source_files = {p.relative_to(source) for p in source.rglob("*") if p.is_file()}
        for dst_file in target.rglob("*"):
            if dst_file.is_file() and dst_file.relative_to(target) not in source_files:
                dst_file.unlink()
                removed += 1
        print(f"Removed {removed} files absent from source")
    print(f"Copied or updated {copied} files")


def verify_copy(source: Path, target: Path) -> bool:
    def stats(root: Path):
        count = 0
        size = 0
        for p in root.rglob("*"):
            if p.is_file():
                count += 1
                size += p.stat().st_size
        return count, size
    s = stats(source)
    t = stats(target)
    print(f"Source files: {s[0]}, bytes: {s[1]}")
    print(f"Target files: {t[0]}, bytes: {t[1]}")
    return s == t


def main() -> int:
    parser = argparse.ArgumentParser(description="Populate the isolated TKMM AI environment mirror.")
    parser.add_argument("--source", default=os.environ.get("TKMM_AI_ENV_SOURCE"),
                        help="TKMM install directory or Tkmm.exe path. Can also use TKMM_AI_ENV_SOURCE.")
    parser.add_argument("--target", type=Path, default=tkmm_home(),
                        help="external mirror home (default: TKMM_AI_ENV_HOME or the local artifact root)")
    parser.add_argument("--mirror", action="store_true",
                        help="Make .data2 exactly match the source, deleting extra files inside the target .data2.")
    parser.add_argument("--verify", action="store_true",
                        help="Compare file count and total bytes after copying.")
    args = parser.parse_args()

    if not args.source:
        print("ERROR: pass --source <TKMM install dir> or set TKMM_AI_ENV_SOURCE.", file=sys.stderr)
        return 2

    try:
        exe, data = resolve_source(args.source)
        target_dir = args.target.expanduser().resolve()
        target_data = target_dir / ".data2"
        if unsafe_overlap(data, target_data):
            raise RuntimeError(f"Source and target data directories must be disjoint: {data} vs {target_data}")
        print(f"Source executable: {exe}")
        print(f"Source data: {data}")
        print(f"Target mirror: {target_dir}")

        target_dir.mkdir(parents=True, exist_ok=True)
        target_exe = target_dir / "Tkmm.exe"
        if exe.resolve() != target_exe.resolve():
            shutil.copy2(exe, target_exe)
            print("Copied Tkmm.exe")
        else:
            print("Tkmm.exe already is the source executable; refusing circular copy")
            return 2

        target_data.mkdir(parents=True, exist_ok=True)
        if shutil.which("robocopy"):
            print("Synchronizing .data2 with robocopy...")
            copy_data_robocopy(data, target_data, mirror=args.mirror)
        else:
            print("robocopy not found; synchronizing .data2 with Python fallback...")
            copy_data_python(data, target_data, mirror=args.mirror)

        print("tkmm-ai-env mirror is populated.")
        print("Do not run this mirror as your normal mod manager profile; use it for tests only.")
        if args.verify and not verify_copy(data, target_data):
            print("WARNING: aggregate count/size mismatch. Inspect the copy before testing.", file=sys.stderr)
            return 1
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
