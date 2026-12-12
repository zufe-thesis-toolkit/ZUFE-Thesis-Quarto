-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Convert the template's native TeX examples without flattening equations/code.
local M = {}
local thesis = ...
local labels = {}
local algorithm_number = 0
local code_number = 0
local font_styles = {
  mystsong = "Thesis Song", songti = "Thesis Song",
  mystkaiti = "Thesis Kai", kaishu = "Thesis Kai",
  xihei = "Thesis Hei", heiti = "Thesis Hei", lishu = "Thesis Li",
  fangsong = "Thesis Fang",
}

local function fail(text)
  thesis.fail("unsupported LaTeX: " .. text, "WORD-RAW",
    "Word 无法直接排版这条命令。请改用 Markdown，或用 .content-visible when-format=docx 提供替代内容。")
end

local function inlines(text)
  local parsed = pandoc.read(text, "latex+raw_tex")
  if #parsed.blocks == 1 and (parsed.blocks[1].t == "Para" or parsed.blocks[1].t == "Plain") then
    return parsed.blocks[1].content
  end
  fail(text)
end

local function algorithm(text)
  algorithm_number = algorithm_number + 1
  local caption = text:match("\\caption%s*(%b{})")
  local label = text:match("\\label%s*{([^}]+)}") or ("zufe-algorithm-" .. algorithm_number)
  labels[label] = tostring(algorithm_number)
  local title = pandoc.Inlines({pandoc.Strong({pandoc.Str("算法 " .. algorithm_number)}), pandoc.Space()})
  if caption then title:extend(inlines(caption:sub(2, -2))) end
  local result = pandoc.Blocks({pandoc.Div({pandoc.Para(title)}, pandoc.Attr(label, {}, {["custom-style"] = "Thesis Algorithm Caption"}))})
  local body = text:match("\\begin{algorithmic}%s*%b[](.-)\\end{algorithmic}")
    or text:match("\\begin{algorithmic}(.-)\\end{algorithmic}")
  if not body then
    thesis.fail("algorithm needs an algorithmic environment", "WORD-RAW", "请在 algorithm 内补全 algorithmic 环境。")
  end
  local depth = 0
  local number_lines = tonumber(text:match("\\begin{algorithmic}%[(%d+)%]")) or 0
  local line_number = 0
  local commands = {
    Require = "Require: ", Ensure = "Ensure: ", State = "", Statex = "",
    For = "for ", ForAll = "for all ", While = "while ", If = "if ", ElsIf = "else if ",
    Else = "else", EndFor = "end for", EndWhile = "end while", EndIf = "end if",
    Repeat = "repeat", Until = "until ", Return = "return ",
    Function = "function ", EndFunction = "end function", Procedure = "procedure ", EndProcedure = "end procedure",
  }
  for line in body:gmatch("[^\n]+") do
    line = line:match("^%s*(.-)%s*$")
    if line ~= "" and not line:match("^%%") then
      local name, rest = line:match("^\\(%a+)%s*(.*)$")
      if not name or commands[name] == nil then fail(line) end
      if name:match("^End") or name == "Else" or name == "ElsIf" or name == "Until" then depth = math.max(0, depth - 1) end
      if rest:match("^%b{}$") then rest = rest:sub(2, -2) end
      rest = rest:gsub("\\Return%s*", "return ")
      local content = pandoc.Inlines({})
      local numbered = name ~= "Require" and name ~= "Ensure" and name ~= "Statex"
      if numbered then
        line_number = line_number + 1
        if number_lines > 0 then
          local number = line_number % number_lines == 0 and tostring(line_number) .. ":" or ""
          content:insert(pandoc.Span({pandoc.Str(number)}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Algorithm Number"})))
          content:insert(pandoc.RawInline("openxml", '<w:r><w:tab/></w:r>'))
        end
      end
      content:insert(pandoc.Str(string.rep(utf8.char(160), depth * 6)))
      if commands[name] ~= "" then content:insert(pandoc.Strong({pandoc.Str(commands[name])})) end
      if rest ~= "" then content:extend(inlines(rest)) end
      if name == "For" or name == "ForAll" or name == "While" then content:insert(pandoc.Strong({pandoc.Str(" do")})) end
      if name == "If" or name == "ElsIf" then content:insert(pandoc.Strong({pandoc.Str(" then")})) end
      result:insert(pandoc.Div({pandoc.Para(content)}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Algorithm"})))
      if name == "For" or name == "ForAll" or name == "While" or name == "If" or name == "Else"
        or name == "ElsIf" or name == "Repeat" or name == "Function" or name == "Procedure" then depth = depth + 1 end
    end
  end
  result[#result].attributes["custom-style"] = "Thesis Algorithm Last"
  return result
end

local function raw_inline(item)
  if item.format == "html" and item.text:match("^%s*<!%-%-.-%-%->%s*$") then return {} end
  if item.format ~= "latex" and item.format ~= "tex" then return nil end
  local label = item.text:match("^\\ref{([^}]+)}$")
  if label then
    return pandoc.Link({pandoc.Str(label)}, "#" .. label, "", pandoc.Attr("", {"zufe-latex-ref"}))
  end
  fail(item.text)
end

local function font_span(span)
  local first = span.content[1]
  if first and first.t == "RawInline" and (first.format == "latex" or first.format == "tex") then
    local name = first.text:match("^\\(%a+)%s*$")
    if font_styles[name] then
      span.content:remove(1)
      span.attributes["custom-style"] = font_styles[name]
      return span
    end
  end
end

local function listing(block)
  local caption = block.attributes.caption
  if not caption then return nil end
  code_number = code_number + 1
  local identifier = block.identifier ~= "" and block.identifier or "zufe-listing-" .. code_number
  labels[identifier] = tostring(code_number)
  local style = block.attributes.style
  block.classes = style and {style:lower()} or block.classes
  block.attributes.caption, block.attributes.label, block.attributes.style = nil, nil, nil
  block.attributes["zufe-listing-caption"] = "true"
  block.identifier = ""
  return pandoc.Div({
    pandoc.Div({pandoc.Para("代码 " .. code_number .. "　" .. caption)}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Listing Caption"})),
    block,
  }, pandoc.Attr(identifier, {}, {["zufe-listing"] = caption}))
end

local function raw_block(item)
  if item.format == "openxml" then return nil end
  if item.format ~= "latex" and item.format ~= "tex" then
    if not item.text:match("^%s*<!%-%-.-%-%->%s*$") then
      thesis.fail("unsupported raw " .. item.format .. " block", "WORD-RAW", "请将此原生块改写为标准 Markdown。")
    end
    return {}
  end
  -- Pandoc preserves unknown commands under +raw_tex, allowing a loss check.
  local parsed = pandoc.read(item.text, "latex+raw_tex")
  local result = pandoc.Blocks({})
  for _, block in ipairs(parsed.blocks) do
    if block.t == "RawBlock" then
      if block.text:match("^\\begin{breakablealgorithm}") or block.text:match("^\\begin{algorithm}") then
        result:extend(algorithm(block.text))
      else fail(block.text) end
    else result:insert(block) end
  end
  local doc = pandoc.Pandoc(result):walk({Span = font_span})
  return doc:walk({RawInline = raw_inline, CodeBlock = listing}).blocks
end

function M.convert(doc)
  labels, algorithm_number, code_number = {}, 0, 0
  doc = doc:walk({RawBlock = raw_block})
  doc = doc:walk({Span = font_span}):walk({RawInline = raw_inline})
  doc.meta["zufe-latex-labels"] = labels
  return doc
end

return M
