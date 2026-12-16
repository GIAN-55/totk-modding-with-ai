"""Unit tests for bootstrap.EdenLog boot-signal detection.

Verifies the two-signal rule without launching Eden: the first
ResolveCallerProgramId burst means title screen (NOT gameplay); a
repeat >= RCPI_GAP emulated seconds later confirms gameplay.

Run via: python tests/run.py --suite unit
"""
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "eden-ai-env"))
from bootstrap import EdenLog  # noqa: E402

RCPI = ("[{:>10.6f}] Core <Warning> core/core.cpp:785:ResolveCallerProgramId: "
        "Could not resolve caller process_id=0, falling back to application "
        "0100F2C0115B6000\n")


class EdenLogBootSignalsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.runtime = Path(self.tmp.name) / "runtime"
        logdir = self.runtime / "user" / "log"
        logdir.mkdir(parents=True)
        self.path = logdir / "eden_log.txt"
        self.edenlog = EdenLog(self.runtime)
        self._write("Eden Version: 1.0.0\n[   4.1] BootGame: Booting game\n")

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, text, append=True):
        mode = "a" if append and self.path.exists() else "w"
        with self.path.open(mode, encoding="utf-8") as f:
            f.write(text)

    def test_title_burst_is_not_gameplay(self):
        self.edenlog.poll()
        self._write(RCPI.format(138.1) + RCPI.format(138.7)
                    + RCPI.format(139.0))
        self.edenlog.poll()
        self.assertIsNotNone(self.edenlog.title_t)
        self.assertFalse(self.edenlog.gameplay_confirmed)
        self.assertIsNone(self.edenlog.gameplay_t)
        self.assertIn("game_running", self.edenlog.markers)

    def test_repeat_confirms_gameplay(self):
        self.edenlog.poll()
        self._write(RCPI.format(138.1) + RCPI.format(139.0))
        self.edenlog.poll()
        self.assertFalse(self.edenlog.gameplay_confirmed)
        self._write(RCPI.format(180.9))
        self.edenlog.poll()
        self.assertTrue(self.edenlog.gameplay_confirmed)
        self.assertAlmostEqual(self.edenlog.gameplay_t, 180.9)
        self.assertEqual(len(self.edenlog.rcpi_times), 3)

    def test_close_repeats_do_not_confirm(self):
        self.edenlog.poll()
        # burst + a second burst 5s later (still title-side activity)
        self._write(RCPI.format(138.0) + RCPI.format(138.5)
                    + RCPI.format(143.0))
        self.edenlog.poll()
        self.assertFalse(self.edenlog.gameplay_confirmed)

    def test_no_markers_no_gameplay(self):
        self.edenlog.poll()
        self.assertFalse(self.edenlog.gameplay_confirmed)
        self.assertIsNone(self.edenlog.title_t)


if __name__ == "__main__":
    unittest.main()
