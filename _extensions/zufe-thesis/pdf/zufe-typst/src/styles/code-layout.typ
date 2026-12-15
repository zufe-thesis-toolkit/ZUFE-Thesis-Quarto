// 半字宽的代码网格。词元按列计宽，多余字宽均摊到字间和两侧。
#let code-token(token) = context {
  let cells(char) = if char.contains(regex("[\\p{Han}\\p{Hiragana}\\p{Katakana}\\p{Hangul}，。；：（）]")) { 2 } else { 1 }
  if text.fill == rgb("008080") { h(4.725pt) }
  // 长标识符可在字格边缘折行，保持原文、着色和逻辑行号。
  let run = ()
  let columns = 0
  let emit(run, columns) = {
    let width = columns * 4.5pt
    let value = run.join()
    let gap = (width - measure(text(value)).width) / (run.len() + 1)
    box(width: width, height: 9pt)[#h(gap)#text(tracking: gap, value)]
  }
  for char in token.text.clusters() {
    if columns + cells(char) > 32 {
      emit(run, columns)
      run = ()
      columns = 0
    }
    run.push(char)
    columns += cells(char)
  }
  if run.len() > 0 { emit(run, columns) }
}
