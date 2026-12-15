// 正文 12 bp 的一级上下标原为 8 TeX pt。Latin Modern Math 默认缩为 70%。
// 只修正普通脚标一次，保留作者显式指定的样式和各类附加参数。
#let script-size(it) = {
  let args = it.fields()
  let base = args.remove("base")
  let keys = ("t", "b", "tl", "tr", "bl", "br").filter(k => args.at(k, default: none) != none)
  let styled = text(size: 1em, [x]).func()
  if keys.len() == 0 or keys.any(k => args.at(k).func() == styled) { return it }
  for key in keys {
    args.insert(key, text(size: (8 / 1.00375 / 12 / .7) * 1em, args.at(key)))
  }
  math.attach(base, ..args)
}

// 以原生数学字形的基线分配留白，求和、矩阵等高公式另外保留行间距。
#let display-equation(it) = context {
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
  set block(above: 0pt, below: 0pt)
  block(width: 100%, above: calc.max(1.6 * text.size, baseline - ascent),
    below: calc.max(1.35 * text.size, baseline - descent - text.size), layout(area => {
    let label = it.fields().at("label", default: none)
    assert(extent.width <= area.width + .01pt, message:
      "[ZUFE-MATH-WIDTH] " + (if label == none { "" } else { repr(label) }) +
      "公式超出版心，请用 aligned 环境分行并用 & 对齐。")
    it
  }))
}
