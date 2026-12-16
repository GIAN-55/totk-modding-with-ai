"""Unit tests for bench_boot.prepare_runtime cache/shader handling.

Verifies the shader/cache release policy without launching Eden:
keep_cache=False must reseed user/cache and user/shader from the real
profile (dropping stale content), keep_cache=True must preserve them,
and reset_state must restore nand/sdmc from the state template.

Run via: python tests/run.py --suite unit
"""
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "eden-ai-env"))
import bench_boot  # noqa: E402

INI = "[Data%20Storage]\nload_directory=C:/placeholder\n"


class PrepareRuntimeCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.home = root / "eden_home"
        self.runtime = root / "runtime"
        self.exe = root / "eden.exe"
        self.exe.write_bytes(b"fake-eden")

        cfg = self.home / "config"
        cfg.mkdir(parents=True)
        (cfg / "qt-config.ini").write_text(INI, encoding="utf-8")
        for d, f in (("cache", "seed_cache.bin"), ("shader", "seed_shader.bin")):
            p = self.home / d
            p.mkdir(parents=True)
            (p / f).write_bytes(b"seed")
        for d, f in (("nand", "nand_file"), ("sdmc", "sdmc_file")):
            p = self.home / d
            p.mkdir(parents=True)
            (p / f).write_bytes(b"state")

        self.user = self.runtime / "user"

    def tearDown(self):
        self.tmp.cleanup()

    def prepare(self, **kw):
        bench_boot.prepare_runtime(self.exe, self.home, self.runtime,
                                   "baseline", **kw)

    def test_caches_reseeded_by_default(self):
        self.prepare()
        self.assertTrue((self.user / "cache" / "seed_cache.bin").is_file())
        self.assertTrue((self.user / "shader" / "seed_shader.bin").is_file())
        self.assertTrue((self.user / "config" / "qt-config.ini").is_file())

    def test_stale_cache_content_dropped(self):
        self.prepare()
        junk = self.user / "shader" / "stale.tmp"
        junk.write_bytes(b"junk")
        self.prepare()  # keep_cache=False default
        self.assertFalse(junk.exists())
        self.assertTrue((self.user / "shader" / "seed_shader.bin").is_file())

    def test_keep_cache_preserves_content(self):
        self.prepare()
        keep = self.user / "shader" / "keep.tmp"
        keep.write_bytes(b"keep")
        self.prepare(keep_cache=True)
        self.assertTrue(keep.is_file())

    def test_reset_state_restores_nand_sdmc(self):
        import shutil
        self.prepare()
        shutil.rmtree(self.user / "nand")
        self.assertFalse((self.user / "nand").exists())
        self.prepare(reset_state=True)
        self.assertTrue((self.user / "nand" / "nand_file").is_file())

    def test_config_points_into_runtime(self):
        self.prepare()
        text = (self.user / "config" / "qt-config.ini").read_text(
            encoding="utf-8")
        self.assertIn("nand_directory", text)
        self.assertIn(str(self.user / "nand").replace("\\", "/"), text)


if __name__ == "__main__":
    unittest.main()
