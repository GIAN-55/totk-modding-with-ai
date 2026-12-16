#!/usr/bin/env python3
"""Repository binary-artifact policy tests.

Compiled executables, generated build outputs and game-derived binary data
must stay machine-local. Binary reference data requires an explicit allowlist
entry here so adding it is a deliberate reviewed decision.
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BINARY_EXTENSIONS = {
    ".7z", ".bfres", ".bin", ".dll", ".elf", ".exe", ".gif", ".jar",
    ".jpeg", ".jpg", ".msi", ".npdm", ".nso", ".pack", ".png", ".rar",
    ".ttf", ".txtg", ".xlsx", ".zip", ".zs", ".zsdic",
}

ALLOWED_BINARY_FILES = {
    "docs/game-data/Data Spreadsheet for Tears of the Kingdom (1.4.0).xlsx",
    # Public-branch distribution artifact generated deterministically from
    # the curated public knowledge subset. It is not produced or tracked in full.
    "docs/knowledge-base/knowledge_bundle.public.zip",
}

GENERATED_PREFIXES = (
    "tools/starlight/src/rootDir/",
    "tools/subsdk/exlaunch/build/",
    "tools/subsdk/exlaunch/deploy/",
)


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, text=True, capture_output=True,
        encoding="utf-8", check=True,
    )
    return [line.strip() for line in out.stdout.splitlines() if line.strip()]


class BinaryPolicyTest(unittest.TestCase):
    def test_no_unapproved_binary_files_are_tracked(self) -> None:
        violations = []
        for rel in tracked_files():
            suffix = Path(rel).suffix.lower()
            if suffix in BINARY_EXTENSIONS and rel not in ALLOWED_BINARY_FILES:
                violations.append(rel)
        self.assertEqual([], violations)

    def test_generated_tool_output_trees_are_not_tracked(self) -> None:
        violations = []
        for rel in tracked_files():
            if any(rel.startswith(prefix) for prefix in GENERATED_PREFIXES):
                violations.append(rel)
        self.assertEqual([], violations)


if __name__ == "__main__":
    unittest.main()
