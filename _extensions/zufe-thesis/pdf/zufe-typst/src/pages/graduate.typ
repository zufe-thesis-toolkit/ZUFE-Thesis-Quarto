// 硕博固定页面共用上游的版式。
#import "../styles/fonts.typ": fonts, fixed-latin-line
#import "bachelor.typ": at-baseline
#import "fit.typ": fit-block, fit-line, single-line
#import "../styles/paragraph.typ": cjk-paragraph

#let graduate-cover(config) = page(margin: 0pt, header: none, footer: none, background: none, foreground: none, numbering: none)[
  #set par(first-line-indent: 0pt, justify: false, spacing: 0pt)
  #at-baseline(112.880pt, align(right, text(font: fonts.kai, size: 14pt, weight: "bold")[学校代码：#h(.5em)#config.school-code#h(12mm)]))
  #at-baseline(148.608pt, align(right, text(font: fonts.kai, size: 14pt, weight: "bold")[密#h(2em)级：#h(.5em)#hide(config.school-code)#h(12mm)]))
  #if config.anonymous {
    place(top + left, dx: 265.336pt, dy: 183.711pt, image("../../../zufe-quarto-assets/InitFile/anonyLogo.png", height: 56.69304pt))
  } else {
    place(top + left, dx: 144.679pt, dy: 183.711pt, image("../../../zufe-quarto-assets/InitFile/emblem.png", height: 56.69304pt))
    place(top + left, dx: 226.66pt, dy: 192.25745pt, image("../../../zufe-quarto-assets/InitFile/schoolName.png", width: 223.93755pt))
  }
  #at-baseline(299.421pt, align(center, text(size: 14pt, weight: "bold", kerning: true, fixed-latin-line(config.school-en))))
  #at-baseline(357.945pt, align(center, text(font: fonts.li, size: 29.8879pt, weight: "bold", config.degree-name + "学位论文")))
  #at-baseline(405.623pt, align(center, text(size: 14pt, weight: "bold", kerning: true, fixed-latin-line(config.degree-en))))
  #context {
    let title = fit-block(84mm, 100pt)[
      #set align(center)
      #set text(font: fonts.kai, size: 16pt, top-edge: 1em, bottom-edge: 0pt)
      #set par(leading: 2.132pt)
      // 主标题末尾至少保留两个汉字同排。
      #{ show regex("\\p{Han}{2}$"): it => box(it); config.title }
      #if config.subtitle != "" {
        parbreak(); v(9.721pt)
        text(size: 12pt, spacing: .264em)[
          #show regex("\\p{Han}+"): set text(tracking: .134pt)
          —–#config.subtitle
        ]
      }
    ]
    let height = measure(title).height
    let bottom = 524.211pt
    place(top + left, dx: 76mm, dy: bottom - height, title)
    at-baseline(bottom - height / 2 + 6.4985pt, text(font: fonts.hei, size: 16pt, weight: "bold")[论文题目], x: 50mm, width: 26mm)
    let last-text = if config.subtitle != "" { config.subtitle } else { config.title }
    let last-size = if config.subtitle != "" { 12pt } else { 16pt }
    let depth = measure(text(font: fonts.kai, size: last-size,
      top-edge: 0pt, bottom-edge: "bounds", single-line(last-text))).height
    place(top + left, dx: 215.433pt, dy: calc.round((bottom + depth + 1.68pt) / 1pt, digits: 3) * 1pt, line(length: 238.11pt, stroke: .48pt))
  }
  #for (i, pair) in (
    ([作者姓名], config.author), ([专#h(2em)业], config.major),
    ([所在学院], config.department), ([指导教师], config.supervisor), ([完成日期], config.date-cn),
  ).enumerate() {
    let y = (572.642pt, 619.729pt, 666.942pt, 714.008pt, 761.158pt).at(i)
    at-baseline(y, text(font: fonts.hei, size: 16pt, weight: "bold", pair.first()), x: 50mm, width: 26mm)
    let value = if config.anonymous and i < 4 { "匿名" } else { pair.last() }
    at-baseline(y, align(center, text(font: fonts.kai, size: 16pt, fit-line(84mm, value))), x: 76mm, width: 84mm)
    context {
      let depth = measure(text(font: fonts.kai, size: 16pt,
        top-edge: 0pt, bottom-edge: "bounds", single-line(value))).height
      place(top + left, dx: 215.433pt, dy: calc.round((y + depth + 1.68pt) / 1pt, digits: 3) * 1pt, line(length: 238.11pt, stroke: .48pt))
    }
  }
]

#let signature(label: [作者签名：]) = align(center)[#label#h(50mm)日期：#h(6mm)年#h(6mm)月#h(6mm)日]

#let graduate-statement(config) = page(margin: 0pt, header: none, footer: none, background: none, foreground: none, numbering: none)[
  #set text(size: 12pt, top-edge: 0pt, bottom-edge: 0pt)
  #set par(leading: 20.16pt, spacing: 0pt)
  #show block: set par(first-line-indent: (amount: 24pt, all: true))
  #let title(suffix) = align(center, text(font: fonts.hei, size: 16pt, weight: "bold")[#config.school#config.degree-name#h(0pt)研究生学位论文#suffix])
  #let first = block(width: 160mm, cjk-paragraph("此处所提交的" + config.degree-name + "学位论文是本人在导师指导下，在" + config.school + "攻读" + config.degree-name + "学位期间独立进行研究所取得的成果。据本人所知，论文中除已注明部分外，不包含他人已发表或撰写过的研究成果，对本文的研究工作做出重要贡献的个人和集体均已注明。本声明的法律结果将完全由本人承担。", leading: 20.16pt))
  #let second = block(width: 160mm, cjk-paragraph("本论文系本人在" + config.school + "攻读" + config.degree-name + "学位期间在导师指导下完成的" + config.degree-name + "学位论文。本论文的研究成果归" + config.school + "所有，本论文的研究内容不得以其他单位的名义发表。本人完全了解" + config.school + "关于保存、使用学位论文的规定，同意学校保留并向有关部门送交论文的复印件和电子版本，允许论文被查阅和借阅。本人授权" + config.school + "，可以采用影印、缩印或其他复制手段保存论文，可以公布论文的全部或部分内容。", leading: 20.16pt))
  #context {
    at-baseline(112.463pt, title([原创性声明]))
    at-baseline(166.517pt, par(first-line-indent: 0pt)[本人郑重声明：])
    at-baseline(186.677pt, first)
    let first-signature = 186.677pt + measure(first).height + 65.392pt
    at-baseline(first-signature, signature())
    let second-title = first-signature + 123.404pt
    at-baseline(second-title, title([使用授权书]))
    let second-top = second-title + 55.494pt
    at-baseline(second-top, second)
    let second-signature = second-top + measure(second).height + 65.393pt
    at-baseline(second-signature, signature())
    at-baseline(second-signature + 55.494pt, par(first-line-indent: (amount: 24pt, all: true))[经审查，确认该论文已符合#config.school#config.degree-name#h(0pt)学位论文的要求。])
    at-baseline(second-signature + 120.887pt, signature(label: [导师签名：]))
  }
]

#let title-pages(config) = {
  for english in (false, true) {
    page(margin: 0pt, header: none, footer: none, background: none, foreground: none, numbering: none)[
      #set align(center)
      #show " ": it => text(kerning: false, it)
      #set par(first-line-indent: 0pt, spacing: 0pt, justify: false)
      #at-baseline(if english { 192.277pt } else { 196.014pt }, align(center, text(font: if english { fonts.song } else { fonts.hei }, size: 24pt,
        weight: if english { "bold" } else { "regular" }, kerning: english,
        if english { fixed-latin-line(config.degree-en) } else { config.degree-name + "学位论文" })))
      #context {
        let title = fit-block(160mm, 310pt)[
          #set align(center)
          #set text(font: if english { fonts.song } else { fonts.hei }, size: 24pt,
            weight: if english { "bold" } else { "regular" }, top-edge: 0pt, bottom-edge: 0pt, kerning: english)
          #set par(leading: if english { 22.430pt } else { 41.6pt })
          #if english { config.title-en } else { config.title }
          #let subtitle = if english { config.subtitle-en } else { config.subtitle }
          #if subtitle != "" {
            parbreak(); v(32.218pt)
            text(size: 16pt)[—–#subtitle]
          }
        ]
        let y = if english { 349.611pt } else { 330.453pt }
        at-baseline(y, title)
        let date-y = y + measure(title).height + if english { 337.629pt } else { 343.298pt }
        at-baseline(calc.min(date-y, 761pt), align(center, text(font: if english { fonts.song } else { fonts.kai }, size: 14pt, weight: "bold", kerning: english,
          fit-line(160mm, if english { config.date-en } else { config.date-cn }))))
      }
    ]
  }
}

#let backcover(config) = page(margin: 0pt, header: none, footer: none, background: none, foreground: none, numbering: none)[
  #set par(first-line-indent: 0pt)
  // 宋体伪斜体沿用 xeCJK 的 0.16701 剪切系数。
  #at-baseline(608.725pt, skew(ax: -calc.atan(.16701), origin: bottom + left,
    text(font: fonts.song, size: 15pt, tracking: 1em, config.school)), x: 100.866pt)
  #place(top + left, dx: 25mm, dy: 636.227pt, line(length: 160mm, stroke: .3985pt))
  #for (i, line) in (
    [地#h(.5em)址：中国杭州市下沙高教园区学源街18号],
    [邮#h(.5em)编：310018], [电#h(.5em)话：0571-86735317], [网#h(.5em)址：https://gs.zufe.edu.cn],
  ).enumerate() {
    at-baseline(676.304pt + i * 25.704pt, text(font: fonts.kai, size: 14pt, line), x: 98.866pt)
  }
]
