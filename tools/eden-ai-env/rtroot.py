#!/usr/bin/env python3
"""Resolution of the isolated eden-ai-env runtime root.

The runtime does NOT live inside the repository: the repository path is so
deep that internal nand files exceeded MAX_PATH (260) and Eden crashed
before opening its log (0xC0000409; measured 2026-12-12 with saves at 257
characters). It moved to %LOCALAPPDATA%/eden-ai-env/runtime, where the
longest internal path dropped from 257 to about 170 characters.

Resolution order: $EDEN_TEST_RUNTIME > local.json "runtime_root" >
%LOCALAPPDATA%/eden-ai-env/runtime.
"""
from __future__ import annotations

import json
import os
from pathlib import Path


def runtime_root() -> Path:
    env = os.environ.get("EDEN_TEST_RUNTIME")
    if env:
        return Path(env)
    local = Path(__file__).parent / "local.json"
    if local.exists():
        try:
            data = json.loads(local.read_text(encoding="utf-8"))
            if data.get("runtime_root"):
                return Path(data["runtime_root"])
        except (OSError, json.JSONDecodeError):
            pass
    return Path(os.environ.get("LOCALAPPDATA", "")) / "eden-ai-env" / "runtime"


def require_portable_user(runtime: Path) -> None:
    """Abort if <runtime>/user is missing. Without it Eden falls back to
    %APPDATA%/eden and contaminates the real installation (incident measured
    2026-12-12)."""
    if not (Path(runtime) / "user").is_dir():
        raise RuntimeError(
            f"portable user/ does not exist in {runtime}; without portable mode Eden "
            "writes to %APPDATA%/eden (real installation). Aborting."
        )
