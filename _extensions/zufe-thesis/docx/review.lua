-- SPDX-License-Identifier: AGPL-3.0-or-later
local path, system = pandoc.path, pandoc.system
local stringify = pandoc.utils.stringify
local columns = require("pandoc.layout").real_length

local function xml_text(text)
  return (text:gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;"))
end

-- SimSun uses two Latin columns per Chinese character. Keep ordinary values
-- at 12 pt and preserve whole Latin words when a long field needs two lines.
local function wrap(text, limit)
  local lines, line, width, break_at = {}, "", 0, nil
  for char in text:gmatch(utf8.charpattern) do
    local advance = columns(char)
    if width + advance > limit and width > 0 then
      break_at = break_at or #line
      lines[#lines + 1] = line:sub(1, break_at)
      line = line:sub(break_at + 1)
      width, break_at = columns(line), nil
      if width + advance > limit then
        lines[#lines + 1] = line
        line, width = "", 0
      end
    end
    line, width = line .. char, width + advance
    if advance == 2 or char == " " or char == "-" then break_at = #line end
  end
  lines[#lines + 1] = line
  return lines
end

local function fill_cell(cell, height, values)
  local key = cell:match("__ZUFE_([A-Z_]+)__")
  if not key then return cell end
  local text = stringify(assert(values[key], "unknown review form field: " .. key)):gsub("[ \t\r\n]+", " ")
  local width = tonumber(cell:match('<w:tcW w:w="(%d+)"')) - 100
  local lines, size, leading
  for half_points = 24, 1, -1 do
    size, leading = half_points, half_points * 12
    lines = wrap(text, math.max(2, math.floor(width / (size * 5))))
    if #lines * leading <= height - 35 then break end
  end
  for i, line in ipairs(lines) do lines[i] = xml_text(line) end
  local runs = table.concat(lines, '</w:t><w:br/><w:t xml:space="preserve">')
  cell = cell:gsub('w:line="%d+"', 'w:line="' .. leading .. '"')
    :gsub('<w:sz w:val="24"/>', '<w:sz w:val="' .. size .. '"/>')
  return (cell:gsub("__ZUFE_" .. key .. "__", function() return runs end))
end

return function(meta, directory, review)
  local zufe = meta["zufe-review-fields"]
  meta["zufe-review-fields"] = nil
  local mode, destination = review.resolve({zufe = zufe}, "docx")
  if mode == "none" then return end
  local kind = review.kind(zufe)
  local practice = kind == "practice-1" or kind == "practice-2"
  local values = {
    PRACTICE = zufe["report-style"], TITLE = zufe.title, DEPARTMENT = zufe.department, CLASS = zufe.class,
    STUDENT_ID = zufe["student-id"], AUTHOR = zufe.author, MAJOR = zufe.major,
  }
  local source = path.join({directory, "review", (practice and "practice" or kind) .. ".xml"})
  local fragment = system.read_file(source):gsub("__ZUFE_PRACTICE__", stringify(values.PRACTICE))
  fragment = fragment:gsub("<w:tr>.-</w:tr>", function(row)
    local height = tonumber(row:match('<w:trHeight w:val="(%d+)"'))
    return (row:gsub("<w:tc>.-</w:tc>", function(cell) return fill_cell(cell, height, values) end))
  end)
  local pages = pandoc.MetaBlocks({pandoc.RawBlock("openxml", fragment)})
  if mode == "append" then
    meta["zufe-review-pages"] = pages
    meta["zufe-review-section"] = true
  else
    local template = system.read_file(path.join({directory, "template.openxml"}))
    local doc = pandoc.Pandoc(pages, {["zufe-review-section"] = true})
    local bytes = pandoc.write(doc, "docx", {
      template = pandoc.template.compile(template),
      reference_doc = path.join({directory, "reference.docx"}),
    })
    review.publish(destination, bytes)
  end
end
