-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Quarto hides non-matching blocks before normal filters run. Restore the saved
-- node for the PDF alias, then let Quarto evaluate any other conditions.
local function for_pdf(block)
  local restore = false
  for _, key in ipairs({"when-format", "unless-format"}) do
    for i, value in ipairs(block.condition[key] or {}) do
      if value == "pdf" then
        block.condition[key][i] = "typst"
        restore = true
      end
    end
  end
  if restore then
    block.node = block.original_node:clone()
    return block
  end
end

local function inline(span)
  for _, key in ipairs({"when-format", "unless-format"}) do
    if span.attributes[key] == "pdf" then span.attributes[key] = "typst" end
  end
  return span
end

return {{ConditionalBlock = for_pdf, Span = inline}}
