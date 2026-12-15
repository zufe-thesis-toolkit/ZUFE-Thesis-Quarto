// 英文句末空格按 TeX 权重伸缩，弱间距在行尾消失。
#let english-spacing(body) = {
  set par(linebreaks: "simple", justification-limits: (
    spacing: (min: 66.6667%, max: 1000%),
    tracking: (min: 0pt, max: 0pt),
  ))
  show regex(".+"): it => {
    // 整段处理空格，避免长摘要触发 show 嵌套深度限制。
    show regex(".+"): original => original
    if it.text.trim() == "" { return it }
    let result = ()
    let previous = ""
    for token in it.text.matches(regex("[^ ]+| +")) {
      let value = token.text
      if value.trim() == "" {
        let ending = previous.match(regex("(?:[a-z0-9][.!?]|[,;:])$"))
        let factor = if ending == none { 1 } else {
          let punctuation = previous.last()
          if punctuation == "," { 1.25 } else if punctuation == ";" { 1.5 }
          else if punctuation == ":" { 2 } else { 3 }
        }
        let extra = if factor >= 2 { 1em / 12 } else { 0pt }
        // 词间不应用字偶距。
        result.push(text(spacing: .25em * factor, kerning: false, " "))
        if factor != 1 {
          result.push(h(.25em + extra - .25em * factor, weak: true))
        }
      } else { result.push(text(value)); previous = value }
    }
    result.join()
  }
  show math.equation: it => { show regex(".+"): original => original; it }
  show raw: it => { show regex(".+"): original => original; it }
  body
}
