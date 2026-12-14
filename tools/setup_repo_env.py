#!/usr/bin/env python3
"""Create and populate the repository-local development environment.

Run once with any supported system Python:

    python tools/setup_repo_env.py

This creates ``.venv`` at the repository root and installs the pinned Python
requirements. With Node.js available, it also runs ``npm ci`` for the TKVSC
bridge. The script intentionally uses only the standard library so it can run
before the virtual environment exists.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
BRIDGE_DIR = ROOT / "tools" / "tkvsc-aicli-bridge"
PYTHON_REQUIREMENTS = ROOT / "requirements.txt"
OPTIONAL_REQUIREMENTS = ROOT / "requirements-optional.txt"
MIN_PYTHON = (3, 10)


def venv_python() -> Path | None:
    candidates = [
        VENV / "Scripts" / "python.exe",
        VENV / "bin" / "python",
        VENV / "bin" / "python.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def run(command: list[str], cwd: Path | None = None) -> None:
    print("+", " ".join(str(part) for part in command))
    subprocess.run(command, cwd=cwd, check=True)


def create_venv(force: bool) -> None:
    python = venv_python()
    if python and not force:
        print(f"Virtual environment already exists: {VENV}")
        return
    if python and force:
        print(f"Recreating virtual environment: {VENV}")
        shutil.rmtree(VENV)
    elif VENV.exists() and not (VENV / "pyvenv.cfg").is_file():
        raise RuntimeError(f"{VENV} exists but is not a Python virtual environment")
    run([sys.executable, "-m", "venv", str(VENV)])


def install_requirements(python: Path, optional: bool) -> None:
    run([str(python), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(PYTHON_REQUIREMENTS)])
    if optional:
        run([str(python), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(OPTIONAL_REQUIREMENTS)])


def install_js() -> None:
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm not found; install Node.js or rerun with --python-only")
    run([npm, "ci", "--ignore-scripts"], cwd=BRIDGE_DIR)


def check_python(python: Path, optional: bool = False) -> None:
    expected = {}
    for requirements in ([PYTHON_REQUIREMENTS, OPTIONAL_REQUIREMENTS] if optional else [PYTHON_REQUIREMENTS]):
        for line in requirements.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                name, version = line.split("==", 1)
                expected[name] = version
    code = (
        "import importlib.metadata as m,sys; "
        "from pathlib import Path; "
        "assert Path(sys.prefix).resolve() == Path(sys.argv[1]).resolve(), 'Not the repository virtual environment'; "
        "expected=dict(item.split('==',1) for item in sys.argv[2:]); "
        "actual={name:m.version(name) for name in expected}; "
        "assert actual == expected, f'Dependency version mismatch: expected {expected}, found {actual}'; "
        "print(sys.version.split()[0])"
    )
    subprocess.run([str(python), "-c", code, str(VENV), *[f"{name}=={version}" for name, version in expected.items()]], check=True)
    print("Python virtual environment dependencies match pins: OK")


def check_js() -> None:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js not found")
    code = (
        "const fs=require('fs');const lock=require('./package-lock.json');"
        "for(const [path,entry] of Object.entries(lock.packages)){"
        "if(!path.startsWith('node_modules/'))continue;"
        "const actual=JSON.parse(fs.readFileSync(path+'/package.json','utf8'));"
        "if(actual.version!==entry.version)throw new Error(path+': expected '+entry.version+', found '+actual.version);"
        "}"
    )
    run([node, "-e", code], cwd=BRIDGE_DIR)
    print("JavaScript bridge dependencies match lockfile: OK")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="recreate .venv before installing dependencies")
    parser.add_argument("--python-only", action="store_true", help="skip npm ci for the JS bridge")
    parser.add_argument("--optional", action="store_true", help=f"also install {OPTIONAL_REQUIREMENTS.name}")
    parser.add_argument("--check", action="store_true", help="verify the existing environment without installing")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if sys.version_info < MIN_PYTHON:
        print(f"ERROR: Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required", file=sys.stderr)
        return 2
    if not PYTHON_REQUIREMENTS.is_file():
        print(f"ERROR: missing {PYTHON_REQUIREMENTS}", file=sys.stderr)
        return 2

    python = venv_python()
    if args.check:
        if not python:
            print(f"ERROR: virtual environment not found at {VENV}", file=sys.stderr)
            return 1
        check_python(python, args.optional)
        if not args.python_only:
            check_js()
        return 0

    create_venv(args.force)
    python = venv_python()
    if not python:
        print("ERROR: virtual environment was created but no Python executable was found", file=sys.stderr)
        return 1
    install_requirements(python, args.optional)
    if not args.python_only:
        install_js()
        check_js()
    check_python(python, args.optional)
    print(f"Environment ready. Activate {VENV} or call {python} directly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
