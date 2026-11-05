"""Check real Quarto installation and Git protection without TeX or private fonts.

Requires Git and Quarto. Optional --render also verifies real child-directory
PDFs and starter preview using private fonts (or ZUFE_FONT_DIR) and existing TeX.
All Git indexes, installations and render outputs belong to temporary projects.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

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


def run(command: list[str], directory: Path, *, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        command, cwd=directory, env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=180, check=False,
    )
    if result.returncode:
        raise RuntimeError(f"{command!r} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}")
    return result.stdout


def git(*arguments: str, directory: Path) -> str:
    # 避免开发者的全局 ignore、签名、hook 掩盖安装项目自身的防护行为。
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return run(["git", *arguments], directory, env=env)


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
        sources = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", directory=ROOT)
        with zipfile.ZipFile(cls.archive, "w", zipfile.ZIP_DEFLATED) as archive:
            for relative in sorted(set(sources.split("\0"))):
                path = ROOT / relative
                if relative and path.is_file():
                    if path.suffix.lower() in FONT_SUFFIXES:
                        raise AssertionError(f"Private font entered source selection: {relative}")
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
                    "scripts", "tests", "docs", ".github", ".work", "CONTRIBUTING.md",
                    ".gitattributes", ".quartoignore", *HIDDEN_SENTINELS,
                ):
                    self.assertFalse((project / name).exists(), name)
                self.assertEqual((project / "index.qmd").is_file(), mode == "template")
        self.assertEqual(
            (self.projects["template"] / ".gitignore").read_bytes(),
            (ROOT / ".gitignore").read_bytes(),
        )
        with zipfile.ZipFile(self.archive) as archive:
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
        )
        # 即使尚未 preview、甚至尚未创建输出，Git 也应能识别这些路径。
        ignored = git("check-ignore", "--no-index", *generated, directory=project).splitlines()
        self.assertEqual(set(ignored), set(generated))
        git("add", "-A", directory=project)
        staged = git("ls-files", "-z", directory=project).split("\0")
        for name in (".gitignore", "index.qmd", "_quarto.yml", "assets/workflow.tex", "assets/workflow.pdf"):
            self.assertIn(name, staged)

    def test_git_archive_excludes_even_force_added_fonts(self):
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
        self.assertEqual(files, {".gitattributes", FONT_GUARD.as_posix(), FONT_PLACEHOLDER.as_posix()})

    @unittest.skipUnless(RENDER and os.name == "posix", "Pass --render on POSIX for local preview verification")
    def test_preview_adds_no_generated_files_to_git(self):
        project = self.workspace / "preview thesis"
        project.mkdir()
        run(["quarto", "use", "template", str(self.archive), "--no-prompt"], project)
        git("init", "--quiet", directory=project)
        git("add", "-A", directory=project)
        baseline = git("ls-files", "-z", directory=project)
        source = Path(os.environ.get("ZUFE_FONT_DIR", ROOT / FONT_DIRECTORY)).resolve()
        self.assertTrue(source.is_dir(), f"Private fonts are required: {source}")
        shutil.copytree(source, project / FONT_DIRECTORY, dirs_exist_ok=True)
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
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    # 保留父进程至整组清理完毕，给子进程退出和回收留出时间。
                    time.sleep(0.2)
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except PermissionError:
                    # macOS 对仅剩僵尸进程的组可能返回 EPERM；仍有活成员则不能忽略。
                    states = run(["ps", "-axo", "pgid=,stat="], project).splitlines()
                    for row in states:
                        group, state = row.split()
                        if group == str(process.pid) and not state.startswith("Z"):
                            raise
                process.wait(timeout=5)

    @unittest.skipUnless(RENDER, "Pass --render for local PDF and generated-resource verification")
    def test_rendered_child_directory_keeps_font_copies_private(self):
        source = Path(os.environ.get("ZUFE_FONT_DIR", ROOT / FONT_DIRECTORY)).resolve()
        self.assertTrue(source.is_dir(), f"Private fonts are required: {source}")
        for mode, project in self.projects.items():
            with self.subTest(mode=mode):
                folder = project / FONT_DIRECTORY
                for path in source.rglob("*"):
                    if path.is_file() and path.suffix.lower() in FONT_SUFFIXES:
                        target = folder / path.relative_to(source)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(path, target)
                paper = project / "papers/paper.qmd"
                paper.parent.mkdir()
                paper.write_text(
                    "---\ntitle: 字体目录保护\nauthor: 测试作者\nformat:\n"
                    "  zufe-thesis-pdf:\n    toc: false\nzufe-thesis:\n  report-style: 1\n---\n\n"
                    "# 检查\n\n中文正文与 English。\n", encoding="utf-8",
                )
                (project / "_quarto.yml").write_text(
                    "project:\n  type: default\n  render: [papers/paper.qmd]\n", encoding="utf-8",
                )
                env = {key: value for key, value in os.environ.items() if not key.startswith("ZUFE_FONT_")}
                env["ZUFE_FONT_NO_SYSTEM"] = "1"
                run(["quarto", "render", "papers/paper.qmd", "--to", "zufe-thesis-pdf"], project, env=env)
                self.assertTrue(paper.with_suffix(".pdf").is_file())
                self.assertTrue((paper.parent / "zufe-quarto-assets/.gitignore").is_file())
                report = json.loads((paper.parent / ".quarto/fonts.used.json").read_text(encoding="utf-8"))
                self.assertTrue(report["fonts"])
                self.assertTrue(all(row["source"] == "fonts-directory" for row in report["fonts"].values()))
                git("add", "-A", directory=project)
                staged = git("ls-files", "-z", directory=project).split("\0")
                self.assertFalse([name for name in staged if Path(name).suffix.lower() in FONT_SUFFIXES])
                self.assertNotIn("papers/.quarto/fonts.used.json", staged)


if __name__ == "__main__":
    unittest.main()
