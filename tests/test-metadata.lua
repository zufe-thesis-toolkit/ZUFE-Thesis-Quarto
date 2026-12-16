-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Run from the repository root: quarto pandoc lua tests/test-metadata.lua
local thesis = dofile("_extensions/zufe-thesis/shared/thesis.lua")
local stringify = pandoc.utils.stringify
local accepted, rejected = 0, 0

local function check(yaml, invalid_field)
  local meta = pandoc.read("---\n" .. yaml .. "\n---\n", "markdown").meta
  local ok, result = pcall(thesis.configure, meta)
  if invalid_field then
    assert(not ok and tostring(result):find("ZUFE Thesis:", 1, true)
      and tostring(result):find(invalid_field, 1, true), "Expected " .. invalid_field .. " error for " .. yaml .. ": " .. tostring(result))
    rejected = rejected + 1
  else
    assert(ok, yaml .. ": " .. tostring(result))
    accepted = accepted + 1
    return result.zufe
  end
end

local function options(yaml, invalid_field)
  return check("title: 论文\nzufe-thesis:\n  " .. yaml, invalid_field)
end

-- 学生常把示例里的可选项全部设成 false、空列表，或把学院等字段写成作者对象。
for _, key in ipairs({"title-en", "abstract-title", "subtitle", "subtitle-en", "department", "major",
                      "student-id", "supervisor", "class", "date-cn", "date-en"}) do
  for _, value in ipairs({"false", "true", "[示例]", "{name: 示例}"}) do
    options(key .. ": " .. value, key)
  end
end
for _, key in ipairs({"degree", "report-style", "review-form", "anonymous", "provenance", "docx-toc"}) do
  for _, value in ipairs({"null", '"false"', "[master]", "[1]", "{value: append}", "有时"}) do
    options(key .. ": " .. value, key)
  end
end
for _, key in ipairs({"degree", "report-style", "review-form"}) do options(key .. ": false", key) end
check("title: 论文\nzufe-thesis: false", "zufe-thesis")
for _, key in ipairs({"degree", "report-style", "anonymous", "review-form", "student-id", "title-en",
                      "subtitle-en", "supervisor", "department", "major", "provenance", "date-cn",
                      "date-en", "keywords-cn", "keywords-en", "docx-toc"}) do
  check("title: 论文\n" .. key .. ": false", "top-level option: " .. key)
end
for _, group in ipairs({"zufe-thesiss", "zuf-thesis", "ZUFE_Thesis", "zufethesis"}) do
  check("title: 论文\n" .. group .. ":\n  anonymous: true", group .. ".anonymous")
end
check("title: 论文\nsubtitle: 文档副标题\nabstract-title: 摘要\nclass: custom\nparams: {degree: 2, anonymous: true}")
check("title: 论文\nzufe-theme: {color: black}\nzufe-thesis: {anonymous: true}")
check("title: 论文\nauthor: {orcid: incomplete}", "author")
check("title: 论文\nauthors: [甲, 乙]", "author")
assert(stringify(check("title: 论文\nauthor: {name: 李四, affiliation: 金融学院}").author) == "李四")
assert(stringify(options('student-id: "000012345678901234567890"')["student-id"]) == "000012345678901234567890")
check("title: |\n  题目第一行\\\n  第二行")

for _, blank in ipairs({"", "   ", "　", utf8.char(160), utf8.char(0x200b), utf8.char(0xfeff), utf8.char(0x2060)}) do
  check('title: "' .. blank .. '"', "title")
  local zufe = options('subtitle: "' .. blank .. '"\n  subtitle-en: Orphan\n  abstract-title: "' .. blank .. '"')
  assert(not zufe.subtitle and not zufe["subtitle-en"] and stringify(zufe["abstract-title"]) == "")
  for key, sep in pairs({["keywords-cn"] = "；", ["keywords-en"] = "; "}) do
    local empty = '"' .. blank .. '"'
    local list = table.concat({empty, '"**Alpha**"', empty, "数据", empty}, ", ")
    local words = options(key .. ": [" .. list .. "]")[key]
    assert(stringify(words) == "Alpha" .. sep .. "数据" and words[1].t == "Strong")
  end
end
for _, key in ipairs({"keywords-cn", "keywords-en"}) do
  for _, value in ipairs({"false", "[甲, 乙]", "{name: 甲}"}) do
    options(key .. ": [甲, " .. value .. "]", key .. "[2]")
  end
end

local format = thesis.execution_format()
-- Quarto 的原始类型才能区分数字 123 和加了引号的学号 "00123"。
for _, id in ipairs({1234567890123456800, 9.99, 202600000001, 123, 0}) do
  format.metadata = {["zufe-thesis"] = {["student-id"] = id}}
  options("student-id: " .. id, "student-id")
end
format.metadata = {["zufe-thesis"] = {["student-id"] = "00123"}}
assert(stringify(options('student-id: "00123"')["student-id"]) == "00123")

-- Quarto 会预先格式化日期。即使显示值只剩年份，也要从原输入核对日期并导出正确英文月份。
local months = {"January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December"}
for _, year in ipairs({1900, 2000, 2024, 2025, 2100}) do
  local february = (year == 2000 or year == 2024) and 29 or 28
  for month, last in ipairs({31, february, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31}) do
    for _, day in ipairs({0, 1, last - 1, last, last + 1}) do
      for _, separator in ipairs({"-", "/", "."}) do
        local source = table.concat({year, month, day}, separator)
        format.metadata = {date = {value = source, format = "YYYY"}}
        local invalid = day == 0 or day > last
        local result = check("title: 论文\ndate: " .. year, invalid and "date")
        if result then
          assert(stringify(result.date) == tostring(year) and result["date-en"] == months[month] .. " " .. year, source)
        end
      end
    end
  end
end
format.metadata = {}
for _, value in ipairs({"2026-00-01", "2026-13-01", "2026-02-31"}) do
  check("title: 论文\ndate: " .. value, "date")
end
print(string.format("PASS metadata: %d accepted, %d rejected with field diagnostics", accepted, rejected))

-- Exercise section extraction in the same Pandoc AST used for both formats.
local valid, invalid = 0, 0
local kinds = {"abstract-cn", "abstract-en", "thesis-conclusion", "thesis-appendix", "acknowledgements"}
local function section(name, body)
  return pandoc.Div(body or {pandoc.Para({pandoc.Str(name)})}, pandoc.Attr("", {name}))
end

local function arrange(blocks, anonymous, diagnostic)
  local doc = pandoc.Pandoc(blocks, {title = "测试", ["zufe-thesis"] = {anonymous = anonymous}})
  doc.meta = thesis.configure(doc.meta)
  local ok, result = pcall(function() return thesis.arrange(thesis.preflight(doc)) end)
  if diagnostic then
    assert(not ok and tostring(result):find(diagnostic, 1, true), tostring(result))
    invalid = invalid + 1
  else
    assert(ok, tostring(result))
    valid = valid + 1
    return result
  end
end

local function permute(index)
  if index > #kinds then
    local blocks = {pandoc.Para({pandoc.Str("正文")})}
    for _, kind in ipairs(kinds) do table.insert(blocks, section(kind)) end
    for _, anonymous in ipairs({true, false}) do
      local doc = arrange(blocks, anonymous)
      local z = doc.meta.zufe
      assert(stringify(doc.blocks) == "正文" and z.anonymous == anonymous)
      assert(stringify(z["abstract-cn"]) == "abstract-cn" and stringify(z["abstract-en"]) == "abstract-en")
      assert(#z.appendices == 1 and stringify(z.appendices[1].content) == "thesis-appendix")
      assert(stringify(z.conclusion) == "thesis-conclusion")
      if anonymous then assert(not z.acknowledgements)
      else assert(stringify(z.acknowledgements) == "acknowledgements") end
    end
    return
  end
  for i = index, #kinds do
    kinds[index], kinds[i] = kinds[i], kinds[index]
    permute(index + 1)
    kinds[index], kinds[i] = kinds[i], kinds[index]
  end
end
permute(1)

for _, outer in ipairs(kinds) do
  for _, inner in ipairs(kinds) do
    arrange({section(outer, {pandoc.Div({section(inner)})})}, true, "close ." .. outer)
    if outer ~= inner then
      local conflict = section(outer)
      conflict.classes:insert(inner)
      arrange({conflict}, true, "split ." .. outer)
    elseif outer ~= "thesis-appendix" then
      arrange({section(outer), section(outer)}, false, "only one ." .. outer)
    end
  end
  local doc = arrange({section(outer, {}), pandoc.Div({section(outer)})}, false)
  assert(#doc.blocks == 1 and #doc.blocks[1].content == 0)
end
for _, selector in ipairs({".Acknowledgements", ".acknowledgments", ".acknowledgement", "#acknowledgements"}) do
  local blocks = pandoc.read("::: {" .. selector .. "}\nSecret\n:::", "markdown").blocks
  arrange(blocks, true, "use .acknowledgements")
end
local appendices = {}
for i = 1, 27 do appendices[i] = section("thesis-appendix", {pandoc.Plain({pandoc.Str(tostring(i))})}) end
arrange(appendices, false, "at most 26")
table.remove(appendices)
local ordered = arrange(appendices, false).meta.zufe.appendices
for i = 1, 26 do assert(stringify(ordered[i].content) == tostring(i)) end
print(string.format("PASS sections: %d accepted, %d rejected with structural diagnostics", valid, invalid))

-- The PDF metadata hook sees the old resource copies before Quarto refreshes them.
local check_fonts = dofile("_extensions/zufe-thesis/pdf/fonts.lua")
pandoc.system.with_temporary_directory("zufe-fonts", function(root)
  local pdf = pandoc.path.join({root, "_extensions", "author", "zufe-thesis", "pdf"})
  local function put(directory, name, bytes)
    local fonts = pandoc.path.join({directory, "zufe-quarto-assets", "fonts"})
    pandoc.system.make_directory(fonts, true)
    local file = assert(io.open(pandoc.path.join({fonts, name}), "wb"))
    file:write(bytes)
    file:close()
  end
  assert(not check_fonts(pdf, root))
  local block = string.rep("x", 65536)
  put(pdf, "simsun.ttc", block .. "1")
  local source = check_fonts(pdf, root)
  assert(source:find("[ZUFE-FONTS]", 1, true) and not source:find("simsun.ttc", 1, true))
  put(root, "simsun.ttc", block .. "1")
  assert(check_fonts(pdf, root) == source)
  put(root, "simsun.ttc", block .. "2")
  assert(check_fonts(pdf, root):find("simsun.ttc", 1, true))
  put(root, "simsun.ttf", "old")
  put(root, "simli.ttf", "old")
  local stale = check_fonts(pdf, root)
  for _, name in ipairs({"simsun.ttc", "simsun.ttf", "simli.ttf"}) do
    assert(stale:find(name, 1, true))
  end
  assert(check_fonts(root .. "/missing", root):find("simli.ttf", 1, true))
end)
print("PASS fonts: new, matching, changed and leftover PDF resources")
