-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Graduate cover, declarations, bilingual title pages and outside back cover.
local graduate = {}

-- Citeproc accepts formatted CSL journal names. Keep the title of a Chinese
-- journal and the publisher of a book in roman type.
function graduate.bibliography(doc)
  local references = pandoc.utils.references(doc)
  local changed = false
  for _, ref in ipairs(references) do
    local journal = ref["container-title"]
    if journal and (ref.type == "article-journal" or ref.type == "article-magazine") then
      local lang = pandoc.text.lower(pandoc.utils.stringify(ref.language or ""))
      -- Untagged BibTeX entries use the script of the article title, as in the
      -- PDF bibliography. Curly quotes and dashes do not change its language.
      local title = pandoc.utils.stringify(ref.title or journal)
      local latin, other_script = false, false
      for _, code in utf8.codes(title) do
        if code < 128 then
          latin = latin or string.char(code):match("%a") ~= nil
        elseif code >= 0x00c0 and code <= 0x024f then
          latin = true
        elseif code > 0x00bf and not (code >= 0x2000 and code <= 0x206f)
            and not (code >= 0x0300 and code <= 0x036f) then
          other_script = true
        end
      end
      if lang == "english" or lang == "en" or lang:match("^en%-")
          or (lang == "" and latin and not other_script) then
        if #journal ~= 1 or journal[1].t ~= "Emph" then
          ref["container-title"] = pandoc.Inlines({pandoc.Emph(journal)})
          changed = true
        end
      end
    end
  end
  if changed then doc.meta.references = pandoc.MetaList(references) end
end

local function spacer(points)
  return pandoc.RawBlock("openxml", ('<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="%d" w:lineRule="exact"/><w:rPr><w:sz w:val="2"/></w:rPr></w:pPr></w:p>'):format(points * 20))
end

local function logo(directory, degree, name, dimensions)
  local asset = pandoc.path.join({directory, "../pdf/zufe-quarto-assets/InitFile", degree, name .. ".png"})
  local src = "zufe-cover-" .. name .. ".png"
  pandoc.mediabag.insert(src, "image/png", pandoc.system.read_file(asset))
  return pandoc.Image({}, src, "", pandoc.Attr("", {}, dimensions))
end

local function identification(result, code, line)
  -- Keep the two labels and their values on the same column axes.
  local function raw(xml) result:insert(pandoc.RawBlock("openxml", xml)) end
  raw('<w:tbl><w:tblPr><w:tblW w:w="2890" w:type="dxa"/><w:jc w:val="right"/><w:tblLayout w:type="fixed"/><w:tblCaption w:val="Graduate school code"/></w:tblPr><w:tblGrid><w:gridCol w:w="1510"/><w:gridCol w:w="1380"/></w:tblGrid>')
  for _, field in ipairs({{"学校代码：", code}, {"密　　级：", " "}}) do
    raw('<w:tr><w:trPr><w:trHeight w:val="680" w:hRule="atLeast"/></w:trPr><w:tc><w:tcPr><w:tcW w:w="1510" w:type="dxa"/></w:tcPr>')
    result:insert(line(field[1], "Graduate Code"))
    raw('</w:tc><w:tc><w:tcPr><w:tcW w:w="1380" w:type="dxa"/></w:tcPr>')
    result:insert(line(field[2], "Graduate Code"))
    raw('</w:tc></w:tr>')
  end
  raw('</w:tbl>')
end

local function cover_table(result, meta, zufe, line)
  local function raw(xml) result:insert(pandoc.RawBlock("openxml", xml)) end
  raw('<w:tbl><w:tblPr><w:tblW w:w="6240" w:type="dxa"/><w:jc w:val="center"/><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar><w:tblCaption w:val="Graduate cover fields"/></w:tblPr><w:tblGrid><w:gridCol w:w="1440"/><w:gridCol w:w="4800"/></w:tblGrid>')
  local fields = {{"论文题目", meta.title}, {"作者姓名", zufe.author}, {"作者学号", zufe["student-id"]}, {"专　　业", zufe.major},
                  {"所在学院", zufe.department}, {"指导教师", zufe.supervisor}, {"完成日期", zufe.date}}
  for i, field in ipairs(fields) do
    -- Leave room above the section break for the title and subtitle to wrap.
    raw('<w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="800" w:hRule="atLeast"/></w:trPr><w:tc><w:tcPr><w:tcW w:w="1440" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>')
    result:insert(line(field[1], "Graduate Field Label"))
    raw('</w:tc><w:tc><w:tcPr><w:tcW w:w="4800" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>')
    local value = zufe.anonymous and i > 1 and i < #fields and "匿名" or field[2]
    result:insert(line(value, i == 1 and zufe.subtitle and "Graduate Cover Title" or "Graduate Field Value"))
    if i == 1 and zufe.subtitle then
      result:insert(line(zufe.subtitle, "Graduate Cover Subtitle"))
    end
    raw('</w:tc></w:tr>')
  end
  raw('</w:tbl>')
end

function graduate.front(meta, zufe, name, line, section_break, page_break, directory)
  local result = pandoc.Blocks({})
  local degree = pandoc.utils.stringify(zufe.degree)
  local school = zufe.anonymous and "XX大学" or "浙江财经大学"
  local english = degree == "master" and "MASTER DISSERTATION" or "DOCTOR DISSERTATION"
  identification(result, zufe.anonymous and "XXXXX" or "11482", line)
  local images = pandoc.Inlines({logo(directory, degree, zufe.anonymous and "anonyEmblem" or "emblem", {height = "20mm"})})
  if not zufe.anonymous then
    images:insert(pandoc.Str("　　 "))
    images:insert(logo(directory, degree, "schoolName", {width = "79mm"}))
  end
  result:insert(line(images, "Graduate Logo"))
  result:insert(line(zufe.anonymous and "XX UNIVERSITY" or "ZHEJIANG UNIVERSITY OF FINANCE AND ECONOMICS", "Graduate English Label"))
  result:insert(line(name .. "学位论文", "Graduate Degree"))
  result:insert(line(english, "Graduate English Label"))
  result:insert(spacer(45))
  cover_table(result, meta, zufe, line)
  result:insert(section_break(false, nil, true))

  if not zufe.anonymous then
    result:insert(line(school .. name .. "研究生学位论文原创性声明", "Graduate Statement Title"))
    result:insert(line("本人郑重声明：", "Graduate Salutation"))
    result:insert(line("此处所提交的" .. name .. "学位论文是本人在导师指导下，在" .. school .. "攻读" .. name .. "学位期间独立进行研究所取得的成果。据本人所知，论文中除已注明部分外，不包含他人已发表或撰写过的研究成果，对本文的研究工作做出重要贡献的个人和集体均已注明。本声明的法律结果将完全由本人承担。", "Graduate Statement"))
    local author = "作者签名：　　　　　　　　　日期：　　年　　月　　日"
    result:insert(line(author, "Graduate Signature"))
    result:insert(spacer(60))
    result:insert(line(school .. name .. "研究生学位论文使用授权书", "Graduate Statement Title"))
    result:insert(line("本论文系本人在" .. school .. "攻读" .. name .. "学位期间在导师指导下完成的" .. name .. "学位论文。本论文的研究成果归" .. school .. "所有，本论文的研究内容不得以其他单位的名义发表。本人完全了解" .. school .. "关于保存、使用学位论文的规定，同意学校保留并向有关部门送交论文的复印件和电子版本，允许论文被查阅和借阅。本人授权" .. school .. "，可以采用影印、缩印或其他复制手段保存论文，可以公布论文的全部或部分内容。", "Graduate Statement"))
    result:insert(line(author, "Graduate Signature"))
    result:insert(line("经审查，确认该论文已符合" .. school .. name .. "学位论文的要求。", "Graduate Statement"))
    result:insert(line("导师签名：　　　　　　　　　日期：　　年　　月　　日", "Graduate Signature"))

  end

  for _, lang in ipairs({"cn", "en"}) do
    local chinese = lang == "cn"
    if not zufe.anonymous or not chinese then result:insert(page_break()) end
    result:insert(spacer(60))
    result:insert(line(chinese and name .. "学位论文" or english, chinese and "Graduate Title CN" or "Graduate Title EN"))
    result:insert(spacer(chinese and 87 or 111))
    -- Use the title area's minimum height as the date anchor. A longer title
    -- consumes the whitespace inside this cell before pushing the date down.
    result:insert(pandoc.RawBlock("openxml", '<w:tbl><w:tblPr><w:tblW w:w="8504" w:type="dxa"/><w:jc w:val="center"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid><w:gridCol w:w="8504"/></w:tblGrid><w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="' .. (chinese and "7520" or "7680") .. '" w:hRule="atLeast"/></w:trPr><w:tc><w:tcPr><w:tcW w:w="8504" w:type="dxa"/><w:vAlign w:val="top"/></w:tcPr>'))
    result:insert(line(chinese and meta.title or zufe["title-en"], chinese and "Graduate Title CN" or "Graduate Title EN"))
    local subtitle = zufe[chinese and "subtitle" or "subtitle-en"]
    if subtitle then
      local text = pandoc.Inlines({pandoc.Str("——")})
      text:extend(subtitle)
      result:insert(line(text, chinese and "Graduate Subtitle CN" or "Graduate Subtitle EN"))
    end
    if degree == "doctor" and chinese and not zufe.anonymous then
      local members = pandoc.Inlines({pandoc.Str("答辩组成员：")})
      for i, member in ipairs(zufe["defense-committee"] or {}) do
        if i > 1 then members:insert(pandoc.Str("、")) end
        members:extend(member)
      end
      result:insert(line(members, "Graduate Committee"))
    end
    result:insert(pandoc.RawBlock("openxml", "</w:tc></w:tr></w:tbl>"))
    result:insert(line(chinese and zufe.date or zufe["date-en"], chinese and "Graduate Date CN" or "Graduate Date EN"))
  end
  result:insert(section_break(false, nil, true))
  return result
end

function graduate.back(line, anonymous)
  if anonymous then return pandoc.Blocks({spacer(1)}) end
  local blocks = pandoc.Blocks({spacer(484), line("浙　江　财　经　大　学", "Graduate Back Name")})
  for _, text in ipairs({"地址：中国杭州市下沙高教园区学源街18号", "邮编：310018", "电话：0571-86735317", "网址：https://gs.zufe.edu.cn"}) do
    blocks:insert(line(text, "Graduate Contact"))
  end
  return blocks
end

return graduate
