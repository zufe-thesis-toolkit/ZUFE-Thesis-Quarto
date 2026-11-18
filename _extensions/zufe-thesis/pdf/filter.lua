-- SPDX-License-Identifier: AGPL-3.0-or-later
local directory = pandoc.path.directory(PANDOC_SCRIPT_FILE)
local thesis = dofile(pandoc.path.join({directory, "../shared/thesis.lua"}))
local review = dofile(pandoc.path.join({directory, "../shared/review.lua"}))
local review_pdf = dofile(pandoc.path.join({directory, "review.lua"}))

local function style_table(tab)
  -- Match the upstream table examples, without changing raw LaTeX tables.
  return {
    pandoc.RawBlock("latex", "\\begingroup\n\\linespread{1.5}\\zihao{5}\\songti\\selectfont"),
    tab,
    pandoc.RawBlock("latex", "\\endgroup"),
  }
end

local code_styles = {python = "Python", java = "Java", cpp = "C++", ["c++"] = "C++"}

local function style_code(block)
  -- Only plain language fences: retain Quarto's handling of executable cells,
  -- captions, annotations and explicit author options.
  if FORMAT ~= "latex" or #block.classes ~= 1 or block.identifier ~= "" then return nil end
  for _ in pairs(block.attributes) do return nil end
  local style = code_styles[block.classes[1]:lower()]
  if not style then return nil end
  -- A literal listings terminator must remain displayed code, not become TeX.
  if block.text:find("\\end{lstlisting}", 1, true) then return nil end
  block.classes = {}
  block.attributes.style = style
  return pandoc.RawBlock("latex", pandoc.write(pandoc.Pandoc({block}), "latex", {
    highlight_method = "idiomatic",
  }))
end

return {{Meta = thesis.configure}, {Pandoc = thesis.arrange},
  {Table = style_table, CodeBlock = style_code, Meta = function(meta)
    if FORMAT == "latex" then return review_pdf(meta, directory, review, thesis.execution_format) end
  end}}
