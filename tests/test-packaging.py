"""Check real Quarto installation and Git protection without TeX or private fonts.

Requires Git and Quarto. Optional --render also verifies renamed-entry PDFs
and starter preview using directory/system fonts and existing TeX.
All Git indexes, installations and render outputs belong to temporary projects.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from contextlib import redirect_stderr, suppress
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = Path("_extensions/zufe-thesis")
FONT_DIRECTORY = EXTENSION / "zufe-quarto-assets/fonts"
FONT_GUARD = FONT_DIRECTORY.parent / ".gitignore"
FONT_PLACEHOLDER = FONT_DIRECTORY / ".gitkeep"
FONT_SUFFIXES = {".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2", ".dfont", ".pfa", ".pfb"}
RENDER = "--render" in sys.argv
HIDDEN_SENTINELS = (".env", ".gitignore.local", ".gitignore-private/secret", ".private/secret")
if RENDER:
    sys.argv.remove("--render")

FONT_SPEC = importlib.util.spec_from_file_location("packaging_fonts", ROOT / EXTENSION / "font_lock.py")
font_loader = importlib.util.module_from_spec(FONT_SPEC)
FONT_SPEC.loader.exec_module(font_loader)
CANCELLED_SIGNAL = signal.SIGINT


def stage_test_fonts(source: Path, destination: Path, lock_path: Path = ROOT / EXTENSION / "fonts.lock.json") -> dict:
    """Resolve real directory/system fonts before testing an isolated offline installation."""
    lock = font_loader.load_lock(lock_path)
    warnings = []
    selected, missing = font_loader.resolve(lock, source, diagnostics=warnings)
    if warnings:
        print("\n".join(warnings), file=sys.stderr)
    if missing:
        raise RuntimeError("Missing required fonts: " + ", ".join(row["required"] for row in missing))
    # 分目录避免同名覆盖；按清单命名，避免系统原名触发另一字形的本地文件名校验。
    for identity, row in selected.items():
        original = Path(row["path"])
        target = destination / identity / lock["fonts"][identity]["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, target)
    return selected


def stop_process_tree(process: subprocess.Popen) -> None:
    """Stop an owned command group, including TERM-resistant engine helpers."""
    previous = {}
    if threading.current_thread() is threading.main_thread():
        for number in (signal.SIGINT, signal.SIGTERM):
            previous[number] = signal.signal(number, signal.SIG_IGN)
    try:
        if os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGTERM)
                time.sleep(0.2)
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except PermissionError:
                # macOS 对仅剩僵尸的组可能返回 EPERM；仍有活成员就不能忽略。
                states = subprocess.run(["ps", "-axo", "pgid=,stat="], capture_output=True,
                                        text=True, timeout=5, check=True).stdout.splitlines()
                if any(group == str(process.pid) and not state.startswith("Z")
                       for group, state in (row.split() for row in states)):
                    raise
        else:
            try:
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
            finally:
                if process.poll() is None:
                    process.kill()
        process.wait(timeout=5)
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


def run(command: list[str], directory: Path, *, env: dict[str, str] | None = None,
        timeout: float = 180) -> str:
    """Keep command output on timeout and close the entire owned process group."""
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen(
            command, cwd=directory, env=env, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=os.name == "posix",
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        )
        try:
            status = process.wait(timeout=timeout)
        except BaseException as error:
            try:
                stop_process_tree(process)
            finally:
                log.seek(0)
                # 现有 check.sh 会把这段输出保存在 packaging-pdf.log；临时目录随后可安全清理。
                print(log.read().decode("utf-8", errors="replace"), file=sys.stderr)
            if isinstance(error, subprocess.TimeoutExpired):
                raise RuntimeError(f"{command!r} timed out after {timeout}s; captured output is above") from error
            raise
        log.seek(0)
        output = log.read().decode("utf-8", errors="replace")
    if status:
        raise RuntimeError(f"{command!r} failed ({status}):\n{output}")
    return output


def interrupt(number, _frame):
    # unittest 会将 SystemExit 当成单项错误后继续；KeyboardInterrupt 才会停止整个测试进程。
    global CANCELLED_SIGNAL
    CANCELLED_SIGNAL = number
    raise KeyboardInterrupt


def git(*arguments: str, directory: Path) -> str:
    # 避免开发者的全局 ignore、签名、hook 掩盖安装项目自身的防护行为。
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return run(["git", *arguments], directory, env=env)


@unittest.skipUnless(os.name == "posix", "POSIX process-group cancellation")
class ProcessTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="zufe command test ")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.addCleanup(self.clean_engine)
        (self.work / "child.py").write_text(
            "import os,signal,time\nfrom pathlib import Path\n"
            "signal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
            "Path('child.pid').write_text(str(os.getpid()))\n"
            "print('child-ready',flush=True)\n"
            "while True:\n Path('heartbeat').write_text(str(time.monotonic()));time.sleep(.05)\n"
        )
        (self.work / "engine.py").write_text(
            "import os,subprocess,sys,time\nfrom pathlib import Path\n"
            "Path('engine.pid').write_text(str(os.getpid()))\n"
            "print('before-timeout',flush=True)\n"
            "subprocess.Popen([sys.executable,'child.py'])\ntime.sleep(30)\n"
        )

    def clean_engine(self):
        if (self.work / "engine.pid").exists():
            with suppress(ProcessLookupError, PermissionError):
                os.killpg(int((self.work / "engine.pid").read_text()), signal.SIGKILL)

    def assert_engine_stopped(self):
        before = (self.work / "heartbeat").read_text()
        time.sleep(.15)
        self.assertEqual((self.work / "heartbeat").read_text(), before)
        pids = ",".join((self.work / name).read_text() for name in ("engine.pid", "child.pid"))
        states = subprocess.run(["ps", "-p", pids, "-o", "stat="],
                                capture_output=True, text=True, check=False).stdout.splitlines()
        self.assertTrue(all(state.strip().startswith("Z") for state in states), states)

    def test_timeout_keeps_output_and_stops_term_resistant_descendant(self):
        captured = StringIO()
        with redirect_stderr(captured), self.assertRaisesRegex(RuntimeError, "timed out"):
            run([sys.executable, "engine.py"], self.work, timeout=.6)
        self.assertIn("before-timeout", captured.getvalue())
        self.assertIn("child-ready", captured.getvalue())
        self.assert_engine_stopped()

    def test_sigterm_stops_unittest_and_its_engine_group(self):
        (self.work / "worker.py").write_text(
            "import importlib.util,signal,sys,unittest\nfrom pathlib import Path\n"
            f"spec=importlib.util.spec_from_file_location('packaging_worker',{str(Path(__file__).resolve())!r})\n"
            "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)\n"
            "signal.signal(signal.SIGTERM,m.interrupt)\n"
            "class Work(unittest.TestCase):\n def test_run(self):m.run([sys.executable,'engine.py'],Path.cwd())\n"
            "try:\n unittest.main(exit=False)\n Path('continued').write_text('unexpected continuation')\n"
            "except KeyboardInterrupt:sys.exit(128+m.CANCELLED_SIGNAL)\n"
        )
        with (self.work / "worker.log").open("w") as log:
            worker = subprocess.Popen([sys.executable, "worker.py"], cwd=self.work,
                                      stdout=log, stderr=subprocess.STDOUT)
            try:
                for _ in range(100):
                    if (self.work / "heartbeat").exists():
                        break
                    time.sleep(.03)
                self.assertTrue((self.work / "heartbeat").exists())
                worker.terminate()
                self.assertEqual(worker.wait(timeout=5), 143)
                self.assertFalse((self.work / "continued").exists())
            finally:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait()
        self.assertIn("child-ready", (self.work / "worker.log").read_text())
        self.assert_engine_stopped()

    def test_eperm_is_ignored_only_when_no_live_group_members_remain(self):
        process = Mock(pid=12345)
        for state in ("Z", "S"):
            with self.subTest(state=state), patch.object(os, "killpg", side_effect=PermissionError), \
                    patch.object(subprocess, "run", return_value=Mock(stdout=f"12345 {state}\n")):
                if state == "Z":
                    stop_process_tree(process)
                    process.wait.assert_called_with(timeout=5)
                else:
                    with self.assertRaises(PermissionError):
                        stop_process_tree(process)


class PackagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for tool in ("git", "quarto"):
            if not shutil.which(tool):
                raise RuntimeError(f"Packaging checks require {tool} on PATH")
        cls.temporary = tempfile.TemporaryDirectory(prefix="zufe packaging 空格 ")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.workspace = Path(cls.temporary.name).resolve()
        cls.archive = cls.workspace / "source.zip"
        # 真实 worktree 的 .git 指针在容器内可能不可访问；源包使用明确输入集合。
        sources = {".gitignore", ".gitattributes", ".quartoignore", ".dockerignore", "LICENSE", "README.md",
                   "CONTRIBUTING.md", "_quarto.yml", "index.qmd", "references.bib"}
        for directory in ("_extensions", "article", "assets", "docs", "tests", "scripts", ".docker"):
            sources.update(path.relative_to(ROOT).as_posix()
                           for path in (ROOT / directory).rglob("*") if path.is_file())
        with zipfile.ZipFile(cls.archive, "w", zipfile.ZIP_DEFLATED) as archive:
            for relative in sorted(sources):
                path = ROOT / relative
                parts = Path(relative).parts
                if Path(relative).parts[:2] == ("docs", "media"):
                    continue
                if any(part in {".git", ".work", ".quarto", "__pycache__", ".venv"} for part in parts):
                    continue
                if path.is_symlink() or path.suffix.lower() in FONT_SUFFIXES:
                    continue
                if "fonts" in parts and Path(relative) != FONT_PLACEHOLDER:
                    continue
                if relative and path.is_file():
                    archive.write(path, relative)
            # 防止放行 .gitignore 时，把未知隐藏配置或同前缀文件一起带给作者。
            for name in HIDDEN_SENTINELS:
                archive.writestr(name, "private configuration sentinel\n")
        cls.projects = {}
        for mode in ("template", "add"):
            project = cls.workspace / mode
            project.mkdir()
            command = ["quarto", "use", "template"] if mode == "template" else ["quarto", "add"]
            run([*command, str(cls.archive), "--no-prompt"], project)
            git("init", "--quiet", directory=project)
            cls.projects[mode] = project

    @classmethod
    def install_test_fonts(cls, project: Path):
        if not hasattr(cls, "prepared_fonts"):
            prepared = cls.workspace / "resolved fonts"
            source = Path(os.environ.get("ZUFE_FONT_DIR", ROOT / FONT_DIRECTORY)).resolve()
            stage_test_fonts(source, prepared)
            cls.prepared_fonts = prepared
        shutil.copytree(cls.prepared_fonts, project / FONT_DIRECTORY, dirs_exist_ok=True)

    def test_installed_guards_protect_private_sources(self):
        for mode, project in self.projects.items():
            with self.subTest(mode=mode):
                folder = project / FONT_DIRECTORY
                guard = project / FONT_GUARD
                self.assertEqual(guard.read_bytes(), (ROOT / FONT_GUARD).read_bytes())
                self.assertEqual(list(folder.iterdir()), [project / FONT_PLACEHOLDER])
                self.assertEqual((project / FONT_PLACEHOLDER).read_bytes(), b"")
                private = folder / "private.TTF"
                nested = folder / "nested"
                nested.mkdir()
                nested_font = nested / "private.otf"
                private.write_bytes(b"private font sentinel")
                nested_font.write_bytes(b"private nested font sentinel")
                for name in ("collection.TTC", "renamed-font.bin", "SOURCES.json", "README.md", "nested/.gitkeep"):
                    (folder / name).write_bytes(b"private contents sentinel")
                try:
                    git("add", "-A", directory=project)
                    staged = git("ls-files", "-z", directory=project).split("\0")
                    self.assertIn(guard.relative_to(project).as_posix(), staged)
                    self.assertEqual(
                        [name for name in staged if name.startswith(FONT_DIRECTORY.as_posix() + "/")],
                        [FONT_PLACEHOLDER.as_posix()],
                    )
                    self.assertFalse([name for name in staged if Path(name).suffix.lower() in FONT_SUFFIXES])
                    self.assertEqual((project / ".gitignore").exists(), mode == "template")
                    replacement = self.workspace / f"USB fonts {mode}"
                    replacement.mkdir()
                    (replacement / "replacement.ttf").write_bytes(b"replacement font sentinel")
                    shutil.rmtree(folder)
                    shutil.copytree(replacement, folder)
                    self.assertTrue(guard.is_file(), "Replacing fonts removed the directory guard")
                    git("add", "-A", directory=project)
                    staged = git("ls-files", "-z", directory=project).split("\0")
                    self.assertFalse([name for name in staged if Path(name).suffix.lower() in FONT_SUFFIXES])
                finally:
                    shutil.rmtree(folder)
                    folder.mkdir()
                    (project / FONT_PLACEHOLDER).write_bytes(b"")

    def test_installation_excludes_maintenance_files(self):
        for mode, project in self.projects.items():
            with self.subTest(mode=mode):
                for name in (
                    "scripts", "tests", "docs", ".docker", "zufe", ".github", ".work", "CONTRIBUTING.md",
                    ".gitattributes", ".quartoignore", ".dockerignore", *HIDDEN_SENTINELS,
                ):
                    self.assertFalse((project / name).exists(), name)
                self.assertEqual((project / "index.qmd").is_file(), mode == "template")
        self.assertEqual(
            (self.projects["template"] / ".gitignore").read_bytes(),
            (ROOT / ".gitignore").read_bytes(),
        )
        with zipfile.ZipFile(self.archive) as archive:
            self.assertFalse(any(name.startswith("docs/media/") for name in archive.namelist()))
            self.assertIn(FONT_GUARD.as_posix(), archive.namelist())
            self.assertEqual(archive.read(FONT_PLACEHOLDER.as_posix()), b"")

    def test_add_preserves_existing_gitignore(self):
        project = self.workspace / "existing thesis"
        project.mkdir()
        guard = project / ".gitignore"
        original = b"# Author's rules\r\n/private-notes/\r\n"
        guard.write_bytes(original)
        git("init", "--quiet", directory=project)
        run(["quarto", "add", str(self.archive), "--no-prompt"], project)
        self.assertEqual(guard.read_bytes(), original)

    def test_starter_ignores_generated_files_but_keeps_sources(self):
        project = self.projects["template"]
        generated = (
            ".quarto/fonts.used.json", "_output/index.pdf", "_output/assets/workflow.pdf",
            "index.tex", "index.pdf", "index_files/figure.pdf", "index.aux", "index.log",
            "zufe-quarto.cls", "zufe-quarto-assets/misc/cover.tex",
            "papers/zufe-quarto.cls", "papers/zufe-quarto-assets/misc/cover.tex",
        )
        # 即使尚未 preview、甚至尚未创建输出，Git 也应能识别这些路径。
        ignored = git("check-ignore", "--no-index", *generated, directory=project).splitlines()
        self.assertEqual(set(ignored), set(generated))
        namespaced = project / "_extensions/Example/zufe-thesis"
        (namespaced / "zufe-quarto-assets/misc").mkdir(parents=True)
        shutil.copy2(ROOT / EXTENSION / "zufe-quarto.cls", namespaced / "zufe-quarto.cls")
        shutil.copy2(ROOT / EXTENSION / "zufe-quarto-assets/misc/abstract.tex",
                     namespaced / "zufe-quarto-assets/misc/abstract.tex")
        for suffix in (".tex", ".pdf"):
            shutil.copy2(ROOT / "assets" / f"workflow{suffix}", project / "assets" / f"index{suffix}")
        git("add", "-A", directory=project)
        staged = git("ls-files", "-z", directory=project).split("\0")
        for name in (
            ".gitignore", "index.qmd", "_quarto.yml", "assets/workflow.tex", "assets/workflow.pdf",
            "assets/index.tex", "assets/index.pdf", f"{EXTENSION}/zufe-quarto.cls",
            "_extensions/Example/zufe-thesis/zufe-quarto.cls",
            "_extensions/Example/zufe-thesis/zufe-quarto-assets/misc/abstract.tex",
        ):
            self.assertIn(name, staged)

    def test_git_archive_excludes_fonts_and_readme_media(self):
        repository = self.workspace / "forced fonts"
        repository.mkdir()
        shutil.copy2(ROOT / ".gitattributes", repository / ".gitattributes")
        folder = repository / FONT_DIRECTORY
        folder.mkdir(parents=True)
        shutil.copy2(ROOT / FONT_GUARD, repository / FONT_GUARD)
        (folder / "README.md").write_text("Private origin record", encoding="utf-8")
        (folder / ".gitkeep").write_bytes(b"")
        (folder / "renamed-font.bin").write_bytes(b"private data")
        (folder / "nested").mkdir()
        (folder / "nested/private.ttf").write_bytes(b"private data")
        (folder / "nested/.gitkeep").write_bytes(b"private data")
        elsewhere = repository / "other assets"
        elsewhere.mkdir()
        for suffix in FONT_SUFFIXES:
            (elsewhere / f"private{suffix.upper()}").write_bytes(b"private data")
        media = repository / "docs/media"
        (media / "nested").mkdir(parents=True)
        for name in ("demo.mp4", "demo.gif", "nested/poster.png"):
            (media / name).write_bytes(b"README media sentinel")
        (repository / "docs/options.md").write_text("Keep parameter documentation", encoding="utf-8")
        git("init", "--quiet", directory=repository)
        git("add", "--force", ".", directory=repository)
        git(
            "-c", "user.name=Packaging test", "-c", "user.email=packaging@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "Test archive exclusions",
            directory=repository,
        )
        archive_path = self.workspace / "git-source.zip"
        git("archive", "--format=zip", "--output", str(archive_path), "HEAD", directory=repository)
        with zipfile.ZipFile(archive_path) as archive:
            files = {name for name in archive.namelist() if not name.endswith("/")}
        self.assertEqual(files, {
            ".gitattributes", "docs/options.md", FONT_GUARD.as_posix(), FONT_PLACEHOLDER.as_posix(),
        })

    @unittest.skipUnless(RENDER and os.name == "posix", "Pass --render on POSIX for local preview verification")
    def test_preview_adds_no_generated_files_to_git(self):
        project = self.workspace / "preview thesis"
        project.mkdir()
        run(["quarto", "use", "template", str(self.archive), "--no-prompt"], project)
        git("init", "--quiet", directory=project)
        git("add", "-A", directory=project)
        baseline = git("ls-files", "-z", directory=project)
        self.install_test_fonts(project)
        env = {key: value for key, value in os.environ.items() if not key.startswith("ZUFE_FONT_")}
        env.update(ZUFE_FONT_NO_SYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        log_path = self.workspace / "preview.log"
        with log_path.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                ["quarto", "preview", "index.qmd", "--no-browser", "--no-watch-inputs"],
                cwd=project, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
            )
            try:
                deadline = time.monotonic() + 180
                while True:
                    output = log_path.read_text(encoding="utf-8", errors="replace")
                    if "Listening on http://" in output:
                        break
                    if process.poll() is not None or time.monotonic() >= deadline:
                        self.fail(f"Preview did not become ready:\n{output}")
                    time.sleep(0.2)
                for name in ("_output/index.pdf", "index.tex", "zufe-quarto.cls", "zufe-quarto-assets/misc"):
                    self.assertTrue((project / name).exists(), name)
                git("add", "-A", directory=project)
                self.assertEqual(git("ls-files", "-z", directory=project), baseline)
                self.assertEqual(
                    (project / ".gitignore").read_bytes(), (ROOT / ".gitignore").read_bytes(),
                    "Preview unexpectedly changed the supplied Git rules",
                )
            finally:
                # preview 是常驻服务；测试无论成功或失败都要结束整个进程组。
                stop_process_tree(process)

    @unittest.skipUnless(RENDER, "Pass --render for local PDF and generated-resource verification")
    def test_rendered_renamed_entries_keep_generated_files_private(self):
        for mode, project in self.projects.items():
            self.install_test_fonts(project)
            # add 不替作者设置根忽略规则；在已有项目夹具中明确准备作者的配置。
            if mode == "add":
                shutil.copy2(ROOT / ".gitignore", project / ".gitignore")
            (project / "assets").mkdir(exist_ok=True)
            for suffix in (".tex", ".pdf"):
                shutil.copy2(ROOT / "assets" / f"workflow{suffix}", project / "assets" / f"index{suffix}")
            shutil.copy2(ROOT / "references.bib", project / "references.bib")
            for entry in ("thesis.qmd", "papers/index.qmd", "papers/thesis.qmd"):
                with self.subTest(mode=mode, entry=entry):
                    paper = project / entry
                    paper.parent.mkdir(parents=True, exist_ok=True)
                    paper.write_text(
                        "---\ntitle: 字体目录保护\nauthor: 测试作者\nformat:\n"
                        "  zufe-thesis-pdf:\n    toc: false\nzufe-thesis:\n  report-style: 1\n---\n\n"
                        "# 检查\n\n中文正文与 English。\n", encoding="utf-8",
                    )
                    # 还覆盖取消 output-dir、将 PDF 输出到源文件旁的用法。
                    (project / "_quarto.yml").write_text(
                        f"project:\n  type: default\n  render: [{entry}]\n", encoding="utf-8",
                    )
                    stem = Path(entry).with_suffix("").as_posix()
                    with (project / ".gitignore").open("a", encoding="utf-8") as guard:
                        guard.write(f"\n/{stem}.tex\n/{stem}.pdf\n/{stem}_files/\n")
                    git("add", "-A", directory=project)
                    baseline = git("ls-files", "-z", directory=project)
                    for name in (entry, "references.bib", "assets/index.tex", "assets/index.pdf", f"{EXTENSION}/zufe-quarto.cls"):
                        self.assertIn(name, baseline.split("\0"))
                    env = {key: value for key, value in os.environ.items() if not key.startswith("ZUFE_FONT_")}
                    env["ZUFE_FONT_NO_SYSTEM"] = "1"
                    run(["quarto", "render", entry, "--to", "zufe-thesis-pdf"], project, env=env)
                    self.assertTrue(paper.with_suffix(".pdf").is_file())
                    self.assertTrue((paper.parent / "zufe-quarto-assets/.gitignore").is_file())
                    report = json.loads((paper.parent / ".quarto/fonts.used.json").read_text(encoding="utf-8"))
                    self.assertTrue(report["fonts"])
                    self.assertTrue(all(row["source"] == "fonts-directory" for row in report["fonts"].values()))
                    git("add", "-A", directory=project)
                    self.assertEqual(git("ls-files", "-z", directory=project), baseline)


if __name__ == "__main__":
    previous_term_handler = signal.signal(signal.SIGTERM, interrupt)
    try:
        unittest.main()
    except KeyboardInterrupt:
        raise SystemExit(128 + CANCELLED_SIGNAL) from None
    finally:
        signal.signal(signal.SIGTERM, previous_term_handler)
