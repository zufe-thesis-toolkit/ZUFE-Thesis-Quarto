-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Word's caption and cross-reference dialogs use named SEQ fields and bookmarks.
local captions = {}
local sequence = {fig = "图", tbl = "表", eq = "式"}
local chapter_style = "Thesis Chapter Number"

local function field(instruction, result)
  return '<w:fldSimple w:instr=" ' .. instruction .. ' " w:dirty="true"><w:r><w:t>'
    .. result .. '</w:t></w:r></w:fldSimple>'
end

local function bookmark(targets, identifier, xml, number, parent)
  -- User-facing identifiers may contain hyphens, Unicode, or over 40 characters.
  -- Word needs its own valid bookmark around just the number for a REF field.
  local name = "_Zufe" .. pandoc.utils.sha1(identifier):sub(1,32)
  targets[identifier] = {name = name, number = number, parent = parent}
  targets.count = targets.count + 1
  local id = tostring(800000 + targets.count)
  return '<w:bookmarkStart w:id="' .. id .. '" w:name="' .. name .. '"/>'
    .. xml .. '<w:bookmarkEnd w:id="' .. id .. '"/>'
end

function captions.number(targets, identifier, number)
  local kind = sequence[identifier:match("^(%a+)%-")]
  local chapter, counter = number:match("^(%d+)%.(%d+)$")
  local separator = "."
  if not counter then
    chapter, counter = number:match("^([A-Z]+)(%d+)$")
    separator = ""
  end
  if not counter then counter = number:match("^(%d+)$") end
  if not kind or not counter then return nil end
  local xml = ""
  if chapter then
    targets.chapter_scoped[kind] = true
    if chapter == "0" then xml = '<w:r><w:t>0</w:t></w:r>'
    else xml = field('STYLEREF &quot;' .. chapter_style .. '&quot;', chapter) end
    if separator ~= "" then xml = xml .. '<w:r><w:t>.</w:t></w:r>' end
  end
  xml = xml .. field("SEQ " .. kind .. (chapter and " \\s 1" or ""), counter)
  return bookmark(targets, identifier, xml, number)
end

function captions.collect_subcaptions(div, parents)
  local parent = div.attributes["ref-parent"]
  if not parent then return end
  div:walk({Div = function(child)
    if child.identifier:match("^fig%-") or child.identifier:match("^tbl%-") then
      parents[child.identifier] = parent
    end
  end})
end

function captions.decorate_paragraph(targets, identifier, content, parent)
  if parent and #content >= 3 and content[1].t == "Str" and content[1].text == "("
    and content[2].t == "Str" and content[2].text:match("^[a-z]+$")
    and content[3].t == "Str" and content[3].text == ")" then
    local counter = content[2].text
    -- Subcaptions count within a single panel and do not enter the list of figures.
    local instruction = "SEQ ZufePart" .. pandoc.utils.sha1(parent):sub(1,20) .. " \\* alphabetic"
    local xml = bookmark(targets, identifier, field(instruction, counter), counter, parent)
    content[2] = pandoc.RawInline("openxml", xml)
    return
  end
  -- Quarto emits the generated label, NBSP and number as separate inline
  -- tokens. Replace only that number; the caption itself may contain any markup.
  for i, inline in ipairs(content) do
    if inline.t == "Str" and inline.text == utf8.char(160) and content[i+1] and content[i+1].t == "Str" then
      local xml = captions.number(targets, identifier, content[i+1].text)
      if xml then content[i+1] = pandoc.RawInline("openxml", xml) end
      return
    end
  end
end

local function reference_field(target)
  return pandoc.RawInline("openxml", field("REF " .. target.name .. " \\h", target.number))
end

function captions.reference(targets, link)
  if not link.classes:includes("quarto-xref") then return nil end
  local identifier = link.target:match("^#(.+)$")
  local target = targets[identifier]
  if not target then return nil end
  local content = link.content
  local i = #content
  if target.parent then
    if i < 5 or content[i-1].t ~= "Str" or content[i-1].text ~= target.number then return nil end
    local parent = targets[target.parent]
    if not parent then return nil end
    content[i-1] = reference_field(target)
    target, i = parent, i-4
  end
  if content[i].t ~= "Str" or content[i].text ~= target.number then return nil end
  content[i] = reference_field(target)
  if i == 3 and content[1].t == "Str" and content[1].text == sequence[identifier:match("^(%a+)%-")]
    and content[2].t == "Str" and content[2].text == utf8.char(160) then
    content:remove(2)
  end
  -- REF's hyperlink switch navigates directly to the numbered object.
  return content
end

function captions.mark_chapter(header, targets)
  if header.level ~= 1 then return end
  local appendix = header.attributes["zufe-appendix"]
  local number = appendix or header.attributes.number
  if not number then return end
  local mark = pandoc.Span({pandoc.Str(number)}, pandoc.Attr("", {}, {["custom-style"] = chapter_style}))
  for i, part in ipairs(header.content) do
    if part.t == "Str" and appendix and part.text:sub(1,#("附录"..number)) == "附录"..number then
      local suffix = part.text:sub(#("附录"..number)+1)
      header.content[i] = pandoc.Str("附录")
      header.content:insert(i+1, mark)
      if suffix ~= "" then header.content:insert(i+2, pandoc.Str(suffix)) end
      break
    elseif part.t == "Str" and not appendix and part.text == number then
      header.content[i] = mark
      break
    end
  end
  -- Word's SEQ switch resets at the built-in Heading 1. These headings use
  -- custom paragraph styles, so reset the same sequences without printing 0.
  if appendix or (not header.classes:includes("unnumbered") and header.classes:includes("unlisted")) then
    for _, label in ipairs({"图", "表", "式"}) do
      if targets.chapter_scoped[label] then
        header.content:insert(pandoc.RawInline("openxml", field("SEQ " .. label .. " \\r 0 \\h", "")))
      end
    end
  end
end

return captions
