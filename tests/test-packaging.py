"""Check real Quarto installation and Git protection without private fonts.

Requires Git and Quarto. Optional --render also verifies renamed-entry PDFs
and starter preview using the container runtime and its bundled fonts.
All Git indexes, installations and render outputs belong to temporary projects.
"""

from __future__ import annotations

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
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
EXTENSION = Path("_extensions/zufe-thesis")
FONT_DIRECTORY = EXTENSION / "pdf/zufe-quarto-assets/fonts"
FONT_PLACEHOLDER = FONT_DIRECTORY / ".gitkeep"
FONT_GUARD = FONT_DIRECTORY.parent / ".gitignore"
TYPST = EXTENSION / "pdf/zufe-typst"
PREVIEW_FILES = {
    ".vscode/settings.json", "preview/live.ts", "preview/tinymist.ts", "preview/viewer.html",
    "preview/bin/quarto", "preview/bin/tools/pandoc",
}
FONT_SUFFIXES = {".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2", ".dfont", ".pfa", ".pfb"}
RENDER = "--render" in sys.argv
HIDDEN_SENTINELS = (
    ".env", ".gitignore.local", ".gitignore-private/secret", ".private/secret",
    ".devcontainer/private.json", ".vscode/extensions.json", ".vscode/settings.json.bak", ".vscode-private/secret",
)
CONSUMER_DOCKER_FILES = {
    ".dockerignore", ".devcontainer/devcontainer.json", ".docker/Dockerfile.local",
    ".docker/build.cmd", ".docker/build.sh", ".docker/registries.txt", ".docker/prefetch.py", ".docker/quarto.sh",
    ".docker/compose.yaml", ".docker/fonts.conf", ".docker/fonts/setup.py",
    ".docker/fonts/sources.json", ".docker/fonts/README.md", ".docker/fonts/licenses/corefonts.txt",
}
if RENDER:
    sys.argv.remove("--render")

CANCELLED_SIGNAL = signal.SIGINT
MINIMAL_PAPER = (
    "---\ntitle: 生成文件保护\nauthor: 测试作者\nformat:\n"
    "  zufe-thesis-pdf:\n    toc: false\nzufe-thesis:\n  report-style: 1\n---\n\n"
    "# 检查\n\n中文正文与 English。\n"
)


def run(command: list[str], directory: Path, *, env: dict[str, str] | None = None,
        timeout: float = 180) -> str:
    """Use the verifier's process cleanup and preserve diagnostics before temp cleanup."""
    from verify import run as run_logged

    # 此接口的 env 表示完整环境；共享执行器的 None 值用于删除继承变量。
    overrides = None if env is None else {**dict.fromkeys(os.environ.keys() - env.keys()), **env}
    with tempfile.TemporaryDirectory(prefix="zufe packaging command ") as temporary:
        log = Path(temporary) / "command.log"
        try:
            return run_logged(command, directory, log, env=overrides, timeout=timeout)
        except BaseException:
            if log.exists():
                print(log.read_text(encoding="utf-8", errors="replace"), file=sys.stderr)
            raise


def interrupt(number, _frame):
    # unittest 会将 SystemExit 当成单项错误后继续；KeyboardInterrupt 才会停止整个测试进程。
    global CANCELLED_SIGNAL
    CANCELLED_SIGNAL = number
    raise KeyboardInterrupt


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
        from verify import installation_archive

        cls.archive = installation_archive(ROOT, cls.workspace)
        # 将维护文件重新注入发行包，独立检验 Quarto 安装时的过滤规则。
        with zipfile.ZipFile(cls.archive, "a") as archive:
            cls.release_files = set(archive.namelist())
            for name in (".github/README.md", ".gitattributes", ".github/CONTRIBUTING.md",
                         "scripts/private.py", "tests/private.py", "docs/options.md",
                         ".docker/Dockerfile", ".github/workflows/check.yml", *HIDDEN_SENTINELS):
                archive.writestr(name, "maintenance sentinel\n")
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
                folder.mkdir(exist_ok=True)
                self.assertEqual([path.name for path in folder.iterdir()], [".gitkeep"])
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
                    (folder / ".gitkeep").touch()

    def test_installation_excludes_maintenance_files(self):
        self.assertEqual({name for name in self.release_files
                          if name == ".dockerignore" or name.startswith((".docker/", ".devcontainer/"))},
                         CONSUMER_DOCKER_FILES)
        self.assertFalse({name for name in self.release_files
                          if Path(name).parts[0] in {"scripts", "tests", "docs", ".github"}})
        self.assertTrue(PREVIEW_FILES | {".vscode/tasks.json"} <= self.release_files)
        for mode, project in self.projects.items():
            with self.subTest(mode=mode):
                for name in PREVIEW_FILES:
                    self.assertEqual((project / name).is_file(), mode == "template")
                    if mode == "template" and os.name == "posix" and name.startswith("preview/bin/"):
                        self.assertTrue(os.access(project / name, os.X_OK), name)
                for name in (
                    "scripts", "tests", "docs", ".docker", ".devcontainer", ".github", ".work",
                    ".gitattributes", ".quartoignore", ".dockerignore", *HIDDEN_SENTINELS,
                ):
                    self.assertFalse((project / name).exists(), name)
                self.assertEqual((project / "index.qmd").is_file(), mode == "template")
                for relative in (EXTENSION / "LICENSE", EXTENSION / "pdf/LICENSE", EXTENSION / "docx/LICENSE"):
                    self.assertIn(relative.as_posix(), self.release_files)
                    self.assertEqual((project / relative).read_bytes(), (ROOT / relative).read_bytes())
        self.assertEqual(
            (self.projects["template"] / ".gitignore").read_bytes(),
            (ROOT / ".gitignore").read_bytes(),
        )
        with zipfile.ZipFile(self.archive) as archive:
            self.assertIn(FONT_GUARD.as_posix(), archive.namelist())
            self.assertEqual(
                [name for name in archive.namelist() if name.startswith(FONT_DIRECTORY.as_posix() + "/")],
                [FONT_PLACEHOLDER.as_posix()],
            )

    def test_cover_artwork_and_graduate_pages_are_shared(self):
        assets = EXTENSION / "pdf/zufe-quarto-assets/InitFile"
        self.assertIn(f"{TYPST}/src/pages/graduate.typ", self.release_files)
        with zipfile.ZipFile(self.archive) as archive:
            paths = [name for name in self.release_files if name.startswith(f"{assets}/") and name.endswith(".png")]
            self.assertTrue(paths)
            artwork = [archive.read(name) for name in self.release_files
                       if name.startswith(f"{EXTENSION}/") and name.endswith(".png")]
            for name in paths:
                self.assertEqual(artwork.count(archive.read(name)), 1, name)

    def test_typst_sources_install_without_pdf_backgrounds(self):
        sources = {"lib.typ", "LICENSE", "src/pages/review.typ", "assets/review/sources.json"}
        obsolete = [name for name in self.release_files if name.startswith(f"{EXTENSION}/pdf/")
                    and Path(name).suffix in {".cls", ".tex", ".sty"}]
        self.assertFalse(obsolete)
        for mode, project in self.projects.items():
            with self.subTest(mode=mode):
                installed = project / TYPST
                for name in sources:
                    self.assertIn(f"{TYPST}/{name}", self.release_files)
                    self.assertEqual((installed / name).read_bytes(), (ROOT / TYPST / name).read_bytes())
                self.assertFalse(list(installed.rglob("*.pdf")))

    def test_add_preserves_existing_gitignore(self):
        project = self.workspace / "existing thesis"
        project.mkdir()
        guard = project / ".gitignore"
        original = b"# Author's rules\r\n/private-notes/\r\n"
        guard.write_bytes(original)
        git("init", "--quiet", directory=project)
        run(["quarto", "add", str(self.archive), "--no-prompt"], project)
        self.assertEqual(guard.read_bytes(), original)

    def test_template_render_stops_with_actionable_diagnostics(self):
        from verify import run as run_logged

        project = self.workspace / "学生草稿 新建"
        project.mkdir()
        run(["quarto", "use", "template", str(self.archive), "--no-prompt"], project)
        cases = [
            ("DATE", 'date: "2025-02-29"', "正文", "2025-02-29"),
            ("DEGREE", "zufe-thesis:\n  degree: mastre", "正文", "degree"),
            ("OPTION", "zufe-thesis:\n  anonymuos: true", "正文", "anonymuos"),
            ("OPTION", "anonymous: true\nzufe-thesis:\n  degree: master", "正文", "anonymous"),
            ("OPTION", "degree: master", "正文", "degree"),
            ("OPTION", "zufe-thesiss:\n  anonymous: true", "正文", "zufe-thesiss"),
            ("STUDENT-ID", "zufe-thesis:\n  student-id: 00123", "正文", "student-id"),
            ("DUPLICATE", "", "# 前言 {#sec-copy}\n\n# 内容 {#sec-copy}", "#sec-copy"),
            ("BLOCK", "", "::: {.abstract-cn .acknowledgements}\n姓名\n:::", ".acknowledgements"),
            ("IMAGE", "", "![图示](figures/缺图.png){#fig-lost}", "缺图.png"),
            ("REFERENCE", "zufe-thesis:\n  review-form: separate", "参见 @fig-gone。", "@fig-gone"),
        ]
        for case, (code, metadata, body, target) in enumerate(cases, 1):
            for fmt in ("pdf", "docx"):
                with self.subTest(code=code, target=target, fmt=fmt):
                    (project / "index.qmd").write_text(
                        f"---\ntitle: 论文\n{metadata}\n---\n\n{body}\n", encoding="utf-8")
                    command = ["quarto", "render"]  # default PDF from the installed _quarto.yml
                    if fmt == "docx":
                        command.extend(["index.qmd", "--to", "zufe-thesis-docx"])
                    log = run_logged(command, project, self.workspace / f"{case}-{code}-{fmt}.log",
                                     expect_failure=True, timeout=90)
                    self.assertIn(f"[ZUFE-{code}] {fmt.upper()} | index.qmd", log)
                    self.assertIn(target, log.split("问题")[-1])
                    self.assertIn("修复", log)
                    self.assertNotIn("stack traceback", log)
                    self.assertNotIn("[typst]: Compiling", log)
                    for stem in ("index", "index-review"):
                        self.assertFalse((project / "_output" / f"{stem}.{fmt}").exists())

    def test_deep_headings_warn_once_without_stopping_render(self):
        from verify import provide_local_fonts

        project = self.workspace / "标题提醒"
        project.mkdir()
        run(["quarto", "use", "template", str(self.archive), "--no-prompt"], project)
        if RENDER:
            provide_local_fonts(project / EXTENSION)
        source = """---
title: 标题提醒
zufe-thesis:
  anonymous: true
  review-form: none
---

# 章
## 节
### 小节

```markdown
#### 示例代码
```

::: {.content-visible when-format="html"}
##### 仅网页可见
:::

::: {.acknowledgements}
###### 隐藏致谢
:::
"""
        entry = project / "index.qmd"
        marker = "[ZUFE-HEADING-DEPTH]"
        for fmt in (("docx", "pdf") if RENDER else ("docx",)):
            command = ["quarto", "render"]
            if fmt == "docx":
                command.extend(["index.qmd", "--to", "zufe-thesis-docx"])
            entry.write_text(source, encoding="utf-8")
            self.assertNotIn(marker, run(command, project))
            output = project / "_output" / f"index.{fmt}"
            output.unlink()
            entry.write_text(source + "\n#### 四级标题\n\n##### 五级标题\n\n正文。\n\n###### 六级标题\n\n正文。\n",
                             encoding="utf-8")
            log = run(command, project)
            self.assertEqual(log.count(marker), 1)
            self.assertIn(f"{marker} {fmt.upper()} | index.qmd", log)
            self.assertIn("3 处四级及以上标题", log)
            self.assertIn("4 级「四级标题」", log)
            self.assertIn("继续渲染", log)
            self.assertTrue(output.is_file())

    def test_installed_extension_renders_word_without_private_fonts(self):
        for mode, project in self.projects.items():
            with self.subTest(mode=mode):
                entry = project / ("index.qmd" if mode == "template" else "word-check.qmd")
                if mode == "add":
                    entry.write_text("---\ntitle: 安装包 Word 验证\nbibliography: word-check.bib\n---\n\n"
                                     "# 正文\n\n安装包导出 [@knuth1984]。\n\n"
                                     "::: {.thesis-appendix title=补充材料}\n附录正文。\n:::\n", encoding="utf-8")
                    shutil.copy2(ROOT / "references.bib", project / "word-check.bib")
                run(["quarto", "render", entry.name, "--to", "zufe-thesis-docx"], project)
                destination = project / ("_output" if mode == "template" else "") / entry.with_suffix(".docx").name
                with zipfile.ZipFile(destination) as archive:
                    body = ET.fromstring(archive.read("word/document.xml"))
                    text = "".join(body.itertext())
                    self.assertIn("算法 1" if mode == "template" else "安装包导出", text)
                    self.assertIn("附录A", text)
                    self.assertIn("Knuth", text)
                    for name in archive.namelist():
                        if name.endswith((".xml", ".rels")):
                            ET.fromstring(archive.read(name))

    def test_nested_word_entry_selects_bundled_styles(self):
        project = self.workspace / "nested Word styles"
        papers = project / "papers"
        papers.mkdir(parents=True)
        run(["quarto", "add", str(self.archive), "--no-prompt"], project)
        (project / "_quarto.yml").write_text("project:\n  type: default\n", encoding="utf-8")
        shutil.copy2(ROOT / "references.bib", project / "references.bib")
        word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        for degree in ("master", "bachelor"):
            entry = papers / f"{degree}.qmd"
            entry.write_text(f"---\ntitle: 格式检查\nbibliography: ../references.bib\nzufe-thesis:\n"
                             f"  degree: {degree}\n  review-form: none\n---\n\n正文 [@knuth1984]。[^n]\n\n[^n]: 脚注。\n",
                             encoding="utf-8")
            run(["quarto", "render", f"papers/{entry.name}", "--to", "zufe-thesis-docx"], project)
            with zipfile.ZipFile(entry.with_suffix(".docx")) as archive:
                styles = ET.fromstring(archive.read("word/styles.xml"))
                size = styles.find(f"{word}style[@{word}styleId='FootnoteText']/{word}rPr/{word}sz")
                self.assertEqual(size.get(word + "val"), "18")
                content = ET.fromstring(archive.read("word/document.xml"))
                self.assertIn("Knuth D E.", "".join(content.itertext()))

    def test_starter_ignores_generated_files_but_keeps_sources(self):
        project = self.projects["template"]
        generated = (
            ".quarto/preview.json", "_output/index.pdf", "_output/assets/workflow.pdf",
            "index.typ", "index.pdf", "index_files/figure.pdf",
            # Former releases copied these files next to the entry. Upgrading must not expose them.
            "index.tex", "index.aux", "index.log", "zufe-quarto.cls", "zufe-quarto-assets/misc/cover.tex",
            "papers/zufe-quarto.cls", "papers/zufe-quarto-assets/misc/cover.tex",
        )
        # 即使尚未 preview、甚至尚未创建输出，Git 也应能识别这些路径。
        ignored = git("check-ignore", "--no-index", *generated, directory=project).splitlines()
        self.assertEqual(set(ignored), set(generated))
        namespaced = project / "_extensions/Example/zufe-thesis/pdf/zufe-typst"
        namespaced.mkdir(parents=True)
        shutil.copy2(ROOT / TYPST / "lib.typ", namespaced / "lib.typ")
        for suffix in (".typ", ".pdf"):
            shutil.copy2(ROOT / "assets" / f"workflow{suffix}", project / "assets" / f"index{suffix}")
        git("add", "-A", directory=project)
        staged = git("ls-files", "-z", directory=project).split("\0")
        for name in (
            ".gitignore", "index.qmd", "_quarto.yml", "assets/workflow.typ", "assets/workflow.pdf",
            "assets/index.typ", "assets/index.pdf", f"{TYPST}/lib.typ",
            "_extensions/Example/zufe-thesis/pdf/zufe-typst/lib.typ",
        ):
            self.assertIn(name, staged)

    def test_git_archive_excludes_forced_private_fonts(self):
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
        (repository / "docs").mkdir()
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

    @unittest.skipUnless(RENDER, "Pass --render for local preview verification")
    def test_preview_adds_no_generated_files_to_git(self):
        from verify import provide_local_fonts, stop_process_tree

        project = self.workspace / "preview thesis"
        project.mkdir()
        run(["quarto", "use", "template", str(self.archive), "--no-prompt"], project)
        provide_local_fonts(project / EXTENSION)
        # 完整 starter 已由 lifecycle 检查；preview 只需触发真实生成文件与常驻服务。
        (project / "index.qmd").write_text(MINIMAL_PAPER, encoding="utf-8")
        git("init", "--quiet", directory=project)
        git("add", "-A", directory=project)
        baseline = git("ls-files", "-z", directory=project)
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        log_path = self.workspace / "preview.log"
        # VS Code tails this log by offset. Nested Quarto commands must not replace it.
        session = self.workspace / "editor.log"
        env["QUARTO_LOG"] = str(session)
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
                messages = session.read_text(encoding="utf-8")
                self.assertIn("Output created: _output/index.pdf", messages)
                self.assertRegex(messages, r"Browse at\s+http://\S+/web/viewer\.html")
                self.assertNotIn("SimSun", messages.splitlines())
                self.assertTrue((project / "_output/index.pdf").is_file())
                for name in ("index.typ", "index.tex", "zufe-quarto.cls", "zufe-quarto-assets"):
                    self.assertFalse((project / name).exists(), name)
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
        from verify import FontExpectation, inspect_font_roles, provide_local_fonts

        for mode, project in self.projects.items():
            provide_local_fonts(project / EXTENSION)
            # add 不替作者设置根忽略规则；在已有项目夹具中明确准备作者的配置。
            if mode == "add":
                shutil.copy2(ROOT / ".gitignore", project / ".gitignore")
            (project / "assets").mkdir(exist_ok=True)
            for suffix in (".typ", ".pdf"):
                shutil.copy2(ROOT / "assets" / f"workflow{suffix}", project / "assets" / f"index{suffix}")
            shutil.copy2(ROOT / "references.bib", project / "references.bib")
            for entry in ("thesis.qmd", "papers/index.qmd", "papers/thesis.qmd"):
                with self.subTest(mode=mode, entry=entry):
                    paper = project / entry
                    paper.parent.mkdir(parents=True, exist_ok=True)
                    paper.write_text(MINIMAL_PAPER, encoding="utf-8")
                    # 还覆盖取消 output-dir、将 PDF 输出到源文件旁的用法。
                    (project / "_quarto.yml").write_text(
                        f"project:\n  type: default\n  render: [{entry}]\n", encoding="utf-8",
                    )
                    stem = Path(entry).with_suffix("").as_posix()
                    with (project / ".gitignore").open("a", encoding="utf-8") as guard:
                        guard.write(f"\n/{stem}.typ\n/{stem}.pdf\n/{stem}_files/\n")
                    git("add", "-A", directory=project)
                    baseline = git("ls-files", "-z", directory=project)
                    for name in (entry, "references.bib", "assets/index.typ", "assets/index.pdf", f"{TYPST}/lib.typ"):
                        self.assertIn(name, baseline.split("\0"))
                    run(["quarto", "render", entry, "--to", "zufe-thesis-pdf"], project)
                    self.assertTrue(paper.with_suffix(".pdf").is_file())
                    self.assertFalse(paper.with_suffix(".typ").exists())
                    self.assertFalse((paper.parent / "zufe-quarto-assets").exists())
                    inspect_font_roles(paper.with_suffix(".pdf"), [
                        FontExpectation("body", "中文正文", "SimSun"),
                        FontExpectation("latin", "English", "TimesNewRomanPSMT"),
                    ])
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
