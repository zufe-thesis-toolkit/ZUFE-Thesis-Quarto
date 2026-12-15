#import "../styles/fonts.typ": fonts
#import "fit.typ": fit-block, fit-line, single-line
#import "../styles/paragraph.typ": cjk-paragraph

// 固定页面坐标以 PDF 点为单位，定位文字基线。
#let at-baseline(y, body, x: 25mm, width: 160mm) = place(top + left, dx: x, dy: y,
  block(width: width)[#set text(top-edge: 0pt, bottom-edge: 0pt); #body])

#let bachelor-cover(config) = context {
  let logo = if config.anonymous { "../../../zufe-quarto-assets/InitFile/anonyLogo.png" } else { "../../../zufe-quarto-assets/InitFile/schoolLogo.png" }
  // 匿名校徽宽高比不同，后续封面字段随正常文档流下移。
  let logo-width = 141.7326pt
  let logo-top = if config.anonymous { 55.4746pt } else { 55.471pt }
  let logo-shift = measure(image(logo, width: logo-width)).height - measure(image("../../../zufe-quarto-assets/InitFile/schoolLogo.png", width: logo-width)).height + logo-top - 55.471pt
  let first-name = if config.anonymous { "匿名" } else { config.author }
  let first-row-height = measure(text(font: fonts.song, size: 16pt,
    top-edge: "bounds", bottom-edge: 0pt, "学生姓名：" + single-line(first-name))).height
  let fields-shift = first-row-height - 13.1875pt
  let cover-baseline(y, body, ..args) = at-baseline(y + logo-shift, body, ..args)
  let cover-heading(y, body) = cover-baseline(y, align(center,
    text(font: fonts.song, size: 26pt, weight: "bold", tracking: .12em, body)))
  let spaced-title(value) = value.clusters().join(h(5mm))
  page(margin: 0pt, header: none, footer: none, background: none, foreground: none, numbering: none)[
  #set par(first-line-indent: 0pt, leading: 12pt)
  #let practice-offset = if config.report-style == 0 { 0pt } else { .6718pt }
  #place(top + left, dx: 354.331pt, dy: logo-top, image(logo, width: logo-width))
  #if config.report-style == 0 {
    // 零宽间隔保留括号内侧原有的紧排。
    cover-heading(247.212pt, move(dx: .85pt)[#spaced-title("本科生毕业论文")（#h(0pt)设计#h(0pt)）])
  } else {
    cover-heading(247.212pt, spaced-title("本科生专业实践报告"))
    cover-heading(287.773pt, [（#h(0pt)专业实践#(config.report-style)）])
  }
  #cover-baseline(336.668pt + practice-offset, fit-block(160mm, 115pt)[
    #set align(center)
    #set par(leading: 27.975pt, spacing: 0pt, justify: false)
    #set text(font: fonts.hei, size: 17.9328pt)
    #text(font: fonts.hei)[题目：]#config.title
    #if config.subtitle != "" {
      parbreak(); v(37.126pt); text(font: fonts.kai, size: 15.9402pt)[—–#config.subtitle]
    }
  ])
  #for (i, pair) in (
    ([学生姓名：], config.author), ([学#h(11mm)号：], config.student-id),
    ([指导教师：], config.supervisor), ([所在学院：], config.department),
    ([专业名称：], config.major), ([班#h(11mm)级：], config.class),
  ).enumerate() {
    let y = 490.685pt + practice-offset + fields-shift + i * 34.56pt
    cover-baseline(y, text(font: fonts.song, size: 16pt, pair.first()), x: 52mm, width: 30mm)
    let value-x = if i in (1, 5) { 230.583pt } else { 231.402pt }
    let value = if config.anonymous { "匿名" } else { pair.last() }
    cover-baseline(y, align(center, text(font: fonts.song, size: 16pt, fit-line(78mm, value))), x: value-x, width: 78mm)
    place(top + left, dx: value-x, dy: y + logo-shift + 10.46pt, line(length: 78mm, stroke: .9963pt))
  }
  #cover-baseline(751.845pt + practice-offset + fields-shift, align(center, text(font: fonts.hei, size: 14pt, fit-line(160mm, config.date-cn))))
  ]
}

#let bachelor-statement(config) = page(margin: 0pt, header: none, footer: none, background: none, foreground: none, numbering: none)[
  #at-baseline(145.776pt, align(center, text(font: fonts.hei, size: 22pt)[声明及论文使用的授权]))
  #for (y, paragraph) in (
    (217.253pt, "本人郑重声明所呈交的论文是我个人在导师的指导下独立完成的。除了文中特别加以标注和致谢的地方外，论文中不包含其他人已经发表或撰写的研究成果。"),
    (510.182pt, "本人同意" + config.school + "有关保留使用学位论文的规定，即：学校有权保留送交论文的复印件，允许论文被查阅和借阅；学校可以上网公布全部内容，可以采用影印、缩印或其他复制手段保存论文。"),
  ) {
    at-baseline(y, [
      #set text(font: fonts.song, size: 15pt)
      #cjk-paragraph(paragraph)
    ])
  }
  #for y in (353.665pt, 646.593pt) {
    at-baseline(y, text(size: 15pt)[论文作者签名：], x: 116.5pt, width: 160pt)
    at-baseline(y, text(size: 15pt)[年#h(8mm)月#h(8mm)日], x: 434.1pt, width: 100pt)
  }
]
