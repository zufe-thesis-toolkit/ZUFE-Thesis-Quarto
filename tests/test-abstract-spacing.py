#!/usr/bin/env python3
"""Measure abstract and keyword label spacing in actual Quarto PDFs."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from verify import char_origin, require, run


def label_gaps(pdf: Path, chinese: str) -> dict[str, float]:
    """Measure colon-to-first-letter advances in PDF points, skipping synthetic spaces."""
    expected = {"摘要：": chinese, "关键词：": chinese, "Abstract:": "EnglishText", "Keywords:": "EnglishKey"}
    gaps = {}
    with pdfium.PdfDocument(pdf) as document:
        for page in document:
            with closing(page), closing(page.get_textpage()) as text:
                chars = [(i, chr(pdfium.raw.FPDFText_GetUnicode(text, i))) for i in range(text.count_chars())]
                visible = [(i, ch) for i, ch in chars if not ch.isspace() and ch != "\0"]
                content = "".join(ch for _, ch in visible)
                for label, value in expected.items():
                    start = content.find(label + value)
                    if start < 0:
                        continue
                    first = start + len(label)
                    left, y = char_origin(text, visible[first - 1][0])
                    right, baseline = char_origin(text, visible[first][0])
                    require(abs(y - baseline) < 0.2, f"Label and content not aligned: {label}")
                    gaps[label] = round(right - left, 3)
    require(gaps.keys() == expected.keys(), f"Missing abstract labels: {expected.keys() - gaps.keys()}")
    return gaps


def check_spacing(report_dir: Path) -> dict:
    report_dir.mkdir(parents=True, exist_ok=True)
    measurements = {}
    with tempfile.TemporaryDirectory(prefix="zufe-abstract-spacing-") as temporary:
        project = Path(temporary)
        extension = Path("_extensions/zufe-thesis")
        ignore = shutil.ignore_patterns("fonts") if Path("/opt/zufe/runtime.json").is_file() else None
        shutil.copytree(ROOT / extension, project / extension, ignore=ignore)
        (project / "_quarto.yml").write_text("project:\n  type: default\n")
        for start, chinese in (("latin", "Research"), ("cjk", "效率测度")):
            for variant, space in (("tight", ""), ("leading", "   ")):
                case = f"{start}-{variant}"
                source = f"""---
title: 摘要间距
author: 示例作者
format:
  zufe-thesis-pdf:
    toc: false
zufe-thesis:
  title-en: Abstract spacing
  review-form: none
  keywords-cn: ["{space}{chinese}"]
  keywords-en: ["{space}EnglishKey"]
---

::: {{.abstract-cn}}
{space}{chinese}
:::

::: {{.abstract-en}}
{space}EnglishText
:::

# 正文

正文内容。
"""
                (project / "spacing.qmd").write_text(source, encoding="utf-8")
                run(["quarto", "render", "spacing.qmd", "--to", "zufe-thesis-pdf"], project,
                    report_dir / f"{case}.log")
                pdf = report_dir / f"{case}.pdf"
                shutil.copy2(project / "spacing.pdf", pdf)
                measurements[case] = label_gaps(pdf, chinese)
    # At 12 pt the Chinese colon advances one em. The English bold colon
    # advances one third em, followed by a single 4 pt word space.
    valid = all(abs(gap - (12 if label.endswith("：") else 8)) < .1
                for case in measurements.values() for label, gap in case.items())
    report = {"status": "passed" if valid else "failed", "colon_advance_bp": measurements}
    (report_dir / "spacing.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / ".work" / "abstract-spacing")
    report = check_spacing(parser.parse_args().work_dir.resolve())
    print(json.dumps(report, indent=2, ensure_ascii=False))
    raise SystemExit(0 if report["status"] == "passed" else 1)
