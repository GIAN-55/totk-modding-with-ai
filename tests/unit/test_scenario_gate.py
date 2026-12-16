"""Unit tests for the scenario oracle-confidence gate (ORACLE_STATUS).

Run via: python tests/run.py --suite unit
"""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "eden-ai-env"))
import scenario  # noqa: E402


def run_scenario(steps, allow_unverified=False):
    runner = scenario.ScenarioRunner({}, log=lambda *a: None,
                                     allow_unverified=allow_unverified)
    return runner.run({"name": "t", "steps": steps})


class OracleGateTest(unittest.TestCase):
    def test_unverified_assert_fails_closed(self):
        res = run_scenario([{"assert_life": {"op": ">=", "value": 0}}])
        self.assertFalse(res.ok)
        self.assertIn("unverified", res.checks[0]["evidence"])

    def test_unverified_assert_allowed_with_flag(self):
        # With the escape hatch the gate lets it through to the real oracle
        # (which then fails on missing channels, proving it was not gated).
        res = run_scenario([{"assert_life": {"op": ">=", "value": 0}}],
                           allow_unverified=True)
        self.assertIn("None read", res.checks[0]["evidence"])

    def test_unregistered_assert_fails_closed(self):
        res = run_scenario([{"assert_made_up": {"op": ">", "value": 0}}])
        self.assertFalse(res.ok)
        self.assertIn("unverified", res.checks[0]["evidence"])

    def test_verified_assert_reaches_oracle(self):
        res = run_scenario([{"assert_position": {}}])
        # Verified oracles are not gated; they fail on missing channels.
        self.assertNotIn("unverified", res.checks[0]["evidence"])

    def test_every_registered_oracle_has_status(self):
        # assert_life is the only intentionally unverified oracle today.
        unverified = {k for k, v in scenario.ORACLE_STATUS.items()
                      if v == "unverified"}
        self.assertEqual(unverified, {"assert_life"})


if __name__ == "__main__":
    unittest.main()
