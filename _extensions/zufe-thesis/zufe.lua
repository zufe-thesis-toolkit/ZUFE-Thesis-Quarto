-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Runs after Quarto so extracted content retains resolved floats/crossrefs.
local stringify = pandoc.utils.stringify
local text_fields = {"title-en", "abstract-title", "subtitle", "subtitle-en", "department", "major", "student-id", "supervisor", "class", "date-en"}
local allowed_options = {}
allowed_options["font-lock"] = true
allowed_options["font-dir"] = true
for _, key in ipairs(text_fields) do allowed_options[key] = true end
for _, key in ipairs({"degree", "report-style", "anonymous", "provenance", "subtitle-enabled", "date-cn", "keywords-cn", "keywords-en"}) do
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
  local script_dir = pandoc.path.directory(PANDOC_SCRIPT_FILE)
  local font_lock = os.getenv("ZUFE_FONT_LOCK") or (options["font-lock"] and stringify(options["font-lock"]))
    or pandoc.path.join({script_dir, "fonts.lock.json"})
  for _, key in ipairs({"mainfont", "sansfont", "monofont", "CJKmainfont", "CJKsansfont", "CJKmonofont", "fontfamily"}) do
    if meta[key] then fail(key .. " conflicts with font-lock; edit the lock explicitly") end
  end
  local function supported_python(command)
    return pcall(pandoc.pipe, command, {"-c", "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"}, "")
  end
  local executable = os.getenv("ZUFE_FONT_PYTHON")
  if executable then
    if not supported_python(executable) then fail("ZUFE_FONT_PYTHON must run Python 3.10+") end
  else
    local candidates = pandoc.system.os == "mingw32" and {"py", "python", "python3"} or {"python3", "python"}
    for _, candidate in ipairs(candidates) do
      if supported_python(candidate) then executable = candidate; break end
    end
  end
  if not executable then fail("font-lock requires Python 3.10+ (or ZUFE_FONT_PYTHON)") end
  local args = {pandoc.path.join({script_dir, "font_lock.py"}), "prepare", "--lock", font_lock,
    "--report", os.getenv("ZUFE_FONT_REPORT") or ".quarto/fonts.used.json"}
  local font_dir = os.getenv("ZUFE_FONT_DIR") or (options["font-dir"] and stringify(options["font-dir"]))
  -- 默认目录由 Python 按扩展自身位置解析，不受 QMD 入口所在目录影响。
  if font_dir then table.insert(args, "--font-dir"); table.insert(args, font_dir) end
  if os.getenv("ZUFE_FONT_NO_SYSTEM") == "1" then table.insert(args, "--no-system") end
  local ok, output = pcall(pandoc.pipe, executable, args, "")
  if not ok then fail("font-lock failed: " .. tostring(output)) end
  local font_report = pandoc.json.decode(output)
  local font_tex = font_report.tex
  local degree = stringify(options.degree or "bachelor")
  if degree ~= "bachelor" and degree ~= "master" and degree ~= "doctor" then
    fail("zufe-thesis.degree must be bachelor, master, or doctor")
  end
  local report = stringify(options["report-style"] or "0")
  if report ~= "0" and report ~= "1" and report ~= "2" then
    fail("zufe-thesis.report-style must be 0, 1, or 2")
  end
  local anonymous = boolean(options, "anonymous", false)
  local provenance = boolean(options, "provenance", true)
  if not options["date-cn"] and meta.date and stringify(meta.date) == "Invalid Date" then
    fail("date must be a Quarto date (for example 2026-10-01); use zufe-thesis.date-cn for literal Chinese wording")
  end
  -- Keep ctex class options, but prevent a second degree/anonymity source.
  if meta.classoption then
    local classoptions = meta.classoption
    if pandoc.utils.type(classoptions) ~= "List" then classoptions = {classoptions} end
    for _, option in ipairs(classoptions) do
      for name in stringify(option):gmatch("[^,]+") do
        name = name:match("^%s*(.-)%s*$")
        if name:match("^fontset%s*=") then fail("classoption fontset conflicts with font-lock") end
        if name == "bachelor" or name == "master" or name == "doctor" or name == "anony" or name == "noprovenance" then
          fail("set degree, anonymous and provenance through zufe-thesis, not classoption")
        end
      end
    end
  end
  local result = pandoc.MetaMap({
    degree = pandoc.MetaString(degree),
    ["report-style"] = pandoc.MetaString(report),
    anonymous = anonymous,
    provenance = provenance,
    ["subtitle-enabled"] = boolean(options, "subtitle-enabled", false),
    author = author_name(meta),
    date = options["date-cn"] or meta.date or pandoc.MetaInlines({}),
    appendices = pandoc.MetaList({}),
  })
  if font_tex then result["locked-fonts"] = pandoc.MetaString(font_tex) end
  for _, field in ipairs(text_fields) do
    result[field] = options[field] or pandoc.MetaInlines({})
  end
  result["keywords-cn"] = keywords(options["keywords-cn"], "；")
  result["keywords-en"] = keywords(options["keywords-en"], "; ")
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

local function style_table(tab)
  -- Match the upstream table examples, without changing raw LaTeX tables.
  return {
    pandoc.RawBlock("latex", "\\begingroup\n\\linespread{1.5}\\zihao{5}\\songti\\selectfont"),
    tab,
    pandoc.RawBlock("latex", "\\endgroup"),
  }
end

local code_styles = {python = "Python", java = "Java", cpp = "C++", ["c++"] = "C++"}

local function style_code(block)
  -- Only plain language fences: retain Quarto's handling of executable cells,
  -- captions, annotations and explicit author options.
  if FORMAT ~= "latex" or #block.classes ~= 1 or block.identifier ~= "" then return nil end
  for _ in pairs(block.attributes) do return nil end
  local style = code_styles[block.classes[1]:lower()]
  if not style then return nil end
  -- A literal listings terminator must remain displayed code, not become TeX.
  if block.text:find("\\end{lstlisting}", 1, true) then return nil end
  block.classes = {}
  block.attributes.style = style
  return pandoc.RawBlock("latex", pandoc.write(pandoc.Pandoc({block}), "latex", {
    highlight_method = "idiomatic",
  }))
end

return {{Meta = configure}, {Pandoc = arrange}, {Table = style_table, CodeBlock = style_code}}
