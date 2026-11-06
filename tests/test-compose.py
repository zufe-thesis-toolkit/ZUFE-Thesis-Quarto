"""Check Docker service boundaries and compiler failures without a Docker daemon."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class ComposeBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.configuration = yaml.safe_load((ROOT / ".docker/compose.yaml").read_text())
        cls.services = cls.configuration["services"]

    def test_render_build_consumes_the_tex_service_result(self):
        self.assertEqual(set(self.services), {"tex", "render"})
        base = self.services["tex"]
        render = self.services["render"]
        context_name = render["build"]["args"]["TEX_IMAGE"]
        self.assertEqual(render["build"]["additional_contexts"][context_name], "service:tex")
        for service in (base, render):
            self.assertEqual(service["pull_policy"], "never")
            build = service["build"]
            context = ROOT / ".docker" / build["context"]
            self.assertTrue((context / build["dockerfile"]).is_file())

    def test_font_preparation_is_isolated_from_offline_rendering(self):
        base = self.services["tex"]
        render = self.services["render"]
        self.assertEqual(base["command"], ["sh", "-c", "zufe-fonts bootstrap >/dev/null"])
        self.assertEqual(render["depends_on"]["tex"]["condition"],
                         "service_completed_successfully")
        self.assertEqual(render["network_mode"], "none")
        self.assertEqual(render["command"][:2], ["quarto", "render"])
        self.assertIn("ZUFE_FONT_MANIFEST_SHA256", render["environment"])
        self.assertEqual(len(base["volumes"]), 1)
        preparation_mount = base["volumes"][0]
        font_mount = next(mount for mount in render["volumes"] if mount["target"] == "/fonts")
        project_mount = next(mount for mount in render["volumes"] if mount["target"] == "/work")
        self.assertEqual(preparation_mount["target"], "/fonts")
        self.assertEqual(preparation_mount["type"], "volume")
        self.assertEqual(preparation_mount["source"], font_mount["source"])
        self.assertFalse(preparation_mount.get("read_only", False))
        self.assertTrue(font_mount["read_only"])
        self.assertEqual(project_mount["type"], "bind")
        self.assertFalse(project_mount["bind"]["create_host_path"])
        self.assertFalse(project_mount.get("read_only", False))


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
if [ "${0##*/}" = zufe-fonts ] && [ "${1:-}" = bootstrap ]; then
    printf 'bootstrap-json\\n'
    printf 'bootstrap-progress\\n' >&2
fi
if [ -n "${ZUFE_TEST_FAILURE:-}" ] && [ "${1:-}" = "$ZUFE_TEST_FAILURE" ]; then exit 39; fi
''')
        mock.chmod(0o755)
        for command in ("zufe-fonts", "quarto", "latexmk", "xelatex", "lualatex", "pdflatex", "bash"):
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
            ["sh", str(ROOT / ".docker/tex/zufe-run"), *arguments],
            env=environment, capture_output=True, text=True, check=False,
        )
        calls = [call.split("\0") for call in self.log.read_text().split("\0\0") if call]
        return result, calls

    def test_information_and_font_diagnostics_do_not_initialize_fonts(self):
        for compiler in ("quarto", "latexmk", "xelatex", "lualatex", "pdflatex"):
            for flag in ("--version", "-v", "--help", "-h"):
                with self.subTest(compiler=compiler, flag=flag):
                    result, calls = self.run_entrypoint(compiler, flag, snapshot="test-snapshot")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(calls, [[compiler, flag]])
        result, calls = self.run_entrypoint("zufe-fonts", "status", snapshot="test-snapshot")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [["zufe-fonts", "status"]])

    def test_compilers_prepare_fonts_before_execution(self):
        for compiler in ("quarto", "latexmk", "xelatex", "lualatex", "pdflatex"):
            with self.subTest(compiler=compiler):
                result, calls = self.run_entrypoint(compiler, "document with spaces.tex")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls, [["zufe-fonts", "bootstrap"],
                                         [compiler, "document with spaces.tex"]])

    def test_initialization_preserves_progress_and_failure_status(self):
        configuration = yaml.safe_load((ROOT / ".docker/compose.yaml").read_text())
        command = configuration["services"]["tex"]["command"]
        for failure, expected_status in (("", 0), ("bootstrap", 39)):
            with self.subTest(failure=failure):
                result, calls = self.run_entrypoint(*command, failure=failure)
                self.assertEqual(result.returncode, expected_status, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "bootstrap-progress\n")
                self.assertEqual(calls, [["zufe-fonts", "bootstrap"]])

    def test_snapshot_and_cache_failures_block_compilation(self):
        expected = [["zufe-fonts", "bootstrap"],
                    ["zufe-fonts", "verify", "--expect-manifest-sha256", "test-snapshot"],
                    ["quarto", "render", "index.qmd"]]
        result, calls = self.run_entrypoint("quarto", "render", "index.qmd", snapshot="test-snapshot")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, expected)
        for failure, call_count in (("bootstrap", 1), ("verify", 2)):
            with self.subTest(failure=failure):
                result, calls = self.run_entrypoint("quarto", "render", "index.qmd",
                                                  failure=failure, snapshot="test-snapshot")
                self.assertEqual(result.returncode, 39, result.stderr)
                self.assertEqual(calls, expected[:call_count])

    def test_custom_commands_verify_snapshots_before_execution(self):
        command = ["bash", "scripts/check.sh", "--contracts"]
        verification = ["zufe-fonts", "verify", "--expect-manifest-sha256", "test-snapshot"]
        result, calls = self.run_entrypoint(*command)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [command])
        result, calls = self.run_entrypoint(*command, snapshot="test-snapshot")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [verification, command])
        result, calls = self.run_entrypoint(*command, snapshot="test-snapshot", failure="verify")
        self.assertEqual(result.returncode, 39, result.stderr)
        self.assertEqual(calls, [verification])


if __name__ == "__main__":
    unittest.main()
