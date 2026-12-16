"""Unit tests for projects/utils/modplan.py pre-flight brief validation.

Run via: python tests/run.py --suite unit
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "projects" / "utils"))
import modplan  # noqa: E402


def make_brief(tmp: Path, **over) -> Path:
    brief = {
        "goal": "test goal",
        "expected_result": "observable effect",
        "asserts": ["assert_visual"],
        "evidence_plan": "capture comparison",
        "open_questions": [],
    }
    brief.update(over)
    p = tmp / "brief.json"
    p.write_text(json.dumps(brief), encoding="utf-8")
    return p


class ModplanCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, **over):
        return modplan.check_brief(make_brief(self.dir, **over),
                                   repo=REPO)

    def test_valid_brief_passes(self):
        res = self.check()
        self.assertTrue(res["ok"], res["errors"])

    def test_missing_required_field_fails(self):
        res = self.check(goal="")
        self.assertFalse(res["ok"])
        self.assertTrue(any("field.goal" in e for e in res["errors"]))

    def test_unverified_assert_blocked(self):
        res = self.check(asserts=["assert_life"])
        self.assertFalse(res["ok"])
        self.assertTrue(any("assert_life" in e for e in res["errors"]))

    def test_unverified_assert_allowed_with_flag(self):
        p = make_brief(self.dir, asserts=["assert_life"])
        res = modplan.check_brief(p, allow_unverified=True, repo=REPO)
        self.assertTrue(res["ok"], res["errors"])

    def test_unknown_assert_fails(self):
        res = self.check(asserts=["assert_telepathy"])
        self.assertFalse(res["ok"])

    def test_blocked_effect_fails(self):
        res = self.check(effect="max_life_or_health")
        self.assertFalse(res["ok"])

    def test_not_testable_effect_fails(self):
        res = self.check(effect="combat_parry_surf_camera")
        self.assertFalse(res["ok"])

    def test_sky_visual_effect_blocked_until_controlled_comparison_exists(self):
        res = self.check(effect="sky_color_fog_brightness_outdoors")
        self.assertFalse(res["ok"])
        self.assertTrue(any("sky_color_fog_brightness_outdoors" in e
                            for e in res["errors"]))

    def test_visual_assert_warns_that_it_is_insufficient_alone(self):
        res = self.check(asserts=["assert_visual"])
        self.assertTrue(res["ok"], res["errors"])
        self.assertTrue(any("insufficient alone" in w for w in res["warnings"]))

    def test_missing_scenario_fails(self):
        res = self.check(scenario="does/not/exist.json")
        self.assertFalse(res["ok"])
        self.assertTrue(any("scenario.exists" in e for e in res["errors"]))

    def test_unreadable_brief_fails(self):
        p = self.dir / "bad.json"
        p.write_text("{not json", encoding="utf-8")
        res = modplan.check_brief(p, repo=REPO)
        self.assertFalse(res["ok"])


if __name__ == "__main__":
    unittest.main()
