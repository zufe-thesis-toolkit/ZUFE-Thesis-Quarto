-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Use Pandoc's syntax tokenizer, retaining editable runs, line numbers and frames.
local M = {}

function M.render(block, list_start)
  local source = block:clone()
  source.identifier = ""
  local archive = pandoc.zip.Archive(pandoc.write(pandoc.Pandoc({source}), "docx"))
  local document
  for _, entry in ipairs(archive.entries) do
    if entry.path == "word/document.xml" then document = entry:contents(); break end
  end
  local runs = assert(document and document:match('<w:p><w:pPr>.-</w:pPr>(.-)</w:p>'),
    "ZUFE Thesis DOCX: cannot serialize code as editable Word runs")
  local colors = {KeywordTok = "0000FF", DataTypeTok = "0000FF", ImportTok = "0000FF",
    BuiltInTok = "007F7F", StringTok = "EC008B", CharTok = "EC008B", CommentTok = "FF0000"}
  runs = runs:gsub('<w:rStyle w:val="([%w]+)"%s*/>', function(token)
    return '<w:rFonts w:ascii="Latin Modern Mono 9 Regular" w:hAnsi="Latin Modern Mono 9 Regular" w:eastAsia="FangSong"/>'
      .. '<w:color w:val="' .. (colors[token] or "000000") .. '"/><w:sz w:val="18"/>'
  end)
  -- Word attaches the list marker to the first paragraph, never to a raw
  -- table. Keep the highlighted runs and line breaks in that paragraph.
  if list_start then
    return pandoc.Div({pandoc.Para({pandoc.RawInline("openxml", runs)})},
      pandoc.Attr(block.identifier, {}, {["custom-style"] = "Thesis Code Line"}))
  end
  local lines = {}
  for line in (runs:gsub('<w:r><w:br%s*/></w:r>', '\1') .. '\1'):gmatch('(.-)\1') do lines[#lines + 1] = line end
  local rows = {}
  local start = tonumber(block.attributes.startFrom or "1") or 1
  for index, code in ipairs(lines) do
    local borders = '<w:left w:val="single" w:sz="4"/><w:right w:val="single" w:sz="4"/>'
    if index == 1 then borders = borders .. '<w:top w:val="single" w:sz="4"/>' end
    if index == #lines then borders = borders .. '<w:bottom w:val="single" w:sz="4"/>' end
    local number = '<w:r><w:rPr><w:rFonts w:ascii="Latin Modern Mono 9 Regular" w:hAnsi="Latin Modern Mono 9 Regular"/><w:sz w:val="18"/></w:rPr><w:t>' .. (start + index - 1) .. '</w:t></w:r>'
    local properties = '<w:pPr><w:pStyle w:val="ThesisCodeLine"/><w:spacing w:before="0" w:after="0" w:line="334" w:lineRule="exact"/><w:ind w:left="0" w:firstLine="0"/></w:pPr>'
    rows[#rows + 1] = '<w:tr><w:tc><w:tcPr><w:tcW w:w="240" w:type="dxa"/></w:tcPr><w:p>' .. properties .. number .. '</w:p></w:tc>'
      .. '<w:tc><w:tcPr><w:tcW w:w="9180" w:type="dxa"/><w:tcBorders>' .. borders .. '</w:tcBorders>'
      .. '<w:tcMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tcMar></w:tcPr><w:p>' .. properties .. code .. '</w:p></w:tc></w:tr>'
  end
  local table_xml = '<w:tbl><w:tblPr><w:tblW w:w="9420" w:type="dxa"/>'
    .. '<w:tblInd w:w="-300" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
    .. '<w:bottom w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar><w:tblCaption w:val="Thesis code"/></w:tblPr>'
    .. '<w:tblGrid><w:gridCol w:w="240"/><w:gridCol w:w="9180"/></w:tblGrid>' .. table.concat(rows) .. '</w:tbl>'
  local before = block.attributes["zufe-listing-caption"] and "" or '<w:p><w:pPr><w:pStyle w:val="ThesisCodeBefore"/></w:pPr></w:p>'
  local after = '<w:p><w:pPr><w:pStyle w:val="ThesisCodeAfter"/></w:pPr></w:p>'
  return pandoc.Div({pandoc.RawBlock("openxml", before .. table_xml .. after)}, pandoc.Attr(block.identifier))
end

return M
