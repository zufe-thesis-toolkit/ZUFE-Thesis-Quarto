// 普通正文统一字距；引用、脚注和行内数学保持原生对象。
#import "paragraph.typ": cjk-paragraph
#import "fonts.typ": fonts
#import "body.typ": number-at, heading-depth
#import "spacing.typ": english-spacing
#import "../structure.typ": flat

#let runs(nodes, bold: false, references: true) = {
  let result = ()
  // 相邻文献保持为一组，交由原生 CSL 处理编号和链接。
  let pending = ()
  let flush(pending) = {
    let flushed = ()
    let trailing = ()
    while pending.len() > 0 and pending.last().func() == [ ].func() {
      trailing.push(pending.pop())
    }
    if pending.len() > 0 {
      flushed.push((value: "", bold: false, mono: false, atomic: true, body: pending.join()))
    }
    if trailing.len() > 0 { flushed.push((value: " ", bold: false, mono: false)) }
    flushed
  }
  for node in nodes {
    if references and not bold and node.func() == ref and node.fields().at("form", default: "normal") == "normal" and query(node.target).len() == 0 {
      pending.push(node)
      continue
    }
    if pending.len() > 0 and node.func() == [ ].func() { pending.push(node); continue }
    result += flush(pending)
    pending = ()
    if references and not bold and node.func() == footnote {
      result.push((value: "", bold: false, mono: false, atomic: true, body: node))
      continue
    }
    if references and not bold and node.func() == math.equation and not node.fields().at("block", default: false) {
      let metrics(top, bottom) = {
        set par(leading: 0pt)
        text(top-edge: top, bottom-edge: bottom, node)
      }
      let descent = measure(metrics(1000pt, 0pt)).height - 1000pt
      let ascent = measure(metrics(0pt, 0pt)).height - descent
      // 高公式退回原生段落，以保留行高扩展。
      if ascent > text.size or descent > par.leading { return none }
      result.push((value: "", bold: false, mono: false, atomic: true, spaced: true, body: node))
      continue
    }

    if node.func() == [ ].func() { result.push((value: " ", bold: bold, mono: false)) }
    else if node.func() == text { result.push((value: node.text, bold: bold, mono: false)) }
    else if node.func() == strong and node.fields().at("delta", default: 300) == 300 {
      let nested = runs(flat(node.body), bold: true, references: references)
      if nested == none { return none }
      result += nested
    } else if node.func() == raw and not node.fields().at("block", default: false) and node.fields().at("lang", default: none) == none and not node.text.contains("\n") and node.text.match(regex("[^\\x00-\\x7F]")) == none {
      result.push((value: node.text, bold: bold, mono: true))
    } else if references and node.func() == ref and node.fields().at("form", default: "normal") == "normal" {
      if bold { return none }
      let targets = query(node.target)
      if targets.len() != 1 { return none }
      let target = targets.first()
      if target.func() not in (figure, math.equation, heading) { return none }
      let supplement = node.fields().at("supplement", default: auto)
      if supplement == auto { supplement = target.supplement }
      if type(supplement) == function { supplement = supplement(target) }
      if supplement != none {
        let label-runs = runs(flat(supplement))
        if label-runs == none { return none }
        result += label-runs
        result.push((value: " ", bold: false, mono: false))
      }
      let number = number-at(target)
      // 多级标题的编号带有水平间距，保留原生链接和内容。
      if type(number) != str { return none }
      result.push((value: number, bold: false, mono: false, link: target.location(), nobreak-before: supplement != none))
    } else { return none }
  }
  result += flush(pending)
  result
}

#let typeset-prose(body, font: fonts.song, prefix: none, english: false) = context {
  // 对超长的英文标识符提供断点；不改变链接目标或复制出的正文。
  show regex("[!-~]{33,}"): it => it.text.matches(regex(".{1,4}")).map(x => box(height: 1em, text(x.text))).join()
  let prefix-content = if prefix == none { [] } else {
    text(font: prefix.font, size: prefix.size, weight: if prefix.bold { "bold" } else { "regular" }, prefix.value)
  }
  // 自定义样式保留原生排版，不套用固定正文网格。
  if (text.font != font.map(lower) or text.size != 12pt
    or text.weight not in ("regular", 400) or text.style != "normal" or text.tracking != 0pt
    or par.leading != 10.032pt or raw.lang != none or strong.delta != 300) {
    return prefix-content + body
  }
  let result = ()
  let group = ()
  let first = true
  let finish(group, first) = {
    if group.len() == 0 { return [] }
    let structural = group.any(node => node.func() in (heading, figure, block)
      or (node.func() == math.equation and node.fields().at("block", default: false)))
    let marker = metadata(if structural { "zufe-body-block" } else { "zufe-body-paragraph" })
    let original = (if first { prefix-content + if english and prefix != none { [ ] } else { [] } } else { [] }) + group.join()
    let pieces = runs(group, references: not english)
    if pieces != none {
      let plain = pieces.map(x => x.value).join()
      // 长段交给原生分页，避免整段求最优断点时反复复制已排的行。
      if plain.len() > 4096 or plain.contains(regex("[!-~]{33,}")) { return marker + original }
      if (english or plain.match(regex("\\p{Han}")) != none) and plain.match(regex("[^\\p{Han}，。；：、\\x00-\\x7F]")) == none {
        return marker + cjk-paragraph((if first and prefix != none { (prefix,) + if english { ((value: " ", bold: false, mono: false),) } else { () } } else { () }) + pieces,
          font: font, english: english, leading: 22.032pt, flow: true, fallback: original)
      }
    }
    marker + if english { english-spacing(original) } else { original }
  }
  for child in flat(body) {
    if child.func() == parbreak {
      // 跳过五、六级标题紧随的空段，让其与同一段的正文接排。
      let last = group.rev().find(x => x.func() != [ ].func())
      if last != none and last.func() == heading and heading-depth(last) >= 5 { continue }
      result.push(finish(group, first))
      if group.len() > 0 { first = false }
      result.push(child)
      group = ()
    }
    else {
      group.push(child)
      // Pandoc 在标题、独立公式后可能只输出一个换行。把后文单独排段，
      // 否则它会和块元素一起跳过正文的中西文间距处理。
      if ((child.func() == heading and heading-depth(child) < 5)
        or (child.func() == math.equation and child.fields().at("block", default: false))) {
        result.push(finish(group, first))
        first = false
        group = ()
      }
    }
  }
  result.push(finish(group, first))
  result.join()
}
