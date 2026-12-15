// Rebuild with quarto typst compile assets/workflow.typ
#set document(date: none)
#set page(width: 150mm, height: 30mm, margin: 0mm)
#set text(font: "Latin Modern Sans", size: 9.9626pt, top-edge: "bounds", bottom-edge: "bounds")
#let arrow = box(width: 10mm)[
  #line(start: (.2pt, 0pt), end: (10mm - .9pt, 0pt), stroke: .797pt)
  #place(right + top, dx: -.52pt, line(end: (-1.94pt, 2.08pt), stroke: .64pt))
  #place(right + top, dx: -.52pt, line(end: (-1.94pt, -2.08pt), stroke: .64pt))
]
#place(top + left, dx: 3.07mm, dy: 3.07mm, grid(
  columns: (27mm, 10mm) * 3 + (27mm,),
  align: center + horizon,
  ..("QMD", "Quarto", "Typst", "PDF").map(name => rect(
    width: 27mm, height: 13mm, radius: 1mm, stroke: .3985pt,
    align(center + horizon, name),
  )).intersperse(arrow),
))
