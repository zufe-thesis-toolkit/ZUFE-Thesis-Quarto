"""Compare native LaTeX review sheets with the accepted school-form baselines.

Requires the template's native or Docker runtime, Python 3 and Poppler. Each test
uses a disposable project with a renamed output inside a nested source directory.
"""

from __future__ import annotations

import hashlib
import json
import math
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
BLANKS = ROOT / "tests/fixtures/review-forms"
TITLE = "跨学期实践中的数据复核与行业调查方法研究 & 75% #1 R_D：  \n中国企业案例与复现"
FIELDS = {"title": TITLE, "department": "DeptAudit", "author": "WriterAudit",
          "class": "ClassAudit", "student-id": "00120781", "major": "MajorAudit"}
SUPERVISOR = "MentorAudit"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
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
    "bachelor": {"department": (140.2, 140.4, 304.8, 163.4), "class": (369.6, 140.4, 504.2, 163.4),
                 "student-id": (140.2, 163.9, 304.8, 190.3), "author": (369.6, 163.9, 504.2, 190.3),
                 "title": (140.2, 190.8, 504.2, 217.7)},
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
        # 所有渲染必须仅依赖可分发的 TeX 源码，不能从开发基准目录借用 PDF 底板。
        installed_forms = cls.project / "_extensions/zufe-thesis-toolkit/zufe-thesis/pdf/zufe-quarto-assets/review"
        if list(installed_forms.rglob("*.pdf")):
            raise AssertionError("The installed extension must not contain prebuilt review-form PDFs")
        (cls.project / "_quarto.yml").write_text(
            'project:\n  type: default\n  output-dir: "结果 output"\n', encoding="utf-8")

    def setUp(self):
        self.folder = Path(self._testMethodName) / "论文 chapters"
        self.entry = self.project / self.folder / "稿件.qmd"
        self.entry.parent.mkdir(parents=True)
        self.output = self.project / "结果 output" / self.folder / "定稿 final.pdf"
        self.sidecar = self.output.with_stem(self.output.stem + "-review")

    def render(self, kind="bachelor", mode=None, *, anonymous=False, variant="pdf",
               options=None, body=BODY, succeeds=True) -> str:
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
        self.entry.write_text("---\n" + json.dumps(metadata, ensure_ascii=False) + "\n---\n" + body,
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
        if kind == "bachelor":
            self.assert_bachelor_pdf_labels(actual[0])
        # 评分、评语、签字以及送审编号等区域的印刷文字均须与空表一致。
        expected_print = Counter(page_text(original[0]))
        if kind in {"master", "doctor"}:
            # 原表的四个复选框带有错误的 £ 文本映射；原生版直接画空框。
            self.assertEqual(expected_print.pop("£", 0), 4, kind)
        self.assertEqual(Counter(compact("".join(elsewhere))), expected_print, kind)
        for index, (printed, blank) in enumerate(zip(actual, original)):
            for dimension in ("width", "height"):
                self.assertAlmostEqual(float(printed.get(dimension)), float(blank.get(dimension)), delta=0.1)
            if index:
                self.assertEqual(page_text(printed), page_text(blank))

    def assert_bachelor_pdf_labels(self, page: ET.Element):
        words = page.findall(".//{*}word")
        for left, labels in [(75, [("学院", "department"), ("学号", "student-id")]),
                             (304, [("班级", "class"), ("姓名", "author")])]:
            origins = []
            for label, field in labels:
                right, top, _, bottom = CELLS["bachelor"][field]
                letters = sorted((word for word in words
                                  if left <= float(word.get("xMin")) < right
                                  and top <= float(word.get("yMin")) < bottom),
                                 key=lambda word: float(word.get("xMin")))
                self.assertEqual([word.text for word in letters], list(label))
                first, second = letters
                x1, x2 = float(first.get("xMin")), float(second.get("xMin"))
                self.assertAlmostEqual(x2 - x1, 30, delta=0.3, msg=label)
                self.assertAlmostEqual(x2 - float(first.get("xMax")), 18, delta=0.3, msg=label)
                self.assertAlmostEqual(float(first.get("yMin")), float(second.get("yMin")), delta=0.3, msg=label)
                origins.append((x1, x2))
            for upper, lower in zip(*origins):
                self.assertAlmostEqual(upper, lower, delta=0.3)

    def assert_bachelor_cover_headings_centered(self, kind: str, cover: ET.Element):
        headings = (["本科生毕业论文(设计)"] if kind == "bachelor" else
                    ["本科生专业实践报告", f"(专业实践{kind[-1]})"])
        for heading in headings:
            lines = [line for line in cover.iterfind(".//{*}line") if page_text(line) == heading]
            self.assertEqual(len(lines), 1, (kind, heading))
            # 字框包含全角括号的内部留白，只用它定位行高；左右留白按实际墨迹测量。
            top = math.floor(2 * float(lines[0].get("yMin")))
            bottom = math.ceil(2 * float(lines[0].get("yMax")))
            image = subprocess.check_output(["pdftoppm", "-f", "1", "-l", "1", "-singlefile",
                                             "-gray", "-r", "144", "-y", str(top), "-H", str(bottom - top),
                                             self.output])
            _, dimensions, _, pixels = image.split(b"\n", 3)
            width, _ = map(int, dimensions.split())
            ink = [x for x in range(width) if min(pixels[x::width]) < 128]
            self.assertTrue(ink, (kind, heading))
            offset = (ink[0] - (width - 1 - ink[-1])) / 4
            self.assertAlmostEqual(offset, 0, delta=1, msg=(kind, heading))

    def assert_graduate_checkboxes(self, kind: str, page_number: int):
        # 从已验收原稿测得的四个方框外缘；检查实际墨迹，不能只删除错误的 £ 字符。
        left, top = (305.13, 677.27) if kind == "master" else (302.25, 657.11)
        scale, side, pitch = 4, 8.64, 15.6
        crop_left, crop_top = math.floor(left * scale) - 2, math.floor(top * scale) - 2
        crop_width = math.ceil(side * scale) + 4
        crop_height = math.ceil((side + 3 * pitch) * scale) + 4
        image = subprocess.check_output([
            "pdftoppm", "-gray", "-singlefile", "-r", str(72 * scale),
            "-f", str(page_number), "-l", str(page_number), "-x", str(crop_left),
            "-y", str(crop_top), "-W", str(crop_width), "-H", str(crop_height), self.output,
        ])
        _, dimensions, _, pixels = image.split(b"\n", 3)
        width, height = map(int, dimensions.split())
        self.assertEqual(len(pixels), width * height)

        def ink_fraction(x1, y1, x2, y2):
            samples = [pixels[y * width + x]
                       for y in range(round(y1), round(y2))
                       for x in range(round(x1), round(x2))]
            return sum(value < 180 for value in samples) / len(samples)

        for index in range(4):
            x = left * scale - crop_left
            y = (top + index * pitch) * scale - crop_top
            edge = side * scale
            for border in ((x + 4, y - 1, x + edge - 4, y + 3),
                           (x + 4, y + edge - 3, x + edge - 4, y + edge + 1),
                           (x - 1, y + 4, x + 3, y + edge - 4),
                           (x + edge - 3, y + 4, x + edge + 1, y + edge - 4)):
                self.assertGreater(ink_fraction(*border), 0.15, (kind, index, border))
            self.assertLess(ink_fraction(x + 4, y + 4, x + edge - 4, y + edge - 4), 0.01,
                            (kind, index, "checkbox must remain empty"))

    def test_default_append_uses_each_official_sheet(self):
        for kind in CELLS:
            with self.subTest(kind=kind):
                log = self.render(kind, options={"subtitle": "中文副标题样本"})
                self.assertFalse(downgrade_messages(log))
                self.assertFalse(self.sidecar.exists())
                rendered = pages(self.output)
                count = 3 if kind in {"master", "doctor"} else 1
                self.assert_sheet(kind, rendered[-count:])
                if kind in {"master", "doctor"}:
                    self.assert_graduate_checkboxes(kind, len(rendered) - count + 1)
                if kind == "bachelor" or kind.startswith("practice-"):
                    self.assert_bachelor_cover_headings_centered(kind, rendered[0])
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

    def test_malformed_blocks_cannot_expose_acknowledgements(self):
        cases = [
            ("::: {.abstract-cn .acknowledgements}\n姓名\n:::", "split .abstract-cn"),
            (":::: {.acknowledgements}\n::: {.thesis-appendix}\n姓名\n:::\n::::", "close .acknowledgements"),
            ("::: {#acknowledgements}\n姓名\n:::", "use .acknowledgements"),
            ('::: {.acknowledgements title="  "}\n姓名\n:::', "invalid .acknowledgements"),
        ]
        for variant in ("pdf", "docx"):
            for block, diagnostic in cases:
                with self.subTest(variant=variant, block=block):
                    log = self.render(anonymous=True, variant=variant, body="\n# 章节\n\n" + block + "\n",
                                      succeeds=False)
                    self.assertIn(diagnostic, log)
                    self.assertFalse(self.output.with_suffix("." + variant).exists())
                    self.assertFalse(self.sidecar.with_suffix("." + variant).exists())

    def test_copied_labels_cannot_create_ambiguous_references(self):
        shutil.copy(EXTENSION / "pdf/zufe-quarto-assets/InitFile/schoolLogo.png", self.entry.parent / "figure.png")
        objects = {
            "fig-copy": "![重复](figure.png){#fig-copy}",
            "tbl-copy": "|甲|乙|\n|---|---|\n|2|3|\n\n: 重复 {#tbl-copy}",
            "eq-copy": "$$\na = 2\n$$ {#eq-copy}",
            "sec-copy": "## 重复 {#sec-copy}",
        }
        for variant in ("pdf", "docx"):
            for label, block in objects.items():
                with self.subTest(variant=variant, label=label):
                    body = f"\n# 正文\n\n{block}\n\n{block}\n\n参见 @{label}。\n"
                    log = self.render(variant=variant, body=body, succeeds=False)
                    self.assertIn(f"duplicate identifier #{label}", log)

    def test_unresolved_references_stop_before_issuing_a_sheet(self):
        for variant in ("pdf", "docx"):
            with self.subTest(variant=variant):
                log = self.render(variant=variant, body="\n# 测试\n\n见 @fig-missing。\n", succeeds=False)
                self.assertIn("unresolved reference @fig-missing", log)
                self.assertFalse(self.sidecar.with_suffix("." + variant).exists())

    def test_removed_doctoral_field_is_rejected_in_both_outputs(self):
        for variant in ("pdf", "docx"):
            with self.subTest(variant=variant):
                log = self.render("doctor", "none", variant=variant,
                                  options={"defense-committee": ["评委甲"]}, succeeds=False)
                self.assertIn("unknown zufe-thesis option: defense-committee", log)

    def test_modes_preserve_the_same_body_and_sheet(self):
        for kind in CELLS:
            with self.subTest(kind=kind):
                self.render(kind, "none")
                body = raster_hashes(self.output)
                self.assertFalse(self.sidecar.exists())
                self.assertFalse(downgrade_messages(self.render(kind, "separate")))
                self.assertEqual(raster_hashes(self.output), body)
                self.assert_sheet(kind, pages(self.sidecar))
                info = subprocess.check_output(["pdfinfo", self.sidecar], text=True)
                self.assertNotRegex(info, r"(?mi)^Author:[ \t]*\S")
                self.assertNotIn(FIELDS["author"], info)
                form = raster_hashes(self.sidecar)
                reviewed = self.sidecar.read_bytes() + b"\n% Reader annotations\n"
                self.assertFalse(downgrade_messages(self.render(kind, "append")))
                self.assertEqual(raster_hashes(self.output), body + form)
                self.assertFalse(self.sidecar.exists())
                self.sidecar.write_bytes(reviewed)
                self.render(kind, "separate", succeeds=False)
                self.assertEqual(self.sidecar.read_bytes(), reviewed)
                self.sidecar.unlink()

    def test_anonymous_default_separates_all_five_sheets(self):
        for kind in CELLS:
            with self.subTest(kind=kind):
                log = self.render(kind, anonymous=True)
                self.assertEqual(len(downgrade_messages(log)), 1, log)
                self.assert_sheet(kind, pages(self.sidecar))
                main = "".join(page_text(page) for page in pages(self.output))
                info = subprocess.check_output(["pdfinfo", self.output], text=True)
                xmp = subprocess.check_output(["pdfinfo", "-meta", self.output], text=True)
                for identity in ("浙江财经大学", "评阅单", "校内评审", "ThanksAudit", SUPERVISOR,
                                 *(v for k, v in FIELDS.items() if k != "title")):
                    self.assertNotIn(identity, main + info + xmp)
                self.assertNotRegex(info, r"(?mi)^Author:[ \t]*\S")
                self.assertRegex(subprocess.check_output(["pdfdetach", "-list", self.output], text=True),
                                 r"^0 embedded files")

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
            school = children[titles[0] - 1]
            self.assertEqual(word_text(school), "浙江财经大学")
            for heading, half_points in [(school, 44), (form[0], 44), (tables[1], 24), (tables[2], 24)]:
                for run in heading.iter(W + "r"):
                    if not word_text(run):
                        continue
                    props = run.find(W + "rPr")
                    self.assertIsNotNone(props)
                    self.assertIsNotNone(props.find(f"{W}sz[@{W}val='{half_points}']"))
                    bold = props.find(W + "b")
                    self.assertIsNotNone(bold)
                    self.assertNotIn(bold.get(W + "val"), ("0", "false", "off"))
                    if half_points == 44:
                        self.assertIsNotNone(props.find(f"{W}rFonts[@{W}eastAsia='SimSun']"))
                        spacing = props.find(W + "spacing")
                        self.assertIsNotNone(spacing)
                        self.assertIn(int(spacing.get(W + "val")), range(30, 61))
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
            self.assert_bachelor_word_layout(tables[0])
            self.assertIn("最终成绩为。", rows[-1][1])
            for row in rows[3:5]:
                self.assertRegex(row[1], r"^签名[:：]?年月日$")
        else:
            title_parts = []
            for run in form[0].iter(W + "r"):
                text = "".join(node.text or "" for node in run.iter(W + "t"))
                if text.strip():
                    self.assertIsNotNone(run.find(f"{W}rPr/{W}sz[@{W}val='36']"))
                spacing = run.find(f"{W}rPr/{W}spacing")
                if spacing is not None and int(spacing.get(W + "val", "0")) > 0:
                    text = "".join(char + " " for char in text)
                title_parts.append(text)
            self.assertRegex("".join(title_parts), rf"践\s+{kind[-1]}\s+评")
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

    def assert_bachelor_word_layout(self, table: ET.Element):
        rows = table.findall(f"{W}tr")
        for row_index, row in enumerate(rows[:3]):
            for cell_index, cell in enumerate(row.findall(f"{W}tc")):
                if row_index < 2 and cell_index in (0, 2):
                    label = "".join(node.text or "" for node in cell.iter(W + "t"))
                    self.assertEqual(label, "      ".join(word_text(cell)))
                self.assertIsNotNone(cell.find(f"{W}tcPr/{W}vAlign[@{W}val='center']"))
                for paragraph in cell.findall(f"{W}p"):
                    if not word_text(paragraph):
                        continue
                    self.assertIsNotNone(paragraph.find(f"{W}pPr/{W}jc[@{W}val='center']"))
                    for run in paragraph.iter(W + "r"):
                        if not word_text(run):
                            continue
                        fonts = run.find(f"{W}rPr/{W}rFonts")
                        self.assertIsNotNone(fonts)
                        self.assertIn(fonts.get(W + "eastAsia"), ("SimSun", "宋体"))
                        size = run.find(f"{W}rPr/{W}sz")
                        self.assertIsNotNone(size)
                        if (row_index, cell_index) == (2, 1):  # Long prefilled title may shrink to fit.
                            self.assertLessEqual(int(size.get(W + "val")), 24)
                        else:
                            self.assertEqual(size.get(W + "val"), "24")
                        bold = run.find(f"{W}rPr/{W}b")
                        is_bold = bold is not None and bold.get(W + "val") not in ("0", "false", "off")
                        self.assertEqual(is_bold, cell_index % 2 == 0)

        for row, label in zip(rows[3:5], ("指导教师意见", "评阅教师意见"), strict=True):
            cell = row.find(W + "tc")
            self.assertIsNotNone(cell.find(f"{W}tcPr/{W}vAlign[@{W}val='center']"))
            paragraphs = [p for p in cell.findall(W + "p") if word_text(p)]
            self.assertEqual([word_text(p) for p in paragraphs], list(label))
            for paragraph in paragraphs:
                self.assertIsNotNone(paragraph.find(f"{W}pPr/{W}jc[@{W}val='center']"))
                for run in paragraph.iter(W + "r"):
                    if word_text(run):
                        self.assertIsNotNone(run.find(f"{W}rPr/{W}sz[@{W}val='28']"))

        grade_cell = rows[-1].findall(W + "tc")[1]
        grade_text = []
        for run in grade_cell.iter(W + "r"):
            text = "".join(node.text or "" for node in run.iter(W + "t"))
            if text.isspace() and run.find(f"{W}rPr/{W}u[@{W}val='single']") is not None:
                text = "_"
            grade_text.append(text)
        self.assertIn("最终成绩为_。", compact("".join(grade_text)))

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
