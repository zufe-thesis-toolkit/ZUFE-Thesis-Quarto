-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Finish native Word layout, object numbering, and the editable contents field.
local stringify = pandoc.utils.stringify
local code = dofile(pandoc.path.join({pandoc.path.directory(PANDOC_SCRIPT_FILE), "code.lua"}))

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

local function populate_toc(doc)
  local headers = {}
  local function record(content, level, label)
    local target = "zufe-toc-" .. (#headers + 1)
    local id = tostring(900000 + #headers)
    local title = pandoc.Span(label or content):walk({
      Note = function() return {} end, Link = function(link) return link.content end,
    }).content
    headers[#headers + 1] = {target = target, level = level, title = title}
    content:insert(1, pandoc.RawInline("openxml", '<w:bookmarkStart w:id="' .. id .. '" w:name="' .. target .. '"/>'))
    content:insert(pandoc.RawInline("openxml", '<w:bookmarkEnd w:id="' .. id .. '"/>'))
    -- Use the same explicit entries for the cached TOC and Word's regeneration;
    -- heading styles/outline levels would bring .unlisted headings back.
    local escaped = stringify(title):gsub('"', '\\"'):gsub('“', '\\“'):gsub('”', '\\”')
      :gsub('&', '&amp;'):gsub('<', '&lt;'):gsub('>', '&gt;')
    -- TC has no visible result; hiding its runs makes Word skip the entry.
    local run = '<w:r>'
    content:insert(pandoc.RawInline("openxml", run .. '<w:fldChar w:fldCharType="begin"/></w:r>'
      .. run .. '<w:instrText xml:space="preserve"> TC "' .. escaped .. '" \\f Z \\l ' .. level .. ' </w:instrText></w:r>'
      .. run .. '<w:fldChar w:fldCharType="end"/></w:r>'))
  end
  doc = doc:walk({
    Header = function(header)
      if not header.classes:includes("unlisted") then record(header.content, header.level) end
      return header
    end,
    Div = function(div)
      local title = div.attributes["toc-title"]
      if not title then return nil end
      record(div.content[1].content, 1, pandoc.Inlines({pandoc.Str(title)}))
      return div
    end,
  })
  return doc:walk({Div = function(div)
    if div.identifier ~= "zufe-word-toc" then return nil end
    local depth = tonumber(div.attributes["toc-depth"])
    local entries = pandoc.Blocks({})
    for _, header in ipairs(headers) do
      if header.level <= depth then
        local link = pandoc.Link(header.title, "#" .. header.target)
        local content = {pandoc.Span({link}, pandoc.Attr("", {}, {["custom-style"] = "Thesis TOC Link"}))}
        content[#content + 1] = pandoc.RawInline("openxml", '<w:r><w:ptab w:alignment="right" w:relativeTo="margin" w:leader="dot"/></w:r><w:fldSimple w:instr=" PAGEREF ' .. header.target .. ' \\h "><w:r><w:t> </w:t></w:r></w:fldSimple>')
        entries:insert(pandoc.Div({pandoc.Para(content)}, pandoc.Attr("", {}, {["custom-style"] = "toc " .. header.level})))
      end
    end
    if #entries == 0 then entries:insert(pandoc.Div({pandoc.Para("更新目录以显示章节及页码。")})) end
    -- Cache real links immediately. Word calculates page numbers when updating
    -- the enclosing native TOC field; do not invent page numbers without layout.
    entries[1].content[1].content:insert(1, pandoc.RawInline("openxml",
      '<w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r><w:r><w:instrText xml:space="preserve"> TOC \\f Z \\l "1-'
      .. depth .. '" \\h \\z </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'))
    entries[#entries].content[1].content:insert(pandoc.RawInline("openxml", '<w:r><w:fldChar w:fldCharType="end"/></w:r>'))
    return entries
  end})
end

local function use_bachelor_footnotes()
  local ref = PANDOC_WRITER_OPTIONS.reference_doc
  local path, cwd = pandoc.path, pandoc.system.get_working_directory()
  local bundled = path.join({path.directory(PANDOC_SCRIPT_FILE), "reference.docx"})
  if not ref or path.make_relative(ref, cwd, true) ~= path.make_relative(bundled, cwd, true) then return end
  -- Supply the built-in Footnote Text style to Pandoc's DOCX writer in memory.
  -- An author-provided reference remains the authority for its own styles.
  local mime, bytes = pandoc.mediabag.fetch(ref)
  local zip = require("pandoc.zip")
  local entries = zip.Archive(bytes).entries
  local styles, bachelor
  for i, part in ipairs(entries) do
    if part.path == "word/styles.xml" then styles = i end
    if part.path == "zufe/bachelor-styles.xml" then bachelor = i end
  end
  if not bachelor then return end  -- The bundled reference may have been replaced in place.
  entries[styles] = zip.Entry("word/styles.xml", entries[bachelor]:contents())
  table.remove(entries, bachelor)
  pandoc.mediabag.insert(ref, mime, zip.Archive(entries):bytestring())
end

function Pandoc(doc)
  local graduate = doc.meta["zufe-graduate-body"] == true
  if not graduate then use_bachelor_footnotes() end
  local text_width = graduate and 8504 or 9072  -- twips inside the official page margins
  local equation_style = graduate and "Graduate Equation" or "Thesis Equation"
  local function chapter_float_number(content)
    for _, item in ipairs(content) do
      if item.t == "Str" and item.text:match("^%d+%.%d+$") then
        item.text = item.text:gsub("%.", "-", 1)
        return
      end
    end
  end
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
      else replace_number(header.content, letter, true) end
      header.attributes["zufe-appendix"] = nil
      return header
    end,
    Link = function(link)
      local target = link.target:match("^#(.+)$")
      if target and link.classes:includes("zufe-latex-ref") then
        assert(labels[target], "ZUFE Thesis DOCX: unresolved LaTeX reference " .. target)
        link.content = {pandoc.Str(stringify(labels[target]))}
        link.classes = {}
        return link
      end
      if graduate and target and not targets[target] and (target:match("^fig%-") or target:match("^tbl%-"))
        and link.classes:includes("quarto-xref") then
        chapter_float_number(link.content)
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
            if letter then replace_number(block.content, letter, false)
            elseif graduate then chapter_float_number(block.content) end
            -- Quarto emits ImageCaption even for tables, as an inline pPr.
            -- Replace that fragment with one native paragraph style: retaining
            -- it creates duplicate pPr nodes and applies figure spacing to tables.
            block.content = block.content:filter(function(item)
              return not (item.t == "RawInline" and item.format == "openxml" and item.text:match("<w:pPr>"))
            end)
            local style = div.identifier:match("^tbl%-") and "Table Caption" or "Image Caption"
            if graduate then style = "Graduate " .. style end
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
      tab.attributes["custom-style"] = graduate and "GraduateTableStyle" or "ThesisTableStyle"
      local function align_cells(row, is_header)
        for index, cell in ipairs(row.cells) do
          if graduate or is_header then cell.alignment = "AlignCenter"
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
      local table_text = graduate and "Graduate Table Text" or "Thesis Table"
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
      local has_image = false
      pandoc.Pandoc({para}):walk({Image = function(image)
        if image.src ~= "zufe-school-logo.png" and not image.src:match("^zufe%-cover%-") then has_image = true end
      end})
      if has_image then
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
      local closing = '</w:tc><w:tc><w:tcPr><w:tcW w:w="720" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
        .. '<w:p><w:pPr><w:pStyle w:val="' .. (graduate and "GraduateEquationNumber" or "ThesisEquationNumber") .. '"/></w:pPr><w:r><w:t>(' .. number .. ')</w:t></w:r></w:p>'
        .. '</w:tc></w:tr></w:tbl>'
      return pandoc.Div({pandoc.RawBlock("openxml", opening),
        pandoc.Div({pandoc.Para({pandoc.Math("DisplayMath", expression)})}, pandoc.Attr("", {}, {["custom-style"] = equation_style})),
        pandoc.RawBlock("openxml", closing)}, pandoc.Attr(span.identifier))
    end,
    Plain = function(plain)
      for _, item in ipairs(plain.content) do
        if item.t == "Image" then
          return pandoc.Div({pandoc.Para(plain.content)}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Figure"}))
        end
      end
    end,
  })
  if graduate then
    -- Restrict prose spacing to body paragraphs. Table cells, captions and
    -- display equations already have independent Word styles and must keep them.
    doc = doc:walk({traverse = "topdown",
      Table = function() return nil, false end,
      Div = function(div)
        if div.attributes["custom-style"] then return nil, false end
      end,
      Note = function() return nil, false end,
      Para = function(para)
        for _, item in ipairs(para.content) do
          if item.t == "Math" and item.mathtype == "InlineMath" then
            return pandoc.Div({para}, pandoc.Attr("", {}, {["custom-style"] = "Graduate Inline Math"})), false
          end
        end
      end,
    })
  end
  doc = populate_toc(doc)
  doc = doc:walk({Header = function(header)
    if graduate then
      local style = header.identifier:match("^zufe%-appendix%-") and header.level == 1 and "Graduate Appendix Heading"
        or "Graduate Heading " .. header.level
      return pandoc.Div({pandoc.Para(header.content)}, pandoc.Attr(header.identifier, {}, {
        ["custom-style"] = style
      }))
    end
    if header.level == 1 and header.classes:includes("unnumbered") then
      return pandoc.Div({pandoc.Para(header.content)}, pandoc.Attr(header.identifier, {}, {["custom-style"] = "Thesis Unnumbered Chapter"}))
    end
  end, CodeBlock = code.render})
  -- A leftover raw fragment would disappear in the DOCX writer: never accept that silently.
  local function check_raw(item)
    assert(item.format == "openxml", "ZUFE Thesis DOCX: unconverted " .. item.format .. " content: " .. item.text:sub(1, 160))
  end
  doc = doc:walk({RawBlock = check_raw, RawInline = check_raw})
  doc.meta.zufe, doc.meta["zufe-thesis"] = nil, nil
  doc.meta["zufe-latex-labels"], doc.meta["zufe-graduate-body"] = nil, nil
  return doc
end
