-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Check before Quarto turns the same target into Typst labels or Word bookmarks.
local thesis = dofile(pandoc.path.join({pandoc.path.directory(PANDOC_SCRIPT_FILE), "thesis.lua"}))
local seen = {}
local function register(id)
  if not id or id == "" then return end
  if seen[id] then
    thesis.fail("duplicate identifier #" .. id, "DUPLICATE",
      "请在全文搜索 #" .. id .. "，为每个对象设置唯一标识，再同步修改指向它的 @" .. id .. "。")
  end
  seen[id] = true
end

local function target(element)
  register(element.identifier)
end

-- Equation labels are still plain text immediately after display math here.
local function equations(inlines)
  for i, item in ipairs(inlines) do
    if item.t == "Math" and item.mathtype == "DisplayMath" then
      local next_item = inlines[i+1]
      if next_item and (next_item.t == "Space" or next_item.t == "SoftBreak") then
        next_item = inlines[i+2]
      end
      if next_item and next_item.t == "Str" then
        register(next_item.text:match("^{#(eq%-[^}]+)}$"))
      end
    end
  end
end

-- Match the thesis quote style without importing a package for callout boxes.
local labels = {note = "注记", warning = "警告", tip = "提示", important = "重要", caution = "注意"}
local function plain_callout(c)
  if FORMAT ~= "typst" then return end
  local body = quarto.utils.as_blocks(c.content)
  local title = c.title and quarto.utils.as_inlines(c.title) or labels[c.type]
  if title then body:insert(1, pandoc.Para(pandoc.Strong(title))) end
  return pandoc.Div({pandoc.BlockQuote(body)}, c.attr)
end

-- Word otherwise silently replaces a missing local picture with its caption.
-- Use Pandoc's own resource paths, but do not fetch any network resources here.
local checked = {}
local function check_image(image)
  local src = image.src
  if checked[src] or src:match("^%a[%w+%.%-]*:") or src:match("^//") then return end
  checked[src] = true
  if not pandoc.mediabag.lookup(src) and not pcall(pandoc.mediabag.fetch, src) then
    thesis.fail("missing image: " .. src, "IMAGE", "请检查本地图片是否存在，核对路径、大小写和扩展名。")
  end
end

return {{Pandoc = thesis.preflight},
  {Callout = plain_callout, Header = target, FloatRefTarget = target, Inlines = equations, Image = check_image}}
