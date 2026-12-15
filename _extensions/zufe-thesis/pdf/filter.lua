-- SPDX-License-Identifier: AGPL-3.0-or-later
local path = pandoc.path
local directory = path.directory(PANDOC_SCRIPT_FILE)
local function load(name) return dofile(path.join({directory, name})) end
local thesis = load("../shared/thesis.lua")
local review = load("../shared/review.lua")
local standalone = load("review.lua")
local check_fonts = load("fonts.lua")
local elements = assert(loadfile(path.join({directory, "elements.lua"})))(thesis)
local latex = assert(loadfile(path.join({directory, "../shared/latex.lua"})))(thesis, elements)
local stringify, quote = pandoc.utils.stringify, pandoc.json.encode
local function raw(text) return pandoc.RawBlock("typst", text) end

-- Preserve intentional line breaks without passing author input to Typst as code.
local function plain(value)
  if pandoc.utils.type(value) == "Inlines" then
    value = value:walk({LineBreak = function() return pandoc.Str("\n") end})
  end
  return stringify(value or "")
end

local function options(meta)
  local z = meta.zufe
  local info = {
    title = plain(meta.title), degree = plain(z.degree), anonymous = z.anonymous,
    provenance = z.provenance, ["report-style"] = tonumber(plain(z["report-style"])),
    ["review-form"] = plain(z["review-form"]), ["date-cn"] = plain(z.date),
    toc = PANDOC_WRITER_OPTIONS.table_of_contents, ["toc-depth"] = PANDOC_WRITER_OPTIONS.toc_depth,
  }
  for _, key in ipairs({"author", "title-en", "abstract-title", "subtitle", "subtitle-en",
    "department", "major", "student-id", "supervisor", "class", "date-en", "keywords-cn", "keywords-en"}) do
    info[key] = plain(z[key])
  end
  if meta.nocite then
    local keys = {}
    for key in plain(meta.nocite):gmatch("@([^,%s;]+)") do table.insert(keys, "@" .. key) end
    if #keys > 0 then info.nocite = keys end
  end
  return info
end

local function bibliography()
  local sources = thesis.execution_format().metadata.bibliography
  if not sources then return "" end
  if type(sources) == "string" then sources = {sources} end
  local files = {}
  for _, item in ipairs(sources) do
    local name = plain(item):gsub("\\", "/")
    table.insert(files, "read(" .. quote(name) .. ", encoding: none)")
  end
  if #files == 0 then return "" end
  return ', bibliography: (' .. table.concat(files, ", ") .. ',)'
end

local function header(directory, info, bib)
  local base = directory:gsub("\\", "/")
  return '#import ' .. quote(base .. '/zufe-typst/lib.typ') .. ': *\n' ..
    '#import ' .. quote(base .. '/zufe-typst/src/styles/body.typ') .. ': equation-number as equation-numbering\n' ..
    '#show: thesis.with(info: json(bytes(' .. quote(quote(info)) .. '))' .. bib .. ')'
end

local function compose(doc)
  doc = thesis.arrange(doc)
  if FORMAT ~= "typst" then return doc end
  local meta, z = doc.meta, doc.meta.zufe
  local input = path.directory(quarto.doc.input_file)
  local info = options(meta)
  -- Only the outer Quarto process may write the editor's preview log.
  local env = pandoc.system.environment()
  env.QUARTO_LOG, env.QUARTO_RENDER_TOKEN, env.QUARTO_CROSSREF_INDEX_PATH = nil, nil, nil
  pandoc.system.with_environment(env, function()
    local notice = check_fonts(directory, input, thesis)
    if notice then io.stderr:write(notice .. "\n") end
    if os.getenv("ZUFE_PREVIEW") ~= "1" then
      local mode, destination = review.resolve(meta, "pdf", thesis.execution_format)
      if mode == "separate" then standalone(directory, destination, header(".", info, ""), review) end
    end
  end)
  if info.anonymous then
    for _, key in ipairs({"author", "department", "major", "student-id", "supervisor", "class"}) do
      info[key] = ""
    end
  end
  meta["zufe-header"] = pandoc.MetaBlocks({raw(header(path.make_relative(directory, input, true), info, bibliography()))})
  local blocks = pandoc.Blocks({})
  local function part(kind, body, title)
    if not body then return end
    local arg = title and "(title: " .. quote(plain(title)) .. ")" or ""
    local start = "#" .. kind .. arg .. "["
    if body[1] and body[1].t == "Para" then
      -- Keep the first word next to the opening bracket, including in abstracts.
      local first = body[1]
      first.content:insert(1, pandoc.RawInline("typst", start))
      body[1] = first
    else
      blocks:insert(raw(start))
    end
    blocks:extend(body)
    blocks:insert(raw("]"))
  end
  part("abstract-cn", z["abstract-cn"])
  part("abstract-en", z["abstract-en"])
  blocks:extend(doc.blocks)
  part("thesis-conclusion", z.conclusion, z["conclusion-title"])
  for _, appendix in ipairs(z.appendices) do part("thesis-appendix", appendix.content, appendix.title) end
  part("acknowledgements", z.acknowledgements, z["acknowledgements-title"])
  doc.meta, doc.blocks = meta, blocks
  return doc
end

local function convert(doc)
  if FORMAT ~= "typst" then return end
  doc.meta = thesis.configure(doc.meta)
  thesis.warn_deep_headings(doc)
  local options = thesis.execution_format().pandoc
  for _, key in ipairs({"include-in-header", "include-before-body", "include-after-body"}) do
    for _, file in ipairs(options[key] or {}) do
      if file:lower():match("%.tex$") then
        thesis.fail("unsupported TeX include: " .. file, "PDF-RAW",
          "请把 " .. key .. " 改为 Typst 文件。")
      end
    end
  end
  local defaults = {oneside = true, openany = true, a4paper = true, UTF8 = true, ["zihao=-4"] = true}
  local legacy = doc.meta.classoption
  if legacy and pandoc.utils.type(legacy) ~= "List" then legacy = {legacy} end
  for _, value in ipairs(legacy or {}) do
    for key in plain(value):gmatch("[^,%s]+") do
      if not defaults[key] then
        thesis.fail("unsupported LaTeX classoption: " .. key, "PDF-RAW",
          "请移除与模板版式不一致的 classoption。")
      end
    end
  end
  return latex.convert(doc):walk({Math = elements.math})
end
return {{Meta = function(meta) if FORMAT ~= "typst" then return thesis.configure(meta) end end,
  Strong = thesis.check_reference}, {Pandoc = convert}, elements.filter, {Pandoc = compose}}
