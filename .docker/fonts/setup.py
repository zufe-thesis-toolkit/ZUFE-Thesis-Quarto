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
_LOCKED_CACHES: set[Path] = set()
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_EXTENSION = SCRIPT_DIR.parents[1] / "_extensions/zufe-thesis"
CORE_URL = "https://downloads.sourceforge.net/corefonts/times32.exe"
CORE_SHA = "db56595ec6ef5d3de5c24994f001f03b2a13e37cee27bc25c58f6f43e8f807ab"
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
    spec = importlib.util.spec_from_file_location("zufe_font_lock", asset("font_lock.py"))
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
        raise SetupError("Unfinished font import; run bootstrap to recover its verified journal")
    manifest = read_manifest(cache)
    if expected_manifest and sha256(cache / "manifest.json") != expected_manifest.lower():
        raise SetupError("Cache manifest SHA-256 differs from the expected snapshot")
    for identity, row in manifest["fonts"].items():
        if (identity not in specs or not isinstance(row.get("file"), str)
                or Path(row["file"]).name != row["file"]
                or Path(row["file"]).suffix.lower() not in loader.SUFFIXES):
            raise SetupError(f"Unexpected cache entry: {identity}")
        path = cache / row["file"]
        if path.is_symlink() or not path.is_file() or sha256(path) != row.get("sha256"):
            raise SetupError(f"Missing or modified cached font: {identity}")
        faces = loader.font_faces(path)
        face = next((face for face in faces if face["face_index"] == row.get("face_index")), None)
        expected = specs[identity]["postscript_name"]
        if row.get("postscript_name") != expected or face is None or expected not in face["postscript_names"]:
            raise SetupError(f"Wrong internal font identity: {identity}")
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
    """Serialize first-run downloads and imports, including nested import calls."""
    cache = cache.resolve()
    if cache in _LOCKED_CACHES:
        yield
        return
    cache.mkdir(parents=True, exist_ok=True)
    lock = cache / ".setup.lock"
    if lock.is_symlink():
        raise SetupError("Refusing font cache lock symlink")
    with lock.open("a+b") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        _LOCKED_CACHES.add(cache)
        try:
            yield
        finally:
            _LOCKED_CACHES.remove(cache)
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def payload_name(identity: str) -> str:
    return hashlib.sha256(identity.encode()).hexdigest() + ".blob"


def check_payload(path: Path, identity: str, row: dict, specs: dict, loader) -> None:
    if (identity not in specs or Path(row["file"]).suffix.lower() not in loader.SUFFIXES
            or path.is_symlink() or not path.is_file() or sha256(path) != row["sha256"]):
        raise SetupError("Invalid staged font payload: " + identity)
    expected = specs[identity]["postscript_name"]
    if row.get("postscript_name") != expected or not any(
            face["face_index"] == row.get("face_index") and expected in face["postscript_names"]
            for face in loader.font_faces(path)):
        raise SetupError("Wrong staged font identity: " + identity)


def recover_import(cache: Path, specs: dict, loader) -> None:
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
    # Validate the entire proposed state before replacing any live file.
    for identity, row in target["fonts"].items():
        check_payload(transaction / payload_name(identity), identity, row, specs, loader)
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
    # Publish completion atomically before removing payloads. An interrupted
    # cleanup must not turn a committed cache back into a damaged transaction.
    completed = Path(tempfile.mkdtemp(prefix=".font-completed-", dir=cache))
    transaction.replace(completed)
    shutil.rmtree(completed)


def import_fonts(source: Path, cache: Path, specs: dict, loader, *, origin: dict,
                 required: tuple[str, ...] = ()) -> dict:
    """Merge recognized fonts with a recoverable, validated commit journal."""
    source = source.resolve()
    selected, _ = loader.resolve({"fonts": specs}, source, system=False)
    if not selected:
        raise SetupError("No matching original thesis fonts found in the input directory")
    missing_required = set(required) - set(selected)
    if missing_required:
        raise SetupError("Source did not contain expected fonts: " + ", ".join(sorted(missing_required)))
    with mutation_lock(cache):
        recover_import(cache, specs, loader)
        verify(cache, specs, loader, require_complete=False)
        previous = read_manifest(cache)
        target = json.loads(json.dumps(previous))
        for identity, row in selected.items():
            original = Path(row["path"])
            target["fonts"][identity] = {"file": original.name,
                "postscript_name": row["postscript_name"], "face_index": row["face_index"],
                "sha256": sha256(original), "source_file": original.name, "origin": origin}
        filenames = [row["file"].casefold() for row in target["fonts"].values()]
        if len(filenames) != len(set(filenames)):
            raise SetupError("Imported filename collides with another selected font")
        with tempfile.TemporaryDirectory(prefix=".font-stage-", dir=cache) as directory:
            staging = Path(directory)
            for identity, row in target["fonts"].items():
                original = Path(selected[identity]["path"]) if identity in selected else cache / row["file"]
                destination = staging / payload_name(identity)
                shutil.copyfile(original, destination)
                check_payload(destination, identity, row, specs, loader)
            write_manifest(staging, target)
            (staging / "previous").mkdir()
            write_manifest(staging / "previous", previous)
            (staging / "transaction.json").write_text(json.dumps({"schema_version": 1,
                "previous_manifest_sha256": sha256(cache / "manifest.json") if (cache / "manifest.json").exists() else None}))
            staging.rename(cache / ".font-transaction")
        recover_import(cache, specs, loader)
        return verify(cache, specs, loader, require_complete=False)


def microsoft_font_host(host: str | None) -> bool:
    """Allow the Microsoft service and its HTTPS Microsoft CDN redirects."""
    return bool(host and (host == "microsoft.com" or host.endswith(".microsoft.com")))

def obtain(value: str, expected_sha: str | None, destination: Path) -> tuple[Path, dict]:
    """Resolve the local Times archive or download its pinned HTTPS package."""
    remote = value.startswith("https://")
    if "://" in value and not remote:
        raise SetupError("Only HTTPS downloads are supported")
    if expected_sha and not re.fullmatch(r"[a-fA-F0-9]{64}", expected_sha):
        raise SetupError("Expected SHA-256 must contain 64 hexadecimal digits")
    if remote:
        if not expected_sha:
            raise SetupError("Remote archives require an expected SHA-256")
        print(f"Downloading {value}", file=sys.stderr, flush=True)
        with urlopen(value, timeout=60) as response, destination.open("wb") as output:
            final = urlparse(response.url)
            if final.scheme != "https":
                raise SetupError("Download redirected away from HTTPS")
            shutil.copyfileobj(response, output, length=1024 * 1024)
        path = destination
    else:
        path = Path(value).expanduser().resolve()
        if not path.is_file():
            raise SetupError(f"Media file does not exist: {path}")
    digest = sha256(path)
    if expected_sha and digest != expected_sha.lower():
        raise SetupError("Source SHA-256 mismatch; nothing was imported")
    return path, {"source": value if remote else path.name, "sha256": digest}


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
                    # Some CDNs ignore Range; restart instead of appending a duplicate.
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


def bootstrap(args, cache: Path, specs: dict, loader) -> dict:
    """Acquire missing original faces from pinned remote sources, then verify all."""
    if (not (cache / ".font-transaction").exists()
            and set(specs).issubset(read_manifest(cache)["fonts"])):
        return verify(cache, specs, loader)
    with mutation_lock(cache):
        recover_import(cache, specs, loader)
        return bootstrap_locked(args, cache, specs, loader)


def bootstrap_locked(args, cache: Path, specs: dict, loader) -> dict:
    result = verify(cache, specs, loader, require_complete=False)
    if not result["missing"]:
        return result
    sources = json.loads((SCRIPT_DIR / "sources.json").read_text(encoding="utf-8"))
    media = (args.media_cache or cache / ".media").expanduser().resolve()
    groups = (("song", ("song",)), ("hei", ("hei",)), ("kai", ("kai",)),
              ("fs", ("fs",)), ("lisu", ("li",)), ("corefonts", IDS[5:]))
    for source_id, required in groups:
        if not set(required).intersection(result["missing"]):
            continue
        source = sources[source_id]
        path = download_source(source, media, microsoft=source.get("official_microsoft_source", False))
        origin = dict(source)
        if source_id == "corefonts":
            result = corefonts(argparse.Namespace(archive=str(path), accept_license=False,
                               origin=origin), cache, specs, loader)
        else:
            # Download blobs have no font suffix: only the committed font is discoverable.
            with tempfile.TemporaryDirectory(prefix="zufe-font-") as directory:
                shutil.copyfile(path, Path(directory) / source["filename"])
                result = import_fonts(Path(directory), cache, specs, loader,
                                      origin=origin, required=required)
        if not args.keep_media:
            path.unlink()
    result = verify(cache, specs, loader)
    if media.is_dir() and not any(media.iterdir()):
        media.rmdir()
    return result


def run(command: list[str]) -> str:
    completed = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
    if completed.returncode:
        raise SetupError(f"Archive command failed ({command[0]}):\n{completed.stdout[-4000:]}")
    return completed.stdout


def corefonts(args, cache: Path, specs: dict, loader) -> dict:
    """Fetch the historical Microsoft corefonts Times package with Debian's hashes."""
    if shutil.which("cabextract") is None:
        raise SetupError("cabextract is required")
    with tempfile.TemporaryDirectory(prefix="zufe-corefonts-") as directory:
        scratch = Path(directory)
        archive, origin = obtain(args.archive or CORE_URL, CORE_SHA, scratch / "times32.exe")
        output = scratch / "extracted"
        output.mkdir()
        run(["cabextract", "-q", "-d", str(output), str(archive)])
        names = {p.name.lower(): p for p in output.iterdir() if p.is_file()}
        for name, expected in CORE_FONTS.items():
            if name not in names or sha256(names[name]) != expected:
                raise SetupError(f"Corefonts payload SHA-256 mismatch: {name}")
        result = import_fonts(output, cache, specs, loader, origin={"kind": "corefonts", "license_url": "https://corefonts.sourceforge.net/eula.htm", "license_acknowledged": bool(args.accept_license), "license_status": "not-verified", **(getattr(args, "origin", None) or origin)}, required=IDS[5:])
        for name, path in names.items():
            if name in ("licen.txt", "license.txt", "readme.txt"):
                shutil.copyfile(path, cache / ("corefonts-" + name))
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(os.environ.get("ZUFE_FONT_DIR", "/fonts")))
    parser.add_argument("--lock", type=Path, default=asset("fonts.lock.json"))
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("status")
    boot = commands.add_parser("bootstrap", help="Fetch all missing original fonts from pinned remote sources")
    boot.add_argument("--media-cache", type=Path, help="Resumable source cache (default: FONT_CACHE/.media)")
    boot.add_argument("--keep-media", action="store_true", help="Keep downloaded sources after successful import")
    check = commands.add_parser("verify")
    check.add_argument("--expect-manifest-sha256")
    importing = commands.add_parser("import")
    importing.add_argument("directory", type=Path)
    core = commands.add_parser("corefonts")
    core.add_argument("--archive", help="Use an already downloaded times32.exe")
    core.add_argument("--accept-license", action="store_true")
    args = parser.parse_args()
    try:
        loader = loader_module()
        lock = loader.load_lock(args.lock)
        specs = {identity: lock["fonts"][identity] for identity in IDS}
        cache = args.cache.expanduser().resolve()
        if args.action in ("verify", "status"):
            result = verify(cache, specs, loader, require_complete=args.action == "verify",
                            expected_manifest=getattr(args, "expect_manifest_sha256", None))
        elif args.action == "import":
            result = import_fonts(args.directory, cache, specs, loader, origin={"kind": "local-directory"})
        elif args.action == "corefonts":
            result = corefonts(args, cache, specs, loader)
        elif args.action == "bootstrap":
            result = bootstrap(args, cache, specs, loader)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"Font setup failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
