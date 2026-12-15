#import "fonts.typ": fonts
#import "code-layout.typ": code-token, mono-advance
#import "body.typ": section-kind, appendix-number

#let thesis-table(columns: 1, align: left, ..cells) = {
  let count = if type(columns) == int { columns } else { columns.len() }
  let items = cells.pos()
  let sides(i) = (
    left: if calc.rem(i, count) == 0 { 0pt } else { 5.9776pt },
    right: if calc.rem(i, count) == count - 1 { 0pt } else { 5.9776pt },
  )
  set text(font: fonts.song, size: 10.5pt)
  set par(first-line-indent: 0pt, leading: 8.4pt, justify: false)
  // 过长的编号在字符之间断行，避免被表格边界裁去。
  show regex("[!-~]{33,}"): it => it.text.matches(regex(".{1,4}")).map(x => box(height: 1em, text(x.text))).join()
  // 裁去横线左右多出的半个线宽，保留上下边缘。
  show table: it => context pad(y: -1pt, block(above: 0pt, below: 0pt,
    width: calc.min(160mm, measure(it, width: 160mm).width), clip: true, inset: (y: 1pt), it))
  table(columns: columns, align: align, stroke: none, inset: (x: 0pt, y: 4.2pt),
    table.hline(stroke: .96pt),
    table.header(..items.slice(0, count).enumerate().map(((i, x)) => table.cell(inset: (
      ..sides(i), top: 6.572pt, bottom: 8.039pt), x))),
    table.hline(stroke: .6pt),
    ..items.slice(count).enumerate().map(((i, x)) => table.cell(inset: (
      ..sides(i),
      top: if i < count { 6.391pt } else { 4.2pt },
      bottom: if i >= items.len() - 2 * count { 8.219pt } else { 4.2pt },
    ), x)),
    table.hline(stroke: .96pt),
  )
}

#let algorithm(caption: none, requirements: none, ensures: none, steps: (), numbers: auto) = {
  figure(
    block(width: 100%, stroke: (top: if caption == none { .797pt } else { .3985pt }, bottom: .3985pt), inset: (top: 2.389pt, bottom: 7.591pt))[
      #set par(first-line-indent: 0pt)
      #if requirements != none { [*Require:*#h(.5em)#requirements]; parbreak() }
      #if ensures != none { [*Ensure:*#h(.5em)#ensures]; parbreak() }
      #v(10.032pt)
      #for (index, step) in steps.enumerate() {
        let number = if numbers == auto { index + 1 } else { numbers.at(index) }
        block(above: 0pt, below: 10.032pt)[
          #box(width: 20.4pt, align(right, if number != none { text(size: 9pt)[#number:#h(6pt)] }))#step
        ]
      }
    ],
    kind: "algorithm", supplement: [算法], numbering: "1",
    caption: if caption == none { none } else { figure.caption(caption, position: top) },
    gap: 3.410pt,
  )
}

#let code-number(n) = context {
  let chapter = if section-kind.get() == "appendix" { numbering("A", appendix-number.get()) }
    else { str(counter(heading).get().first()) }
  chapter + "." + str(n)
}

#let numbered-code(source, lang: "python") = {
  set align(left)
  set text(font: fonts.code, size: 9pt, tracking: 0pt, spacing: 4.5pt, cjk-latin-spacing: none,
    kerning: false, ligatures: false, top-edge: 9pt, bottom-edge: 0pt)
  set text(costs: (widow: 0%, orphan: 0%))
  set par(first-line-indent: 0pt, leading: 7.524pt, spacing: 0pt, justify: false)
  set raw(theme: "code.tmTheme", tab-size: 8, syntaxes: (
    "syntaxes/python.sublime-syntax", "syntaxes/java.sublime-syntax", "syntaxes/cpp.sublime-syntax",
  ))
  show raw.where(block: false): set text(font: fonts.code, size: 9pt, tracking: 0pt,
    spacing: 4.5pt, kerning: false, ligatures: false)
  let rule = (thickness: .3985pt, cap: "square")
  // 跨页时保留基线以下的高度，让边框包住最后一行。
  let depth = 16.524pt * .3
  show linebreak: it => v(7.524pt - depth, weak: true)
  // 与原稿一致，代码和行号共同内移一个等宽字符，边框仍按版心对齐。
  show raw.line: it => block(width: 100%, breakable: true, spacing: 0pt,
    inset: (left: mono-advance, bottom: depth))[
    #context {
      let number = str(it.number)
      place(top + left, dx: -9.962pt - measure(text(number)).width, text(number))
    }
    #if it.number == 1 {
      place(top + left, dx: -3.188pt - mono-advance, dy: -5.756pt,
        line(length: 100% + 6.376pt + mono-advance, stroke: rule))
    }
    #if it.text == "" { [~] } else {
      show regex("[a-zA-Z_][a-zA-Z_0-9]*[<>,\\x60-]?|[\\x22\\x27\\x5c]|[^a-zA-Z_\\s\\x22\\x27\\x5c)]*\\)|[^a-zA-Z_\\s\\x22\\x27\\x5c)]+"): code-token
      it.body
    }
  ]
  // 边框向两侧扩展，跨页处不补横线。
  pad(x: -3.188pt, block(width: 100%, breakable: true,
    stroke: (left: .3985pt, right: .3985pt),
    inset: (x: 3.188pt, top: 2.9254pt, bottom: 0pt), [
      #v(2.8526pt, weak: false)
      #raw(source.trim("\n"), lang: lang, block: false)
      #v(8.144pt - depth, weak: false)
      #place(bottom + left, dx: -3.188pt, line(length: 100% + 6.376pt, stroke: rule))
    ]))
}

#let code-listing(source, lang: "python", caption: none) = {
  if caption == none { block(above: 7.15pt, below: 12.822pt, numbered-code(source, lang: lang)) }
  else {
    figure(numbered-code(source, lang: lang), kind: raw, supplement: [代码], numbering: code-number,
      caption: figure.caption(caption, position: top, separator: [:#h(4pt)]), gap: 4.161pt)
  }
}
