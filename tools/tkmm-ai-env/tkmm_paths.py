#!/usr/bin/env python3
"""Shared machine-local paths for the TKMM mirror installation.

The repository holds scripts, patches and documentation. The multi-GiB
mirror itself lives outside the repository. `TOTK_MODDING_LOCAL` can move
the whole local-artifact root; `TKMM_AI_ENV_HOME` can override just the
TKMM mirror location.
"""
from __future__ import annotations

import os
from pathlib import Path


def local_artifact_root() -> Path:
    override = os.environ.get("TOTK_MODDING_LOCAL")
    if override:
        return Path(override).expanduser().resolve()
    localapp = os.environ.get("LOCALAPPDATA")
    if localapp:
        return Path(localapp) / "totk-modding-ai"
    return Path.home() / ".local" / "share" / "totk-modding-ai"


def tkmm_home() -> Path:
    override = os.environ.get("TKMM_AI_ENV_HOME")
    if override:
        return Path(override).expanduser().resolve()
    return local_artifact_root() / "tkmm-ai-env"
