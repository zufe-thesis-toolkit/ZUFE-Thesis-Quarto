"""Import a stable Typst release. Only maintainers and Actions run this script."""

import argparse
import hashlib
import io
import json
import re
import stat
import subprocess
import zipfile
from pathlib import Path

REPO = "zufe-thesis-toolkit/ZUFE-Thesis-Typst"
ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "_extensions/zufe-thesis/pdf/zufe-typst"
PACKAGE = "zufe-thesis-typst.zip"
TAG = r"v(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
PIN = re.compile(rf"ZUFE-Thesis-Typst ({TAG})\]\(https://github.com/{REPO}/tree/([a-f0-9]{{40}})/\.zufe\)")
LOGOS = ("schoolLogo.png", "anonyLogo.png", "emblem.png", "schoolName.png")


def require(ok, message: str) -> None:
    if not ok:
        raise ValueError(message)


def api(path: str, accept="application/vnd.github+json") -> bytes:
    return subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}", "-H", f"Accept: {accept}"])


def latest() -> tuple[str, str, str, int]:
    release = json.loads(api("releases/latest"))
    tag = release["tag_name"]
    require(not release["draft"] and not release["prerelease"] and re.fullmatch(TAG, tag),
            "Expected a stable vX.Y.Z release")
    asset, = (a for a in release["assets"] if a["name"] == PACKAGE)
    digest = asset["digest"]
    require(re.fullmatch(r"sha256:[a-f0-9]{64}", digest or ""), "Missing release asset SHA-256")
    commit = json.loads(api(f"commits/{tag}"))["sha"]  # Resolve lightweight and annotated tags.
    require(re.fullmatch(r"[a-f0-9]{40}", commit), "Invalid commit")
    return tag, commit, digest[7:], int(asset["id"])


def adapt(files: dict[str, bytes]) -> None:
    def replace(name, old, new, count=1):
        text = files[name].decode()
        require(text.count(old) == count, f"Check Quarto adaptation in {name}")
        files[name] = text.replace(old, new).encode()

    for name in ("bachelor", "graduate"):
        replace(f"src/pages/{name}.typ", "../../assets/school/", "../../../zufe-quarto-assets/InitFile/", 3)
    # Changing document properties invalidates every page in Typst's layout cache.
    replace("src/document.typ", "set document(title: config.title, author: if config.anonymous",
            '''let preview = "zufe-preview" in sys.inputs
  set document(title: if not preview { config.title }, author: if preview or config.anonymous''')
    replace("src/document.typ",
            ' { ("ZUFE-Thesis-Typst", "浙江财经大学学位论文", "https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Typst") }',
            ''' {
      let version = yaml("../../../_extension.yml").version
      ("ZUFE-Thesis-Quarto v" + str(version), "ZUFE-Thesis-Typst", "https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto")
    }''')
    replace("src/styles/math-layout.typ", r"请用 \\ 分行", "请用 aligned 环境分行")


def read_layout(data: bytes, layout: Path) -> dict[str, bytes]:
    # The tracked layout is the allowlist. Never unpack arbitrary paths from a private release.
    expected = {p.relative_to(layout).as_posix() for p in (layout / "src").rglob("*") if p.is_file()}
    expected.update({"lib.typ", "assets/review/sources.json", "SOURCES.md"})
    expected.update(f"assets/school/{name}" for name in LOGOS)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = [i for i in archive.infolist() if i.filename.startswith(".zufe/") and not i.is_dir()
                   and i.filename != ".zufe/compile.py"]
        names = {i.filename.removeprefix(".zufe/") for i in entries}
        require(names == expected and len(entries) == len(names), "Review changed or duplicate .zufe paths")
        require(all(not stat.S_ISLNK(i.external_attr >> 16) for i in entries), "Unexpected symlink")
        files = {name: archive.read(".zufe/" + name) for name in expected}
    notices = files.pop("SOURCES.md")
    for path in (layout / "LICENSE", layout.parent / "LICENSE"):
        require(path.read_bytes().strip() in notices, f"Review license change: {path}")
    for name in LOGOS:
        logo = layout.parent / "zufe-quarto-assets/InitFile" / name
        require(files[f"assets/school/{name}"] == logo.read_bytes(), f"Review artwork change: {name}")
    return files


def sync(layout: Path, check: Path | None = None, reference: Path | None = None) -> str | None:
    source = (layout / "SOURCES.md").read_text(encoding="utf-8")
    (old, sha), = PIN.findall(source)
    digest, = re.findall(r"`([a-f0-9]{64})`", source)
    tag = None
    if check:
        data = check.read_bytes()
    else:
        tag, commit, checksum, asset = latest()
        if tag == old:
            require((sha, digest) == (commit, checksum), "Upstream changed a pinned release")
            return
        require(tuple(map(int, tag[1:].split("."))) > tuple(map(int, old[1:].split("."))), "Refusing downgrade")
        data = api(f"releases/assets/{asset}", "application/octet-stream")
        source = source.replace(old, tag).replace(sha, commit).replace(digest, checksum)
        digest = checksum
    require(hashlib.sha256(data).hexdigest() == digest, "Release checksum mismatch")
    raw = read_layout(data, layout)
    files = {name: content for name, content in raw.items() if not name.startswith("assets/school/")}
    adapt(files)
    files["SOURCES.md"] = source.encode()
    changes = {layout / name: data for name, data in files.items() if (layout / name).read_bytes() != data}
    if check and changes:
        raise ValueError(f"Local layout differs: {next(iter(changes))}")
    if reference:
        reference.mkdir()
        for name, content in raw.items():
            dest = reference / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
    for path, content in changes.items():
        path.write_bytes(content)
    return tag


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, metavar="ZIP", help="verify the pinned release offline")
    parser.add_argument("--reference", type=Path, help="write the original layout for PDF comparison")
    args = parser.parse_args()
    if not args.check and subprocess.check_output(["git", "status", "--porcelain", "--", LAYOUT], cwd=ROOT):
        parser.error("Commit or stash local layout changes before syncing")
    if updated := sync(LAYOUT, args.check, args.reference):
        print(updated)
