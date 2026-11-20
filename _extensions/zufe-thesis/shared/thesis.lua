-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Shared metadata validation and section arrangement for PDF and DOCX.
local stringify = pandoc.utils.stringify
local text_fields = {"title-en", "abstract-title", "subtitle", "subtitle-en", "department", "major", "student-id", "supervisor", "class"}
local allowed_options = {}
for _, key in ipairs(text_fields) do allowed_options[key] = true end
for _, key in ipairs({"degree", "report-style", "review-form", "anonymous", "provenance", "date-cn", "date-en", "keywords-cn", "keywords-en", "defense-committee", "docx-toc"}) do
  allowed_options[key] = true
end

local function fail(message)
  -- Quarto replaces Lua's global error() with a non-fatal logger.
  -- assert is the standard Lua exception path and stops Pandoc before TeX runs.
  assert(false, "ZUFE Thesis: " .. message)
end

local function boolean(options, key, fallback)
  local value = options[key]
  if value == nil then return fallback end
  if type(value) ~= "boolean" then
    fail("zufe-thesis." .. key .. " must be true or false")
  end
  return value
end

local function keywords(value, separator)
  if value == nil then return pandoc.MetaInlines({}) end
  if pandoc.utils.type(value) ~= "List" then return value end
  local result = pandoc.Inlines({})
  for i, item in ipairs(value) do
    if i > 1 then result:insert(pandoc.Str(separator)) end
    if pandoc.utils.type(item) == "Inlines" then result:extend(item)
    else result:insert(pandoc.Str(stringify(item))) end
  end
  return pandoc.MetaInlines(result)
end

local function author_name(meta)
  local author = meta.author
  if author == nil and meta.authors then author = meta.authors end
  if author == nil then return pandoc.MetaInlines({}) end
  local kind = pandoc.utils.type(author)
  if kind == "List" then
    if #author > 1 then fail("a thesis must have a single author") end
    author = author[1]
  end
  if author == nil then return pandoc.MetaInlines({}) end
  if pandoc.utils.type(author) == "table" or pandoc.utils.type(author) == "MetaMap" then
    author = author.name or author.literal
    if type(author) == "table" and author.literal then author = author.literal end
  end
  return author or pandoc.MetaInlines({})
end

local function optional_text(value)
  if value and stringify(value):gsub(utf8.char(160), " "):gsub("　", " "):find("%S") then
    return value
  end
end

local function defense_committee(value)
  if pandoc.utils.type(value) ~= "List" then
    fail("zufe-thesis.defense-committee must be a list of names")
  end
  local names = pandoc.List()
  for _, name in ipairs(value) do
    if pandoc.utils.type(name) ~= "Inlines" or not optional_text(name) then
      fail("each zufe-thesis.defense-committee entry must be a nonempty name")
    end
    names:insert(name)
  end
  return names
end

local merged_format
local function execution_format()
  if not merged_format then
    local info = os.getenv("QUARTO_EXECUTE_INFO")
    merged_format = info and pandoc.json.decode(pandoc.system.read_file(info)).format or {}
  end
  return merged_format
end

local month_names = {"January", "February", "March", "April", "May", "June",
                     "July", "August", "September", "October", "November", "December"}

local function completion_dates(meta, options)
  local chinese, english = optional_text(options["date-cn"]), optional_text(options["date-en"])
  local date = optional_text(meta.date)
  if not date then return chinese, english end
  local text = stringify(date)
  if text == "Invalid Date" then
    if chinese then return chinese, english end
    fail("date must be a Quarto date (for example 2026-10-01); use zufe-thesis.date-cn for literal Chinese wording")
  end
  -- A display format such as "YYYY" may omit the month entirely.
  local metadata = execution_format().metadata or {}
  local raw, display_format = metadata.date, meta["date-format"]
  if type(raw) == "table" then
    display_format = raw.format or display_format
    raw = raw.value
  end
  local iso = raw and pandoc.utils.normalize_date(tostring(raw)) or pandoc.utils.normalize_date(text)
  local year, month
  if iso then year, month = iso:match("^(%d%d%d%d)%-(%d%d)") end
  if not year then year, month = text:match("^(%d%d%d%d)年(%d%d?)月") end
  month = tonumber(month)
  if month_names[month] then
    if not display_format then chinese = chinese or (year .. "年" .. month .. "月") end
    english = english or (month_names[month] .. " " .. year)
  end
  return chinese or date, english
end

local function configure(meta)
  if not meta.title or stringify(meta.title):match("^%s*$") then
    fail("title is required")
  end
  local options = meta["zufe-thesis"] or {}
  if type(options) ~= "table" or (pandoc.utils.type(options) ~= "table" and pandoc.utils.type(options) ~= "MetaMap") then
    fail("zufe-thesis must be a YAML mapping")
  end
  for key in pairs(options) do
    if not allowed_options[key] then fail("unknown zufe-thesis option: " .. key) end
  end
  for _, key in ipairs({"mainfont", "sansfont", "monofont", "CJKmainfont", "CJKsansfont", "CJKmonofont", "fontfamily"}) do
    if meta[key] then fail(key .. " conflicts with the template's fixed fonts") end
  end
  local degree = stringify(options.degree or "bachelor")
  if degree ~= "bachelor" and degree ~= "master" and degree ~= "doctor" then
    fail("zufe-thesis.degree must be bachelor, master, or doctor")
  end
  local report = stringify(options["report-style"] or "0")
  if report ~= "0" and report ~= "1" and report ~= "2" then
    fail("zufe-thesis.report-style must be 0, 1, or 2")
  end
  local review = options["review-form"]
  if review == nil then review = "append"
  elseif pandoc.utils.type(review) == "Inlines" then review = stringify(review) end
  if review ~= "append" and review ~= "separate" and review ~= "none" then
    fail("zufe-thesis.review-form must be append, separate, or none")
  end
  local anonymous = boolean(options, "anonymous", false)
  local provenance = boolean(options, "provenance", true)
  -- Keep ctex class options, but prevent a second degree/anonymity source.
  if meta.classoption then
    local classoptions = meta.classoption
    if pandoc.utils.type(classoptions) ~= "List" then classoptions = {classoptions} end
    for _, option in ipairs(classoptions) do
      for name in stringify(option):gmatch("[^,]+") do
        name = name:match("^%s*(.-)%s*$")
        if name:match("^fontset%s*=") then fail("classoption fontset conflicts with the template's fixed fonts") end
        if name == "bachelor" or name == "master" or name == "doctor" or name == "anony" or name == "noprovenance" then
          fail("set degree, anonymous and provenance through zufe-thesis, not classoption")
        end
      end
    end
  end
  local result = pandoc.MetaMap({
    degree = pandoc.MetaString(degree),
    ["report-style"] = pandoc.MetaString(report),
    ["review-form"] = pandoc.MetaString(review),
    anonymous = anonymous,
    provenance = provenance,
    ["docx-toc"] = boolean(options, "docx-toc", true),
    author = author_name(meta),
    appendices = pandoc.MetaList({}),
  })
  for _, field in ipairs(text_fields) do
    result[field] = options[field] or pandoc.MetaInlines({})
  end
  result.date, result["date-en"] = completion_dates(meta, options)
  if degree == "doctor" and not anonymous and options["defense-committee"] then
    result["defense-committee"] = defense_committee(options["defense-committee"])
  end
  result.subtitle = optional_text(options.subtitle)
  result["subtitle-en"] = result.subtitle and optional_text(options["subtitle-en"])
  result["keywords-cn"] = keywords(options["keywords-cn"], "；")
  result["keywords-en"] = keywords(options["keywords-en"], "; ")
  if degree ~= "bachelor" and pandoc.utils.type(result["keywords-en"]) == "Inlines" then
    result["keywords-en"] = result["keywords-en"]:walk({Str = function(word)
      word.text = pandoc.text.lower(word.text)
      return word
    end})
  end
  meta.zufe = result
  return meta
end

local function arrange(doc)
  local meta = doc.meta
  local seen = {}
  doc = doc:walk({Div = function(div)
    local kind
    for _, name in ipairs({"abstract-cn", "abstract-en", "thesis-conclusion", "thesis-appendix", "acknowledgements"}) do
      if div.classes:includes(name) then kind = name; break end
    end
    if not kind then return nil end
    if kind ~= "thesis-appendix" and seen[kind] then
      fail("only one ." .. kind .. " block is allowed")
    end
    seen[kind] = true
    local blocks = pandoc.MetaBlocks(div.content)
    if kind == "thesis-appendix" then
      -- 旧示例把“附录 A”写进 title；编号现在由 class 按输出顺序生成。
      local title = div.attributes.title or ""
      title = title:gsub("^附录%s*[A-Z]%s+", "")
                   :gsub("^附录%s*[A-Z]$", "")
                   :gsub("^附录%s*", "")
      meta.zufe.appendices:insert(pandoc.MetaMap({
        title = pandoc.MetaString(title), content = blocks,
      }))
    elseif kind == "thesis-conclusion" then
      meta.zufe.conclusion = blocks
      local title = div.attributes.title or ("结" .. string.rep(utf8.char(160), 4) .. "论")
      meta.zufe["conclusion-title"] = pandoc.MetaString(title)
    elseif kind == "acknowledgements" then
      meta.zufe.acknowledgements = blocks
      -- 默认标题保留原示例“致~~~~谢”的四个不换行空格；自定义标题按原文输出。
      local title = div.attributes.title or ("致" .. string.rep(utf8.char(160), 4) .. "谢")
      meta.zufe["acknowledgements-title"] = pandoc.MetaString(title)
    else
      meta.zufe[kind] = blocks
      meta.zufe["has-abstract"] = true
    end
    return {}
  end})
  doc.meta = meta
  return doc
end

return {configure = configure, arrange = arrange, fail = fail, execution_format = execution_format}
