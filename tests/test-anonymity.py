#!/usr/bin/env python3
"""Check identity, statement, title and back cover in all ten installed PDF modes."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
MODES = (("bachelor", 0), ("bachelor", 1), ("bachelor", 2), ("master", 0), ("doctor", 0))


class Anonymity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="zufe anonymity ")))
        extension = Path("_extensions/zufe-thesis")
        ignore = shutil.ignore_patterns("fonts") if Path("/opt/zufe/runtime.json").is_file() else None
        shutil.copytree(ROOT / extension, cls.project / extension, ignore=ignore)
        (cls.project / "_quarto.yml").write_text("project:\n  type: default\n  output-dir: _output\n")

    def test_printed_identity_and_metadata(self):
        for degree, report in MODES:
            for anonymous in (False, True):
                with self.subTest(degree=degree, report=report, anonymous=anonymous):
                    self.check_mode(degree, report, anonymous)

    def check_mode(self, degree: str, report: int, anonymous: bool):
        source = f"""---
title: 排版验证
author: AuthorSentinel
author-meta: MetadataSentinel
zufe-thesis:
  degree: {degree}
  report-style: {report}
  anonymous: {str(anonymous).lower()}
  review-form: none
  title-en: EnglishTitleAudit
  department: DepartmentSentinel
  major: MajorSentinel
  student-id: StudentSentinel
  supervisor: SupervisorSentinel
  class: ClassSentinel
---

# 正文

BodyAudit

::: {{.acknowledgements}}
AcknowledgementSentinel
:::
"""
        (self.project / "index.qmd").write_text(source, encoding="utf-8")
        pdf = self.project / "_output/index.pdf"
        pdf.unlink(missing_ok=True)
        result = subprocess.run(["quarto", "render", "index.qmd", "--to", "zufe-thesis-pdf"],
                                cwd=self.project, capture_output=True, text=True, timeout=180)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.project / "index.typ").exists())
        text = "".join(subprocess.check_output(["pdftotext", "-layout", pdf, "-"], text=True).split())
        reader = PdfReader(pdf)
        info = reader.metadata or {}
        xmp = reader.root_object["/Metadata"].get_data().decode("utf-8")
        self.assertIn("BodyAudit", text)
        graduate = degree != "bachelor"
        self.assertEqual("gs.zufe.edu.cn" in text, graduate and not anonymous)
        self.assertEqual("EnglishTitleAudit" in text, graduate)
        self.assertEqual("研究生学位论文原创性声明" in text, graduate)
        self.assertEqual("声明及论文使用的授权" in text, not graduate and report == 0)
        self.assertEqual("AcknowledgementSentinel" in text, not anonymous and (graduate or report == 0))
        if anonymous:
            self.assertFalse(info.get("/Author"))
            self.assertNotIn("Sentinel", text + str(info) + xmp)
        else:
            self.assertEqual(info.get("/Author"), "AuthorSentinel")
            self.assertRegex(info.get("/Keywords", ""), r"ZUFE-Thesis-Quarto v\d+\.\d+\.\d+")
            for field in ("Author", "Department", "Major", "Supervisor"):
                self.assertIn(field + "Sentinel", text)
            for field in ("Student", "Class"):
                self.assertEqual(field + "Sentinel" in text, not graduate)


if __name__ == "__main__":
    unittest.main(verbosity=2)
