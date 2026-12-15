#import "../styles/fonts.typ": fonts, shaped-latin-line
#import "../styles/body.typ": heading-title
#import "../styles/prose.typ": typeset-prose
#import "fit.typ": wrap-tokens

#let outline-anchor(title) = {
  show heading: it => []
  heading(level: 1, numbering: none, outlined: true, title)
}

#let title-text(value) = context {
  if value.trim() == "" { return [] }
  if not value.contains("\n") and measure(text(value)).width <= 160mm {
    box(width: measure(text(value)).width, height: text.size)[
      #place(top + left, dy: text.size, shaped-latin-line(value))
    ]
  } else { wrap-tokens(160mm, value) }
}

#let abstract-title(title, subtitle, english: false, wide-gap: false) = {
  set align(center)
  set par(first-line-indent: 0pt, leading: 8pt)
  set text(font: if english { fonts.song } else { fonts.hei }, size: 16pt, weight: if english { "bold" } else { "regular" })
  set text(kerning: english)
  show " ": it => text(kerning: false, it)
  block(above: 0pt, below: 0pt, sticky: true, move(dx: -2pt,
    if english { title-text(title) } else { wrap-tokens(160mm, title) }))
  if subtitle != "" {
    v(if wide-gap { 16.6063pt } else { 11.8063pt })
    block(sticky: true, text(font: if english { fonts.song } else { fonts.kai },
      size: 13.9477pt, weight: "regular",
      if english { title-text("—–" + subtitle) } else { wrap-tokens(160mm, [—–#subtitle]) }))
  }
}

#let abstracts(config, chinese, english) = {
  let graduate = config.degree != "bachelor"
  let practice = not graduate and config.report-style != 0
  let bachelor = not graduate and not practice
  if chinese != none {
    v(if practice { 4.1234pt } else if bachelor { 10.8784pt } else { 7.1984pt }, weak: false)
    abstract-title(config.abstract-title, config.subtitle, wide-gap: bachelor)
    outline-anchor([摘#h(1em)要])
    // 首张摘要页的行距继承前页环境，省略副标题时没有额外的行间胶。
    let gap = if bachelor { 47.496pt } else { 52.295pt }
    v(gap - if config.subtitle == "" { 2.667pt } else { 0pt })
    {
      set text(font: fonts.kai)
      typeset-prose(chinese, font: fonts.kai,
        prefix: (value: "摘要：", font: fonts.hei, size: 11.9552pt, bold: true, mono: false))
      parbreak()
      v(12pt)
      text(font: fonts.hei, size: 11.9552pt, weight: "bold")[关键词：]
      config.keywords-cn.join("；")
      parbreak()
    }
  }
  if english != none {
    // 仅有英文摘要时沿用摘要首页上边距。双语稿的硕博英文页独立分页。
    let first = chinese == none
    if first {
      v(if bachelor { -10.9046pt } else if practice { -15.5486pt } else { -14.3936pt }, weak: false)
    } else if graduate {
      pagebreak()
      v(5.5784pt, weak: false)
    } else { v(44.759pt) }
    abstract-title(config.title-en, config.subtitle-en, english: true, wide-gap: first and bachelor)
    outline-anchor([Abstract])
    let gap = if config.subtitle-en != "" { 48.336pt } else { 62.663pt }
    if config.title-en == "" and config.subtitle-en == "" { gap += 12.547pt }
    if first { gap += if bachelor { -3.073pt } else if practice { 3.312pt } else { 1.872pt } }
    v(gap)
    {
      set text(lang: "en")
      typeset-prose(english, english: true, prefix: (value: "Abstract:", font: fonts.song, size: 11.9552pt, bold: true, mono: false))
      parbreak()
      typeset-prose(text(config.keywords-en.join("; ")), english: true, prefix: (value: "Key words:", font: fonts.song, size: 11.9552pt, bold: true, mono: false))
      parbreak()
    }
  }
  pagebreak()
}

#let contents-page(depth) = {
  v(28.2344pt, weak: false)
  block(width: 100%, below: 27.3194pt)[
    #set align(center)
    #set text(font: fonts.hei, size: 15.9402pt)
    #set par(first-line-indent: 0pt)
    #move(dx: 2pt)[目#h(15.9243pt)录]
  ]
  context {
    set par(first-line-indent: 0pt, leading: 7.44pt)
    // 抬高句点至字面中线，保留 3 pt 点距和原有行高。
    let leaders(count) = box(width: count * 3pt, repeat(justify: false, text(baseline: -.305em)[.]))
    let digit-width = measure([0]).width
    for entry in query(heading.where(outlined: true)).filter(h => h.level <= depth) {
      let location = entry.location()
      let prefix = if entry.numbering != none and entry.level <= 3 {
        numbering(entry.numbering, ..counter(heading).at(location)) + h(if entry.level == 1 { 1.3em } else { 1em })
      } else { [] }
      block(above: 0pt, below: 7.44pt, width: 100%)[
        #layout(size => {
          let indent = (entry.level - 1) * 12pt
          let name = [#prefix#heading-title(entry)]
          let available = size.width - indent
          let page-label = numbering(location.page-numbering(), ..counter(page).at(location))
          // 窄于一位数字的 I 在末位居中，较长页码仍靠右对齐。
          let label-width = measure(page-label).width
          let inset = calc.max(0pt, (digit-width - label-width) / 2)
          let page-width = calc.max(18.6pt, label-width + 3pt)
          let name-width = calc.min(measure(name).width, available - page-width - 9pt)
          let first-dot = (calc.floor((indent + name-width + 6pt) / 3pt) + 1) * 3pt - indent
          let last-dot = (calc.floor((size.width - page-width) / 3pt) - 1) * 3pt - indent
          let count = calc.max(0, calc.round((last-dot - first-dot) / 3pt) + 1)
          pad(left: indent, grid(columns: (name-width, 1fr, page-width), column-gutter: 0pt,
            align: (left + bottom, left + bottom, right + bottom),
            link(location, wrap-tokens(name-width, name)),
            [#h(first-dot - name-width)#leaders(count)],
            link(location, [#page-label#h(inset)]),
          ))
        })
      ]
    }
  }
  pagebreak()
}
