-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Match the file names checked by \zufe@font in zufe-quarto.cls.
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

-- Quarto copies format resources after this filter. A previous render may
-- have left files next to the entry document even after the source was moved.
return function(pdf_dir, input_dir)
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
    if #extra > 0 then table.insert(lines, "仅生成目录中存在的字体可能继续生效：" .. table.concat(extra, "、")) end
    if #changed > 0 then table.insert(lines, "与扩展中同名文件内容不同：" .. table.concat(changed, "、")) end
  end
  return table.concat(lines, "\n  ")
end
