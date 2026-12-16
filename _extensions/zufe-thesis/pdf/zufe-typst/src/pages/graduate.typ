// 硕博固定页面共用上游的版式。
#import "../styles/fonts.typ": fonts, shaped-latin-line, spaced
#import "bachelor.typ": at-baseline
#import "fit.typ": fit-block, fit-line, single-line, line-edges
#import "../styles/paragraph.typ": cjk-paragraph

// 原稿的中文副标题以两侧等量的伸缩留白居中。两行时按 TeX 的
// 行坏度选断点，避免末行只剩几字。夹杂英文或更长的副题交给原生断行。
#let cover-subtitle(value) = {
  if not value.contains(regex("^\\p{Han}{1,37}$")) {
    return [
      #show regex("\\p{Han}+"): set text(tracking: .134pt)
      —–#value
    ]
  }
  let width = 84mm
  let stretch = (width - 18 * 12pt) / 17
  let ratio(n, prefix) = (width - n * 12pt - prefix) / (2 * width + (n - 1) * stretch)
  let row(chars, prefix: 0pt) = spaced(chars, 12pt, _ => stretch * ratio(chars.len(), prefix))
  let chars = value.clusters()
  let n = chars.len()
  [—–]
  if n <= 18 { row(chars, prefix: 18pt); return }
  let cost(r) = calc.round(100 * calc.pow(r, 3))
  let splits = range(calc.max(1, n - 19), 19).rev()
  let split = splits.sorted(key: i => cost(ratio(i, 18pt)) + cost(ratio(n - i, 0pt))).first()
  row(chars.slice(0, split), prefix: 18pt)
  linebreak()
  row(chars.slice(split))
}

#let cover-part(value, subtitle: false) = {
  let size = if subtitle { 12pt } else { 16pt }
  let part = {
    set text(font: fonts.kai, size: size)
    set text(spacing: .264em) if subtitle
    if subtitle { cover-subtitle(value) } else {
      // 主标题末尾至少保留两个汉字同排。
      show regex("\\p{Han}{2}$"): it => box(it)
      value
    }
  }
  let edges = line-edges(84mm, part)
  let body = {
    set align(center)
    set par(leading: if subtitle { 1.9477pt } else { 2.132pt }, linebreaks: "simple")
    text(top-edge: size, bottom-edge: 0pt, part)
  }
  (..edges, body: body, size: size)
}

#let cover-title(config) = {
  let main = cover-part(config.title)
  let sub = if config.subtitle != "" { cover-part(config.subtitle, subtitle: true) }
  let body = fit-block(84mm, 100pt, {
    main.body
    if sub != none {
      parbreak()
      v(32.0797pt - main.below - sub.above - sub.size, weak: false)
      sub.body
    }
  })
  let height = measure(body).height
  let depth = if sub == none { main.below } else { sub.below }
  (body: body, height: height, depth: depth, ink: height - main.size + main.above + depth)
}

#let graduate-cover(config) = page(margin: 0pt, header: none, footer: none, background: none, foreground: none, numbering: none)[
  #set par(first-line-indent: 0pt, justify: false, spacing: 0pt)
  #at-baseline(112.880pt, align(right, text(font: fonts.kai, size: 14pt, weight: "bold")[学校代码：#h(.5em)#config.school-code#h(12mm)]))
  #at-baseline(148.608pt, align(right, text(font: fonts.kai, size: 14pt, weight: "bold")[密#h(2em)级：#h(.5em)#hide(config.school-code)#h(12mm)]))
  #context {
    let title = cover-title(config)
    // 旧稿的五个居中段各有两处弹性留白，题名上方另有 22 mm 可压缩。
    let shift = (54.258pt - title.ink) / (10 + 22mm / (8pt / 1.00375))
    if config.anonymous {
      place(top + left, dx: 265.336pt, dy: 183.376pt + shift, image("../../../zufe-quarto-assets/InitFile/anonyLogo.png", height: 56.69304pt))
    } else {
      place(top + left, dx: 144.679pt, dy: 183.376pt + shift, image("../../../zufe-quarto-assets/InitFile/emblem.png", height: 56.69304pt))
      place(top + left, dx: 226.66pt, dy: 191.92245pt + shift, image("../../../zufe-quarto-assets/InitFile/schoolName.png", width: 223.93755pt))
    }
    at-baseline(298.415pt + 3 * shift, align(center, text(size: 14pt, weight: "bold", kerning: true, shaped-latin-line(config.school-en))))
    at-baseline(356.268pt + 5 * shift, align(center, text(font: fonts.li, size: 29.8879pt, weight: "bold", config.degree-name + "学位论文")))
    at-baseline(403.275pt + 7 * shift, align(center, text(size: 14pt, weight: "bold", kerning: true, shaped-latin-line(config.degree-en))))
    let bottom = 519.787pt - shift
    place(top + left, dx: 76mm, dy: bottom - title.depth - title.height, title.body)
    at-baseline(bottom - title.ink / 2 + 4.4825pt, text(font: fonts.hei, size: 16pt, weight: "bold")[论文题目], x: 50mm, width: 26mm)
    place(top + left, dx: 215.433pt, dy: bottom + 1.68pt, line(length: 238.11pt, stroke: .48pt))
    for (i, pair) in (
      ([作者姓名], config.author), ([专#h(2em)业], config.major),
      ([所在学院], config.department), ([指导教师], config.supervisor), ([完成日期], config.date-cn),
    ).enumerate() {
      let y = (567pt, 614.087pt, 661.3pt, 708.366pt, 755.516pt).at(i) - shift
      at-baseline(y, text(font: fonts.hei, size: 16pt, weight: "bold", pair.first()), x: 50mm, width: 26mm)
      let value = if config.anonymous and i < 4 { "匿名" } else { pair.last() }
      at-baseline(y, align(center, text(font: fonts.kai, size: 16pt, fit-line(84mm, value))), x: 76mm, width: 84mm)
      context {
        let depth = measure(text(font: fonts.kai, size: 16pt,
          top-edge: 0pt, bottom-edge: "bounds", single-line(value))).height
        place(top + left, dx: 215.433pt, dy: calc.round((y + depth + 1.68pt) / 1pt, digits: 3) * 1pt, line(length: 238.11pt, stroke: .48pt))
      }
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
    at-baseline(166.381pt, par(first-line-indent: 0pt)[本人郑重声明：])
    at-baseline(186.541pt, first)
    let first-signature = 186.541pt + measure(first).height + 65.257pt
    at-baseline(first-signature, signature())
    let second-title = first-signature + 123.134pt
    at-baseline(second-title, title([使用授权书]))
    let second-top = second-title + 55.358pt
    at-baseline(second-top, second)
    let second-signature = second-top + measure(second).height + 65.257pt
    at-baseline(second-signature, signature())
    at-baseline(second-signature + 55.359pt, par(first-line-indent: (amount: 24pt, all: true))[经审查，确认该论文已符合#config.school#config.degree-name#h(0pt)学位论文的要求。])
    at-baseline(second-signature + 120.616pt, signature(label: [导师签名：]))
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
        if english { shaped-latin-line(config.degree-en) } else { config.degree-name + "学位论文" })))
      #context {
        let title = fit-block(160mm, 310pt)[
          #set align(center)
          #set text(font: if english { fonts.song } else { fonts.hei }, size: 24pt,
            weight: if english { "bold" } else { "regular" }, top-edge: 0pt, bottom-edge: 0pt, kerning: english)
          #set par(leading: if english { 22.430pt } else { 41.6pt })
          #let subtitle = if english { config.subtitle-en } else { config.subtitle }
          #if english { config.title-en } else if subtitle == "" and not config.title.contains("\n") {
            // 无副标题时原稿按字面高度断行，保留一个 TeX 点的最小行间距。
            set text(top-edge: "bounds", bottom-edge: "bounds")
            set par(leading: 1pt / 1.00375)
            v(-19.875pt, weak: false)
            config.title
            v(-line-edges(160mm, text(font: fonts.hei, size: 24pt, config.title)).below, weak: false)
          } else { config.title }
          #if subtitle != "" {
            parbreak(); v(32.218pt)
            set par(leading: 20.88pt) if not english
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
