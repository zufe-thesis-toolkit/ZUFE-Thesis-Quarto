// 单个字母、数字和右括号可直接挂脚标。复杂基底保留原生的避让规则。
#let simple-base(base) = {
  let value = base.at("text", default: none)
  type(value) == str and value.contains(regex("^[a-zA-Z0-9α-ωΑ-Ω)\\]]$"))
}

// Latin Modern Math 的一级脚标默认为 70%，12 bp 正文对应旧稿的 8 TeX pt。
#let script-size(it, display: false) = {
  let args = it.fields()
  // 标签属于原元素，不能作为 math.attach 的构造参数。
  let _ = args.remove("label", default: none)
  let base = args.remove("base")
  let keys = ("t", "b", "tl", "tr", "bl", "br").filter(k => args.at(k, default: none) != none)
  let styled = text(size: 1em, [x]).func()
  if keys.len() == 0 or keys.any(k => args.at(k).func() == styled) { return it }
  let limits = display and base.at("text", default: none) in ("∑", "∏", "∐")
  let side = simple-base(base)
  for key in keys {
    // 基线以脚标字号为单位。单下标上移，成对的上下标仍为彼此留出空间。
    let shift = if limits and key == "t" { -.14em }
      else if limits and key == "b" { .146em }
      else if side and key == "b" and keys.len() == 1 { -.146em }
      else if side and key == "t" and display { -.074em }
      else { 0pt }
    // 侧标沿用普通字宽，避免 ssty 的宽字形把后续运算符推开。
    args.insert(key, text(size: (8 / 1.00375 / 12 / .7) * 1em, baseline: shift,
      features: if side { (ssty: 0) } else { (:) }, args.at(key)))
  }
  math.attach(base, ..args)
}

// 均值线略向下移，字母仍在原基线上。显式定宽和多字符重音保持原状。
#let math-accent(it) = {
  if it.accent != "\u{304}" or it.size != 100% or not simple-base(it.base) { return it }
  text(baseline: .054em, math.accent(text(baseline: 0pt, it.base), it.accent, dotless: it.dotless))
}

// 以原生数学字形的基线分配留白，求和、矩阵等高公式另外保留行间距。
#let display-equation(it) = context {
  show math.attach: script-size.with(display: true)
  let measure-body(top) = {
    set par(leading: 0pt, first-line-indent: 0pt)
    text(top-edge: top, bottom-edge: 0pt,
      math.equation(block: false, numbering: none, math.display(it.body)))
  }
  let extent = measure(measure-body(0pt))
  // 标准行距加 10 TeX pt 的公式间距，按正文 1.53 倍行距换算。
  let baseline = (22.032pt + 10pt * 1.53 / 1.00375) * (text.size / 12pt)
  let descent = measure(measure-body(1000pt)).height - 1000pt
  let ascent = measure(it).height - descent
  // 高公式上下限的最小留白按旧稿 12 bp 正文的 19.54 和 16.44 bp 等比缩放。
  set block(above: 0pt, below: 0pt)
  block(width: 100%, above: calc.max(1.6285 * text.size, baseline - ascent),
    below: calc.max(1.37 * text.size, baseline - descent - text.size), layout(area => {
    let label = it.fields().at("label", default: none)
    assert(extent.width <= area.width + .01pt, message:
      "[ZUFE-MATH-WIDTH] " + (if label == none { "" } else { repr(label) }) +
      "公式超出版心，请用 aligned 环境分行并用 & 对齐。")
    it
  }))
}
