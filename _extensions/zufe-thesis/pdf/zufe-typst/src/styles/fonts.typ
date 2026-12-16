#import "latin.typ": positioned-latin, sp-per-pt
#let latin = "Times New Roman"
#let fonts = (
  song: (latin, "SimSun"), hei: (latin, "SimHei"),
  kai: (latin, "KaiTi"), fang: (latin, "FangSong"),
  li: (latin, "LiSu"), mono: ("Latin Modern Mono 12", "FangSong"),
  code: ("Latin Modern Mono 9", "FangSong"),
)
#let songti(body) = text(font: fonts.song, body)
#let heiti(body) = text(font: fonts.hei, body)
#let kaishu(body) = text(font: fonts.kai, body)
#let fangsong(body) = text(font: fonts.fang, body)
#let lishu(body) = text(font: fonts.li, body)

// 封面和评阅书沿用原稿的 1/1000 em 字距，舍入余量留给下个字。
#let spaced(chars, size, spacing) = {
  let rest = 0pt
  for (i, char) in chars.enumerate() {
    if i > 0 {
      rest += spacing(i)
      let extra = calc.trunc(calc.round(rest / size * 1000, digits: 6)) * size / 1000
      h(extra)
      rest -= extra
    }
    char
  }
  h(rest)
}

// 封面、扉页和摘要共用西文字形度量。
#let shaped-latin-line(value) = context {
  let tex-size = calc.round(text.size / 1pt * sp-per-pt)
  let space = calc.ceil(tex-size / 4 - .5) / sp-per-pt * 1pt
  let pieces = value.matches(regex("[^ ]+| +")).map(x => x.text)
  let cursor = 0pt
  let items = ()
  for piece in pieces {
    if piece.trim() == "" { cursor += piece.len() * space }
    else {
      items.push((x: cursor, value: piece, font: text.font, size: text.size,
        bold: text.weight == "bold" or (type(text.weight) == int and text.weight >= 600)))
      cursor += calc.round(measure(text(piece)).width / text.size * tex-size) / sp-per-pt * 1pt
    }
  }
  box(width: pieces.map(x => measure(text(x)).width).sum(default: 0pt), height: 0pt, positioned-latin(items))
}
