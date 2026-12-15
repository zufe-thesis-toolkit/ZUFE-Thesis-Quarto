// 按原生字形度量排放两端对齐的西文行。
#let positioned-latin(items, flow: false, line-size: 12pt, width: 160mm) = context {
  let origin = here().position().x / 1pt
  let scale = 1.00375 * 65536
  let device = 0
  let written = 0pt
  let previous-font = none
  let inline = ()
  let drawn = 0pt
  for item in items {
    let styled(value) = text(font: item.font, size: item.size, weight: if item.bold { "bold" } else { "regular" }, value)
    let tex-size = calc.round(item.size / 1pt * scale)
    let unit = item.size / 1000
    let key = (item.font, item.size, item.bold)
    if key != previous-font {
      written = (calc.round((origin + item.x / 1pt) * 1000) / 1000 - origin) * 1pt
      device = calc.round(written / 1pt * scale)
      previous-font = key
    }
    let letters = item.value.clusters()
    let word-cursor = 0.0
    for (i, letter) in letters.enumerate() {
      let advance = measure(styled(letter)).width / item.size
      if i > 0 {
        let previous = letters.at(i - 1)
        word-cursor += (measure(styled(previous + letter)).width - measure(styled(previous)).width - measure(styled(letter)).width) / item.size * tex-size
      }
      let target = calc.round(item.x / 1pt * scale) + calc.round(word-cursor)
      let delta = (target - device) / tex-size * 1000
      let kern = if delta < 0 { calc.ceil(delta) } else { calc.floor(delta) }
      device += if kern < 0 { calc.ceil(kern * tex-size / 1000) } else { calc.floor(kern * tex-size / 1000) }
      written += kern * unit
      if flow {
        inline.push(h(written - drawn))
        let glyph-width = measure(styled(letter)).width
        inline.push(box(width: glyph-width, height: line-size, text(top-edge: line-size, bottom-edge: 0pt, styled(letter))))
        drawn = written + glyph-width
      } else { place(top + left, dx: written, text(top-edge: 0pt, bottom-edge: 0pt, styled(letter))) }
      device += calc.floor(advance * tex-size)
      written += calc.round(advance * 1000) * unit
      word-cursor += advance * tex-size
    }
  }
  if flow { box(width: width + line-size, height: line-size, par(first-line-indent: 0pt, inline.join())) }
}
