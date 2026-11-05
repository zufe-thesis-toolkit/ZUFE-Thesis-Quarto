#!/usr/bin/env python3
"""Measure all four abstract label gaps with the actual template and XeLaTeX.

Run after the extension's TeX dependencies are installed. The PDF contains each
template fragment followed by its reference line for optional visual inspection.
Only a disposable directory is compiled; --work-dir retains the report files.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "_extensions" / "zufe-thesis"
LABELS = (
    ("abstract-cn", "摘要：", "abstractCN", True),
    ("keywords-cn", "关键词：", "keywordsCN", True),
    ("abstract-en", "Abstract:", "abstractEN", False),
    ("keywords-en", "Key words:", "keywordsEN", False),
)


def label_fragment(template: str, label: str, macro: str) -> str:
    """Extract exactly one label and its following content macro, including glue."""
    lines = template.splitlines()
    starts = [index for index, line in enumerate(lines)
              if line.startswith(r"\textbf{") and label in line]
    if len(starts) != 1:
        raise AssertionError(f"Expected exactly one {label!r} label, found {len(starts)}")
    start = starts[0]
    for end in range(start, len(lines)):
        if re.search(r"\\" + macro + r"\b", lines[end]):
            return "\n".join(lines[start:end + 1])
        if end > start and lines[end].startswith(r"\textbf{"):
            break
    raise AssertionError(f"Missing content macro {macro} immediately after {label!r}")


def measurement_source(template: str) -> tuple[str, list[str]]:
    """Build reference comparisons without assuming a platform-specific font width."""
    document = [
        r"\documentclass[bachelor,noprovenance]{zufe-quarto}",
        r"\newcommand{\reportStyle}{0}",
        r"\begin{document}",
        r"\pagestyle{empty}",
        r"\setstretch{1}",
        r"\newdimen\spacingDifference",
    ]
    case_names = []
    for name, label, macro, chinese in LABELS:
        fragment = label_fragment(template, label, macro)
        # 中文开头可被 xeCJK 的空白处理掩盖，必须另测拉丁字符开头。
        contents = [("latin", r"R\&D efficiency")]
        if chinese:
            contents.append(("cjk", "效率测度与研究"))
        label_font = r"\xihei\xiaosi" if name != "keywords-en" else r"\xiaosi"
        for start, content in contents:
            for whitespace in (False, True):
                case_name = f"{name}-{start}-{'leading' if whitespace else 'tight'}"
                case_names.append(case_name)
                macro_body = (" \n " if whitespace else "") + content
                reference = rf"\textbf{{{label_font}{{{label}}}}}"
                reference += (rf"{{\mystkaiti{{{content}}}}}" if chinese
                              else rf"\space {content}")
                document.extend([
                    rf"\long\def\{macro}{{{macro_body}}}",
                    rf"\setbox0=\hbox{{{fragment}}}",
                    rf"\setbox2=\hbox{{{reference}}}",
                    r"\spacingDifference=\wd0\advance\spacingDifference by -\wd2",
                    rf"\typeout{{ZUFE-SPACING:{case_name}:\the\spacingDifference}}",
                    rf"\noindent{{\ttfamily\footnotesize {case_name}}}\par",
                    r"\noindent\copy0\par\noindent\copy2\par\medskip",
                ])
    document.append(r"\end{document}")
    return "\n".join(document) + "\n", case_names


def check_spacing(template: Path, report_dir: Path) -> dict:
    """Compile comparisons, retain PDF/logs, and report excess glue in TeX points.

    Args:
        template: The actual abstract page source under test.
        report_dir: Destination for the source, PDF, log and JSON measurements.

    Returns:
        Measurements and a passed/failed status. Absolute deltas below 0.01 pt
        allow only TeX dimension rounding, not an extra word space.

    Raises:
        AssertionError: A label is missing or the XeLaTeX compilation fails.
        subprocess.TimeoutExpired: Compilation exceeds two minutes.
    """
    font_directory = Path(os.environ.get("ZUFE_FONT_DIR", EXTENSION / "zufe-quarto-assets/fonts")).resolve()
    source, cases = measurement_source(template.read_text(encoding="utf-8"))
    report_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="zufe-abstract-spacing-") as temporary:
        project = Path(temporary)
        shutil.copy2(EXTENSION / "zufe-quarto.cls", project)
        shutil.copytree(EXTENSION / "zufe-quarto-assets", project / "zufe-quarto-assets")
        prepared = subprocess.run(
            [sys.executable, str(EXTENSION / "font_lock.py"), "prepare", "--font-dir",
             str(font_directory)],
            cwd=project, capture_output=True, text=True, check=True,
        )
        bindings = json.loads(prepared.stdout)["tex"]
        source = (r"\PassOptionsToClass{fontset=none}{ctexbook}" + "\n"
                  + r"\def\zufeLockedFonts{" + bindings + "}\n" + source)
        (project / "spacing.tex").write_text(source, encoding="utf-8")
        result = subprocess.run(
            ["xelatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "spacing.tex"],
            cwd=project, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=120,
        )
        (report_dir / "compile.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        for suffix in ("tex", "log", "pdf"):
            artifact = project / f"spacing.{suffix}"
            if artifact.exists():
                shutil.copy2(artifact, report_dir)
        if result.returncode:
            raise AssertionError(f"XeLaTeX failed; see {report_dir / 'compile.log'}")
        matches = re.findall(r"ZUFE-SPACING:([\w-]+):(-?[\d.]+)pt", result.stdout)
        if len(matches) != len(cases) or {name for name, _ in matches} != set(cases):
            raise AssertionError("XeLaTeX did not report every abstract spacing case")
        measurements = {name: float(delta) for name, delta in matches}
        report = {
            "status": "passed" if all(abs(delta) < 0.01 for delta in measurements.values()) else "failed",
            "excess_glue_tex_pt": measurements,
        }
        (report_dir / "spacing.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / ".work" / "abstract-spacing")
    args = parser.parse_args()
    report = check_spacing(EXTENSION / "zufe-quarto-assets" / "misc" / "abstract.tex",
                           args.work_dir.resolve())
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
