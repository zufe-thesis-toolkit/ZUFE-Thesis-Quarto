"""Render real Quarto outputs and compare the prefilled review sheets with the school PDFs.

Requires the template's native or Docker runtime, Python 3 and Poppler. Each test
uses a disposable project with a renamed output inside a nested source directory.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
import unittest
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "_extensions/zufe-thesis"
BLANKS = EXTENSION / "pdf/zufe-quarto-assets/review"
TITLE = "跨学期实践中的数据复核与行业调查方法研究 & 75% #1 R_D：  \n中国企业案例与复现"
FIELDS = {"title": TITLE, "department": "DeptAudit", "author": "WriterAudit",
          "class": "ClassAudit", "student-id": "00120781", "major": "MajorAudit"}
SUPERVISOR = "MentorAudit"
BODY = """
::: {.abstract-cn}
中文摘要样本。
:::

::: {.abstract-en}
EnglishAbstractAudit.
:::

# 正文

MainBodyAudit.

::: {.acknowledgements}
ThanksAudit.
:::
"""
# 原表的可填写单元格内缘，单位为 PDF 磅，坐标原点在左上角。
PRACTICE_CELLS = {"department": (156, 137, 345, 174), "author": (408, 137, 510, 174),
                  "title": (121, 174, 510, 227)}
CELLS = {
    "practice-1": PRACTICE_CELLS, "practice-2": PRACTICE_CELLS,
    "bachelor": {"department": (141, 141, 306, 165), "class": (371, 141, 505, 165),
                 "student-id": (141, 165, 306, 191), "author": (371, 165, 505, 191),
                 "title": (141, 192, 505, 219)},
    "master": {"title": (141, 158, 529, 187), "major": (141, 188, 344, 219)},
    "doctor": {"title": (138, 158, 526, 186), "major": (138, 186, 295, 214)},
}


FORM_TITLES = {
    "practice-1": "浙江财经大学本科专业实践1评阅单", "practice-2": "浙江财经大学本科专业实践2评阅单",
    "bachelor": "浙江财经大学本科生毕业论文（设计）评阅单",
    "master": "硕士学位论文评阅书（校内评审）", "doctor": "博士学位论文评阅书（校内评审）",
}


def word_text(node: ET.Element) -> str:
    return compact("".join(word.text or "" for word in node.iterfind(".//{*}t")))


def word_body(path: Path) -> ET.Element:
    with zipfile.ZipFile(path) as package:
        return ET.fromstring(package.read("word/document.xml")).find("{*}body")


def compact(text: str) -> str:
    return "".join(unicodedata.normalize("NFKC", text).split())


def pages(pdf: Path) -> list[ET.Element]:
    bbox = subprocess.check_output(["pdftotext", "-bbox-layout", pdf, "-"])
    return ET.fromstring(bbox).findall(".//{*}page")


def page_text(page: ET.Element) -> str:
    return compact("".join(word.text or "" for word in page.iterfind(".//{*}word")))


def raster_hashes(pdf: Path) -> list[str]:
    hashes = []
    for page in range(1, len(pages(pdf)) + 1):
        pixels = subprocess.check_output(["pdftoppm", "-gray", "-singlefile", "-r", "72",
                                          "-f", str(page), "-l", str(page), pdf])
        hashes.append(hashlib.sha256(pixels).hexdigest())
    return hashes


def downgrade_messages(log: str) -> list[str]:
    return [line for line in log.splitlines() if "review-form" in line and "append" in line and "separate" in line
            and ("匿名" in line or "anonymous" in line.lower())]


class ReviewFormTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="zufe review 中文 ")
        cls.addClassCleanup(temporary.cleanup)
        cls.project = Path(temporary.name)
        # 断网容器使用镜像内的字体，本机则保留用户放在扩展中的字体。
        ignore = shutil.ignore_patterns("fonts") if Path("/opt/zufe/runtime.json").is_file() else None
        shutil.copytree(EXTENSION, cls.project / "_extensions/zufe-thesis-toolkit/zufe-thesis", ignore=ignore)
        (cls.project / "_quarto.yml").write_text(
            'project:\n  type: default\n  output-dir: "结果 output"\n', encoding="utf-8")

    def setUp(self):
        self.folder = Path(self._testMethodName) / "论文 chapters"
        self.entry = self.project / self.folder / "稿件.qmd"
        self.entry.parent.mkdir(parents=True)
        self.output = self.project / "结果 output" / self.folder / "定稿 final.pdf"
        self.sidecar = self.output.with_stem(self.output.stem + "-review")

    def render(self, kind="bachelor", mode=None, *, anonymous=False, variant="pdf",
               options=None, succeeds=True) -> str:
        practice = kind.startswith("practice-")
        settings = {"degree": "bachelor" if practice else kind,
                    "report-style": int(kind[-1]) if practice else 0, "anonymous": anonymous,
                    "title-en": "EnglishCoverAudit", "supervisor": SUPERVISOR,
                    **{k: v for k, v in FIELDS.items() if k not in {"author", "title"}},
                    **(options or {})}
        if mode is not None:
            settings["review-form"] = mode
        metadata = {"title": TITLE, "author": {"name": FIELDS["author"]}, "date": "2027-01-02",
                    "zufe-thesis": settings, "output-file": self.output.with_suffix("." + variant).name}
        self.entry.write_text("---\n" + json.dumps(metadata, ensure_ascii=False) + "\n---\n" + BODY,
                              encoding="utf-8")
        result = subprocess.run(["quarto", "render", self.entry.relative_to(self.project),
                                 "--to", "zufe-thesis-" + variant], cwd=self.project,
                                capture_output=True, text=True, timeout=180)
        log = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, succeeds, log)
        return log

    def assert_sheet(self, kind: str, actual: list[ET.Element]):
        original = pages(BLANKS / (kind + ".pdf"))
        self.assertEqual(len(actual), 3 if kind in {"master", "doctor"} else 1)
        self.assertEqual(len(actual), len(original))
        cells = CELLS[kind]
        filled = {name: [] for name in cells}
        elsewhere = []
        for word in actual[0].iterfind(".//{*}word"):
            x, y, right, bottom = (float(word.get(key)) for key in ("xMin", "yMin", "xMax", "yMax"))
            for field, (left, top, xmax, ymax) in cells.items():
                # 半磅容差涵盖字体度量舍入，仍能发现文字接触隔壁单元格。
                if left - 0.5 <= x and right <= xmax + 0.5 and top - 0.5 <= y and bottom <= ymax + 0.5:
                    filled[field].append(word.text)
                    break
            else:
                elsewhere.append(word.text)
        for field, words in filled.items():
            self.assertEqual(compact("".join(words)), compact(FIELDS[field]), (kind, field))
        # 评分、评语、签字以及送审编号等区域的印刷文字均须与空表一致。
        self.assertEqual(Counter(compact("".join(elsewhere))), Counter(page_text(original[0])), kind)
        for index, (printed, blank) in enumerate(zip(actual, original)):
            for dimension in ("width", "height"):
                self.assertAlmostEqual(float(printed.get(dimension)), float(blank.get(dimension)), delta=0.1)
            if index:
                self.assertEqual(page_text(printed), page_text(blank))

    def test_default_append_uses_each_official_sheet(self):
        for kind in CELLS:
            with self.subTest(kind=kind):
                log = self.render(kind, options={"subtitle": "中文副标题样本"})
                self.assertFalse(downgrade_messages(log))
                self.assertFalse(self.sidecar.exists())
                rendered = pages(self.output)
                count = 3 if kind in {"master", "doctor"} else 1
                self.assert_sheet(kind, rendered[-count:])
                body = [page_text(page) for page in rendered[:-count]]
                self.assertTrue(any("中文副标题样本" in page for page in body))
                self.assertTrue(any("MainBodyAudit" in page for page in body))
                self.assertFalse(any("评阅单" in page or "校内评审" in page for page in body))
                if kind in {"master", "doctor"}:
                    self.assertIn("gs.zufe.edu.cn", body[-1])
                    self.assertTrue(any("January2027" in page and "EnglishCoverAudit" in page for page in body))
                    for page in rendered[:-count]:
                        if "EnglishCoverAudit" in page_text(page):
                            self.assertFalse(any(re.fullmatch(r"[-–—]+", word.text or "")
                                                 for word in page.iterfind(".//{*}word")))

    def test_modes_preserve_the_same_body_and_sheet(self):
        self.render("master", "none")
        body = raster_hashes(self.output)
        self.assertFalse(self.sidecar.exists())
        self.assertFalse(downgrade_messages(self.render("master", "separate")))
        self.assertEqual(raster_hashes(self.output), body)
        self.assert_sheet("master", pages(self.sidecar))
        info = subprocess.check_output(["pdfinfo", self.sidecar], text=True)
        self.assertNotRegex(info, r"(?mi)^Author:[ \t]*\S")
        self.assertNotIn(FIELDS["author"], info)
        form = raster_hashes(self.sidecar)
        reviewed = self.sidecar.read_bytes() + b"\n% Reader annotations\n"
        self.assertFalse(downgrade_messages(self.render("master", "append")))
        self.assertEqual(raster_hashes(self.output), body + form)
        self.assertFalse(self.sidecar.exists())
        self.sidecar.write_bytes(reviewed)
        self.render("master", "separate", succeeds=False)
        self.assertEqual(self.sidecar.read_bytes(), reviewed)

    def test_anonymous_modes_and_repeat_renders(self):
        for mode in (None, "append", "separate"):
            with self.subTest(mode=mode):
                log = self.render("practice-1", mode, anonymous=True,
                                  options={"subtitle-en": "EnglishOnlyAudit"})
                self.assertEqual(len(downgrade_messages(log)), int(mode != "separate"), log)
                self.assert_sheet("practice-1", pages(self.sidecar))
                main = "".join(page_text(page) for page in pages(self.output))
                info = subprocess.check_output(["pdfinfo", self.output], text=True)
                xmp = subprocess.check_output(["pdfinfo", "-meta", self.output], text=True)
                for identity in ("浙江财经大学", "评阅单", "ThanksAudit", "EnglishOnlyAudit",
                                 SUPERVISOR, *(v for k, v in FIELDS.items() if k != "title")):
                    self.assertNotIn(identity, main + info + xmp)
                self.assertNotRegex(info, r"(?mi)^Author:[ \t]*\S")
                self.assertRegex(subprocess.check_output(["pdfdetach", "-list", self.output], text=True),
                                 r"^0 embedded files")
        self.assertFalse(downgrade_messages(self.render("practice-1", "none", anonymous=True)))
        self.assertFalse(self.sidecar.exists())
        self.assertFalse(list(self.entry.parent.glob("*-review.pdf")))

    def assert_word_sheet(self, kind: str, document: ET.Element) -> str:
        title = compact(FORM_TITLES[kind])
        children = list(document)
        titles = [i for i, node in enumerate(children) if title in word_text(node)]
        self.assertEqual(len(titles), 1, kind)
        form = children[titles[0]:]
        self.assertFalse(any(node.find(".//{*}drawing") is not None for node in form))
        tables = [node for node in form if node.tag.endswith("}tbl")]
        graduate = kind in {"master", "doctor"}
        self.assertEqual(len(tables), 3 if graduate else 1, kind)
        rows = [[word_text(cell) for cell in row.findall("{*}tc")] for row in tables[0].findall("{*}tr")]
        if graduate:
            self.assertEqual(rows[0], ["论文题目", compact(TITLE)])
            self.assertEqual(rows[1], ["专业名称", FIELDS["major"], "送审编号", ""])
            self.assertEqual(rows[2][-2:], ["满分", "评分"])
            scored = [row for row in rows[3:] if len(row) >= 5]
            self.assertIn(["总分", ""], rows)
            self.assertGreaterEqual(len(scored), 7)
            self.assertTrue(all(row[-1] == "" for row in scored))
            self.assertEqual(len(re.findall(r"[□☐]", rows[-1][-1])), 4)
            self.assertEqual([word_text(table) for table in tables[1:]],
                             ["对学位论文的学术评语", "论文的不足之处和建议"])
        elif kind == "bachelor":
            self.assertEqual(rows[:3], [["学院", FIELDS["department"], "班级", FIELDS["class"]],
                                        ["学号", FIELDS["student-id"], "姓名", FIELDS["author"]],
                                        ["论文题目", compact(TITLE)]])
            self.assertEqual(len(rows), 6)
            self.assertIn("最终成绩为。", rows[-1][1])
            for row in rows[3:5]:
                self.assertRegex(row[1], r"^签名[:：]?年月日$")
        else:
            self.assertEqual(rows[:2], [["学院", FIELDS["department"], "学生姓名", FIELDS["author"]],
                                        ["题目", compact(TITLE)]])
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(row[1].rstrip(":：") == "签名" for row in rows[2:]))
        form_text = "".join(word_text(node) for node in form)
        for field in set(FIELDS) - set(CELLS[kind]):
            self.assertNotIn(FIELDS[field], form_text)
        self.assertNotIn(SUPERVISOR, form_text)
        self.assertNotIn("阅后删除", form_text)
        return form_text

    def test_word_appends_five_editable_forms(self):
        for kind in CELLS:
            with self.subTest(kind=kind):
                log = self.render(kind, variant="docx", options={"subtitle": "中文副标题样本"})
                self.assertFalse(downgrade_messages(log))
                document = word_body(self.output.with_suffix(".docx"))
                self.assert_word_sheet(kind, document)
                text = word_text(document)
                self.assertIn("中文副标题样本", text)
                self.assertLess(text.index("MainBodyAudit"), text.index(compact(FORM_TITLES[kind])))
                self.assertFalse(self.sidecar.with_suffix(".docx").exists())
                self.assertNotIn("——", [word_text(p) for p in document.findall(".//{*}p")])

    def test_word_separate_matches_append_and_keeps_anonymous_main_private(self):
        sidecar = self.sidecar.with_suffix(".docx")
        main = self.output.with_suffix(".docx")
        self.render("master", "none", variant="docx")
        original = word_text(word_body(main))
        self.assertNotIn("校内评审", original)
        self.assertFalse(sidecar.exists())
        self.assertFalse(downgrade_messages(self.render("master", "separate", variant="docx")))
        self.assertEqual(word_text(word_body(main)), original)
        independent_form = self.assert_word_sheet("master", word_body(sidecar))
        self.assertNotIn("MainBodyAudit", word_text(word_body(sidecar)))
        with zipfile.ZipFile(sidecar) as package:
            if "docProps/core.xml" in package.namelist():
                self.assertNotIn(FIELDS["author"], package.read("docProps/core.xml").decode())
        self.assertFalse(downgrade_messages(self.render("master", "append", variant="docx")))
        self.assertEqual(self.assert_word_sheet("master", word_body(main)), independent_form)
        self.assertFalse(sidecar.exists())

        for mode in (None, "append", "separate"):
            with self.subTest(anonymous_mode=mode):
                log = self.render("bachelor", mode, anonymous=True, variant="docx",
                                  options={"subtitle-en": "EnglishOnlyAudit"})
                self.assertEqual(len(downgrade_messages(log)), int(mode != "separate"), log)
                self.assert_word_sheet("bachelor", word_body(sidecar))
                with zipfile.ZipFile(main) as package:
                    xml = "".join(package.read(name).decode() for name in package.namelist()
                                  if name.endswith(".xml"))
                for identity in ("浙江财经大学", "评阅单", "ThanksAudit", "EnglishOnlyAudit",
                                 SUPERVISOR, *(v for k, v in FIELDS.items() if k != "title")):
                    self.assertNotIn(identity, xml)
        self.assertFalse(downgrade_messages(self.render("bachelor", "none", anonymous=True, variant="docx")))
        self.assertFalse(sidecar.exists())
        self.assertFalse(list(self.entry.parent.glob("*-review.docx")))
        # 模拟评阅人把已批阅的 Word 文档保存到旁表原来的路径。
        reviewed = (EXTENSION / "docx/reference.docx").read_bytes()
        sidecar.write_bytes(reviewed)
        self.render("bachelor", "separate", variant="docx", succeeds=False)
        self.assertEqual(sidecar.read_bytes(), reviewed)

    def test_invalid_modes(self):
        for variant in ("pdf", "docx"):
            with self.subTest(invalid_mode=variant):
                log = self.render(mode="combined", variant=variant, succeeds=False)
                self.assertIn("review-form", log)
                self.assertIn("separate", log)


if __name__ == "__main__":
    unittest.main()
