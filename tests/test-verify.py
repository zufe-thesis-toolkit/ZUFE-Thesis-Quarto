"""Runner safety contracts; run directly inside the verification image."""

import importlib.util
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

SPEC = importlib.util.spec_from_file_location("verify_runner", Path(__file__).resolve().parents[1] / "scripts/verify.py")
runner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runner
SPEC.loader.exec_module(runner)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="zufe runner 空格 ")))

    def test_command_failure_keeps_output_and_exit_status(self):
        log = self.root / "nested/run.log"
        command = [sys.executable, "-c", "import sys; print('failure diagnostic'); sys.exit(7)"]
        with self.assertRaisesRegex(AssertionError, "Expected command to succeed"):
            runner.run(command, self.root, log)
        self.assertIn("failure diagnostic", log.read_text())
        self.assertIn("failure diagnostic", runner.run(command, self.root, log, expect_failure=True))

    def test_timeout_stops_descendants_and_keeps_live_log(self):
        child = self.root / "child.py"
        child.write_text(
            "import os,signal,time\nfrom pathlib import Path\n"
            "signal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
            "Path('child.pid').write_text(str(os.getpid()))\n"
            "while True:\n Path('heartbeat').write_text(str(time.monotonic())); time.sleep(.05)\n"
        )
        parent = self.root / "parent.py"
        parent.write_text(
            "import subprocess,sys,time\n"
            "print('before timeout',flush=True)\n"
            "subprocess.Popen([sys.executable,'child.py'])\n"
            "time.sleep(30)\n"
        )
        log = self.root / "timeout.log"
        try:
            with self.assertRaises(subprocess.TimeoutExpired):
                runner.run([sys.executable, str(parent)], self.root, log, timeout=.7)
            self.assertIn("before timeout", log.read_text())
            heartbeat = (self.root / "heartbeat").read_text()
            time.sleep(.2)
            self.assertEqual((self.root / "heartbeat").read_text(), heartbeat)
        finally:
            if (self.root / "child.pid").exists():
                try:
                    os.kill(int((self.root / "child.pid").read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_sigterm_stops_parallel_commands_and_restores_handlers(self):
        previous = signal.getsignal(signal.SIGTERM)
        with runner.command_signals():
            self.assertIsNot(signal.getsignal(signal.SIGTERM), previous)
        self.assertIs(signal.getsignal(signal.SIGTERM), previous)
        (self.root / "engine.py").write_text(
            "import os,signal,sys,time\nfrom pathlib import Path\n"
            "name=sys.argv[1]\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
            "Path(name+'.pid').write_text(str(os.getpid()))\n"
            "print('ready '+name,flush=True)\n"
            "while True:\n Path(name+'.heartbeat').write_text(str(time.monotonic()));time.sleep(.05)\n"
        )
        (self.root / "worker.py").write_text(
            "import importlib.util,sys\nfrom pathlib import Path\nfrom concurrent.futures import ThreadPoolExecutor\n"
            f"spec=importlib.util.spec_from_file_location('runner',{str(Path(runner.__file__))!r})\n"
            "r=importlib.util.module_from_spec(spec);sys.modules[spec.name]=r;spec.loader.exec_module(r)\n"
            "with r.command_signals():\n with ThreadPoolExecutor(max_workers=2) as pool:\n"
            "  futures=[pool.submit(r.run,[sys.executable,'engine.py',name],Path.cwd(),Path(name+'.log')) for name in ('one','two','queued')]\n"
            "  for future in futures:future.result()\n"
        )
        worker = subprocess.Popen([sys.executable, "worker.py"], cwd=self.root,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if all((self.root / f"{name}.heartbeat").exists() for name in ("one", "two")):
                    break
                time.sleep(.03)
            self.assertTrue(all((self.root / f"{name}.heartbeat").exists() for name in ("one", "two")))
            worker.terminate()
            self.assertEqual(worker.wait(timeout=5), 143)
            self.assertFalse((self.root / "queued.pid").exists())
            before = [(self.root / f"{name}.heartbeat").read_text() for name in ("one", "two")]
            time.sleep(.2)
            self.assertEqual(before, [(self.root / f"{name}.heartbeat").read_text() for name in ("one", "two")])
            for name in ("one", "two"):
                self.assertIn(f"ready {name}", (self.root / f"{name}.log").read_text())
        finally:
            if worker.poll() is None:
                worker.kill()
                worker.wait()
            for pid_file in self.root.glob("*.pid"):
                try:
                    os.killpg(int(pid_file.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_installation_archive_excludes_maintainer_and_private_files(self):
        # A mounted worktree or a source archive must work without .git metadata.
        keep = {
            ".gitignore", ".quartoignore", "LICENSE", "_quarto.yml", "index.qmd", "references.bib",
            ".vscode/settings.json", ".vscode/tasks.json", "preview/live.ts", "preview/tinymist.ts", "preview/viewer.html",
            "preview/bin/quarto", "preview/bin/tools/pandoc",
            "article/introduction.qmd", "assets/workflow.pdf", "assets/workflow.typ",
            "_extensions/zufe-thesis/LICENSE", "_extensions/zufe-thesis/pdf/LICENSE",
            "_extensions/zufe-thesis/docx/LICENSE",
            "_extensions/zufe-thesis/_extension.yml",
            "_extensions/zufe-thesis/pdf/zufe-quarto-assets/.gitignore",
            "_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/.gitkeep",
            "_extensions/other/zufe-quarto-assets/fonts/.gitkeep",
            "_extensions/zufe-thesis/pdf/zufe-quarto-assets/InitFile/school.png",
            ".dockerignore", ".devcontainer/devcontainer.json", ".docker/Dockerfile.local",
            ".docker/build.cmd", ".docker/build.sh", ".docker/registries.txt", ".docker/prefetch.py", ".docker/quarto.sh",
            ".docker/compose.yaml", ".docker/fonts.conf", ".docker/fonts/setup.py",
            ".docker/fonts/sources.json", ".docker/fonts/README.md", ".docker/fonts/licenses/corefonts.txt",
        }
        discard = {
            "_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/private.ttf",
            "_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/SOURCES.json",
            "_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/renamed-font.bin",
            "_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/nested/.gitkeep",
            "assets/renamed.TtF", "assets/alternate.WOFF2", "assets/old.dfont",
            ".work/private.otf", "papers/.quarto/font-cache.txt", "_output/thesis.pdf",
            "papers/zufe-quarto-assets/misc/cover.tex", "papers/zufe-quarto.cls",
            "docs/media/demo.mp4", "docs/media/demo.gif", "docs/media/nested/poster.png",
            ".github/README.md", ".github/CONTRIBUTING.md", "SECURITY.md", ".gitattributes", ".github/workflows/check.yml",
            "scripts/check.sh", "docs/options.md", "tests/fixture.qmd", "notes/experiment.qmd",
            ".docker/Dockerfile", ".docker/requirements.txt", ".docker/private.env", ".docker/fonts/private.ttf", "zufe",
            ".devcontainer/private.json", ".vscode/extensions.json",
            "assets/.env", "_extensions/zufe-thesis/.env", "article/.quarto/cache.txt",
        }
        for relative in keep | discard:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("" if path.name == ".gitkeep" else "fixture")
        (self.root / ".git").write_text("gitdir: /unavailable/host/worktree\n")
        archive = runner.installation_archive(self.root, self.root)
        with zipfile.ZipFile(archive) as package:
            self.assertEqual(set(package.namelist()), keep)

    def test_process_group_permission_error_requires_no_live_members(self):
        process = Mock(pid=12345)
        for state in ("Z", "S"):
            with self.subTest(state=state), patch.object(os, "killpg", side_effect=PermissionError), \
                    patch.object(subprocess, "check_output", return_value=f"12345 {state}\n"):
                if state == "Z":
                    runner.stop_process_tree(process)
                    process.wait.assert_called_with(timeout=10)
                else:
                    with self.assertRaises(PermissionError):
                        runner.stop_process_tree(process)

    def test_cleanup_ignores_repeated_interruptions_and_restores_handler(self):
        def interrupt(number, frame):
            raise KeyboardInterrupt

        previous = signal.signal(signal.SIGTERM, interrupt)
        self.addCleanup(signal.signal, signal.SIGTERM, previous)
        process = Mock(pid=12345)
        with patch.object(os, "killpg"), patch.object(
                time, "sleep", side_effect=lambda _: os.kill(os.getpid(), signal.SIGTERM)):
            try:
                runner.stop_process_tree(process)
            except KeyboardInterrupt:
                self.fail("A repeated signal interrupted process-group cleanup")
        process.wait.assert_called_once_with(timeout=10)
        self.assertIs(signal.getsignal(signal.SIGTERM), interrupt)

    def test_cli_scopes_keep_full_matrix_and_isolate_targeted_runs(self):
        hooks = ("native_layout_checks", "code_style_checks", "font_integration_checks",
                 "negative_checks", "lifecycle_checks")
        for name, arguments, expected_cases, expected_hooks in (
            ("full", [], 15, [2, 1, 1, 1, 1]),
            ("case", ["--case", "master"], 1, [0, 0, 0, 0, 0]),
            ("fonts", ["--only", "font-integration"], 0, [0, 0, 1, 0, 0]),
        ):
            work = self.root / name
            commands = [str(runner.__file__), "--source", "fixture.zip", "--work-dir", str(work), *arguments]
            with self.subTest(scope=name), patch.object(sys, "argv", commands), \
                    patch.object(runner, "run", return_value="test runtime"), \
                    patch.object(runner, "render_case", return_value={}) as render, \
                    patch.multiple(runner, **{hook: Mock() for hook in hooks}):
                self.assertEqual(runner.main(), 0)
                self.assertEqual(render.call_count, expected_cases)
                self.assertEqual([getattr(runner, hook).call_count for hook in hooks], expected_hooks)
                if name == "full":
                    self.assertEqual([call.args[0] for call in render.call_args_list[:10]], list(runner.CASES))

    def test_font_role_acceptance_reads_actual_pdf_text_fonts(self):
        pdf = self.root / "roles.pdf"
        writer = PdfWriter()
        page = writer.add_blank_page(width=300, height=300)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
        contents = DecodedStreamObject()
        contents.set_data(b"BT /F1 12 Tf 40 100 Td (ROLEBODY) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(contents)
        writer.write(pdf)
        valid = runner.FontExpectation("body", "ROLEBODY", "Helvetica", size_bp=12, stroke=False)
        found = runner.inspect_font_roles(pdf, [valid])
        self.assertEqual(found["body"][0]["fonts"], ["Helvetica"])
        for message, expectations in (
            ("Wrong body font", [runner.FontExpectation("body", "ROLEBODY", "Times-Roman")]),
            ("Wrong body size", [runner.FontExpectation("body", "ROLEBODY", "Helvetica", size_bp=10.5)]),
            ("wrong stroke", [runner.FontExpectation("body", "ROLEBODY", "Helvetica", stroke=True)]),
            ("Missing font-role anchor", [runner.FontExpectation("body", "ABSENT", "Helvetica")]),
            ("must be unique", [valid, valid]),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(AssertionError, message):
                runner.inspect_font_roles(pdf, expectations)


if __name__ == "__main__":
    unittest.main()
