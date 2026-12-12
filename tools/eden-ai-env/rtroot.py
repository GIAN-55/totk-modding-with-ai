#!/usr/bin/env python3
"""Resolución de la raíz del runtime aislado de eden-ai-env.

El runtime NO vive dentro del repo: el path del repo es tan profundo que
los archivos internos del nand superaban MAX_PATH (260) y eden crasheaba
al arrancar (0xC0000409 antes incluso de abrir el log — medido 2026-12-12:
saves a 257 chars). Se movió a %LOCALAPPDATA%/eden-ai-env/runtime, donde el
path interno más largo bajó de 257 a ~170 chars.

Orden de resolución: $EDEN_TEST_RUNTIME > local.json "runtime_root" >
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
    """Aborta si no existe <runtime>/user — sin él eden cae a %APPDATA%/eden
    y contamina la instalación real (incidente medido 2026-12-12)."""
    if not (Path(runtime) / "user").is_dir():
        raise RuntimeError(
            f"portable user/ no existe en {runtime} — sin portable mode eden "
            "escribe en %APPDATA%/eden (instalación real). Abortado."
        )
