"""Render fragile Markdown and check the visible text, not just XeLaTeX's exit code."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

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

::: {.acknowledgements}
PRIVATE_ACK

~~~python
print("\iftrue")
~~~
:::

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

FENCES

# 粘贴的文字和代码

这是一个标识符WIDE。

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
""".lstrip()


class PdfWritingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory(prefix="zufe writing 中文 ")
        cls.addClassCleanup(work.cleanup)
        project = Path(work.name)
        shutil.copytree(ROOT / "_extensions/zufe-thesis", project / "_extensions/zufe-thesis")
        (project / "_quarto.yml").write_text("project:\n  type: default\n", encoding="utf-8")
        cls.labels = ("python", "cpp", "java", "r", "")
        fences = "\n\n".join(f'```{lang}\nx = "BLOCK{i}_{TOKEN}"\n```'
                             for i, lang in enumerate(cls.labels))
        source = PAPER.replace("TOKEN", TOKEN).replace("URL", URL).replace("FENCES", fences)
        source = source.replace("WIDE", WIDE).replace("CHINESE", CHINESE)
        (project / "index.qmd").write_text(source, encoding="utf-8")
        result = subprocess.run(["quarto", "render", "index.qmd", "--to", "zufe-thesis-pdf", "--no-execute"],
                                cwd=project, capture_output=True, text=True, timeout=180)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        cls.pdf = project / "index.pdf"
        cls.tex = (project / "index.tex").read_text(encoding="utf-8")
        text = subprocess.check_output(["pdftotext", "-layout", cls.pdf, "-"], text=True)
        cls.visible = "".join(text.split())

    def test_unicode_targets_and_hidden_code(self):
        self.assertIn("交叉检查表1.1、式1.1和章节1。", self.visible)
        self.assertNotIn("??", self.visible)
        self.assertIn("?@fig-code", self.visible)
        self.assertNotIn("PRIVATE_ACK", self.tex)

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
        self.assertIn(r"\url{https://example.org/research/documents/2026}", self.tex)
        self.assertIn(r"\texttt{project\_research\_analysis\_preprocessing.py}", self.tex)
        self.assertIn(r"\textsuperscript{2}", self.tex)
        for style in ("Python", "Java", "{C++}"):
            self.assertIn(r"\begin{lstlisting}[style=" + style + "]", self.tex)
        self.assertEqual(self.tex.count(r"\zufeWrapListing"), 3)
        self.assertIn('\\begin{lstlisting}[style=Python]\nprint("SHORT")', self.tex)
        self.assertIn("\\begin{verbatim}\nplain_text", self.tex)

    def test_text_stays_inside_right_margin(self):
        boxes = subprocess.check_output(["pdftotext", "-bbox", self.pdf, "-"])
        for i, page in enumerate(ElementTree.fromstring(boxes).iterfind(".//{*}page"), 1):
            # Right margin is 2.5 cm. Allow a point for rounding and glyph overhang.
            right = float(page.attrib["width"]) - 2.5 * 72 / 2.54 + 1
            for word in page.iterfind(".//{*}word"):
                self.assertLessEqual(float(word.attrib["xMax"]), right, (i, word.text))

    def test_long_url_keeps_destination(self):
        self.assertIn(URL, self.visible)
        annotations = subprocess.check_output(["pdfinfo", "-url", self.pdf], text=True)
        self.assertIn(URL, annotations)


if __name__ == "__main__":
    unittest.main()
