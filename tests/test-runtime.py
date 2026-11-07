"""Check the project image, editor startup, and installed runtime receipt."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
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
            "/opt/zufe/Dockerfile", "/opt/zufe/debian-packages.txt",
            "/opt/zufe/verification/verify.py", "/opt/zufe/verification/verify.py.lock",
            "/opt/zufe/tool-downloads.json", "/usr/local/bin/zufe-run",
            "/usr/local/bin/zufe-fonts", "/etc/fonts/conf.d/99-zufe-fonts.conf",
        }
        required.update(str(path) for folder in (RUNTIME / "fonts", Path("/fonts"))
                        for path in folder.rglob("*")
                        if path.is_file() and "__pycache__" not in path.parts)
        required.add("/fonts/manifest.json")
        self.assertTrue(required <= recorded.keys(), f"Unrecorded runtime files: {required - recorded.keys()}")
        for name, expected in recorded.items():
            with self.subTest(file=name):
                self.assertEqual(digest(Path(name)), expected)
        self.assertEqual(json.loads((RUNTIME / "tool-downloads.json").read_text()), self.receipt["tools"])
        self.assertEqual(digest(ROOT / "scripts/verify.py.lock"),
                         recorded["/opt/zufe/verification/verify.py.lock"],
                         "Verification dependencies changed; rebuild the project image")

    def test_image_fonts_are_complete_verified_and_read_only(self):
        report = json.loads(subprocess.check_output(["zufe-fonts", "verify"], text=True))
        self.assertEqual(report["status"], "verified")
        self.assertEqual(set(report["fonts"]), {
            "song", "hei", "kai", "fs", "li", "times", "times-bold", "times-italic", "times-bi",
        })
        self.assertEqual(report["missing"], [])
        self.assertFalse(Path("/fonts").stat().st_mode & 0o222)
        self.assertEqual(report["manifest_sha256"],
                         self.receipt["files_sha256"]["/fonts/manifest.json"])
        for row in report["fonts"].values():
            path = Path("/fonts") / row["file"]
            with self.subTest(font=path.name):
                self.assertFalse(path.stat().st_mode & 0o222)
                self.assertTrue(os.access(path, os.R_OK))
                self.assertEqual(row["sha256"], self.receipt["files_sha256"][str(path)])

    def test_debian_package_inventory_matches_installed_runtime(self):
        inventory = RUNTIME / "debian-packages.txt"
        actual = subprocess.check_output(["dpkg-query", "-W"])
        self.assertEqual(actual, inventory.read_bytes())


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
        self.assertEqual((context / render["build"]["dockerfile"]).resolve(), ROOT / ".docker/Dockerfile")
        self.assertNotIn(render["user"], ("root", "0", 0))
        self.assertEqual(render["command"][:2], ["quarto", "render"])
        self.assertIn("ZUFE_FONT_MANIFEST_SHA256", render["environment"])
        self.assertEqual(render["working_dir"], "/work")
        self.assertNotIn("volumes", self.configuration)
        self.assertEqual(len(render["volumes"]), 1)
        project_mount = render["volumes"][0]
        self.assertEqual((project_mount["type"], project_mount["target"]), ("bind", "/work"))
        self.assertFalse(project_mount["bind"]["create_host_path"])
        self.assertFalse(project_mount.get("read_only", False))

    def test_editor_builds_local_image_and_waits_for_offline_pin_check(self):
        editor = json.loads((ROOT / ".devcontainer/devcontainer.json").read_text())
        command = editor["initializeCommand"]
        self.assertEqual(command[:2], ["docker", "build"])
        self.assertEqual(command[command.index("--tag") + 1], editor["image"])
        self.assertEqual(command[command.index("--file") + 1], "${localWorkspaceFolder}/.docker/Dockerfile")
        self.assertEqual(command[-1], "${localWorkspaceFolder}")
        self.assertFalse(editor.get("mounts"), "Image fonts must not be hidden by a volume")
        self.assertEqual(editor["workspaceMount"], "source=${localWorkspaceFolder},target=/work,type=bind")
        self.assertEqual(editor["workspaceFolder"], "/work")
        self.assertNotIn(editor["remoteUser"], ("root", "0", 0))
        self.assertEqual(editor["containerEnv"]["ZUFE_FONT_MANIFEST_SHA256"],
                         "${localEnv:ZUFE_FONT_MANIFEST_SHA256:}")
        self.assertEqual(editor["postStartCommand"], ["zufe-run", "true"])
        self.assertEqual(editor["waitFor"], "postStartCommand")
        self.assertIn("quarto.quarto", editor["customizations"]["vscode"]["extensions"])


class EntrypointTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="zufe entrypoint ")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.log = self.directory / "calls"
        mock = self.directory / "mock-tool"
        mock.write_text('''#!/bin/sh
set -eu
{ printf '%s\\000' "${0##*/}" "$@"; printf '\\000'; } >> "$ZUFE_TEST_LOG"
if [ -n "${ZUFE_TEST_FAILURE:-}" ] && [ "${1:-}" = "$ZUFE_TEST_FAILURE" ]; then exit 39; fi
''')
        mock.chmod(0o755)
        for command in ("zufe-fonts", "quarto", "latexmk", "xelatex", "lualatex", "pdflatex", "bash", "true"):
            (self.directory / command).symlink_to(mock)

    def run_entrypoint(self, *arguments: str, failure: str = "", snapshot: str = ""):
        self.log.unlink(missing_ok=True)
        environment = {
            **os.environ,
            "PATH": str(self.directory) + os.pathsep + os.environ["PATH"],
            "ZUFE_TEST_LOG": str(self.log),
            "ZUFE_TEST_FAILURE": failure,
            "ZUFE_FONT_MANIFEST_SHA256": snapshot,
        }
        result = subprocess.run(
            ["sh", str(ROOT / ".docker/zufe-run"), *arguments],
            env=environment, capture_output=True, text=True, check=False,
        )
        logged = self.log.read_text() if self.log.exists() else ""
        calls = [call.split("\0") for call in logged.split("\0\0") if call]
        return result, calls

    def test_information_and_font_diagnostics_skip_implicit_verification(self):
        for compiler in ("quarto", "latexmk", "xelatex", "lualatex", "pdflatex"):
            for flag in ("--version", "-v", "--help", "-h"):
                with self.subTest(compiler=compiler, flag=flag):
                    result, calls = self.run_entrypoint(compiler, flag, snapshot="test-snapshot")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(calls, [[compiler, flag]])
        result, calls = self.run_entrypoint("zufe-fonts", "status", snapshot="test-snapshot")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [["zufe-fonts", "status"]])

    def test_compilers_only_verify_image_fonts_before_execution(self):
        for compiler in ("quarto", "latexmk", "xelatex", "lualatex", "pdflatex"):
            with self.subTest(compiler=compiler):
                result, calls = self.run_entrypoint(compiler, "document with spaces.tex")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls, [["zufe-fonts", "verify"],
                                         [compiler, "document with spaces.tex"]])
                result, calls = self.run_entrypoint(compiler, "document with spaces.tex", failure="verify")
                self.assertEqual(result.returncode, 39, result.stderr)
                self.assertEqual(calls, [["zufe-fonts", "verify"]])

    def test_optional_snapshot_pin_is_checked_once_and_failure_blocks_compilation(self):
        verification = ["zufe-fonts", "verify", "--expect-manifest-sha256", "test-snapshot"]
        command = ["quarto", "render", "index.qmd"]
        result, calls = self.run_entrypoint(*command, snapshot="test-snapshot")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [verification, command])
        result, calls = self.run_entrypoint(*command, snapshot="test-snapshot", failure="verify")
        self.assertEqual(result.returncode, 39, result.stderr)
        self.assertEqual(calls, [verification])

    def test_custom_command_and_editor_hook_enforce_optional_pin_without_download(self):
        hook = json.loads((ROOT / ".devcontainer/devcontainer.json").read_text())["postStartCommand"]
        verification = ["zufe-fonts", "verify", "--expect-manifest-sha256", "test-snapshot"]
        for command in (["bash", "scripts/check.sh", "--contracts"], hook[1:]):
            for snapshot, failure in (("", ""), ("test-snapshot", ""), ("test-snapshot", "verify")):
                with self.subTest(command=command, snapshot=snapshot, failure=failure):
                    result, calls = self.run_entrypoint(*command, snapshot=snapshot, failure=failure)
                    expected = [verification] if snapshot else []
                    if not failure:
                        expected.append(command)
                    self.assertEqual(result.returncode, 39 if failure else 0, result.stderr)
                    self.assertEqual(calls, expected)


if __name__ == "__main__":
    unittest.main()
