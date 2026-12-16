-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Use the same compiler, fonts, config and page definitions as the main file.
local path, system = pandoc.path, pandoc.system

return function(directory, destination, source, review)
  system.with_temporary_directory("zufe-review-", function(tmp)
    local file = path.join({tmp, "review.pdf"})
    local args = {"typst", "compile", "--input", "zufe-output=review",
      "--font-path", path.join({directory, "zufe-quarto-assets", "fonts"})}
    local fonts = os.getenv("TYPST_FONT_PATHS")
    if fonts and fonts ~= "" then
      table.insert(args, "--font-path")
      table.insert(args, fonts)
    end
    table.insert(args, "-")
    table.insert(args, file)
    system.with_working_directory(directory, function()
      pandoc.pipe("quarto", args, source)
    end)
    review.publish(destination, system.read_file(file))
  end)
end
