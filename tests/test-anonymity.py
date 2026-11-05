#!/usr/bin/env python3
"""Local anonymity contracts and isolated TeX control-flow tests, NOT PDF layout tests."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / '_extensions/zufe-thesis'
CLS = (EXT / 'zufe-quarto.cls').read_text()
TEMPLATE = (EXT / 'template.tex').read_text()
LUA = (EXT / 'zufe.lua').read_text()

def tex_available():
    return bool(shutil.which("xelatex") and shutil.which("kpsewhich") and subprocess.run(
        ["kpsewhich", "-engine=xetex", "-format=fmt", "xelatex.fmt"], capture_output=True).returncode == 0)


class TexAvailability(unittest.TestCase):
    def test_format_probe_uses_xetex_engine(self):
        with mock.patch.object(shutil, "which", side_effect=lambda name: name), \
                mock.patch.object(subprocess, "run") as run:
            for status, expected in ((0, True), (1, False)):
                with self.subTest(returncode=status):
                    run.return_value.returncode = status
                    self.assertEqual(tex_available(), expected)
                    run.assert_called_with(
                        ["kpsewhich", "-engine=xetex", "-format=fmt", "xelatex.fmt"],
                        capture_output=True)

    def test_missing_tools_do_not_probe_format(self):
        for missing in ("xelatex", "kpsewhich"):
            with self.subTest(missing=missing), \
                    mock.patch.object(shutil, "which", side_effect=lambda name: None if name == missing else name), \
                    mock.patch.object(subprocess, "run") as run:
                self.assertFalse(tex_available())
                run.assert_not_called()


class Anonymity(unittest.TestCase):
    require_tex = False
    def test_class_options(self):
        self.assertIn(r'\DeclareOption{anony}{\anonytrue\zufe@provenancefalse}', CLS)
        version = json.loads((EXT / 'upstream.json').read_text())['tag'].removeprefix('v')
        self.assertIn(r'\newcommand{\zufeTemplateVersion}{' + version + '}', CLS)
        self.assertIn(r'\renewcommand{\schoolCode}{XXXXX}', CLS)
        self.assertNotIn(r'\renewcommand{\schoolCode}{}', TEMPLATE)

    def test_graduate_cover_placeholders(self):
        for degree in ('master', 'doctor'):
            cover = (EXT / f'zufe-quarto-assets/misc/{degree}/cover.tex').read_text()
            for field in ('majorName', 'deptName', 'yourName', 'mentorName'):
                self.assertIn(r'\ifanony 匿名\else ' + chr(92) + field + r'\fi', cover)

    def test_adapter_delegates_pages_and_omits_anonymous_author(self):
        # 页面规则交给 class；适配层只避免给匿名稿额外写入作者属性。
        self.assertEqual(TEMPLATE.count('$if(zufe.anonymous)$'), 2)
        self.assertIn('$if(zufe.anonymous)$,anony$endif$', TEMPLATE)
        self.assertNotIn('pdfauthor={}', TEMPLATE)
        self.assertIn('$if(zufe.anonymous)$$else$\n'
                      r'\hypersetup{pdfauthor={$zufe.author$}}' + '\n$endif$', TEMPLATE)
        self.assertIn('\\zufeMakeCover\n\\zufeMakeStatement\n\\zufeMakeTitlePages', TEMPLATE)
        self.assertIn('\\zufeMakeBackCover\n\\end{document}', TEMPLATE)
        self.assertNotIn('if anonymous then', LUA)
        self.assertNotIn('if not meta.zufe.anonymous then', LUA)
        self.assertNotIn('meta.author = nil', LUA)
        self.assertNotIn('meta.authors = nil', LUA)
        self.assertNotIn('meta["author-meta"] = nil', LUA)

    def test_pandoc_preserves_input_and_acknowledgement(self):
        command = ['pandoc'] if shutil.which('pandoc') else ['quarto', 'pandoc'] if shutil.which('quarto') else None
        if command is None:
            self.skipTest('Pandoc/Quarto unavailable; Lua integration NOT executed')
        # 字体准备也会写构建快照，元数据测试须使用自己的临时工作目录。
        with tempfile.TemporaryDirectory(prefix="zufe-anonymity-meta-") as temporary:
            for degree, report in [('bachelor', 0), ('bachelor', 1), ('bachelor', 2), ('master', 0), ('doctor', 0)]:
                for anonymous in (False, True):
                    with self.subTest(degree=degree, report=report, anonymous=anonymous):
                        source = f"""---
title: Test
author: AuthorSentinel
author-meta: MetadataSentinel
zufe-thesis:
  degree: {degree}
  report-style: {report}
  anonymous: {str(anonymous).lower()}
  department: DepartmentSentinel
  major: MajorSentinel
  student-id: StudentSentinel
  supervisor: SupervisorSentinel
  class: ClassSentinel
---

::: {{.acknowledgements}}
AcknowledgementSentinel
:::
"""
                        result = subprocess.run(command + ['--from=markdown', '--to=json', '--lua-filter=' + str(EXT / 'zufe.lua')], input=source, capture_output=True, text=True, cwd=temporary)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        doc = json.loads(result.stdout)
                        meta = doc['meta']; mapped = meta['zufe']['c']
                        self.assertEqual(mapped['anonymous']['c'], anonymous)
                        for field, value in [('author', 'AuthorSentinel'), ('department', 'DepartmentSentinel'), ('major', 'MajorSentinel'), ('student-id', 'StudentSentinel'), ('supervisor', 'SupervisorSentinel'), ('class', 'ClassSentinel')]:
                            self.assertIn(value, json.dumps(mapped[field]))
                        self.assertIn('AuthorSentinel', json.dumps(meta['author']))
                        self.assertIn('MetadataSentinel', json.dumps(meta['author-meta']))
                        self.assertIn('AcknowledgementSentinel', json.dumps(mapped['acknowledgements']))
                        self.assertNotIn('AcknowledgementSentinel', json.dumps(doc['blocks']))

    def test_isolated_backcover_acknowledgement_ten_modes(self):
        if not tex_available():
            message = "XeLaTeX format unavailable; TeX control-flow NOT executed"
            if self.require_tex:
                self.fail(message + " (--require-tex forbids skipping)")
            self.skipTest(message)
        # Extract the actual macro definitions; article is only a minimal execution
        # harness. No fonts, thesis pages, Quarto or bibliography are exercised.
        start = CLS.index(r'\newcommand{\zufeMakeStatement}')
        end = CLS.index('% 学位相关的页面编排入口----', start)
        macros = CLS[start:end]
        for degree, report in [('bachelor', 0), ('bachelor', 1), ('bachelor', 2), ('master', 0), ('doctor', 0)]:
            for anonymous in (False, True):
                with self.subTest(degree=degree, report=report, anonymous=anonymous), tempfile.TemporaryDirectory() as tmp:
                    source = r'''\documentclass{article}
\newif\ifanony
\newif\ifzufeBachelor
\newcommand{\zufeDegreeDir}{DEGREE}
\newcommand{\reportStyle}{REPORT}
''' .replace('DEGREE', degree).replace('REPORT', str(report))
                    if degree == 'bachelor': source += '\\zufeBachelortrue\n'
                    if anonymous: source += '\\anonytrue\n'
                    source += macros + '\n\\begin{document}\n'
                    source += r'\def\input#1{\typeout{INPUT=#1}}' + '\n'
                    source += r'\zufeMakeStatement\zufeMakeTitlePages' + '\n'
                    source += r'\zufeMakeBackCover' + '\n'
                    source += r'\ifzufeIncludeAcknowledgement\typeout{ACK=YES}\else\typeout{ACK=NO}\fi' + '\n'
                    source += 'Control-flow test only.\\end{document}\n'
                    Path(tmp, 'case.tex').write_text(source)
                    result = subprocess.run(['xelatex', '-no-shell-escape', '-interaction=nonstopmode', '-halt-on-error', 'case.tex'], cwd=tmp, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout[-4000:])
                    self.assertEqual('/backcover' in result.stdout, not anonymous and degree != 'bachelor')
                    self.assertEqual('/statement' in result.stdout, degree != 'bachelor' or report == 0)
                    self.assertEqual('/titlepage_cn' in result.stdout, degree != 'bachelor')
                    self.assertEqual('/titlepage_en' in result.stdout, degree != 'bachelor')
                    expected_ack = not anonymous and (degree != 'bachelor' or report == 0)
                    self.assertIn('ACK=' + ('YES' if expected_ack else 'NO'), result.stdout)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-tex", action="store_true",
                        help="Fail instead of skipping when XeLaTeX or its format is unavailable (required by full local checks).")
    args, remaining = parser.parse_known_args()
    Anonymity.require_tex = args.require_tex
    unittest.main(argv=[__file__, *remaining], verbosity=2)
