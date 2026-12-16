#!/usr/bin/env python3
"""Unit tests for TKVSC repo project payload discovery."""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODULE = REPO / "tools" / "tkvsc-aicli-bridge" / "repo-projects.js"


def scan(projects_dir: Path) -> list[str]:
    script = (
        "const {scanProjectDirs}=require(" + json.dumps(str(MODULE)) + ");"
        "console.log(JSON.stringify(scanProjectDirs(" + json.dumps(str(projects_dir)) + ")));"
    )
    proc = subprocess.run(
        ["node", "-e", script], text=True, capture_output=True, timeout=20,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or proc.stdout)
    return json.loads(proc.stdout)


class RepoProjectsTest(unittest.TestCase):
    def test_nested_payload_roots_and_markers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            projects = Path(td)
            (projects / "mod_a" / "mod_a" / "romfs").mkdir(parents=True)
            (projects / "mod_b" / "mod_b" / "cheats").mkdir(parents=True)
            (projects / "mod_c" / "mod_c" / "subsdk").mkdir(parents=True)
            (projects / "notes_only").mkdir()
            (projects / "notes_only" / "scratch").mkdir()
            found = [p.replace("\\", "/") for p in scan(projects)]
            self.assertEqual(3, len(found))
            self.assertTrue(any(p.endswith("mod_a/mod_a") for p in found), found)
            self.assertTrue(any(p.endswith("mod_b/mod_b") for p in found), found)
            self.assertTrue(any(p.endswith("mod_c/mod_c") for p in found), found)

    def test_direct_payload_root_is_accepted_for_legacy_layout(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            projects = Path(td)
            (projects / "direct_mod" / "exefs").mkdir(parents=True)
            found = [p.replace("\\", "/") for p in scan(projects)]
            self.assertEqual(1, len(found))
            self.assertTrue(found[0].endswith("direct_mod"), found)


if __name__ == "__main__":
    unittest.main()
