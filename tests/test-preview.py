"""Exercise the real preview on loopback without touching the user's manuscript."""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
from io import BytesIO
from pathlib import Path
from unicodedata import normalize
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
http = build_opener(ProxyHandler({}))


def check(project: Path) -> None:
    for folder in ("_extensions", "preview"):
        shutil.copytree(ROOT / folder, project / folder)
    shutil.copyfile(ROOT / "_quarto.yml", project / "_quarto.yml")
    (project / "index.qmd").write_text("""---
title: 论文预览
author: 示例作者
date: 2026-01-01
zufe-thesis:
  degree: bachelor
  review-form: separate
---

{{< include article/body.qmd >}}
""", encoding="utf-8")
    (project / "article").mkdir()
    chapter = project / "article/body.qmd"
    source = "# 第一章 {#sec-demo}\n\n甲地的样本来自多轮调查。\n"
    source += "\n```{=latex}\n\\lstinputlisting[style=Python]{external.py}\n```\n"
    source += "\n$$\n\\frac{1}{n} + x^2\n$$ {#eq-test}\n"
    (project / "external.py").write_text("raise RuntimeError('do not execute')\n", encoding="utf-8")
    chapter.write_text(source, encoding="utf-8")
    (project / "_output").mkdir()
    protected = ["index.typ", "_output/index.pdf", "_output/index-review.pdf"]
    for path in protected:
        (project / path).write_bytes(b"existing work")

    log = project / "preview.log"
    editor = os.name == "posix"
    session = project / "quarto.log" if editor else log
    env = dict(os.environ, PWD=str(project))
    command = ["quarto", "run", "preview/live.ts"]
    if editor:
        settings = json.loads((ROOT / ".vscode/settings.json").read_text(encoding="utf-8"))
        cli = project / settings["quarto.path"]
        paths = subprocess.check_output([cli, "--paths"], cwd=project, text=True).splitlines()
        assert Path(paths[0]) == cli.parent
        env["PATH"] = paths[0] + os.pathsep + env["PATH"]
        subprocess.run([cli.parent / "tools/pandoc", "--version"], cwd=project, env=env,
                       check=True, stdout=subprocess.DEVNULL)
        session.touch()
        token = str(uuid4())
        env.update(QUARTO_LOG=str(session), QUARTO_RENDER_TOKEN=token)
        command = ["quarto", "preview", str(chapter), "--no-browser", "--no-watch-inputs"]

    def wait(read):
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline and process.poll() is None:
            value = read()
            if value:
                return value
            time.sleep(.02)
        raise AssertionError(log.read_text(encoding="utf-8"))

    def get(path, expected=200):
        try:
            response = http.open(urljoin(url, path), timeout=5)
        except HTTPError as error:
            response = error
        with response:
            assert response.status == expected, (path, response.status)
            return response.read()

    def ready():
        current = json.loads(get("state"))
        if not current["status"] and current["generation"] > generation:
            return current["generation"]

    def read_pdf():
        pdf = PdfReader(BytesIO(get("index.pdf")))
        return [normalize("NFKC", "".join(page.extract_text().split())) for page in pdf.pages]

    with log.open("wb") as output:
        process = subprocess.Popen(command, cwd=project, env=env,
                                   start_new_session=True, stdout=output, stderr=subprocess.STDOUT)
    try:
        pattern = r"http://127\.0\.0\.1:\d+/[a-f0-9-]+/web/viewer\.html"
        url = wait(lambda: re.search(pattern, session.read_text(encoding="utf-8")))[0]
        assert b"PDFViewerApplication" in get("") and get("../build/pdf.js")
        for path in ("/web/state", "../state", "index.qmd", "../index.qmd", "../article/body.qmd", "external.py"):
            get(path, 404)
        generation = 0
        generation = wait(ready)
        pages = read_pdf()
        assert len(pages) > 1 and "甲地" in pages[-1] and "1n+" in pages[-1]
        if editor:
            def request(path, fmt="zufe-thesis-pdf"):
                return "/" + token + "?" + urlencode({"path": path, "format": fmt})

            assert get(request(project / "index.qmd")) == get(request(chapter)) == b"rendered"
            assert session.read_text(encoding="utf-8").count("Output created: index.pdf") == 3
            get(request(project.parent / "other.qmd"), 409)
            get(request(chapter, "html"), 409)

        # Change one glyph at a time and then restore it. Compare the extracted
        # formula and prose, as a new PDF generation alone can still be stale.
        for char, number in [("乙", "1"), ("丙", "1"), ("乙", "1"), ("乙", "2"), ("乙", "1")]:
            start = time.monotonic()
            text = source.replace("甲", char).replace("{1}", "{" + number + "}")
            chapter.write_text(text, encoding="utf-8")
            generation = wait(ready)
            updated = read_pdf()
            print(f"正文 {char}、分子 {number} 保存至读到 PDF 用时 {round(1000 * (time.monotonic() - start))} ms")
            expected = pages[-1].replace("甲地", char + "地").replace("1n+", number + "n+")
            assert updated == [*pages[:-1], expected]
        assert log.read_text(encoding="utf-8").count("增量") >= 5
        entry = project / "index.qmd"
        original = entry.read_text(encoding="utf-8")
        for author in ("更新作者", "李同学"):
            entry.write_text(original.replace("示例作者", author), encoding="utf-8")
            generation = wait(ready)
            cover = read_pdf()[0]
            assert author in cover and "示例作者" not in cover
        assert log.read_text(encoding="utf-8").count("增量") >= 7
        # Keep the cover and the last equation/prose edits across block changes.
        heading = text.replace("第一章", "研究引言")
        chapter.write_text(heading, encoding="utf-8")
        generation = wait(ready)
        assert "研究引言" in read_pdf()[-1]
        extended = heading.replace("多轮调查。", "多轮调查。\n\n新段落用于测试。")
        for content in (extended, heading):
            chapter.write_text(content, encoding="utf-8")
            generation = wait(ready)
            body = read_pdf()[-1]
            assert ("新段落" in body) == (content == extended)
        assert log.read_text(encoding="utf-8").count("增量") >= 10
        inline = extended.replace("新段落用于测试。", "新段落包含 $x + 2$。")
        for content in (inline, inline.replace("x + 2", "x + 3"), heading):
            chapter.write_text(content, encoding="utf-8")
            generation = wait(ready)
            body = read_pdf()[-1]
            assert ("新段落包含" in body) == (content != heading)
            if content != heading:
                assert ("x+2" if "x + 2" in content else "x+3") in body
        assert log.read_text(encoding="utf-8").count("增量") >= 13
        # A fresh Quarto pass must see previous edits and resolve metadata in the body.
        chapter.write_text(heading + "\n作者为 {{< meta author >}}。\n", encoding="utf-8")
        generation = wait(ready)
        assert "作者为李同学" in read_pdf()[-1]
        entry.write_text(original.replace("示例作者", "王同学"), encoding="utf-8")
        generation = wait(ready)
        cover, *_, body = read_pdf()
        assert "王同学" in cover and "作者为王同学" in body and "李同学" not in body
        assert "研究引言" in body and "乙地" in body
        # Recover from preflight errors and two separate broken Typst drafts.
        broken = "```{=typst}\n#missingVariable\n```"
        for i, invalid in enumerate(("## 重复 {#sec-demo}", broken, broken)):
            chapter.write_text(source + f"\n{invalid}\n", encoding="utf-8")
            wait(lambda: "失败" in json.loads(get("state"))["status"])
            assert json.loads(get("state"))["generation"] == 0
            get("index.pdf", 404)
            chapter.write_text(source + f"\n## 下一节{i}\n", encoding="utf-8")
            generation = wait(ready)
            assert f"下一节{i}" in read_pdf()[-1]
        # If Tinymist was available, both broken drafts must reach it.
        switches = log.read_text(encoding="utf-8").count("切换到 Quarto 内置 Typst")
        if Path("/opt/zufe/editor/tinymist").is_file() and not env.get("QUARTO_TYPST"):
            assert switches == 2, "Bundled Tinymist did not recover"
            # Stop only this preview's server. The next save must still reach the PDF.
            pid = int(subprocess.check_output(["pgrep", "-s", str(process.pid), "-x", "tinymist"]))
            os.kill(pid, signal.SIGTERM)
            wait(lambda: not Path(f"/proc/{pid}").exists())
            chapter.write_text(source.replace("甲地", "丁地"), encoding="utf-8")
            generation = wait(ready)
            assert "丁地" in read_pdf()[-1]
            assert log.read_text(encoding="utf-8").count("切换到 Quarto 内置 Typst") == switches + 1
        else:
            assert switches in (0, 2)
        if editor:
            assert get("/4231F431-58D3-4320-9713-994558E4CC45") == b"stopped"
            assert process.wait(timeout=15) == 0
        for path in protected:
            assert (project / path).read_bytes() == b"existing work"
    finally:
        if process.poll() is None:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGINT)
            else:
                process.terminate()
            process.wait(timeout=15)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        check(Path(temp).resolve())
