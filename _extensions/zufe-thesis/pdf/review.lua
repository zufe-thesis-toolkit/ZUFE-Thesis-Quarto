-- SPDX-License-Identifier: AGPL-3.0-or-later
local path, system = pandoc.path, pandoc.system
local stringify = pandoc.utils.stringify
local forms = "zufe-quarto-assets/review/forms.tex"

local function field(value)
  -- Flatten title line breaks and formatting for the printed cell. Let Pandoc
  -- escape literal TeX metacharacters, including backslashes in student input.
  local text = stringify(value or ""):gsub("[ \t\r\n]+", " ")
  return pandoc.write(pandoc.Pandoc({pandoc.Plain({pandoc.Str(text)})}), "latex",
    {wrap_text = "none"})
end

local function form_command(meta, kind)
  local zufe = meta.zufe
  local values = {kind, field(meta.title), "", "", "", "", ""}
  if kind == "master" or kind == "doctor" then
    values[7] = field(zufe.major)
  else
    values[3], values[6] = field(zufe.department), field(zufe.author)
    if kind == "bachelor" then
      values[4], values[5] = field(zufe.class), field(zufe["student-id"])
    end
  end
  return "\\zufeReviewForm{" .. table.concat(values, "}{") .. "}"
end

local function standalone(meta, directory, command)
  local zufe = meta.zufe
  return system.with_temporary_directory("zufe-review-", function(tmp)
    local source = table.concat({
      "\\documentclass[" .. stringify(zufe.degree) .. ",noprovenance]{zufe-quarto}",
      "\\newcommand{\\reportStyle}{" .. stringify(zufe["report-style"]) .. "}",
      "\\input{" .. forms .. "}", "\\begin{document}", command, "\\end{document}",
    }, "\n")
    local tex = path.join({tmp, "review.tex"})
    system.write_file(tex, source)
    system.with_working_directory(directory, function()
      pandoc.pipe("xelatex", {"-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode",
        "-no-mktex=tfm", "-output-directory=" .. tmp, tex}, "")
    end)
    return system.read_file(path.join({tmp, "review.pdf"}))
  end)
end

return function(meta, directory, review, execution_format)
  local mode, destination = review.resolve(meta, "pdf", execution_format)
  if mode == "none" then return meta end
  local command = form_command(meta, review.kind(meta.zufe))
  if mode == "separate" then
    review.publish(destination, standalone(meta, directory, command))
  else
    meta.zufe["review-pages"] = pandoc.MetaBlocks({pandoc.RawBlock("latex", command)})
  end
  return meta
end
