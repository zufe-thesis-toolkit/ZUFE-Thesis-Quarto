#!/usr/bin/env python3
"""Build the shipped Word style reference from Pandoc's default reference.

Only maintainers run this script. Rendering a thesis uses the committed DOCX
and requires neither Python nor a Word installation.
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
import zipfile
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
ET.register_namespace("w", W)
ET.register_namespace("r", R)


def element(parent: ET.Element, name: str, **attributes: object) -> ET.Element:
    """Find or create one Word property, replacing its attribute values."""
    node = parent.find(f"{{{W}}}{name}")
    if node is None:
        node = ET.SubElement(parent, f"{{{W}}}{name}")
    node.attrib.update({f"{{{W}}}{key}": str(value) for key, value in attributes.items()})
    return node


def order_properties(root: ET.Element) -> None:
    """Keep OOXML property sequences valid across Word and LibreOffice."""
    sequences = {
        "style": "name aliases basedOn next link autoRedefine hidden uiPriority semiHidden unhideWhenUsed qFormat locked personal personalCompose personalReply rsid pPr rPr tblPr trPr tcPr tblStylePr",
        "pPr": "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange",
        "rPr": "rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss imprint noProof snapToGrid vanish webHidden color spacing w kern position sz szCs highlight u effect bdr shd fitText vertAlign rtl cs em lang eastAsianLayout specVanish oMath rPrChange",
        "tblPr": "tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing tblInd tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription tblPrChange",
    }
    for node in root.iter():
        sequence = sequences.get(node.tag.removeprefix(f"{{{W}}}"))
        if sequence:
            rank = {f"{{{W}}}{name}": index for index, name in enumerate(sequence.split())}
            node[:] = sorted(node, key=lambda child: rank.get(child.tag, len(rank)))


def configure_style(styles: ET.Element, identifier: str, name: str, *, size: float = 12,
                    cjk: str = "SimSun", align: str = "both", indent: int = 480,
                    before: int = 0, after: int = 0, bold: bool = False,
                    page_break: bool = False, keep_next: bool = False,
                    line_height: float = 22.03) -> None:
    style = next((node for node in styles if node.get(f"{{{W}}}styleId") == identifier), None)
    if style is None:
        style = ET.SubElement(styles, f"{{{W}}}style", {
            f"{{{W}}}type": "paragraph", f"{{{W}}}styleId": identifier,
        })
        element(style, "name", val=name)
        element(style, "basedOn", val="Normal")
    properties = element(style, "pPr")
    element(properties, "spacing", before=before, after=after, line=round(line_height * 20), lineRule="exact")
    element(properties, "autoSpaceDE", val=0)
    element(properties, "autoSpaceDN", val=0)
    element(properties, "snapToGrid", val=0)
    element(properties, "ind", firstLine=indent)
    element(properties, "jc", val=align)
    element(properties, "keepNext", val=int(keep_next))
    element(properties, "pageBreakBefore", val=int(page_break))
    run = element(style, "rPr")
    fonts = element(run, "rFonts", ascii="Times New Roman", hAnsi="Times New Roman",
                    eastAsia=cjk, cs="Times New Roman")
    # 主题字体优先级会使 Word 忽略指定字体，因此清除所有 theme 属性。
    for key in list(fonts.attrib):
        if "theme" in key.lower():
            del fonts.attrib[key]
    element(run, "sz", val=round(size * 2))
    element(run, "szCs", val=round(size * 2))
    element(run, "b", val=int(bold))
    element(run, "i", val=0)
    color = element(run, "color", val="000000")
    color.attrib = {f"{{{W}}}val": "000000"}
    element(run, "lang", val="en-US", eastAsia="zh-CN")


def configure_quote_styles(styles: ET.Element) -> None:
    """Map the six nested list widths and paragraph skips of the LaTeX book class."""
    base = styles.find(f"{{{W}}}style[@{{{W}}}styleId='BlockText']")
    # Widths are cumulative. The original book class sets lengths in TeX pt,
    # while OOXML uses twentieths of a 1/72-inch point.
    margin_em = 0.0
    for depth, (width, boundary, inside) in enumerate((
        (2.5, 13, 5), (2.2, 13, 2.5), (1.87, 6, 0),
        (1.7, 3.5, 0), (1, 3.5, 0), (1, 3.5, 0),
    ), 1):
        margin_em += width
        margin = round(margin_em * 12 * 20 * 72 / 72.27)
        for position, before, after in (("", inside, 0), ("First", boundary, 0),
                                        ("Last", inside, boundary), ("Only", boundary, boundary)):
            name = "Block Text" + (f" {depth}" if depth > 1 else "") + (f" {position}" if position else "")
            if depth == 1 and not position:
                style = base
            else:
                style = ET.SubElement(styles, f"{{{W}}}style", {
                    f"{{{W}}}type": "paragraph", f"{{{W}}}styleId": name.replace(" ", ""),
                })
                element(style, "name", val=name)
                element(style, "basedOn", val="BlockText")
                element(style, "next", val="BodyText")
                element(style, "semiHidden")
            properties = element(style, "pPr")
            element(properties, "ind", firstLine=0, left=margin, right=margin)
            element(properties, "spacing", before=round(before * 20 * 72 / 72.27),
                    after=round(after * 20 * 72 / 72.27))


def build(destination: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="zufe-word-reference-") as temporary:
        base = Path(temporary) / "default.docx"
        subprocess.run(["quarto", "pandoc", "-o", str(base),
                        "--print-default-data-file", "reference.docx"], check=True)
        with zipfile.ZipFile(base) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}

    styles = ET.fromstring(files["word/styles.xml"])
    configure_quote_styles(styles)
    defaults = element(element(styles, "docDefaults"), "rPrDefault")
    default_run = element(defaults, "rPr")
    fonts = element(default_run, "rFonts", ascii="Times New Roman", hAnsi="Times New Roman",
                    eastAsia="SimSun", cs="Times New Roman")
    fonts.attrib = {key: value for key, value in fonts.attrib.items() if "theme" not in key.lower()}
    element(default_run, "sz", val=24)
    element(default_run, "lang", val="en-US", eastAsia="zh-CN")
    for identifier in ("Normal", "BodyText", "FirstParagraph"):
        configure_style(styles, identifier, identifier)
    configure_style(styles, "Compact", "Compact", indent=0)
    # Only paragraphs with tall equations need flexible line height. Inherit
    # the original alignment, quote margins, fonts and paragraph spacing.
    for base_style in styles.findall(f"{{{W}}}style"):
        identifier = base_style.get(f"{{{W}}}styleId")
        if identifier not in ("BodyText", "Compact") and not identifier.startswith("BlockText"):
            continue
        name = base_style.find(f"{{{W}}}name").get(f"{{{W}}}val")
        style = ET.SubElement(styles, f"{{{W}}}style", {
            f"{{{W}}}type": "paragraph", f"{{{W}}}styleId": identifier + "Math",
        })
        element(style, "name", val=name + " Math")
        element(style, "basedOn", val=identifier)
        element(style, "semiHidden")
        element(element(style, "pPr"), "spacing", line=441, lineRule="atLeast")
    for level, size, before, after in ((1, 16, 680, 400), (2, 14, 210, 150), (3, 12, 120, 65)):
        configure_style(styles, f"Heading{level}", f"heading {level}", size=size, cjk="SimHei",
                        align="center" if level == 1 else "left", indent=0,
                        before=before, after=after, bold=True, page_break=level == 1, keep_next=True,
                        line_height=24 if level == 1 else 22.03)
    # ctexbook keeps the body font for deeper headings. Measured against
    # 22.03 pt body lines, their extra skips are 17.44 pt and 8.05 pt.
    for level in (4, 5, 6):
        identifier = f"Heading{level}"
        configure_style(styles, identifier, f"heading {level}", bold=True, keep_next=True,
                        align="left", indent=480 if level == 6 else 0, before=349, after=161 if level == 4 else 0)
        style = styles.find(f"{{{W}}}style[@{{{W}}}styleId='{identifier}']")
        run = element(style, "rPr")
        element(run, "iCs", val=0)
        element(run, "bCs", val=1)
        # Linked character styles also carry Pandoc's theme color and italics.
        linked = styles.find(f"{{{W}}}style[@{{{W}}}styleId='{identifier}Char']")
        linked.remove(element(linked, "rPr"))
        linked.append(deepcopy(run))
    # The paragraph after a Word style separator supplies line spacing
    # for the joined text. Only the heading should have a first-line indent.
    body = ET.SubElement(styles, f"{{{W}}}style", {
        f"{{{W}}}type": "paragraph", f"{{{W}}}styleId": "ThesisRunInBody",
    })
    element(body, "name", val="Thesis Run In Body")
    element(body, "basedOn", val="BodyText")
    element(body, "next", val="BodyText")
    properties = element(body, "pPr")
    element(properties, "ind", firstLine=0)
    element(properties, "spacing", before=349, after=0, line=441, lineRule="exact")
    for identifier in ("Caption", "ImageCaption", "TableCaption"):
        configure_style(styles, identifier, identifier, size=12, cjk="KaiTi",
                        align="center", indent=0, before=260 if identifier == "TableCaption" else 200,
                        after=500 if identifier == "ImageCaption" else 80,
                        keep_next=identifier == "TableCaption")
        # 图表与题注同页时，长题注自身也不能在中间断开。
        caption = next(node for node in styles if node.get(f"{{{W}}}styleId") == identifier)
        element(element(caption, "pPr"), "keepLines", val=1)
    configure_style(styles, "Bibliography", "Bibliography", size=12, indent=480)
    configure_style(styles, "FootnoteText", "Footnote Text", size=9, indent=0, line_height=11)
    configure_style(styles, "SourceCode", "Source Code", size=10.5, cjk="FangSong", align="left", indent=0, line_height=15)
    code_style = next(node for node in styles if node.get(f"{{{W}}}styleId") == "SourceCode")
    element(element(code_style, "rPr"), "rFonts", ascii="Courier New", hAnsi="Courier New")
    element(element(code_style, "pPr"), "keepLines", val=1)
    configure_style(styles, "TOCHeading", "TOC Heading", size=16, cjk="SimHei", align="center", indent=0,
                    before=660, after=360, keep_next=True, line_height=24, page_break=True)
    for level in range(1, 10):
        configure_style(styles, f"TOC{level}", f"toc {level}", indent=0, line_height=19.44)
        style = next(node for node in styles if node.get(f"{{{W}}}styleId") == f"TOC{level}")
        element(element(style, "pPr"), "ind", left=(level - 1) * 240, firstLine=0)
        tabs = element(element(style, "pPr"), "tabs")
        ET.SubElement(tabs, f"{{{W}}}tab", {f"{{{W}}}val": "right", f"{{{W}}}leader": "dot", f"{{{W}}}pos": "9072"})
    custom = [
        ("ThesisLogo", "Thesis Logo", dict(align="right", after=860, line_height=130)),
        ("ThesisCoverType", "Thesis Cover Type", dict(size=26, align="center", after=1260, bold=True, line_height=39)),
        ("ThesisPracticeType", "Thesis Practice Type", dict(size=26, align="center", bold=True, line_height=39, keep_next=True)),
        ("ThesisPracticeNumber", "Thesis Practice Number", dict(size=26, align="center", bold=True, after=480, line_height=39)),
        ("GraduateCode", "Graduate Code", dict(size=14, cjk="KaiTi", bold=True, align="left", line_height=20)),
        ("GraduateLogo", "Graduate Logo", dict(align="center", before=280, after=865, line_height=58)),
        ("GraduateEnglishLabel", "Graduate English Label", dict(size=14, bold=True, align="center", line_height=20)),
        ("GraduateDegree", "Graduate Degree", dict(size=30, cjk="LiSu", bold=True, align="center", before=450, after=455, line_height=40)),
        ("GraduateFieldLabel", "Graduate Field Label", dict(size=16, cjk="SimHei", bold=True, align="left", line_height=22)),
        ("GraduateFieldValue", "Graduate Field Value", dict(size=16, cjk="KaiTi", align="center", line_height=22)),
        ("GraduateCoverTitle", "Graduate Cover Title", dict(size=16, cjk="KaiTi", align="center", line_height=22)),
        ("GraduateCoverSubtitle", "Graduate Cover Subtitle", dict(size=12, cjk="KaiTi", align="center", line_height=16)),
        ("GraduateStatementTitle", "Graduate Statement Title", dict(size=16, cjk="SimHei", bold=True, align="center", after=665, line_height=18.4, keep_next=True)),
        ("GraduateStatement", "Graduate Statement", dict(indent=480, line_height=20.3)),
        ("GraduateSalutation", "Graduate Salutation", dict(align="left", line_height=20.3)),
        ("GraduateSignature", "Graduate Signature", dict(align="center", before=900, after=700, line_height=20.3)),
        ("GraduateLastSignature", "Graduate Last Signature", dict(align="center", before=900, line_height=20.3)),
        ("GraduateTitleCN", "Graduate Title CN", dict(size=24, cjk="SimHei", align="center", line_height=42)),
        ("GraduateTitleEN", "Graduate Title EN", dict(size=24, bold=True, align="center", line_height=42)),
        ("GraduateTitleTextCN", "Graduate Title Text CN", dict(size=24, cjk="SimHei", align="center", line_height=23.4)),
        ("GraduateTitleTextEN", "Graduate Title Text EN", dict(size=24, bold=True, align="center", line_height=22.5)),
        ("GraduateSubtitleCN", "Graduate Subtitle CN", dict(size=16, cjk="SimHei", align="center", before=155, line_height=21)),
        ("GraduateSubtitleEN", "Graduate Subtitle EN", dict(size=16, bold=True, align="center", before=155, line_height=21)),
        ("GraduateDateCN", "Graduate Date CN", dict(size=14, cjk="KaiTi", bold=True, align="center", before=6420, line_height=22)),
        ("GraduateDateEN", "Graduate Date EN", dict(size=14, bold=True, align="center", before=6300, line_height=22)),
        ("GraduateBackName", "Graduate Back Name", dict(size=15, align="left", indent=960, after=580, line_height=24)),
        ("GraduateContact", "Graduate Contact", dict(size=14, cjk="KaiTi", align="left", indent=284, line_height=26)),
        ("ThesisCoverTitle", "Thesis Cover Title", dict(size=18, cjk="SimHei", align="center", after=360, line_height=22)),
        ("ThesisCoverSubtitle", "Thesis Cover Subtitle", dict(size=16, cjk="KaiTi", align="center", line_height=20)),
        ("ThesisCoverInfo", "Thesis Cover Info", dict(size=16, align="center", after=80)),
        ("ThesisCoverDate", "Thesis Cover Date", dict(size=14, cjk="SimHei", align="center", before=1220, line_height=20)),
        ("ThesisAbstractTitle", "Thesis Abstract Title", dict(size=16, cjk="SimHei", align="center", before=340, after=260, line_height=20, keep_next=True)),
        ("ThesisAbstractTitleEN", "Thesis Abstract Title EN", dict(size=16, align="center", after=120, line_height=18, bold=True, keep_next=True)),
        ("ThesisAbstractSubtitle", "Thesis Abstract Subtitle", dict(size=14, cjk="KaiTi", align="center", after=940, line_height=20, keep_next=True)),
        ("ThesisAbstractSubtitleEN", "Thesis Abstract Subtitle EN", dict(size=14, align="center", after=940, line_height=20, keep_next=True)),
        ("GraduateAbstractTitle", "Graduate Abstract Title", dict(size=16, cjk="SimHei", align="center", before=304, after=112, line_height=20, keep_next=True)),
        ("GraduateAbstractSubtitle", "Graduate Abstract Subtitle", dict(size=14, cjk="KaiTi", align="center", after=1060, line_height=20, keep_next=True)),
        ("ThesisAbstractCN", "Thesis Abstract CN", dict(cjk="KaiTi", indent=480)),
        ("ThesisKeywords", "Thesis Keywords", dict(indent=480)),
        ("ThesisKeywordsCN", "Thesis Keywords CN", dict(cjk="KaiTi", indent=480, before=240, after=880)),
        ("ThesisStatementTitle", "Thesis Statement Title", dict(size=22, cjk="SimHei", align="center", before=480, after=1000, line_height=26, keep_next=True)),
        ("ThesisStatement", "Thesis Statement", dict(size=15, indent=600, line_height=25.38)),
        ("ThesisBachelorSignature", "Thesis Bachelor Signature", dict(size=15, align="left", before=1200, line_height=25.38)),
        ("ThesisAuthorization", "Thesis Authorization", dict(size=15, indent=600, before=2620, line_height=25.38)),
        ("ThesisSignature", "Thesis Signature", dict(align="right", before=240, after=480)),
        ("ThesisAlgorithm", "Thesis Algorithm", dict(indent=0, align="left")),
        ("ThesisAlgorithmLast", "Thesis Algorithm Last", dict(indent=0, align="left", after=80)),
        ("ThesisAlgorithmCaption", "Thesis Algorithm Caption", dict(indent=0, align="left", before=100, line_height=18, keep_next=True)),
        ("ThesisListingCaption", "Thesis Listing Caption", dict(size=12, align="center", before=160, after=60, keep_next=True)),
        ("ThesisCodeLine", "Thesis Code Line", dict(size=9, cjk="FangSong", align="left", line_height=16.7)),
        ("ThesisListMarker", "Thesis List Marker", dict(indent=0, align="left", keep_next=True)),
        ("ThesisCodeBefore", "Thesis Code Before", dict(size=1, line_height=6, keep_next=True)),
        ("ThesisCodeAfter", "Thesis Code After", dict(size=1, line_height=9)),
        ("ThesisTable", "Thesis Table", dict(size=10.5, indent=0, line_height=18.9)),
        ("ThesisTableHeader", "Thesis Table Header", dict(size=10.5, indent=0, after=120, line_height=18.9)),
        ("ThesisTableAfter", "Thesis Table After", dict(size=1, after=300, line_height=1, keep_next=True)),
        ("ThesisFigure", "Thesis Figure", dict(indent=0, align="center", before=160, after=160, keep_next=True)),
        ("ThesisBackCover", "Thesis Back Cover", dict(indent=0, before=200)),
        ("ThesisUnnumberedChapter", "Thesis Unnumbered Chapter", dict(size=16, cjk="SimHei", align="center", before=880, after=320, line_height=24, page_break=True, keep_next=True)),
        ("ThesisEquation", "Thesis Equation", dict(indent=0, align="center", before=380, after=120, line_height=22.03)),
        ("ThesisEquationNumber", "Thesis Equation Number", dict(indent=0, align="right", before=300, after=120, line_height=22.03)),
    ]
    for identifier, name, options in custom:
        configure_style(styles, identifier, name, **{"indent": 0, **options})
    # Without a subtitle, the unnumbered placeholder chapter in the upstream
    # still leaves room between the thesis title and the abstract paragraph.
    for identifier, after in (("ThesisAbstractTitle", 740), ("ThesisAbstractTitleEN", 1065),
                              ("GraduateAbstractTitle", 800)):
        title = styles.find(f"{{{W}}}style[@{{{W}}}styleId='{identifier}']")
        only = deepcopy(title)
        only.set(f"{{{W}}}styleId", identifier + "Only")
        name = element(only, "name")
        name.set(f"{{{W}}}val", name.get(f"{{{W}}}val") + " Only")
        element(element(only, "pPr"), "spacing", after=after)
        styles.append(only)
    for identifier in ("GraduateFieldValue", "GraduateCoverSubtitle", "GraduateBackName"):
        style = styles.find(f"{{{W}}}style[@{{{W}}}styleId='{identifier}']")
        element(element(element(style, "pPr"), "pBdr"), "bottom", val="single", sz=4, space=1)
    code_line = next(node for node in styles if node.get(f"{{{W}}}styleId") == "ThesisCodeLine")
    element(element(code_line, "rPr"), "rFonts", ascii="Latin Modern Mono 9 Regular", hAnsi="Latin Modern Mono 9 Regular")
    inline_code = next(node for node in styles if node.get(f"{{{W}}}styleId") == "VerbatimChar")
    element(element(inline_code, "rPr"), "rFonts", ascii="Latin Modern Mono 12 Regular", hAnsi="Latin Modern Mono 12 Regular")
    element(element(inline_code, "rPr"), "shd", val="clear", fill="FFFFFF")
    for identifier in ("ThesisAlgorithm", "ThesisAlgorithmLast"):
        style = next(node for node in styles if node.get(f"{{{W}}}styleId") == identifier)
        ET.SubElement(element(element(style, "pPr"), "tabs"), f"{{{W}}}tab", {f"{{{W}}}val": "left", f"{{{W}}}pos": "400"})
    for identifier, sides in (("ThesisAlgorithmCaption", ("top", "bottom")), ("ThesisAlgorithmLast", ("bottom",))):
        style = next(node for node in styles if node.get(f"{{{W}}}styleId") == identifier)
        for side in sides:
            element(element(element(style, "pPr"), "pBdr"), side, val="single", sz=6 if side == "top" else 4)
    number = ET.SubElement(styles, f"{{{W}}}style", {f"{{{W}}}type": "character", f"{{{W}}}styleId": "ThesisAlgorithmNumber"})
    element(number, "name", val="Thesis Algorithm Number")
    element(element(number, "rPr"), "sz", val=18)
    logo = next(node for node in styles if node.get(f"{{{W}}}styleId") == "ThesisLogo")
    element(element(logo, "pPr"), "spacing", lineRule="atLeast")
    element(element(logo, "pPr"), "ind", right=540)
    # The fixed cover label ends in a full-width closing parenthesis. Its right
    # side bearing shifts the visible ink left of the centered text advance.
    cover_type = next(node for node in styles if node.get(f"{{{W}}}styleId") == "ThesisCoverType")
    element(element(cover_type, "pPr"), "ind", left=280)
    graduate_logo = next(node for node in styles if node.get(f"{{{W}}}styleId") == "GraduateLogo")
    element(element(graduate_logo, "pPr"), "spacing", lineRule="atLeast")
    figure = next(node for node in styles if node.get(f"{{{W}}}styleId") == "ThesisFigure")
    element(element(figure, "pPr"), "spacing", lineRule="atLeast")
    equation = next(node for node in styles if node.get(f"{{{W}}}styleId") == "ThesisEquation")
    element(element(equation, "pPr"), "spacing", lineRule="atLeast")
    # 多行公式是一个数学对象；页尾放不下时整体移到下一页。
    element(element(equation, "pPr"), "keepLines", val=1)
    unnumbered = next(node for node in styles if node.get(f"{{{W}}}styleId") == "ThesisUnnumberedChapter")
    element(element(unnumbered, "pPr"), "outlineLvl", val=0)
    # Unlisted headings keep the same layout but do not enter Word's native TOC.
    for suffix, base in [("Chapter", "ThesisUnnumberedChapter"), *[(f"Heading {i}", f"Heading{i}") for i in range(1, 10)]]:
        name = f"Thesis Unlisted {suffix}"
        style = ET.SubElement(styles, f"{{{W}}}style", {
            f"{{{W}}}type": "paragraph", f"{{{W}}}styleId": name.replace(" ", ""),
        })
        element(style, "name", val=name)
        element(style, "basedOn", val=base)
        element(element(style, "pPr"), "outlineLvl", val=9)
    signature = next(node for node in styles if node.get(f"{{{W}}}styleId") == "ThesisBachelorSignature")
    element(element(signature, "pPr"), "ind", left=900, firstLine=0)
    tabs = element(element(signature, "pPr"), "tabs")
    for position in (7260, 8020, 8760):
        ET.SubElement(tabs, f"{{{W}}}tab", {f"{{{W}}}val": "left", f"{{{W}}}pos": str(position)})
    configure_style(styles, "Header", "Header", size=9, align="center", indent=0, line_height=12)
    configure_style(styles, "Footer", "Footer", size=10.5, align="center", indent=0, line_height=12)
    hyperlink = next(node for node in styles if node.get(f"{{{W}}}styleId") == "Hyperlink")
    element(element(hyperlink, "rPr"), "color", val="000000").attrib = {f"{{{W}}}val": "000000"}
    element(element(hyperlink, "rPr"), "u", val="none")
    # Add the TeX number glue to the dot glyph, without literal spaces in
    # references, bookmarks, or editable contents entries.
    for name, twips in (("Section Point", 80), ("Subsection Point", 60), ("Heading Space", 10)):
        style = ET.SubElement(styles, f"{{{W}}}style", {
            f"{{{W}}}type": "character", f"{{{W}}}styleId": "Thesis" + name.replace(" ", ""),
        })
        element(style, "name", val="Thesis " + name)
        element(style, "basedOn", val="DefaultParagraphFont")
        element(element(style, "rPr"), "spacing", val=twips)
    for suffix, font in (("AbstractLabel", "SimHei"), ("Song", "SimSun"), ("Hei", "SimHei"), ("Kai", "KaiTi"),
                         ("Fang", "FangSong"), ("Li", "LiSu")):
        style = ET.SubElement(styles, f"{{{W}}}style", {
            f"{{{W}}}type": "character", f"{{{W}}}styleId": f"Thesis{suffix}",
        })
        element(style, "name", val="Thesis Abstract Label" if suffix == "AbstractLabel" else f"Thesis {suffix}")
        element(style, "basedOn", val="DefaultParagraphFont")
        element(element(style, "rPr"), "rFonts", eastAsia=font)
    toc_link = ET.SubElement(styles, f"{{{W}}}style", {
        f"{{{W}}}type": "character", f"{{{W}}}styleId": "ThesisTOCLink",
    })
    element(toc_link, "name", val="Thesis TOC Link")
    element(toc_link, "basedOn", val="DefaultParagraphFont")
    element(element(toc_link, "rPr"), "color", val="000000")
    element(element(toc_link, "rPr"), "u", val="none")
    table = next(node for node in styles if node.get(f"{{{W}}}styleId") == "Table")
    table.set(f"{{{W}}}styleId", "ThesisTableStyle")
    table.attrib.pop(f"{{{W}}}default", None)
    element(table, "name", val="Thesis Table Style")
    table_properties = element(table, "tblPr")
    for node in table_properties.findall(f"{{{W}}}tblInd"):
        table_properties.remove(node)
    element(table_properties, "jc", val="center")
    for side in ("left", "right"):
        element(element(table_properties, "tblCellMar"), side, w=60, type="dxa")
    borders = element(table_properties, "tblBorders")
    for side in ("top", "bottom"):
        element(borders, side, val="single", sz=8, color="000000")
    for side in ("left", "right", "insideH", "insideV"):
        element(borders, side, val="nil")
    first_row = next(node for node in table.findall(f"{{{W}}}tblStylePr") if node.get(f"{{{W}}}type") == "firstRow")
    element(element(element(first_row, "tcPr"), "tcBorders"), "bottom", val="single", sz=4, color="000000")
    table_run = element(table, "rPr")
    element(table_run, "sz", val=21)
    element(table_run, "rFonts", ascii="Times New Roman", hAnsi="Times New Roman", eastAsia="SimSun")
    table_para = element(table, "pPr")
    element(table_para, "ind", firstLine=0)
    element(table_para, "spacing", before=0, after=0, line=360, lineRule="auto")
    order_properties(styles)
    files["word/styles.xml"] = ET.tostring(styles, encoding="utf-8", xml_declaration=True)

    # TeX's monospaced face may not be registered with the desktop application.
    # Tell Word to choose a fixed-pitch substitute, instead of Times New Roman.
    font_table = ET.fromstring(files["word/fontTable.xml"])
    for face in ("Latin Modern Mono 9 Regular", "Latin Modern Mono 12 Regular"):
        mono = ET.SubElement(font_table, f"{{{W}}}font", {f"{{{W}}}name": face})
        element(mono, "altName", val="Courier New")
        element(mono, "family", val="modern")
        element(mono, "pitch", val="fixed")
    files["word/fontTable.xml"] = ET.tostring(font_table, encoding="utf-8", xml_declaration=True)

    document = ET.fromstring(files["word/document.xml"])
    body = document.find(f"{{{W}}}body")
    assert body is not None
    body.clear()
    section = ET.SubElement(body, f"{{{W}}}sectPr")
    ET.SubElement(section, f"{{{W}}}headerReference", {f"{{{W}}}type": "default", f"{{{R}}}id": "rIdZufeHeader"})
    ET.SubElement(section, f"{{{W}}}footerReference", {f"{{{W}}}type": "default", f"{{{R}}}id": "rIdZufeFooter"})
    element(section, "pgSz", w=11906, h=16838)
    element(section, "pgMar", top=1984, right=1417, bottom=1417, left=1417, header=1492, footer=932, gutter=0)
    element(section, "pgNumType", fmt="decimal", start=1)
    files["word/document.xml"] = ET.tostring(document, encoding="utf-8", xml_declaration=True)
    footer = ET.Element(f"{{{W}}}ftr")
    paragraph = ET.SubElement(footer, f"{{{W}}}p")
    element(element(paragraph, "pPr"), "pStyle", val="Footer")
    element(element(paragraph, "pPr"), "jc", val="center")
    field = ET.SubElement(paragraph, f"{{{W}}}fldSimple", {f"{{{W}}}instr": " PAGE "})
    text = ET.SubElement(ET.SubElement(field, f"{{{W}}}r"), f"{{{W}}}t")
    text.text = "1"
    files["word/footer1.xml"] = ET.tostring(footer, encoding="utf-8", xml_declaration=True)
    header = ET.Element(f"{{{W}}}hdr")
    paragraph = ET.SubElement(header, f"{{{W}}}p")
    properties = element(paragraph, "pPr")
    element(properties, "pStyle", val="Header")
    element(properties, "jc", val="center")
    element(element(properties, "pBdr"), "bottom", val="single", sz=4, space=2)
    field = ET.SubElement(paragraph, f"{{{W}}}fldSimple", {f"{{{W}}}instr": ' DOCPROPERTY "ThesisRunningHeader" '})
    run = ET.SubElement(field, f"{{{W}}}r")
    element(element(run, "rPr"), "sz", val=18)
    element(run, "t").text = "学位论文"
    files["word/header1.xml"] = ET.tostring(header, encoding="utf-8", xml_declaration=True)
    # A new review section needs explicit empty parts to stop Word from
    # inheriting the thesis running header and footer across a section break.
    for name, tag in (("header", "hdr"), ("footer", "ftr")):
        empty = ET.Element(f"{{{W}}}{tag}")
        element(empty, "p")
        files[f"word/{name}2.xml"] = ET.tostring(empty, encoding="utf-8", xml_declaration=True)

    relationships = ET.fromstring(files["word/_rels/document.xml.rels"])
    content_types = ET.fromstring(files["[Content_Types].xml"])
    for part in ("footer", "header"):
        for number, prefix in ((1, "rIdZufe"), (2, "rIdZufeReview")):
            name = f"{part}{number}.xml"
            ET.SubElement(relationships, f"{{{REL}}}Relationship", {
                "Id": prefix + part.title(), "Type": f"{R}/{part}", "Target": name,
            })
            ET.SubElement(content_types, f"{{{CT}}}Override", {
                "PartName": f"/word/{name}",
                "ContentType": f"application/vnd.openxmlformats-officedocument.wordprocessingml.{part}+xml",
            })
    # Pandoc copies relationship nodes into a fresh root; avoid orphaned ns0 prefixes.
    ET.register_namespace("", REL)
    files["word/_rels/document.xml.rels"] = ET.tostring(relationships, encoding="utf-8", xml_declaration=True)
    ET.register_namespace("", CT)
    files["[Content_Types].xml"] = ET.tostring(content_types, encoding="utf-8", xml_declaration=True)
    settings = ET.fromstring(files["word/settings.xml"])
    element(settings, "characterSpacingControl", val="compressPunctuation")
    element(settings, "updateFields", val="true")
    captions = element(settings, "captions")
    for label, position in (("图", "below"), ("表", "above"), ("式", "below")):
        ET.SubElement(captions, f"{{{W}}}caption", {
            f"{{{W}}}name": label, f"{{{W}}}pos": position, f"{{{W}}}numFmt": "decimal",
        })
    files["word/settings.xml"] = ET.tostring(settings, encoding="utf-8", xml_declaration=True)
    # 不记录构建时间和作者身份，使提交的二进制资源可重复生成。
    files["docProps/core.xml"] = b'<?xml version="1.0"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"/>'
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    print(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "_extensions/zufe-thesis/docx/reference.docx")
    build(parser.parse_args().output)
