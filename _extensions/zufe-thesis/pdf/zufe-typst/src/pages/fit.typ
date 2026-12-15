// 固定版面中的长英文标识符没有自然断点。只在确实超宽时按字素断行。
#let wrap-tokens(width, body) = {
  show regex("[^\\s\\p{Han}]{8,}"): token => context {
    if measure(token).width <= width { return token }
    let line = ""
    for char in token.text.clusters() {
      if line != "" and measure(text(line + char)).width > width {
        text(line)
        linebreak()
        line = ""
      }
      line += char
    }
    text(line)
  }
  body
}

// 宽高同时受限时保留整栏宽度重新断行，选取能容纳全部文字的最大比例。
#let fit-block(width, height, body) = context {
  let layout(w) = block(width: w, wrap-tokens(w, body))
  let initial = layout(width)
  let used = measure(initial).height
  if used <= height { return initial }
  let low = height / used
  let high = 1
  for _ in range(6) {
    let ratio = (low + high) / 2
    if measure(layout(width / ratio)).height * ratio <= height { low = ratio }
    else { high = ratio }
  }
  scale(low * 100%, reflow: true, layout(width / low))
}

#let single-line(value) = value.replace(regex("\\s+"), " ").trim()

#let fit-line(width, value) = context {
  let line = box(single-line(value))
  let used = measure(line).width
  if used <= width { line }
  else { scale(width / used * 100%, reflow: true, line) }
}
