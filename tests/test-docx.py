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
        shutil.copy(ROOT / "_extensions/zufe-thesis/pdf/zufe-quarto-assets/InitFile/schoolLogo.png",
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
        self.assertIn("Alpha; Beta", text)
        self.assertIn("2026年10月", text)
        self.assertIn("声明及论文使用的授权", text)

    def test_block_quotes_keep_nested_indentation_and_native_inline_formatting(self):
        source = """# 引用与正文

外部前段 Ordinary prose.

> 外层一 **bold** and [link](https://example.org).
>
> 外层二 Second paragraph.
>
> > 内层一 *italic*.
> >
> > 内层二 Nested paragraph.
>
> 外层末 Back to outer.

外部后段 Ordinary prose.

> 单段 An independent quotation.
"""
        document, files, _ = self.render("block-quotes", METADATA + source)
        paragraphs = {self.text(p).split()[0]: p for p in document.findall("w:body/w:p", NS)
                      if self.text(p).strip()}
        expected = {"外层一": "BlockTextFirst", "外层二": "BlockText", "内层一": "BlockText2First",
                    "内层二": "BlockText2Last", "外层末": "BlockTextLast", "单段": "BlockTextOnly"}
        styles = ET.fromstring(files["word/styles.xml"])
        for marker, style_id in expected.items():
            with self.subTest(marker=marker):
                paragraph = paragraphs[marker]
                self.assertEqual(paragraph.find("w:pPr/w:pStyle", NS).get(W + "val"), style_id)
                props = styles.find(f"w:style[@w:styleId='{style_id}']/w:pPr", NS)
                indent = props.find("w:ind", NS)
                margin = "1124" if marker.startswith("内层") else "598"
                self.assertEqual([indent.get(W + a) for a in ("left", "right", "firstLine")],
                                 [margin, margin, "0"])
                spacing = props.find("w:spacing", NS)
                before, after = {"外层一": (259, 0), "外层二": (100, 0), "内层一": (259, 0),
                                 "内层二": (50, 259), "外层末": (100, 259), "单段": (259, 259)}[marker]
                self.assertEqual((int(spacing.get(W + "before")), int(spacing.get(W + "after"))),
                                 (before, after))
                self.assertIsNone(paragraph.find("w:pPr/w:numPr", NS))
        self.assertIsNotNone(paragraphs["外层一"].find("w:hyperlink", NS))
        self.assertIsNotNone(paragraphs["外层一"].find(".//w:rPr/w:b", NS))
        self.assertIsNotNone(paragraphs["内层一"].find(".//w:rPr/w:i", NS))
        for key in ("外部前段", "外部后段"):
            self.assertNotIn("BlockText", paragraphs[key].find("w:pPr/w:pStyle", NS).get(W + "val"))

    def test_abstract_titles_and_subtitles_precede_their_label(self):
        metadata = METADATA.replace("  title-en:", "  subtitle: 中文副标题\n  subtitle-en: English Subtitle\n  title-en:")
        with_subtitle, _, _ = self.render("abstract-subtitles", metadata + CONTENT)
        for document, titles in (
            (self.document, ("Word导出验证", "Word Export Verification")),
            (with_subtitle, ("—中文副标题", "—English Subtitle")),
        ):
            paragraphs = document.findall("w:body/w:p", NS)
            for marker, title in zip(("ABSTRACTCN", "ABSTRACTEN"), titles):
                i = next(i for i, p in enumerate(paragraphs) if marker in self.text(p))
                preceding = [self.text(p) for p in paragraphs[:i] if self.text(p)]
                self.assertEqual(preceding[-1], title)
        graduate, _, _ = self.render("graduate-subtitles", metadata.replace("degree: bachelor", "degree: master") + CONTENT)
        for document, count in ((with_subtitle, 3), (graduate, 5)):
            subtitles = [p for p in document.iter(W + "p")
                         if self.text(p).endswith(("中文副标题", "English Subtitle"))]
            self.assertEqual(len(subtitles), count)
            for paragraph in subtitles:
                dash = paragraph.find("w:r", NS)
                self.assertEqual(self.text(dash), "—")
                self.assertEqual(self.text(paragraph), "—中文副标题" if "中文" in self.text(paragraph) else "—English Subtitle")
                fonts = dash.find("w:rPr/w:rFonts", NS)
                self.assertEqual({fonts.get(W + name) for name in ("ascii", "hAnsi", "eastAsia")}, {"Times New Roman"})
                self.assertEqual(dash.find("w:rPr/w:w", NS).get(W + "val"), "150")

    def test_contents_heading_is_centered_and_independent_of_toc_fields(self):
        heading = next(p for p in self.document.findall("w:body/w:p", NS)
                       if "".join(self.text(p).split()) == "目录")
        identifier = heading.find("w:pPr/w:pStyle", NS).get(W + "val")
        styles = ET.fromstring(self.files["word/styles.xml"])
        style = styles.find(f"w:style[@w:styleId='{identifier}']", NS)
        self.assertEqual(style.find("w:pPr/w:jc", NS).get(W + "val"), "center")
        self.assertEqual(style.find("w:rPr/w:sz", NS).get(W + "val"), "32")
        self.assertIsNone(heading.find(".//w:fldChar", NS))

    def test_graduate_english_bibliography(self):
        source = METADATA.replace("bibliography: references.bib", "bibliography: journal.bib")
        (self.workspace / "journal.bib").write_bytes((ROOT / "tests/fixtures/references.bib").read_bytes())
        source += "\n# 正文\n\n交叉验证 [@journal1990; @zhang2024; @knuth1984]。\n"
        for degree in ("master", "bachelor"):
            doc, _, _ = self.render("journal-" + degree, source.replace("degree: bachelor", "degree: " + degree))
            self.assertIn("Jensen M C", self.text(doc))
            italics = "".join(self.text(run) for run in doc.findall(".//w:r", NS)
                              if run.find("w:rPr/w:i", NS) is not None)
            self.assertNotIn("Journal of Political Economy", italics)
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
        anchors = self.document.findall(".//w:r[w:footnoteReference]", NS)
        self.assertEqual(len(anchors), 1)
        anchor = anchors[0].find("w:footnoteReference", NS)
        self.assertIn(anchor.get(W + "customMarkFollows"), (None, "0", "false", "off"))
        annotation = notes.find(f"w:footnote[@w:id='{anchor.get(W + 'id')}']", NS)
        note = next(p for p in annotation.findall("w:p", NS) if "FOOTNOTEMARK" in self.text(p))
        self.assertIsNotNone(note.find("w:pPr/w:pStyle[@w:val='FootnoteText']", NS))
        styles = ET.fromstring(self.files["word/styles.xml"])
        for marker in (anchors[0], note.find("w:r[w:footnoteRef]", NS)):
            style_id = marker.find("w:rPr/w:rStyle", NS).get(W + "val")
            position = styles.find(f"w:style[@w:styleId='{style_id}']/w:rPr/w:vertAlign", NS)
            self.assertEqual(position.get(W + "val"), "superscript")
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

    def test_cross_reference_spaces_follow_the_surrounding_prose(self):
        source = CONTENT.replace("BODYSECOND 参见", """
见 @fig-first 所示。**根据** @tbl-first 所列数据，代入
@eq-first 可知。

See @fig-first for the diagram. A normal [link](https://example.org) stays spaced.

[参见](https://example.org) @tbl-first [所列](https://example.org)。

BODYSECOND 参见""")
        document, _, _ = self.render("cross-reference-spacing", METADATA + source)
        paragraphs = [self.text(p) for p in document.findall(".//w:p", NS)]
        chinese = next(p for p in paragraphs if p.startswith("见"))
        english = next(p for p in paragraphs if p.startswith("See "))
        self.assertEqual(chinese, "见图1.1所示。根据表1.1所列数据，代入式1.1可知。")
        self.assertEqual(english, "See 图1.1 for the diagram. A normal link stays spaced.")
        self.assertIn("参见表1.1所列。", paragraphs)

    def test_many_references_and_code_lines_keep_their_content(self):
        lines = [f"print('NO{i:04d} 中文 # & <x>')" for i in range(1000)]
        body = ("# 压力测试\n\n" + "参见 @fig-one。\n\n" * 1200
                + "![唯一目标](figure.png){#fig-one}\n\n```python\n" + "\n".join(lines) + "\n```\n")
        document, _, _ = self.render("many-references", METADATA + body)
        references = [field for field in document.iter(W + "fldSimple")
                      if field.get(W + "instr").strip().startswith("REF ")]
        self.assertEqual(len(references), 1200)
        self.assertEqual({self.text(field) for field in references}, {"1.1"})
        targets = {field.get(W + "instr").split()[1] for field in references}
        self.assertEqual(len(targets), 1)
        self.assertEqual(sum(mark.get(W + "name") in targets for mark in document.iter(W + "bookmarkStart")), 1)
        code = next(table for table in document.iter(W + "tbl")
                    if table.find("w:tblPr/w:tblCaption[@w:val='Thesis code']", NS) is not None)
        self.assertEqual([[self.text(cell) for cell in row.findall("w:tc", NS)] for row in code.findall("w:tr", NS)],
                         [[str(i), line] for i, line in enumerate(lines, 1)])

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
        # The displayed reference reads just the number bookmarked in its caption.
        marked = {}
        for paragraph in self.document.iter(W + "p"):
            for bookmark in paragraph.findall("w:bookmarkStart", NS):
                name = bookmark.get(W + "name")
                if not name.startswith("_Zufe"):
                    continue
                fields = paragraph.findall("w:fldSimple", NS)
                marked[name] = tuple(self.text(f) for f in fields)
        self.assertEqual(len(marked), 8)
        refs = [f for f in self.document.iter(W + "fldSimple")
                if f.get(W + "instr").strip().startswith("REF ")]
        self.assertEqual(len(refs), 9)
        for ref in refs:
            instruction, name, switch = ref.get(W + "instr").split()
            self.assertEqual(switch, r"\h")
            chapter, counter = marked[name]
            self.assertEqual(self.text(ref), chapter + ("." if chapter.isdigit() else "") + counter)

    def test_word_uses_native_caption_sequences_and_forward_references(self):
        body = CONTENT.replace("BODYFIRST", "前引 @fig-second、@tbl-first、@eq-first、@fig-next。\n\nBODYFIRST")
        body = body.replace("| 项目 |", "![第二幅图](figure.png){#fig-second width=25mm}\n\n| 项目 |")
        body = body.replace("BODYSECOND", "![下一章图片](figure.png){#fig-next width=25mm}\n\nBODYSECOND")
        doc, files, _ = self.render("forward-captions", METADATA + body)
        fields = list(doc.iter(W + "fldSimple"))
        sequences = [(f.get(W + "instr").split(), self.text(f)) for f in fields
                     if f.get(W + "instr").strip().startswith("SEQ ")]
        self.assertEqual([value for words, value in sequences if words == ["SEQ", "图", r"\s", "1"]],
                         ["1", "2", "1", "1", "1"])
        for label in ("图", "表", "式"):
            resets = [value for words, value in sequences if words == ["SEQ", label, r"\r", "0", r"\h"]]
            self.assertEqual(resets, ["", ""])
        chapter_marks = [self.text(run) for run in doc.iter(W + "r")
                         if run.find("w:rPr/w:rStyle[@w:val='ThesisChapterNumber']", NS) is not None]
        self.assertEqual(chapter_marks, ["1", "2", "A", "B"])
        forward = next(p for p in doc.iter(W + "p") if self.text(p).startswith("前引"))
        self.assertEqual([self.text(f) for f in forward.findall("w:fldSimple", NS)], ["1.2", "1.1", "1.1", "2.1"])
        labels = ET.fromstring(files["word/settings.xml"]).findall("w:captions/w:caption", NS)
        self.assertEqual({label.get(W + "name"): label.get(W + "pos") for label in labels},
                         {"图": "below", "表": "above", "式": "below"})

    def test_word_panel_letters_remain_linked_to_the_parent_caption(self):
        source = """
# 测试

见 @fig-pair、@fig-left、@fig-right。

::: {#fig-pair layout-ncol=2}

![左图](figure.png){#fig-left}

![右图](figure.png){#fig-right}

成组图片
:::
"""
        document, _, _ = self.render("panel-captions", METADATA + source)
        fields = list(document.iter(W + "fldSimple"))
        panels = [field for field in fields if "SEQ ZufePart" in field.get(W + "instr")]
        self.assertEqual([self.text(field) for field in panels], ["a", "b"])
        self.assertEqual(panels[0].get(W + "instr"), panels[1].get(W + "instr"))
        self.assertEqual(sum("SEQ 图" in field.get(W + "instr") for field in fields), 1)
        forward = next(p for p in document.iter(W + "p") if self.text(p).startswith("见"))
        self.assertEqual([self.text(f) for f in forward.findall("w:fldSimple", NS)],
                         ["1.1", "1.1", "a", "1.1", "b"])

    def test_word_preserves_document_wide_and_literal_quarto_labels(self):
        metadata = METADATA.replace("bibliography:", "crossref:\n  chapters: false\n  eq-labels: alpha a\nbibliography:")
        document, _, _ = self.render("custom-caption-labels", metadata + CONTENT)
        codes = [f.get(W + "instr").strip() for f in document.iter(W + "fldSimple")]
        self.assertEqual(codes.count("SEQ 图"), 3)
        self.assertFalse(any(code.startswith("SEQ 图 ") for code in codes))
        equations = [table for table in document.iter(W + "tbl")
                     if table.find("w:tblPr/w:tblCaption[@w:val='Thesis equation']", NS) is not None]
        self.assertEqual([self.text(table) for table in equations], ["(a)", "(b)", "(c)"])

    def test_word_layout_styles_and_fields(self):
        sizes = self.document.findall(".//w:sectPr/w:pgSz", NS)
        self.assertTrue(sizes)
        self.assertTrue(all(size.get(W + "w") == "11906" for size in sizes))
        fields = "".join(node.text or "" for node in self.document.findall(".//w:instrText", NS))
        self.assertIn('TOC \\o "1-3"', fields)
        numbering = self.document.findall(".//w:sectPr/w:pgNumType", NS)
        self.assertEqual([node.get(W + "fmt") for node in numbering], ["upperRoman", "decimal"])
        text_margins = self.document.findall(".//w:sectPr[w:pgNumType]/w:pgMar", NS)
        self.assertEqual([m.get(W + "header") for m in text_margins], ["1492", "1492"])
        styles = ET.fromstring(self.files["word/styles.xml"])
        body = styles.find("w:style[@w:styleId='BodyText']/w:rPr/w:rFonts", NS)
        self.assertEqual(body.get(W + "eastAsia"), "SimSun")
        for relationship in ET.fromstring(self.files["word/_rels/document.xml.rels"]):
            if relationship.get("TargetMode") != "External":
                self.assertIn("word/" + relationship.get("Target"), self.files)

    def test_two_han_character_chapters_in_body_and_contents(self):
        doc, _, _ = self.render("short-chapters", METADATA + """
# 引言 {#sec-intro}

## 背景

# 方法论

# A股

# 旧&nbsp;&nbsp;稿

::: {.thesis-conclusion title="结语"}
正文。
:::
""")
        text = self.text(doc)
        for title in ("引" + "\u00a0" * 4 + "言", "背景", "方法论", "A股", "旧\u00a0\u00a0稿", "结语"):
            self.assertEqual(text.count(title), 2, title)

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
            reference = entry.find("w:fldSimple", NS)
            self.assertIsNotNone(reference)
            self.assertIn(" PAGEREF " + link.get(W + "anchor") + " ", reference.get(W + "instr"))
        instructions = [n.text or "" for n in self.document.findall(".//w:instrText", NS)]
        self.assertFalse(any(code.strip().startswith("TC ") for code in instructions))
        toc = "".join(self.text(entry) for entry in entries)
        self.assertIn("附录A", toc)
        self.assertNotIn("3. 附录", toc)
        self.assertIn("摘    要", toc)
        self.assertIn("Abstract", toc)
        self.assertIn("DOCPROPERTY", self.files["word/header1.xml"].decode())
        self.assertIn("浙江财经大学本科生毕业论文（设计）", self.files["docProps/custom.xml"].decode())

    def test_deep_headings_keep_links_and_run_in_without_joining_the_toc(self):
        source = METADATA + """
# 章
## 节
### 小节

参见 @sec-four、@sec-five、@sec-six。

#### 四级标题 {#sec-four}

四级正文。

##### 2026 五级标题 {#sec-five}

五级正文有 **强调** 和脚注。[^n]

[^n]: 原生脚注正文。

###### 六级标题 {#sec-six}

六级正文含 $x^2$。
"""
        doc, files, _ = self.render("deep-headings", source)
        styles = ET.fromstring(files["word/styles.xml"])
        spacing = styles.find("w:style[@w:styleId='ThesisRunInBody']/w:pPr/w:spacing", NS)
        self.assertEqual(spacing.get(W + "lineRule"), "exact")
        paragraphs = doc.findall(".//w:p", NS)
        bookmarks = {n.get(W + "name") for n in doc.findall(".//w:bookmarkStart", NS)}
        links = {n.get(W + "anchor") for n in doc.findall(".//w:hyperlink", NS)}
        for target in ("sec-four", "sec-five", "sec-six"):
            self.assertIn(target, bookmarks & links)
        for level, text in ((4, "四级标题"), (5, "2026 五级标题"), (6, "六级标题")):
            style = f"Heading{level}"
            index, heading = next((i, p) for i, p in enumerate(paragraphs)
                                  if p.find(f"w:pPr/w:pStyle[@w:val='{style}']", NS) is not None)
            self.assertEqual(self.text(heading).strip(), text)
            self.assertEqual(self.text(doc).count(text), 1)  # default TOC stops at H3
            props = styles.find(f"w:style[@w:styleId='{style}']", NS)
            self.assertEqual(props.find("w:rPr/w:rFonts", NS).get(W + "eastAsia"), "SimSun")
            self.assertEqual(props.find("w:rPr/w:color", NS).get(W + "val"), "000000")
            self.assertEqual(props.find("w:rPr/w:i", NS).get(W + "val"), "0")
            self.assertEqual(props.find("w:pPr/w:ind", NS).get(W + "firstLine"), "480" if level == 6 else "0")
            separator = heading.find("w:pPr/w:rPr/w:specVanish", NS)
            self.assertEqual(separator is not None, level > 4)
            if level > 4:
                self.assertTrue(self.text(heading).endswith("\u2003"))
                self.assertEqual(paragraphs[index + 1].find("w:pPr/w:pStyle", NS).get(W + "val"), "ThesisRunInBody")
        self.assertIn("原生脚注正文", self.text(ET.fromstring(files["word/footnotes.xml"])))
        self.assertIsNotNone(doc.find(".//m:oMath", NS))

    def test_deep_headings_preserve_rich_content_and_non_prose_followers(self):
        source = METADATA + r"""
# 章
## 节
### 小节
#### 四级
##### [来源](https://example.org/source) {#sec-linked}

保留链接。

###### 六级列表

1. 第一项
2. 第二项

##### 含分式的正文

保留高公式 $\dfrac{a}{b}$ 的分母。

##### 接下来是另一个标题
###### 未列出 {.unlisted}

末段。
"""
        doc, files, _ = self.render("deep-blocks", source)
        self.assertIn(b'https://example.org/source', files["word/_rels/document.xml.rels"])
        self.assertIn("第一项", self.text(doc))
        self.assertIsNotNone(doc.find(".//w:pStyle[@w:val='BodyTextMath']", NS))
        self.assertIsNotNone(doc.find(".//m:den", NS))
        self.assertEqual(len(doc.findall(".//w:specVanish", NS)), 1)
        self.assertIsNotNone(doc.find(".//w:pStyle[@w:val='ThesisUnlistedHeading6']", NS))

    def test_deep_toc_copies_text_without_duplicating_anchors_or_prose(self):
        source = METADATA.replace("bibliography:", "toc-depth: 6\nbibliography:") + """
# 章
## 节
### 小节
#### 四级
##### 带[**标签**]{#my-anchor}的标题

五级正文。

###### 六级标题

六级正文。跳到[这里](#my-anchor)。
"""
        doc, _, _ = self.render("deep-toc", source)
        self.assertEqual(len(doc.findall(".//w:bookmarkStart[@w:name='my-anchor']", NS)), 1)
        self.assertIsNotNone(doc.find(".//w:hyperlink[@w:anchor='my-anchor']", NS))
        text = self.text(doc)
        for title in ("带标签的标题", "六级标题"):
            self.assertEqual(text.count(title), 2)
        for body in ("五级正文", "六级正文"):
            self.assertEqual(text.count(body), 1)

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
        self.assertIn(r'\o "1-2"', toc)
        self.assertIn(r'\t "Thesis Unnumbered Chapter,1"', toc)
        self.assertFalse(any(field.strip().startswith("TC ") for field in instructions))
        cached = []
        for paragraph in document.findall(".//w:p", NS):
            style = paragraph.find("w:pPr/w:pStyle", NS)
            if style is None:
                continue
            name = style.get(W + "val")
            text = self.text(paragraph)
            if "HIDDEN" in text:
                self.assertEqual(name, "ThesisUnlistedHeading2")
            if "OMITTED" in text:
                self.assertEqual(name, "ThesisUnlistedChapter")
            if name in {"TOC1", "TOC2"}:
                cached.append(text)
        entries = "".join(cached)
        for marker in ("LISTED", "VISIBLE", "UNNUMBERED", "QUOTED"):
            self.assertEqual(sum(marker in text for text in cached), 1)
        for marker in ("HIDDEN", "OMITTED", "DEEP"):
            self.assertNotIn(marker, entries)
        self.assertIn(r'"title" & <tag> C:\path', entries)
        self.assertIn("“curly”", entries)

    def test_unnumbered_numeric_title_and_user_attributes_survive_toc_generation(self):
        source = METADATA.replace("bibliography:", "number-sections: false\nbibliography:") + """
# 42**加粗短语**量化 {#zufe_toc_1}

::: {#zufe-word-toc toc-depth=2}
重点正文 <!-- TODO: PRIVATE --> 结尾
:::

::: {toc-title="伪标题"}
:::
"""
        doc, files, _ = self.render("numeric-title", source)
        self.assertEqual(self.text(doc).count("42加粗短语量化"), 2)
        self.assertEqual(self.text(doc).count("重点正文"), 1)
        self.assertIn("结尾", self.text(doc))
        self.assertNotIn(b"PRIVATE", files["word/document.xml"])
        self.assertNotIn("伪标题", self.text(doc))
        names = [mark.get(W + "name") for mark in doc.iter(W + "bookmarkStart")]
        self.assertEqual(names.count("zufe_toc_1"), 1)
        self.assertEqual(len(names), len(set(names)))

    def test_anonymous_document_scrubs_identity_and_acknowledgements(self):
        source = METADATA.replace("  degree: bachelor", "  degree: bachelor\n  anonymous: true") + CONTENT
        document, files, _ = self.render("anonymous", source)
        xml = "".join(data.decode() for name, data in files.items() if name.endswith(".xml"))
        for marker in ("AuthIdentityX", "DeptIdentityX", "MajorIdentityX", "StudentIdentityX",
                       "MentorIdentityX", "ClassIdentityX", "ACKIDENTITYX", "浙江财经大学"):
            self.assertNotIn(marker, xml)
        self.assertIn("匿名", self.text(document))
        self.assertEqual(len(document.findall(".//w:drawing", NS)), 4)
        self.assertIn((ROOT / "_extensions/zufe-thesis/pdf/zufe-quarto-assets/InitFile/anonyLogo.png").read_bytes(), files.values())

    def test_bachelor_cover_centers_the_printed_parenthesis(self):
        heading = next(p for p in self.document.findall("w:body/w:p", NS)
                       if p.find("w:pPr/w:pStyle[@w:val='ThesisCoverType']", NS) is not None)
        self.assertEqual("".join(self.text(heading).split()), "本科生毕业论文（设计）")
        styles = ET.fromstring(self.files["word/styles.xml"])
        layout = styles.find("w:style[@w:styleId='ThesisCoverType']/w:pPr", NS)
        self.assertEqual(layout.find("w:jc", NS).get(W + "val"), "center")
        # Centering the character advances alone leaves the visible text 7 pt left.
        indent = layout.find("w:ind", NS)
        shift_twips = (int(indent.get(W + "left", 0)) - int(indent.get(W + "right", 0))) / 2
        self.assertEqual(shift_twips, 7 * 20)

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

    def graduate_cover_rows(self, document):
        fields = next(
            table for table in document.iter(W + "tbl")
            if table.find("w:tblPr/w:tblCaption[@w:val='Graduate cover fields']", NS) is not None)
        self.assertEqual(fields.find("w:tblPr/w:jc", NS).get(W + "val"), "center")
        columns = [int(col.get(W + "w")) for col in fields.findall("w:tblGrid/w:gridCol", NS)]
        self.assertEqual(columns, [1474, 4762])
        rows = fields.findall("w:tr", NS)
        for row in rows:
            self.assertEqual([int(cell.get(W + "w")) for cell in row.findall("w:tc/w:tcPr/w:tcW", NS)], columns)
        title_cell = rows[0].findall("w:tc", NS)[1]
        paragraphs = title_cell.findall("w:p", NS)
        style_ids = [p.find("w:pPr/w:pStyle", NS).get(W + "val") for p in paragraphs]
        self.assertIn(style_ids, (["GraduateFieldValue"], ["GraduateCoverTitle", "GraduateCoverSubtitle"]))
        styles = ET.fromstring(self.files["word/styles.xml"])
        for identifier in style_ids:
            style = styles.find(f"w:style[@w:styleId='{identifier}']/w:pPr", NS)
            indent = style.find("w:ind", NS)
            self.assertTrue(all(int(indent.get(W + side, 0)) == 0 for side in ("firstLine", "left", "right")))
            self.assertEqual(style.find("w:jc", NS).get(W + "val"), "center")
        self.assertIsNotNone(style.find("w:pBdr/w:bottom", NS))
        return rows

    def test_graduate_front_and_back_matter(self):
        for degree, name in (("master", "硕士"), ("doctor", "博士")):
            with self.subTest(degree=degree):
                document, _, _ = self.render(degree, METADATA.replace("degree: bachelor", f"degree: {degree}") + CONTENT)
                text = self.text(document)
                english = "MASTERTHESIS" if degree == "master" else "DOCTORALTHESIS"
                self.assertEqual("".join(text.split()).count(english), 2)
                self.assertIn(name + "研究生学位论文原创性声明", text)
                self.assertIn("学位论文使用授权书", text)
                self.assertIn("邮编：310018", text)
                self.assertIn("Word Export Verification", text)
                rows = self.graduate_cover_rows(document)
                # Room for three title lines and a subtitle before Word moves the completion date to page two.
                heights = [row.find("w:trPr/w:trHeight", NS) for row in rows]
                self.assertTrue(all(height.get(W + "hRule") == "atLeast" for height in heights))
                self.assertLessEqual(sum(int(height.get(W + "val")) for height in heights), 280 * 20)
                self.assertFalse(any("StudentIdentityX" in self.text(row) for row in rows))
                self.assertEqual([self.text(row.find("w:tc", NS)) for row in rows],
                                 ["论文题目", "作者姓名", "专　　业", "所在学院", "指导教师", "完成日期"])
                self.assertIn("11482", text)
                self.assertNotIn("答辩组成员", text)
                body = document.find("w:body", NS)
                text_margins = body.findall(".//w:sectPr[w:pgNumType]/w:pgMar", NS)
                self.assertEqual([m.get(W + "top") for m in text_margins], ["1984", "1984"])
                back = next(i for i, item in enumerate(body) if "邮编：310018" in self.text(item))
                section = next(s for node in list(body)[back:] for s in node.iter(W + "sectPr"))
                for element, relation in (("headerReference", "rIdZufeReviewHeader"), ("footerReference", "rIdZufeReviewFooter")):
                    self.assertEqual(section.find("w:" + element, NS).get("{" + NS["docrel"] + "}id"), relation)

    def test_minimal_graduate_covers_and_separate_forms_have_valid_cells(self):
        for degree, anonymous in (("master", False), ("doctor", True)):
            with self.subTest(degree=degree, anonymous=anonymous):
                name = f"minimal-{degree}"
                source = (f"---\ntitle: 最小信息\nzufe-thesis:\n  degree: {degree}\n"
                          f"  anonymous: {str(anonymous).lower()}\n  review-form: separate\n---\n\n# 正文\n")
                document, _, _ = self.render(name, source)
                with zipfile.ZipFile(self.workspace / f"{name}-review.docx") as sheet:
                    review = ET.fromstring(sheet.read("word/document.xml"))
                for part_name, part in (("thesis", document), ("form", review)):
                    cells = part.findall(".//w:tc", NS)
                    self.assertTrue(cells)
                    for cell in cells:
                        self.assertTrue(any(child.tag in {W + "p", W + "tbl"} for child in cell),
                                        f"{part_name} cell has no block content: {ET.tostring(cell, encoding='unicode')[:1400]}")
                rows = self.graduate_cover_rows(document)
                labels = [self.text(row.find("w:tc", NS)).replace("　", "") for row in rows]
                self.assertEqual(labels, ["论文题目", "作者姓名", "专业", "所在学院", "指导教师", "完成日期"])

    def test_blind_doctoral_cover_and_declarations(self):
        source = METADATA.replace("degree: bachelor", "degree: doctor\n  anonymous: true")
        document, files, _ = self.render("blind-doctoral", source + CONTENT)
        text = self.text(document)
        for private in ("AuthIdentityX", "StudentIdentityX", "MentorIdentityX", "浙江财经大学", "11482", "邮编：310018"):
            self.assertNotIn(private, text)
        for expected in ("XX大学", "XXXXX", "原创性声明", "使用授权书", "作者签名"):
            self.assertIn(expected, text)
        for name in ("AuthIdentityX", "StudentIdentityX", "MentorIdentityX"):
            self.assertNotIn(name.encode(), b"".join(data for part, data in files.items() if part.endswith(".xml")))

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

    def test_inline_and_footnote_icons_do_not_center_body_paragraphs(self):
        doc, files, _ = self.render("inline-icons", METADATA + """
# 图标测试

行内 ![小图](figure.png){width=3mm} 图标。

注释^[脚注 ![](figure.png){width=3mm} 图标。]后续正文。

[![](figure.png){width=20mm}](https://example.org)
""")
        paragraphs = doc.findall("w:body/w:p", NS)
        for marker in ("行内", "后续正文"):
            paragraph = next(p for p in paragraphs if marker in self.text(p))
            self.assertIn(paragraph.find("w:pPr/w:pStyle", NS).get(W + "val"), {"FirstParagraph", "BodyText"})
        self.assertEqual(sum(p.find("w:pPr/w:pStyle[@w:val='ThesisFigure']", NS) is not None
                             for p in paragraphs), 1)
        self.assertIsNotNone(ET.fromstring(files["word/footnotes.xml"]).find(".//w:drawing", NS))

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

    def test_tall_math_keeps_room_in_prose_quotes_and_lists(self):
        source = METADATA + r"""
# 公式

普通行内式 $x=1$。

$$\frac{a}{b}$$

前文。
$$\frac{x}{y}$$
后文。

嵌套分式 $\frac{\frac{1}{2}}{\frac{3}{4}}$。

> 引用。
> $$\begin{pmatrix}a&b\\c&d\\e&f\end{pmatrix}$$
> 继续引用。

1. $$\frac{x}{y}$$
2. $$\begin{pmatrix}1&2\\3&4\\5&6\end{pmatrix}$$
3. 第三项。
   $$\frac{u}{v}$$
   同项续文。
4. > $$\frac{a}{b}$$
5. $$x=y$$ {#eq-in-list}
6. 末项，参见 @eq-in-list。
"""
        document, files, _ = self.render("math-prose", source)
        styles = ET.fromstring(files["word/styles.xml"])
        formulas = [p for p in document.iter(W + "p") if p.find(".//m:oMath", NS) is not None]
        names = [p.find("w:pPr/w:pStyle", NS).get(W + "val") for p in formulas]
        self.assertIn(names[0], ("FirstParagraph", "BodyText"))
        self.assertEqual(names[1:], ["ThesisEquation", "BodyTextMath", "BodyTextMath", "BlockTextOnlyMath",
                                    "CompactMath", "CompactMath", "CompactMath", "CompactMath", "ThesisEquation"])
        for name in set(names):
            spacing = styles.find(f"w:style[@w:styleId='{name}']/w:pPr/w:spacing", NS)
            self.assertEqual(spacing.get(W + "lineRule"), "exact" if name == names[0] else "atLeast")
            self.assertEqual(spacing.get(W + "line"), "441")
        self.assertEqual(len(document.findall(".//m:m", NS)), 2)
        self.assertIn("同项续文", self.text(document))
        self.assertTrue(any("SEQ 式" in f.get(W + "instr") for f in document.iter(W + "fldSimple")))
        number = formulas[5].find("w:pPr/w:numPr/w:numId", NS).get(W + "val")
        self.assertEqual(len(document.findall(f".//w:numPr/w:numId[@w:val='{number}']", NS)), 6)

    def test_code_first_list_items_keep_native_numbers_and_bullets(self):
        source = METADATA + """
# 步骤

1. ~~~python
   x = 1
   print(x)
   ~~~
2. 第二步
3. ~~~
   纯文本
   ~~~
4. 第四步

- ~~~
  示例
  ~~~
- 另一项
"""
        document, _, _ = self.render("code-list", source)
        numbered = [p for p in document.findall("w:body/w:p", NS) if p.find("w:pPr/w:numPr", NS) is not None]
        self.assertEqual([self.text(p) for p in numbered], ["x = 1print(x)", "第二步", "纯文本", "第四步", "示例", "另一项"])
        ids = [p.find("w:pPr/w:numPr/w:numId", NS).get(W + "val") for p in numbered]
        self.assertEqual(ids, [ids[0]] * 4 + [ids[4]] * 2)
        self.assertNotEqual(ids[0], ids[4])
        self.assertIsNotNone(numbered[0].find(".//w:br", NS))
        self.assertIsNotNone(numbered[0].find(".//w:color", NS))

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
        self.assertAlmostEqual(int(body.find("w:pPr/w:spacing", NS).get(W + "line")) / 20, 22.03, delta=.12)
        self.assertEqual(body.find("w:pPr/w:ind", NS).get(W + "firstLine"), "480")
        for identifier in ("Heading1", "ThesisUnnumberedChapter"):
            style = styles.find(f"w:style[@w:styleId='{identifier}']", NS)
            self.assertEqual(style.find("w:rPr/w:b", NS).get(W + "val"), "1" if identifier == "Heading1" else "0")
            self.assertEqual(style.find("w:rPr/w:sz", NS).get(W + "val"), "32")
            self.assertEqual(style.find("w:pPr/w:pageBreakBefore", NS).get(W + "val"), "1")
        for identifier, size in (("Heading2", "28"), ("Heading3", "24")):
            style = styles.find(f"w:style[@w:styleId='{identifier}']", NS)
            self.assertEqual(style.find("w:rPr/w:sz", NS).get(W + "val"), size)
            self.assertEqual(style.find("w:pPr/w:jc", NS).get(W + "val"), "left")
            self.assertEqual(style.find("w:rPr/w:b", NS).get(W + "val"), "1")

    def test_graduate_body_matches_the_shared_latex_layout(self):
        source = METADATA.replace("degree: bachelor", "degree: master") + CONTENT
        source += "\n## 第二节标题 {#sec-h2}\n\n正文。\n\n### 第三级标题 {#sec-h3}\n"
        document, files, _ = self.render("graduate-layout", source)
        styles = ET.fromstring(files["word/styles.xml"])
        body = document.find("w:body", NS)
        for fmt in ("upperRoman", "decimal"):
            section = next(s for s in body.findall(".//w:sectPr", NS) if s.find(f"w:pgNumType[@w:fmt='{fmt}']", NS) is not None)
            for forbidden in ("numFmt[@w:val='decimalEnclosedCircle']", "numRestart[@w:val='eachPage']"):
                self.assertIsNone(section.find("w:footnotePr/w:" + forbidden, NS))
            margins = section.find("w:pgMar", NS)
            self.assertEqual([margins.get(W + attr) for attr in ("top", "bottom", "left", "right")],
                             ["1984", "1417", "1417", "1417"])
        entries = [self.text(p) for p in document.findall(".//w:p", NS)
                   if p.find("w:pPr/w:pStyle[@w:val='TOC1']", NS) is not None]
        for name in ("摘要", "Abstract"):
            self.assertTrue(any(name in "".join(entry.split()) for entry in entries), name)
        paragraphs = body.findall("w:p", NS)
        english = next(i for i, p in enumerate(paragraphs) if "ABSTRACTEN" in self.text(p))
        chinese = next(i for i, p in enumerate(paragraphs) if "ABSTRACTCN" in self.text(p))
        self.assertTrue(any(p.find(".//w:br[@w:type='page']", NS) is not None for p in paragraphs[chinese:english]))
        self.assertIn("Word Export Verification", "".join(self.text(p) for p in paragraphs[chinese:english]))
        for title, target in (("第二节标题", "Heading2"), ("第三级标题", "Heading3")):
            self.assertTrue(any(title in self.text(p) and p.find(f"w:pPr/w:pStyle[@w:val='{target}']", NS) is not None for p in paragraphs))
        for title, target in (("正文图片", "ImageCaption"), ("正文表格", "TableCaption")):
            caption = next(p for p in paragraphs if title in self.text(p))
            self.assertIn("1.1", self.text(caption))
            self.assertEqual(caption.find("w:pPr/w:pStyle", NS).get(W + "val"), target)
            style = styles.find(f"w:style[@w:styleId='{target}']", NS)
            self.assertEqual(style.find("w:rPr/w:rFonts", NS).get(W + "eastAsia"), "KaiTi")
            self.assertEqual(style.find("w:rPr/w:sz", NS).get(W + "val"), "24")
        notes = ET.fromstring(files["word/footnotes.xml"])
        note = next(p for p in notes.findall(".//w:p", NS) if "FOOTNOTEMARK" in self.text(p))
        self.assertIsNotNone(note.find(".//w:footnoteRef", NS))
        self.assertIsNotNone(note.find("w:pPr/w:pStyle[@w:val='FootnoteText']", NS))
        self.assertEqual(styles.find("w:style[@w:styleId='FootnoteText']/w:rPr/w:sz", NS).get(W + "val"), "18")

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
