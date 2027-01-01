"""Regression tests for source pins in local and released firmware inputs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CHECKER = Path(__file__).resolve().parents[2] / "buildroot-external/package/s31-firmware/check-source.py"


class SourcePinTests(unittest.TestCase):
    def check_manifest(self, project="producer", linux="kernel", dirty=None):
        sources = {name: {"commit": revision, "dirty": name == dirty}
                   for name, revision in (("project", project), ("linux", linux),
                                          ("opensbi", "boot"), ("uboot", "loader"))}
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "firmware-inputs.json"
            manifest.write_text(json.dumps({"provenance": {"sources": sources}}))
            return subprocess.run([sys.executable, str(CHECKER), str(manifest),
                                   "producer", "kernel"], capture_output=True, text=True)

    def test_matching_clean_archive(self):
        self.assertEqual(self.check_manifest().returncode, 0)

    def test_stale_linux_is_rejected(self):
        result = self.check_manifest(linux="old-kernel")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expects linux kernel, got old-kernel", result.stderr)

    def test_stale_producer_is_rejected(self):
        self.assertNotEqual(self.check_manifest(project="old-producer").returncode, 0)

    def test_dirty_dependency_is_rejected(self):
        for name in ("project", "linux", "opensbi", "uboot"):
            with self.subTest(source=name):
                result = self.check_manifest(dirty=name)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(name, result.stderr)


if __name__ == "__main__":
    unittest.main()
