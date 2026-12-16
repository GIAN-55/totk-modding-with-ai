"""Unit tests for tools/eden-ai-env/edenctl.py state helpers.

Run via: python tests/run.py --suite unit
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "eden-ai-env"))
import edenctl  # noqa: E402


class EdenctlStateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._old_runs = edenctl.RUNS
        edenctl.RUNS = Path(self.tmp.name) / "runs"

    def tearDown(self):
        edenctl.RUNS = self._old_runs
        self.tmp.cleanup()

    def test_state_roundtrip(self):
        rid = "20260101T000000-abc123"
        rd = edenctl.run_dir(rid)
        rd.mkdir(parents=True)
        edenctl._write_json(rd / "state.json",
                            {"run_id": rid, "stage": "ready", "pid": 1})
        st = edenctl.read_state(rid)
        self.assertEqual(st["stage"], "ready")
        self.assertEqual(st["pid"], 1)

    def test_read_state_missing(self):
        self.assertIsNone(edenctl.read_state("nope"))

    def test_list_runs_terminal_and_active(self):
        for rid, stage in (("a", "done"), ("b", "ready")):
            rd = edenctl.run_dir(rid)
            (rd / "cmd").mkdir(parents=True)
            edenctl._write_json(rd / "state.json",
                                {"run_id": rid, "stage": stage, "pid": None,
                                 "created": "2026-01-01T00:00:00Z"})
        runs = edenctl.list_runs()
        self.assertEqual({r["run_id"] for r in runs}, {"a", "b"})
        # pid None -> not alive -> no active run even though stage=ready
        self.assertIsNone(edenctl.active_run())

    def test_send_cmd_writes_request_and_reads_result(self):
        rid = "cmdtest"
        rd = edenctl.run_dir(rid)
        (rd / "cmd").mkdir(parents=True)
        edenctl._write_json(rd / "state.json",
                            {"run_id": rid, "stage": "ready", "pid": 999999})
        # state stage ready is not terminal so send_cmd will wait; emulate a
        # worker by writing the result file from another thread is overkill:
        # instead verify the request file lands with the right shape.
        import threading
        def fake_worker():
            import time as _t
            _t.sleep(0.3)
            reqs = list((rd / "cmd").glob("*.json"))
            reqs = [p for p in reqs if not p.name.endswith(".result.json")]
            self.assertTrue(reqs)
            req = json.loads(reqs[0].read_text())
            self.assertEqual(req["cmd"], "ping")
            edenctl._write_json(rd / "cmd" / f"{reqs[0].stem}.result.json",
                                {"ok": True, "data": {"pong": True}})
        t = threading.Thread(target=fake_worker)
        t.start()
        res = edenctl.send_cmd(rid, "ping", timeout=10)
        t.join()
        self.assertTrue(res["ok"])
        self.assertTrue(res["data"]["pong"])

    def test_send_cmd_run_ended(self):
        rid = "dead"
        rd = edenctl.run_dir(rid)
        (rd / "cmd").mkdir(parents=True)
        edenctl._write_json(rd / "state.json",
                            {"run_id": rid, "stage": "done", "pid": None})
        res = edenctl.send_cmd(rid, "ping", timeout=5)
        self.assertFalse(res["ok"])
        self.assertIn("ended", res["error"])


if __name__ == "__main__":
    unittest.main()
