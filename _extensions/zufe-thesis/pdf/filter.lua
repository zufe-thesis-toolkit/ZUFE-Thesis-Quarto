-- SPDX-License-Identifier: AGPL-3.0-or-later
local directory = pandoc.path.directory(PANDOC_SCRIPT_FILE)
local thesis = dofile(pandoc.path.join({directory, "../shared/thesis.lua"}))
local review = dofile(pandoc.path.join({directory, "../shared/review.lua"}))
local review_pdf = dofile(pandoc.path.join({directory, "review.lua"}))

local graduate
local function configure(meta)
  meta = thesis.configure(meta)
  graduate = pandoc.utils.stringify(meta.zufe.degree) ~= "bachelor"
  return meta
end

local function style_table(tab)
  local columns = tab.colspecs
  if graduate then
    for _, spec in ipairs(columns) do spec[1] = "AlignCenter" end
    tab.colspecs = columns
  end
  local function align_row(row, header)
    local column = 1
    for _, cell in ipairs(row.cells) do
      local spec = columns[column]
      local block = cell.contents[1]
      if header then cell.alignment = "AlignCenter" end
      if spec and cell.col_span == 1 and #cell.contents == 1 and (block.t == "Plain" or block.t == "Para") then
        -- Pandoc applies cell alignment inside width-constrained headers.
        -- In natural-width columns LaTeX needs stretchable glue around the text.
        if header and not spec[2] and spec[1] ~= "AlignCenter" then
          block.content:insert(1, pandoc.RawInline("latex", "\\hspace{0pt}\\hfill{}"))
          block.content:insert(pandoc.RawInline("latex", "\\hfill\\hspace{0pt}"))
        elseif not header and spec[1] == "AlignDefault" and cell.alignment == "AlignDefault" then
          local value = pandoc.utils.stringify(block):gsub("^−", "-")
          if value:match("^[+-]?%d[%d,.]*%%?$") then
            block.content:insert(1, pandoc.RawInline("latex", "\\hspace{0pt}\\hfill{}"))
          end
        end
      end
      column = column + cell.col_span
    end
  end
  for _, row in ipairs(tab.head.rows) do align_row(row, true) end
  for _, body in ipairs(tab.bodies) do
    for _, row in ipairs(body.head) do align_row(row, true) end
    if not graduate then
      for _, row in ipairs(body.body) do align_row(row, false) end
    end
  end
  local setup = "\\begingroup\n\\zufeTableStyle"
  if #tab.caption.long > 0 and #tab.head.rows > 0 then
    local title = pandoc.write(pandoc.Pandoc(tab.caption.long), "latex")
    setup = setup .. "\n\\zufeContinuationTitle{" .. title .. "}"
  end
  return {
    pandoc.RawBlock("latex", setup),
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

-- The graduate rules give paragraphs containing inline equations single spacing.
-- Tables, captions and footnotes have their own styles.
local function math_paragraphs(doc)
  if not graduate then return nil end
  local function skip(element) return element, false end
  doc.blocks = doc.blocks:walk({
    traverse = "topdown", Table = skip, Figure = skip, Note = skip,
    Para = function(para)
      local inline = false
      para:walk({traverse = "topdown", Note = skip, Math = function(math)
        if math.mathtype == "InlineMath" then inline = true end
      end})
      if inline then
        return {pandoc.RawBlock("latex", "\\par\\addvspace{3bp}\\begingroup\\linespread{1}\\selectfont"),
          para, pandoc.RawBlock("latex", "\\par\\endgroup\\addvspace{3bp}")}, false
      end
    end,
  })
  return doc
end

return {{Meta = configure}, {Pandoc = thesis.arrange},
  {Pandoc = math_paragraphs},
  {Table = style_table, CodeBlock = style_code, Meta = function(meta)
    if FORMAT == "latex" then return review_pdf(meta, directory, review, thesis.execution_format) end
  end}}
