// 连续两条文献即合并编号，保留原生引用链接。
#let citations(body) = {
  show cite: citation => {
    if citation.form == "normal" and citation.supplement == none {
      show super: it => {
        text(size: 7.9701pt, baseline: -4.355pt, it.body)
        // 整组上标结束后只增加一次 scriptspace。
        if it.body.has("text") and it.body.text == "]" { h(.4981pt) }
      }
      show "–": [-]
      show regex("[0-9]+"): number => {
        metadata((kind: "zufe-citation-number", group: citation.location(), number: int(number.text)))
        number
      }
      show ",": comma => context {
        let same-group(m) = type(m.value) == dictionary and m.value.at("kind", default: none) == "zufe-citation-number" and m.value.group == citation.location()
        let preceding = query(selector(metadata).before(here(), inclusive: false)).filter(same-group)
        let following = query(selector(metadata).after(here(), inclusive: false)).filter(same-group)
        if (preceding.len() > 0 and following.len() > 0
          and following.first().value.number == preceding.last().value.number + 1) { [-] }
        else { comma }
      }
      citation
    } else { citation }
  }
  body
}
