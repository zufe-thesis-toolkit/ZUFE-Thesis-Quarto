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
import importlib.util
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
import unittest
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from ctypes import c_double, c_int, create_string_buffer
from dataclasses import asdict, dataclass
from pathlib import Path

import pypdfium2 as pdfium
import yaml
from pypdf import PdfReader

REPOSITORY = Path(__file__).resolve().parents[1]
FORMAT = "zufe-thesis-pdf"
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
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=10, check=False)
        finally:
            if process.poll() is None:
                process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
            # 父进程退出不代表 XeTeX/Biber 等后代也退出；仍需清理整个进程组。
            time.sleep(0.2)
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=10)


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
        start_new_session=os.name != "nt",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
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
    """Package the thesis starter and extension, without development or private files."""
    archive = destination / "zufe-thesis.zip"
    starter_files = {".gitignore", ".quartoignore", "LICENSE", "_quarto.yml", "index.qmd", "references.bib"}
    starter_directories = {"_extensions", "article", "assets"}
    # 容器挂载的 worktree 可能没有可用 Git 元数据；只扫描明确的发行输入目录。
    source_list = set(starter_files)
    for directory in starter_directories:
        source_list.update(path.relative_to(repository).as_posix()
                           for path in (repository / directory).rglob("*") if path.is_file())
    cache_names = {".git", ".work", ".quarto", ".venv", "__pycache__", "_output", "output"}
    font_suffixes = {".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2", ".dfont", ".pfa", ".pfb"}
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
        for relative_name in sorted(set(source_list)):
            if not relative_name:
                continue
            source = repository / relative_name
            relative = Path(relative_name)
            # 发行包按用途收录，新增开发目录不会因此自动进入作者项目。
            if relative_name not in starter_files and relative.parts[0] not in starter_directories:
                continue
            private_directory = "fonts" in relative.parts and "zufe-quarto-assets" in relative.parts
            font_placeholder = (
                relative.parts[0] == "_extensions"
                and relative.parts[-3:] == ("zufe-quarto-assets", "fonts", ".gitkeep")
                and source.is_file() and source.stat().st_size == 0
            )
            generated_resource = relative.parts[0] != "_extensions" and (
                "zufe-quarto-assets" in relative.parts or relative.name == "zufe-quarto.cls")
            # 防止误 git add -f 后绕过忽略规则；上一级目录的防误提交 guard 正常分发。
            hidden_input = any(part.startswith(".") for part in relative.parts)
            allowed_hidden = relative_name in starter_files or font_placeholder or (
                relative.parts[0] == "_extensions" and relative.name == ".gitignore")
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
        "date-format": "YYYY年M月",
        "bibliography": "references.bib",
        "format": {FORMAT: {"keep-tex": True, "latex-clean": False, "toc": case.toc}},
        "zufe-thesis": {
            "degree": case.degree, "report-style": case.report_style,
            "anonymous": case.anonymous, "provenance": True,
            "title-en": "Complete thesis rendering verification",
            "abstract-title": "摘要独立标题验证",
            "subtitle-enabled": True, "subtitle": "副标题SUBTITLEMARK",
            "subtitle-en": "English SUBTITLEMARK",
            "department": "DeptIdentityX", "major": "MajorIdentityX",
            "student-id": "StudentIdentityX", "supervisor": "MentorIdentityX",
            "class": "ClassIdentityX", "date-cn": "20xx年6月", "date-en": "October 2026",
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
                        for index, char in characters[match.start():match.end()]:
                            if not char.isalpha():
                                continue
                            flags = c_int()
                            size = pdfium.raw.FPDFText_GetFontInfo(text_page, index, None, 0, flags)
                            require(size > 0, f"Cannot read font for {item.role} on page {page_number}")
                            buffer = create_string_buffer(size)
                            pdfium.raw.FPDFText_GetFontInfo(text_page, index, buffer, size, flags)
                            name = buffer.value.decode("utf-8", errors="replace")
                            faces.add(re.sub(r"^[A-Z]{6}\+", "", name).removesuffix("-Identity-H"))
                        found[item.role].append({"page": page_number, "fonts": sorted(faces)})
                        require(faces == {item.face},
                                f"Wrong {item.role} font on page {page_number}: expected {item.face}, got {sorted(faces)}")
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


def inspect_pdf(case: RenderCase, paper: Path, metadata: dict, artifacts: Path, *, omit_appendices: bool = False) -> dict:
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
    text = normalize("\n".join(pages))
    pdf_metadata = normalize(json.dumps(dict(reader.metadata or {}), ensure_ascii=False))
    tex = paper.with_suffix(".tex").read_text(encoding="utf-8")
    aux = paper.with_suffix(".aux").read_text(encoding="utf-8")
    final_log = paper.with_suffix(".log").read_text(encoding="utf-8", errors="replace")
    require(len(pages) >= 6, "The complete fixture unexpectedly lost major sections")
    conclusion_pages = [i for i, page in enumerate(pages) if "CONCLUSIONMARK" in normalize(page)]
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
    body_size = re.search(r"ZUFE-BODY-FONTSIZE=([\d.]+)", final_log)
    require(body_size is not None and abs(float(body_size.group(1)) - 12.045) < 0.001,
            "Body must use 小四 (12 bp / 12.045 TeX pt), regardless of optional frontmatter")
    body_indent = re.search(r"ZUFE-BODY-PARINDENT=([\d.]+)pt", final_log)
    require(body_indent is not None and abs(float(body_indent.group(1)) - 24.09) < 0.01,
            "Body first-line indent must remain two Chinese characters after graduate title pages")
    require((r"\tableofcontents" in tex) == case.toc, "Table of contents option was ignored")
    citation = re.search(r"本章验证引用(.+?)、中文生僻字", text)
    require(citation is not None and "[" in citation.group(1) and "]" in citation.group(1),
            "Body citations lost the upstream bracket style")
    require("UNUSEDREFERENCEIDENTITY" not in text, "Uncited bibliography entry was unexpectedly printed")
    require("??" not in text, "PDF contains an unresolved reference")
    require("InvalidDate" not in text, "Quarto emitted an invalid completion date")
    expected_date = metadata["zufe-thesis"].get("date-cn", "2026年10月")
    require(normalize(expected_date) in text, f"Completion date lost literal wording: {expected_date}")
    if case.include_abstracts:
        for token in ("摘要独立标题验证", "Completethesisrenderingverification", "排版", "reproducibility"):
            require(token in text, f"Missing configured abstract metadata: {token}")
        require(text.count("这是用于验证完整排版链的中文摘要") == 1, "Chinese abstract was duplicated")
        cn_page = next(i for i, page in enumerate(pages) if "这是用于验证完整排版链的中文摘要" in normalize(page))
        en_page = next(i for i, page in enumerate(pages) if "Thisabstractchecks" in normalize(page))
        body_page = next(i for i, page in enumerate(pages) if "本章验证引用" in normalize(page))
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
    if metadata["zufe-thesis"]["subtitle-enabled"]:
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
            require(marker in normalize(pages[target_page]),
                    f"{target} jumps to a different appendix or body table")
            links = [annotation.get_object().get("/A", {}).get("/D")
                     for annotation in reader.pages[target_page].get("/Annots", [])]
            require(target in links, f"Appendix {letter} reference does not link to its own table")
        for token in ("附录A补充材料", "附录B复现说明", "图A1", "表A1", "式A1", "图B1", "表B1", "式B1"):
            require(token in text, f"Appendix heading or rendered cross-reference is wrong: {token}")
        require("附录A附录" not in text and "附录B附录" not in text,
                "Legacy appendix title prefix was duplicated")
    for first, last in (("LONGTABLEFIRST", "LONGTABLELAST"), ("ALGORITHMFIRST", "ALGORITHMLAST")):
        first_pages = [index for index, page in enumerate(pages) if first in normalize(page)]
        last_pages = [index for index, page in enumerate(pages) if last in normalize(page)]
        require(bool(first_pages) and bool(last_pages) and first_pages[0] < last_pages[-1],
                f"Expected {first} through {last} to survive across page boundaries")
    for label, number in (("fig-first", "1.1"), ("tbl-first", "1.1"), ("eq-first", "1.1"),
                          ("fig-second", "2.1"), ("tbl-second", "2.1"), ("eq-second", "2.1")):
        assert_aux_number(aux, label, number)
    require(paper.with_suffix(".bbl").is_file(), "Biber did not produce a bibliography")
    for pattern in (r"Missing character:", r"Citation .+ undefined", r"Reference .+ undefined",
                    r"There were undefined (?:references|citations)"):
        require(re.search(pattern, final_log) is None, f"Unresolved final LaTeX diagnostic: {pattern}")
    fonts = embedded_font_names(reader)
    require(len(fonts) >= 3, "Expected embedded Chinese and Latin fonts")
    require(r"\def\zufeLockedFonts" in tex, "Missing exact-family font bindings")
    require(not any(name in font for font in fonts for name in ("Fandol", "STXihei", "STSongti", "STKaiti")),
            "PDF silently substituted a different Chinese font family")
    require(any("SimSun" in font for font in fonts) and any("SimHei" in font for font in fonts),
            "Expected SimSun body and SimHei headings")
    title_anchor = re.search(r"[\u3400-\u9fff]+", metadata["title"])
    require(title_anchor is not None, "Font regression fixture must have a Chinese title")
    expected_roles = [
        FontExpectation("cover-title", title_anchor.group(), "SimHei" if case.degree == "bachelor" else "KaiTi", page_number=1),
        FontExpectation("chapter-heading", "引言", "SimHei", "本章验证引用"),
        FontExpectation("body", "本章验证引用", "SimSun"),
    ]
    if case.degree != "bachelor":
        expected_roles.extend([
            FontExpectation("declaration-heading", "研究生学位论文原创性声明", "SimHei"),
            FontExpectation("authorization-heading", "研究生学位论文使用授权书", "SimHei"),
        ])
    elif case.report_style == 0:
        expected_roles.append(FontExpectation("declaration-heading", "声明及论文使用的授权", "SimHei"))
    if case.include_abstracts:
        expected_roles.extend([
            FontExpectation("abstract-heading", "摘要独立标题验证", "SimHei"),
            FontExpectation("abstract-body", "这是用于验证完整排版链的中文摘要", "KaiTi"),
            FontExpectation("english-abstract", "This abstract checks", "TimesNewRomanPSMT"),
        ])
    font_roles = inspect_font_roles(pdf, expected_roles)
    font_selection = "folder-first-same-family"
    acknowledgement_expected = not case.anonymous and (case.degree != "bachelor" or case.report_style == 0)
    require(("ACKIDENTITYX" in text) == acknowledgement_expected, "Acknowledgement inclusion is incorrect")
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
            cover_text = normalize(pages[0])
            require("XXXXX" in cover_text, "Anonymous graduate cover lacks upstream school-code placeholder")
            require(cover_text.count("匿名") >= 4, "Anonymous graduate cover lacks personal-field placeholders")
    else:
        require((reader.metadata or {}).get("/Author") == metadata["author"],
                "Named PDF lost its author property")
        for identity in IDENTITIES[:4]:
            require(identity in text, f"Named PDF lost identity field: {identity}")
        if case.degree == "bachelor":
            for identity in IDENTITIES[4:6]:
                require(identity in text, f"Bachelor PDF lost identity field: {identity}")
        if metadata["zufe-thesis"]["provenance"]:
            require("zufe" in pdf_metadata.lower(), "Named PDF is missing enabled template provenance")
        else:
            require("zufe" not in pdf_metadata.lower(), "Disabled provenance still exposes template signature")
    if case.degree == "bachelor":
        expected = "本科生毕业论文" if case.report_style == 0 else f"专业实践{case.report_style}"
        require(expected in text, f"Wrong bachelor report label: {expected}")
        require(("声明及论文使用的授权" in text) == (case.report_style == 0),
                "Bachelor declaration inclusion differs from upstream")
    else:
        label = "MASTERTHESIS" if case.degree == "master" else "DOCTORALTHESIS"
        require(label in text, f"Wrong degree label: {label}")
        require("研究生学位论文原创性声明" in text and "研究生学位论文使用授权书" in text,
                "Graduate declaration/authorization pages are missing")
        # Identify dedicated title pages by their own content, allowing blank pages.
        page_texts = [normalize(page) for page in pages]
        degree_cn = "硕士" if case.degree == "master" else "博士"
        chinese_title_pages = [i for i, page in enumerate(page_texts)
                               if degree_cn + "学位论文" in page
                               and normalize(metadata["title"]) in page
                               and "学校代码" not in page]
        english_title_pages = [i for i, page in enumerate(page_texts)
                               if label in page
                               and normalize(metadata["zufe-thesis"]["title-en"]) in page
                               and normalize(metadata["zufe-thesis"]["date-en"]) in page]
        require(bool(chinese_title_pages) and bool(english_title_pages)
                and chinese_title_pages[0] < english_title_pages[0],
                "Graduate Chinese/English title pages are missing or out of order")
        font_roles.update(inspect_font_roles(pdf, [
            FontExpectation("chinese-titlepage", title_anchor.group(), "SimHei", page_number=chinese_title_pages[0] + 1),
        ]))
        require(normalize(expected_date) in page_texts[0], "Graduate cover overflowed: date left its first page")
        require(normalize(expected_date) in page_texts[chinese_title_pages[0]],
                "Chinese title page overflowed: date left the title page")
        if metadata["zufe-thesis"]["subtitle-enabled"]:
            for page_index in (0, chinese_title_pages[0], english_title_pages[0]):
                require("SUBTITLEMARK" in page_texts[page_index],
                        f"Graduate subtitle missing from page {page_index + 1}")
    if not metadata["zufe-thesis"]["subtitle-enabled"]:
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
            "font_selection": font_selection,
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
        metadata["zufe-thesis"]["title-en"] = "Complete thesis rendering verification  \nA longitudinal study of innovation and economic development"
    paper, source_hashes = prepare_fixture(project, metadata, omit_appendices=alternate_layout,
                                          include_abstracts=case.include_abstracts, long_abstract=long_frontmatter)
    run(["quarto", "inspect", "papers/paper.qmd"], project, logs / "inspect.log")
    run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project, logs / "render.log")
    for path, digest in source_hashes.items():
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"Rendering rewrote source: {path}")
    result = inspect_pdf(case, paper, metadata, work_dir / "artifacts", omit_appendices=alternate_layout)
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
    for development_path in ("scripts", "tests", "docs", "CONTRIBUTING.md", ".github", ".work"):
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


def font_snapshot_path(tex: str, project: Path) -> Path:
    """Recover the font input path after Pandoc's TeX escaping and line wrapping."""
    match = re.search(r"\\def\\zufeLockedFonts\{([^}]+)\}", tex)
    require(match is not None, "Missing font snapshot in generated TeX")
    argument = re.sub(r"\\([_$%#&])", r"\1", match[1].replace("\n", " "))
    snapshot = (project / argument).resolve()
    require(snapshot.is_relative_to((project / ".quarto/zufe-fonts").resolve()),
            "Font snapshot escaped the project cache")
    return snapshot


def font_integration_checks(source: str, work_dir: Path) -> None:
    """Check installed font snapshots across later and concurrent TeX compilations.

    The ZIP is installed by Quarto before recreating its GitHub-owner directory layout.
    No remote source, system-font fallback or maintainer font-path override is used
    by the two renders. Different role bindings expose shared-cache contamination.
    Quarto itself opens an exclusive project database, so its front ends run in order;
    the resulting XeLaTeX jobs then run together against their separate snapshots.
    """
    project = work_dir / "font-integration" / "project_with spaces 中文"
    logs = work_dir / "font-integration" / "logs"
    extension = install(source, project, logs)
    namespaced = project / "_extensions/SeraphinaGlacia/zufe-thesis"
    if extension != namespaced:
        namespaced.parent.mkdir(parents=True, exist_ok=True)
        extension.rename(namespaced)
    extension = namespaced
    output = run([sys.executable, str(extension / "font_lock.py"), "check",
                  "--report", ".quarto/bootstrap-fonts.json"], project, logs / "bootstrap-fonts.log")
    resolved = json.loads(output)
    font_dir = extension / "zufe-quarto-assets/fonts"
    font_dir.mkdir(exist_ok=True)
    for row in resolved["fonts"].values():
        source_font = Path(row["path"])
        shutil.copy2(source_font, font_dir / source_font.name)
    profile = json.loads((extension / "fonts.lock.json").read_text())
    jobs = []
    for name, marker, face in (("first", "并行正文甲", "SimSun"), ("second", "并行正文乙", "SimHei")):
        lock = json.loads(json.dumps(profile))
        if name == "second":
            lock["roles"]["songti"], lock["roles"]["heiti"] = lock["roles"]["heiti"], lock["roles"]["songti"]
        (project / f"{name}.lock.json").write_text(json.dumps(lock), encoding="utf-8")
        metadata = case_metadata(RenderCase(name, "bachelor", report_style=1, toc=False))
        metadata.pop("bibliography")
        metadata["zufe-thesis"]["font-lock"] = f"{name}.lock.json"
        paper = project / f"{name}.qmd"
        paper.write_text("---\n" + yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False)
                         + f"---\n\n# 独立缓存验证\n\n{marker}，两份文档必须各自保留指定字体。\n", encoding="utf-8")
        jobs.append((name, paper, marker, face, paper.read_bytes()))
    (project / "_quarto.yml").write_text("project:\n  type: default\n  render: [first.qmd, second.qmd]\n", encoding="utf-8")
    local_only = {"ZUFE_FONT_DIR": None, "ZUFE_FONT_LOCK": None, "ZUFE_FONT_REPORT": None,
                  "ZUFE_FONT_NO_SYSTEM": "1"}
    for name, paper, _, _, _ in jobs:
        run(["quarto", "render", paper.name, "--to", FORMAT], project, logs / f"{name}.log", env=local_only)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(run, ["xelatex", "-interaction=nonstopmode", "-halt-on-error",
                                         "-no-mktex=tfm", paper.with_suffix(".tex").name], project,
                                   logs / f"{name}-snapshot-recompile.log")
                   for name, paper, _, _, _ in jobs]
        for future in futures:
            future.result()
    artifacts = work_dir / "artifacts"
    artifacts.mkdir(exist_ok=True)
    results, snapshots = {}, set()
    for name, paper, marker, face, original in jobs:
        require(paper.read_bytes() == original, f"Concurrent rendering rewrote {paper.name}")
        pdf = paper.with_suffix(".pdf")
        roles = inspect_font_roles(pdf, [FontExpectation("body", marker, face)])
        tex = paper.with_suffix(".tex").read_text()
        snapshot = font_snapshot_path(tex, project)
        require(snapshot not in snapshots, "Concurrent documents share a mutable font snapshot")
        snapshots.add(snapshot)
        report = json.loads(snapshot.with_name("fonts.used.json").read_text())
        selected = report["fonts"][report["roles"]["songti"]]
        require(selected["postscript_name"] == face, "Snapshot report no longer describes its document")
        require(all(row["source"] == "fonts-directory" and Path(row["path"]).is_relative_to(font_dir)
                    for row in report["fonts"].values()), "Installed render depended on fonts outside its extension")
        shutil.copy2(pdf, artifacts / f"font-integration-{name}.pdf")
        results[name] = {"font_roles": roles, "snapshot": str(snapshot.relative_to(project)),
                         "font_report": str(snapshot.with_name("fonts.used.json").relative_to(project))}
    shapes = (REPOSITORY / "tests/fixtures/font-shapes.tex").read_text()
    expectations = [
        FontExpectation("mono-slanted", "Slanted ABC abc", "LMMonoSlant10-Regular"),
        FontExpectation("mono-small-caps", "Small caps ABC abc", "LMMonoCaps10-Regular"),
        FontExpectation("mono-small-caps-slanted", "Small caps slanted ABC abc", "LMMonoCaps10-Oblique"),
        FontExpectation("sans-slanted", "Sans slanted ABC abc", "LMSans12-Oblique"),
        FontExpectation("sans-small-caps", "Sans small caps ABC abc", "LMRomanCaps10-Regular"),
    ]
    for label, bindings in (("native", ""), ("locked", r"\input{" + resolved["tex"] + "}")):
        paper = project / f"font-shapes-{label}.tex"
        paper.write_text(shapes.replace("FONT_BINDINGS", bindings))
        run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "-no-mktex=tfm", paper.name],
            project, logs / f"font-shapes-{label}.log")
        pdf = paper.with_suffix(".pdf")
        results[f"shapes-{label}"] = inspect_font_roles(pdf, expectations)
        shutil.copy2(pdf, artifacts / pdf.name)
    (artifacts / "font-integration.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print("PASS installed owner paths / local fonts / concurrent TeX snapshots / native Latin shapes", flush=True)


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
    markers = ("LEVELFIVE", "BODYFIVE", "LEVELSIX", "BODYSIX") + tuple(
        prefix + part for prefix in figure_positions for part in ("BEFORE", "CAPTION", "AFTER"))
    positions: dict[str, tuple[int, float, float, float]] = {}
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
                    finally:
                        searcher.close()
            finally:
                text_page.close()
                page.close()
    require(set(positions) == set(markers), f"Missing native layout markers: {set(markers) - positions.keys()}")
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
    )
    for name, value in invalid_values:
        project = work_dir / f"invalid-{name}"
        logs = project / "logs"
        install(source, project, logs)
        metadata = case_metadata(CASES[0])
        metadata["zufe-thesis"][name] = value
        prepare_fixture(project, metadata)
        output = run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project,
                     logs / "expected-error.log", expect_failure=True)
        require(name in output, f"Invalid {name} did not produce an actionable field-specific error")
    project = work_dir / "invalid-missing-title"
    logs = project / "logs"
    install(source, project, logs)
    metadata = case_metadata(CASES[0])
    del metadata["title"]
    prepare_fixture(project, metadata)
    output = run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project,
                 logs / "expected-error.log", expect_failure=True)
    require("title" in output, "Missing title did not produce an actionable error")
    project = work_dir / "invalid-date"
    logs = project / "logs"
    install(source, project, logs)
    metadata = case_metadata(CASES[0])
    metadata["date"] = "not-a-date"
    del metadata["zufe-thesis"]["date-cn"]
    prepare_fixture(project, metadata)
    output = run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project,
                 logs / "expected-error.log", expect_failure=True)
    require("date" in output.lower(), "Invalid date did not produce an actionable error")
    project = work_dir / "duplicate-conclusion"
    logs = project / "logs"
    install(source, project, logs)
    paper, _ = prepare_fixture(project, case_metadata(CASES[0]))
    with paper.open("a", encoding="utf-8") as stream:
        stream.write("\n::: {.thesis-conclusion}\nDuplicate conclusion.\n:::\n")
    output = run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project,
                 logs / "expected-error.log", expect_failure=True)
    require("only one .thesis-conclusion block" in output, "Duplicate conclusions must produce a clear error")
    project = work_dir / "missing-font-lock"
    logs = project / "logs"
    extension = install(source, project, logs)
    require(not any(path.suffix.lower() in {".ttf", ".otf", ".ttc"}
                    for path in extension.rglob("*")), "Extension still distributes font files")
    metadata = case_metadata(CASES[0])
    metadata["format"][FORMAT]["latex-auto-install"] = False
    metadata["zufe-thesis"]["font-lock"] = "missing-fonts.lock.json"
    prepare_fixture(project, metadata)
    output = run(["quarto", "render", "papers/paper.qmd", "--to", FORMAT], project,
                 logs / "expected-error.log", expect_failure=True)
    require("missing-fonts.lock.json" in output, "Missing lock did not identify the missing resource")
    print("PASS invalid metadata / date / missing font lock", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="Test runner safety without TeX or private fonts")
    parser.add_argument("--package-only", action="store_true", help="Build zufe-thesis.zip without running checks")
    parser.add_argument("--case", action="append", choices=[case.name for case in CASES])
    parser.add_argument("--work-dir", type=Path, default=REPOSITORY / ".work" / "verification")
    parser.add_argument("--source", help="Install this Quarto archive or remote tag instead of packaging the checkout")
    parser.add_argument("--skip-matrix", action="store_true", help="Run only the extra and lifecycle checks")
    parser.add_argument("--skip-lifecycle", action="store_true")
    parser.add_argument("--skip-extra", action="store_true")
    parser.add_argument("--native-layout-only", action="store_true", help="Run only native heading, float and image regressions")
    parser.add_argument("--code-styles-only", action="store_true", help="Run only ordinary code and native listings regressions")
    parser.add_argument("--font-integration-only", action="store_true", help="Run installed owner paths and concurrent font renders")
    args = parser.parse_args()
    if args.package_only and (args.self_test or args.case or args.source or args.skip_matrix
                             or args.skip_lifecycle or args.skip_extra or args.native_layout_only
                             or args.code_styles_only or args.font_integration_only):
        parser.error("--package-only accepts only --work-dir")
    if args.self_test:
        spec = importlib.util.spec_from_file_location("verify_contracts", REPOSITORY / "tests/test-verify.py")
        contracts = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(contracts)
        suite = unittest.defaultTestLoader.loadTestsFromModule(contracts)
        require(suite.countTestCases() > 0, "Runner contract tests were not discovered")
        return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1
    # Installed fixtures receive private fonts explicitly; the archive never carries them.
    os.environ.setdefault("ZUFE_FONT_DIR", str(REPOSITORY / "_extensions/zufe-thesis/zufe-quarto-assets/fonts"))
    # 测试会切换到多个临时工程；环境路径保持调用者最初指定的含义。
    for variable in ("ZUFE_FONT_DIR", "ZUFE_FONT_LOCK"):
        if value := os.environ.get(variable):
            os.environ[variable] = str(Path(value).expanduser().resolve())
    focused = args.native_layout_only or args.code_styles_only or args.font_integration_only
    if focused and (args.case or args.skip_matrix or args.skip_lifecycle or args.skip_extra
                    or sum((args.native_layout_only, args.code_styles_only, args.font_integration_only)) > 1):
        parser.error("A focused regression flag cannot be combined with case, skip or other focused options")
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
    selected = [] if args.skip_matrix or focused else [case for case in CASES if args.case is None or case.name in args.case]
    summary = {"platform": platform.platform(), "python": platform.python_version(), "source": args.source or Path(source).name,
               "tex_bundle": os.environ.get("ZUFE_TEX_BUNDLE", "system TeX installation"),
               "cases": [], "status": "running"}
    summary_path = work_dir / "artifacts" / "summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    if inventory_path := os.environ.get("ZUFE_TEX_PACKAGE_INVENTORY"):
        shutil.copy2(inventory_path, summary_path.parent / "tex-packages.txt")
    try:
        summary["quarto"] = run(["quarto", "--version"], REPOSITORY, work_dir / "quarto-version.log").strip()
        for case in selected:
            summary["cases"].append(render_case(case, source, work_dir))
        if not args.skip_extra and not args.code_styles_only and not args.font_integration_only:
            for figure_position in (None, "b"):
                native_layout_checks(source, work_dir, document_figure_position=figure_position)
        if not args.skip_extra and not args.native_layout_only and not args.font_integration_only:
            code_style_checks(source, work_dir)
        if args.font_integration_only or (not args.skip_extra and not focused):
            font_integration_checks(source, work_dir)
        if not args.skip_extra and not focused:
            extra = RenderCase("bachelor-no-provenance-or-subtitle", "bachelor")
            summary["cases"].append(render_case(extra, source, work_dir,
                options={"provenance": False, "subtitle-enabled": False, "date-cn": None,
                         "keywords-cn": "排版；交叉引用；复现", "keywords-en": "typesetting; reproducibility"},
                alternate_layout=True))
            for toc in (True, False):
                no_abstract = RenderCase(f"bachelor-no-abstract{'-no-toc' if not toc else ''}", "bachelor",
                                         include_abstracts=False, toc=toc)
                summary["cases"].append(render_case(no_abstract, source, work_dir))
            for subtitle in (True, False):
                graduate = RenderCase(f"master-long-{'subtitle' if subtitle else 'no-subtitle'}", "master")
                summary["cases"].append(render_case(graduate, source, work_dir,
                    options={"subtitle-enabled": subtitle}, long_frontmatter=True))
            negative_checks(source, work_dir)
        if not args.skip_lifecycle and not focused:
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
