#!/usr/bin/env python3
"""Validate the public knowledge bundle without extracting it."""
from __future__ import annotations

import json
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "docs" / "knowledge-base" / "knowledge_bundle.public.zip"


class PublicKnowledgeBundleTest(unittest.TestCase):
    def test_bundle_exists_and_is_self_consistent(self) -> None:
        self.assertTrue(BUNDLE.is_file(), BUNDLE)
        with zipfile.ZipFile(BUNDLE) as zf:
            names = zf.namelist()
            self.assertIn("docs/knowledge-base/index.json", names)
            self.assertIn("docs/knowledge-base/capabilities.json", names)
            self.assertFalse(any("/datasets/" in name for name in names))
            index = json.loads(zf.read("docs/knowledge-base/index.json"))

        self.assertIn("public_subset", index)
        self.assertNotIn("datasets/", index.get("files", {}))
        for task in index.get("tasks", []):
            missing = [rel for rel in task.get("tables", []) if rel.startswith("datasets/")]
            self.assertEqual([], missing, task.get("id"))
        self.assertTrue(any("external_reference" in task for task in index.get("tasks", [])))

    def test_bundle_uses_expected_archive_prefix(self) -> None:
        with zipfile.ZipFile(BUNDLE) as zf:
            bad = [name for name in zf.namelist() if not name.startswith("docs/knowledge-base/")]
        self.assertEqual([], bad)


if __name__ == "__main__":
    unittest.main()
