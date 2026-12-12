"""Render five seeded long papers in PDF and DOCX without using the student's manuscript."""

from __future__ import annotations

import argparse
import random
import re
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PROFILES = [("bachelor", 0, False), ("bachelor", 1, True), ("bachelor", 2, False),
            ("master", 0, True), ("doctor", 0, False)]
CHAPTERS = 10
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MARK = re.compile(r"TEST[A-Z]\d+Z")


def manuscript(seed: int, degree: str, style: int, anonymous: bool) -> tuple[str, list[str]]:
    rng = random.Random(seed)
    header = f"""---
title: 数据核验与 R&D 50% 方法
author: PrivateAuthor
date: "2024-02-29"
bibliography: paper.bib
zufe-thesis:
  degree: {degree}
  report-style: {style}
  anonymous: {str(anonymous).lower()}
  review-form: append
  supervisor: PrivateMentor
---
"""
    parts = ["::: {.abstract-cn}\nTESTA1Z 中文摘要。\n:::",
             "::: {.abstract-en}\nTESTA2Z English abstract.\n:::",
             "::: {.thesis-conclusion}\nTESTC1Z 结论。\n:::",
             "::: {.acknowledgements}\nPrivateThanks\n:::",
             '::: {.thesis-appendix title="数据 R&D 20%"}\nTESTX1Z 附录。\n:::']
    notes = []
    for n in range(1, CHAPTERS + 1):
        blocks = [f"![图示 TESTG{n}Z](workflow.pdf){{#fig-ch{n} width=55%}}",
                  f"$$\nx_{n} = 2\n$$ {{#eq-ch{n}}}",
                  f"> TESTQ{n}Z 引述。\n>\n> > 二次引述。",
                  f"1. 抽样。\n2. TESTL{n}Z 复核。\n\n    - 再次复核。",
                  f'~~~python\nprint("TESTK{n}Z", 2 < 3)\n~~~']
        rows = "\n".join(f"| TESTT{n}{i:02d}Z | {i}% |" for i in range(15))
        blocks.append(f"| 地区 | 比例 |\n|---|---:|\n{rows}\n\n: 样本 TESTB{n}Z {{#tbl-ch{n}}}")
        for i in range(12):
            key = f"{n}{i:02d}"
            gap = rng.choice(["\u00a0", "　", "\n", "  \n", "<!-- 批注 -->", " **重点** "])
            text = "多轮回收调查问卷后，按地区整理数据，复核抽样误差。" * rng.randint(4, 10)
            paragraph = f"TESTP{key}Z {text}{gap}增幅为 20%。"
            if i % 3 == 0:
                paragraph += f"[^note-{key}]"
                notes.append(f"[^note-{key}]: TESTF{key}Z 资料来自**个人访谈**。")
            blocks.append(paragraph)
        rng.shuffle(blocks)
        blocks.insert(6, f"## 核验结果 {n}")
        parts.append(f"# 调研 {n}\n\n参见 @fig-ch{n}、@tbl-ch1、@eq-ch{CHAPTERS}。\n\n"
                     + "相关文献 [@source]。\n\n" + "\n\n".join(blocks))
    rng.shuffle(parts)
    source = "\n\n".join([header, *parts, *notes]) + "\n"
    # 章节打乱后，图跟随当前章，表和公式始终指向原第一个、最后一个对象。
    order = re.findall(r"^# 调研 (\d+)$", source, re.M)
    table, equation = order.index("1") + 1, order.index(str(CHAPTERS)) + 1
    refs = [f"参见图{i}.1、表{table}.1、式{equation}.1。" for i in range(1, CHAPTERS + 1)]
    return source, refs


def word_text(path: Path) -> str:
    with zipfile.ZipFile(path) as package:
        doc, notes = (ET.fromstring(package.read(f"word/{part}.xml")) for part in ("document", "footnotes"))
    targets = Counter(node.get(W + "name") for node in doc.iter(W + "bookmarkStart"))
    fields = [field.get(W + "instr", "").split() for field in doc.iter(W + "fldSimple")]
    refs = [words[1] for words in fields if words[:1] == ["REF"]]
    if len(refs) != CHAPTERS * 3 or any(targets[name] != 1 for name in refs):
        raise AssertionError("Missing or ambiguous native Word references")
    if len(list(doc.iter(W + "footnoteReference"))) != CHAPTERS * 4:
        raise AssertionError("Missing native Word footnotes")
    return "".join(node.text or "" for part in (doc, notes) for node in part.iter(W + "t"))


def check(project: Path, seed: int, degree: str, style: int, anonymous: bool) -> None:
    source, refs = manuscript(seed, degree, style, anonymous)
    (project / "index.qmd").write_text(source, encoding="utf-8")
    expected = Counter(MARK.findall(source))
    for fmt in ("docx", "pdf"):
        print(f"seed={seed} {degree} style={style} anonymous={anonymous} {fmt} markers={len(expected)}",
              flush=True)
        command = ["quarto", "render", "index.qmd", "--to", "zufe-thesis-" + fmt]
        result = subprocess.run(command, cwd=project, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=300)
        if result.returncode or "Unable to resolve crossref" in result.stdout:
            raise AssertionError(result.stdout)
        path = project / "_output" / ("index." + fmt)
        text = (word_text(path) if fmt == "docx" else
                subprocess.check_output(["pdftotext", path, "-"], text=True))
        flat = "".join(text.split())
        actual = Counter(MARK.findall(flat))
        if actual != expected:
            raise AssertionError(f"Missing {expected - actual}, extra {actual - expected}")
        for ref in refs:
            if flat.count(ref) != 1:
                raise AssertionError(f"Incorrect reference: {ref}")
        if ("PrivateThanks" in flat) != (not anonymous and style == 0):
            raise AssertionError("Incorrect acknowledgement visibility")
        if anonymous and any(name in flat for name in ("PrivateAuthor", "PrivateMentor")):
            raise AssertionError("Identity leaked into the anonymous manuscript")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261212)
    args = parser.parse_args()
    ignore = shutil.ignore_patterns("fonts") if Path("/opt/zufe/runtime.json").is_file() else None
    for i, profile in enumerate(PROFILES):
        with tempfile.TemporaryDirectory(prefix="zufe 写作 ") as folder:
            project = Path(folder)
            extension = "_extensions/zufe-thesis"
            shutil.copytree(ROOT / extension, project / extension, ignore=ignore)
            shutil.copyfile(ROOT / "assets/workflow.pdf", project / "workflow.pdf")
            (project / "_quarto.yml").write_text("project:\n  type: default\n  output-dir: _output\n")
            (project / "paper.bib").write_text("@book{source,author={Li, Mei},title={Survey},year=2024}\n")
            check(project, args.seed + i, *profile)


if __name__ == "__main__":
    main()
