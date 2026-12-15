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
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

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

    def wait(read):
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline and process.poll() is None:
            value = read()
            if value:
                return value
            time.sleep(.02)
        raise AssertionError(log.read_text(encoding="utf-8"))

    def get(path):
        with http.open(url + path, timeout=5) as response:
            return response.read()

    def ready():
        current = json.loads(get("state"))
        if not current["status"] and current["pages"] != pages:
            return current["pages"]

    with log.open("wb") as output:
        process = subprocess.Popen(["quarto", "run", "preview/live.ts"], cwd=project,
                                   start_new_session=True, stdout=output, stderr=subprocess.STDOUT)
    try:
        url = wait(lambda: re.search(r"http://127\.0\.0\.1:\d+/[a-f0-9-]+/", log.read_text(encoding="utf-8")))[0]
        assert b"<main>" in get("")
        for path in ("../state", "index.qmd", "article/body.qmd"):
            try:
                get(path)
            except HTTPError as exc:
                assert exc.code == 404
            else:
                raise AssertionError(path)
        pages = []
        pages = wait(ready)
        images = {}
        for char in "乙丙乙":
            start = time.monotonic()
            chapter.write_text(source.replace("甲", char), encoding="utf-8")
            updated = wait(ready)
            changed = [key for key in updated if key not in pages]
            assert len(updated) == len(pages) > 1 and len(changed) == 1, updated
            svg = get(updated[-1])
            print(f"预览保存至读到更新的 SVG 用时 {round(1000 * (time.monotonic() - start))} ms")
            assert b"<svg" in svg and images.setdefault(char, svg) == svg
            pages = updated
        assert images["乙"] != images["丙"]
        baseline = pages
        for number in ("2", "1"):
            start = time.monotonic()
            chapter.write_text(source.replace("甲", "乙").replace("{1}", "{" + number + "}"), encoding="utf-8")
            pages = wait(ready)
            print(f"单行公式保存至更新用时 {round(1000 * (time.monotonic() - start))} ms")
            assert (baseline == pages) == (number == "1")
        assert log.read_text(encoding="utf-8").count("增量") >= 5
        # A structural edit must run Quarto's preflight and clear stale pages.
        chapter.write_text(source + "\n## 重复 {#sec-demo}\n", encoding="utf-8")
        wait(lambda: "失败" in json.loads(get("state"))["status"])
        assert not json.loads(get("state"))["pages"]
        chapter.write_text(source + "\n## 下一节\n", encoding="utf-8")
        assert wait(ready)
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
        check(Path(temp))
