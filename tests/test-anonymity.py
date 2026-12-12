#!/usr/bin/env python3
"""Check anonymity contracts and TeX control flow in the Quarto runtime image."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / '_extensions/zufe-thesis'
CLS = (EXT / 'pdf/zufe-quarto.cls').read_text()
MODES = (('bachelor', 0), ('bachelor', 1), ('bachelor', 2), ('master', 0), ('doctor', 0))


class Anonymity(unittest.TestCase):
    def test_pandoc_preserves_metadata_but_removes_hidden_acknowledgements(self):
        for degree, report in MODES:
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
                    result = subprocess.run(
                        ['quarto', 'pandoc', '--from=markdown', '--to=json',
                         '--lua-filter=' + str(EXT / 'shared/preflight.lua'),
                         '--lua-filter=' + str(EXT / 'pdf/filter.lua')],
                        input=source, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    doc = json.loads(result.stdout)
                    meta = doc['meta']; mapped = meta['zufe']['c']
                    self.assertEqual(mapped['anonymous']['c'], anonymous)
                    for field, value in [('author', 'AuthorSentinel'), ('department', 'DepartmentSentinel'), ('major', 'MajorSentinel'), ('student-id', 'StudentSentinel'), ('supervisor', 'SupervisorSentinel'), ('class', 'ClassSentinel')]:
                        self.assertIn(value, json.dumps(mapped[field]))
                    self.assertIn('AuthorSentinel', json.dumps(meta['author']))
                    self.assertIn('MetadataSentinel', json.dumps(meta['author-meta']))
                    expected = not anonymous and (degree != 'bachelor' or report == 0)
                    self.assertEqual('AcknowledgementSentinel' in json.dumps(mapped), expected)
                    self.assertNotIn('AcknowledgementSentinel', json.dumps(doc['blocks']))

    def test_isolated_backcover_acknowledgement_ten_modes(self):
        # Extract the actual macro definitions; article is only a minimal execution
        # harness. No fonts, thesis pages, Quarto or bibliography are exercised.
        start = CLS.index(r'\newcommand{\zufeMakeStatement}')
        end = CLS.index('% 学位相关的页面编排入口----', start)
        macros = CLS[start:end]
        for degree, report in MODES:
            for anonymous in (False, True):
                with self.subTest(degree=degree, report=report, anonymous=anonymous), tempfile.TemporaryDirectory() as tmp:
                    source = r'''\documentclass{article}
\newif\ifanony
\newif\ifzufeBachelor
\newcommand{\zufeDegreeDir}{DEGREE}
\newcommand{\reportStyle}{REPORT}
''' .replace('DEGREE', 'bachelor' if degree == 'bachelor' else 'graduate').replace('REPORT', str(report))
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
    unittest.main(verbosity=2)
