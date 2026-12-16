-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Reuse the layout's semantic elements after Quarto has resolved cross-references.
local thesis = ...
local M = {}
local quote = pandoc.json.encode
local function raw(text) return pandoc.RawBlock("typst", text) end
local function markup(blocks)
  return pandoc.write(pandoc.Pandoc(blocks), "typst", {wrap_text = "none"})
end

-- Pandoc writes escaped TeX source on a failed conversion. Catch that fallback
-- while the equation is still identifiable, including inline math without an ID.
local checked = {}
function M.math(item)
  if checked[item.text] then return end
  local output = markup({pandoc.Plain({item})})
  if output:match("^%s*\\%$") then
    thesis.fail("cannot convert math: " .. item.text, "PDF-MATH",
      "请检查公式语法，用标准数学命令替换自定义宏。")
  end
  checked[item.text] = true
end

local function label(id)
  if not id or id == "" then return "" end
  if id:find("[%s<>%[%]%(%)#]") then
    thesis.fail("invalid label: " .. id, "LABEL", "请使用字母、数字和连字符组成标识。")
  end
  return "<" .. id .. ">"
end

function M.reference(id)
  return pandoc.RawInline("typst", "#ref(" .. label(id) .. ", supplement: none)")
end

local function listing(block)
  local lang = (block.attributes.style or block.classes[1] or ""):lower()
  if lang == "c++" then lang = "cpp" end
  local caption = block.attributes.caption
  return raw("#code-listing(" .. quote(block.text) .. ", lang: " .. quote(lang)
    .. (caption and ", caption: text(" .. quote(caption) .. ")" or "") .. ")" .. label(block.identifier) .. "#parbreak()")
end

function M.algorithm(id, caption, steps, interval)
  local args, lines, numbers = {}, {}, {}
  local fields = {Require = {}, Ensure = {}}
  local current = 0
  local function content(inlines)
    inlines:walk({Math = M.math})
    return "[" .. markup({pandoc.Plain(inlines)}) .. "]"
  end
  if caption then args[1] = "caption: " .. content(caption) end
  for _, step in ipairs(steps) do
    local value = content(step.content)
    local field = fields[step.name]
    if field then
      field[#field + 1] = value
    else
      local numbered = step.name ~= "Statex"
      if numbered then current = current + 1 end
      local show = numbered and interval > 0 and current % interval == 0
      numbers[#numbers + 1] = show and tostring(current) or "none"
      lines[#lines + 1] = value
    end
  end
  local function add_field(key, values)
    if #values > 0 then args[#args + 1] = key .. ": " .. table.concat(values, " + linebreak() + ") end
  end
  add_field("requirements", fields.Require)
  add_field("ensures", fields.Ensure)
  if #numbers > 0 then args[#args + 1] = "numbers: (" .. table.concat(numbers, ",") .. ",)" end
  args[#args + 1] = "steps: (" .. table.concat(lines, ",\n") .. (#lines > 0 and "," or "") .. ")"
  return raw("#algorithm(" .. table.concat(args, ", ") .. ")" .. label(id))
end

local alignments = {AlignRight = "right", AlignCenter = "center", AlignLeft = "left"}
local function simple_table(tbl)
  -- Spans, multiple header rows and footers require Pandoc's full table writer.
  if #tbl.head.rows ~= 1 or #tbl.foot.rows > 0 or #tbl.bodies ~= 1 or #tbl.bodies[1].head > 0 then return end
  local rows, widths, align = {tbl.head.rows[1]}, {}, {}
  for _, row in ipairs(tbl.bodies[1].body) do rows[#rows + 1] = row end
  for i, spec in ipairs(tbl.colspecs) do
    align[i] = alignments[spec[1]] or "left"
    widths[i] = spec[2] and tostring(spec[2] * 100) .. "%" or "auto"
  end
  local values = {}
  for _, row in ipairs(rows) do
    if #row.cells ~= #align then return end
    for _, cell in ipairs(row.cells) do
      if cell.row_span ~= 1 or cell.col_span ~= 1 then return end
      values[#values + 1] = "[" .. markup(cell.contents) .. "]"
    end
  end
  return raw("#thesis-table(columns: (" .. table.concat(widths, ",") .. ",), align: ("
    .. table.concat(align, ",") .. ",),\n" .. table.concat(values, ", ") .. ")")
end

local function three_rules(tbl)
  local simple = simple_table(tbl)
  if simple then return simple end
  -- Keep Pandoc's span coordinates and repeatable headers for complex tables.
  local source = markup({tbl}):gsub("#table%(", "#thesis-spans(", 1)
  return raw(source)
end

local function image_source(block)
  local img = block.content and #block.content == 1 and block.content[1]
  if not img or img.t ~= "Image" then return end
  local body = markup({pandoc.Plain({img})})
  return body:match("^#box%((image%b())%)$") or body:match("^#(image%b())$"), img
end

local function figure(div)
  if not div.classes:includes("quarto-scaffold") or #div.content < 3 then return end
  local opening = div.content[1].content and div.content[1].content[1]
  if not opening or opening.t ~= "RawInline" or opening.text ~= "#figure([" then return end
  local body, img = image_source(div.content[2])
  local source = markup(div.content)
  -- Quarto splits the brackets and caption into separate Plain nodes. Newlines
  -- inside the brackets add an unwanted word space on both sides of the title.
  source = source:gsub('kind: "quarto%-float%-tbl"', 'kind: table')
    :gsub('kind: "quarto%-float%-fig"', 'kind: image')
    :gsub("(position: %a+,%s*%[)%s*(.-)%s*(%]%))", "%1%2%3")
  if body then
    local position = img.attributes["fig-pos"] or thesis.execution_format().render["fig-pos"]
    if type(position) ~= "string" then position = "htbp" end
    local placement = ""
    if not position:find("[hH]") then
      if position:find("b") then placement = "placement: bottom, "
      elseif position:find("t") then placement = "placement: top, " end
    end
    source = source:gsub("^#figure%(%[.-%], caption:", function()
      return "#figure(" .. body .. ", " .. placement .. "caption:"
    end)
  end
  return raw(source)
end

local function paragraph(block)
  -- Quarto wraps an already displayed equation in another equation, which
  -- changes its baseline. Keep a single display with the original label.
  local parts = block.content
  if #parts == 3 and parts[1].t == "RawInline" and parts[1].text:match("^#math%.equation%(")
      and parts[2].t == "Math" and parts[3].t == "RawInline" then
    local id = parts[3].text:match("(<eq%-[^>]+>)$")
    if id then return raw(markup({pandoc.Plain({parts[2]})}) .. id) end
  elseif #parts == 1 and parts[1].t == "Math" and parts[1].mathtype == "DisplayMath" then
    return raw("#[\n#set math.equation(numbering: none)\n" .. markup({block}) .. "\n]")
  end
  local body = image_source(block)
  if body then return raw("#figure(" .. body .. ", numbering: none)") end
end

M.filter = {CodeBlock = listing, Table = three_rules, Div = figure, Para = paragraph}
return M
