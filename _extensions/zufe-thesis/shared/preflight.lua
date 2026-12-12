-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Check before Quarto turns the same target into LaTeX labels or Word bookmarks.
local thesis = dofile(pandoc.path.join({pandoc.path.directory(PANDOC_SCRIPT_FILE), "thesis.lua"}))
local seen = {}
local function register(id)
  if not id or id == "" then return end
  assert(not seen[id], "ZUFE Thesis: duplicate identifier #" .. id ..
    ". Use a unique label for each heading, figure, table and equation.")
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

return {{Pandoc = thesis.preflight}, {Header = target, FloatRefTarget = target, Inlines = equations}}
