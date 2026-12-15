#import "fonts.typ": fonts
#import "math-layout.typ": display-equation, script-size, math-accent
#let section-kind = state("zufe-section-kind", "main")
#let appendix-number = state("zufe-appendix-number", 0)

#let object-number(..numbers) = context {
  let chapter = counter(heading).get().first()
  if section-kind.get() == "appendix" {
    numbering("A", appendix-number.get()) + str(numbers.pos().last())
  } else { str(chapter) + "." + str(numbers.pos().last()) }
}
// Latin Modern Math 的常用公式比旧稿的分字号 Computer Modern 约宽 1%。
// 只校正水平宽度，编号仍使用原尺寸的 Times New Roman。
#let math-width = 99%
#let equation-number(..numbers) = scale(x: 100% / math-width * 100%, y: 100%, reflow: true,
  text(font: fonts.song, size: 12pt)[(#object-number(..numbers))])

#let number-at(target) = {
  let loc = target.location()
  if target.func() == heading {
    if target.numbering == none { return target.body }
    // 四至六级不单独编号，引用最近的有编号标题。
    if target.level > 3 {
      let parent = query(selector(heading).before(loc, inclusive: false)).rev().find(h => h.level <= 3 and h.numbering != none)
      if parent == none { return target.body }
      target = parent
    }
    return numbering(target.numbering, ..counter(heading).at(target.location()))
  }
  let kind = if target.func() == figure { target.kind } else { none }
  let n = if kind == none { counter(math.equation).at(loc).first() }
    else { counter(figure.where(kind: kind)).at(loc).first() }
  if kind == "algorithm" { str(n) }
  else if section-kind.at(loc) == "appendix" {
    numbering("A", appendix-number.at(loc)) + (if kind == raw { "." } else { "" }) + str(n)
  } else { str(counter(heading).at(loc).first()) + "." + str(n) }
}

#let reset-objects() = {
  counter(figure.where(kind: image)).update(0)
  counter(figure.where(kind: table)).update(0)
  counter(figure.where(kind: raw)).update(0)
  counter(math.equation).update(0)
}

#let heading-depth(it) = {
  let fields = it.fields()
  let level = fields.at("level", default: auto)
  if level == auto { fields.at("depth", default: 1) + fields.at("offset", default: 0) }
  else { level }
}

#let heading-number(..numbers) = {
  let values = numbers.pos()
  values.map(str).join([.#h(if values.len() == 2 { 4pt } else { 3pt })])
}

// 保留旧稿的显式写法。仅字距随字号变化，两个字都能进入 PDF 书签。
#let special-title(first, last) = [#first#context h(if text.size == 16pt { 15.984pt } else { 1em })#last]

// 正文和目录共用显示规则，不改标题原文、已有空格或自定义内容块。
#let heading-title(it) = {
  let title = it.body
  if (it.level == 1 and title.func() == text and title.text.contains(regex("^\\p{Han}{2}$"))
    and section-kind.at(it.location()) == "main") {
    special-title(..title.text.clusters())
  } else { title }
}

#let page-furniture(config) = {
  let title = if config.degree == "bachelor" {
    if config.report-style == 0 { config.school + "本科生毕业论文（设计）" }
    else { config.school + "本科生专业实践报告（专业实践" + str(config.report-style) + "）" }
  } else { config.school + config.degree-name + "学位论文" }
  place(top + center, dy: 84.155pt, context {
    // 页眉中文增加字距，括号内侧不增加。
    let size = 8.9664pt
    let layout-size = 9pt / 1.00375
    let letters = title.clusters()
    let chinese(c) = c.match(regex("[\\p{Han}（）]")) != none
    let advances = letters.enumerate().map(((i, c)) => {
      let width = if chinese(c) { layout-size } else { measure(text(font: fonts.song, size: layout-size, c)).width }
      let next = letters.at(i + 1, default: none)
      if next != none {
        if chinese(c) and chinese(next) and c != "（" and next != "）" { width += (5243 / 65536) * layout-size }
        else if chinese(c) != chinese(next) and c != "（" and next != "）" { width += .25 * layout-size }
      }
      width
    })
    box(width: advances.sum(), height: 0pt)[
      #context {
      let origin = here().position().x
      let scale = 1.00375 * 65536
      let font-size = calc.round(layout-size / 1pt * scale)
      let device = 0
      let written = 0pt
      let previous-family = none
      for (i, c) in letters.enumerate() {
        let target = origin + advances.slice(0, i).sum(default: 0pt)
        let family = chinese(c)
        if family != previous-family {
          written = calc.round(target / 1pt * 1000) / 1000 * 1pt
          device = calc.round(written / 1pt * scale)
          previous-family = family
        }
        let delta = (calc.round(target / 1pt * scale) - device) / font-size * 1000
        // 左括号后不插入额外字距。
        let kern = if i > 0 and letters.at(i - 1) == "（" { 0 }
          else if delta < 0 { calc.ceil(delta) } else { calc.floor(delta) }
        device += if kern < 0 { calc.ceil(kern * font-size / 1000) } else { calc.floor(kern * font-size / 1000) }
        written += kern * size / 1000
        // 单独排放时补回左括号的半字宽。
        let opening-inset = if c == "（" { size / 2 } else { 0pt }
        place(top + left, dx: written - origin + opening-inset, text(font: fonts.song, size: size, top-edge: 0pt, bottom-edge: 0pt, c))
        let advance = if family { 1 } else { measure(text(font: fonts.song, size: size, c)).width / size }
        device += calc.floor(advance * font-size)
        written += calc.round(advance * 1000) * size / 1000
      }
      }
    ]
  })
  place(top + left, dx: 25mm, dy: 87.582pt, line(length: 160mm, stroke: .4pt))
}

#let body-style(config, body) = {
  set page(
    paper: "a4", margin: (left: 25mm, right: 25mm, top: 35mm + 8pt, bottom: 25mm - 13pt),
    header: none, footer: none,
    background: page-furniture(config),
    foreground: context place(top + center, dy: 792.943pt,
      text(font: fonts.song, size: 10.5pt, top-edge: 0pt, bottom-edge: 0pt, counter(page).display())),
    numbering: "1",
  )
  set text(font: fonts.song, size: 12pt, lang: "zh", region: "CN", top-edge: 1em, bottom-edge: 0pt, hyphenate: false, overhang: false)
  // 无粗体字面的中文字体沿用 xeCJK 伪粗体线宽。
  show strong: it => {
    text(weight: "bold", it.body)
    if it.body.has("text") and it.body.text.match(regex("[，。；：！？]$")) != none {
      h(0pt, weak: true)
    }
  }
  show regex("[\\p{Han}、，。；：（）]+"): it => context {
    if text.weight == "bold" or (type(text.weight) == int and text.weight >= 600) {
      text(stroke: calc.round(.04015 * text.size / 1pt * 65536) / 65536 * 1pt, it)
    } else { it }
  }
  set par(justify: true, linebreaks: "optimized", first-line-indent: (amount: 2em, all: true), leading: 10.032pt, spacing: 10.032pt)
  set par(justification-limits: (tracking: (min: 0pt, max: .02em)))
  // 列表文字和整段引文使用相同的左右缩进，嵌套时依次收窄。
  let inset(depth) = (29.8879pt, 26.3014pt, 22.357pt).at(calc.min(depth, 2))
  let nesting = state("zufe-list-depth", 0)
  let marker(value) = context box(width: inset(calc.max(0, nesting.get() - 1)) - 5.9776pt, align(right, value))
  set list(body-indent: 5.9776pt, marker: n => marker(([•], [*–*], [∗], [·]).at(calc.rem(n, 4))))
  set enum(body-indent: 5.9776pt, full: true, numbering: (..nums) => {
    let depth = nums.pos().len() - 1
    marker(numbering(("1.", "(a)", "i.", "A.").at(calc.rem(depth, 4)), nums.pos().last()))
  })
  let lists = selector(list).or(enum)
  // 顶层列表按正文行距另加段前、段后距，紧凑子列表保留层级间距。
  show lists: set block(spacing: 22.9835pt)
  show lists: it => context {
    let depth = nesting.get()
    nesting.update(n => n + 1)
    let gap(level) = if level == 1 { 7.9701pt } else { 3.4869pt }
    // 列表末项以子列表结束时，两级段后距合并。
    let tail(body) = if body.func() == [].func() and body.children.len() > 0 {
      tail(body.children.last())
    } else { body.func() }
    let trim = if it.children.len() > 0 and tail(it.children.last().body) in (list.item, enum.item, list, enum) {
      gap(depth + 1)
    } else { 0pt }
    if depth == 0 {
      if trim == 0pt { it } else { pad(bottom: -trim, it) }
    } else {
      set block(spacing: 10.032pt)
      pad(top: gap(depth), bottom: gap(depth) - trim, it)
    }
    nesting.update(n => n - 1)
  }
  let quotation(it, depth: 0) = {
    set par(first-line-indent: 0pt)
    if it.attribution != none or it.quotes == true { return it }
    show quote.where(block: true): quotation.with(depth: depth + 1)
    block(spacing: 22.9835pt, inset: (x: inset(depth)), it.body)
  }
  show quote.where(block: true): quotation
  set heading(numbering: heading-number, supplement: it => if heading-depth(it) == 1 { [章节] } else { [第] })
  set figure(numbering: object-number, gap: 9.0392pt)
  set figure.caption(separator: h(1em))
  set math.equation(numbering: equation-number, supplement: [式])
  show math.attach: script-size
  show math.accent: math-accent
  show math.equation: set text(font: ("Latin Modern Math", ..fonts.song))
  show math.equation: it => context {
    // 数学省略号使用三个点和细空格，保持推进宽度。
    show "…": math.class("normal", [.#h(1em / 6).#h(1em / 6).#h(1em / 6)])
    if it.block {
      scale(x: math-width, y: 100%, reflow: true, it)
    } else if measure(it).width <= 6 * text.size {
      // 短公式和上下文接排，长行内公式保留原生换行机会。
      box(scale(x: math-width, y: 100%, reflow: true, it))
    } else { it }
  }
  show math.equation.where(block: true): display-equation
  show figure: set block(above: 15.2137pt, below: 36pt)
  // 为图注和题注上下间距预留六行，显式指定长边的图片也不得超过版心。
  show figure.where(kind: image): fig => {
    if fig.body.func() != image { return fig }
    show image: img => layout(area => {
      let size = if img.height != auto and img.width == auto { measure(img, height: 237mm) }
        else { measure(img, width: area.width) }
      // measure 会将过宽的行截到容器宽度，显式尺寸须另行换算。
      let width = if img.width == auto { size.width } else { img.width.ratio * area.width + img.width.length }
      let height = if img.height == auto { size.height } else { img.height.ratio * 237mm + img.height.length }
      let limit = 237mm - 6 * 22.032pt
      if height > limit or width > area.width {
        let ratio = calc.min(limit / height, area.width / width)
        scale(ratio * 100%, reflow: true, box(width: area.width, align(center, img)))
      } else { img }
    })
    fig
  }
  show figure.where(kind: table): set figure(gap: 6.793pt)
  show figure.where(kind: table): set block(breakable: true, above: 23.37pt, below: 22.467pt)
  show figure.where(kind: table): set figure.caption(position: top)
  show figure.where(kind: "algorithm"): set block(breakable: true, above: 11.802pt, below: 9.526pt)
  show figure.where(kind: "algorithm"): set align(left)
  show figure.where(kind: raw): set block(breakable: true, above: 18.43pt, below: 20.84pt)
  show figure.caption: set text(font: fonts.kai, size: 12pt)
  show figure.caption.where(kind: "algorithm"): it => block(width: 100%, inset: (top: 3.061pt))[
    #place(top + left, dy: -.282pt, line(length: 100%, stroke: .797pt))
    #set text(font: fonts.song)
    #strong[#it.supplement#h(.25em)#context it.counter.display(it.numbering)]#h(.25em)#it.body
  ]
  show figure.where(kind: "algorithm"): set text(font: fonts.song)
  show figure.where(kind: "algorithm"): it => {
    show figure.caption: set text(font: fonts.song)
    it
  }
  show figure.where(kind: raw): it => context {
    show figure.caption: set text(font: fonts.song)
    let following = query(selector(metadata.where(value: "zufe-body-paragraph"))
      .or(metadata.where(value: "zufe-body-block")).after(it.location(), inclusive: false))
    if following.len() > 0 and following.first().value == "zufe-body-paragraph" {
      set block(below: 12.822pt)
      it
    } else { it }
  }
  show figure.caption: set par(first-line-indent: 0pt)
  // 中文标点可悬挂半字，为多行题注的两侧留出余量。
  show figure.caption.where(kind: image): it => context {
    if measure(it).width > 160mm { pad(x: .5em, it) } else { it }
  }
  // 抵消行内 raw 默认的 0.8 倍字号，继承正文、表内或脚注的实际字号。
  show raw.where(block: false): set text(font: fonts.mono, size: 1.25em)
  show ref: it => context {
    let target = it.element
    if it.form == "normal" and target != none and target.func() in (figure, math.equation, heading) {
      let supplement = if it.supplement != auto { it.supplement }
        else if target.func() == heading and target.numbering == none { none } else { target.supplement }
      if type(supplement) == function { supplement = supplement(target) }
      // 弱间距消除中文引用前缀前的源码空白。
      if supplement in ([图], [表], [式], [算法], [代码], [章节], [第]) { h(0pt, weak: true) }
      if supplement != none { supplement; sym.space.nobreak }
      link(target.location(), number-at(target))
    } else { it }
  }
  show heading: it => context {
    let level = it.level
    if level == 1 {
      pagebreak(weak: true)
      if it.numbering != none {
        reset-objects()
        counter(footnote).update(0)
      }
      // 章节按字形边界定位；修正 TeX 点到 PDF 点的换算。
      v(if it.numbering == none { 41.9701pt } else { 31.9701pt }, weak: false)
      block(above: 0pt, below: if it.numbering == none { 23.890625pt } else { 29.890625pt }, sticky: true, width: 100%)[
        #set align(center)
        #set par(first-line-indent: 0pt, leading: 8pt)
        #set text(font: fonts.hei, size: 16pt, top-edge: "bounds", bottom-edge: "bounds", weight: if it.numbering == none { "regular" } else { "bold" })
        // 四个不换行空格占一字。TeX 写入 PDF 时第二字向左取整 1/1000 em，
        // 把余量补在末尾，保持整行居中和目录、书签的原始标题。
        #show regex("\\p{Han}\u{a0}{4}\\p{Han}"): title => {
          let chars = title.text.clusters()
          chars.first()
          h(.999em)
          chars.last()
          h(.001em)
        }
        // 章标题的下边缘以汉字为准，西文降部不额外推低首段。
        #show regex("[a-zA-Z]+"): set text(bottom-edge: .1em)
        #context { if it.numbering != none { counter(heading).display(it.numbering); h(9pt) }; heading-title(it) }
      ]
    } else if level == 4 {
      block(above: 27.475pt, below: 18.083pt, sticky: true)[
        #set par(first-line-indent: 0pt)
        #strong(it.body)
      ]
    } else if level >= 5 {
      // 五、六级标题与正文接排，六级保留两字缩进。
      v(27.475pt, weak: true)
      if level == 5 { h(-par.first-line-indent.amount) }
      strong(it.body)
      h(1em, weak: true)
    } else {
      // 小节标题间距替换表格后的部分间距。
      let preceding = query(selector(par).or(figure).or(heading).before(it.location(), inclusive: false))
      let above = if level == 2 { 21.265625pt } else { 15.890625pt }
      let table-adjustment = 0pt
      if preceding.len() > 0 {
        let previous = preceding.last()
        if previous.func() == heading and previous.level == 1 and previous.numbering != none { above = 32pt }
        if (previous.func() == figure and previous.kind == table
          and previous.location().page() == it.location().page()) { table-adjustment = -1.987pt }
      }
      block(above: above, below: if level == 2 { 15.890625pt } else { 11.890625pt }, sticky: true)[
        #v(table-adjustment, weak: false)
        #set par(first-line-indent: 0pt, leading: 8pt)
        #set text(font: fonts.hei, size: if level == 2 { 14pt } else { 12pt }, top-edge: if level == 2 { "bounds" } else { 11.9254pt }, bottom-edge: "bounds", weight: "bold")
        #context { if it.numbering != none { counter(heading).display(it.numbering); h(if level == 2 { 8pt } else { 7pt }) }; it.body }
      ]
    }
  }
  set footnote(numbering: "1")
  show footnote: it => {
    show super: mark => text(size: 7.9701pt, baseline: -4.355pt, mark.body)
    it
  }
  show footnote.entry: set text(size: 9pt)
  show footnote.entry: it => {
    show super: mark => [#text(size: 5.9776pt, baseline: -3.823pt, mark.body)#h(.0482pt)]
    // 负内边距可跨页，整块 move 会让长脚注在页脚处被截断。
    pad(left: 3.7129pt, top: -5.0636pt, bottom: 5.0636pt, it)
  }
  show footnote.entry: set par(first-line-indent: 0pt, leading: 1.8pt)
  // TeX 的 0.4 定点系数为 26214/65536。
  set footnote.entry(separator: move(dy: -2.6806pt, line(length: 39.999389648%, stroke: .3985pt)), clearance: 6pt)
  body
}
