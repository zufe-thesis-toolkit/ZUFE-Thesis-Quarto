"""Render fragile Markdown and check the visible text, not just Typst's exit code."""

import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path
from xml.etree import ElementTree

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "Data0123456789" * 16
URL = "https://example.org/" + TOKEN + "?a=1&b=2"
WIDE = "W" * 100
CHINESE = "我是甲" * 31
PAPER = r"""
---
title: 学生写作压力测试
author: 示例作者
zufe-thesis:
  report-style: 1
  review-form: none
---

::: {.abstract-cn}
中文摘要。

```python
# 摘要代码
print("CN_MARK % # & $ {}")
```
:::

::: {.abstract-en}
English abstract.

```
EN_MARK
```
:::

:::: {.acknowledgements}
PRIVATE_ACK

::: {.callout-tip}
HIDDEN_TIP
:::


~~~python
print("\iftrue")
~~~
::::

# 长标识符 {#sec-样本β}

交叉检查 @tbl-数据、@eq-估计 和 @sec-样本β。从代码中抄来的标记 `?@fig-code` 不参与引用。

$$
x = y
$$ {#eq-估计}

段落内 `INLINE_TOKEN` 与长地址 <URL>。[^code]

[^code]: 计算示例。

    ```cpp
    if (x) {

        print("NOTE_MARK");
    }
    ```

| 字段 | 内容 |
|:-----|:------------------|
| 编号 | TABLE_TOKEN |

: 含长编号的表 {#tbl-数据}

# 代码对照

::: {.content-visible when-format="pdf"}
PDFBLOCK
:::

::: {.content-visible unless-format="pdf"}
OTHERBLOCK
:::

[PDFSPAN]{.content-visible when-format="pdf"} [OTHERSPAN]{.content-visible unless-format="pdf"}

FENCES

# 粘贴的文字和代码

这是一个标识符WIDE。

::: {.callout-note title="**提示** TIPTITLE"}
TIPBODY 保留提示框中的正文。
:::

普通网址 <https://example.org/research/documents/2026>、脚本名称 `project_research_analysis_preprocessing.py` 和上标 x^2^。

```
CHINESE
```

```python
print("SHORT")
```

```
plain_text
```

# 纵向长图

![SCALEAUTO 普通题注。](tall.png){#fig-auto}

![SCALEWIDTH 多行说明文末。CAPTIONEND](tall.png){#fig-width width=55%}

![SCALEHEIGHT 指定高度。](tall.png){#fig-height height=24cm}

# 跨页脚注

说明见脚注。[^long]

[^long]: NOTESTART 长脚注内容 NOTEEND

# 公式留白

MEANLEAD 对于一组示例观测值 $x_1,\ldots,x_n$，算术平均值定义为

$$
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i.
$$ {#eq-mean}

MEANEND 以上均值的定义见 @eq-mean。

SHORTLEAD 短句

$$
y = ax+b.
$$

SHORTEND 其中，参数表示线性变化关系。

**BOLDLEAD 仅含强调的前段**

$$
y = ax+b.
$$

*BOLDEND 整段斜体说明。*

```{=latex}
\begin{breakablealgorithm}
  \caption{续段测试}
  \begin{algorithmic}
    \State $a=1$
  \end{algorithmic}
\end{breakablealgorithm}
RESUMED 原段接排。

INDENTED 另起一段。

{\mystsong 字体甲。}
{\mystkaiti 字体乙。}
{\xihei 字体丙。}

{\mystsong First}
{\mystkaiti Second}
```

```{=typst}
#math.attach([x], b: [1]) <indexed>
#context assert.eq(query(<indexed>).len(), 1)
```
""".lstrip()


def tall_png() -> bytes:
    # 临时绘制一张超出正文高度的灰度长图，不依赖额外图像库或样例文件。
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 250, 1600, 8, 0, 0, 0, 0)
    pixels = (b"\0" + b"\xcc" * 250) * 1600
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


class PdfWritingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory(prefix="zufe writing 中文 ")
        cls.addClassCleanup(work.cleanup)
        project = Path(work.name)
        shutil.copytree(ROOT / "_extensions/zufe-thesis", project / "_extensions/zufe-thesis")
        (project / "_quarto.yml").write_text("project:\n  type: default\n  output-dir: _output\n", encoding="utf-8")
        cls.labels = ("python", "cpp", "java", "r", "")
        fences = "\n\n".join(f'```{lang}\nx = "BLOCK{i}_{TOKEN}"\n```'
                             for i, lang in enumerate(cls.labels))
        source = PAPER.replace("TOKEN", TOKEN).replace("URL", URL).replace("FENCES", fences)
        source = source.replace("WIDE", WIDE).replace("CHINESE", CHINESE)
        source = source.replace("多行说明文末。", "图示说明数据来源，样本来自各年度调查问卷。" * 6)
        cls.interviews = [f"NOTE{i:03d}" for i in range(190)]
        notes = " ".join(f"{key} 来自学生个人访谈的原始问卷和访谈记录" for key in cls.interviews)
        source = source.replace("长脚注内容", notes)
        (project / "tall.png").write_bytes(tall_png())
        (project / "index.qmd").write_text(source, encoding="utf-8")
        result = subprocess.run(["quarto", "render", "index.qmd", "--to", "zufe-thesis-pdf", "--no-execute"],
                                cwd=project, capture_output=True, text=True, timeout=180)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        cls.pdf = project / "_output/index.pdf"
        text = subprocess.check_output(["pdftotext", "-layout", cls.pdf, "-"], text=True)
        cls.visible = "".join(text.split())

    def test_pdf_conditions_apply_to_blocks_and_spans(self):
        for marker in ("PDFBLOCK", "PDFSPAN"):
            self.assertIn(marker, self.visible)
        for marker in ("OTHERBLOCK", "OTHERSPAN"):
            self.assertNotIn(marker, self.visible)

    def test_graduate_cover_keeps_final_han_pair(self):
        project = self.pdf.parent.parent
        # The 84 mm title column fits 14 full-width characters per line.
        for degree, length in (("master", 15), ("doctor", 29)):
            with self.subTest(degree=degree):
                title = "甲" * (length - 2) + "研究"
                source = f"---\ntitle: {title}\nzufe-thesis:\n  degree: {degree}\n  review-form: none\n---\n\n# 引言\n"
                (project / "cover.qmd").write_text(source, encoding="utf-8")
                subprocess.run(["quarto", "render", "cover.qmd", "--to", "zufe-thesis-pdf", "--quiet"],
                               cwd=project, check=True, timeout=150)
                cover = subprocess.check_output(["pdftotext", "-layout", "-l", "1",
                                                  project / "_output/cover.pdf", "-"], text=True)
                self.assertIn("研究", cover)

    def test_unsupported_tex_stops_before_export(self):
        project = self.pdf.parent.parent
        (project / "header.tex").write_text(r"\usepackage{booktabs}", encoding="utf-8")
        cases = (
            ("bad-math", "", r"公式 $\custommacro{x}$。", "PDF-MATH", "custommacro"),
            ("tex-file", "include-in-header: header.tex", "正文。", "PDF-RAW", "header.tex"),
            ("tex-option", "classoption: [openright]", "正文。", "PDF-RAW", "classoption"),
        )
        for stem, metadata, body, code, detail in cases:
            with self.subTest(stem=stem):
                source = f"---\ntitle: 测试\nzufe-thesis:\n  review-form: separate\n{metadata}\n---\n\n# 章节\n\n{body}\n"
                (project / f"{stem}.qmd").write_text(source, encoding="utf-8")
                result = subprocess.run(["quarto", "render", f"{stem}.qmd", "--to", "zufe-thesis-pdf"],
                                        cwd=project, capture_output=True, text=True, timeout=150)
                log = result.stdout + result.stderr
                self.assertNotEqual(result.returncode, 0, log)
                self.assertIn(f"[ZUFE-{code}]", log)
                self.assertIn(detail, log.split("问题")[-1])
                self.assertIn("修复", log)
                for suffix in (".pdf", "-review.pdf"):
                    self.assertFalse((project / f"_output/{stem}{suffix}").exists())

    def test_mean_equation_script_baselines(self):
        page = next(p for p in PdfReader(self.pdf).pages if "MEANLEAD" in p.extract_text())
        glyphs = []

        def record(text, cm, tm, font, size):
            if text.strip() and font and "Math" in font.get("/BaseFont", ""):
                y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
                glyphs.append((text.strip(), y, size))

        page.extract_text(visitor_text=record)
        center, = (y for text, y, _ in glyphs if text == "∑")
        # 以求和号为原点，向上为正。旧稿的下限、单下标、上限分处三条基线。
        scripts = [(y - center, size) for _, y, size in glyphs if size < 10 and abs(y - center) < 20]
        rows = sorted({round(y, 2) for y, _ in scripts})
        self.assertEqual(len(rows), 3, rows)
        for actual, expected in zip(rows, (-13.86, -1.80, 15.00)):
            self.assertAlmostEqual(actual, expected, delta=.15)
        for _, size in scripts:
            self.assertAlmostEqual(size, 7.97, delta=.05)

    def test_display_math_balances_visible_gaps(self):
        boxes = subprocess.check_output(["pdftotext", "-bbox", self.pdf, "-"])
        scale = 2  # 每个 PDF 磅对应两个像素
        labels = ("MEAN", "SHORT", "BOLD")
        expected = {label + suffix for label in labels for suffix in ("LEAD", "END")}
        markers = {}
        for page, node in enumerate(ElementTree.fromstring(boxes).iterfind(".//{*}page"), 1):
            for word in node.iterfind(".//{*}word"):
                if word.text in expected:
                    center = (float(word.attrib["yMin"]) + float(word.attrib["yMax"])) / 2
                    markers[word.text] = (page, round(center * scale))
        self.assertEqual(set(markers), expected)

        # 以公式前后两行正文的中心为裁切边界。求和号的文字框超出实际字形，
        # 所以使用墨迹间的两段空白来判断间距，不依赖字号或特定页码。
        for label in labels:
            with self.subTest(display=label):
                page, top = markers[label + "LEAD"]
                tail, bottom = markers[label + "END"]
                self.assertEqual(page, tail)
                image = subprocess.check_output([
                    "pdftoppm", "-gray", "-singlefile", "-r", str(72 * scale), "-f", str(page), "-l", str(page),
                    "-y", str(top), "-H", str(bottom - top), self.pdf,
                ])
                _, dimensions, _, pixels = image.split(b"\n", 3)
                width, height = map(int, dimensions.split())
                ink = [y for y in range(height) if min(pixels[y * width:(y + 1) * width]) < 190]
                # 排除公式内部的小空隙，允许行高、字形和栅格取整带来的几磅差异。
                gaps = [(b - a - 1) / scale for a, b in zip(ink, ink[1:]) if b - a - 1 >= 6 * scale]
                self.assertEqual(len(gaps), 2, gaps)
                self.assertAlmostEqual(gaps[0], gaps[1], delta=5, msg=gaps)

    def test_overwide_equation_reports_its_identifier(self):
        project = self.pdf.parent.parent
        formula = "+".join(f"x_{{{n}}}" for n in range(70))
        source = (
            "---\ntitle: 测试\nzufe-thesis:\n  review-form: none\n---\n\n"
            "# 公式\n\n以下等式需要分行。\n\n$$\n" + formula + "\n$$ {#eq-overflow}\n")
        for stem, suffix in (("wide", ""), ("wide-body", "\n公式后的正文。\n")):
            with self.subTest(stem=stem):
                (project / f"{stem}.qmd").write_text(source + suffix, encoding="utf-8")
                result = subprocess.run(["quarto", "render", f"{stem}.qmd", "--to", "zufe-thesis-pdf"],
                                        cwd=project, capture_output=True, text=True, timeout=150)
                log = result.stdout + result.stderr
                self.assertNotEqual(result.returncode, 0, log)
                self.assertIn("ZUFE-MATH-WIDTH", log)
                self.assertIn("eq-overflow", log)
                self.assertIn("aligned", log)
                self.assertFalse((project / f"_output/{stem}.pdf").exists())

    def test_callout_survives_without_extra_packages(self):
        self.assertIn("TIPTITLE", self.visible)
        self.assertIn("TIPBODY", self.visible)
        self.assertNotIn("HIDDEN_TIP", self.visible)

    def test_unicode_targets_and_hidden_code(self):
        self.assertIn("交叉检查表1.1、式1.1和章节1。", self.visible)
        self.assertNotIn("??", self.visible)
        self.assertIn("?@fig-code", self.visible)
        self.assertNotIn("PRIVATE_ACK", self.visible)

    def test_fenced_code_inside_abstracts_and_footnotes(self):
        for marker in ("CN_MARK%#&${}", "EN_MARK", "NOTE_MARK"):
            self.assertIn(marker, self.visible)

    def test_long_identifiers_remain_visible(self):
        self.assertIn(WIDE, self.visible)
        self.assertIn(CHINESE, self.visible)
        for marker in ["INLINE", "TABLE", *(f"BLOCK{i}" for i in range(len(self.labels)))]:
            with self.subTest(marker=marker):
                self.assertIn(marker + "_" + TOKEN, self.visible)

    def test_ordinary_code_keeps_its_renderer(self):
        for token in ("https://example.org/research/documents/2026", "project_research_analysis_preprocessing.py",
                      "上标x2", 'print("SHORT")', "plain_text"):
            self.assertIn(token, self.visible)
        fonts = subprocess.check_output(["pdffonts", self.pdf], text=True)
        self.assertIn("LMMono", fonts)

    def test_text_stays_inside_right_margin(self):
        boxes = subprocess.check_output(["pdftotext", "-bbox", self.pdf, "-"])
        for i, page in enumerate(ElementTree.fromstring(boxes).iterfind(".//{*}page"), 1):
            # Right margin is 2.5 cm. Allow a point for rounding and glyph overhang.
            right = float(page.attrib["width"]) - 2.5 * 72 / 2.54 + 1
            for word in page.iterfind(".//{*}word"):
                self.assertLessEqual(float(word.attrib["xMax"]), right, (i, word.text))

    def test_long_url_keeps_destination(self):
        self.assertIn(URL, self.visible)
        destinations = {link.get_object().get("/A", {}).get("/URI")
                        for page in PdfReader(self.pdf).pages for link in page.get("/Annots", [])}
        self.assertIn(URL, destinations)

    def test_legacy_paragraph_spacing(self):
        boxes = subprocess.check_output(["pdftotext", "-bbox", self.pdf, "-"])
        words = {w.text: float(w.get("xMin")) for w in ElementTree.fromstring(boxes).iterfind(".//{*}word")}
        self.assertAlmostEqual(words["RESUMED"], 2.5 * 72 / 2.54, delta=.1)
        self.assertAlmostEqual(words["INDENTED"] - words["RESUMED"], 24, delta=.1)
        self.assertAlmostEqual(words["Second"] - words["First"], 24.3, delta=1)
        self.assertIn("字体甲。字体乙。字体丙。", words)

    def test_tall_figures_leave_room_for_captions(self):
        boxes = subprocess.check_output(["pdftotext", "-bbox", self.pdf, "-"])
        words = list(ElementTree.fromstring(boxes).iterfind(".//{*}word"))
        for marker in ("SCALEAUTO", "SCALEWIDTH", "CAPTIONEND", "SCALEHEIGHT"):
            matches = [word for word in words if marker in (word.text or "")]
            self.assertEqual(len(matches), 1, marker)
            # A4 页码从约 785 磅开始，图注必须完全位于页码之上。
            self.assertLess(float(matches[0].attrib["yMax"]), 780, marker)

    def test_long_footnote_can_continue_onto_the_next_page(self):
        text = subprocess.check_output(["pdftotext", self.pdf, "-"], text=True)
        for identifier in self.interviews:
            self.assertEqual(self.visible.count(identifier), 1, identifier)
        self.assertIn("NOTESTART", text)
        self.assertIn("NOTEEND", text)
        self.assertIn("\f", text.split("NOTESTART", 1)[1].split("NOTEEND", 1)[0])


if __name__ == "__main__":
    unittest.main()
