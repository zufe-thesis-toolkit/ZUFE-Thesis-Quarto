"""Check that the built image describes its installed, locked runtime accurately."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path("/opt/zufe")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(RUNTIME.is_dir(), "Requires the Quarto runtime image")
class RuntimeMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        metadata = RUNTIME / "quarto-build.json"
        if not metadata.is_file():
            raise RuntimeError("Runtime build metadata is missing; rebuild the Quarto image")
        cls.receipt = json.loads(metadata.read_text())

    def test_recorded_tool_versions_match_executables(self):
        self.assertEqual(self.receipt["schema_version"], 1)
        for tool in ("quarto", "uv", "python3", "xelatex", "biber"):
            with self.subTest(tool=tool):
                actual = subprocess.check_output([tool, "--version"], text=True).strip()
                self.assertEqual(self.receipt["versions"][tool], actual)
        self.assertEqual(self.receipt["tools"]["quarto"]["version"],
                         self.receipt["versions"]["quarto"])
        self.assertTrue(self.receipt["versions"]["uv"].startswith(
            "uv " + self.receipt["tools"]["uv"]["version"]))

    def test_verification_lock_matches_image_and_checkout(self):
        expected = self.receipt["verification_lock_sha256"]
        self.assertEqual(digest(RUNTIME / "verification/verify.py.lock"), expected)
        self.assertEqual(digest(ROOT / "scripts/verify.py.lock"), expected,
                         "Verification dependencies changed; rebuild the Quarto image")

    def test_inherited_tex_runtime_and_sources_match_receipt(self):
        metadata = RUNTIME / "tex-build.json"
        self.assertEqual(digest(metadata), self.receipt["tex_runtime_sha256"])
        base = json.loads(metadata.read_text())
        for name, expected in base["files_sha256"].items():
            with self.subTest(file=name):
                self.assertEqual(digest(Path(name)), expected)
        for tool, expected in base["versions"].items():
            self.assertEqual(subprocess.check_output([tool, "--version"], text=True).strip(), expected)

    def test_debian_package_inventory_matches_installed_runtime(self):
        inventory = RUNTIME / "quarto-debian-packages.txt"
        self.assertEqual(digest(inventory), self.receipt["debian_packages_sha256"])
        actual = subprocess.check_output(["dpkg-query", "-W"])
        self.assertEqual(actual, inventory.read_bytes())


if __name__ == "__main__":
    unittest.main()
