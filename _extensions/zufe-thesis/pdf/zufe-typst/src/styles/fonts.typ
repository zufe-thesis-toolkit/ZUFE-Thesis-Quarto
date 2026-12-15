#import "latin.typ": positioned-latin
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

// 封面西文沿用 TeX 的定点词距和 PDF 字符推进精度。
#let fixed-latin-line(value) = context {
  let pieces = value.matches(regex("[^ ]+| +")).map(x => x.text)
  let widths = pieces.map(x => measure(text(x)).width)
  let tex-size = calc.round(text.size / 1pt * 1.00375 * 65536) / 65536
  let space = calc.ceil(tex-size / 4 * 65536 - .5) / 65536 / 1.00375 * 1pt
  box(width: widths.sum(), height: 0pt)[
    #let cursor = 0pt
    #let spaces = 0
    #let written-space = 0pt
    #for piece in pieces {
      if piece.trim() == "" {
        spaces += piece.len()
        let total = calc.floor(spaces * space / (text.size / 1000)) * text.size / 1000
        cursor += total - written-space
        written-space = total
      } else {
        let letters = piece.clusters()
        for (i, letter) in letters.enumerate() {
          if i > 0 {
            let pair = letters.at(i - 1) + letter
            let kern = measure(text(pair)).width - measure(text(letters.at(i - 1))).width - measure(text(letter)).width
            let units = kern / text.size * 1000
            cursor += (if units < 0 { calc.ceil(units) } else { calc.floor(units) }) * text.size / 1000
          }
          place(top + left, dx: cursor, text(top-edge: 0pt, bottom-edge: 0pt, letter))
          cursor += calc.round(measure(text(letter)).width / text.size * 1000) * text.size / 1000
        }
      }
    }
  ]
}

// 英文标题与摘要正文共用字形度量。
#let shaped-latin-line(value) = context {
  let scale = 1.00375 * 65536
  let tex-size = calc.round(text.size / 1pt * scale)
  let space = calc.ceil(tex-size / 4 - .5) / scale * 1pt
  let pieces = value.matches(regex("[^ ]+| +")).map(x => x.text)
  let cursor = 0pt
  let items = ()
  for piece in pieces {
    if piece.trim() == "" { cursor += piece.len() * space }
    else {
      items.push((x: cursor, value: piece, font: text.font, size: text.size,
        bold: text.weight == "bold" or (type(text.weight) == int and text.weight >= 600)))
      cursor += calc.round(measure(text(piece)).width / text.size * tex-size) / scale * 1pt
    }
  }
  box(width: pieces.map(x => measure(text(x)).width).sum(default: 0pt), height: 0pt, positioned-latin(items))
}
