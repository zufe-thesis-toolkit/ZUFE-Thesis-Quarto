-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Finish native Word layout, object numbering, and the editable contents field.
local stringify = pandoc.utils.stringify
local directory = pandoc.path.directory(PANDOC_SCRIPT_FILE)
local captions = dofile(pandoc.path.join({directory, "captions.lua"}))
local code = dofile(pandoc.path.join({directory, "code.lua"}))
local thesis = dofile(pandoc.path.join({directory, "../shared/thesis.lua"}))

local function inline_edge(item, last)
  while item and (item.t == "Emph" or item.t == "Strong" or item.t == "Span"
    or (item.t == "Link" and not item.classes:includes("quarto-xref"))) do
    item = item.content[last and #item.content or 1]
  end
  return item
end

-- Do not center a paragraph just because it has an inline icon or a footnote
-- containing an image. Standalone linked pictures still need figure spacing.
local function only_images(content)
  local found = false
  for _, item in ipairs(content) do
    if item.t == "Image" then
      if item.src == "zufe-school-logo.png" or item.src:match("^zufe%-cover%-") then return false end
      found = true
    elseif item.t == "Link" or item.t == "Span" or item.t == "Emph" or item.t == "Strong" then
      if not only_images(item.content) then return false end
      found = true
    elseif item.t ~= "Space" and item.t ~= "SoftBreak" and item.t ~= "LineBreak" then
      return false
    end
  end
  return found
end

local function is_object_reference(item)
  if not item or item.t ~= "Link" or not item.classes:includes("quarto-xref") then return false end
  local prefix = item.target:match("^#(%a+)%-")
  return prefix == "fig" or prefix == "tbl" or prefix == "eq"
end

local function has_chinese_edge(item, last)
  if not item or item.t ~= "Str" or item.text == "" then return false end
  local c = utf8.codepoint(item.text, last and utf8.offset(item.text, -1) or 1)
  return (c >= 0x3400 and c <= 0x9fff) or (c >= 0xf900 and c <= 0xfaff)
    or (c >= 0x20000 and c <= 0x323af) or (c >= 0x3000 and c <= 0x303f)
    or (c >= 0xff01 and c <= 0xff60) or (c >= 0x2018 and c <= 0x201d)
end

-- Markdown may need a space to delimit @fig-id from the next Chinese word.
-- Keep that delimiter out of Word prose while preserving English word spaces.
local function trim_reference_spaces(inlines)
  for i = #inlines - 1, 2, -1 do
    if inlines[i].t == "Space" or inlines[i].t == "SoftBreak" then
      local left, right = inline_edge(inlines[i - 1], true), inline_edge(inlines[i + 1], false)
      if (is_object_reference(left) and has_chinese_edge(right, false))
        or (is_object_reference(right) and has_chinese_edge(left, true)) then
        inlines:remove(i)
      end
    end
  end
  return inlines
end

-- Pandoc splits a display inside prose into a paragraph with the surrounding
-- style. Word clips tall OMML if that style specifies an exact line height.
local function tall_math(block)
  for _, item in ipairs(block.content) do
    if item.t == "Math" and (item.mathtype == "DisplayMath"
      or item.text:find("\\[dt]?frac") or item.text:find("\\begin{")) then
      return true
    end
  end
end

local function math_prose(block)
  if tall_math(block) then
    local style = block.t == "Plain" and "Compact Math" or "Body Text Math"
    return pandoc.Div({pandoc.Para(block.content)}, pandoc.Attr("", {}, {["custom-style"] = style})), false
  end
end

local function word_paragraph(content)
  local doc = pandoc.Pandoc({pandoc.Para(content)})
  for _, part in ipairs(pandoc.zip.Archive(pandoc.write(doc, "docx")).entries) do
    if part.path == "word/document.xml" then return part:contents() end
  end
end

-- Pandoc's standalone display writer emits an unnumbered w:p even inside a
-- list. Use the same native OMML as an inline payload in a list paragraph.
local function list_equation(formula)
  local omml = assert(word_paragraph({formula}):match("<m:oMathPara>.-</m:oMathPara>"))
  omml = omml:gsub('<m:jc m:val="center"', '<m:jc m:val="left"', 1)
  local para = pandoc.Para({pandoc.RawInline("openxml", omml)})
  return pandoc.Div({para}, pandoc.Attr("", {}, {["custom-style"] = "Compact Math"}))
end

local function mark_first(blocks)
  local first = blocks[1]
  if not first then return end
  if first.t == "CodeBlock" then
    blocks[1] = code.render(first, true)
  elseif first.t == "BlockQuote" or first.t == "Div" then
    mark_first(first.content)
  elseif first.t == "Plain" or first.t == "Para" then
    local formula = first.content[1]
    if not formula then return end
    if formula.t == "Math" and formula.mathtype == "DisplayMath" then
      blocks[1] = list_equation(formula)
      first.content:remove(1)
      local next_item = first.content[1]
      if next_item and (next_item.t == "SoftBreak" or next_item.t == "Space") then first.content:remove(1) end
      if #first.content > 0 then blocks:insert(2, first) end
    elseif #first.content == 1 and formula.t == "Span" and formula.identifier:match("^eq%-")
      and formula.content[1] and formula.content[1].t == "Math" then
      -- Numbered equations use a three-cell table with native caption fields.
      -- Keep the list marker with that table instead of stealing the next item's number.
      blocks[1] = pandoc.Para(first.content)
      local marker = pandoc.Para({pandoc.RawInline("openxml", "<w:r/>")})
      blocks:insert(1, pandoc.Div({marker}, pandoc.Attr("", {}, {["custom-style"] = "Thesis List Marker"})))
    end
  end
end

local function list_start(list)
  for _, blocks in ipairs(list.content) do mark_first(blocks) end
  return list
end

-- Pandoc normally applies one Block Text style at every quote depth. Keep
-- paragraphs and rich inlines editable, with the margins of LaTeX's quote list.
local function style_quote(quote, depth)
  local count = #quote.content
  for index, block in ipairs(quote.content) do
    if block.t == "Para" or block.t == "Plain" then
      local name = "Block Text"
      if depth > 1 then name = name .. " " .. math.min(depth, 6) end
      if count == 1 then name = name .. " Only"
      elseif index == 1 then name = name .. " First"
      elseif index == count then name = name .. " Last" end
      if tall_math(block) then name = name .. " Math" end
      quote.content[index] = pandoc.Div({block}, pandoc.Attr("", {}, {["custom-style"] = name}))
    elseif block.t == "BlockQuote" then
      quote.content[index] = style_quote(block, depth + 1)
    else
      quote.content[index] = block:walk({traverse = "topdown", BlockQuote = function(inner)
        return style_quote(inner, depth + 1), false
      end})
    end
  end
  return quote
end

local function size_text_table(tab, available_width)
  for _, spec in ipairs(tab.colspecs) do if spec[2] then return end end
  local widths, simple = {}, true
  for index in ipairs(tab.colspecs) do widths[index] = 18 end
  local function row_widths(row)
    if #row.cells ~= #widths then simple = false; return end
    for index, cell in ipairs(row.cells) do
      if cell.col_span ~= 1 or cell.row_span ~= 1 then simple = false; return end
      pandoc.Pandoc(cell.contents):walk({Image = function() simple = false end, Math = function() simple = false end})
      local maximum = 0
      for line in (stringify(cell.contents) .. "\n"):gmatch("([^\n]*)\n") do
        local width = 0
        for _, character in utf8.codes(line) do
          local glyph = utf8.char(character)
          width = width + (character >= 256 and 10.5 or glyph:match("[A-Z]") and 7.5
            or glyph:match("[%s%p]") and 2.625 or 5.25)
        end
        maximum = math.max(maximum, width)
      end
      widths[index] = math.max(widths[index], maximum + 8)
    end
  end
  for _, row in ipairs(tab.head.rows) do row_widths(row) end
  for _, body in ipairs(tab.bodies) do
    for _, row in ipairs(body.head) do row_widths(row) end
    for _, row in ipairs(body.body) do row_widths(row) end
  end
  for _, row in ipairs(tab.foot.rows) do row_widths(row) end
  if not simple then return end
  local total = 0
  for _, width in ipairs(widths) do total = total + width end
  local scale = math.min(1, available_width / total)
  local specifications = {}
  for index, width in ipairs(widths) do specifications[index] = {tab.colspecs[index][1], width * scale / available_width} end
  tab.colspecs = specifications
end

-- Preserve a single searchable number, with the extra space after its dots
-- carried by Word character formatting just as zufe.cls uses horizontal glue.
local function format_section_number(header)
  if not header.attributes.number then return nil end
  local number = header.content[1]
  if not number or number.t ~= "Str" or header.classes:includes("unnumbered") then return nil end
  local level = header.level
  if level < 1 or level > 3 or not number.text:match("^[%dA-Z]+[.%d]*$") then return nil end
  local content = pandoc.Inlines({})
  local point_style = level == 2 and "Thesis Section Point" or "Thesis Subsection Point"
  for token in number.text:gmatch("[^.]+%.?") do
    content:insert(pandoc.Str(token:gsub("%.$", "")))
    if token:sub(-1) == "." then
      content:insert(pandoc.Span({pandoc.Str(".")}, pandoc.Attr("", {}, {["custom-style"] = point_style})))
    end
  end
  if #header.content >= 2 then
    -- Word keeps nonbreaking spaces when rebuilding a TOC, but drops en spaces.
    content:insert(pandoc.Span({pandoc.Str(utf8.char(160, 160))}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Heading Space"})))
  end
  for i = 3, #header.content do content:insert(header.content[i]) end
  header.content = content
  return header
end

-- A Word style separator hides just the paragraph mark. The heading and
-- its following prose remain independently editable, including in the TOC.
local function run_in_heading(header)
  -- External relationships, notes and named spans need the full document
  -- writer. Never copy their private IDs out of a temporary DOCX.
  local needs_writer = false
  local function skip() needs_writer = true end
  header:walk({Note = skip, Image = skip, Link = skip, Cite = skip,
    Span = function(span) if span.identifier ~= "" then skip() end end,
    RawInline = function(raw) if raw.format ~= "openxml" then skip() end end})
  if needs_writer then return nil end
  local runs = word_paragraph(header.content):match("<w:p><w:pPr>.-</w:pPr>(.-)</w:p>")
  if not runs then return nil end
  local style = (header.classes:includes("unlisted") and "ThesisUnlistedHeading" or "Heading") .. header.level
  local xml = '<w:p><w:pPr><w:pStyle w:val="' .. style .. '"/>'
    .. '<w:rPr><w:vanish/><w:specVanish/></w:rPr></w:pPr>'
    .. runs .. '<w:r><w:t>' .. utf8.char(0x2003) .. '</w:t></w:r></w:p>'
  return pandoc.Div({pandoc.RawBlock("openxml", xml)}, pandoc.Attr(header.identifier))
end

local function run_in_sections(blocks)
  for i = 1, #blocks - 1 do
    local h, p = blocks[i], blocks[i+1]
    -- Tall equations need the flexible line height supplied by math_prose.
    if h.t == "Header" and (h.level == 5 or h.level == 6) and p.t == "Para" and not tall_math(p) then
      local heading = run_in_heading(h)
      if heading then
        blocks[i] = heading
        blocks[i+1] = pandoc.Div({p}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Run In Body"}))
      end
    end
  end
  return blocks
end

local function populate_toc(doc, identifiers)
  local headers, next_target = {}, 0
  local function record(content, level, label)
    repeat next_target = next_target + 1 until not identifiers["zufe_toc_" .. next_target]
    local target = "zufe_toc_" .. next_target
    local id = tostring(900000 + #headers)
    local title = pandoc.Span(label or content):walk({
      Note = function() return {} end, Link = function(link) return link.content end,
      -- Named text belongs to the heading, not its copy in the cached TOC.
      Span = function(span) span.identifier = ""; return span end,
    }).content
    headers[#headers + 1] = {target = target, level = level, title = title, abstract = label ~= nil}
    content:insert(1, pandoc.RawInline("openxml", '<w:bookmarkStart w:id="' .. id .. '" w:name="' .. target .. '"/>'))
    content:insert(pandoc.RawInline("openxml", '<w:bookmarkEnd w:id="' .. id .. '"/>'))

  end
  doc = doc:walk({
    Header = function(header)
      if not header.classes:includes("unlisted") then record(header.content, header.level) end
      return header
    end,
    Div = function(div)
      local title = div.attributes["zufe-toc-title"]
      if not title or not div.identifier:match("^zufe%-abstract%-") then return nil end
      record(div.content[1].content, 1, pandoc.Inlines({pandoc.Str(title)}))
      return div
    end,
  })
  return doc:walk({Div = function(div)
    local depth = tonumber(div.attributes["zufe-toc-depth"])
    if not depth or #div.content > 0 then return nil end
    local abstracts, entries = pandoc.Blocks({}), pandoc.Blocks({})
    for _, header in ipairs(headers) do
      if header.level <= depth then
        local link = pandoc.Link(header.title, "#" .. header.target)
        local content = {pandoc.Span({link}, pandoc.Attr("", {}, {["custom-style"] = "Thesis TOC Link"}))}
        content[#content + 1] = pandoc.RawInline("openxml", '<w:r><w:ptab w:alignment="right" w:relativeTo="margin" w:leader="dot"/></w:r><w:fldSimple w:dirty="true" w:instr=" PAGEREF ' .. header.target .. ' \\h "><w:r><w:t> </w:t></w:r></w:fldSimple>')
        local group = header.abstract and abstracts or entries
        group:insert(pandoc.Div({pandoc.Para(content)}, pandoc.Attr("", {}, {["custom-style"] = "toc " .. header.level})))
      end
    end
    if #entries == 0 then entries:insert(pandoc.Div({pandoc.Para("更新目录以显示章节及页码。")})) end
    -- Abstracts use short labels independently of their printed thesis titles.
    -- Their bookmarked page references precede the regeneratable heading TOC.
    entries[1].content[1].content:insert(1, pandoc.RawInline("openxml",
      '<w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r><w:r><w:instrText xml:space="preserve"> TOC \\o "1-'
      .. depth .. '" \\t "Thesis Unnumbered Chapter,1" \\h \\z </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'))
    entries[#entries].content[1].content:insert(pandoc.RawInline("openxml", '<w:r><w:fldChar w:fldCharType="end"/></w:r>'))
    abstracts:extend(entries)
    return abstracts
  end})
end

function Pandoc(doc)
  -- Reserve user identifiers before generating private TOC bookmarks.
  local identifiers = {}
  local function reserve(element)
    local id = element.identifier
    if id == "" then return end
    identifiers[id] = true
  end
  doc = doc:walk({Inlines = trim_reference_spaces, Strong = thesis.check_reference, Header = reserve, Div = reserve,
    BulletList = list_start, OrderedList = list_start,
    Span = reserve, Table = reserve, Image = reserve, CodeBlock = reserve})
  thesis.warn_deep_headings(doc)
  local text_width = 9072
  local equation_style = "Thesis Equation"
  local caption_targets, subcaption_parents = {count = 0, chapter_scoped = {}}, {}
  local targets = {}
  local labels = doc.meta["zufe-latex-labels"] or {}
  -- Collect identifiers after Quarto has lowered floats to ordinary Pandoc
  -- blocks. Before that stage their identifiers live in Quarto custom nodes.
  local current_appendix, current_chapter = nil, "0"
  local listing_counts = {}
  for index, block in ipairs(doc.blocks) do
    if block.t == "Header" and block.level == 1 then
      current_appendix = block.attributes["zufe-appendix"]
      current_chapter = current_appendix or block.attributes.number or current_chapter
    end
    local chapter = current_chapter
    local rewritten = pandoc.Pandoc({block}):walk({Div = function(div)
      captions.collect_subcaptions(div, subcaption_parents)
      if div.attributes["zufe-listing"] then
        listing_counts[chapter] = (listing_counts[chapter] or 0) + 1
        local number = chapter .. "." .. listing_counts[chapter]
        labels[div.identifier] = pandoc.MetaString(number)
        div.content[1].content[1].content = {pandoc.Str("代码 " .. number .. ": " .. div.attributes["zufe-listing"])}
        div.attributes["zufe-listing"] = nil
        return div
      end
    end})
    doc.blocks[index] = rewritten.blocks[1]
    if current_appendix then
      local function mark(element)
        if element.identifier and element.identifier ~= "" then targets[element.identifier] = current_appendix end
      end
      pandoc.Pandoc({block}):walk({Header = mark, Div = mark, Span = mark, Image = mark, Table = mark})
    end
  end
  local function replace_number(content, letter, is_section)
    for _, item in ipairs(content) do
      if item.t == "Str" then
        local tail = item.text:match("^%d+%.(%d[%d%.]*)$")
        if tail then item.text = letter .. (is_section and "." or "") .. tail; break end
      end
    end
  end
  doc = doc:walk({
    Header = function(header)
      local letter = header.attributes["zufe-appendix"]
      if not letter then
        if header.attributes.number and header.content[1] and header.content[1].t == "Str" then
          if header.level == 1 then
            header.content[1].text = header.content[1].text:gsub("%.$", "")
          end
          if header.content[2] then header.content[2] = pandoc.Str(" ") end
        end
        return header
      end
      if header.level == 1 then
        header.classes:insert("unnumbered")
        if header.attributes.number and header.content[1] and header.content[1].t == "Str"
          and header.content[1].text == header.attributes.number then
          header.content:remove(1)
          header.content:remove(1)
        end
      elseif header.attributes.number then replace_number(header.content, letter, true) end
      if header.level ~= 1 then header.attributes["zufe-appendix"] = nil end
      return header
    end,
    Link = function(link)
      local target = link.target:match("^#(.+)$")
      if target and link.classes:includes("zufe-latex-ref") then
        if not labels[target] then
          thesis.fail("unresolved LaTeX reference " .. target, "REFERENCE", "请核对引用名和对应的 LaTeX 标签。")
        end
        link.content = {pandoc.Str(stringify(labels[target]))}
        link.classes = {}
        return link
      end
      if target and targets[target] and link.classes:includes("quarto-xref") then
        replace_number(link.content, stringify(targets[target]), target:match("^sec%-") ~= nil)
        return link
      end
    end,
    Div = function(div)
      if div.identifier:match("^fig%-") or div.identifier:match("^tbl%-") then
        local letter = targets[div.identifier]
        -- Captions are the first paragraph in Quarto's native figure/table wrapper.
        for index, block in ipairs(div.content) do
          if block.t == "Para" then
            if letter then replace_number(block.content, letter, false) end
            -- Quarto emits ImageCaption even for tables, as an inline pPr.
            -- Replace that fragment with one native paragraph style: retaining
            -- it creates duplicate pPr nodes and applies figure spacing to tables.
            block.content = block.content:filter(function(item)
              return not (item.t == "RawInline" and item.format == "openxml" and item.text:match("<w:pPr>"))
            end)
            captions.decorate_paragraph(caption_targets, div.identifier, block.content, subcaption_parents[div.identifier])
            local style = div.identifier:match("^tbl%-") and "Table Caption" or "Image Caption"
            div.content[index] = pandoc.Div({block}, pandoc.Attr("", {}, {["custom-style"] = style}))
          end
        end
        return div
      end
    end,
    Table = function(tab)
      -- Quarto wraps captions and their float in a one-cell layout table.
      -- Unwrap it so long native Word tables can flow across pages normally.
      if #tab.colspecs == 1 and #tab.head.rows == 0 and #tab.bodies == 1 and #tab.bodies[1].body == 1 then
        local cells = tab.bodies[1].body[1].cells
        if #cells == 1 and #cells[1].contents == 1 then
          local div = cells[1].contents[1]
          if div.t == "Div" and (div.identifier:match("^fig%-") or div.identifier:match("^tbl%-")) then
            return div
          end
        end
      end
      size_text_table(tab, text_width / 20)
      tab.attributes["custom-style"] = "ThesisTableStyle"
      local function align_cells(row, is_header)
        for index, cell in ipairs(row.cells) do
          if is_header then cell.alignment = "AlignCenter"
          elseif cell.alignment == "AlignDefault" and tab.colspecs[index] and tab.colspecs[index][1] == "AlignDefault" then
            local value = stringify(cell.contents)
            cell.alignment = value:match("^%s*[+−%-]?[%d][%d,%.]*%%?%s*$") and "AlignRight" or "AlignLeft"
          end
        end
      end
      for _, row in ipairs(tab.head.rows) do align_cells(row, true) end
      for _, body in ipairs(tab.bodies) do
        for _, row in ipairs(body.head) do align_cells(row, true) end
        for _, row in ipairs(body.body) do align_cells(row, false) end
      end
      for _, row in ipairs(tab.foot.rows) do align_cells(row, false) end
      local table_text = "Thesis Table"
      tab = tab:walk({traverse = "topdown",
        Note = function() return nil, false end,
        Para = function(para) return pandoc.Div({para}, pandoc.Attr("", {}, {["custom-style"] = table_text})), false end,
        Plain = function(plain) return pandoc.Div({pandoc.Para(plain.content)}, pandoc.Attr("", {}, {["custom-style"] = table_text})), false end,
      })
      for _, row in ipairs(tab.head.rows) do
        for _, cell in ipairs(row.cells) do
          cell.contents = pandoc.Pandoc(cell.contents):walk({Div = function(div)
            if div.attributes["custom-style"] == "Thesis Table" then div.attributes["custom-style"] = "Thesis Table Header" end
            return div
          end}).blocks
        end
      end
      -- Word has no table space-after. A tiny separator with paragraph spacing
      -- lets the following heading's space-before collapse instead of stacking.
      return {tab, pandoc.RawBlock("openxml", '<w:p><w:pPr><w:pStyle w:val="ThesisTableAfter"/></w:pPr></w:p>')}
    end,
    Span = function(span)
      if targets[span.identifier] and span.identifier:match("^eq%-") then
        local letter = stringify(targets[span.identifier])
        return span:walk({Math = function(math)
          math.text = math.text:gsub("(\\qquad%()%d+%.(%d+)(%)%s*)$", "%1" .. letter .. "%2%3")
          return math
        end})
      end
    end,
    Para = function(para)
      if only_images(para.content) then
        return pandoc.Div({para}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Figure"}))
      end
      if #para.content ~= 1 then return nil end
      local span = para.content[1]
      if span.t == "Math" and span.mathtype == "DisplayMath" then
        return pandoc.Div({para}, pandoc.Attr("", {}, {["custom-style"] = equation_style}))
      end
      if span.t ~= "Span" or not span.identifier:match("^eq%-") then return nil end
      local math = span.content[1]
      if not math or math.t ~= "Math" then return nil end
      local expression, number = math.text:match("^(.-)\\qquad%(([^)]+)%)%s*$")
      if not expression then return nil end
      -- A display-math cell preserves large operators and limits in Word.
      -- Inline math followed by tabs shrinks the same formula in Word itself.
      local opening = '<w:tbl><w:tblPr><w:tblStyle w:val="TableNormal"/><w:tblW w:w="' .. text_width .. '" w:type="dxa"/>'
        .. '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/>'
        .. '<w:top w:w="0" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/></w:tblCellMar><w:tblCaption w:val="Thesis equation"/></w:tblPr>'
        .. '<w:tblGrid><w:gridCol w:w="720"/><w:gridCol w:w="' .. (text_width - 1440) .. '"/><w:gridCol w:w="720"/></w:tblGrid><w:tr><w:trPr><w:cantSplit/></w:trPr>'
        .. '<w:tc><w:tcPr><w:tcW w:w="720" w:type="dxa"/></w:tcPr><w:p/></w:tc>'
        .. '<w:tc><w:tcPr><w:tcW w:w="' .. (text_width - 1440) .. '" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
      -- Quarto also accepts user-defined lists of literal labels, which a
      -- Word sequence cannot reproduce. Preserve their chosen labels.
      local field = captions.number(caption_targets, span.identifier, number)
        or ('<w:r><w:t>' .. number:gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;") .. '</w:t></w:r>')
      local closing = '</w:tc><w:tc><w:tcPr><w:tcW w:w="720" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
        .. '<w:p><w:pPr><w:pStyle w:val="ThesisEquationNumber"/></w:pPr><w:r><w:t>(</w:t></w:r>' .. field .. '<w:r><w:t>)</w:t></w:r></w:p>'
        .. '</w:tc></w:tr></w:tbl>'
      return pandoc.Div({pandoc.RawBlock("openxml", opening),
        pandoc.Div({pandoc.Para({pandoc.Math("DisplayMath", expression)})}, pandoc.Attr("", {}, {["custom-style"] = equation_style})),
        pandoc.RawBlock("openxml", closing)}, pandoc.Attr(span.identifier))
    end,
    Plain = function(plain)
      if only_images(plain.content) then
        return pandoc.Div({pandoc.Para(plain.content)}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Figure"}))
      end
    end,
  })
  -- Resolve forward and backward references after every caption has its bookmark.
  doc = doc:walk({Link = function(link) return captions.reference(caption_targets, link) end})
  doc = populate_toc(doc:walk({Header = format_section_number}), identifiers)
  doc = doc:walk({Blocks = run_in_sections})
  doc = doc:walk({Header = function(header)
    captions.mark_chapter(header, caption_targets)
    header.attributes["zufe-appendix"] = nil
    local unnumbered = header.level == 1 and header.classes:includes("unnumbered")
    local style
    if header.classes:includes("unlisted") then
      style = unnumbered and "Thesis Unlisted Chapter" or ("Thesis Unlisted Heading " .. header.level)
    elseif unnumbered then
      style = "Thesis Unnumbered Chapter"
    end
    if style then
      return pandoc.Div({pandoc.Para(header.content)}, pandoc.Attr(header.identifier, {}, {["custom-style"] = style}))
    end
    return header
  end, CodeBlock = code.render})
  doc = doc:walk({traverse = "topdown", BlockQuote = function(quote)
    return style_quote(quote, 1), false
  end})
  doc = doc:walk({traverse = "topdown", Div = function(div)
    if div.attributes["custom-style"] then return nil, false end
  end, Note = function() return nil, false end, Para = math_prose, Plain = math_prose})
  -- A leftover raw fragment would disappear in the DOCX writer: never accept that silently.
  local function check_raw(item)
    if item.format ~= "openxml" then
      thesis.fail("unconverted " .. item.format .. " content: " .. item.text, "WORD-RAW",
        "请改用标准 Markdown，或为这种原生内容提供 Word 专用版本。")
    end
  end
  doc = doc:walk({RawBlock = check_raw, RawInline = check_raw})
  local review = dofile(pandoc.path.join({directory, "../shared/review.lua"}))
  local review_pages = dofile(pandoc.path.join({directory, "review.lua"}))
  review_pages(doc.meta, directory, review)
  doc.meta.zufe, doc.meta["zufe-thesis"] = nil, nil
  doc.meta["zufe-latex-labels"] = nil
  return doc
end
