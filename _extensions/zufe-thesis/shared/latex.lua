-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Convert the template's native TeX examples without flattening equations/code.
local M = {}
local thesis, pdf = ...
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
  if pdf then
    thesis.fail("unsupported LaTeX: " .. text, "PDF-RAW",
      "请改用 Markdown 或原生 Typst。依赖自定义 LaTeX 宏的旧稿可继续使用 v2.2.0。")
  end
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
  local steps = {}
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
        if not pdf and number_lines > 0 then
          local number = line_number % number_lines == 0 and tostring(line_number) .. ":" or ""
          content:insert(pandoc.Span({pandoc.Str(number)}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Algorithm Number"})))
          content:insert(pandoc.RawInline("openxml", '<w:r><w:tab/></w:r>'))
        end
      end
      content:insert(pandoc.Str(string.rep(utf8.char(160), depth * 6)))
      if commands[name] ~= "" and not (pdf and (name == "Require" or name == "Ensure")) then content:insert(pandoc.Strong({pandoc.Str(commands[name])})) end
      if rest ~= "" then content:extend(inlines(rest)) end
      if name == "For" or name == "ForAll" or name == "While" then content:insert(pandoc.Strong({pandoc.Str(" do")})) end
      if name == "If" or name == "ElsIf" then content:insert(pandoc.Strong({pandoc.Str(" then")})) end
      if pdf then
        steps[#steps + 1] = {name = name, content = content}
      else
        result:insert(pandoc.Div({pandoc.Para(content)}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Algorithm"})))
      end
      if name == "For" or name == "ForAll" or name == "While" or name == "If" or name == "Else"
        or name == "ElsIf" or name == "Repeat" or name == "Function" or name == "Procedure" then depth = depth + 1 end
    end
  end
  if pdf then return {pdf.algorithm(label, caption and inlines(caption:sub(2, -2)), steps, number_lines)} end
  result[#result].attributes["custom-style"] = "Thesis Algorithm Last"
  return result
end

local font_span
local function raw_inline(item)
  if item.format == "html" and item.text:match("^%s*<!%-%-.-%-%->%s*$") then return {} end
  if item.format ~= "latex" and item.format ~= "tex" then return nil end
  local label = item.text:match("^\\ref{([^}]+)}$")
  if pdf then
    if label then return pdf.reference(label) end
    -- Pandoc can attach the next group to a spacing command as an argument.
    local group = item.text:match("^\\quad%s*(.*)$")
    if group then
      local space = pandoc.RawInline("typst", "#h(1em)")
      if group == "" then return space end
      local rest = inlines(group):walk({Span = font_span}):walk({RawInline = raw_inline})
      rest:insert(1, space)
      return rest
    end
    if item.text:match("^\\clearpage%s*$") or item.text:match("^\\newpage%s*$") then
      return pandoc.RawInline("typst", "#pagebreak()")
    end
  end
  if label then
    return pandoc.Link({pandoc.Str(label)}, "#" .. label, "", pandoc.Attr("", {"zufe-latex-ref"}))
  end
  fail(item.text)
end

function font_span(span)
  local first = span.content[1]
  if first and first.t == "RawInline" and (first.format == "latex" or first.format == "tex") then
    local name = first.text:match("^\\(%a+)%s*$")
    if font_styles[name] then
      span.content:remove(1)
      if pdf then
        span.content:insert(1, pandoc.RawInline("typst", "#" .. name .. "["))
        span.content:insert(pandoc.RawInline("typst", "]"))
        return span.content
      end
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

-- In a TeX paragraph a source newline between two Chinese font groups
-- does not add a Latin word space. Preserve explicit spaces and Latin words.
local function font_edge(item, last)
  if item.t ~= "Span" then return false end
  local command = item.content[1]
  if not command or command.t ~= "RawInline" or not font_styles[command.text:match("^\\(%a+)%s*$")] then return false end
  local text = pandoc.utils.stringify(item.content)
  if text == "" then return false end
  local cp = utf8.codepoint(text, last and utf8.offset(text, -1) or 1)
  return cp >= 0x3000 and cp <= 0x303F or cp >= 0x3400 and cp <= 0x9FFF
    or cp >= 0xF900 and cp <= 0xFAFF or cp >= 0xFF01 and cp <= 0xFF60 or cp >= 0x20000 and cp <= 0x323AF
end

local function tex_paragraph(block, continuation)
  local parts = block.content
  for i = #parts - 1, 2, -1 do
    if parts[i].t == "SoftBreak" and font_edge(parts[i - 1], true) and font_edge(parts[i + 1], false) then
      parts:remove(i)
    end
  end
  if continuation then
    parts:insert(1, pandoc.RawInline("typst", "#par(first-line-indent: 0pt)["))
    parts:insert(pandoc.RawInline("typst", "]"))
  end
  block.content = parts
end

local function raw_block(item)
  if item.format == "openxml" or pdf and item.format == "typst" then return nil end
  if item.format ~= "latex" and item.format ~= "tex" then
    if not item.text:match("^%s*<!%-%-.-%-%->%s*$") then
      if pdf then fail(item.text) end
      thesis.fail("unsupported raw " .. item.format .. " block", "WORD-RAW", "请将此原生块改写为标准 Markdown。")
    end
    return {}
  end
  -- Pandoc preserves unknown commands under +raw_tex, allowing a loss check.
  if pdf and (item.text:match("^%s*\\clearpage%s*$") or item.text:match("^%s*\\newpage%s*$")) then
    return pandoc.RawBlock("typst", "#pagebreak()")
  end
  local parsed = pandoc.read(item.text, "latex+raw_tex")
  local result = pandoc.Blocks({})
  local cursor, continuation = 1, false
  for _, block in ipairs(parsed.blocks) do
    if block.t == "RawBlock" then
      if block.text:match("^\\begin{breakablealgorithm}") or block.text:match("^\\begin{algorithm}") then
        result:extend(algorithm(block.text))
        -- Without a blank line the following text continues the same paragraph.
        if pdf then
          local _, stop = item.text:find(block.text, cursor, true)
          continuation = stop and item.text:sub(stop + 1):match("^[ \t]*\r?\n?[ \t]*%S")
          if stop then cursor = stop + 1 end
        end
      else fail(block.text) end
    else
      if pdf and block.t == "Para" then tex_paragraph(block, continuation) end
      continuation = false
      result:insert(block)
    end
  end
  if pdf then return result end
  local doc = pandoc.Pandoc(result):walk({Span = font_span})
  return doc:walk({RawInline = raw_inline, CodeBlock = listing}).blocks
end

function M.convert(doc)
  labels, algorithm_number, code_number = {}, 0, 0
  doc = doc:walk({RawBlock = raw_block})
  doc = doc:walk({Span = font_span}):walk({RawInline = raw_inline})
  if not pdf then doc.meta["zufe-latex-labels"] = labels end
  return doc
end

return M
