-- SPDX-License-Identifier: AGPL-3.0-or-later
local directory = pandoc.path.directory(PANDOC_SCRIPT_FILE)
local thesis = dofile(pandoc.path.join({directory, "../shared/thesis.lua"}))
local review = dofile(pandoc.path.join({directory, "../shared/review.lua"}))
local review_pdf = dofile(pandoc.path.join({directory, "review.lua"}))
local check_fonts = dofile(pandoc.path.join({directory, "fonts.lua"}))

-- Quarto writes raw references, but Pandoc escapes non-ASCII identifiers for
-- headings, tables and equations. Ask the same writer for the target spelling.
-- Figures are handled entirely by Quarto and retain their original labels.
local encoded = {}
local function align_reference(item)
  if item.format ~= "latex" then return end
  local id = item.text:match("^\\ref{([^}]+)}$")
  if not id or not id:find("[\128-\255]") then return end
  local kind = id:match("^(%a+)%-")
  if kind ~= "tbl" and kind ~= "eq" and kind ~= "sec" then return end
  if not encoded[id] then
    local target = pandoc.Span("x", pandoc.Attr(id))
    local tex = pandoc.write(pandoc.Pandoc({pandoc.Plain({target})}), "latex")
    encoded[id] = assert(tex:match("\\label{([^}]+)}"), "Cannot encode #" .. id)
  end
  item.text = "\\ref{" .. encoded[id] .. "}"
  return item
end

-- PDF has no automatic line breaks inside a long identifier or a verbatim
-- string. Split only long ASCII runs, leaving UTF-8 characters intact.
local function breakable(text, inline, limit)
  if #text <= 32 then return nil end
  local result, start = pandoc.Inlines({}), 1
  for first, run in text:gmatch("()([ -~]+)") do
    -- The body fits about 72 monospace characters. Wide capitals in
    -- proportional text can take twice that space. Tables are narrower.
    local width = #run
    if inline == pandoc.Str and width <= limit then
      local _, wide = run:gsub("[A-Zmw]", "")
      width = width + wide
    end
    if #run > 32 and width > limit then
      for cut = first + 11, first + #run - 2, 12 do
        result:insert(inline(text:sub(start, cut)))
        result:insert(pandoc.RawInline("latex", "\\allowbreak{}"))
        start = cut + 1
      end
    end
  end
  if start > 1 then
    result:insert(inline(text:sub(start)))
    return result
  end
end

-- Only ordinary standalone displays. Quarto represents numbered equations
-- as a LaTeX environment with one labelled span, unnumbered ones as Math.
local function display_label(para)
  local c = para.content
  local label
  if #c == 3 and c[1].t == "RawInline" and c[1].text == "\\begin{equation}"
      and c[2].t == "Span" and c[3].t == "RawInline" and c[3].text == "\\end{equation}" then
    label = c[2].identifier:gsub("[^%w%-_:.\128-\255]", "?")
  elseif #c == 1 and c[1].t == "Math" and c[1].mathtype == "DisplayMath" then
    label = "unnumbered display"
  end
  return label
end

local function guard_display(para, label)
  para.content:insert(pandoc.RawInline("latex", "\\zufeCheckDisplay{" .. label .. "}"))
end

-- Quarto allows blank lines around displays. In TeX a new paragraph at
-- the display starts with an empty line. Attach only a standalone body
-- display to its lead-in and leave the next paragraph's indent alone.
local function has_prose(inlines)
  for _, inline in ipairs(inlines) do
    if inline.t == "Str" then return true end
    -- Look inside styled text, but not inside image captions or footnotes.
    if inline.t ~= "Image" and inline.t ~= "Note" and inline.content
      and has_prose(inline.content) then return true end
  end
  return false
end

local function prose(p)
  return p and p.t == "Para" and has_prose(p.content)
end

local function balance_displays(doc)
  local blocks, body = doc.blocks, pandoc.Blocks({})
  for i, p in ipairs(blocks) do
    local label = p.t == "Para" and display_label(p)
    if label and prose(blocks[i-1]) and prose(blocks[i+1]) then
      local lead = body[#body].content
      lead:insert(pandoc.RawInline("latex", "\\begingroup\\zufeDisplaySpacing{}"))
      guard_display(p, label)
      lead:extend(p.content)
      lead:insert(pandoc.RawInline("latex", "\\endgroup"))
    else
      body:insert(p)
    end
  end
  doc.blocks = body
  return doc
end

local function wrap_prose(block)
  -- Displays outside the main text and those without adjacent prose
  -- still need the width check even though they keep their own spacing.
  local label = block.t == "Para" and display_label(block)
  if label then guard_display(block, label) end
  -- Only touch displayed text, never link destinations, labels or metadata.
  block.content = block.content:walk({Str = function(word)
    return breakable(word.text, pandoc.Str, 72)
  end})
  return block
end

-- Verbatim environments cannot be scanned inside \footnote or the two
-- abstract macros. Keep indentation and blank lines as escaped inline code.
local function literal_code(block)
  local lines = pandoc.Inlines({})
  for line in (block.text .. "\n"):gmatch("([^\n]*)\n") do
    if #lines > 0 then lines:insert(pandoc.LineBreak()) end
    lines:insert(pandoc.Code(line == "" and " " or line))
  end
  return pandoc.Para(lines)
end

local function protect_code(container)
  return container:walk({CodeBlock = literal_code})
end

local function style_table(tab)
  -- Match the upstream table examples, without changing raw LaTeX tables.
  tab = tab:walk({Str = function(word) return breakable(word.text, pandoc.Str, 32) end})
  return {
    pandoc.RawBlock("latex", "\\begingroup\n\\linespread{1.5}\\zihao{5}\\songti\\selectfont"),
    tab,
    pandoc.RawBlock("latex", "\\endgroup"),
  }
end

local code_styles = {python = "Python", java = "Java", cpp = "C++", ["c++"] = "C++"}

local function plain(code)
  for _ in pairs(code.attributes) do return false end
  return code.identifier == ""
end

local function style_code(block)
  -- Only plain language fences: retain Quarto's handling of executable cells,
  -- captions, annotations and explicit author options.
  if FORMAT ~= "latex" or #block.classes > 1 or not plain(block) then return nil end
  local style = code_styles[(block.classes[1] or ""):lower()]
  -- listings can wrap at spaces, but not inside a single long token.
  -- Plain verbatim cannot wrap even at spaces. Count CJK at double width.
  if not style then
    for line in block.text:gmatch("[^\n]+") do
      local width = 0
      for _, c in utf8.codes(line) do
        width = width + (c == 9 and 4 or c < 128 and 1 or 2)
        if width > 72 then return literal_code(block) end
      end
    end
    return nil
  end
  local wrap = false
  for run in block.text:gmatch("[!-~]+") do
    if #run > 72 then wrap = true; break end
  end
  -- A literal listings terminator must remain displayed code, not become TeX.
  if block.text:find("\\end{lstlisting}", 1, true) then return nil end
  block.classes = {}
  block.attributes.style = style
  local latex = pandoc.write(pandoc.Pandoc({block}), "latex", {
    highlight_method = "idiomatic",
  })
  if wrap then latex = "\\begingroup\\zufeWrapListing\n" .. latex .. "\n\\endgroup" end
  return pandoc.RawBlock("latex", latex)
end

-- Quarto also injects these packages when all callouts were hidden.
local function optional_callout_package(block)
  local package = block.format == "tex" and block.text:match("^\\@ifpackageloaded{(%w+)}{}{\\usepackage[^\n]+}$")
  if package == "tcolorbox" or package == "fontawesome5" then
    block.text = "\\IfFileExists{" .. package .. ".sty}{" .. block.text .. "}{}"
    return block
  end
end

return {{Meta = thesis.configure, Pandoc = thesis.warn_deep_headings, Note = protect_code, RawInline = align_reference,
  RawBlock = optional_callout_package, Strong = thesis.check_reference, Div = function(div)
    if div.classes:includes("abstract-cn") or div.classes:includes("abstract-en") then
      return protect_code(div)
    end
  end}, {Pandoc = thesis.arrange},
  {Table = style_table, CodeBlock = style_code, Meta = function(meta)
    if FORMAT == "latex" then
      local notice = check_fonts(directory, pandoc.path.directory(quarto.doc.input_file))
      if notice then io.stderr:write(notice .. "\n") end
      return review_pdf(meta, directory, review, thesis.execution_format)
    end
  end},
  {Pandoc = balance_displays},
  {Para = wrap_prose, Plain = wrap_prose, Code = function(code)
    if #code.classes == 0 and plain(code) then return breakable(code.text, pandoc.Code, 72) end
  end}}
