"""Render real DOCX files and check content, native objects, layout and failures.

Requires Quarto; the starter also needs pdftoppm for its PDF illustration.
No Word installation, TeX engine, or Python package is needed for these checks.
Visual acceptance of the resulting document is a separate Word/LibreOffice check.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
      "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
      "r": "http://schemas.openxmlformats.org/package/2006/relationships",
      "docrel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
W = "{" + NS["w"] + "}"

METADATA = """---
title: Word导出验证
author: AuthIdentityX
date: 2026-10-01
bibliography: references.bib
zufe-thesis:
  degree: bachelor
  report-style: 0
  title-en: Word Export Verification
  department: DeptIdentityX
  major: MajorIdentityX
  student-id: StudentIdentityX
  supervisor: MentorIdentityX
  class: ClassIdentityX
  keywords-cn: [关键词甲, 关键词乙]
  keywords-en: [Alpha, Beta]
---
"""

CONTENT = r"""
::: {.thesis-conclusion}
CONCLUSIONMARK 结论。
:::

::: {.abstract-cn}
ABSTRACTCN 中文摘要与**强调**，公式 $E=mc^2$。
:::

::: {.abstract-en}
ABSTRACTEN English abstract.
:::

# 正文甲 {#sec-first}

BODYFIRST 文献 [@knuth1984] 与脚注。[^note]

[^note]: FOOTNOTEMARK 原生脚注。

![正文图片](figure.png){#fig-first width=25mm}

| 项目 | 数值 |
| --- | --- |
| TABLECELL甲 | 10 |

: 正文表格 {#tbl-first}

$$
x_1^2+\frac{a}{b}=1
$$ {#eq-first}

# 正文乙 {#sec-second}

BODYSECOND 参见 @fig-first、@tbl-first、@eq-first。

::: {.thesis-appendix title="补充甲"}

APPENDIXALPHA

## 附录甲小节 {#sec-app-a}

![附录甲图片](figure.png){#fig-app-a width=25mm}

| 甲 | 乙 |
| --- | --- |
| APPENDIXCELL | 1 |

: 附录甲表格 {#tbl-app-a}

$$
a=1
$$ {#eq-app-a}

引用 @fig-app-a、@tbl-app-a、@eq-app-a、@sec-app-a。

:::

::: {.thesis-appendix title="附录 B 补充乙"}

APPENDIXBETA

![附录乙图片](figure.png){#fig-app-b width=25mm}

$$
b=2
$$ {#eq-app-b}

引用 @fig-app-b、@eq-app-b、@fig-app-a。

:::

::: {.acknowledgements}
ACKIDENTITYX 致谢。
:::
"""


class DocxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="zufe docx 中文 空格 ")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.workspace = Path(cls.temporary.name)
        shutil.copytree(ROOT / "_extensions", cls.workspace / "_extensions",
                        ignore=shutil.ignore_patterns("fonts", "__pycache__"))
        shutil.copy(ROOT / "references.bib", cls.workspace / "references.bib")
        shutil.copy(ROOT / "_extensions/zufe-thesis/pdf/zufe-quarto-assets/InitFile/bachelor/schoolLogo.png",
                    cls.workspace / "figure.png")
        cls.document, cls.files, cls.log = cls.render("complete", METADATA + CONTENT)

    @classmethod
    def render(cls, name: str, source: str, *, succeeds: bool = True):
        entry = cls.workspace / f"{name}.qmd"
        entry.write_text(source, encoding="utf-8")
        result = subprocess.run(["quarto", "render", entry.name, "--to", "zufe-thesis-docx"],
                                cwd=cls.workspace, capture_output=True, text=True, timeout=120)
        log = result.stdout + result.stderr
        if not succeeds:
            if result.returncode == 0:
                raise AssertionError(f"Unexpected successful render: {name}\n{log}")
            return log
        if result.returncode != 0 or "[WARNING]" in log:
            raise AssertionError(f"DOCX render failed or warned: {name}\n{log}")
        with zipfile.ZipFile(cls.workspace / f"{name}.docx") as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
        # Malformed relationships can leave a ZIP that Pandoc reports as successful
        # but Word/LibreOffice cannot open. Parse every XML part, not only the body.
        for filename, data in files.items():
            if filename.endswith((".xml", ".rels")):
                part = ET.fromstring(data)
                for paragraph in part.findall(".//w:p", NS):
                    if len(paragraph.findall("w:pPr", NS)) > 1:
                        raise AssertionError(f"Duplicate paragraph properties in {filename}")
        return ET.fromstring(files["word/document.xml"]), files, log

    @staticmethod
    def text(document):
        return "".join(node.text or "" for node in document.findall(".//w:t", NS))

    @staticmethod
    def data_tables(document):
        return [table for table in document.findall(".//w:tbl", NS)
                if table.find("w:tblPr/w:tblStyle[@w:val='ThesisTableStyle']", NS) is not None]

    def test_sections_have_one_copy_in_template_order(self):
        text = "".join(self.text(para) for para in self.document.findall(".//w:p", NS)
                       if not any(style.get(W + "val", "").startswith("TOC")
                                  for style in para.findall("w:pPr/w:pStyle", NS)))
        markers = ("ABSTRACTCN", "ABSTRACTEN", "BODYFIRST", "BODYSECOND", "CONCLUSIONMARK",
                   "参考文献", "APPENDIXALPHA", "APPENDIXBETA", "ACKIDENTITYX")
        positions = []
        for marker in markers:
            self.assertEqual(text.count(marker), 1, marker)
            positions.append(text.index(marker))
        self.assertEqual(positions, sorted(positions))
        self.assertIn("关键词甲；关键词乙", text)
        self.assertIn("alpha; beta", text)
        self.assertIn("2026年10月", text)
        self.assertIn("声明及论文使用的授权", text)

    def test_bachelor_abstract_has_one_blank_line_after_the_last_title(self):
        metadata = METADATA.replace("  title-en:", "  subtitle: 中文副标题\n  subtitle-en: English Subtitle\n  title-en:")
        with_subtitle, _, _ = self.render("abstract-subtitles", metadata + CONTENT)
        for document, last_titles in (
            (self.document, ("Word导出验证", "Word Export Verification")),
            (with_subtitle, ("——中文副标题", "——English Subtitle")),
        ):
            paragraphs = document.findall("w:body/w:p", NS)
            for body_marker, last_title in zip(("ABSTRACTCN", "ABSTRACTEN"), last_titles):
                with self.subTest(body=body_marker, last_title=last_title):
                    i = next(i for i, p in enumerate(paragraphs) if body_marker in self.text(p))
                    self.assertEqual(self.text(paragraphs[i - 2]), last_title)
                    self.assertEqual(self.text(paragraphs[i - 1]), "")
                    self.assertIsNotNone(paragraphs[i - 1].find("w:pPr/w:pStyle[@w:val='ThesisAbstractGap']", NS))
        styles = ET.fromstring(self.files["word/styles.xml"])
        gap = styles.find("w:style[@w:styleId='ThesisAbstractGap']/w:pPr/w:spacing", NS)
        self.assertEqual((gap.get(W + "line"), gap.get(W + "lineRule")), ("400", "exact"))

    def test_bachelor_contents_heading_preserves_school_spacing_after_word_refresh(self):
        heading = next(p for p in self.document.findall("w:body/w:p", NS)
                       if "".join(self.text(p).split()) == "目录")
        self.assertEqual(heading.find("w:pPr/w:pStyle", NS).get(W + "val"), "ThesisContentsHeading")
        styles = ET.fromstring(self.files["word/styles.xml"])
        style = styles.find("w:style[@w:styleId='ThesisContentsHeading']", NS)
        self.assertEqual(style.find("w:basedOn", NS).get(W + "val"), "Normal")
        space = style.find("w:pPr/w:spacing", NS)
        self.assertEqual(tuple(space.get(W + k) for k in ("before", "after", "line", "lineRule")),
                         ("400", "384", "240", "auto"))

    def test_graduate_english_bibliography(self):
        source = METADATA.replace("bibliography: references.bib", "bibliography: journal.bib")
        (self.workspace / "journal.bib").write_bytes((ROOT / "tests/fixtures/references.bib").read_bytes())
        source += "\n# 正文\n\n交叉验证 [@journal1990; @zhang2024; @knuth1984]。\n"
        for degree in ("master", "bachelor"):
            doc, _, _ = self.render("journal-" + degree, source.replace("degree: bachelor", "degree: " + degree))
            expected = "Jensen, M. C." if degree == "master" else "Jensen M C"
            self.assertIn(expected, self.text(doc))
            italics = "".join(self.text(run) for run in doc.findall(".//w:r", NS)
                              if run.find("w:rPr/w:i", NS) is not None)
            self.assertEqual("Journal of Political Economy" in italics, degree == "master")
            self.assertNotIn("示例学报", italics)
            self.assertNotIn("Addison-Wesley", italics)

    def test_graduate_completion_month_and_literal_overrides(self):
        for degree, iso, chinese, english, overrides in (
            ("master", "2027-01-02", "2027年1月", "January 2027", ""),
            ("doctor", "2026-12-31", "自定中文", "December 2026", "  date-cn: 自定中文\n"),
            ("master", "2028-02-29", "2028年2月", "Spring Term", "  date-en: Spring Term\n"),
        ):
            with self.subTest(degree=degree, iso=iso):
                source = METADATA.replace("2026-10-01", iso).replace("  degree: bachelor", overrides + f"  degree: {degree}")
                document, _, _ = self.render(f"date-{iso}", source + "# 正文")
                text = self.text(document)
                self.assertEqual(text.count(chinese), 2)
                self.assertEqual(text.count(english), 1)

    def test_english_month_uses_the_date_before_quarto_formats_it(self):
        source = METADATA.replace("degree: bachelor", "degree: master").replace(
            "date: 2026-10-01", 'date: 2027-03-01\ndate-format: "[完成] YYYY"')
        document, _, _ = self.render("year-only", source + "# 正文")
        text = self.text(document)
        self.assertEqual(text.count("完成 2027"), 2)
        self.assertIn("March 2027", text)

        source = METADATA.replace("degree: bachelor", "degree: doctor").replace(
            "date: 2026-10-01", 'date: {value: "2027-03-01"}')
        document, _, _ = self.render("structured-date", source + "# 正文")
        text = self.text(document)
        self.assertEqual(text.count("2027年3月"), 2)
        self.assertIn("March 2027", text)

    def test_native_tables_math_footnotes_and_media(self):
        self.assertEqual(len(self.data_tables(self.document)), 2)
        self.assertGreaterEqual(len(self.document.findall(".//m:oMath", NS)), 4)
        notes = ET.fromstring(self.files["word/footnotes.xml"])
        note = next(p for p in notes.findall(".//w:p", NS) if "FOOTNOTEMARK" in self.text(p))
        self.assertIsNotNone(note.find(".//w:footnoteRef", NS))
        self.assertIsNotNone(note.find("w:pPr/w:pStyle[@w:val='FootnoteText']", NS))
        styles = ET.fromstring(self.files["word/styles.xml"])
        size = styles.find("w:style[@w:styleId='FootnoteText']/w:rPr/w:sz", NS)
        self.assertEqual(size.get(W + "val"), "18")
        self.assertEqual(len(self.document.findall(".//w:drawing", NS)), 4)
        self.assertIn("TABLECELL甲", self.text(self.document))

    def test_custom_reference_keeps_its_footnote_size(self):
        source = self.workspace / "_extensions/zufe-thesis/docx/reference.docx"
        with zipfile.ZipFile(source) as original, zipfile.ZipFile(self.workspace / "custom.docx", "w") as custom:
            for item in original.infolist():
                data = original.read(item)
                if item.filename == "word/styles.xml":
                    styles = ET.fromstring(data)
                    style = styles.find("w:style[@w:styleId='FootnoteText']/w:rPr", NS)
                    for prop in ("sz", "szCs"):
                        style.find("w:" + prop, NS).set(W + "val", "23")
                    ET.register_namespace("w", NS["w"])
                    data = ET.tostring(styles, encoding="utf-8", xml_declaration=True)
                custom.writestr(item, data)
        metadata = METADATA.replace("bibliography:", "reference-doc: custom.docx\nbibliography:")
        _, files, _ = self.render("custom-footnotes", metadata + "\n脚注。[^f]\n\n[^f]: Footnote.")
        styles = ET.fromstring(files["word/styles.xml"])
        size = styles.find("w:style[@w:styleId='FootnoteText']/w:rPr/w:sz", NS)
        self.assertEqual(size.get(W + "val"), "23")

    def test_appendix_caption_equation_and_link_numbers(self):
        text = self.text(self.document).replace("\xa0", " ")
        for expected in ("附录A", "附录B", "A.1", "图 A1", "表 A1", "图 B1"):
            self.assertIn(expected, text)
        equations = [table for table in self.document.findall(".//w:tbl", NS)
                     if table.find("w:tblPr/w:tblCaption[@w:val='Thesis equation']", NS) is not None]
        self.assertEqual([self.text(table) for table in equations], ["(1.1)", "(A1)", "(B1)"])
        for table in equations:
            cells = table.findall("w:tr/w:tc", NS)
            self.assertEqual(len(cells), 3)
            self.assertIsNotNone(cells[1].find(".//m:oMathPara", NS))
            self.assertIsNone(cells[2].find(".//m:oMath", NS))
        for link in self.document.findall(".//w:hyperlink", NS):
            anchor = link.get(W + "anchor", "")
            if anchor in {"fig-app-a", "tbl-app-a", "eq-app-a"}:
                self.assertIn("A1", self.text(link))

    def test_word_layout_styles_and_fields(self):
        sizes = self.document.findall(".//w:sectPr/w:pgSz", NS)
        self.assertTrue(sizes)
        self.assertTrue(all(size.get(W + "w") == "11906" for size in sizes))
        fields = "".join(node.text or "" for node in self.document.findall(".//w:instrText", NS))
        self.assertIn('TOC \\f Z \\l "1-3"', fields)
        numbering = self.document.findall(".//w:sectPr/w:pgNumType", NS)
        self.assertEqual([node.get(W + "fmt") for node in numbering], ["upperRoman", "decimal"])
        text_margins = self.document.findall(".//w:sectPr[w:pgNumType]/w:pgMar", NS)
        self.assertEqual([m.get(W + "header") for m in text_margins], ["1417", "1417"])
        styles = ET.fromstring(self.files["word/styles.xml"])
        body = styles.find("w:style[@w:styleId='BodyText']/w:rPr/w:rFonts", NS)
        self.assertEqual(body.get(W + "eastAsia"), "SimSun")
        for relationship in ET.fromstring(self.files["word/_rels/document.xml.rels"]):
            if relationship.get("TargetMode") != "External":
                self.assertIn("word/" + relationship.get("Target"), self.files)

    def test_toc_has_cached_links_to_real_headings(self):
        bookmarks = {node.get(W + "name") for node in self.document.findall(".//w:bookmarkStart", NS)}
        entries = [para for para in self.document.findall(".//w:p", NS)
                   if any(style.get(W + "val") in {"TOC1", "TOC2", "TOC3"}
                          for style in para.findall("w:pPr/w:pStyle", NS))]
        self.assertGreaterEqual(len(entries), 8)
        for entry in entries:
            link = entry.find("w:hyperlink", NS)
            self.assertIsNotNone(link)
            self.assertIn(link.get(W + "anchor"), bookmarks)
        toc = "".join(self.text(entry) for entry in entries)
        self.assertIn("附录A", toc)
        self.assertNotIn("3. 附录", toc)
        self.assertIn("摘    要", toc)
        self.assertIn("Abstract", toc)
        self.assertIn("DOCPROPERTY", self.files["word/header1.xml"].decode())
        self.assertIn("浙江财经大学本科生毕业论文（设计）", self.files["docProps/custom.xml"].decode())

    def test_toc_regeneration_uses_only_listed_entries_with_requested_depth(self):
        source = METADATA.replace("bibliography:", "toc-depth: 2\nbibliography:") + r'''
# LISTED 主章
## HIDDEN 小节 {.unlisted}
## VISIBLE 小节
### DEEP 小节
# UNNUMBERED 章 {.unnumbered}
# OMITTED 章 {.unnumbered .unlisted}
# `QUOTED "title" & <tag> C:\path` “curly”
'''
        document, _, _ = self.render("toc-selection", source)
        instructions = [node.text or "" for node in document.findall(".//w:instrText", NS)]
        toc = next(text for text in instructions if text.strip().startswith("TOC "))
        self.assertIn('\\f Z \\l "1-2"', toc)
        self.assertNotIn("\\o", toc)
        self.assertNotIn("\\u", toc)
        marked = [text for text in instructions if text.strip().startswith("TC ")]
        for marker in ("LISTED", "VISIBLE", "DEEP", "UNNUMBERED", "QUOTED"):
            self.assertEqual(sum(marker in text for text in marked), 1)
        self.assertRegex(next(field for field in marked if "DEEP" in field), r"1\.2\.1\s+DEEP")
        self.assertIn(r'\"title\" & <tag> C:\path', "".join(marked))
        self.assertIn(r'\“curly\”', "".join(marked))
        for paragraph in document.findall(".//w:p", NS):
            text = self.text(paragraph)
            if "HIDDEN" in text or "OMITTED" in text:
                self.assertIsNone(paragraph.find(".//w:instrText", NS))
                style = paragraph.find("w:pPr/w:pStyle", NS).get(W + "val")
                self.assertIn(style, {"Heading2", "ThesisUnnumberedChapter"})
            for run in paragraph.findall("w:r", NS):
                field = run.find("w:instrText", NS)
                if field is not None and (field.text or "").strip().startswith("TC "):
                    # Word 会跳过被隐藏的 TC 域；该域本身没有可见结果。
                    self.assertIsNone(run.find("w:rPr/w:vanish", NS))
        cached = "".join(self.text(para) for para in document.findall(".//w:p", NS)
                         if any(style.get(W + "val", "").startswith("TOC")
                                for style in para.findall("w:pPr/w:pStyle", NS)))
        for marker in ("HIDDEN", "OMITTED", "DEEP"):
            self.assertNotIn(marker, cached)

    def test_anonymous_document_scrubs_identity_and_acknowledgements(self):
        source = METADATA.replace("  degree: bachelor", "  degree: bachelor\n  anonymous: true") + CONTENT
        document, files, _ = self.render("anonymous", source)
        xml = "".join(data.decode() for name, data in files.items() if name.endswith(".xml"))
        for marker in ("AuthIdentityX", "DeptIdentityX", "MajorIdentityX", "StudentIdentityX",
                       "MentorIdentityX", "ClassIdentityX", "ACKIDENTITYX", "浙江财经大学"):
            self.assertNotIn(marker, xml)
        self.assertIn("匿名", self.text(document))
        self.assertEqual(len(document.findall(".//w:drawing", NS)), 3)

    def test_report_omits_statement_and_acknowledgements(self):
        document, _, _ = self.render("report", METADATA.replace("report-style: 0", "report-style: 1") + CONTENT)
        text = self.text(document)
        self.assertNotIn("声明及论文使用的授权", text)
        self.assertNotIn("ACKIDENTITYX", text)
        self.assertIn("专业实践1", text)
        cover_lines = {p.find("w:pPr/w:pStyle", NS).get(W + "val"): self.text(p)
                       for p in document.findall("w:body/w:p", NS) if p.find("w:pPr/w:pStyle", NS) is not None}
        self.assertEqual("".join(cover_lines["ThesisPracticeType"].split()), "本科生专业实践报告")
        self.assertEqual(cover_lines["ThesisPracticeNumber"], "（专业实践1）")

    def test_graduate_front_and_back_matter(self):
        for degree, name in (("master", "硕士"), ("doctor", "博士")):
            with self.subTest(degree=degree):
                document, _, _ = self.render(degree, METADATA.replace("degree: bachelor", f"degree: {degree}") + CONTENT)
                text = self.text(document)
                english = "MASTER DISSERTATION" if degree == "master" else "DOCTOR DISSERTATION"
                self.assertEqual(text.count(english), 2)
                self.assertIn(name + "研究生学位论文原创性声明", text)
                self.assertIn("学位论文使用授权书", text)
                self.assertIn("邮编：310018", text)
                self.assertIn("Word Export Verification", text)
                cover = next(t for t in document.findall("w:body/w:tbl", NS)
                             if t.find("w:tblPr/w:tblCaption[@w:val='Graduate cover fields']", NS) is not None)
                rows = [[self.text(cell) for cell in row.findall("w:tc", NS)] for row in cover.findall("w:tr", NS)]
                # Room for three title lines and a subtitle before Word moves the completion date to page two.
                heights = cover.findall("w:tr/w:trPr/w:trHeight", NS)
                self.assertEqual(len(heights), len(rows))
                self.assertTrue(all(height.get(W + "hRule") == "atLeast" for height in heights))
                self.assertLessEqual(sum(int(height.get(W + "val")) for height in heights), 280 * 20)
                self.assertIn(["作者学号", "StudentIdentityX"], rows)
                self.assertEqual([name for name, _ in rows], ["论文题目", "作者姓名", "作者学号", "专　　业", "所在学院", "指导教师", "完成日期"])
                self.assertIn("11482", text)
                self.assertEqual("答辩组成员" in text, degree == "doctor")
                body = document.find("w:body", NS)
                text_margins = body.findall(".//w:sectPr[w:pgNumType]/w:pgMar", NS)
                self.assertEqual([(m.get(W + "top"), m.get(W + "header")) for m in text_margins],
                                 [("1701", "1134"), ("1701", "1134")])
                back = next(i for i, item in enumerate(body) if "邮编：310018" in self.text(item))
                section = next(s for node in list(body)[back:] for s in node.iter(W + "sectPr"))
                for element, relation in (("headerReference", "rIdZufeReviewHeader"), ("footerReference", "rIdZufeReviewFooter")):
                    self.assertEqual(section.find("w:" + element, NS).get("{" + NS["docrel"] + "}id"), relation)

    def test_blind_doctoral_cover_and_declarations(self):
        source = METADATA.replace("degree: bachelor", 'degree: doctor\n  anonymous: true\n  defense-committee: ["ReviewerIdentityA"]')
        document, files, _ = self.render("blind-doctoral", source + CONTENT)
        text = self.text(document)
        for private in ("ReviewerIdentityA", "原创性声明", "使用授权书", "浙江财经大学", "11482", "作者签名", "邮编：310018"):
            self.assertNotIn(private, text)
        self.assertIn("XXXXX", text)
        self.assertNotIn(b"ReviewerIdentityA", b"".join(data for name, data in files.items() if name.endswith(".xml")))


    def test_starter_preserves_algorithms_code_fonts_and_pdf_illustration(self):
        for name in ("article", "assets"):
            shutil.copytree(ROOT / name, self.workspace / name, dirs_exist_ok=True)
        document, files, _ = self.render("starter", (ROOT / "index.qmd").read_text())
        text = self.text(document)
        for expected in ("算法 1", "代码 A.1", "代码 A.2", "代码 A.3", "Require:", "Ensure:",
                         "for ", "end for", "public class MeanExample", "std::cout", "print(mean)",
                         "垚瑄", "楷体示例", "黑体示例", "隶书示例"):
            self.assertIn(expected, text)
        self.assertNotIn("算法 2", text)
        self.assertEqual(len(document.findall(".//w:drawing", NS)), 2)
        self.assertGreaterEqual(len(document.findall(".//m:oMath", NS)), 10)
        styles = {node.get(W + "val") for node in document.findall(".//w:rStyle", NS)}
        self.assertTrue({"ThesisSong", "ThesisKai", "ThesisHei", "ThesisLi"} <= styles)
        self.assertTrue(any(name.startswith("word/media/") for name in files))
        code_tables = [table for table in document.findall(".//w:tbl", NS)
                       if table.find("w:tblPr/w:tblCaption[@w:val='Thesis code']", NS) is not None]
        self.assertEqual([len(table.findall("w:tr", NS)) for table in code_tables], [3, 6, 6, 3])
        for table in code_tables:
            rows = table.findall("w:tr", NS)
            self.assertEqual([self.text(row.find("w:tc", NS)) for row in rows],
                             [str(index) for index in range(1, len(rows) + 1)])
            self.assertIsNotNone(rows[0].find(".//w:tcBorders/w:top", NS))
            self.assertIsNotNone(rows[-1].find(".//w:tcBorders/w:bottom", NS))
        self.assertEqual(len(document.findall(".//w:rStyle[@w:val='ThesisAlgorithmNumber']", NS)), 5)

    def test_latex_table_and_external_listing_remain_editable(self):
        (self.workspace / "external.py").write_text("print('EXTERNALCODE')\n")
        source = METADATA + r"""
# 原生内容

```{=latex}
\begin{tabular}{ll}
\toprule
甲 & 乙 \\
\midrule
LATEXTABLE & 2 \\
\bottomrule
\end{tabular}
\lstinputlisting[style=Python,caption={外部代码}]{external.py}
```
"""
        document, _, _ = self.render("native", source)
        self.assertIn("LATEXTABLE", self.text(document))
        self.assertIn("EXTERNALCODE", self.text(document))
        self.assertEqual(len(self.data_tables(document)), 1)

    def test_images_can_expand_beyond_body_line_height(self):
        styles = ET.fromstring(self.files["word/styles.xml"])
        spacing = styles.find("w:style[@w:styleId='ThesisFigure']/w:pPr/w:spacing", NS)
        self.assertEqual(spacing.get(W + "lineRule"), "atLeast")
        for paragraph in self.document.findall(".//w:p", NS):
            if paragraph.find(".//w:drawing", NS) is not None:
                style = paragraph.find("w:pPr/w:pStyle", NS)
                self.assertIn(style.get(W + "val"), {"ThesisLogo", "ThesisFigure"})

    def test_table_captions_do_not_use_figure_spacing(self):
        captions = {"正文表格": "TableCaption", "附录甲表格": "TableCaption", "正文图片": "ImageCaption"}
        for title, expected_style in captions.items():
            paragraph = next(p for p in self.document.findall(".//w:p", NS) if title in self.text(p))
            self.assertEqual(paragraph.find("w:pPr/w:pStyle", NS).get(W + "val"), expected_style)

    def test_multiline_captions_stay_whole_with_their_objects(self):
        source = (ROOT / "tests/fixtures/docx-pagination.qmd").read_text(encoding="utf-8")
        document, files, _ = self.render("multiline-captions", source)
        styles = ET.fromstring(files["word/styles.xml"])
        for title, identifier in (("图题第一行", "ImageCaption"), ("表题第一行", "TableCaption")):
            paragraph = next(p for p in document.findall(".//w:p", NS) if title in self.text(p))
            self.assertEqual(len(paragraph.findall(".//w:br", NS)), 3)
            self.assertEqual(paragraph.find("w:pPr/w:pStyle", NS).get(W + "val"), identifier)
            keep = styles.find(f"w:style[@w:styleId='{identifier}']/w:pPr/w:keepLines", NS)
            self.assertEqual(keep.get(W + "val"), "1")
        for identifier in ("TableCaption", "ThesisFigure"):
            keep = styles.find(f"w:style[@w:styleId='{identifier}']/w:pPr/w:keepNext", NS)
            self.assertEqual(keep.get(W + "val"), "1")

    def test_math_boundary_fixture_keeps_native_shapes_and_page_constraints(self):
        source = (ROOT / "tests/fixtures/docx-math.qmd").read_text(encoding="utf-8")
        document, files, _ = self.render("math-boundaries", source)
        self.assertEqual(len(document.findall(".//m:oMathPara", NS)), 11)
        unnumbered = document.findall("w:body/w:p[m:oMathPara]", NS)
        self.assertEqual(len(unnumbered), 1)
        self.assertEqual(unnumbered[0].find("w:pPr/w:pStyle", NS).get(W + "val"), "ThesisEquation")
        for shape in ("m:f", "m:rad", "m:nary", "m:m", "m:eqArr"):
            self.assertIsNotNone(document.find(".//" + shape, NS), shape)
        for index in range(1, 11):
            self.assertIn(f"AFTER{index:02}", self.text(document))
        equations = [table for table in document.findall(".//w:tbl", NS)
                     if table.find("w:tblPr/w:tblCaption[@w:val='Thesis equation']", NS) is not None]
        self.assertEqual(len(equations), 10)
        for table in equations:
            self.assertIsNotNone(table.find("w:tr/w:trPr/w:cantSplit", NS))
        styles = ET.fromstring(files["word/styles.xml"])
        equation_style = styles.find("w:style[@w:styleId='ThesisEquation']", NS)
        self.assertGreaterEqual(int(equation_style.find("w:pPr/w:spacing", NS).get(W + "after")), 100)
        self.assertEqual(equation_style.find("w:pPr/w:keepLines", NS).get(W + "val"), "1")

    def test_unconvertible_math_fails_instead_of_becoming_literal_tex(self):
        for name, content in (("inline-unknown", r"正文 $\notacommand{x}$。"),
                              ("display-cancel", r"$$\cancelto{0}{x}+y$$ {#eq-cancel}")):
            with self.subTest(name=name):
                log = self.render(name, METADATA + "\n# 正文\n\n" + content + "\n", succeeds=False)
                self.assertIn("cannot convert math to an editable Word equation", log)

    def test_cover_layout_does_not_inherit_data_table_borders(self):
        styles = ET.fromstring(self.files["word/styles.xml"])
        table_style = styles.find("w:style[@w:styleId='ThesisTableStyle']", NS)
        self.assertNotEqual(table_style.get(W + "default"), "1")
        # Cover title and field tables stay distinct, with six underlined values.
        covers = [table for table in self.document.findall(".//w:tbl", NS)
                  if (table.find("w:tblPr/w:tblCaption", NS) is not None
                      and table.find("w:tblPr/w:tblCaption", NS).get(W + "val", "").startswith("Thesis cover"))]
        self.assertEqual(len(covers), 2)
        self.assertEqual(len(covers[1].findall("w:tr", NS)), 6)
        self.assertEqual(len(covers[1].findall(".//w:tcBorders/w:bottom", NS)), 6)

    def test_body_and_unnumbered_chapters_use_distinct_typography(self):
        styles = ET.fromstring(self.files["word/styles.xml"])
        body = styles.find("w:style[@w:styleId='BodyText']", NS)
        self.assertEqual(body.find("w:rPr/w:sz", NS).get(W + "val"), "24")
        self.assertEqual(body.find("w:pPr/w:spacing", NS).get(W + "line"), "400")
        self.assertEqual(body.find("w:pPr/w:ind", NS).get(W + "firstLine"), "480")
        for identifier in ("Heading1", "ThesisUnnumberedChapter"):
            style = styles.find(f"w:style[@w:styleId='{identifier}']", NS)
            self.assertEqual(style.find("w:rPr/w:b", NS).get(W + "val"), "0")
            self.assertEqual(style.find("w:rPr/w:sz", NS).get(W + "val"), "32")
            self.assertEqual(style.find("w:pPr/w:pageBreakBefore", NS).get(W + "val"), "1")
        for identifier in ("Heading2", "Heading3"):
            spacing = styles.find(f"w:style[@w:styleId='{identifier}']/w:pPr/w:spacing", NS)
            for side in ("before", "after"):
                self.assertEqual(spacing.get(W + side), "312")

    def test_graduate_body_uses_the_school_layout(self):
        continuation = '\n::: {custom-style="Graduate Table Caption"}\n续[@tbl-first]　正文表格\n:::\n'
        document, files, _ = self.render("graduate-layout", METADATA.replace("degree: bachelor", "degree: master") + CONTENT + continuation)
        styles = ET.fromstring(files["word/styles.xml"])

        def prop(style, path, attr="val"):
            return styles.find(f"w:style[@w:styleId='{style}']/{path}", NS).get(W + attr)

        self.assertEqual(prop("GraduateHeading1", "w:pPr/w:spacing", "line"), "480")
        self.assertEqual(prop("GraduateAbstractHeadingEN", "w:pPr/w:pageBreakBefore"), "1")
        for unit, value in (("beforeLines", "200"), ("afterLines", "100"), ("line", "480"),
                            ("before", "480"), ("after", "240")):
            self.assertEqual(prop("GraduateAbstractHeadingEN", "w:pPr/w:spacing", unit), value)
        self.assertEqual(prop("GraduateHeading2", "w:pPr/w:jc"), "center")
        self.assertEqual(prop("GraduateHeading3", "w:pPr/w:ind", "firstLine"), "480")
        self.assertEqual(prop("GraduateImageCaption", "w:rPr/w:rFonts", "eastAsia"), "SimSun")
        self.assertEqual(prop("GraduateImageCaption", "w:rPr/w:sz"), "21")
        for side in ("top", "bottom"):
            self.assertEqual(prop("GraduateTableStyle", "w:tblPr/w:tblBorders/w:" + side, "sz"), "12")
        body = document.find("w:body", NS)
        for fmt in ("upperRoman", "decimal"):
            section = next(s for s in body.findall(".//w:sectPr", NS) if s.find(f"w:pgNumType[@w:fmt='{fmt}']", NS) is not None)
            self.assertEqual(section.find("w:footnotePr/w:numFmt", NS).get(W + "val"), "decimalEnclosedCircle")
            self.assertEqual(section.find("w:footnotePr/w:numRestart", NS).get(W + "val"), "eachPage")
            margins = section.find("w:pgMar", NS)
            self.assertEqual([margins.get(W + attr) for attr in ("top", "bottom", "left", "right")],
                             ["1701", "1134", "1701", "1701"])
        paragraphs = body.findall(".//w:p", NS)
        english = next(i for i, p in enumerate(paragraphs) if self.text(p) == "ABSTRACT")
        self.assertIsNotNone(paragraphs[english].find("w:pPr/w:pStyle[@w:val='GraduateAbstractHeadingEN']", NS))
        self.assertIsNone(paragraphs[english - 1].find(".//w:br[@w:type='page']", NS))
        entries = [node.text for node in document.findall(".//w:instrText", NS) if (node.text or "").strip().startswith("TC ")]
        self.assertTrue(entries)
        self.assertFalse(any("Abstract" in entry or "摘" in entry for entry in entries))
        continued = next(p for p in paragraphs if self.text(p).startswith("续表"))
        self.assertIn("1-1", self.text(continued))
        self.assertEqual(continued.find("w:hyperlink", NS).get(W + "anchor"), "tbl-first")
        notes = ET.fromstring(files["word/footnotes.xml"])
        note = next(p for p in notes.findall(".//w:p", NS) if "FOOTNOTEMARK" in self.text(p))
        self.assertIsNotNone(note.find(".//w:footnoteRef", NS))
        self.assertIsNotNone(note.find("w:pPr/w:pStyle[@w:val='FootnoteText']", NS))
        self.assertEqual(prop("FootnoteText", "w:rPr/w:sz"), "21")
        self.assertIn("1-1", self.text(document))
        self.assertIsNotNone(document.find(".//w:tblStyle[@w:val='GraduateTableStyle']", NS))

    def test_unsupported_raw_content_fails_instead_of_disappearing(self):
        log = self.render("unsupported", METADATA + "\n# 正文\n\n```{=latex}\n\\unknowncommand{MUSTNOTDISAPPEAR}\n```\n", succeeds=False)
        self.assertIn("unsupported LaTeX", log)
        self.assertIn("unknowncommand", log)

    def test_pdf_only_content_is_not_converted_for_word(self):
        source = METADATA + "\n# 正文\n\n::: {.content-visible when-format=pdf}\n```{=latex}\n\\unknowncommand{PDFONLY}\n```\n:::\n\nWORDCONTENT\n"
        document, _, _ = self.render("conditional", source)
        self.assertIn("WORDCONTENT", self.text(document))
        self.assertNotIn("PDFONLY", self.text(document))

    def test_toc_can_be_disabled(self):
        source = METADATA.replace("  degree: bachelor", "  degree: bachelor\n  docx-toc: false") + CONTENT
        document, _, _ = self.render("no-toc", source)
        fields = "".join(node.text or "" for node in document.findall(".//w:instrText", NS))
        self.assertNotIn("TOC", fields)

    def test_duplicate_sections_and_invalid_metadata_are_rejected(self):
        log = self.render("duplicate", METADATA + CONTENT + "\n::: {.abstract-cn}\n重复摘要\n:::\n", succeeds=False)
        self.assertIn("only one .abstract-cn", log)
        log = self.render("invalid", METADATA.replace("degree: bachelor", "degree: unknown") + CONTENT, succeeds=False)
        self.assertIn("degree must be", log)


if __name__ == "__main__":
    unittest.main()
