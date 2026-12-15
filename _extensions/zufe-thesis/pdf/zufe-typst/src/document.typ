#import "config.typ": configure
#import "styles/body.typ": body-style, section-kind, appendix-number, reset-objects
#import "pages/bachelor.typ": bachelor-cover, bachelor-statement
#import "pages/graduate.typ": graduate-cover, graduate-statement, title-pages, backcover
#import "pages/frontmatter.typ": abstracts, contents-page
#import "pages/review.typ": review-form
#import "styles/components.typ": code-listing
#import "styles/citations.typ": citations
#import "styles/fonts.typ": fonts
#import "styles/prose.typ": typeset-prose
#import "structure.typ": arrange, check-placement, flat

// 兼容通过 appendices 参数传入的一级标题分段。
#let appendix-sections(body) = {
  let sections = ()
  let current = none
  for node in flat(body) {
    let fields = node.fields()
    let level = fields.at("level", default: auto)
    if level == auto { level = fields.at("depth", default: 1) + fields.at("offset", default: 0) }
    if node.func() == heading and level == 1 {
      if current != none { sections.push(current) }
      current = (title: node.body, body: [])
    } else if current != none {
      current.insert("body", current.body + node)
    } else {
      assert(node.func() in ([ ].func(), parbreak), message: "ZUFE: 附录内容应以 = 标题开始")
    }
  }
  if current != none { sections.push(current) }
  sections
}

// 章标题字间距为 15.984 pt，目录项另用一字宽。
// 书签只读取静态内容，因此仅对字距使用 context。
#let special-title(first, last) = [#first#context h(if text.size == 16pt { 15.984pt } else { 1em })#last]

// 导出器分次排正文与评阅表。FNV-1a 检测期间的编辑，命令行不传姓名、学号等原值。
#let export-key(config) = {
  let data = bytes(json.encode(config, pretty: false))
  let checksum = array(data).fold(2166136261, (hash, byte) => calc.rem(hash.bit-xor(byte) * 16777619, 4294967296))
  (repr(config.anonymous), config.review-form, str(checksum)).join("/")
}

#let reference-section(references, nocite) = {
  heading(level: 1, numbering: none)[参考文献]
  {
    set par(first-line-indent: (amount: 2em, all: true), hanging-indent: 0pt)
    set bibliography(style: "styles/gb7714-2015-numeric.csl", title: none, full: "@*" in nocite)
    for key in nocite {
      if key != "@*" { cite(label(key.trim("@", at: start)), form: none) }
    }
    // 字段间标点单独成形，避免跨字段字偶距。
    show regex("[.,;: ]"): it => [#h(0pt)#it#h(0pt)]
    show link: set text(kerning: false)
    // 参考文献编号后额外留 0.5 mm。
    show regex("\\[[0-9]+\\]"): it => [#it#h(.5mm)]
    // 文献类型标记中的斜线使用等宽字体。
    show regex("\\[[A-Z]+/[A-Z]+\\]"): it => {
      let parts = it.text.split("/")
      [#parts.first()#text(font: fonts.mono, "/")#parts.last()]
    }
    move(dy: -1.559pt, pad(left: 27pt, bibliography(references)))
  }
}

#let special-section(title, body) = {
  section-kind.update("special")
  heading(level: 1, numbering: none, title)
  counter(heading).update((0,))
  set heading(numbering: (..ns) => ns.pos().slice(1).map(str).join(". "))
  typeset-prose(body)
}

#let thesis(
  info: (:), abstract-cn: none, abstract-en: none, conclusion: none,
  conclusion-title: special-title("结", "论"), bibliography: none, references: none, appendices: (),
  acknowledgements: none, acknowledgements-title: special-title("致", "谢"), body,
) = {
  let config = configure(info)
  let output = sys.inputs.at("zufe-output", default: "thesis")
  if output == "plan" {
    return [#metadata((mode: config.review-form, anonymous: config.anonymous, key: export-key(config))) <zufe-review-plan>]
  }
  if "zufe-export-key" in sys.inputs {
    assert(sys.inputs.zufe-export-key == export-key(config), message: "ZUFE: 论文信息在导出期间已更改，请重新导出")
  }
  if output == "review" {
    return {
      set document(date: none)
      review-form(config)
    }
  }
  assert(output == "thesis", message: "ZUFE: unknown output: " + output)
  assert(bibliography == none or references == none, message: "ZUFE: bibliography 和 references 只能使用其一")
  let references = if bibliography == none { references } else { bibliography }
  let parts = arrange(body)
  let body = parts.body
  let supplied = (abstract-cn: abstract-cn, abstract-en: abstract-en,
    conclusion: conclusion, acknowledgements: acknowledgements)
  for (kind, value) in supplied {
    if kind in parts {
      assert(value == none, message: "ZUFE: 同一部分不能同时通过参数和内容块提供：" + kind)
      supplied.insert(kind, parts.at(kind).body)
    }
  }
  let abstract-cn = supplied.abstract-cn
  let abstract-en = supplied.abstract-en
  let conclusion = supplied.conclusion
  let acknowledgements = supplied.acknowledgements
  if "conclusion" in parts and parts.conclusion.title != auto { conclusion-title = parts.conclusion.title }
  if "acknowledgements" in parts and parts.acknowledgements.title != auto {
    acknowledgements-title = parts.acknowledgements.title
  }
  let appendices = if type(appendices) == content { appendix-sections(appendices) } else { appendices }
  assert(type(appendices) == array, message: "ZUFE: appendices must be an array of (title, body) dictionaries")
  if parts.appendices.len() > 0 {
    assert(appendices.len() == 0, message: "ZUFE: 附录不能同时通过参数和内容块提供")
    appendices = parts.appendices
  }
  assert(appendices.len() <= 26, message: "ZUFE: 附录按 A 至 Z 编号，最多 26 份")
  for appendix in appendices {
    assert(type(appendix) == dictionary and "title" in appendix and "body" in appendix,
      message: "ZUFE: each appendix needs title and body")
  }
  set document(title: config.title, author: if config.anonymous { () } else { config.author },
    keywords: if config.provenance {
      let version = yaml("../../../_extension.yml").version
      ("ZUFE-Thesis-Quarto v" + str(version), "ZUFE-Thesis-Typst", "https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto")
    } else { () }, date: none)
  show: body => {
    body
    if config.review-form == "append" and not config.anonymous { review-form(config) }
  }
  show: body-style.with(config)
  show: citations
  show metadata: check-placement
  show raw.where(block: true): it => code-listing(it.text, lang: it.lang)
  if config.degree == "bachelor" { bachelor-cover(config) } else { graduate-cover(config) }
  if config.include-statement {
    if config.degree == "bachelor" { bachelor-statement(config) } else { graduate-statement(config) }
  }
  if config.degree != "bachelor" { title-pages(config) }
  if abstract-cn != none or abstract-en != none or config.toc {
    set page(numbering: "I")
    counter(page).update(1)
    if abstract-cn != none or abstract-en != none { abstracts(config, abstract-cn, abstract-en) }
    if config.toc { contents-page(config.toc-depth) }
  }
  set page(numbering: "1")
  counter(page).update(1)
  section-kind.update("main")
  typeset-prose(body)
  if conclusion != none {
    special-section(conclusion-title, conclusion)
  }
  assert(references != none or config.nocite.len() == 0, message: "ZUFE: nocite 需要 bibliography 文献库")
  if references != none { reference-section(references, config.nocite) }
  for (i, appendix) in appendices.enumerate() {
    section-kind.update("appendix")
    appendix-number.update(i + 1)
    counter(heading).update((0,))
    reset-objects()
    heading(level: 1, numbering: none)[附录#numbering("A", i + 1)#h(1em)#appendix.title]
    {
      counter(heading).update((i + 1,))
      set heading(numbering: "A.1.1")
      typeset-prose(appendix.body)
    }
  }
  if config.include-acknowledgements and acknowledgements != none {
    special-section(acknowledgements-title, acknowledgements)
  }
  if config.include-backcover { backcover(config) }
}
