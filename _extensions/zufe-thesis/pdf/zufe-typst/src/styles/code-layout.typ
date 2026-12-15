// 9 磅 Latin Modern Mono 的实际字宽为 0.525 em。
#let mono-advance = 9pt * .525

// 半字宽的代码网格。词元按列计宽，多余字宽均摊到字间和两侧。
#let code-token(token) = context {
  let cells(char) = if char.contains(regex("[\\p{Han}\\p{Hiragana}\\p{Katakana}\\p{Hangul}，。；：（）]")) { 2 } else { 1 }
  if text.fill == rgb("008080") { h(mono-advance) }
  // listings 的 magenta 使用印刷品红，保留 PDF 的 CMYK 色值。
  set text(fill: cmyk(0%, 100%, 0%, 0%)) if text.fill == rgb("ff00ff")
  // listings 在这些标点前加一个零宽项以禁止连字。它不占列，但参与字距分配。
  let no-lig = regex("[<>,\\x27\\x60-]")
  let identifier = regex("[a-zA-Z_]")
  let run = ()
  let columns = 0
  let emit(run, columns) = {
    let width = columns * 4.5pt
    let value = run.join()
    let gap = (width - measure(text(value)).width) / (run.len() + 1)
    box(width: width, height: 9pt, inset: (right: calc.min(0pt, gap)), {
      if run.contains("") {
        for char in run { h(gap); text(char) }
      } else {
        h(gap)
        text(tracking: gap, value)
      }
    })
  }
  for char in token.text.clusters() {
    let mark = char.contains(no-lig)
    let count = cells(char)
    if mark { run.push("") }
    // 标识符后的零宽项归入前词。长词仍按字格折行，保留逻辑行号。
    if columns + count > 32 or (mark and run.first().contains(identifier)) {
      emit(run, columns)
      run = ()
      columns = 0
    }
    run.push(char)
    columns += count
  }
  if run.len() > 0 { emit(run, columns) }
}
