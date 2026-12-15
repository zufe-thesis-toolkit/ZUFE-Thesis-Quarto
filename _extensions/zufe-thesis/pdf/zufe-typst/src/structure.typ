// 内容块只声明用途，页面顺序交给模板；文件名不参与判断。
#let flat(body) = {
  if body.func() == [].func() { body.children.map(flat).flatten() } else { (body,) }
}

#let is-part(node) = {
  node.func() == metadata and type(node.value) == dictionary and "zufe-part" in node.value
}

#let part(kind, title: auto, body) = {
  assert(type(body) == content, message: "ZUFE: 内容块须使用 [...] 包住正文")
  assert(title == auto or type(title) in (str, content), message: "ZUFE: 内容块标题须为文字")
  let nodes = flat(body)
  if nodes.all(x => x.func() in ([ ].func(), parbreak) or (x.func() == text and x.text.trim() == "")) { return [] }
  for node in nodes { assert(not is-part(node), message: "ZUFE: 内容块须放在文档顶层，不能嵌套") }
  metadata((zufe-part: kind, title: title, body: body))
}
#let abstract-cn(body) = part("abstract-cn", body)
#let abstract-en(body) = part("abstract-en", body)
#let thesis-conclusion = part.with("conclusion")
#let thesis-appendix(title: [], body) = part("appendix", title: title, body)
#let acknowledgements = part.with("acknowledgements")

#let arrange(body) = {
  let result = (body: [], appendices: ())
  for node in flat(body) {
    if is-part(node) {
      let item = node.value
      assert(item.zufe-part in ("abstract-cn", "abstract-en", "conclusion", "appendix", "acknowledgements"),
        message: "ZUFE: 未知内容块类型")
      if item.zufe-part == "appendix" {
        result.appendices.push((title: item.title, body: item.body))
      } else {
        assert(not item.zufe-part in result,
          message: "ZUFE: 同类内容块只能出现一次：" + item.zufe-part)
        result.insert(item.zufe-part, item)
      }
    } else {
      result.body += node
    }
  }
  result
}

#let check-placement(node) = {
  assert(not is-part(node), message: "ZUFE: 内容块须放在文档或 include 文件的顶层，不能嵌套或放入排版容器")
  node
}
