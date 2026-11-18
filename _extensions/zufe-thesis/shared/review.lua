-- SPDX-License-Identifier: AGPL-3.0-or-later
local path, system = pandoc.path, pandoc.system
local stringify = pandoc.utils.stringify
local marker = "ZUFE-Thesis review "
local digest_pattern = "ZUFE%-Thesis review (%x+)"
local pdf_footer = "(\nstartxref%s+%d+%s+%%%%EOF%s*)$"

local function kind(zufe)
  local degree, report = stringify(zufe.degree), stringify(zufe["report-style"])
  if degree == "bachelor" and report ~= "0" then return "practice-" .. report end
  return degree
end

local function output_stem(ext, execution_format)
  local output = path.normalize(quarto.doc.output_file)
  if ext == "pdf" then
    -- Quarto's PDF writer passes Pandoc an intermediate .tex file. Its
    -- execution information retains a filename configured in YAML.
    local filename = (execution_format().pandoc or {})["output-file"]
    if filename then
      if filename:sub(-4) ~= ".pdf" then filename = filename .. ".pdf" end
      output = path.join({path.directory(output), filename})
    end
  elseif quarto.project.output_directory and quarto.project.directory then
    -- A YAML output-file may reach the Word writer as an absolute path in
    -- the source tree. Quarto moves the document to output-dir afterwards.
    local outdir = quarto.project.output_directory
    local relative = path.make_relative(output, quarto.project.directory, false)
    if path.is_relative(relative) and path.is_absolute(path.make_relative(output, outdir, false)) then
      output = path.join({outdir, relative})
    end
  end
  return path.split_extension(output)
end

-- Mark generated files without shifting PDF object offsets or changing DOCX
-- parts. The digest also protects sheets that a reviewer has since edited.
local function mark(bytes, ext)
  local stamp = marker .. pandoc.utils.sha1(bytes)
  if ext == ".pdf" then
    local marked, count = bytes:gsub(pdf_footer, function(trailer) return "\n% " .. stamp .. trailer end)
    assert(count == 1, "ZUFE Thesis: incomplete review form PDF")
    return marked
  end
  -- The new Word ZIP ends in an EOCD record with an empty archive comment.
  assert(bytes:sub(-22, -19) == "PK\5\6" and bytes:sub(-2) == "\0\0", "ZUFE Thesis: incomplete review form DOCX")
  return bytes:sub(1, -3) .. string.pack("<I2", #stamp) .. stamp
end

local function owned_sheet(destination)
  local file, err, errno = io.open(destination, "rb")
  if not file then
    assert(errno == 2, err)
    return nil
  end
  local size = assert(file:seek("end"))
  file:seek("set", math.max(0, size - 160))
  local tail = file:read("a") or ""
  file:close()
  local _, ext = path.split_extension(destination)
  local pattern = ext == ".pdf" and ("\n%% " .. digest_pattern .. pdf_footer) or (digest_pattern .. "$")
  local digest = tail:match(pattern)
  if not digest then return false end
  local bytes = system.read_file(destination)
  local original
  if ext == ".pdf" then
    original = bytes:gsub(pattern, "%2")
  else
    original = bytes:sub(1, -(#marker + #digest + 3)) .. "\0\0"
  end
  return pandoc.utils.sha1(original) == digest
end

local function resolve(meta, ext, execution_format)
  local mode = stringify(meta.zufe["review-form"])
  local destination = output_stem(ext, execution_format) .. "-review." .. ext
  if mode == "append" and meta.zufe.anonymous then
    mode = "separate"
    local format_name = ext == "pdf" and " PDF" or " Word 文档"
    io.stderr:write("[ZUFE Thesis] 为符合匿名要求，review-form: append 已自动按 separate 执行。评阅表单独保存为「"
      .. path.filename(destination) .. "」。盲审请只提交论文主" .. format_name .. "。\n")
  end
  local owned = owned_sheet(destination)
  if mode == "separate" then
    assert(owned ~= false, "ZUFE Thesis：请先将已有的评阅表改名或移走，再生成新表：" .. destination)
  elseif owned then
    system.remove(destination)
  end
  return mode, destination
end

local function publish(destination, bytes)
  local parent = path.directory(destination)
  local _, ext = path.split_extension(destination)
  system.make_directory(parent, true)
  system.with_temporary_directory(parent, ".zufe-review-", function(tmp)
    local file = path.join({tmp, "review" .. ext})
    system.write_file(file, mark(bytes, ext))
    assert(owned_sheet(destination) ~= false, "ZUFE Thesis：请先将已有的评阅表改名或移走，再生成新表：" .. destination)
    system.rename(file, destination)
  end)
end

return {kind = kind, resolve = resolve, publish = publish}
