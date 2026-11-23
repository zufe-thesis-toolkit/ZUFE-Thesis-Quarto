-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Arrange semantic thesis sections before Quarto resolves DOCX cross-references.
local directory = pandoc.path.directory(PANDOC_SCRIPT_FILE)
local thesis = dofile(pandoc.path.join({directory, "../shared/thesis.lua"}))
local review = dofile(pandoc.path.join({directory, "../shared/review.lua"}))
local review_pages = dofile(pandoc.path.join({directory, "review.lua"}))
local graduate = dofile(pandoc.path.join({directory, "graduate.lua"}))
local latex = dofile(pandoc.path.join({directory, "latex.lua"}))
local stringify = pandoc.utils.stringify

local function inline(value)
  if value == nil then return pandoc.Inlines({}) end
  if pandoc.utils.type(value) == "Inlines" then return pandoc.Inlines(value) end
  return pandoc.Inlines({pandoc.Str(stringify(value))})
end

local function styled(content, style)
  if type(content) == "string" then content = {pandoc.Para(content)} end
  return pandoc.Div(content, pandoc.Attr("", {}, {["custom-style"] = style}))
end

local function line(value, style)
  return styled({pandoc.Para(inline(value))}, style)
end

local function page_break()
  return pandoc.RawBlock("openxml", '<w:p><w:pPr><w:spacing w:before="0" w:after="0"/><w:rPr><w:sz w:val="2"/></w:rPr></w:pPr><w:r><w:br w:type="page"/></w:r></w:p>')
end

local function section_break(frontmatter, top, graduate_margins)
  -- Relationship IDs belong to our shipped reference.docx and survive Pandoc's writer.
  local footer = frontmatter and '<w:headerReference w:type="default" r:id="rIdZufeHeader"/><w:footerReference w:type="default" r:id="rIdZufeFooter"/>' or ''
  local number = frontmatter and '<w:pgNumType w:fmt="upperRoman" w:start="1"/>' or ''
  return pandoc.RawBlock("openxml", '<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/><w:rPr><w:sz w:val="2"/></w:rPr><w:sectPr>' .. footer
    .. '<w:type w:val="nextPage"/><w:pgSz w:w="11906" w:h="16838"/>'
    .. (graduate_margins and '<w:pgMar w:top="1701" w:right="1701" w:bottom="1134" w:left="1701" w:header="850" w:footer="680" w:gutter="0"/>'
        or '<w:pgMar w:top="' .. (top or 1984) .. '" w:right="1417" w:bottom="1417" w:left="1417" w:header="1460" w:footer="850" w:gutter="0"/>')
    .. number .. '</w:sectPr></w:pPr></w:p>')
end

-- The abstract/contents and the main text share a text area but restart folios.
local function text_section(graduate_degree, frontmatter)
  local margins = graduate_degree and
    'w:top="1701" w:right="1701" w:bottom="1134" w:left="1701" w:header="1134"' or
    'w:top="1984" w:right="1417" w:bottom="1417" w:left="1417" w:header="1417"'
  return '<w:sectPr><w:headerReference w:type="default" r:id="rIdZufeHeader"/>'
    .. '<w:footerReference w:type="default" r:id="rIdZufeFooter"/>'
    .. (graduate_degree and '<w:footnotePr><w:numFmt w:val="decimalEnclosedCircle"/><w:numRestart w:val="eachPage"/></w:footnotePr>' or '')
    .. '<w:type w:val="nextPage"/>'
    .. '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar ' .. margins
    .. ' w:footer="1134" w:gutter="0"/><w:pgNumType w:fmt="'
    .. (frontmatter and "upperRoman" or "decimal") .. '" w:start="1"/></w:sectPr>'
end

local function heading(text, identifier)
  return pandoc.Header(1, inline(text), pandoc.Attr(identifier, {"unnumbered"}))
end

local function identity(zufe, key)
  if zufe.anonymous then return "匿名" end
  return zufe[key]
end

local function xml(text)
  return stringify(text):gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;"):gsub('"', "&quot;")
end

local function cover_fields(zufe, fields)
  local rows = {}
  for _, field in ipairs(fields) do
    local label = field[1] == "学号" and "学　　号" or field[1] == "班级" and "班　　级" or field[1]
    local cells = {}
    for index, text in ipairs({label .. "：", identity(zufe, field[2])}) do
      local border = index == 2 and '<w:tcBorders><w:bottom w:val="single" w:sz="8"/></w:tcBorders>' or ''
      cells[index] = '<w:tc><w:tcPr><w:tcW w:w="' .. (index == 1 and 1660 or 4422) .. '" w:type="dxa"/>' .. border
        .. '<w:vAlign w:val="center"/></w:tcPr><w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="400" w:lineRule="exact"/>'
        .. '<w:ind w:firstLine="0"/><w:jc w:val="' .. (index == 1 and "left" or "center") .. '"/></w:pPr>'
        .. '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="SimSun"/><w:sz w:val="32"/></w:rPr>'
        .. '<w:t xml:space="preserve">' .. xml(text) .. '</w:t></w:r></w:p></w:tc>'
    end
    rows[#rows + 1] = '<w:tr><w:trPr><w:trHeight w:val="670" w:hRule="atLeast"/></w:trPr>' .. table.concat(cells) .. '</w:tr>'
  end
  return pandoc.RawBlock("openxml", '<w:tbl><w:tblPr><w:tblW w:w="6082" w:type="dxa"/>'
    .. '<w:tblInd w:w="1520" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/>'
    .. '<w:right w:w="0" w:type="dxa"/><w:top w:w="0" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/></w:tblCellMar><w:tblCaption w:val="Thesis cover fields"/></w:tblPr>'
    .. '<w:tblGrid><w:gridCol w:w="1660"/><w:gridCol w:w="4422"/></w:tblGrid>' .. table.concat(rows) .. '</w:tbl>')
end

local function bachelor_signature()
  local content = pandoc.Inlines({pandoc.Str("论文作者签名：")})
  for _, text in ipairs({"年", "月", "日"}) do
    content:insert(pandoc.RawInline("openxml", '<w:r><w:tab/></w:r>'))
    content:insert(pandoc.Str(text))
  end
  return line(content, "Thesis Bachelor Signature")
end

local function cover(meta, zufe)
  local result = pandoc.Blocks({})
  local degree, report = stringify(zufe.degree), stringify(zufe["report-style"])
  local degree_name = degree == "master" and "硕士" or "博士"
  local school = zufe.anonymous and "匿名评审" or "浙江财经大学"
  local kind = degree == "bachelor" and (report == "0" and "本科生毕业论文（设计）" or "本科生专业实践报告（专业实践" .. report .. "）")
    or degree_name .. "学位论文"
  meta.ThesisRunningHeader = pandoc.MetaString(school .. kind)
  if degree ~= "bachelor" then
    return graduate.front(meta, zufe, degree_name, line, section_break, page_break, directory)
  end
  if not zufe.anonymous then
    local file = assert(io.open(pandoc.path.join({directory, "../pdf/zufe-quarto-assets/InitFile/bachelor/schoolLogo.png"}), "rb"))
    pandoc.mediabag.insert("zufe-school-logo.png", "image/png", file:read("*a"))
    file:close()
    local image = pandoc.Image({}, "zufe-school-logo.png", "", pandoc.Attr("", {}, {width = "50mm"}))
    result:insert(styled({pandoc.Para({image})}, "Thesis Logo"))
  else
    result:insert(line(school, "Thesis Anonymous School"))
  end
  if report == "0" then
    result:insert(line("本 科 生 毕 业 论 文（设计）", "Thesis Cover Type"))
  else
    result:insert(line("本 科 生 专 业 实 践 报 告", "Thesis Practice Type"))
    result:insert(line("（专业实践" .. report .. "）", "Thesis Practice Number"))
  end
  result:insert(pandoc.RawBlock("openxml", '<w:tbl><w:tblPr><w:tblW w:w="9072" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/></w:tblCellMar><w:tblCaption w:val="Thesis cover title"/></w:tblPr><w:tblGrid><w:gridCol w:w="9072"/></w:tblGrid><w:tr><w:trPr><w:trHeight w:val="2974" w:hRule="atLeast"/></w:trPr><w:tc><w:tcPr><w:tcW w:w="9072" w:type="dxa"/><w:vAlign w:val="top"/></w:tcPr>'))
  local title = pandoc.Inlines({pandoc.Str("题目：")})
  title:extend(inline(meta.title))
  result:insert(line(title, "Thesis Cover Title"))
  if zufe.subtitle then
    local subtitle = pandoc.Inlines({pandoc.Str("——")})
    subtitle:extend(inline(zufe.subtitle))
    result:insert(line(subtitle, "Thesis Cover Subtitle"))
  end
  result:insert(pandoc.RawBlock("openxml", '</w:tc></w:tr></w:tbl><w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/></w:pPr></w:p>'))
  local fields = {{"学生姓名", "author"}, {"学号", "student-id"}, {"指导教师", "supervisor"},
                  {"所在学院", "department"}, {"专业名称", "major"}, {"班级", "class"}}
  result:insert(cover_fields(zufe, fields))
  result:insert(line(zufe.date, "Thesis Cover Date"))
  result:insert(section_break(false, 850))
  if report == "0" then
    result:insert(line("声明及论文使用的授权", "Thesis Statement Title"))
    result:insert(line("本人郑重声明所呈交的论文是我个人在导师的指导下独立完成的。除了文中特别加以标注和致谢的地方外，论文中不包含其他人已经发表或撰写的研究成果。", "Thesis Statement"))
    result:insert(bachelor_signature())
    result:insert(line("本人同意" .. school .. "有关保留使用学位论文的规定，即：学校有权保留送交论文的复印件，允许论文被查阅和借阅；学校可以上网公布全部内容，可以采用影印、缩印或其他复制手段保存论文。", "Thesis Authorization"))
    result:insert(bachelor_signature())
    result:insert(section_break(false))
  end
  return result
end

local function abstracts(meta, zufe)
  local result = pandoc.Blocks({})
  local graduate_degree = stringify(zufe.degree) ~= "bachelor"
  for _, language in ipairs({"cn", "en"}) do
    local blocks = zufe["abstract-" .. language]
    if blocks then
      if graduate_degree then
        result:insert(line(language == "cn" and "摘　要" or "ABSTRACT",
          language == "cn" and "Graduate Abstract Heading" or "Graduate Abstract Heading EN"))
        result:insert(styled(pandoc.Blocks(blocks), "Body Text"))
        local label = language == "cn" and "关键词：" or "Keywords: "
        local keywords = pandoc.Inlines({pandoc.Span({pandoc.Strong({pandoc.Str(label)})},
          pandoc.Attr("", {}, {["custom-style"] = "Thesis Abstract Label"}))})
        local value = inline(zufe["keywords-" .. language])
        if language == "en" then
          value = value:walk({Str = function(word) return pandoc.Str(pandoc.text.lower(word.text)) end})
        end
        keywords:extend(value)
        result:insert(line(keywords, "Graduate Keywords"))
      else
        local title = language == "cn" and (stringify(zufe["abstract-title"]) ~= "" and zufe["abstract-title"] or meta.title) or zufe["title-en"]
        local title_block = line(title, language == "cn" and "Thesis Abstract Title" or "Thesis Abstract Title EN")
        title_block.identifier = "zufe-abstract-" .. language
        title_block.attributes["toc-title"] = language == "cn" and "摘    要" or "Abstract"
        result:insert(title_block)
        local value = zufe[language == "cn" and "subtitle" or "subtitle-en"]
        if value then
          local subtitle = pandoc.Inlines({pandoc.Str("——")})
          subtitle:extend(inline(value))
          result:insert(line(subtitle, language == "cn" and "Thesis Abstract Subtitle" or "Thesis Abstract Subtitle EN"))
        end
        result:insert(pandoc.RawBlock("openxml", '<w:p><w:pPr><w:pStyle w:val="ThesisAbstractGap"/></w:pPr></w:p>'))
        local content = pandoc.Blocks(blocks)
        local label = language == "cn" and "摘要：" or "Abstract: "
        if content[1] and (content[1].t == "Para" or content[1].t == "Plain") then
          content[1].content:insert(1, pandoc.Span({pandoc.Strong({pandoc.Str(label)})}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Abstract Label"})))
        else content:insert(1, pandoc.Para({pandoc.Strong({pandoc.Str(label)})})) end
        result:insert(styled(content, language == "cn" and "Thesis Abstract CN" or "Body Text"))
        local keywords = pandoc.Inlines({pandoc.Span({pandoc.Strong({pandoc.Str(language == "cn" and "关键词：" or "Key words: ")})}, pandoc.Attr("", {}, {["custom-style"] = "Thesis Abstract Label"}))})
        keywords:extend(inline(zufe["keywords-" .. language]))
        result:insert(line(keywords, language == "cn" and "Thesis Keywords CN" or "Thesis Keywords"))
      end
    end
  end
  return result
end

local function image_for_word(image)
  if not image.src:lower():match("%.pdf$") then return nil end
  local ok, png = pcall(pandoc.pipe, "pdftoppm", {"-singlefile", "-png", "-r", "300", image.src}, "")
  assert(ok and png:sub(1, 8) == "\137PNG\r\n\26\n", "ZUFE Thesis DOCX: PDF image needs pdftoppm (included in the Docker environment): " .. image.src)
  local name = "zufe-docx-" .. pandoc.utils.sha1(image.src .. png) .. ".png"
  pandoc.mediabag.insert(name, "image/png", png)
  image.src = name
  return image
end

local checked_math = {}
local function check_math(math)
  if checked_math[math.text] then return nil end
  -- Pandoc otherwise warns and writes literal TeX while returning success.
  -- Verify the same DOCX writer creates an editable equation before proceeding.
  local archive = pandoc.zip.Archive(pandoc.write(pandoc.Pandoc({pandoc.Para({math})}), "docx"))
  local converted = false
  for _, entry in ipairs(archive.entries) do
    if entry.path == "word/document.xml" then
      converted = entry:contents():find("<m:oMath", 1, true) ~= nil
      break
    end
  end
  assert(converted, "ZUFE Thesis DOCX: cannot convert math to an editable Word equation: " .. math.text:sub(1, 200)
    .. ". Use supported math or an explicit DOCX alternative.")
  checked_math[math.text] = true
end

function Pandoc(doc)
  assert(FORMAT == "docx", "ZUFE Thesis DOCX filter requires DOCX output")
  assert(not PANDOC_WRITER_OPTIONS.table_of_contents,
    "ZUFE Thesis DOCX: use zufe-thesis.docx-toc to control the correctly positioned thesis TOC, not toc: true")
  doc.meta = thesis.configure(doc.meta)
  doc = thesis.arrange(doc)
  local meta, zufe = doc.meta, doc.meta.zufe
  local graduate_degree = stringify(zufe.degree) ~= "bachelor"
  meta["zufe-graduate-body"] = graduate_degree
  meta["zufe-body-section"] = pandoc.MetaBlocks({pandoc.RawBlock("openxml", text_section(graduate_degree, false))})
  local result = cover(meta, zufe)
  result:extend(abstracts(meta, zufe))
  if zufe["docx-toc"] then
    result:insert(line("目　录", graduate_degree and "Graduate TOC Heading" or "Thesis Contents Heading"))
    local depth = tonumber(stringify(meta["toc-depth"] or PANDOC_WRITER_OPTIONS.toc_depth or "3")) or 3
    assert(depth >= 1 and depth <= 9 and depth % 1 == 0, "ZUFE Thesis DOCX: toc-depth must be 1..9")
    result:insert(pandoc.Div({}, pandoc.Attr("zufe-word-toc", {}, {["toc-depth"] = tostring(depth)})))
  end
  if zufe["has-abstract"] or zufe["docx-toc"] then
    result:insert(pandoc.RawBlock("openxml", '<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>'
      .. '<w:rPr><w:sz w:val="2"/></w:rPr>' .. text_section(graduate_degree, true) .. '</w:pPr></w:p>'))
  end
  result:extend(doc.blocks)
  if zufe.conclusion then
    result:insert(heading(zufe["conclusion-title"], "zufe-conclusion"))
    result:extend(zufe.conclusion)
  end
  if meta.bibliography or meta.references then
    result:insert(heading("参考文献", "zufe-bibliography"))
    result:insert(pandoc.Div({}, pandoc.Attr("refs")))
    meta["reference-section-title"] = nil
  end
  for index, appendix in ipairs(zufe.appendices) do
    assert(index <= 26, "ZUFE Thesis DOCX: at most 26 appendices are supported")
    local letter = string.char(64 + index)
    local title = pandoc.Inlines({pandoc.Str("附录" .. letter .. "　")})
    title:extend(inline(appendix.title))
    result:insert(pandoc.Header(1, title, pandoc.Attr("zufe-appendix-" .. letter, {}, {["zufe-appendix"] = letter})))
    local function mark(element)
      element.attributes["zufe-appendix"] = letter
      return element
    end
    local content = pandoc.Pandoc(appendix.content):walk({Header = mark})
    result:extend(content.blocks)
  end
  local acknowledgements = not zufe.anonymous and (stringify(zufe.degree) ~= "bachelor" or stringify(zufe["report-style"]) == "0")
  if zufe.acknowledgements and acknowledgements then
    result:insert(heading(zufe["acknowledgements-title"], "zufe-acknowledgements"))
    result:extend(zufe.acknowledgements)
  end
  if stringify(zufe.degree) ~= "bachelor" then
    meta["zufe-back-cover"] = pandoc.MetaBlocks(graduate.back(line, zufe.anonymous))
    meta["zufe-back-section"] = pandoc.MetaBlocks({pandoc.RawBlock("openxml", '<w:sectPr><w:headerReference w:type="default" r:id="rIdZufeReviewHeader"/><w:footerReference w:type="default" r:id="rIdZufeReviewFooter"/><w:type w:val="nextPage"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1701" w:right="1701" w:bottom="1134" w:left="1701" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>')})
  end
  review_pages(meta, directory, review)
  -- The cover is authored above; suppress Pandoc's generic title block and metadata leakage.
  meta.title, meta.subtitle, meta.author, meta.authors, meta.date = nil, nil, nil, nil, nil
  -- The extracted sections now live in the body. Keeping copies in metadata
  -- would walk/code-number them twice and leak omitted acknowledgement text.
  meta.zufe = nil
  doc = latex.convert(pandoc.Pandoc(result, meta))
  if graduate_degree and doc.meta.csl and (doc.meta.references or doc.meta.bibliography) then
    local style = stringify(doc.meta.csl)
    local installed = pandoc.path.join({directory, "gb7714-2015-numeric.csl"})
    local cwd = pandoc.system.get_working_directory()
    if pandoc.path.make_relative(style, cwd, true) == pandoc.path.make_relative(installed, cwd, true) then
      doc.meta.csl = pandoc.MetaString(pandoc.path.join({pandoc.path.directory(style), "graduate-gb7714-2015-numeric.csl"}))
      graduate.bibliography(doc)
    end
  end
  return doc:walk({Math = check_math, Image = image_for_word})
end
