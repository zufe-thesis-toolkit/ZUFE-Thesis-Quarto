-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Check project fonts and stale copies from pre-Typst releases.
local names = {"simsun.ttf", "simsun.ttc", "simhei.ttf", "simkai.ttf", "simfang.ttf",
               "simli.ttf", "times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"}

local function open_font(directory, name)
  return io.open(pandoc.path.join({directory, "zufe-quarto-assets", "fonts", name}), "rb")
end

local function identical(a, b)
  while true do
    local left, right = a:read(65536), b:read(65536)
    if left ~= right then return false end
    if not left then return true end
  end
end

-- Typst warns about a missing family but can still export a substituted face.
-- Check the same font inventory once per formal export, outside the live loop.
local function require_fonts(directory, thesis)
  local _, out, err = pandoc.system.command("quarto", {"typst", "fonts", "--font-path",
    pandoc.path.join({directory, "zufe-quarto-assets", "fonts"})})
  local available, missing = {}, {}
  for face in (out .. "\n" .. err):gmatch("[^\r\n]+") do available[face] = true end
  for _, face in ipairs({"SimSun", "SimHei", "KaiTi", "FangSong", "LiSu", "Times New Roman",
    "Latin Modern Math", "Latin Modern Mono 9", "Latin Modern Mono 12", "Latin Modern Sans"}) do
    if not available[face] then missing[#missing + 1] = face end
  end
  if #missing > 0 then
    thesis.fail("missing fonts: " .. table.concat(missing, ", "), "FONTS",
      "请使用模板容器，或把缺少的字体放入扩展的 pdf/zufe-quarto-assets/fonts/。")
  end
end

return function(pdf_dir, input_dir, thesis)
  if thesis and os.getenv("ZUFE_PREVIEW") ~= "1" then require_fonts(pdf_dir, thesis) end
  local has_source, extra, changed = false, {}, {}
  for _, name in ipairs(names) do
    local source = open_font(pdf_dir, name)
    local copy = open_font(input_dir, name)
    if copy and not source then
      table.insert(extra, name)
    elseif copy and not identical(source, copy) then
      table.insert(changed, name)
    end
    if source then
      has_source = true
      source:close()
    end
    if copy then copy:close() end
  end
  if not has_source and #extra == 0 then return end
  local lines = {"[ZUFE-FONTS] PDF 优先读取项目字体，缺少的字形从系统查找。"}
  if has_source then table.insert(lines, "扩展的 pdf/zufe-quarto-assets/fonts/ 中有自备字体。") end
  if #extra > 0 or #changed > 0 then
    table.insert(lines, "渲染前请核对入口文件旁的 zufe-quarto-assets/fonts/，先备份再处理。")
    if #extra > 0 then table.insert(lines, "旧目录中的文件不会被加载：" .. table.concat(extra, "、")) end
    if #changed > 0 then table.insert(lines, "与扩展中同名文件内容不同：" .. table.concat(changed, "、")) end
  end
  return table.concat(lines, "\n  ")
end
