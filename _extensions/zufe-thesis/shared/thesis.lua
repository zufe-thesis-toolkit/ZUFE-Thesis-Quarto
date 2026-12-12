-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Shared metadata validation and section arrangement for PDF and DOCX.
local stringify = pandoc.utils.stringify
local text_fields = {"title-en", "abstract-title", "subtitle", "subtitle-en", "department", "major", "student-id", "supervisor", "class"}
local allowed_options = {}
for _, key in ipairs(text_fields) do allowed_options[key] = true end
for _, key in ipairs({"degree", "report-style", "review-form", "anonymous", "provenance", "date-cn", "date-en", "keywords-cn", "keywords-en", "docx-toc"}) do
  allowed_options[key] = true
end

local function clean(value)
  return (tostring(value):gsub("[\000-\031\127]", " "))
end

-- Report the entry path, never a guessed line in an include.
local function diagnostic(code)
  local input = quarto.doc.input_file
  if quarto.project.directory then input = pandoc.path.make_relative(input, quarto.project.directory) end
  local format = FORMAT == "latex" and "PDF" or "DOCX"
  return "[ZUFE-" .. code .. "] " .. format .. " | " .. clean(input)
end

local function fail(message, code, repair)
  if not (quarto and quarto.doc and quarto.doc.input_file) then
    assert(false, "ZUFE Thesis: " .. message) -- direct Pandoc / unit tests
  end
  io.stderr:write(diagnostic(code or "META") ..
    "\n  问题  " .. clean(message) .. "\n  修复  " .. clean(repair) .. "\n")
  io.stderr:flush()
  -- Quarto's error() logs and continues. Stop the Pandoc process just as
  -- Quarto's own filters do, without dumping a Lua stack for a user error.
  os.exit(1)
end

-- Check visible body blocks after Quarto resolves conditional content, before
-- PDF moves appendices to metadata or Word creates run-in paragraphs.
local function warn_deep_headings(doc)
  local count, first = 0, nil
  doc.blocks:walk({Header = function(header)
    if header.level > 3 then
      count = count + 1
      first = first or header
    end
  end})
  if not first then return end
  local title = clean(stringify(first.content))
  local cut = utf8.offset(title, 41)
  if cut and cut <= #title then title = title:sub(1, cut - 1) .. "…" end
  if title == "" then title = "无标题文字" end
  io.stderr:write(diagnostic("HEADING-DEPTH") ..
    "\n  提醒  发现 " .. count .. " 处四级及以上标题，首处为 " .. first.level .. " 级「" .. title .. "」。" ..
    "\n  模板对深层标题的支持有限，将继续渲染。请核对标题排版、目录和引用编号。\n")
end

local function boolean(options, key, fallback)
  local value = options[key]
  if value == nil then return fallback end
  if type(value) ~= "boolean" then
    fail("zufe-thesis." .. key .. " must be true or false", "META",
      "将此项改成不带引号的 true 或 false。")
  end
  return value
end

local function optional_text(value, field)
  if value == nil then return nil end
  local kind = pandoc.utils.type(value)
  if kind ~= "Inlines" and kind ~= "Blocks" and kind ~= "string" then
    fail(field .. " must be text", "META",
      "请填写文本，删除不用的可选字段。列表和布尔值不能代替文本。")
  end
  -- 从网页粘贴的零宽空格、BOM 和全角空格不能单独构成标题。保留非空原文及其格式。
  for _, code in utf8.codes(stringify(value)) do
    if code > 32 and code ~= 0xa0 and code ~= 0x3000 and code ~= 0xfeff
      and code ~= 0x202f and code ~= 0x2060 and (code < 0x2000 or code > 0x200f) then
      return value
    end
  end
end

local function keywords(options, key, separator)
  local value, field = options[key], "zufe-thesis." .. key
  if pandoc.utils.type(value) ~= "List" then
    return optional_text(value, field) or pandoc.MetaInlines({})
  end
  local result = pandoc.Inlines({})
  for i, item in ipairs(value) do
    if optional_text(item, field .. "[" .. i .. "]") then
      if #result > 0 then result:insert(pandoc.Str(separator)) end
      if pandoc.utils.type(item) == "Inlines" then result:extend(item)
      else result:insert(pandoc.Str(stringify(item))) end
    end
  end
  return pandoc.MetaInlines(result)
end

local function author_name(meta)
  local author = meta.author
  if author == nil then author = meta.authors end
  if author == nil then return pandoc.MetaInlines({}) end
  local kind = pandoc.utils.type(author)
  if kind == "List" then
    if #author > 1 then fail("a thesis must have a single author", "AUTHOR",
      "请在 author 或 authors 中只保留一位论文作者。") end
    author = author[1]
  end
  if author == nil then return pandoc.MetaInlines({}) end
  if pandoc.utils.type(author) == "table" or pandoc.utils.type(author) == "MetaMap" then
    author = author.name or author.literal
    if type(author) == "table" and author.literal then author = author.literal end
    if author == nil then fail("author must include a name", "AUTHOR",
      "请填写 author 姓名或作者对象中的 name。") end
  end
  return optional_text(author, "author") or pandoc.MetaInlines({})
end

local function option(options, key, fallback)
  local value = options[key]
  if value == nil then return fallback end
  if pandoc.utils.type(value) == "Inlines" then return stringify(value) end
  return value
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
  local chinese = optional_text(options["date-cn"], "zufe-thesis.date-cn")
  local english = optional_text(options["date-en"], "zufe-thesis.date-en")
  local date = optional_text(meta.date, "date")
  if not date then return chinese, english end
  local text = stringify(date)
  if text == "Invalid Date" then
    if chinese then return chinese, english end
    fail("date must be a Quarto date (for example 2026-10-01); use zufe-thesis.date-cn for literal Chinese wording", "DATE",
      "请用真实日期，例如 date: \"2026-10-01\"。需要自定义中文日期时使用 date-cn。")
  end
  -- A display format such as "YYYY" may omit the month entirely.
  local metadata = execution_format().metadata or {}
  local raw, display_format = metadata.date, meta["date-format"]
  if type(raw) == "table" then
    display_format = raw.format or display_format
    raw = raw.value
  end
  -- Quarto 会将 2025-02-29 等无效日期自动滚入三月。先核对原始年月日，再读取显示值。
  local source = tostring(raw or text)
  local y, m, d = source:match("^%s*(%d%d%d%d)[-/.](%d%d?)[-/.](%d%d?)%s*$")
  if y then source = string.format("%s-%02d-%02d", y, m, d) end
  local iso = pandoc.utils.normalize_date(source)
  if y and not iso then fail("date is not a valid calendar date: " .. source, "DATE",
    "请核对日期的月份和天数。闰年二月最多 29 天，平年最多 28 天。") end
  iso = iso or pandoc.utils.normalize_date(text)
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

-- A misplaced anonymous flag silently creates a named manuscript. Reserve
-- thesis-specific keys, but leave ordinary Quarto metadata available.
local shared_keys = {subtitle = true, ["abstract-title"] = true, class = true}
local function check_placement(meta)
  for key, value in pairs(meta) do
    if allowed_options[key] and not shared_keys[key] then
      fail("misplaced top-level option: " .. key, "OPTION",
        "请将 " .. key .. " 移到 zufe-thesis: 下并缩进两格。")
    end
    if key ~= "zufe-thesis" and type(value) == "table" then
      local name = key:lower():gsub("[^a-z]", "")
      if name:match("^zufe") or name:match("thesis$") then
        for field in pairs(value) do
          if allowed_options[field] and not shared_keys[field] then
            fail("misplaced thesis option: " .. key .. "." .. field, "OPTION",
              "请检查分组名 " .. key .. "，将论文选项合并到 zufe-thesis: 下并缩进两格。")
          end
        end
      end
    end
  end
end

local function configure(meta)
  if not optional_text(meta.title, "title") then
    fail("title is required", "TITLE",
      "请在入口文件顶部填写 title。空格和零宽字符不能作为论文题目。")
  end
  check_placement(meta)
  local options = meta["zufe-thesis"]
  if options == nil then options = {} end
  if type(options) ~= "table" or (pandoc.utils.type(options) ~= "table" and pandoc.utils.type(options) ~= "MetaMap") then
    fail("zufe-thesis must be a YAML mapping", "META",
      "请在 zufe-thesis 下缩进两格填写选项，例如 degree: bachelor。")
  end
  for key in pairs(options) do
    if not allowed_options[key] then
      fail("unknown zufe-thesis option: " .. key, "OPTION", "请检查字段名和缩进，删除不支持的选项。")
    end
  end
  -- Quarto 解析 YAML 后，数字学号的前导零或末位可能已经丢失。
  local raw = (execution_format().metadata or {})["zufe-thesis"]
  local id = type(raw) == "table" and raw["student-id"]
  if type(id) == "number" then
    fail('zufe-thesis.student-id must be quoted to preserve the exact ID, e.g. "202600000001"', "STUDENT-ID",
      "请给学号加双引号，避免丢失前导零或末位数字。")
  end
  for _, key in ipairs({"mainfont", "sansfont", "monofont", "CJKmainfont", "CJKsansfont", "CJKmonofont", "fontfamily"}) do
    if meta[key] then fail(key .. " conflicts with the template's fixed fonts", "FONT",
      "请删除冲突的自定义字体选项，使用模板内置字体。") end
  end
  local degree = option(options, "degree", "bachelor")
  if degree ~= "bachelor" and degree ~= "master" and degree ~= "doctor" then
    fail("zufe-thesis.degree must be bachelor, master, or doctor", "DEGREE",
      "请将 degree 设为 bachelor（本科）、master（硕士）或 doctor（博士）。")
  end
  local report = option(options, "report-style", "0")
  if report ~= "0" and report ~= "1" and report ~= "2" then
    fail("zufe-thesis.report-style must be 0, 1, or 2", "REPORT",
      "请将 report-style 设为 0（学位论文）、1（专业实践一）或 2（专业实践二）。")
  end
  local review = option(options, "review-form", "append")
  if review ~= "append" and review ~= "separate" and review ~= "none" then
    fail("zufe-thesis.review-form must be append, separate, or none", "REVIEW",
      "请将 review-form 设为 append（文末）、separate（单独导出）或 none（不输出）。")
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
        if name:match("^fontset%s*=") then fail("classoption fontset conflicts with the template's fixed fonts", "FONT",
          "请删除冲突的自定义字体选项，使用模板内置字体。") end
        if name == "bachelor" or name == "master" or name == "doctor" or name == "anony" or name == "noprovenance" then
          fail("set degree, anonymous and provenance through zufe-thesis, not classoption", "META",
            "请移除对应 classoption，改用 zufe-thesis 下的学位和匿名选项。")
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
    result[field] = optional_text(options[field], "zufe-thesis." .. field) or pandoc.MetaInlines({})
  end
  result.date, result["date-en"] = completion_dates(meta, options)
  if #result.subtitle == 0 then result.subtitle = nil end
  if not result.subtitle or #result["subtitle-en"] == 0 then result["subtitle-en"] = nil end
  result["keywords-cn"] = keywords(options, "keywords-cn", "；")
  result["keywords-en"] = keywords(options, "keywords-en", "; ")
  meta.zufe = result
  return meta
end

local sections = {
  ["abstract-cn"] = true, ["abstract-en"] = true, ["thesis-appendix"] = true,
  ["thesis-conclusion"] = true, acknowledgements = true,
}

local function section_kind(div)
  local kind
  for _, name in ipairs(div.classes) do
    if sections[name] then
      if kind and kind ~= name then
        fail("split ." .. kind .. " and ." .. name .. " into separate blocks", "BLOCK",
          "每个块只能承担一种用途。请将这两个类拆到不同的 ::: 块中。")
      end
      kind = name
    elseif name:lower():match("^acknowledge?ments?$") then
      fail("use .acknowledgements instead of ." .. name .. " so anonymous output can omit it", "BLOCK",
        "请将致谢块的开头写为 ::: {.acknowledgements}，避免匿名稿暴露姓名。")
    end
  end
  if kind ~= "acknowledgements" and div.identifier:lower():match("^acknowledge?ments?$") then
    fail("use .acknowledgements instead of #" .. div.identifier .. " so anonymous output can omit it", "BLOCK",
      "请将致谢块的开头写为 ::: {.acknowledgements}，避免匿名稿暴露姓名。")
  end
  return kind
end

-- A malformed opener may have become an ordinary paragraph. Never print
-- a literal thesis fence (and potentially the names below it) as body text.
local function check_fence(para)
  local start = para.content[1]
  if not start or start.t ~= "Str" or not start.text:match("^:::") then return end
  local name = stringify(para):match("^:::+%s*{[.#]([%w%-]+)")
  if name and (sections[name] or name:lower():match("^acknowledge?ments?$")) then
    fail("invalid ." .. name .. " block: check the opening :::, attributes and closing :::", "BLOCK",
      "请检查块开头的属性、引号和结尾的 :::，去掉空白的 title 属性。")
  end
end

-- Check the original blocks before Quarto resolves references. Hidden
-- acknowledgements must not reach TeX, even inside a false conditional.
local function preflight(doc)
  local options = doc.meta["zufe-thesis"]
  if type(options) ~= "table" then options = {} end
  local report = option(options, "report-style", "0")
  local hide = options.anonymous == true or (option(options, "degree", "bachelor") == "bachelor"
    and (report == "1" or report == "2"))
  local seen = {}
  -- 先检查外层。否则内层附录会在匿名稿移除致谢前被提取，连同姓名一起印出。
  doc = doc:walk({traverse = "topdown", Para = check_fence, Div = function(div)
    local kind = section_kind(div)
    if not kind then return nil end
    if #div.content == 0 then return {} end
    div.content:walk({Para = check_fence, Div = function(child)
      local nested = section_kind(child)
      if nested then fail("close ." .. kind .. " before starting ." .. nested, "BLOCK",
        "请先用单独一行 ::: 结束外层块，再开始下一块。") end
    end})
    if kind ~= "thesis-appendix" and seen[kind] then
      fail("only one ." .. kind .. " block is allowed", "BLOCK",
        "请搜索该类名，将同类内容合并到一个块中，并检查是否重复 include。")
    end
    seen[kind] = true
    if hide and kind == "acknowledgements" then return {} end
    return nil, false
  end})
  return doc
end

local function arrange(doc)
  local meta = doc.meta
  doc = doc:walk({Div = function(div)
    local kind = section_kind(div)
    if not kind then return nil end
    if #div.content == 0 then return {} end
    local blocks = pandoc.MetaBlocks(div.content)
    if kind == "thesis-appendix" then
      if #meta.zufe.appendices >= 26 then fail("at most 26 appendices are supported (A-Z)", "APPENDIX",
        "请合并相关附录，附录按 A 至 Z 编号，最多 26 份。") end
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

-- Quarto warns but otherwise emits a bold ?@fig-... in the final document.
local function check_reference(strong)
  local content = strong.content
  if #content ~= 1 or content[1].t ~= "Str" then return end
  local marker = content[1].text
  local kind = marker:match("^%?@(%a+)%-.+")
  if kind == "fig" or kind == "tbl" or kind == "eq" or kind == "sec" then
    fail("unresolved reference " .. marker:sub(2) .. ". Check the label and its visibility in this format.", "REFERENCE",
      "请搜索此引用，补齐对应的 {#标识} 或改正拼写，并检查该对象在当前格式下是否可见。")
  end
end

return {configure = configure, preflight = preflight, arrange = arrange, fail = fail,
        warn_deep_headings = warn_deep_headings,
        check_reference = check_reference, execution_format = execution_format}
