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
from ctypes import c_double, c_int, c_uint, create_string_buffer
from dataclasses import asdict, dataclass
from pathlib import Path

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
            # 父进程退出不代表 Pandoc/Typst 等后代也退出；仍需清理整个进程组。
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
        ".vscode/settings.json", ".vscode/tasks.json", "preview/live.ts", "preview/tinymist.ts", "preview/viewer.html",
        "preview/bin/quarto", "preview/bin/tools/pandoc",
        ".dockerignore", ".devcontainer/devcontainer.json", ".docker/Dockerfile.local",
        ".docker/build.cmd", ".docker/build.sh", ".docker/registries.txt", ".docker/prefetch.py", ".docker/quarto.sh",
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


def provide_local_fonts(extension: Path) -> None:
    """Expose private fonts only in disposable installs. The ZIP never contains them."""
    if Path("/opt/zufe/runtime.json").is_file():
        return
    relative = Path("pdf/zufe-quarto-assets/fonts")
    target = extension / relative
    target.mkdir(exist_ok=True)
    for font in (REPOSITORY / "_extensions/zufe-thesis" / relative).glob("*"):
        if font.suffix.lower() in {".ttf", ".ttc", ".otf"} and not (target / font.name).exists():
            (target / font.name).symlink_to(font)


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
        "format": {FORMAT: {"keep-typ": True, "toc": case.toc}},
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


def check_appendix_links(reader: PdfReader, pages: list[str]) -> None:
    """Check printed figure, table and equation links including B's references to A."""
    first, second = (next(i for i, text in enumerate(pages) if marker in text)
                     for marker in ("APPENDIXALPHA", "APPENDIXBETA"))
    for index in (first, second):
        targets = []
        for annotation in reader.pages[index].get("/Annots", []):
            link = annotation.get_object()
            destination = link.get("/Dest") or link.get("/A", {}).get("/D")
            if not destination:
                continue
            destination = destination.get_object()
            if isinstance(destination, str):
                target = reader.get_destination_page_number(reader.named_destinations[destination])
            else:
                target = reader.get_page_number(destination[0].get_object())
            targets.append(target)
        require(targets.count(index) >= 4 and (index == first or targets.count(first) >= 3),
                f"Incorrect appendix links on page {index + 1}: {targets}")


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
            # The school name moves three elastic spaces down for each space the fields move up.
            shift = (first_y - 298.415) / 3
            require(abs(identity_y + shift - 567) < .2 and abs(origins[-1][1] + shift - 755.516) < .2,
                    f"{case.name}: graduate cover fields lost their vertical alignment")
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


def check_numbered_objects(text: pdfium.PdfTextPage) -> None:
    """Check measured caption gaps and the position and size of the E=mc² display."""
    for caption in ("第一章示意图", "第一章数据表"):
        x, y = glyph_origin(text, caption)
        prefix = "图" if "图" in caption else "表"
        starts = [char_origin(text, i) for i in range(text.count_chars())
                  if chr(pdfium.raw.FPDFText_GetUnicode(text, i)) == prefix]
        # 12 pt prefix, 3 pt gap, 15 pt number (1.1), one 12 pt em before the caption.
        require(any(abs(baseline - y) < .1 and abs(x - left - 42) < .2 for left, baseline in starts),
                f"{caption} number-to-title gap does not match the 12 pt reference")
    label_x, label_y = glyph_origin(text, "(1.1)")
    require(abs(label_x - 501.42) < .5, "Equation label is not flush right")
    with closing(text.search("=")) as search:
        equals = search.get_next()
        require(equals is not None, "Missing display equation")
        x, y = char_origin(text, equals[0])
        size = pdfium.raw.FPDFText_GetFontSize(text, equals[0])
        require(abs(size - 12) < .1, f"Unexpected equation size: {size} bp")
        # With Latin Modern Math, the '=' in this centered formula starts 10.66 pt left of center.
        require(abs(y - label_y) < 1 and abs(x + 10.66 - text.page.get_width() / 2) < 1,
                "Display equation or its number moved off the center baseline")


def check_section_geometry(pdf: Path) -> None:
    """Match the section number, its two gaps and neighboring baselines to upstream v2.0.2."""
    with pdfium.PdfDocument(pdf) as document:
        for page in document:
            with closing(page), closing(page.get_textpage()) as text:
                if "编号前的正文行" not in text.get_text_range():
                    continue
                indent_x, leading_y = glyph_origin(text, "正文行距基准")
                _, before_y = glyph_origin(text, "编号前的正文行")
                require(abs(indent_x - (2.5 * 72 / 2.54 + 24)) < .1, "Expected a two-character first-line indent")
                require(abs(before_y - leading_y - 22.032) < .1, "Unexpected body baseline spacing")
                first_x, chapter_y = glyph_origin(text, "引")
                last_x, _ = glyph_origin(text, "言")
                require(abs(last_x - first_x - 31.984) < .05, "Missing two-character chapter spacing")
                require(abs(chapter_y - 152.25) < 1, f"Unexpected chapter baseline: {chapter_y:.2f}")
                check_numbered_objects(text)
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
        first_x, _ = glyph_origin(text, "引")
        last_x, _ = glyph_origin(text, "言")
        require(abs(last_x - first_x - 24) < .05, "Missing two-character chapter spacing in contents")
        numbers, leaders = {}, []
        for i in range(text.count_chars()):
            char = chr(pdfium.raw.FPDFText_GetUnicode(text, i))
            if char not in ".0123456789IVXL":
                continue
            x, y = char_origin(text, i)
            if y <= title_y or x < page_column - 30:
                continue
            if char == "." and x < page_column:
                leaders.append(y)
            elif x > page_column and char != ".":
                numbers.setdefault(round(y, 1), []).append((char, x))
        entries = sorted(numbers)
        expected_gap = 39.32
        require(len(entries) >= 3 and abs(entries[0] - title_y - expected_gap) < 1,
                "Wrong gap between contents heading and first entry")
        for first, second in zip(entries, entries[1:]):
            require(abs(second - first - 19.44) < .6, "Incorrect spacing between contents entries")
        # Periods and page numbers share a baseline, including on Roman pages.
        for baseline, glyphs in numbers.items():
            char, x = glyphs[-1]
            # Times New Roman at 12 bp advances by 3.996 bp for I, 6 bp per digit.
            inset = 1.002 if len(glyphs) == 1 and char == "I" else 0
            advance = 3.996 if char == "I" else 6
            require(abs(x + advance + inset - (page_column + 20)) < .06,
                    f"Contents page number misaligned at row {baseline:.1f} bp")
            require(sum(abs(y - baseline) < .06 for y in leaders) >= 4,
                    f"Contents leaders off the page-number baseline at {baseline:.1f} bp")


def check_titlepage_lines(pdf: Path, cn_page: int, en_page: int, expect_wrap: bool) -> None:
    with pdfium.PdfDocument(pdf) as document:
        with closing(document[1]) as page, closing(page.get_textpage()) as text:
            for anchor, y in (("本人郑重声明", 166.381), ("导师签名", 757.283)):
                require(abs(glyph_origin(text, anchor)[1] - y) < .2, f"Graduate declaration moved at {anchor}")
        for page_index in (cn_page, en_page):
            with closing(document[page_index]) as page, closing(page.get_textpage()) as text:
                depths = set()
                for i in range(text.count_chars()):
                    if abs(pdfium.raw.FPDFText_GetFontSize(text, i) - 24) < .05 and chr(pdfium.raw.FPDFText_GetUnicode(text, i)).isalpha():
                        depths.add(round(char_origin(text, i)[1], 1))
                title_lines = sorted(depths)[1:]
                if expect_wrap:
                    # The Typst title pages reserve room for the date even with wrapped subtitles.
                    expected = [330.5, 372.1] if page_index == cn_page else [349.6, 372.0, 394.5, 416.9, 439.3]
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
                require(title_y < label_y and title_x >= 2.5 * 72 / 2.54 - 2.1, f"Misplaced abstract title before {label}")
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
            bookmark = bookmarks.get(heading) or bookmarks.get(title)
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
    require((reader.metadata or {}).get("/Creator", "").startswith("Typst "), "Expected a Typst-generated PDF")
    require(paper.with_suffix(".typ").is_file(), "keep-typ did not retain the Typst input")
    require(all(abs(float(page.mediabox.width) - 595.28) < .1 and
                abs(float(page.mediabox.height) - 841.89) < .1 for page in reader.pages), "Expected A4 pages")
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
    contents = [page for page in pages if re.search(r"(?m)^目\s*录\s*$", page)]
    require(len(contents) == int(case.toc), "Table of contents option was ignored")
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
            require("Abstract" in contents[0] and "摘要" in normalize(contents[0]), "Bilingual abstracts must be listed in the contents")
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
        check_appendix_links(reader, page_texts)
        for letter in ("A", "B"):
            for token in (f"第{letter}.1", f"({letter}1)"):
                require(token in text, f"Missing appendix numbering: {token}")
        for token in ("附录A补充材料", "附录B复现说明", "图A1", "表A1", "式A1", "图B1", "表B1", "式B1"):
            require(token in text, f"Appendix heading or rendered cross-reference is wrong: {token}")
        require("附录A附录" not in text and "附录B附录" not in text,
                "Legacy appendix title prefix was duplicated")
    for first, last in (("LONGTABLEFIRST", "LONGTABLELAST"), ("ALGORITHMFIRST", "ALGORITHMLAST")):
        first_pages = [index for index, page in enumerate(page_texts) if first in page]
        last_pages = [index for index, page in enumerate(page_texts) if last in page]
        require(bool(first_pages) and bool(last_pages) and first_pages[0] < last_pages[-1],
                f"Expected {first} through {last} to survive across page boundaries")
    for chapter in (1, 2):
        for prefix in ("图", "表", "式"):
            token = f"{prefix}{chapter}.1"
            require(token in text, f"Missing numbered cross-reference: {token}")
        require(f"({chapter}.1)" in text, f"Missing equation number: {chapter}.1")
    for token in ("图1.1第一章示意图", "表1.1第一章数据表", "图2.1第二章示意图", "表2.1第二章结果表",
                  "表2.2跨页数据表", "合并单元格", "第二行", "可跨页算法验证", "Atinyexternallisting",
                  "classExample", "intmain()"):
        require(token in text, f"Missing printed fixture content: {token}")
    require(text.count("跨页数据表") == 1, "A long table must have one numbered caption")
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
        FontExpectation("body", "本章验证引用", "SimSun", size_bp=12),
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
        # 页面由模板匿名化；适配层也不能把 YAML 作者重新写入 PDF 属性。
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
        date_page = english_title_pages[0]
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
        first, second = metadata["title"].split("  \n")
        with (pdfium.PdfDocument(pdf) as document, closing(document[0]) as page,
              closing(page.get_textpage()) as title):
            _, first_y = glyph_origin(title, first[:2])
            _, second_y = glyph_origin(title, second[:2])
            require(second_y - first_y > 10, "Explicit title line break was lost")
    require(normalize(metadata["title"]) in page_texts[0], "Title or its special characters were lost")
    artifacts.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pdf, artifacts / f"{case.name}.pdf")
    shutil.copy2(paper.with_suffix(".typ"), artifacts / f"{case.name}.typ")
    return {**asdict(case), "pages": len(pages), "embedded_fonts": sorted(fonts),
            "body_font_size_bp": font_roles["body"][0]["size_bp"][0],
            "font_roles": font_roles,
            "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()}


def compare_upstream(paper: Path, extension: Path, reference: Path, logs: Path) -> None:
    """Compile the same input with the release layout and compare pages without PDF metadata."""
    project = paper.parents[1]
    shutil.copytree(reference, project / "upstream")
    original = paper.with_suffix(".typ").read_text(encoding="utf-8")
    prefix = f'#import "../{extension.relative_to(project).as_posix()}/pdf/zufe-typst/'
    require(original.count(prefix) == 2, "Unexpected Typst imports")
    other = paper.with_name("upstream.typ")
    other.write_text(original.replace(prefix, '#import "../upstream/'), encoding="utf-8")
    run(["quarto", "typst", "compile", "--root", str(project), "--font-path",
         str(extension / "pdf/zufe-quarto-assets/fonts"), str(other)], project, logs / "upstream.log")

    def pixels(page):
        with closing(page), closing(page.render(scale=2)) as bitmap:
            return bitmap.width, bitmap.height, hashlib.sha256(bitmap.buffer).digest()

    with pdfium.PdfDocument(paper.with_suffix(".pdf")) as local, pdfium.PdfDocument(other.with_suffix(".pdf")) as upstream:
        require(len(local) == len(upstream), f"Upstream page count differs: {paper}")
        for i in range(len(local)):
            require(pixels(local[i]) == pixels(upstream[i]), f"Upstream differs on page {i + 1}: {paper}")
        print(f"Matched upstream on all {len(local)} pages at 144 dpi", flush=True)


def render_case(case: RenderCase, source: str, work_dir: Path, *, options: dict | None = None, alternate_layout: bool = False, long_frontmatter: bool = False) -> dict:
    project = work_dir / case.name / "project with spaces"
    logs = work_dir / case.name / "logs"
    extension = install(source, project, logs)
    provide_local_fonts(extension)
    metadata = case_metadata(case)
    if options:
        for key, value in options.items():
            if value is None:
                metadata["zufe-thesis"].pop(key, None)
            else:
                metadata["zufe-thesis"][key] = value
    if alternate_layout:
        metadata["classoption"] = ["oneside"]
        metadata["title"] = "排版验证 & 百分比 %  \n下划线 _ 井号 #"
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
    log = run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project, logs / "render.log")
    for warning in ("unknown font family", "missing glyph", "unresolved reference", "citation not found"):
        require(warning not in log.lower(), f"Typst rendering diagnostic: {warning}")
    for path, digest in source_hashes.items():
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"Rendering rewrote source: {path}")
    result = inspect_pdf(case, paper, metadata, work_dir / "artifacts", omit_appendices=alternate_layout,
                         long_frontmatter=long_frontmatter)
    if reference := os.environ.get("ZUFE_TYPST_REFERENCE"):
        compare_upstream(paper, extension, Path(reference), logs)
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
    provide_local_fonts(next((starter / "_extensions").rglob("_extension.yml")).parent)
    run(["quarto", "render", "index.qmd", "--to", FORMAT], starter, logs / "starter-render.log")
    require((starter / "_output" / "index.pdf").is_file(), "Installed starter did not render")
    require(not (starter / "index.typ").exists(), "Installed starter left a generated Typst file")
    with pdfium.PdfDocument(starter / "_output/index.pdf") as document:
        pages = []
        for page in document:
            with closing(page), closing(page.get_textpage()) as text:
                pages.append(text.get_text_range())
    headings = []
    for pattern in (r"1\s*引\s+言", r"结\s+论", "参考文献", r"致\s+谢"):
        matches = [i for i, page in enumerate(pages) if re.search(rf"(?m)^{pattern}\s*$", page)]
        require(len(matches) == 1, f"Missing, misnumbered or duplicated starter heading: {pattern}")
        headings.append(matches[0])
    require(headings == sorted(set(headings)), "Starter section order or page breaks changed")
    require("本工程展示了模块化写作" in normalize(pages[headings[1]]), "Starter conclusion is missing")
    print("PASS install / update / remove / starter", flush=True)


def font_integration_checks(source: str, work_dir: Path) -> None:
    """Render two entries while Typst can see only the namespaced extension's font directory."""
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
        ("simsun", "SimSun", r"\songti", "宋体样本"),
        ("simhei", "SimHei", r"\heiti", "黑体样本"),
        ("simkai", "KaiTi", r"\kaishu", "楷体样本"),
        ("simfang", "FangSong", r"\fangsong", "仿宋样本"),
        ("simli", "LiSu", r"\lishu", "隶书样本"),
        ("times", "TimesNewRomanPSMT", "", "Times regular ABC abc"),
        ("timesbd", "TimesNewRomanPS-BoldMT", "**", "Times bold ABC abc"),
        ("timesi", "TimesNewRomanPS-ItalicMT", "*", "Times italic ABC abc"),
        ("timesbi", "TimesNewRomanPS-BoldItalicMT", "***", "Times bold italic ABC abc"),
    )
    locations = [Path(name) for name in os.environ.get("TYPST_FONT_PATHS", "").split(os.pathsep) if name]
    locations.append(REPOSITORY / "_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts")
    available = {}
    for location in locations:
        for font in location.glob("*"):
            if font.suffix.lower() in {".ttf", ".ttc", ".otf"}:
                available.setdefault(font.stem.lower(), font)
    required = [item[0] for item in samples] + ["lmmono9-regular", "lmmono12-regular", "lmsans10-regular", "latinmodern-math"]
    for stem in required:
        require(stem in available, f"Provide {stem} in the extension fonts directory or TYPST_FONT_PATHS")
        shutil.copy2(available[stem], font_dir / available[stem].name.lower())
    local_only = {"TYPST_FONT_PATHS": None, "TYPST_IGNORE_SYSTEM_FONTS": "true"}
    sample_body = "\n\n".join(("```{=latex}\n{" + style + " " + text + "}\n```" if style.startswith("\\")
                                else style + text + style) for _, _, style, text in samples)
    sample_body += "\n\n`InlineSample` and $x + y = z$.\n\n```python\nprint('CodeSample')\n```"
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
                         + "---\n\n# 独立字体验证\n\n" + sample_body + "\n", encoding="utf-8")
        original = paper.read_bytes()
        run(["quarto", "render", entry, "--to", FORMAT], project, logs / f"{paper.stem}.log", env=local_only)
        require(paper.read_bytes() == original, f"Rendering rewrote {entry}")
        pdf = paper.with_suffix(".pdf")
        roles = [FontExpectation(filename, text, face) for filename, face, _, text in samples]
        roles.extend([
            FontExpectation("inline-code", "InlineSample", "LMMono12-Regular", size_bp=12),
            FontExpectation("fenced-code", "CodeSample", "LMMono9-Regular", size_bp=9),
        ])
        results[entry] = inspect_font_roles(pdf, roles)
        shutil.copy2(pdf, artifacts / f"font-integration-{paper.stem}.pdf")
        fonts = embedded_font_names(PdfReader(pdf))
        require(any("LatinModernMath" in name for name in fonts), f"Missing Latin Modern Math in {entry}")
    for path in font_dir.glob("simhei.*"):
        path.unlink()
    output = run(["quarto", "render", entries[0], "--to", FORMAT],
                 project, logs / "missing-font.log", env=local_only, expect_failure=True)
    require("[ZUFE-FONTS]" in output and "simhei" in output.lower(), "Missing-font error must name the required family")
    (artifacts / "font-integration.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print("PASS installed owner paths / local fonts / renamed entries / math and mono / missing font", flush=True)


def native_layout_checks(source: str, work_dir: Path, *, document_figure_position: str | None = None) -> None:
    """Measure installed-format heading, float and image behavior in the PDF."""
    case_name = "native-layout" if document_figure_position is None else f"native-layout-figure-{document_figure_position}"
    project = work_dir / case_name / "project with spaces"
    logs = work_dir / case_name / "logs"
    artifacts = work_dir / "artifacts"
    provide_local_fonts(install(source, project, logs))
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
    for suffix in (".qmd", ".pdf", ".typ"):
        shutil.copy2(paper.with_suffix(suffix), artifacts / f"{case_name}{suffix}")
    shutil.copy2(logs / "render.log", artifacts / f"{case_name}.log")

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
    width_limit, height_limit = 160 * 72 / 25.4, 237 * 72 / 25.4 - 6 * 22.032
    checks = {}
    # Count the actual table rules between the first caption and the next paragraph.
    first_page, _, top, _ = positions["TABLECAPTION"]
    bottom = positions["BEFOREOVERRIDE"][2]
    with pdfium.PdfDocument(paper.with_suffix(".pdf")) as document, closing(document[first_page - 1]) as page:
        lines = [obj.get_bounds() for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_PATH])]
        rules = [(right - left, upper - lower) for left, lower, right, upper in lines
                 if bottom < (lower + upper) / 2 < top]
        checks["table-three-horizontal-rules"] = sum(w > 100 and h < 3 for w, h in rules) == 3
        checks["table-no-vertical-grid"] = not any(w < 3 and h > 10 for w, h in rules)
    for before, caption in (("BEFORETABLE", "TABLECAPTION"), ("BEFOREOVERRIDE", "OVERRIDECAPTION")):
        expected = 35.37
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
              "figure_options": figure_positions, "positions_page_x_baseline_height_bp": positions,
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
    provide_local_fonts(install(source, project, logs))
    metadata = case_metadata(RenderCase("code-styles", "bachelor", report_style=1, toc=False))
    metadata.pop("bibliography")
    body = (REPOSITORY / "tests/fixtures/code-styles.qmd").read_text(encoding="utf-8")
    body = body.replace("<!-- LONG_CODE -->", "\n".join(
        f"print('CODELINE{index:03d}')" for index in range(1, 81)))
    styles = {"python": "Python", "java": "Java", "cpp": "C++", "c++": "C++"}
    fences = re.compile(r"^```(python|java|cpp|c\+\+)\n(.*?)\n```$", re.MULTILINE | re.DOTALL | re.IGNORECASE)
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
        for suffix in (".qmd", ".pdf", ".typ"):
            shutil.copy2(paper.with_suffix(suffix), artifacts / f"{name}{suffix}")
        shutil.copy2(logs / f"{name}.log", artifacts / f"{name}.log")

    checks = {"long-lines-fit": True}
    unchanged_markers = ("UNMARKEDCODE", "UNKNOWNCODE", "IDENTIFIEDCODE", "CAPTIONEDCODE",
                         "TERMINATORCODE", "COMPUTECODE", "COMPUTEOUTPUT")
    colors = {}
    page_texts = []
    page_pixels = []
    with pdfium.PdfDocument(artifacts / "code-styles.pdf") as document, \
            pdfium.PdfDocument(artifacts / "code-styles-native.pdf") as reference:
        checks["native-page-count"] = len(document) == len(reference)
        for page_number, page in enumerate(document):
            text_page = page.get_textpage()
            page_texts.append(normalize(text_page.get_text_range()))
            if any(marker in page_texts[-1] for marker in ("PYTHONMARK", "JAVAMARK", "CPPMARK", "CODELINE")):
                for i in range(text_page.count_chars()):
                    char = chr(pdfium.raw.FPDFText_GetUnicode(text_page, i))
                    if char.isspace() or char == "\0":
                        continue
                    red, green, blue, alpha = (c_uint() for _ in range(4))
                    if pdfium.raw.FPDFText_GetFillColor(text_page, i, red, green, blue, alpha):
                        colors.setdefault((red.value, green.value, blue.value), []).append(char)
                    if text_page.get_charbox(i)[2] > page.get_width() - 2.5 * 72 / 2.54 + 1:
                        checks["long-lines-fit"] = False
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
    # Verify the listings palette in the final PDF, independent of the conversion path.
    # PDFium converts the original listings CMYK magenta (0, 1, 0, 0) to RGB (237, 2, 140).
    for name, rgb, markers in (("keyword", (0, 0, 255), ("def", "public", "int")),
                               ("builtin", (0, 128, 128), ("len",)),
                               ("comment", (255, 0, 0), ("PYTHONMARK", "JAVAMARK", "CPPMARK")),
                               ("string", (237, 2, 140), ("Java", "LONGSTART", "LONGEND"))):
        matching = "".join(colors.get(rgb, []))
        checks[f"color-{name}"] = all(marker in matching for marker in markers)
    checks["code-shown-literally"] = any("ZUFE-UNSAFE-EXECUTION" in text for text in page_texts)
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
        summary["typst"] = run(["quarto", "typst", "--version"], REPOSITORY, work_dir / "typst-version.log").strip()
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
