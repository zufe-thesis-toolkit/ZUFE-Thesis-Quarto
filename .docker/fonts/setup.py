#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepare original thesis fonts in a private runtime volume, never in an image.

Bootstrap fetches pinned sources into a private runtime volume. It records
provenance without making any assertion of font licensing rights. A cache
manifest records exact bytes; verify detects later changes without any network.
Python 3.10+, standard library; the Times archive additionally needs cabextract.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
from http.client import HTTPException
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen

IDS = ("song", "hei", "kai", "fs", "li", "times", "times-bold", "times-italic", "times-bi")
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_EXTENSION = SCRIPT_DIR.parents[1] / "_extensions/zufe-thesis"
CORE_FONTS = {
    "times.ttf": "4e98adeff8ccc8ef4e3ece8d4547e288ff85fdc9c7ca711a4599c234874bbe86",
    "timesbd.ttf": "4357b63cef20c01661a53c5dae70ffd20cb4765503aaed6d38b17a57c5a90bff",
    "timesbi.ttf": "192e1b0d18e90334e999a99f8c32808d6a2e74b3698b8cd90c943c2249a46549",
    "timesi.ttf": "c25ae529b4cecdbca148b6ccb862ee0abad770af8b1fd29c8dba619d1b8da78a",
}


class SetupError(ValueError):
    """Font preparation could not meet the requested identity or integrity check."""


def asset(name: str) -> Path:
    adjacent = SCRIPT_DIR / name
    return adjacent if adjacent.is_file() else REPO_EXTENSION / name


def loader_module():
    spec = importlib.util.spec_from_file_location("zufe_fonts", asset("fonts.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_manifest(cache: Path) -> dict:
    path = cache / "manifest.json"
    if not path.exists():
        return {"schema_version": 1, "fonts": {}}
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("fonts"), dict):
        raise SetupError("Unsupported font cache manifest")
    for identity, row in manifest["fonts"].items():
        if (not isinstance(row, dict) or not isinstance(row.get("file"), str)
                or Path(row["file"]).name != row["file"]
                or row["file"] in ("", ".", "..")
                or not isinstance(row.get("sha256"), str)
                or not re.fullmatch(r"[a-f0-9]{64}", row["sha256"])):
            raise SetupError(f"Unexpected cache entry: {identity}")
    return manifest


def write_manifest(cache: Path, manifest: dict) -> None:
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache,
                                     prefix=".manifest-", delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    temporary.chmod(0o644)
    temporary.replace(cache / "manifest.json")


def verify(cache: Path, specs: dict, loader, *, require_complete: bool = True,
           expected_manifest: str | None = None) -> dict:
    """Check all recorded bytes and identities, and optionally require all nine faces."""
    if (cache / ".font-transaction").exists():
        raise SetupError("Unfinished font commit; run bootstrap to recover its verified journal")
    manifest = read_manifest(cache)
    if expected_manifest and sha256(cache / "manifest.json") != expected_manifest.lower():
        raise SetupError("Cache manifest SHA-256 differs from the expected snapshot")
    for identity, row in manifest["fonts"].items():
        check_font(cache / row["file"], identity, row, specs, loader)
    # 未登记的同名字族也可能被加载器选中，因此拒绝缓存内的额外字体文件。
    if any(path.is_symlink() for path in cache.rglob("*")):
        raise SetupError("Symlinks are not allowed inside a verified font cache")
    recorded = {row["file"] for row in manifest["fonts"].values()}
    unexpected = [str(path.relative_to(cache)) for path in cache.rglob("*")
                  if path.suffix.lower() in loader.SUFFIXES and str(path.relative_to(cache)) not in recorded]
    if unexpected:
        raise SetupError("Unrecorded fonts in cache: " + ", ".join(unexpected))
    missing = sorted(set(specs) - set(manifest["fonts"]))
    if missing and require_complete:
        raise SetupError("Missing original fonts: " + ", ".join(specs[key]["postscript_name"] for key in missing))
    return {"status": "incomplete" if missing else "verified", "missing": missing,
            "fonts": manifest["fonts"],
            "manifest_sha256": sha256(cache / "manifest.json") if (cache / "manifest.json").exists() else None}


@contextmanager
def mutation_lock(cache: Path):
    """Hold the process lock for one complete cache preparation or recovery."""
    cache.mkdir(parents=True, exist_ok=True)
    lock = cache / ".setup.lock"
    if lock.is_symlink():
        raise SetupError("Refusing font cache lock symlink")
    with lock.open("a+b") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def payload_name(identity: str) -> str:
    return hashlib.sha256(identity.encode()).hexdigest() + ".blob"


def check_font(path: Path, identity: str, row: dict, specs: dict, loader) -> None:
    if (identity not in specs or Path(row["file"]).suffix.lower() not in loader.SUFFIXES
            or path.is_symlink() or not path.is_file() or sha256(path) != row["sha256"]):
        raise SetupError("Missing, modified or unexpected font: " + identity)
    expected = specs[identity]["postscript_name"]
    if row.get("postscript_name") != expected or not any(
            face["face_index"] == row.get("face_index") and expected in face["postscript_names"]
            for face in loader.font_faces(path)):
        raise SetupError("Wrong internal font identity: " + identity)


def recover_commit(cache: Path, specs: dict, loader) -> None:
    """Roll forward only a complete, validated journal prepared by this tool."""
    transaction = cache / ".font-transaction"
    if not transaction.exists():
        return
    if transaction.is_symlink() or any(path.is_symlink() for path in transaction.rglob("*")):
        raise SetupError("Refusing font transaction symlink")
    journal = json.loads((transaction / "transaction.json").read_text())
    if journal.get("schema_version") != 1:
        raise SetupError("Unknown font transaction schema")
    target = read_manifest(transaction)
    previous = read_manifest(transaction / "previous")
    current_hash = sha256(cache / "manifest.json") if (cache / "manifest.json").exists() else None
    if current_hash not in (journal.get("previous_manifest_sha256"), sha256(transaction / "manifest.json")):
        raise SetupError("Font cache changed outside its pending transaction")
    prior_files = {row["file"]: row for row in previous["fonts"].values()}
    target_files = {row["file"] for row in target["fonts"].values()}
    # 所有暂存字形通过核验后才写入缓存，避免中断后接纳损坏的提交。
    for identity, row in target["fonts"].items():
        check_font(transaction / payload_name(identity), identity, row, specs, loader)
        destination = cache / row["file"]
        if destination.is_symlink():
            raise SetupError("Refusing font transaction destination symlink")
        if destination.exists():
            allowed = {row["sha256"], prior_files.get(row["file"], {}).get("sha256")}
            if sha256(destination) not in allowed:
                raise SetupError("Unknown font at transaction destination: " + row["file"])
    for path in cache.rglob("*"):
        if path.suffix.lower() in loader.SUFFIXES and str(path.relative_to(cache)) not in target_files | set(prior_files):
            raise SetupError("Unrecorded font outside pending transaction: " + str(path.relative_to(cache)))
    for identity, row in target["fonts"].items():
        destination = cache / row["file"]
        if destination.exists() and sha256(destination) == row["sha256"]:
            continue
        with tempfile.NamedTemporaryFile(dir=cache, prefix=".font-", delete=False) as stream:
            temporary = Path(stream.name)
            with (transaction / payload_name(identity)).open("rb") as source:
                shutil.copyfileobj(source, stream)
        temporary.chmod(0o644)
        temporary.replace(destination)
    write_manifest(cache, target)
    for filename, row in prior_files.items():
        obsolete = cache / filename
        if filename not in target_files and obsolete.exists():
            if obsolete.is_symlink() or sha256(obsolete) != row["sha256"]:
                raise SetupError("Refusing to delete changed prior font: " + filename)
            obsolete.unlink()
    # 先原子标记事务完成；清理中断不能使已提交缓存重新成为未完成事务。
    completed = Path(tempfile.mkdtemp(prefix=".font-completed-", dir=cache))
    transaction.replace(completed)
    shutil.rmtree(completed)


def install_fonts(source: Path, cache: Path, specs: dict, loader, *, origin: dict,
                 required: tuple[str, ...] = ()) -> dict:
    """Install validated source faces while the caller holds the cache lock.

    The journal preserves the previous manifest and all target payloads, so an
    interrupted commit can recover without trusting partially copied fonts.
    """
    source = source.resolve()
    selected, _ = loader.resolve({"fonts": specs}, source, system=False)
    if not selected:
        raise SetupError("No matching original thesis fonts found in the input directory")
    missing_required = set(required) - set(selected)
    if missing_required:
        raise SetupError("Source did not contain expected fonts: " + ", ".join(sorted(missing_required)))
    verify(cache, specs, loader, require_complete=False)
    previous = read_manifest(cache)
    target = json.loads(json.dumps(previous))
    for identity, row in selected.items():
        original = Path(row["path"])
        target["fonts"][identity] = {"file": original.name,
            "postscript_name": row["postscript_name"], "face_index": row["face_index"],
            "sha256": sha256(original), "origin": origin}
    filenames = [row["file"].casefold() for row in target["fonts"].values()]
    if len(filenames) != len(set(filenames)):
        raise SetupError("Imported filename collides with another selected font")
    with tempfile.TemporaryDirectory(prefix=".font-stage-", dir=cache) as directory:
        staging = Path(directory)
        for identity, row in target["fonts"].items():
            original = Path(selected[identity]["path"]) if identity in selected else cache / row["file"]
            destination = staging / payload_name(identity)
            shutil.copyfile(original, destination)
            check_font(destination, identity, row, specs, loader)
        write_manifest(staging, target)
        (staging / "previous").mkdir()
        write_manifest(staging / "previous", previous)
        (staging / "transaction.json").write_text(json.dumps({"schema_version": 1,
            "previous_manifest_sha256": sha256(cache / "manifest.json") if (cache / "manifest.json").exists() else None}))
        staging.rename(cache / ".font-transaction")
    recover_commit(cache, specs, loader)
    return verify(cache, specs, loader, require_complete=False)


def microsoft_font_host(host: str | None) -> bool:
    """Allow the Microsoft service and its HTTPS Microsoft CDN redirects."""
    return bool(host and (host == "microsoft.com" or host.endswith(".microsoft.com")))


def download_source(source: dict, directory: Path, *, microsoft: bool = False) -> Path:
    """Resume a fixed source, validating its complete size and SHA before use."""
    url = source["url"]
    expected = source["sha256"]
    parsed = urlparse(url)
    if parsed.scheme != "https" or (microsoft and not microsoft_font_host(parsed.hostname)):
        raise SetupError("Pinned downloads require HTTPS; Microsoft fonts must use microsoft.com")
    if not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise SetupError("Pinned source requires a SHA-256 checksum")
    filename = source.get("cache_filename", source["filename"])
    if Path(filename).name != filename or filename in ("", ".", ".."):
        raise SetupError("Unsafe source filename")
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / filename
    partial = directory / (filename + ".part")
    if destination.is_symlink() or partial.is_symlink():
        raise SetupError("Refusing download cache symlink")
    if destination.is_file():
        if destination.stat().st_size == source["bytes"] and sha256(destination) == expected:
            return destination
        raise SetupError(f"Cached source SHA-256 mismatch: {filename}; remove the damaged source before retrying")
    for attempt in range(3):
        offset = partial.stat().st_size if partial.exists() else 0
        if offset > source["bytes"]:
            partial.unlink()
            offset = 0
        if offset == source["bytes"]:
            break
        print(f"Downloading {filename}: {offset}/{source['bytes']} bytes (resumable)", file=sys.stderr, flush=True)
        request = Request(url, headers={"Range": f"bytes={offset}-"} if offset else {})
        try:
            with urlopen(request, timeout=60) as response:
                final = urlparse(response.url)
                if final.scheme != "https" or (microsoft and not microsoft_font_host(final.hostname)):
                    raise SetupError("Pinned source redirected outside its allowed HTTPS host")
                status = response.status
                if status == 206:
                    content_range = response.headers.get("Content-Range", "")
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
                    if not match or int(match[1]) != offset or int(match[3]) != source["bytes"]:
                        raise SetupError("Server returned an unexpected byte range")
                elif status == 200:
                    # CDN 忽略 Range 时从头写入，不能追加重复内容。
                    offset = 0
                else:
                    raise SetupError(f"Unexpected download HTTP status: {status}")
                last_report = time.monotonic()
                with partial.open("ab" if offset else "wb") as output:
                    while chunk := response.read(1024 * 1024):
                        output.write(chunk)
                        offset += len(chunk)
                        if time.monotonic() - last_report >= 15:
                            print(f"Downloading {filename}: {offset}/{source['bytes']} bytes", file=sys.stderr, flush=True)
                            last_report = time.monotonic()
            if partial.stat().st_size == source["bytes"]:
                break
        except (OSError, HTTPException) as error:
            if attempt == 2:
                raise SetupError(f"Download interrupted after three attempts: {filename}; retry to resume ({error})") from error
        if attempt < 2:
            print(f"Retrying {filename} from saved bytes (attempt {attempt + 2}/3)", file=sys.stderr, flush=True)
    if partial.stat().st_size != source["bytes"]:
        raise SetupError(f"Incomplete download: {filename}; retry bootstrap to resume")
    if sha256(partial) != expected:
        partial.unlink()
        raise SetupError(f"Source SHA-256 mismatch: {filename}; nothing was imported")
    partial.replace(destination)
    return destination


def extract_times(archive: Path, output: Path) -> None:
    """Extract the pinned Times package and verify all four unmodified payloads."""
    completed = subprocess.run(
        ["cabextract", "-q", "-d", str(output), str(archive)],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
    )
    if completed.returncode:
        raise SetupError(f"Times extraction failed:\n{completed.stdout[-4000:]}")
    names = {path.name.lower(): path for path in output.iterdir() if path.is_file()}
    for name, expected in CORE_FONTS.items():
        if name not in names or sha256(names[name]) != expected:
            raise SetupError(f"Corefonts payload SHA-256 mismatch: {name}")


def bootstrap(cache: Path, specs: dict, loader) -> dict:
    """Prepare missing faces, preserving complete caches and recovering interrupted commits.

    A complete cache is verified without writes or network access. Incomplete
    caches acquire one process lock for recovery, pinned downloads and commits.
    """
    if (not (cache / ".font-transaction").exists()
            and set(specs).issubset(read_manifest(cache)["fonts"])):
        return verify(cache, specs, loader)
    with mutation_lock(cache):
        recover_commit(cache, specs, loader)
        result = verify(cache, specs, loader, require_complete=False)
        if not result["missing"]:
            return result
        sources = json.loads((SCRIPT_DIR / "sources.json").read_text(encoding="utf-8"))
        media = cache / ".media"
        groups = (("song", ("song",)), ("hei", ("hei",)), ("kai", ("kai",)),
                  ("fs", ("fs",)), ("lisu", ("li",)), ("corefonts", IDS[5:]))
        for source_id, required in groups:
            if not set(required).intersection(result["missing"]):
                continue
            source = sources[source_id]
            path = download_source(source, media, microsoft=source.get("official_microsoft_source", False))
            # 下载缓存不使用字体后缀；只有正式提交的文件能被字体加载器发现。
            with tempfile.TemporaryDirectory(prefix="zufe-font-") as directory:
                staging = Path(directory)
                if source_id == "corefonts":
                    extract_times(path, staging)
                else:
                    shutil.copyfile(path, staging / source["filename"])
                result = install_fonts(staging, cache, specs, loader, origin=source, required=required)
            path.unlink()
        if media.is_dir() and not any(media.iterdir()):
            media.rmdir()
        return verify(cache, specs, loader)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(os.environ.get("ZUFE_FONT_DIR", "/fonts")))
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("status")
    commands.add_parser("bootstrap", help="Fetch missing fonts from pinned remote sources")
    check = commands.add_parser("verify")
    check.add_argument("--expect-manifest-sha256")
    args = parser.parse_args()
    try:
        loader = loader_module()
        specs = {identity: loader.FONT_FACES[identity] for identity in IDS}
        cache = args.cache.expanduser().resolve()
        if args.action in ("verify", "status"):
            result = verify(cache, specs, loader, require_complete=args.action == "verify",
                            expected_manifest=getattr(args, "expect_manifest_sha256", None))
        else:
            result = bootstrap(cache, specs, loader)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"Font setup failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
