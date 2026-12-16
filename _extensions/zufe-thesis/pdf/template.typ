$zufe-header$
$for(header-includes)$
$header-includes$
$endfor$
$for(include-before)$
$include-before$
$endfor$
#let thesis-spans(..args) = {
  set text(size: 10.5pt)
  set par(first-line-indent: 0pt, leading: 8.4pt)
  table(..args.named(), stroke: none, inset: (x: 5.9776pt, y: 4.2pt),
    table.hline(stroke: .96pt), ..args.pos(), table.hline(stroke: .96pt))
}
$body$
$for(include-after)$
$include-after$
$endfor$
