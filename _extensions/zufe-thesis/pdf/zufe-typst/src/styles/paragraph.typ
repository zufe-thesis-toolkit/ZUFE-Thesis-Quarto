// 固定声明和普通正文共用中文断行规则。
#import "fonts.typ": fonts
#import "latin.typ": positioned-latin

#let cjk-paragraph(value, leading: 25.38pt, flow: false, font: fonts.song, english: false, fallback: none) = context {
  set text(font: font, cjk-latin-spacing: none)
  set par(first-line-indent: 0pt, justify: false)
  let width = 160mm
  let size = text.size
  // 剩余行宽分配给中文字符间的伸缩间距。
  let count = calc.floor((width - 2 * size) / size)
  let cjk-stretch = (width - (count + 1) * size) / count
  // 宋体标点边距以 256 单位字宽计。
  let song-punctuation = ("，": (31, 71), "。": (35, 91), "；": (32, 68), "：": (32, 69), "、": (28, 91))
  let runs = if type(value) == str { ((value: value, bold: false, mono: false),) } else { value }
  let items = ()
  for run in runs {
    if run.at("atomic", default: false) { items.push(run); continue }
    for item in run.value.matches(regex("[^\\p{Han}，。；：、\\s]+|[\\p{Han}，。；：、]|\\s+")) {
      items.push((..run, value: item.text))
    }
  }
  let tokens = ()
  let previous = none
  let whitespace = none
  for item in items {
    let atomic = item.at("atomic", default: false)
    let marker = atomic and not item.at("spaced", default: false)
    if not atomic and item.value.trim() == "" { whitespace = item; continue }
    let latin = item.value.match(regex("^[\\p{Han}，。；：、]")) == none
    let family = item.at("font", default: if item.mono { fonts.mono } else { font })
    let item-size = item.at("size", default: size)
    let punctuation = if family == fonts.kai {
      ("，": (28, 73), "。": (33, 95), "；": (44, 83), "：": (44, 81), "、": (28, 91))
    } else if family == fonts.hei {
      ("，": (35, 71), "。": (33, 95), "；": (46, 81), "：": (48, 81), "、": (37, 93))
    } else { song-punctuation }
    let punct = punctuation.at(item.value, default: none)
    let ec = not marker and previous != none and not previous.marker and latin != previous.latin and (not previous.closing or whitespace != none)
    let spaced = not marker and previous != none and not previous.marker and latin and previous.latin and whitespace != none
    let factor = if not english or previous == none { 1 }
      else if previous.value.ends-with(",") { 1.25 }
      else if previous.value.ends-with(";") { 1.5 }
      else if previous.value.ends-with(":") { 2 }
      else if previous.value.match(regex("[a-z0-9][.!?]$")) != none { 3 } else { 1 }
    let space-size = if whitespace == none { size } else { whitespace.at("size", default: size) }
    let mono-space = spaced and whitespace.mono
    let plain = if atomic { item.body } else { text(font: family, size: item-size, weight: if item.bold { "bold" } else { "regular" }, item.value) }
    let body = if "link" in item { link(item.link, plain) } else { plain }
    let before = if punct != none or previous == none { 0pt }
      else if mono-space { measure(text(font: fonts.mono, " ")).width * whitespace.value.len() }
      else if ec or spaced { space-size / 4 + if factor >= 2 { space-size / 12 } else { 0pt } } else { 0pt }
    let stretch = if marker or punct != none or previous == none or previous.marker or mono-space { 0pt }
      else if ec or spaced { space-size / 8 * factor } else if not latin { cjk-stretch } else { 0pt }
    tokens.push((
      atomic: atomic, marker: marker, nobreak-before: marker or item.at("nobreak-before", default: false), value: item.value, font: family, bold: item.bold, body: body, latin: latin, font-key: (latin, family, item-size, item.bold, atomic), size: item-size, width: if latin { measure(body).width } else { item-size },
      before: before, stretch: stretch,
      shrink: if punct == none and (ec or spaced) and not mono-space { space-size / 12 / factor } else { 0pt },
      punct-shrink: if punct == none { 0pt } else { (256 - punct.sum()) / 256 * item-size },
      trim: if punct == none { 0pt } else { (256 - punct.last()) / 256 * item-size },
      closing: punct != none,
    ))
    previous = tokens.last()
    whitespace = none
  }
  // 按 TeX 的容差和松紧等级选择断行。
  let solution = none
  for emergency in (false, true) {
    let best = range(tokens.len() + 1).map(_ => ())
    best.at(0) = ((cost: 0, fitness: 1, lines: ()),)
    for start in range(tokens.len()) {
      if best.at(start).len() == 0 { continue }
      let natural = if start == 0 { 2 * size } else { 0pt }
      let stretch = 0pt
      let shrink = 0pt
      for end in range(start, tokens.len()) {
        let token = tokens.at(end)
        natural += token.width
        shrink += token.punct-shrink
        if end > start {
          natural += token.before
          stretch += token.stretch
          shrink += token.shrink
        }
        if natural - shrink > width + size { break }
        if end + 1 < tokens.len() and (tokens.at(end + 1).closing or tokens.at(end + 1).nobreak-before) { continue }
        let difference = width - natural + token.trim
        let elasticity = if difference >= 0pt { stretch } else { shrink - token.punct-shrink }
        let last = end + 1 == tokens.len()
        let ratio = if (last or emergency) and difference >= 0pt { 0 }
          else if elasticity == 0pt { 1000 } else { difference / elasticity }
        let badness = calc.min(10000, calc.round(100 * calc.pow(calc.abs(ratio), 3)))
        if ratio < -1 or badness > if emergency { 1 } else { 100 } { continue }
        let fitness = if ratio < -.5 { 0 } else if ratio <= .5 { 1 } else if ratio <= 1 { 2 } else { 3 }
        for before in best.at(start) {
          let cost = before.cost + calc.pow(10 + badness, 2) + if calc.abs(fitness - before.fitness) > 1 { 10000 } else { 0 }
          let alternatives = best.at(end + 1)
          // 代价相同取靠后的断点。
          if alternatives.any(x => x.fitness == fitness and x.cost < cost) { continue }
          alternatives = alternatives.filter(x => x.fitness != fitness)
          alternatives.push((cost: cost, fitness: fitness, lines: before.lines + ((start, end + 1),)))
          best.at(end + 1) = alternatives
        }
      }
    }
    if best.last().len() > 0 {
      solution = best.last().sorted(key: x => x.cost).first().lines
      break
    }
  }
  if solution == none {
    // 无法断开的用户内容退回原生布局；固定声明必须排入版心。
    if flow {
      if fallback != none { return fallback }
      return par(first-line-indent: (amount: 2em, all: true), runs.map(run => text(font: run.at("font", default: if run.mono { fonts.mono } else { font }),
        size: run.at("size", default: size), weight: if run.bold { "bold" } else { "regular" }, run.value)).join())
    }
    panic("ZUFE: fixed statement cannot fit the configured page")
  }
  let rows = ()
  for (line-index, (start, end)) in solution.enumerate() {
    let render-line() = {
      let line = tokens.slice(start, end)
      let indent = if start == 0 { 2 * size } else { 0pt }
      let natural = indent + line.map(x => x.width).sum() + line.slice(1).map(x => x.before).sum(default: 0pt) - line.last().trim
      let difference = width - natural
      let positive = difference >= 0pt
      let elasticity = if positive { line.slice(1).map(x => x.stretch).sum(default: 0pt) }
        else { line.slice(1).map(x => x.shrink).sum(default: 0pt) + line.slice(0, -1).map(x => x.punct-shrink).sum(default: 0pt) }
      let ratio = if line-index == solution.len() - 1 and positive or elasticity == 0pt { 0 } else { difference / elasticity }
      let x = indent
      let run-start = indent
      let previous-font = none
      let run-origin = none
      let written-origin = 0pt
      let device = 0
      let written = 0pt
      let absolute-origin = here().position().x
      let scale = 1.00375 * 65536
      let positioned = ()
      let inline = ()
      let drawn = 0pt
      for (i, token) in line.enumerate() {
        if i > 0 { x += token.before + ratio * if positive { token.stretch } else { token.shrink } }
        let tex-size = calc.round(token.size / 1pt * scale)
        if token.font-key != previous-font {
          run-start = x
          previous-font = token.font-key
          // 固定声明按字面切换记录相对位移；正文允许原生行内对象。
          let target-origin = absolute-origin + x
          written = if flow or run-origin == none { calc.round(target-origin / 1pt * 1000) / 1000 * 1pt }
            else { written-origin + calc.round((target-origin - run-origin) / 1pt * 1000) / 1000 * 1pt }
          run-origin = target-origin
          written-origin = written
          // 逻辑坐标与 PDF 位移舍入分别累积，避免标点后跳一个字距单位。
          device = calc.round(calc.round(target-origin / 1pt * 1000) / 1000 * scale)
        }
        // 字面内推进按千分之一 em 量化。
        let units = (x - run-start) / (token.size / 1000)
        let quantized = run-start + (if ratio < 0 { calc.ceil(units - .00001) } else { calc.floor(units + .00001) }) * token.size / 1000
        if not token.latin {
          let target = calc.round((absolute-origin + x) / 1pt * scale)
          let delta = (target - device) / tex-size * 1000
          let kern = if delta < 0 { calc.ceil(delta) } else { calc.floor(delta) }
          device += if kern < 0 { calc.ceil(kern * tex-size / 1000) } else { calc.floor(kern * tex-size / 1000) }
          written += kern * token.size / 1000
          quantized = written - absolute-origin
          device += tex-size
          written += token.size
        }
        if english { positioned.push((x: x, value: token.value, font: token.font, size: token.size, bold: token.bold)) }
        else if flow {
          inline.push(h(quantized - drawn))
          let width = measure(token.body).width
          inline.push(box(width: width, height: size, text(top-edge: size, bottom-edge: 0pt, token.body)))
          drawn = quantized + width
        } else { place(top + left, dx: quantized, dy: line-index * leading, text(top-edge: 0pt, bottom-edge: 0pt, token.body)) }
        x += token.width + if positive { 0pt } else { ratio * token.punct-shrink }
      }
      if english { positioned-latin(positioned, flow: true, line-size: size, width: width) }
      else if flow { box(width: width + size, height: size, par(first-line-indent: 0pt, inline.join())) }
    }
    if flow { rows.push(box(width: width, height: size, render-line())) }
    else { rows.push(render-line()) }
  }
  if flow { par(first-line-indent: 0pt, leading: leading - size, rows.join(linebreak())) }
  else { block(width: width, height: (solution.len() - 1) * leading, rows.join()) }
}
