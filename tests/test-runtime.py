"""Check the project image, editor startup, and installed runtime receipt."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import tomllib
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path("/opt/zufe")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(RUNTIME.is_dir(), "Requires the Quarto runtime image")
class RuntimeMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        metadata = RUNTIME / "runtime.json"
        if not metadata.is_file():
            raise RuntimeError("Runtime build metadata is missing; rebuild the project image")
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

    def test_runtime_sources_match_receipt(self):
        recorded = self.receipt["files_sha256"]
        required = {
            "/opt/zufe/Dockerfile.local", "/opt/zufe/debian-packages.txt",
            "/opt/zufe/tool-downloads.json", "/etc/fonts/conf.d/99-zufe-fonts.conf",
        }
        required.update(str(path) for folder in (RUNTIME / "fonts", Path("/fonts"))
                        for path in folder.rglob("*")
                        if path.is_file() and "__pycache__" not in path.parts)
        self.assertTrue(required <= recorded.keys(), f"Unrecorded runtime files: {required - recorded.keys()}")
        for name, expected in recorded.items():
            with self.subTest(file=name):
                self.assertEqual(digest(Path(name)), expected)
        self.assertEqual(json.loads((RUNTIME / "tool-downloads.json").read_text()), self.receipt["tools"])

    def test_verification_dependencies_match_published_base(self):
        lock = tomllib.loads((ROOT / "scripts/verify.py.lock").read_text())
        for package in lock["package"]:
            with self.subTest(package=package["name"]):
                self.assertEqual(importlib.metadata.version(package["name"]), package["version"],
                                 "Verification dependencies changed; publish and pin a new base image")

    def test_fontconfig_finds_nine_read_only_original_faces(self):
        listing = subprocess.check_output(
            ["fc-list", "--format=%{file}\t%{postscriptname}\n"], text=True)
        installed = {Path(filename): name for line in listing.splitlines()
                     for filename, name in [line.split("\t", 1)] if filename.startswith("/fonts/")}
        self.assertEqual(set(installed.values()), {
            "SimSun", "SimHei", "KaiTi", "FangSong", "LiSu", "TimesNewRomanPSMT",
            "TimesNewRomanPS-BoldMT", "TimesNewRomanPS-ItalicMT", "TimesNewRomanPS-BoldItalicMT",
        })
        self.assertEqual(len(installed), 9)
        self.assertFalse(Path("/fonts").stat().st_mode & 0o222)
        for path in installed:
            with self.subTest(font=path.name):
                self.assertFalse(path.stat().st_mode & 0o222)
                self.assertTrue(os.access(path, os.R_OK))
                self.assertEqual(digest(path), self.receipt["files_sha256"][str(path)])
        self.assertEqual(set(Path("/fonts").iterdir()), set(installed))

    def test_debian_package_inventory_matches_installed_runtime(self):
        inventory = RUNTIME / "debian-packages.txt"
        actual = subprocess.check_output(["dpkg-query", "-W"])
        self.assertEqual(actual, inventory.read_bytes())
        self.assertFalse(list(Path("/var/cache/apt/archives").glob("*.deb")),
                         "Downloaded packages must stay outside the runtime image")
        self.assertFalse(list(Path("/var/lib/apt/lists").glob("*_Packages*")),
                         "APT indexes must stay outside the runtime image")
        self.assertFalse(Path("/usr/bin/aria2c").exists(),
                         "The build-only downloader must stay outside the runtime image")


class ComposeBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.configuration = yaml.safe_load((ROOT / ".docker/compose.yaml").read_text())
        cls.services = cls.configuration["services"]

    def test_compose_builds_locally_and_mounts_only_the_workspace(self):
        self.assertEqual(set(self.services), {"render"})
        render = self.services["render"]
        self.assertEqual(render["pull_policy"], "never")
        context = ROOT / ".docker" / render["build"]["context"]
        self.assertEqual((context / render["build"]["dockerfile"]).resolve(), ROOT / ".docker/Dockerfile.local")
        self.assertNotIn(render["user"], ("root", "0", 0))
        self.assertEqual(render["command"][:2], ["quarto", "render"])
        self.assertEqual(render["working_dir"], "/work")
        self.assertNotIn("volumes", self.configuration)
        self.assertEqual(len(render["volumes"]), 1)
        project_mount = render["volumes"][0]
        self.assertEqual((project_mount["type"], project_mount["target"]), ("bind", "/work"))
        self.assertFalse(project_mount["bind"]["create_host_path"])
        self.assertFalse(project_mount.get("read_only", False))

    def test_editor_builds_local_image_and_uses_its_installed_fonts(self):
        editor = json.loads((ROOT / ".devcontainer/devcontainer.json").read_text())
        command = editor["initializeCommand"]
        self.assertEqual(command[:2], ["docker", "build"])
        self.assertEqual(command[command.index("--tag") + 1], editor["image"])
        self.assertEqual(command[command.index("--file") + 1], "${localWorkspaceFolder}/.docker/Dockerfile.local")
        self.assertEqual(command[-1], "${localWorkspaceFolder}")
        self.assertFalse(editor.get("mounts"), "Image fonts must not be hidden by a volume")
        self.assertEqual(editor["workspaceMount"], "source=${localWorkspaceFolder},target=/work,type=bind")
        self.assertEqual(editor["workspaceFolder"], "/work")
        self.assertNotIn(editor["remoteUser"], ("root", "0", 0))
        self.assertIn("quarto.quarto", editor["customizations"]["vscode"]["extensions"])


if __name__ == "__main__":
    unittest.main()
