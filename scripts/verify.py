#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "pypdf>=6.21.3",
#     "pypdfium2>=5.14.0",
#     "pyyaml>=6.0.3",
# ]
# ///
"""Render installed thesis formats and inspect their PDF behavior.

The runner creates disposable projects beneath --work-dir. It never renders or
rewrites the author's source project. Run with --case master for a quick smoke
check, or omit --case for the complete platform matrix and lifecycle checks.
Use --package-only to build the same installable ZIP without running checks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import struct
import subprocess
import sys
import threading
import time
import zipfile
import zlib
from contextlib import closing, contextmanager
from ctypes import c_double, c_int, create_string_buffer
from dataclasses import asdict, dataclass
from pathlib import Path
from xml.sax.saxutils import escape

import pypdfium2 as pdfium
import yaml
from pypdf import PdfReader

REPOSITORY = Path(__file__).resolve().parents[1]
FORMAT = "zufe-thesis-pdf"
WRAPPED_ABSTRACT_TITLE = "摘要独立标题验证——较长论文题目自动换行后中英文摘要与关键词间距的对照研究"
IDENTITIES = (
    "AuthIdentityX", "MentorIdentityX", "DeptIdentityX", "MajorIdentityX",
    "ClassIdentityX", "StudentIdentityX", "ACKIDENTITYX",
)
INSTITUTION_IDENTITIES = (
    "浙江财经大学", "ZHEJIANGUNIVERSITYOFFINANCEANDECONOMICS", "11482",
    "310018", "gs.zufe.edu.cn", "学源街18号",
)


@dataclass(frozen=True)
class RenderCase:
    name: str
    degree: str
    report_style: int = 0
    anonymous: bool = False
    include_abstracts: bool = True
    toc: bool = True


CASES = tuple(
    RenderCase(
        f"{degree}{f'-{style}' if degree == 'bachelor' else ''}"
        f"{'-anonymous' if anonymous else ''}",
        degree, style, anonymous,
    )
    for degree, style in (("bachelor", 0), ("bachelor", 1), ("bachelor", 2),
                          ("master", 0), ("doctor", 0))
    for anonymous in (False, True)
)

ACTIVE_COMMANDS: dict[int, subprocess.Popen] = {}
CANCELLATION_SIGNAL = 0


@contextmanager
def command_signals():
    """Cancel all owned process groups on CLI interruption; restore caller handlers."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    global CANCELLATION_SIGNAL
    previous_cancellation = CANCELLATION_SIGNAL
    CANCELLATION_SIGNAL = 0
    previous = {number: signal.getsignal(number) for number in (signal.SIGINT, signal.SIGTERM)}

    def cancel(number, _frame):
        global CANCELLATION_SIGNAL
        CANCELLATION_SIGNAL = number
        for item in previous:
            signal.signal(item, signal.SIG_IGN)
        for process in ACTIVE_COMMANDS.copy().values():
            try:
                stop_process_tree(process)
            except (OSError, subprocess.TimeoutExpired):
                if process.poll() is None:
                    process.kill()
        if number == signal.SIGINT:
            raise KeyboardInterrupt
        raise SystemExit(128 + number)

    try:
        for number in previous:
            signal.signal(number, cancel)
        yield
    finally:
        CANCELLATION_SIGNAL = previous_cancellation
        for number, handler in previous.items():
            signal.signal(number, handler)


def stop_process_tree(process: subprocess.Popen) -> None:
    """End a timed-out render and its engine helpers, including TERM-resistant ones."""
    previous = {}
    if threading.current_thread() is threading.main_thread():
        previous = {number: signal.signal(number, signal.SIG_IGN)
                    for number in (signal.SIGINT, signal.SIGTERM)}
    try:
        try:
            os.killpg(process.pid, signal.SIGTERM)
            # 父进程退出不代表 XeTeX/Biber 等后代也退出；仍需清理整个进程组。
            time.sleep(0.2)
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except PermissionError:
            # macOS 对仅剩僵尸的组可能返回 EPERM；仍有活成员时必须报错。
            states = subprocess.check_output(["ps", "-axo", "pgid=,stat="], text=True, timeout=5)
            if any(group == str(process.pid) and not state.startswith("Z")
                   for group, state in (row.split() for row in states.splitlines())):
                raise
        process.wait(timeout=10)
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


def run(command: list[str], cwd: Path, log_file: Path, *, expect_failure: bool = False,
        timeout: float = 900, env: dict[str, str | None] | None = None) -> str:
    """Run an isolated command, preserving live logs even on timeout or interruption."""
    if CANCELLATION_SIGNAL:
        raise SystemExit(128 + CANCELLATION_SIGNAL)
    resolved = list(command)
    if executable := shutil.which(resolved[0]):
        resolved[0] = executable
    started = time.monotonic()
    command_env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    for key, value in (env or {}).items():
        if value is None:
            command_env.pop(key, None)
        else:
            command_env[key] = value
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("wb") as output, subprocess.Popen(
        resolved, cwd=cwd, stdout=output, stderr=subprocess.STDOUT,
        env=command_env,
        start_new_session=True,
    ) as process:
        ACTIVE_COMMANDS[process.pid] = process
        try:
            if CANCELLATION_SIGNAL:
                stop_process_tree(process)
                raise SystemExit(128 + CANCELLATION_SIGNAL)
            returncode = process.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            stop_process_tree(process)
            raise
        finally:
            ACTIVE_COMMANDS.pop(process.pid, None)
    stdout = log_file.read_text(encoding="utf-8", errors="replace")
    duration = time.monotonic() - started
    print(f"  {' '.join(command[:3])}: exit {returncode}, {duration:.1f}s", flush=True)
    failed = returncode == 0 if expect_failure else returncode != 0
    if failed:
        print(stdout[-12000:], flush=True)
        expectation = "fail" if expect_failure else "succeed"
        raise AssertionError(f"Expected command to {expectation}; see {log_file}")
    return stdout


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", text)


def roman_number(number: int) -> str:
    """Return the uppercase page label expected in the frontmatter."""
    result = ""
    for value, numeral in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
                           (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                           (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        count, number = divmod(number, value)
        result += numeral * count
    return result


def installation_archive(repository: Path, destination: Path) -> Path:
    """Package the starter, extension and consumer Docker configuration."""
    archive = destination / "zufe-thesis.zip"
    starter_files = {
        ".gitignore", ".quartoignore", "LICENSE", "_quarto.yml", "index.qmd", "references.bib",
        ".dockerignore", ".devcontainer/devcontainer.json", ".docker/Dockerfile.local",
        ".docker/build.cmd", ".docker/build.sh", ".docker/registries.txt",
        ".docker/compose.yaml", ".docker/fonts.conf", ".docker/fonts/setup.py",
        ".docker/fonts/sources.json", ".docker/fonts/README.md", ".docker/fonts/licenses/corefonts.txt",
    }
    starter_directories = {"_extensions", "article", "assets"}
    # 容器挂载的 worktree 可能没有可用 Git 元数据；只扫描明确的发行输入目录。
    source_list = set(starter_files)
    for directory in starter_directories:
        source_list.update(path.relative_to(repository).as_posix()
                           for path in (repository / directory).rglob("*") if path.is_file())
    cache_names = {".git", ".work", ".quarto", ".venv", "__pycache__", "_output", "output"}
    font_suffixes = {".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2", ".dfont", ".pfa", ".pfb"}
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
        for relative_name in sorted(source_list):
            source = repository / relative_name
            relative = Path(relative_name)
            private_directory = "fonts" in relative.parts and "zufe-quarto-assets" in relative.parts
            font_placeholder = relative.parts[-3:] == ("zufe-quarto-assets", "fonts", ".gitkeep")
            generated_resource = relative.parts[0] != "_extensions" and (
                "zufe-quarto-assets" in relative.parts or relative.name == "zufe-quarto.cls")
            # 防止误 git add -f 后绕过忽略规则；上一级目录的防误提交 guard 正常分发。
            hidden_input = any(part.startswith(".") for part in relative.parts)
            allowed_hidden = relative_name in starter_files or (
                relative.parts[0] == "_extensions" and (relative.name == ".gitignore" or font_placeholder))
            if ((hidden_input and not allowed_hidden)
                    or set(relative.parts) & cache_names or relative.suffix.lower() in font_suffixes
                    or (private_directory and not font_placeholder)
                    or generated_resource or source.is_symlink()):
                continue
            if source.is_file():
                package.write(source, relative_name)
    require(archive.stat().st_size > 0, "Archive is empty")
    return archive


def install(source: str, project: Path, logs: Path) -> Path:
    project.mkdir(parents=True, exist_ok=True)
    run(["quarto", "add", source, "--no-prompt"], project, logs / "install.log")
    manifests = list((project / "_extensions").rglob("_extension.yml"))
    require(len(manifests) == 1, f"Expected one installed extension, got {manifests}")
    return manifests[0].parent


def write_figure(path: Path, *, width: int = 180, height: int = 70) -> None:
    """Create a deterministic PNG without adding an imaging dependency."""
    rows = bytearray()
    for row in range(height):
        rows.append(0)
        for column in range(width):
            rows.extend((36, 92, 134) if 8 < row < height - 8 and 8 < column < width - 8 else (242, 246, 250))
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b"")
    )


def case_metadata(case: RenderCase) -> dict:
    return {
        "title": "排版验证 & 百分比 % 下划线 _ 井号 #",
        "author": "AuthIdentityX",
        "date": "2026-10-28",
        "bibliography": "references.bib",
        "format": {FORMAT: {"keep-tex": True, "latex-clean": False, "toc": case.toc}},
        "zufe-thesis": {
            "degree": case.degree, "report-style": case.report_style,
            "anonymous": case.anonymous, "provenance": True,
            "title-en": "Complete thesis rendering verification",
            "abstract-title": "摘要独立标题验证",
            "subtitle": "副标题SUBTITLEMARK",
            "subtitle-en": "English SUBTITLEMARK",
            "department": "DeptIdentityX", "major": "MajorIdentityX",
            "student-id": "StudentIdentityX", "supervisor": "MentorIdentityX",
            "class": "ClassIdentityX", "date-cn": "20xx年6月",
            "keywords-cn": ["排版", "交叉引用", "复现"],
            "keywords-en": ["typesetting", "cross-reference", "reproducibility"],
        },
    }


def prepare_fixture(project: Path, metadata: dict, *, omit_appendices: bool = False, include_abstracts: bool = True, long_abstract: bool = False) -> tuple[Path, dict[Path, str]]:
    paper_dir = project / "papers"
    paper_dir.mkdir()
    project.joinpath("_quarto.yml").write_text(
        "project:\n  type: default\n  render:\n    - papers/paper.qmd\n", encoding="utf-8"
    )
    fixture = REPOSITORY / "tests" / "fixtures"
    for name in ("references.bib", "external.py"):
        shutil.copy2(fixture / name, paper_dir / name)
    body = (fixture / "content.qmd").read_text(encoding="utf-8")
    if long_abstract:
        body = body.replace("第二段用于检查多段摘要。", "\n\n".join(
            "连续页码测试：" + "中文摘要跨页后应保持罗马页码连续，英文摘要另页开始。" * 8
            for _ in range(8)
        ) + "\n\n第二段用于检查多段摘要。")
    table = "| 行号 | 测量值 |\n|---:|---:|\n" + "".join(
        f"| {index} | {'LONGTABLEFIRST' if index == 1 else 'LONGTABLELAST' if index == 48 else index * 3} |\n"
        for index in range(1, 49)
    ) + "\n: 跨页数据表 {#tbl-long}\n"
    body = body.replace("<!-- LONG_TABLE -->", table).replace(
        "% LONG_ALGORITHM", "\n".join(r"\State $s \gets s + 1$" for _ in range(48))
    )
    if omit_appendices:
        body = re.sub(r"::: \{\.thesis-appendix[^\n]*\}\n.*?\n:::\n", "", body, flags=re.DOTALL)
    if not include_abstracts:
        body = re.sub(r"::: \{\.abstract-(?:cn|en)\}\n.*?\n:::\n", "", body, flags=re.DOTALL)
    paper = paper_dir / "paper.qmd"
    paper.write_text("---\n" + yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False)
                     + "---\n\n" + body, encoding="utf-8")
    write_figure(paper_dir / "figure.png")
    paths = [paper, project / "_quarto.yml", paper_dir / "references.bib", paper_dir / "external.py"]
    return paper, {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def embedded_font_names(reader: PdfReader) -> set[str]:
    embedded = set()
    for page in reader.pages:
        resources = page.get("/Resources")
        if resources is None:
            continue
        fonts = resources.get_object().get("/Font")
        if fonts is None:
            continue
        fonts = fonts.get_object()
        for font_ref in fonts.values():
            font = font_ref.get_object()
            descendants = font.get("/DescendantFonts", [font])
            for child_ref in descendants:
                child = child_ref.get_object()
                descriptor = child.get("/FontDescriptor")
                if descriptor is not None:
                    descriptor = descriptor.get_object()
                    if any(name in descriptor for name in ("/FontFile", "/FontFile2", "/FontFile3")):
                        embedded.add(str(child.get("/BaseFont", "unknown")))
    return embedded


@dataclass(frozen=True)
class FontExpectation:
    role: str
    text: str
    face: str
    page_context: str = ""
    page_number: int | None = None
    size_bp: float | None = None
    stroke: bool | None = None


def inspect_font_roles(pdf: Path, expectations: list[FontExpectation]) -> dict:
    """Check the font of each anchor's letters in the PDF, not a document-wide whitelist.

    A page context distinguishes chapter headings from their table-of-contents entries.
    Whitespace inserted by PDF extraction is ignored without losing character indices.
    """
    found = {item.role: [] for item in expectations}
    require(len(found) == len(expectations), "Font-role expectation labels must be unique")
    with pdfium.PdfDocument(pdf) as document:
        for page_number, page in enumerate(document, start=1):
            text_page = page.get_textpage()
            try:
                characters = [(index, chr(pdfium.raw.FPDFText_GetUnicode(text_page, index)))
                              for index in range(text_page.count_chars())]
                characters = [(index, char) for index, char in characters if char != "\0" and not char.isspace()]
                text = "".join(char for _, char in characters)
                for item in expectations:
                    if item.page_number is not None and item.page_number != page_number:
                        continue
                    if item.page_context and normalize(item.page_context) not in text:
                        continue
                    for match in re.finditer(re.escape(normalize(item.text)), text):
                        faces = set()
                        sizes = set()
                        for index, char in characters[match.start():match.end()]:
                            if not (char.isalpha() or char == "—"):
                                continue
                            flags = c_int()
                            size = pdfium.raw.FPDFText_GetFontInfo(text_page, index, None, 0, flags)
                            require(size > 0, f"Cannot read font for {item.role} on page {page_number}")
                            buffer = create_string_buffer(size)
                            pdfium.raw.FPDFText_GetFontInfo(text_page, index, buffer, size, flags)
                            name = buffer.value.decode("utf-8", errors="replace")
                            faces.add(re.sub(r"^[A-Z]{6}\+", "", name).removesuffix("-Identity-H"))
                            sizes.add(round(pdfium.raw.FPDFText_GetFontSize(text_page, index), 3))
                            if item.stroke is not None:
                                obj = pdfium.raw.FPDFText_GetTextObject(text_page, index)
                                mode = pdfium.raw.FPDFTextObj_GetTextRenderMode(obj)
                                expected = (pdfium.raw.FPDF_TEXTRENDERMODE_FILL_STROKE if item.stroke
                                            else pdfium.raw.FPDF_TEXTRENDERMODE_FILL)
                                require(mode == expected, f"{item.role} has wrong stroke on page {page_number}")
                        found[item.role].append({"page": page_number, "fonts": sorted(faces), "size_bp": sorted(sizes)})
                        require(faces == {item.face},
                                f"Wrong {item.role} font on page {page_number}: expected {item.face}, got {sorted(faces)}")
                        if item.size_bp is not None:
                            require(all(abs(size - item.size_bp) < .05 for size in sizes),
                                    f"Wrong {item.role} size on page {page_number}: expected {item.size_bp} bp, got {sorted(sizes)}")
            finally:
                text_page.close()
                page.close()
    for item in expectations:
        require(bool(found[item.role]), f"Missing font-role anchor: {item.role} ({item.text})")
    return found


def assert_aux_number(aux: str, label: str, number: str) -> None:
    aux = re.sub(r"\\hspace\s*\{[^}]*\}", "", aux)
    expression = rf"\\newlabel\{{{re.escape(label)}\}}\{{\{{{re.escape(number)}\}}"
    require(re.search(expression, aux) is not None, f"{label} must be numbered {number}")


def char_origin(text: pdfium.PdfTextPage, index: int) -> tuple[float, float]:
    x, y = c_double(), c_double()
    require(pdfium.raw.FPDFText_GetCharOrigin(text, index, x, y), "Cannot read printed glyph position")
    return x.value, text.page.get_height() - y.value


def glyph_origin(text: pdfium.PdfTextPage, anchor: str) -> tuple[float, float]:
    """Return the first glyph's x and baseline depth from the top of this PDF page."""
    with closing(text.search(anchor, match_case=True)) as search:
        match = search.get_next()
        require(match is not None, f"Missing PDF layout anchor: {anchor}")
        return char_origin(text, match[0])


def check_cover_centers(pdf: Path, case: RenderCase, metadata: dict) -> None:
    """Check the printed title center and the graduate form's two columns."""
    if case.degree == "bachelor":
        headings = (["本科生毕业论文（设计）"] if not case.report_style else
                    ["本科生专业实践报告", f"（专业实践{case.report_style}）"])
        first, identity, identity_x = "本", "学生姓名", 147.402
    else:
        first = "XX UNIVERSITY" if case.anonymous else "ZHEJIANG UNIVERSITY OF FINANCE AND ECONOMICS"
        headings = [normalize(first), "硕士学位论文" if case.degree == "master" else "博士学位论文",
                    "MASTERTHESIS" if case.degree == "master" else "DOCTORALTHESIS"]
        identity, identity_x = "作者姓名", 141.732
    with (pdfium.PdfDocument(pdf) as document, closing(document[0]) as page,
          closing(page.get_textpage()) as text):
        _, first_y = glyph_origin(text, first)
        x, identity_y = glyph_origin(text, identity)
        require(abs(x - identity_x) < .2, f"{case.name}: {identity} moved from its original column")
        paper_center = page.get_width() / 2
        title_center = paper_center
        label = range(0)
        if case.degree != "bachelor":
            labels = ("论文题目", "作者姓名", "专 业", "所在学院", "指导教师", "完成日期")
            origins = [glyph_origin(text, name) for name in labels]
            for name, (label_x, _) in zip(labels, origins):
                require(abs(label_x - x) < .2, f"{case.name}: {name} is outside the cover label column")
            rules = []
            for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_PATH]):
                left, bottom, right, top = obj.get_bounds()
                depth = page.get_height() - (bottom + top) / 2
                if origins[0][1] < depth < origins[-1][1] + 12 and top - bottom < 2 and right - left > 72:
                    rules.append((left, right))
            require(len(rules) == len(labels), f"{case.name}: expected six field underlines, found {len(rules)}")
            for left, right in rules:
                require(abs(left - rules[0][0]) < .2 and abs(right - rules[0][1]) < .2,
                        f"{case.name}: the cover field underlines have different endpoints")
            title_center = sum(rules[0]) / 2
            # Exclude the separate label when measuring the title within the value column.
            with closing(text.search("论文题目", match_case=True)) as search:
                match = search.get_next()
                require(match is not None, f"{case.name}: graduate cover title label is missing")
                start, length = match
            label = range(start, start + length)
        lines = {}
        for index in range(text.count_chars()):
            char = chr(pdfium.raw.FPDFText_GetUnicode(text, index))
            if char.isspace() or index in label:
                continue
            _, y = char_origin(text, index)
            if first_y - .1 <= y < identity_y - .5:
                left, _, right, _ = text.get_charbox(index)
                lines.setdefault(round(y, 1), []).append((left, right, char))
        ordered = [sorted(glyphs) for _, glyphs in sorted(lines.items())]
        printed = ["".join(char for _, _, char in glyphs) for glyphs in ordered]
        require(printed[:len(headings)] == headings, f"{case.name}: missing degree heading in {printed}")
        contents = "".join(printed[len(headings):])
        for expected in (metadata["title"], metadata["zufe-thesis"].get("subtitle", "")):
            require(normalize(expected) in contents, f"{case.name}: incomplete cover title: {expected}")
        for i, (title, glyphs) in enumerate(zip(printed, ordered)):
            # Tight glyph bounds exclude the wide right side bearing of a closing CJK parenthesis.
            center = paper_center if i < len(headings) else title_center
            offset = (glyphs[0][0] + max(right for _, right, _ in glyphs)) / 2 - center
            require(abs(offset) <= 2, f"{case.name}: cover line {title!r} is off-center by {offset:.2f} bp")


def check_section_geometry(pdf: Path) -> None:
    """Match the section number, its two gaps and neighboring baselines to upstream v2.0.2."""
    with pdfium.PdfDocument(pdf) as document:
        for page in document:
            with closing(page), closing(page.get_textpage()) as text:
                if "编号前的正文行" not in text.get_text_range():
                    continue
                _, before_y = glyph_origin(text, "编号前的正文行")
                title_x, title_y = glyph_origin(text, "二级标题基准")
                _, after_y = glyph_origin(text, "编号后的正文行")
                digits = []
                for i in range(text.count_chars()):
                    char = chr(pdfium.raw.FPDFText_GetUnicode(text, i))
                    if char not in "1.":
                        continue
                    x, y = char_origin(text, i)
                    if abs(y - title_y) < .1 and x < title_x:
                        digits.append((char, x, i))
                require("".join(char for char, _, _ in digits) == "1.1", "Incorrect printed section number")
                start, dot, last = (x for _, x, _ in digits)
                # At 14 bp Times Bold digits advance 7 bp, and the period advances 3.5 bp.
                require(abs(start - 70.866) < .1, "Section number is not aligned with the left text margin")
                require(abs(dot - start - 7) < .1 and abs(last - dot - 3.5 - 4) < .1,
                        "Section number has lost the 4 bp space after its period")
                require(abs(title_x - last - 7 - 8) < .1, "Section title must start 8 bp after the number")
                for _, _, index in digits:
                    flags = c_int()
                    length = pdfium.raw.FPDFText_GetFontInfo(text, index, None, 0, flags)
                    font = create_string_buffer(length)
                    pdfium.raw.FPDFText_GetFontInfo(text, index, font, length, flags)
                    require("TimesNewRomanPS-BoldMT" in font.value.decode()
                            and abs(pdfium.raw.FPDFText_GetFontSize(text, index) - 14) < .05,
                            "Section number must use bold 14 bp Times New Roman")
                require(abs(title_y - before_y - 32.55) < 1 and abs(after_y - title_y - 29.42) < 1,
                        f"Upstream section baseline gaps changed: {title_y - before_y:.2f}, {after_y - title_y:.2f}")
                return
    raise AssertionError("Missing section spacing fixture")


def check_contents_layout(pdf: Path, pages: list[str]) -> None:
    toc_page = next(i for i, page in enumerate(pages) if re.search(r"(?m)^目\s*录\s*$", page))
    with (pdfium.PdfDocument(pdf) as document, closing(document[toc_page]) as page,
          closing(page.get_textpage()) as text):
        left, title_y = glyph_origin(text, "目")
        right, _ = glyph_origin(text, "录")
        # Physical glyph origins in the upstream v2.0.2 A4 table of contents.
        require(abs(left - 275.73) < .6 and abs(right - 307.60) < .6,
                f"Unexpected contents title position: {left:.2f}, {right:.2f} bp")
        page_column = page.get_width() - 2.5 * 72 / 2.54 - 20
        baselines = set()
        for i in range(text.count_chars()):
            if chr(pdfium.raw.FPDFText_GetUnicode(text, i)) not in "0123456789IVXL":
                continue
            x, y = char_origin(text, i)
            if x > page_column and y > title_y:
                baselines.add(round(y, 1))
        entries = sorted(baselines)
        expected_gap = 39.32
        require(len(entries) >= 3 and abs(entries[0] - title_y - expected_gap) < 1,
                "Wrong gap between contents heading and first entry")
        for first, second in zip(entries, entries[1:]):
            require(abs(second - first - 19.44) < .6, "Incorrect spacing between contents entries")


def check_titlepage_lines(pdf: Path, cn_page: int, en_page: int, expect_wrap: bool) -> None:
    with pdfium.PdfDocument(pdf) as document:
        for page_index in (cn_page, en_page):
            with closing(document[page_index]) as page, closing(page.get_textpage()) as text:
                depths = set()
                for i in range(text.count_chars()):
                    if abs(pdfium.raw.FPDFText_GetFontSize(text, i) - 24) < .05 and chr(pdfium.raw.FPDFText_GetUnicode(text, i)).isalpha():
                        depths.add(round(char_origin(text, i)[1], 1))
                title_lines = sorted(depths)[1:]
                if expect_wrap:
                    # An independent run of the same wrapped title through the pinned
                    # upstream class gives two Chinese lines and five English lines.
                    expected = [348.7, 372.0] if page_index == cn_page else [370.5, 412.3, 454.0, 474.9, 497.3]
                    require(len(title_lines) == len(expected)
                            and all(abs(actual - target) < .6 for actual, target in zip(title_lines, expected)),
                            f"Graduate title on page {page_index + 1}: unexpected baselines {title_lines}")
                else:
                    require(len(title_lines) == 1, "Short graduate title must fit one line")


def check_abstract_position(pdf: Path, cn_page: int, en_page: int, options: dict) -> None:
    """Check the title, optional subtitle, label and actual paragraph positions on both abstract pages."""
    with pdfium.PdfDocument(pdf) as document:
        for index, title, label, subtitle in (
            (cn_page, "摘要独立标题验证", "摘要：", "副标题"),
            (en_page, "Complete" if options["title-en"].startswith("Complete") else options["title-en"].split()[0], "Abstract:", "SUBTITLEMARK"),
        ):
            with closing(document[index]) as page, closing(page.get_textpage()) as text:
                title_x, title_y = glyph_origin(text, title)
                label_x, label_y = glyph_origin(text, label)
                require(abs(label_x - 94.87) < .15, f"{label} lost upstream two-character indent: {label_x:.2f}")
                require(title_y < label_y and title_x > 70, f"Misplaced abstract title before {label}")
                if title == "摘要独立标题验证":
                    last_x, last_y = glyph_origin(text, options["abstract-title"][-1])
                    if options["abstract-title"] == WRAPPED_ABSTRACT_TITLE:
                        require(last_y > title_y + 12, "Long abstract title did not wrap")
                    else:
                        require(abs((title_x + last_x + 16 - page.get_width()) / 2 + 2) < .5, "Chinese abstract title moved from the upstream position")
                if options.get("subtitle", "").strip() and (label == "摘要：" or options.get("subtitle-en")):
                    anchor = subtitle if label == "摘要：" else options["subtitle-en"].split()[0]
                    _, sub_y = glyph_origin(text, anchor)
                    require(title_y < sub_y < label_y, f"Misplaced abstract subtitle before {label}")


def check_chapter_pages(pdf: Path, reader: PdfReader, pages: list[str], headings: dict[str, str]) -> None:
    """Check printed chapter openings and the space before the first backmatter paragraph."""
    page_texts = [normalize(page) for page in pages]
    bookmarks = {normalize(item.title): item for item in reader.outline if not isinstance(item, list)}
    with pdfium.PdfDocument(pdf) as document:
        for heading, first_words in headings.items():
            matches = [i for i, text in enumerate(page_texts) if first_words in text]
            require(len(matches) == 1, f"Expected one page containing {first_words!r}")
            index = matches[0]
            rows = [normalize(line) for line in pages[index].splitlines() if line.strip()]
            # These test pages contain exactly one running header above the chapter.
            require(len(rows) >= 2 and rows[1] == heading,
                    f"{heading} must be the first body line on page {index + 1}")
            title = heading.lstrip("0123456789")
            bookmark = bookmarks.get(title)
            require(bookmark is not None and reader.get_destination_page_number(bookmark) == index,
                    f"{heading} bookmark does not point to its printed page")
            with closing(document[index]) as page, closing(page.get_textpage()) as text:
                with closing(text.search(title[0])) as search:
                    hit = search.get_next()
                    require(hit is not None, f"Missing printed heading {heading}")
                    glyph_top = text.get_charbox(hit[0])[3]
                require(bookmark.top is not None and float(bookmark.top) >= glyph_top,
                        f"{heading} bookmark scrolls past the heading on page {index + 1}")
                if heading not in ("结论", "参考文献"):
                    continue
                _, title_y = glyph_origin(text, title[0])
                body_x, body_y = glyph_origin(text, "[1]" if heading == "参考文献" else first_words)
                if heading == "参考文献":
                    margin = 2.5 * 72 / 2.54
                    require(abs(body_x - margin - 27) < .8, "Bibliography first line lost its two-character indent")
            # Measure baselines in PDF points, including the first bibliography label.
            expected = 37.58
            gap = body_y - title_y
            require(abs(gap - expected) < 2,
                    f"{heading} on page {index + 1}: title-to-text gap {gap:.2f} pt, expected about {expected} pt")


def inspect_pdf(case: RenderCase, paper: Path, metadata: dict, artifacts: Path, *, omit_appendices: bool = False,
                long_frontmatter: bool = False) -> dict:
    pdf = paper.with_suffix(".pdf")
    require(pdf.is_file(), f"Missing rendered PDF: {pdf}")
    reader = PdfReader(pdf)
    # Decode Chinese character maps with the same PDF engine used for font-role checks.
    document = pdfium.PdfDocument(str(pdf))
    pages = []
    for page in document:
        text_page = page.get_textpage()
        pages.append(text_page.get_text_range())
        text_page.close()
        page.close()
    document.close()
    page_texts = [normalize(page) for page in pages]
    text = "".join(page_texts)
    pdf_metadata = normalize(json.dumps(dict(reader.metadata or {}), ensure_ascii=False))
    tex = paper.with_suffix(".tex").read_text(encoding="utf-8")
    aux = paper.with_suffix(".aux").read_text(encoding="utf-8")
    final_log = paper.with_suffix(".log").read_text(encoding="utf-8", errors="replace")
    require(len(pages) >= 6, "The complete fixture unexpectedly lost major sections")
    conclusion_pages = [i for i, page in enumerate(page_texts) if "CONCLUSIONMARK" in page]
    require(len(conclusion_pages) == 1, "Conclusion must appear exactly once")
    conclusion_page = pages[conclusion_pages[0]]
    require(re.search(r"(?m)^结\s*论\s*$", conclusion_page) is not None,
            "Conclusion must have its native unnumbered heading")
    require(text.index("ALGORITHMLAST") < text.index("CONCLUSIONMARK") < text.index("TheTeXbook"),
            "Conclusion must follow all body content and precede bibliography despite source order")
    require("1主要结论" in normalize(conclusion_page) and "2后续研究" in normalize(conclusion_page),
            "Conclusion sections must restart at 1 without a chapter prefix")
    for token in ("TheTeXbook", "垚瑄"):
        require(token in text, f"Missing PDF content: {token}")
    require("KnuthDE." in text, "Wrong punctuation of English bibliography names")
    require("1这是用于验证脚注及链接的内容" in text, "The upstream footnote label must be an Arabic numeral")
    body_size = re.search(r"ZUFE-BODY-FONTSIZE=([\d.]+)", final_log)
    require(body_size is not None and abs(float(body_size.group(1)) - 12.045) < 0.001,
            "Body must use 小四 (12 bp / 12.045 TeX pt), regardless of optional frontmatter")
    body_indent = re.search(r"ZUFE-BODY-PARINDENT=([\d.]+)pt", final_log)
    require(body_indent is not None and abs(float(body_indent.group(1)) - 24.09) < 0.01,
            "Body first-line indent must remain two Chinese characters after graduate title pages")
    # TeX logs physical dimensions in TeX pt (72.27 per inch); handbook uses PDF pt/cm.
    pt_per_cm = 72.27 / 2.54
    for name, expected in (("BASELINE", 22.03 * 72.27 / 72),
                           ("LEFT", 2.5 * pt_per_cm),
                           ("TOP", 3.5 * pt_per_cm + 8)):
        measurement = re.search(rf"ZUFE-BODY-{name}=([\d.]+)pt", final_log)
        require(measurement is not None and abs(float(measurement.group(1)) - expected) < 0.03,
                f"Body {name.lower()} differs from the upstream page layout")
    require((r"\tableofcontents" in tex) == case.toc, "Table of contents option was ignored")
    if case.toc:
        check_contents_layout(pdf, pages)
    citation = re.search(r"本章验证引用(.+?)、中文生僻字", text)
    require(citation is not None and "[" in citation.group(1) and "]" in citation.group(1),
            "Body citations lost the upstream bracket style")
    require("UNUSEDREFERENCEIDENTITY" not in text, "Uncited bibliography entry was unexpectedly printed")
    require("??" not in text, "PDF contains an unresolved reference")
    require("InvalidDate" not in text, "Quarto emitted an invalid completion date")
    expected_date = metadata["zufe-thesis"].get("date-cn", "2026年10月")
    require(normalize(expected_date) in text, f"Completion date lost literal wording: {expected_date}")
    if case.include_abstracts:
        for token in ("排版", "reproducibility"):
            require(token in text, f"Missing configured abstract metadata: {token}")
        require(text.count("这是用于验证完整排版链的中文摘要") == 1, "Chinese abstract was duplicated")
        cn_page = next(i for i, page in enumerate(page_texts) if "这是用于验证完整排版链的中文摘要" in page)
        en_page = next(i for i, page in enumerate(page_texts) if "Thisabstractchecks" in page)
        body_page = next(i for i, page in enumerate(page_texts) if "本章验证引用" in page)
        options = metadata["zufe-thesis"]
        require("摘要独立标题验证" in page_texts[cn_page] and normalize(options["title-en"]) in page_texts[en_page],
                "Each bilingual abstract must display its corresponding thesis title")
        check_abstract_position(pdf, cn_page, en_page, options)
        if case.toc:
            contents = paper.with_suffix(".toc").read_text()
            require("Abstract" in contents and "摘" in contents, "Bilingual abstracts must be listed in the contents")
        # PDF 页标签和实际印刷页脚都需连续；仅检查标签会漏掉错误的页脚重置。
        roman_pages = reader.page_labels[cn_page:body_page]
        require(roman_pages == [roman_number(i + 1) for i in range(len(roman_pages))],
                "Frontmatter Roman page labels reset or skip")
        for page, label in zip(pages[cn_page:body_page], roman_pages):
            require(page.rstrip().splitlines()[-1].strip() == label,
                    "Printed frontmatter page number differs from its PDF label")
        require(en_page > cn_page if case.degree != "bachelor" else en_page == cn_page,
                "English abstract must start on a new page only for graduate fixtures")
        if "连续页码测试" in text:
            require(en_page >= cn_page + 2, "Long Chinese abstract did not exercise a page break")
    else:
        require("摘要独立标题验证" not in text and "这是用于验证完整排版链的中文摘要" not in text,
                "Missing abstract Divs produced an abstract page")
    if metadata["zufe-thesis"].get("subtitle", "").strip():
        require("SUBTITLEMARK" in text, "Enabled subtitle is missing")
    require(text.count("TheTeXbook") == 1, "Bibliography was printed more than once")
    if omit_appendices:
        require("APPENDIXALPHA" not in text and "APPENDIXBETA" not in text, "Empty appendix input produced appendix content")
    else:
        require("APPENDIXALPHA" in text and "APPENDIXBETA" in text, "An appendix was lost")
        require(text.rfind("TheTeXbook") < text.rfind("APPENDIXALPHA") < text.rfind("APPENDIXBETA"),
                "Bibliography and appendices are out of order")
        for letter in ("A", "B"):
            for kind in ("fig", "tbl", "eq"):
                assert_aux_number(aux, f"{kind}-appendix-{letter.lower()}", f"{letter}1")
            assert_aux_number(aux, f"sec-appendix-{letter.lower()}", f"{letter}.1")
            target = f"table.appendix.{letter}.1"
            destination = reader.named_destinations.get(target)
            require(destination is not None, f"Missing appendix table link target: {target}")
            target_page = reader.get_destination_page_number(destination)
            marker = "APPENDIXALPHA" if letter == "A" else "APPENDIXBETA"
            require(marker in page_texts[target_page],
                    f"{target} jumps to a different appendix or body table")
            links = [annotation.get_object().get("/A", {}).get("/D")
                     for annotation in reader.pages[target_page].get("/Annots", [])]
            require(target in links, f"Appendix {letter} reference does not link to its own table")
        for token in ("附录A补充材料", "附录B复现说明", "图A1", "表A1", "式A1", "图B1", "表B1", "式B1"):
            require(token in text, f"Appendix heading or rendered cross-reference is wrong: {token}")
        require("附录A附录" not in text and "附录B附录" not in text,
                "Legacy appendix title prefix was duplicated")
    for first, last in (("LONGTABLEFIRST", "LONGTABLELAST"), ("ALGORITHMFIRST", "ALGORITHMLAST")):
        first_pages = [index for index, page in enumerate(page_texts) if first in page]
        last_pages = [index for index, page in enumerate(page_texts) if last in page]
        require(bool(first_pages) and bool(last_pages) and first_pages[0] < last_pages[-1],
                f"Expected {first} through {last} to survive across page boundaries")
    for chapter, suffix in ((1, "first"), (2, "second")):
        for kind in ("fig", "tbl"):
            assert_aux_number(aux, f"{kind}-{suffix}", f"{chapter}.1")
        assert_aux_number(aux, f"eq-{suffix}", f"{chapter}.1")
    require(text.count("跨页数据表") == 1, "An upstream table must have one numbered caption")
    require(paper.with_suffix(".bbl").is_file(), "Biber did not produce a bibliography")
    for pattern in (r"Missing character:", r"Citation .+ undefined", r"Reference .+ undefined",
                    r"There were undefined (?:references|citations)"):
        require(re.search(pattern, final_log) is None, f"Unresolved final LaTeX diagnostic: {pattern}")
    fonts = embedded_font_names(reader)
    require(len(fonts) >= 3, "Expected embedded Chinese and Latin fonts")
    require(not any(name in font for font in fonts for name in ("Fandol", "STXihei", "STSongti", "STKaiti")),
            "PDF silently substituted a different Chinese font family")
    require(any("SimSun" in font for font in fonts) and any("SimHei" in font for font in fonts),
            "Expected SimSun body and SimHei headings")
    title_anchor = re.search(r"[\u3400-\u9fff]+", metadata["title"])
    require(title_anchor is not None, "Font regression fixture must have a Chinese title")
    expected_roles = [
        FontExpectation("journal-title", "Political Economy",
                        "TimesNewRomanPSMT"),
        FontExpectation("chinese-journal-title", "示例学报", "SimSun"),
        FontExpectation("cover-title", title_anchor.group(), "SimHei" if case.degree == "bachelor" else "KaiTi", page_number=1),
        FontExpectation("chapter-heading", "引言", "SimHei", "本章验证引用", stroke=True),
        FontExpectation("body", "本章验证引用", "SimSun"),
        FontExpectation("figure-caption", "第一章示意图", "KaiTi", size_bp=12),
        FontExpectation("table-caption", "第一章数据表", "KaiTi", size_bp=12),
        FontExpectation("continued-table-caption", "跨页数据表", "KaiTi", size_bp=12),
        FontExpectation("latin-figure-caption", "FigureLegend", "TimesNewRomanPSMT", size_bp=12),
        FontExpectation("latin-table-caption", "TableLegend", "TimesNewRomanPSMT", size_bp=12),
        FontExpectation("footnote-text", "这是用于验证脚注及链接的内容", "SimSun",
                        size_bp=9),
    ]
    if case.degree != "bachelor":
        expected_roles.extend([
            FontExpectation("declaration-heading", "研究生学位论文原创性声明", "SimHei"),
            FontExpectation("authorization-heading", "研究生学位论文使用授权书", "SimHei"),
        ])
    elif case.degree == "bachelor" and case.report_style == 0:
        expected_roles.append(FontExpectation("declaration-heading", "声明及论文使用的授权", "SimHei"))
    if case.include_abstracts:
        expected_roles.extend([
            FontExpectation("abstract-heading", "摘要独立标题验证", "SimHei", page_number=cn_page + 1, size_bp=16),
            FontExpectation("abstract-body", "这是用于验证完整排版链的中文摘要", "KaiTi", size_bp=12),
            FontExpectation("english-abstract", "This abstract checks", "TimesNewRomanPSMT", size_bp=12),
            FontExpectation("english-abstract-heading", metadata["zufe-thesis"]["title-en"].split()[0],
                            "TimesNewRomanPS-BoldMT", page_number=en_page + 1, size_bp=16),
        ])
    expected_roles.append(FontExpectation("section-heading", "二级标题基准", "SimHei", "编号前的正文行", size_bp=14, stroke=True))
    check_cover_centers(pdf, case, metadata)
    check_section_geometry(pdf)
    font_roles = inspect_font_roles(pdf, expected_roles)
    acknowledgement_expected = not case.anonymous and (case.degree != "bachelor" or case.report_style == 0)
    require(("ACKIDENTITYX" in text) == acknowledgement_expected, "Acknowledgement inclusion is incorrect")
    chapter_starts = {"1引言": "本章验证引用", "2方法与结果": "跨章引用仍应",
                      "结论": "CONCLUSIONMARK", "参考文献": "TheTeXbook"}
    if not omit_appendices:
        chapter_starts.update({"附录A补充材料": "APPENDIXALPHA", "附录B复现说明": "APPENDIXBETA"})
    if acknowledgement_expected:
        chapter_starts["致谢"] = "ACKIDENTITYX"
    check_chapter_pages(pdf, reader, pages, chapter_starts)
    if acknowledgement_expected:
        preceding = "TheTeXbook" if omit_appendices else "APPENDIXBETA"
        require(text.rfind("ACKIDENTITYX") > text.rfind(preceding), "Acknowledgement precedes backmatter")
    if case.anonymous:
        # 页面由 class 匿名化；适配层也不能把 YAML 作者重新写入 PDF 属性。
        require(not (reader.metadata or {}).get("/Author"), "Anonymous PDF retains an author property")
        for identity in (*IDENTITIES, *INSTITUTION_IDENTITIES):
            require(normalize(identity) not in text, f"Anonymous template page exposes {identity}")
        require("zufe" not in pdf_metadata.lower(), "Anonymous PDF exposes institutional provenance")
        if case.degree != "bachelor":
            cover_text = page_texts[0]
            require("XXXXX" in cover_text, "Anonymous graduate cover lacks upstream school-code placeholder")
            require(cover_text.count("匿名") >= 4, "Anonymous graduate cover lacks personal-field placeholders")
    else:
        require((reader.metadata or {}).get("/Author") == metadata["author"],
                "Named PDF lost its author property")
        require(("StudentIdentityX" in page_texts[0]) == (case.degree == "bachelor"),
                "Student ID must appear on the three named undergraduate covers only")
        for identity in IDENTITIES[:4]:
            require(identity in text, f"Named PDF lost identity field: {identity}")
        if case.degree == "bachelor":
            for identity in IDENTITIES[4:6]:
                require(identity in text, f"Bachelor PDF lost identity field: {identity}")
        if metadata["zufe-thesis"]["provenance"]:
            require("zufe" in pdf_metadata.lower(), "Named PDF is missing enabled template provenance")
        else:
            require("zufe" not in pdf_metadata.lower(), "Disabled provenance still exposes template signature")
    require("答辩组成员" not in text, "Unexpected committee field on an upstream title page")
    if case.degree == "bachelor":
        expected = "本科生毕业论文" if case.report_style == 0 else f"专业实践{case.report_style}"
        require(expected in text, f"Wrong bachelor report label: {expected}")
        require(("声明及论文使用的授权" in text) == (case.report_style == 0),
                "Bachelor declaration inclusion differs from upstream")
    else:
        label = "MASTERTHESIS" if case.degree == "master" else "DOCTORALTHESIS"
        require(label in page_texts[0] and text.count(label) == 2,
                f"Wrong degree designation on the cover or English title page: {label}")
        for heading in ("研究生学位论文原创性声明", "研究生学位论文使用授权书"):
            require(heading in text, "Missing upstream graduate declaration or authorization page")
        if case.anonymous:
            require(bool(page_texts[-1]), "Upstream omits the anonymous graduate back cover completely")
        # Identify dedicated title pages by their own content, allowing blank pages.
        degree_cn = "硕士" if case.degree == "master" else "博士"
        chinese_title_pages = [i for i, page in enumerate(page_texts)
                               if degree_cn + "学位论文" in page
                               and normalize(metadata["title"]) in page
                               and "学校代码" not in page]
        english_title_pages = [i for i, page in enumerate(page_texts)
                               if label in page
                               and normalize(metadata["zufe-thesis"]["title-en"]) in page]
        require(bool(chinese_title_pages) and bool(english_title_pages)
                and chinese_title_pages[0] < english_title_pages[0],
                "Graduate Chinese/English title pages are missing or out of order")
        # Upstream's fixed 96 mm glue after the English title sends the date to a
        # separate page for this explicitly wrapped, unusually long title fixture.
        date_page = english_title_pages[0] + int(long_frontmatter)
        date_en = normalize(metadata["zufe-thesis"].get("date-en", "October 2026"))
        require(date_en in page_texts[date_page], "English date missing from its upstream title-page position")
        check_titlepage_lines(pdf, chinese_title_pages[0], english_title_pages[0], long_frontmatter)
        font_roles.update(inspect_font_roles(pdf, [
            FontExpectation("chinese-titlepage", title_anchor.group(), "SimHei", page_number=chinese_title_pages[0] + 1),
        ]))
        require(normalize(expected_date) in page_texts[0], "Graduate cover overflowed: date left its first page")
        require(normalize(expected_date) in page_texts[chinese_title_pages[0]],
                "Chinese title page overflowed: date left the title page")
        if metadata["zufe-thesis"].get("subtitle", "").strip():
            for page_index in (0, chinese_title_pages[0], english_title_pages[0]):
                require("SUBTITLEMARK" in page_texts[page_index],
                        f"Graduate subtitle missing from page {page_index + 1}")
    if not metadata["zufe-thesis"].get("subtitle", "").strip():
        require("SUBTITLEMARK" not in text, "Disabled subtitle still appears")
    if "  \n" in metadata["title"]:
        title_definition = tex.split(r"\newcommand{\thesisTitle}", 1)[1].split(r"\newcommand", 1)[0]
        require(r"\\" in title_definition, "Explicit title line break was lost")
    require(r"\&" in tex and r"\%" in tex and r"\_" in tex and r"\#" in tex,
            "Special title characters were not escaped")
    artifacts.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pdf, artifacts / f"{case.name}.pdf")
    shutil.copy2(paper.with_suffix(".tex"), artifacts / f"{case.name}.tex")
    shutil.copy2(paper.with_suffix(".log"), artifacts / f"{case.name}-latex.log")
    return {**asdict(case), "pages": len(pages), "embedded_fonts": sorted(fonts),
            "body_font_size_tex_pt": float(body_size.group(1)),
            "font_selection": "file-first-system-family",
            "font_roles": font_roles,
            "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()}


def render_case(case: RenderCase, source: str, work_dir: Path, *, options: dict | None = None, alternate_layout: bool = False, long_frontmatter: bool = False) -> dict:
    project = work_dir / case.name / "project with spaces"
    logs = work_dir / case.name / "logs"
    install(source, project, logs)
    metadata = case_metadata(case)
    if options:
        for key, value in options.items():
            if value is None:
                metadata["zufe-thesis"].pop(key, None)
            else:
                metadata["zufe-thesis"][key] = value
    if alternate_layout:
        metadata["title"] = "排版验证 & 百分比 %  \n下划线 _ 井号 #"
        metadata["classoption"] = ["oneside"]
    if long_frontmatter:
        metadata["title"] = "数字经济环境下企业创新能力研究  \n实证分析 & 百分比 % 下划线 _ 井号 #"
        metadata["zufe-thesis"]["title-en"] = (
            "Quantifying Regional Infrastructure Resilience under Compound Climate and Economic Shocks  \n"
            "through Multiscale Identification, Scenario Analysis and Empirical Validation"
        )
        metadata["zufe-thesis"]["subtitle-en"] = (
            "SUBTITLEMARK Evidence from Public Transport Networks, Longitudinal Observations and Household Mobility Surveys"
        )
    paper, source_hashes = prepare_fixture(project, metadata, omit_appendices=alternate_layout,
                                          include_abstracts=case.include_abstracts, long_abstract=long_frontmatter)
    run(["quarto", "inspect", "papers/paper.qmd"], project, logs / "inspect.log")
    run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project, logs / "render.log")
    for path, digest in source_hashes.items():
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"Rendering rewrote source: {path}")
    result = inspect_pdf(case, paper, metadata, work_dir / "artifacts", omit_appendices=alternate_layout,
                         long_frontmatter=long_frontmatter)
    shutil.copy2(logs / "render.log", work_dir / "artifacts" / f"{case.name}.log")
    print(f"PASS {case.name}: {result['pages']} pages", flush=True)
    return result


def lifecycle_checks(source: str, work_dir: Path) -> None:
    project = work_dir / "lifecycle" / "existing project"
    logs = work_dir / "lifecycle" / "logs"
    extension = install(source, project, logs)
    user_file = project / "user-note.qmd"
    user_file.write_text("# Existing author content\n", encoding="utf-8")
    manifest = extension / "_extension.yml"
    original = manifest.read_bytes()
    manifest.write_bytes(original + b"\n# local edit to be replaced by update\n")
    run(["quarto", "update", "extension", source, "--no-prompt"], project, logs / "update.log")
    require(manifest.read_bytes() == original, "Extension update did not restore the packaged file")
    extension_id = extension.relative_to(project / "_extensions").as_posix()
    run(["quarto", "remove", extension_id, "--no-prompt"], project, logs / "remove.log")
    require(not manifest.exists(), "Extension removal left its manifest behind")
    require(user_file.read_text(encoding="utf-8") == "# Existing author content\n", "Lifecycle overwrote author content")
    starter = work_dir / "lifecycle" / "new thesis"
    starter.mkdir()
    run(["quarto", "use", "template", source, "--no-prompt"], starter, logs / "template.log")
    require((starter / "index.qmd").is_file(), "Starter installation did not provide index.qmd")
    require(any((starter / "article").glob("*.qmd")), "Starter has no modular chapter sources")
    for development_path in ("scripts", "tests", "docs", ".github", ".work"):
        require(not (starter / development_path).exists(), f"Starter leaked development files: {development_path}")
    run(["quarto", "render", "index.qmd", "--to", FORMAT], starter, logs / "starter-render.log")
    require((starter / "_output" / "index.pdf").is_file(), "Installed starter did not render")
    starter_tex = (starter / "index.tex").read_text(encoding="utf-8")
    require(r"\chapter{引~~~~言}" in starter_tex, "Starter introduction lost its four nonbreaking spaces")
    require(r"\unnumchapter{致~~~~谢}" in starter_tex, "Default acknowledgement lost its four nonbreaking spaces")
    conclusion = r"\unnumchapter{结~~~~论}" + "\n" + r"\ctexset{section/number=\arabic{section}}"
    require(conclusion in starter_tex, "Starter conclusion must use the native unnumbered chapter entry")
    require(starter_tex.index(conclusion) < starter_tex.index(r"\input{zufe-quarto-assets/misc/reference}"),
            "Conclusion must precede the bibliography")
    starter_reader = PdfReader(starter / "_output" / "index.pdf")
    conclusion_pages = [i for i, page in enumerate(starter_reader.pages)
                        if "本工程展示了模块化写作" in normalize(page.extract_text())]
    require(len(conclusion_pages) == 1, "Starter conclusion body is missing or duplicated")
    conclusion_text = starter_reader.pages[conclusion_pages[0]].extract_text()
    require(re.search(r"(?m)^结\s*论\s*$", conclusion_text) is not None,
            "Conclusion heading must be unnumbered on its own page")
    print("PASS install / update / remove / starter", flush=True)


def font_integration_checks(source: str, work_dir: Path) -> None:
    """Render installed local fonts while fontconfig can see only Latin Modern.

    The namespaced extension and renamed nested entry exercise Quarto's resource
    copying. PDF character fonts prove that all nine original faces were used.
    """
    project = work_dir / "font-integration" / "project_with spaces 中文"
    logs = work_dir / "font-integration" / "logs"
    extension = install(source, project, logs)
    namespaced = project / "_extensions/zufe-thesis-toolkit/zufe-thesis"
    if extension != namespaced:
        namespaced.parent.mkdir(parents=True, exist_ok=True)
        extension.rename(namespaced)
    font_dir = namespaced / "pdf/zufe-quarto-assets/fonts"
    font_dir.mkdir(exist_ok=True)
    samples = (
        ("simsun.ttf", "SimSun", r"\songti", "宋体样本"),
        ("simhei.ttf", "SimHei", r"\heiti", "黑体样本"),
        ("simkai.ttf", "KaiTi", r"\kaishu", "楷体样本"),
        ("simfang.ttf", "FangSong", r"\fangsong", "仿宋样本"),
        ("simli.ttf", "LiSu", r"\lishu", "隶书样本"),
        ("times.ttf", "TimesNewRomanPSMT", r"\rmfamily", "Times regular ABC abc"),
        ("timesbd.ttf", "TimesNewRomanPS-BoldMT", r"\rmfamily\bfseries", "Times bold ABC abc"),
        ("timesi.ttf", "TimesNewRomanPS-ItalicMT", r"\rmfamily\itshape", "Times italic ABC abc"),
        ("timesbi.ttf", "TimesNewRomanPS-BoldItalicMT", r"\rmfamily\bfseries\itshape", "Times bold italic ABC abc"),
    )
    for filename, face, _, _ in samples:
        selected = run(["fc-match", "--format", "%{file}\n%{postscriptname}\n", f":postscriptname={face}"],
                       project, logs / f"source-{filename}.log").splitlines()
        require(len(selected) == 2 and selected[1] == face, f"Missing original font: {face}")
        shutil.copy2(selected[0], font_dir / filename)
    lm_font = run(["kpsewhich", "lmroman10-regular.otf"], project, logs / "latin-modern.log").strip()
    require(Path(lm_font).is_file(), "Latin Modern OpenType fonts are missing")
    fontconfig = project / "fontconfig.xml"
    fontconfig.write_text(
        '<?xml version="1.0"?>\n<fontconfig>'
        f'<dir>{escape(str(Path(lm_font).parent))}</dir>'
        f'<cachedir>{escape(str(project / ".font-cache"))}</cachedir></fontconfig>\n', encoding="utf-8")
    local_only = {"FONTCONFIG_FILE": str(fontconfig)}
    visible = run(["fc-list", "--format", "%{postscriptname}\n"], project,
                  logs / "isolated-fonts.log", env=local_only).splitlines()
    require("LMRoman10-Regular" in visible and not {face for _, face, _, _ in samples} & set(visible),
            "Local-font regression did not isolate original fonts from fontconfig")
    sample_body = "\n".join("{" + command + " " + text + r"}\par" for _, _, command, text in samples)
    entries = ("first.qmd", "papers/renamed.qmd")
    (project / "_quarto.yml").write_text(
        yaml.safe_dump({"project": {"type": "default", "render": list(entries)}}), encoding="utf-8")
    artifacts = work_dir / "artifacts"
    artifacts.mkdir(exist_ok=True)
    results = {}
    for entry in entries:
        paper = project / entry
        paper.parent.mkdir(exist_ok=True)
        metadata = case_metadata(RenderCase(paper.stem, "bachelor", report_style=1, toc=False))
        metadata.pop("bibliography")
        paper.write_text("---\n" + yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False)
                         + "---\n\n# 独立字体验证\n\n```{=latex}\n" + sample_body + "\n```\n", encoding="utf-8")
        original = paper.read_bytes()
        run(["quarto", "render", entry, "--to", FORMAT], project, logs / f"{paper.stem}.log", env=local_only)
        require(paper.read_bytes() == original, f"Rendering rewrote {entry}")
        pdf = paper.with_suffix(".pdf")
        results[entry] = inspect_font_roles(pdf, [FontExpectation(filename, text, face)
                                                for filename, face, _, text in samples])
        shutil.copy2(pdf, artifacts / f"font-integration-{paper.stem}.pdf")
    shapes = (REPOSITORY / "tests/fixtures/font-shapes.tex").read_text()
    expectations = [
        FontExpectation("mono-slanted", "Slanted ABC abc", "LMMonoSlant10-Regular"),
        FontExpectation("mono-small-caps", "Small caps ABC abc", "LMMonoCaps10-Regular"),
        FontExpectation("mono-small-caps-slanted", "Small caps slanted ABC abc", "LMMonoCaps10-Oblique"),
        FontExpectation("sans-slanted", "Sans slanted ABC abc", "LMSans12-Oblique"),
        FontExpectation("sans-small-caps", "Sans small caps ABC abc", "LMRomanCaps10-Regular"),
    ]
    for label, document_class in (("native", r"\documentclass[fontset=none]{ctexbook}"),
                                  ("thesis", r"\documentclass[bachelor,noprovenance]{zufe-quarto}")):
        paper = project / f"font-shapes-{label}.tex"
        paper.write_text(shapes.replace("DOCUMENT_CLASS", document_class))
        run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "-no-mktex=tfm", paper.name],
            project, logs / f"font-shapes-{label}.log", env=local_only)
        pdf = paper.with_suffix(".pdf")
        results[f"shapes-{label}"] = inspect_font_roles(pdf, expectations)
        shutil.copy2(pdf, artifacts / pdf.name)
    (project / "zufe-quarto-assets/fonts/simkai.ttf").unlink()
    # xeCJK 按使用加载字族；只排 Latin Modern 不会触发缺失的楷体。
    missing_font = project / "missing-font.tex"
    missing_font.write_text(
        r"\documentclass[bachelor,noprovenance]{zufe-quarto}" + "\n"
        r"\newcommand{\reportStyle}{0}\pagestyle{empty}" + "\n"
        r"\begin{document}\kaishu 缺字体验证\end{document}" + "\n", encoding="utf-8")
    output = run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", missing_font.name],
                 project, logs / "missing-font.log", env=local_only, expect_failure=True)
    require("fontspec" in output and "KaiTi" in output, "Missing font did not fail with a fontspec diagnostic")
    (artifacts / "font-integration.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print("PASS installed owner paths / local fonts / renamed entries / native Latin shapes / missing font", flush=True)


def native_layout_checks(source: str, work_dir: Path, *, document_figure_position: str | None = None) -> None:
    """Measure installed-format heading, float and image behavior in the PDF."""
    case_name = "native-layout" if document_figure_position is None else f"native-layout-figure-{document_figure_position}"
    project = work_dir / case_name / "project with spaces"
    logs = work_dir / case_name / "logs"
    artifacts = work_dir / "artifacts"
    install(source, project, logs)
    metadata = case_metadata(RenderCase(case_name, "bachelor", report_style=1, toc=False))
    metadata.pop("bibliography")
    if document_figure_position is not None:
        metadata["format"][FORMAT]["fig-pos"] = document_figure_position
    body = (REPOSITORY / "tests/fixtures/native-layout.qmd").read_text(encoding="utf-8")
    paper = project / "paper.qmd"
    paper.write_text("---\n" + yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False)
                     + "---\n\n" + body, encoding="utf-8")
    (project / "_quarto.yml").write_text("project:\n  type: default\n  render: [paper.qmd]\n", encoding="utf-8")
    write_figure(project / "figure.png")
    write_figure(project / "wide.png", width=1800)
    write_figure(project / "tall.png", width=70, height=1800)
    run(["quarto", "render", "paper.qmd", "--to", FORMAT], project, logs / "render.log")
    artifacts.mkdir(parents=True, exist_ok=True)
    for suffix in (".qmd", ".pdf", ".tex", ".log"):
        shutil.copy2(paper.with_suffix(suffix), artifacts / f"{case_name}{suffix}")

    figure_positions = {"DEFAULT": "tbp", "QMDDEFAULT": document_figure_position or "htbp",
                        "EXPLICIT": "htbp", "BOTTOM": "b", "HERE": "H"}
    table_markers = ("HEADLEFT", "HEADRIGHT", "LEFTWIDEVALUE", "RIGHTWIDEVALUE", "LSHORT", "RSHORT",
                     "731049", "179", "468052", "358")
    section_markers = ("SECPREV", "SECTITLE", "SECNEXT", "SUBPREV", "SUBTITLE", "SUBNEXT")
    markers = ("LEVELFIVE", "BODYFIVE", "LEVELSIX", "BODYSIX",
               "BEFORETABLE", "TABLECAPTION", "BEFOREOVERRIDE", "OVERRIDECAPTION") + table_markers + section_markers + tuple(
        prefix + part for prefix in figure_positions for part in ("BEFORE", "CAPTION", "AFTER"))
    positions: dict[str, tuple[int, float, float, float]] = {}
    column_text: dict[str, tuple[float, float]] = {}
    with pdfium.PdfDocument(paper.with_suffix(".pdf")) as document:
        for page_number, page in enumerate(document, start=1):
            text_page = page.get_textpage()
            try:
                for marker in markers:
                    searcher = text_page.search(marker, match_case=True, match_whole_word=True)
                    try:
                        match = searcher.get_next()
                        if match is None:
                            continue
                        require(marker not in positions and searcher.get_next() is None,
                                f"Native layout marker is not unique: {marker}")
                        x, baseline = c_double(), c_double()
                        # 粗体字形边界会变；字符原点才能准确比较标题和正文是否同一基线。
                        require(bool(pdfium.raw.FPDFText_GetCharOrigin(text_page, match[0], x, baseline)),
                                f"Cannot read the baseline of {marker}")
                        positions[marker] = (page_number, x.value, baseline.value, page.get_height())
                        if marker in table_markers:
                            start, length = match
                            left = text_page.get_charbox(start, loose=True)[0]
                            right = text_page.get_charbox(start + length - 1, loose=True)[2]
                            column_text[marker] = (left, right)
                    finally:
                        searcher.close()
            finally:
                text_page.close()
                page.close()
    require(set(positions) == set(markers), f"Missing native layout markers: {set(markers) - positions.keys()}")
    # Upstream's bold SimHei uses filled and stroked glyphs with our locked family.
    inspect_font_roles(paper.with_suffix(".pdf"), [
        FontExpectation("section-heading", "二级字重验证", "SimHei", stroke=True),
        FontExpectation("subsection-heading", "三级字重验证", "SimHei", stroke=True),
    ])
    images: dict[str, list[tuple[float, float]]] = {"wide": [], "tall": []}
    for page in PdfReader(paper.with_suffix(".pdf")).pages:
        resources = page["/Resources"].get("/XObject")
        if resources is None:
            continue
        xobjects = resources.get_object()
        def record_image_size(operator: bytes, operands: list, matrix: list, text_matrix: list) -> None:
            if operator != b"Do":
                return
            item = xobjects[operands[0]].get_object()
            if item.get("/Subtype") != "/Image":
                return
            pixels = (item["/Width"], item["/Height"])
            name = "wide" if pixels == (1800, 70) else "tall" if pixels == (70, 1800) else None
            if name:
                # 像素数只用于识别样本；绘制矩阵给出最终 PDF 中的实际尺寸。
                images[name].append(((matrix[0] ** 2 + matrix[1] ** 2) ** 0.5,
                                     (matrix[2] ** 2 + matrix[3] ** 2) ** 0.5))
        page.extract_text(visitor_operand_before=record_image_size)
    log = paper.with_suffix(".log").read_text(encoding="utf-8", errors="replace")
    limits = dict(re.findall(r"ZUFE-NATIVE-(LINEWIDTH|TEXTHEIGHT)=([\d.]+)pt", log))
    require(set(limits) == {"LINEWIDTH", "TEXTHEIGHT"}, "Missing image-size diagnostics")
    # PDF 坐标使用 bp，TeX 的 \the 长度使用 pt。
    width_limit, height_limit = (float(limits[key]) * 72 / 72.27 for key in ("LINEWIDTH", "TEXTHEIGHT"))
    placement = re.search(r"ZUFE-NATIVE-FIGURE=([^\s]+)", log)
    checks = {"raw-figure-default-tbp": placement is not None and placement.group(1) == "tbp"}
    # The native longtable starts after its default glue unless explicitly overridden.
    for before, caption, expected in (("BEFORETABLE", "TABLECAPTION", 35.37), ("BEFOREOVERRIDE", "OVERRIDECAPTION", 53.42)):
        text, title = positions[before], positions[caption]
        checks[f"{caption}-leading"] = text[0] == title[0] and abs(text[2] - title[2] - expected) < 2
    for heading, wide, short, aligned_edge in (("HEADLEFT", "LEFTWIDEVALUE", "LSHORT", 0),
                                               ("HEADRIGHT", "RIGHTWIDEVALUE", "RSHORT", 1)):
        checks[f"{heading}-alignment"] = abs(column_text[heading][aligned_edge] - column_text[wide][aligned_edge]) < 0.5
        checks[f"{short}-body-alignment"] = abs(column_text[wide][aligned_edge] - column_text[short][aligned_edge]) < 0.5
    checks["numeric-default-left"] = abs(column_text["731049"][0] - column_text["179"][0]) < 0.5
    checks["numeric-explicit-left"] = abs(column_text["468052"][0] - column_text["358"][0]) < 0.5
    for prefix, before, after in (("SEC", 32.55, 29.42), ("SUB", 27.92, 25.20)):
        prev, title, following = (positions[prefix + role] for role in ("PREV", "TITLE", "NEXT"))
        checks[f"{prefix}-heading-spacing"] = (prev[0] == title[0] == following[0]
            and abs(prev[2] - title[2] - before) < 1.5 and abs(title[2] - following[2] - after) < 1.5)
    tex = paper.with_suffix(".tex").read_text(encoding="utf-8")
    figure_options = {}
    for options, content in re.findall(r"\\begin\{figure\}(?:\[([^\]]*)\])?(.*?)\\end\{figure\}", tex, re.DOTALL):
        for label in re.findall(r"\\label\{(fig-[^}]+)\}", content):
            require(label not in figure_options, f"Duplicate figure label: {label}")
            figure_options[label] = options
    expected_options = {"fig-raw-default": "", "fig-qmd-default": figure_positions["QMDDEFAULT"],
                        "fig-explicit": "htbp", "fig-bottom": "b", "fig-here": "H"}
    for label, expected in expected_options.items():
        checks[f"{label}-tex-position"] = figure_options.get(label) == expected
    for heading, paragraph in (("LEVELFIVE", "BODYFIVE"), ("LEVELSIX", "BODYSIX")):
        title, text = positions[heading], positions[paragraph]
        checks[f"{heading}-run-in"] = title[0] == text[0] and abs(title[2] - text[2]) < 0.1 and title[1] < text[1]
    for prefix, expected in figure_positions.items():
        before, caption, after = (positions[prefix + part] for part in ("BEFORE", "CAPTION", "AFTER"))
        same_page = before[0] == caption[0] == after[0]
        if expected in ("tbp", "b"):
            checks[f"{prefix}-figure-position"] = same_page and caption[2] < 0.2 * caption[3] and caption[2] < after[2] < before[2]
        else:
            checks[f"{prefix}-figure-position"] = same_page and after[2] < caption[2] < before[2]
    for name, sizes in images.items():
        if len(sizes) != 1:
            checks[f"{name}-image-bounded"] = False
            continue
        width, height = sizes[0]
        expected_ratio = 1800 / 70 if name == "wide" else 70 / 1800
        checks[f"{name}-image-bounded"] = (
            0 < width <= width_limit + 1 and 0 < height <= height_limit + 1
            and abs((width if name == "wide" else height) - (width_limit if name == "wide" else height_limit)) < 1
            and abs((width / height) / expected_ratio - 1) < 0.001)
    report = {"checks": checks, "document_figure_position": document_figure_position,
              "figure_options": figure_options, "positions_page_x_baseline_height_bp": positions,
              "figure_default": placement.group(1) if placement else None,
              "image_sizes_bp": images, "image_limits_bp": [width_limit, height_limit]}
    # 先记录所有测量值，旧实现即使同时破坏标题和浮动位置也能留下完整反证。
    (artifacts / f"{case_name}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    require(all(checks.values()), f"Native layout checks failed: {[name for name, passed in checks.items() if not passed]}")
    print(f"PASS {case_name}: run-in headings / figure placement / QMD image bounds", flush=True)


def code_style_checks(source: str, work_dir: Path) -> None:
    """Compare ordinary code fences with the same native listings styles."""
    project = work_dir / "code-styles" / "project with spaces"
    logs = work_dir / "code-styles" / "logs"
    artifacts = work_dir / "artifacts"
    install(source, project, logs)
    metadata = case_metadata(RenderCase("code-styles", "bachelor", report_style=1, toc=False))
    metadata.pop("bibliography")
    body = (REPOSITORY / "tests/fixtures/code-styles.qmd").read_text(encoding="utf-8")
    body = body.replace("<!-- LONG_CODE -->", "\n".join(
        f"print('CODELINE{index:03d}')" for index in range(1, 81)))
    styles = {"python": "Python", "java": "Java", "cpp": "C++", "c++": "C++"}
    fences = re.compile(r"^```(python|java|cpp|c\+\+)\n(.*?)\n```$", re.MULTILINE | re.DOTALL | re.IGNORECASE)
    expected_blocks = [(styles[match[1].lower()], match[2]) for match in fences.finditer(body)
                       if r"\end{lstlisting}" not in match[2]]
    # 同一上下文只替换代码表示，避免章节、页码或上下文差异掩盖样式差异。
    def native_fence(match: re.Match) -> str:
        if r"\end{lstlisting}" in match[2]:
            return match[0]
        return ("```{=latex}\n\\begin{lstlisting}[style=" + styles[match[1].lower()] + "]\n"
                + match[2] + "\n\\end{lstlisting}\n```")
    native_body = fences.sub(native_fence, body)
    (project / "_quarto.yml").write_text("project:\n  type: default\n  render: [paper.qmd]\n", encoding="utf-8")
    paper = project / "paper.qmd"
    artifacts.mkdir(parents=True, exist_ok=True)
    for name, content in (("code-styles", body), ("code-styles-native", native_body)):
        paper.write_text("---\n" + yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False)
                         + "---\n\n" + content, encoding="utf-8")
        original = paper.read_bytes()
        run(["quarto", "render", "paper.qmd", "--to", FORMAT], project, logs / f"{name}.log")
        require(paper.read_bytes() == original, f"Rendering rewrote {name} source")
        for suffix in (".qmd", ".pdf", ".tex", ".log"):
            shutil.copy2(paper.with_suffix(suffix), artifacts / f"{name}{suffix}")

    tex = (artifacts / "code-styles.tex").read_text(encoding="utf-8")
    listings = re.findall(r"\\begin\{lstlisting\}(?:\[([^\n]*?)\])?\n(.*?)\\end\{lstlisting\}",
                          tex, flags=re.DOTALL)
    checks = {}
    for index, (style, content) in enumerate(expected_blocks, start=1):
        matches = [(options, code) for options, code in listings if code.rstrip("\n") == content]
        checks[f"mapped-block-{index}-{style}"] = len(matches) == 1 and bool(
            re.search(r"(?:^|,)\s*style\s*=\s*\{?" + re.escape(style) + r"\}?(?:,|$)", matches[0][0]))
    unchanged_markers = ("UNMARKEDCODE", "UNKNOWNCODE", "IDENTIFIEDCODE", "CAPTIONEDCODE",
                         "TERMINATORCODE", "COMPUTECODE", "COMPUTEOUTPUT")
    for marker in unchanged_markers:
        checks[f"unchanged-{marker}"] = not any(marker in code for _, code in listings)
    checks["raw-listing-preserved"] = r"\begin{lstlisting}[style=Java]" + "\n// RAWLISTING\nclass RawExample {}\n" + r"\end{lstlisting}" in tex

    page_texts = []
    page_pixels = []
    with pdfium.PdfDocument(artifacts / "code-styles.pdf") as document, \
            pdfium.PdfDocument(artifacts / "code-styles-native.pdf") as reference:
        checks["native-page-count"] = len(document) == len(reference)
        for page_number, page in enumerate(document):
            text_page = page.get_textpage()
            page_texts.append(normalize(text_page.get_text_range()))
            text_page.close()
            bitmap = page.render(scale=1)
            actual = hashlib.sha256(bytes(bitmap.buffer)).hexdigest()
            bitmap.close()
            expected = None
            if page_number < len(reference):
                native_page = reference[page_number]
                native_bitmap = native_page.render(scale=1)
                expected = hashlib.sha256(bytes(native_bitmap.buffer)).hexdigest()
                native_bitmap.close()
                native_page.close()
            page_pixels.append({"page": page_number + 1, "actual": actual, "native": expected})
            page.close()
    checks["native-pixels-identical"] = all(page["actual"] == page["native"] for page in page_pixels)
    for marker in unchanged_markers + ("PYTHONMARK", "JAVAMARK", "CPPMARK", "CPPALIAS", "UPPERCASECODE",
                                       "RAWLISTING", "APPENDIXCODE", "LONGSTART", "LONGEND"):
        checks[f"pdf-preserves-{marker}"] = any(marker in text for text in page_texts)
    line_pages = {f"CODELINE{index:03d}": [page + 1 for page, text in enumerate(page_texts)
                                          if f"CODELINE{index:03d}" in text] for index in range(1, 81)}
    checks["all-code-lines-preserved"] = all(len(pages) == 1 for pages in line_pages.values())
    checks["long-code-crosses-pages"] = len({page for pages in line_pages.values() for page in pages}) >= 2
    log = (artifacts / "code-styles.log").read_text(encoding="utf-8", errors="replace")
    checks["long-lines-fit"] = "Overfull \\hbox" not in log
    checks["code-cannot-execute-tex"] = "ZUFE-UNSAFE-EXECUTION" not in log
    (artifacts / "code-styles.json").write_text(json.dumps(
        {"checks": checks, "line_pages": line_pages, "page_pixels": page_pixels}, indent=2) + "\n", encoding="utf-8")
    require(all(checks.values()), f"Code style checks failed: {[name for name, passed in checks.items() if not passed]}")
    print("PASS code styles: mappings / unchanged code paths / native PDF parity / long code", flush=True)


def negative_checks(source: str, work_dir: Path) -> None:
    invalid_values = (
        ("degree", "unsupported"), ("report-style", 3),
        ("anonymous", "sometimes"), ("anonymuos", True),
        ("title", None), ("date", "not-a-date"), ("thesis-conclusion", None),
    )
    for name, value in invalid_values:
        project = work_dir / f"invalid-{name}"
        logs = project / "logs"
        install(source, project, logs)
        metadata = case_metadata(CASES[0])
        if name == "title":
            del metadata["title"]
        elif name == "date":
            metadata["date"] = value
            del metadata["zufe-thesis"]["date-cn"]
        elif name != "thesis-conclusion":
            metadata["zufe-thesis"][name] = value
        paper, _ = prepare_fixture(project, metadata)
        if name == "thesis-conclusion":
            with paper.open("a", encoding="utf-8") as stream:
                stream.write("\n::: {.thesis-conclusion}\nDuplicate conclusion.\n:::\n")
        output = run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project,
                     logs / "expected-error.log", expect_failure=True)
        expected = "only one .thesis-conclusion block" if name == "thesis-conclusion" else name
        require(expected in output.lower(), f"Invalid {name} did not produce an actionable error")
    print("PASS invalid metadata / date / duplicate conclusion", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--package-only", action="store_true", help="Build zufe-thesis.zip without running checks")
    scope.add_argument("--case", action="append", choices=[case.name for case in CASES],
                       help="Render only the selected degree/anonymous cases")
    scope.add_argument("--only", choices=("native-layout", "code-styles", "font-integration"),
                       help="Run one focused rendering regression")
    parser.add_argument("--work-dir", type=Path, default=REPOSITORY / ".work" / "verification")
    parser.add_argument("--source", help="Install this Quarto archive or remote tag instead of packaging the checkout")
    args = parser.parse_args()
    if args.package_only and args.source:
        parser.error("--package-only accepts only --work-dir")
    work_dir = args.work_dir.resolve()
    if work_dir.exists():
        parser.error(f"Work directory already exists; choose a new --work-dir: {work_dir}")
    work_dir.mkdir(parents=True)
    source = args.source or str(installation_archive(REPOSITORY, work_dir))
    if args.package_only:
        print(f"Created installation archive (not validated): {source}", flush=True)
        return 0
    if args.source and Path(args.source).is_file():
        source = str(Path(args.source).resolve())
    selected = [] if args.only else [case for case in CASES if args.case is None or case.name in args.case]
    full_run = args.case is None and args.only is None
    summary = {"platform": platform.platform(), "python": platform.python_version(), "source": args.source or Path(source).name,
               "cases": [], "status": "running"}
    summary_path = work_dir / "artifacts" / "summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        summary["quarto"] = run(["quarto", "--version"], REPOSITORY, work_dir / "quarto-version.log").strip()
        for case in selected:
            summary["cases"].append(render_case(case, source, work_dir))
        if full_run or args.only == "native-layout":
            for figure_position in (None, "b"):
                native_layout_checks(source, work_dir, document_figure_position=figure_position)
        if full_run or args.only == "code-styles":
            code_style_checks(source, work_dir)
        if full_run or args.only == "font-integration":
            font_integration_checks(source, work_dir)
        if full_run:
            extra = RenderCase("bachelor-no-provenance-or-subtitle", "bachelor")
            summary["cases"].append(render_case(extra, source, work_dir,
                options={"provenance": False, "subtitle": None, "date-cn": None,
                         "abstract-title": WRAPPED_ABSTRACT_TITLE,
                         "keywords-cn": "排版；交叉引用；复现", "keywords-en": "typesetting; reproducibility"},
                alternate_layout=True))
            for toc in (True, False):
                no_abstract = RenderCase(f"bachelor-no-abstract{'-no-toc' if not toc else ''}", "bachelor",
                                         include_abstracts=False, toc=toc)
                summary["cases"].append(render_case(no_abstract, source, work_dir))
            for subtitle in (True, False):
                graduate = RenderCase(f"master-long-{'subtitle' if subtitle else 'no-subtitle'}", "master")
                summary["cases"].append(render_case(graduate, source, work_dir,
                    options={} if subtitle else {"subtitle": "　 "}, long_frontmatter=True))
            negative_checks(source, work_dir)
            lifecycle_checks(source, work_dir)
        summary["status"] = "passed"
        print(f"All requested checks passed. Artifacts: {summary_path.parent}", flush=True)
        return 0
    except (KeyboardInterrupt, SystemExit) as error:
        summary["status"] = "cancelled"
        summary["error"] = f"Interrupted: {error}"
        raise
    except (AssertionError, OSError, subprocess.TimeoutExpired) as error:
        summary["status"] = "failed"
        summary["error"] = str(error)
        print(f"FAIL: {error}", file=sys.stderr, flush=True)
        return 1
    finally:
        if summary["status"] == "failed":
            for log in work_dir.glob("*/logs/*.log"):
                diagnostic = summary_path.parent / "diagnostics" / log.parent.parent.name / log.name
                diagnostic.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(log, diagnostic)
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    with command_signals():
        raise SystemExit(main())
