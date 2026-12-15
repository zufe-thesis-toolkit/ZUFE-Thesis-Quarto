#import "../styles/fonts.typ": fonts
#import "fit.typ": wrap-tokens, single-line

// 学校 A4 原表的单元格中心和可用宽高，单位为 PDF 点，原点在左上角。
#let practice-fields = (
  ("department", 250.6, 155.3, 181, 30),
  ("author", 458.7, 155.3, 94, 30),
  ("title", 315.2, 200.6, 380, 46),
)
#let fields = (
  bachelor: (
    ("department", 222.5, 151.9, 156, 19),
    ("class", 436.9, 151.9, 126, 19),
    ("student-id", 222.5, 177.1, 156, 22),
    ("author", 436.9, 177.1, 126, 22),
    ("title", 322.2, 204.2, 355, 23),
  ),
  practice-1: practice-fields,
  practice-2: practice-fields,
  master: (("title", 334.6, 172.7, 379, 24), ("major", 242.4, 203.5, 195, 27)),
  doctor: (("title", 331.8, 171.8, 379, 23), ("major", 216.7, 200.0, 149, 24)),
)

#let fill-cell(value, x, y, width, height) = context {
  let width = width * 1pt
  let height = height * 1pt
  let value = single-line(value)
  if value == "" { return }
  let fitted = none
  let used = 0pt
  for size in range(12, 7, step: -1) {
    fitted = block(width: width)[
      #set align(center)
      #set text(size: size * 1pt, top-edge: "bounds", bottom-edge: "bounds")
      #set par(first-line-indent: 0pt, spacing: 0pt, justify: false, leading: .2em)
      #wrap-tokens(width, value)
    ]
    used = measure(fitted).height
    if used <= height { break }
  }
  if used > height {
    fitted = scale((height / used) * 100%, reflow: true, fitted)
    used = height
  }
  let used-width = measure(fitted).width
  place(top + left, dx: x * 1pt - used-width / 2, dy: y * 1pt - used / 2, fitted)
}

// 表格线及印刷文字均由 Typst 绘制。学校原件出处见 assets/review/sources.json。
#let rules(start, end, ys, vertical: false, stroke: .48pt) = {
  for y in ys {
    let (x1, y1, x2, y2) = if vertical { (y, start, y, end) } else { (start, y, end, y) }
    place(top + left, dx: x1 * 1pt, dy: y1 * 1pt,
      line(end: ((x2 - x1) * 1pt, (y2 - y1) * 1pt), stroke: stroke))
  }
}

#let frame(x, right, y, bottom, rows) = {
  rules(x, right, (y, ..rows, bottom))
  rules(y, bottom, (x, right), vertical: true)
}

#let label(x, y, body, size: 12pt, font: "SimSun", bold: false) = {
  place(top + left, dx: x * 1pt, dy: y * 1pt, box[
    #set text(font: font, size: size, weight: if bold { "bold" } else { "regular" },
      top-edge: 0pt, bottom-edge: 0pt, tracking: 0pt, cjk-latin-spacing: none)
    #if bold { set text(stroke: size * .04015); body } else { body }
  ])
}

#let vertical-text(x, ys, value, size: 12pt) = {
  for (y, char) in ys.zip(value.clusters()) { label(x, y, char, size: size) }
}

#let practice(style) = {
  label(154.60, 95.03, [浙江财经大学本科专业实践#h(4.5pt)#style#h(4.5pt)评阅单], font: "SimHei", size: 18pt)
  frame(84.95, 510.95, 135.59, 719.99, ())
  frame(85.91, 509.99, 136.55, 719.03, (173.99, 227.27, 555.35))
  rules(136.55, 173.99, (155.51, 345.59, 407.27), vertical: true)
  rules(173.99, 719.03, (120.47,), vertical: true)
  label(102.50, 159.83, [学#h(12pt)院])
  label(352.35, 159.83, "学生姓名")
  vertical-text(97.05, (193.43, 216.71), "题目")
  vertical-text(97.05, (341.27, 364.55, 388.07, 411.35, 434.87, 454.31), "指导教师意见")
  vertical-text(97.05, (618.23, 641.51, 665.03, 688.31), "学院意见")
  label(381.59, 524.39, "签名")
  label(399.59, 700.07, "签名")
  label(112.55, 759.83, "注：本页前二栏由学生填写")
}

#let bachelor() = {
  label(137.58, 120.96, "浙江财经大学本科生毕业论文（设计）评阅单", size: 16.08pt, font: "SimHei")
  frame(79.92, 504.48, 140.16, 714.24, (163.68, 190.56, 217.92, 429.12, 604.80))
  rules(140.16, 714.24, (139.92,), vertical: true)
  rules(140.16, 190.56, (305.04, 369.36), vertical: true)
  for (x, y, value) in ((89.04, 155.82, "学院"), (89.04, 181.26, "学号"),
                         (316.41, 155.82, "班级"), (316.41, 181.26, "姓名")) {
    label(x, y, value.clusters().join(h(18pt)), bold: true)
  }
  label(86.04, 208.38, "论文题目", bold: true)
  vertical-text(103.04, (260.40, 287.76, 314.88, 342.24, 369.60, 396.72), "指导教师意见", size: 13.92pt)
  vertical-text(103.04, (449.28, 476.40, 503.76, 531.12, 558.48, 585.60), "评阅教师意见", size: 13.92pt)
  label(373.29, 401.76, "签名：")
  label(377.79, 544.32, "签名：")
  for (x, y) in ((409.29, 421.44), (415.29, 563.76), (427.14, 706.32)) {
    label(x, y, [年#h(15pt)月#h(21pt)日])
  }
  label(98.04, 636.24, "论文")
  label(92.04, 659.76, "（设计）")
  label(98.04, 683.04, "成绩")
  label(169.44, 626.40, "经答辩小组评议，并由学院答辩委员会核定，该学生的本科毕", font: "SimHei", bold: true)
  label(145.44, 652.32, [业论文（设计）最终成绩为#h(21.36pt)。], font: "SimHei", bold: true)
  rules(289.44, 310.80, (655.32,), stroke: .72pt)
  label(328.18, 652.32, "（评议情况记录详见答辩记录本）", size: 10.56pt)
  label(215.79, 680.88, "毕业论文（设计）答辩委员会主任签字：")
  label(106.56, 726.48, "注：本页前三栏由学生填写。")
}

#let page-count(x, number) = label(x, 791.99, [第#number#h(0pt)页，共#h(1.52pt)3#h(1.52pt)页], size: 9.12pt, font: fonts.song)

// 硕博评阅书的一级指标、二级指标、评价要点、分值相同的部分共用。
// 两份原表列宽和行高不同，按各自的断行排版。
#let graduate(doctor) = {
  let choose(m, d) = if doctor { d } else { m }
  let x = choose(68.39, 65.75)
  let col2 = choose(140.39, 137.75)
  let col3 = choose(200.15, 197.27)
  let col4 = choose(422.39, 404.39)
  let col5 = choose(471.11, 465.83)
  let split = choose(298.55, 295.67)
  let bottom = choose(741.59, 730.31)
  let rows = choose(
    (187.43, 219.59, 247.43, 416.87, 545.99, 594.47, 642.23, 667.91),
    (185.75, 214.31, 242.15, 348.47, 486.47, 534.71, 599.27, 639.35))
  let inner = choose((295.19, 379.67, 439.67, 471.35, 508.79, 569.99, 619.43),
    (273.83, 311.03, 380.15, 411.83, 449.03, 510.47, 566.39))
  frame(x, choose(528.71, 525.83), 157.91, bottom, rows)
  rules(col2, col4, inner)
  if not doctor { rules(col3, col4, (279.11, 342.23)) }
  rules(157.91, rows.at(6), (col2,), vertical: true)
  rules(rows.at(1), rows.at(6), (col3, col5), vertical: true)
  rules(rows.first(), rows.at(6), (col4,), vertical: true)
  rules(rows.first(), rows.at(1), (choose(344.39, split),), vertical: true)
  rules(rows.at(6), bottom, (split,), vertical: true)

  // 评阅书原版将每次字距调整向零取整到 1/1000 em，余量留给下个字。
  let spaced(chars, size, spacing) = {
    let rest = 0pt
    let row = ()
    for (i, char) in chars.enumerate() {
      if i > 0 {
        rest += spacing(i)
        let extra = calc.trunc(calc.round(rest / size * 1000, digits: 6)) * size / 1000
        row.push(h(extra))
        rest -= extra
      }
      row.push(char)
    }
    row.join()
  }
  let heading(x, y, value) = {
    label(x, y, spaced(value.clusters(), 22.08pt, _ => 3.005pt), size: 22.08pt, bold: true)
  }
  heading(choose(223.29, 220.44), 102.92, "浙江财经大学")
  heading(choose(110.41, 107.56), 141.80, choose("硕士", "博士") + "学位论文评阅书（校内评审）")
  let first = choose(80.51, 77.63)
  let second = choose(146.34, 143.46)
  let score = choose(440.65, 429.02)
  label(first, choose(177.11, 176.15), "论文题目")
  label(first, choose(207.83, 204.47), "专业名称")
  label(choose(359.27, 326.09), choose(207.83, 204.47), "送审编号")
  for (origin, name) in (
    (first, "一级指标"), (second, "二级指标"), (choose(287.35, 276.89), "评价要点"),
    (score - 6, "满分"), (choose(487.77, 483.93), "评分"),
  ) { label(origin, choose(237.83, 232.55), name) }
  for (name, y, points) in (
    ("选题与综述", choose(336.71, 299.75), "15"), ("内容与结构", choose(485.99, 421.91), "35"),
    ("创新性", choose(574.79, 515.03), "35"), ("格式规范", choose(622.79, 571.43), "15"),
  ) {
    label(first + (4 - name.clusters().len()) * 6, y, name)
    label(score, y, points)
  }
  let ys = choose((275.75, 341.75, 402.71, 432.71, 460.07, 494.39, 531.83, 562.55, 586.79, 611.51, 635.27),
    (262.31, 296.87, 334.31, 368.63, 400.31, 434.87, 472.07, 502.79, 527.03, 555.11, 587.27))
  for (y, name) in ys.zip(("理论意义", "现实意义", "文献综述", "论文结构", "研究方法", "论文表述",
                            "主要结论", "方法创新", "观点创新", "参考文献", "论文格式")) {
    label(second - if name in ("参考文献", "论文格式") { .43 } else { 0 }, y, name)
  }

  // 原表评价栏中的标点按半字宽排，非末行将空白分配到字间及标点后。
  // 原稿半角标点额外伸展半个字，按硕博原表各自的汉字伸展量折算（TeX pt）。
  let stretch = 1 + 6.0225 / choose(1.29485, 1.17009)
  let paragraph(y, ..lines) = {
    let width = choose(211.35, 196.32)
    for (i, value) in lines.pos().enumerate() {
      let chars = value.clusters()
      let punct(c) = c in ("，", "。", "；", "、", "：")
      let count = chars.filter(punct).len()
      let inner = chars.slice(0, -1).filter(punct).len()
      let spaces = chars.len() - 1 - count - inner
      let slack = width - 12 * chars.len() + 6 * count
      // 行末的逗号、顿号只保留右侧可见笔画。
      if chars.last() == "，" { slack += 2.672 }
      if chars.last() == "、" { slack += 1.734 }
      let gap = if i + 1 == lines.pos().len() { 0 } else { slack / (spaces + stretch * inner) }
      let row = spaced(chars, 12pt, j => {
        if punct(chars.at(j - 1)) { (-6 + gap * stretch) * 1pt }
        else if not punct(chars.at(j)) { gap * 1pt }
        else { 0pt }
      })
      label(choose(205.67, 202.79), y + i * 15.6, row)
    }
  }
  if doctor {
    paragraph(254.63, "选题是否为学科前沿，或具有较大的", "理论意义。")
    paragraph(289.19, "是否有较大的实用价值及现实意义，", "或是否有助于解决某个具体问题。")
    paragraph(326.39, "对本学科及相关学科领域发展状况和", "学术动态的了解程度。")
    paragraph(360.95, "是否条理清楚，层次分明，具有逻辑性。")
    paragraph(392.63, "研究方法应用是否得当，与研究目标", "是否匹配。")
    paragraph(426.95, "是否思路清晰，有说服力；数据是否翔", "实、准确。")
    paragraph(464.39, "是否能反映论文主要成果，论文提出", "的新见解所具有的价值。")
    paragraph(547.19, "引文和参考他人观点是否符合学术规", "范。")
  } else {
    paragraph(259.91, "学术型论文：选题是否为学科前沿，或具", "有较大的理论意义。")
    paragraph(291.59, "专业学位论文：是否具有一定理论价值。")
    paragraph(307.43, "学术型论文：是否有较大的实用价值及", "现实意义，或是否有助于解决某个具体问", "题。")
    paragraph(357.59, "专业学位论文：是否有较大的应用价值及", "现实意义，或可能取得较大的经济效益。")
    paragraph(395.03, "对本学科及相关学科领域发展状况和学", "术动态的了解程度。")
    paragraph(432.71, "是否条理清楚，层次分明，具有逻辑性。")
    paragraph(452.15, "研究方法应用是否得当，与研究目标是否", "匹配。")
    paragraph(486.71, "是否思路清晰，有说服力；数据是否翔实、", "准确。")
    paragraph(524.15, "是否能反映论文主要成果，论文提出的新", "见解所具有的价值。")
    paragraph(611.51, "引文和参考他人观点是否符合学术规范。")
  }
  paragraph(ys.at(7), "论文在研究方法上的科学性，合理性。")
  paragraph(ys.at(8), "论文在研究结论上是否有新意。")
  paragraph(ys.last(), "论文格式是否符合学术规范。")
  label(choose(171.54, 168.66), choose(659.51, 623.75), "总分")
  label(choose(159.54, 156.66), choose(709.19, 681.35), "总体评价")
  for (i, (rank, condition)) in (
    ("A.优秀", "成绩≥90 分"), ("B.良好", "80 分≤成绩＜90 分"),
    ("C.合格", "70 分≤成绩＜80 分"), ("D.不合格", "成绩＜70 分"),
  ).enumerate() {
    let y = choose(685.91, 665.75) + i * 15.6
    let x = choose(305.13, 302.25)
    place(top + left, dx: (x + .24) * 1pt, dy: (y - 8.4) * 1pt, square(size: 8.16pt, stroke: .48pt))
    label(x + 12.63, y, [#rank#h(-.421em)（#condition）])
  }
  page-count(choose(269.27, 266.39), 1)
}

#let sheet = page.with(paper: "a4", margin: 0pt, header: none, footer: none,
  numbering: none, background: none, foreground: none)

#let review-form(config) = {
  let kind = if config.degree == "bachelor" and config.report-style != 0 {
    "practice-" + str(config.report-style)
  } else { config.degree }
  set text(font: if kind == "bachelor" { "SimSun" } else { fonts.song },
    lang: "zh", region: "CN", weight: "regular", fill: black, hyphenate: false, overhang: false)
  set par(first-line-indent: 0pt, spacing: 0pt, justify: false)
  sheet({
    if kind == "bachelor" { bachelor() }
    else if config.degree == "bachelor" { practice(config.report-style) }
    else { graduate(kind == "doctor") }
    for (field, x, y, width, height) in fields.at(kind) {
      fill-cell(config.at(field), x, y, width, height)
    }
  })
  if config.degree != "bachelor" {
    let comments(number, title, x, right, y, header, bottom, baseline) = sheet[
      #frame(x, right, y, bottom, (header,))
      #label((x + right) / 2 - 60, baseline, title, bold: true)
      #page-count((x + right) / 2 - 29.28, number)
    ]
    let assessment = comments.with(2, "对学位论文的学术评语")
    if kind == "master" { assessment(70.31, 526.79, 87.59, 126.47, 758.63, 111.17) }
    else { assessment(67.43, 523.91, 71.99, 110.87, 766.55, 95.57) }
    comments(3, "论文的不足之处和建议", 70.31, 527.03, 73.19, 111.83, 744.23, 96.77)
  }
}
