#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Install nine original fonts during a local Docker build.

Downloads are pinned by size and SHA-256. Fontconfig checks internal PostScript
names before any font is installed.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlparse
from urllib.request import urlopen

TIMES_FONTS = {
    "times.ttf": ("TimesNewRomanPSMT", "4e98adeff8ccc8ef4e3ece8d4547e288ff85fdc9c7ca711a4599c234874bbe86"),
    "timesbd.ttf": ("TimesNewRomanPS-BoldMT", "4357b63cef20c01661a53c5dae70ffd20cb4765503aaed6d38b17a57c5a90bff"),
    "timesbi.ttf": ("TimesNewRomanPS-BoldItalicMT", "192e1b0d18e90334e999a99f8c32808d6a2e74b3698b8cd90c943c2249a46549"),
    "timesi.ttf": ("TimesNewRomanPS-ItalicMT", "c25ae529b4cecdbca148b6ccb862ee0abad770af8b1fd29c8dba619d1b8da78a"),
}
REQUIRED_FACES = {"SimSun", "SimHei", "KaiTi", "FangSong", "LiSu"} | {
    name for name, _ in TIMES_FONTS.values()
}


def check_url(url: str, microsoft: bool) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or (microsoft and not (
        parsed.hostname == "microsoft.com" or (parsed.hostname or "").endswith(".microsoft.com")
    )):
        raise ValueError("Downloads require HTTPS and Microsoft fonts require a Microsoft host")


def download(source: dict, destination: Path) -> None:
    """Try the original URL first. Only transport failures can switch routes."""
    microsoft = source.get("official_microsoft_source", False)
    primary = source["url"]
    retry = source.get("fallback_url", primary)
    for attempt, url in enumerate((primary, retry, retry), start=1):
        check_url(url, microsoft)
        host = urlparse(url).hostname
        print(f"Downloading {source['filename']} from {host} ({source['bytes']} bytes), attempt {attempt}/3",
              file=sys.stderr, flush=True)
        digest, size = hashlib.sha256(), 0
        try:
            with urlopen(url, timeout=60) as response:
                check_url(response.url, microsoft)
                with destination.open("wb") as output:
                    while chunk := response.read(1024 * 1024):
                        size += len(chunk)
                        if size > source["bytes"]:
                            raise ValueError(f"Download size mismatch: {source['filename']}")
                        digest.update(chunk)
                        output.write(chunk)
            if size != source["bytes"]:
                raise OSError("Incomplete response")
        except (OSError, HTTPException) as error:
            if attempt == 3:
                raise OSError(
                    f"{source['filename']} from {host}, attempt {attempt}/3 "
                    f"({size}/{source['bytes']} bytes): {error}"
                ) from error
            if url != retry:
                print(f"{host} failed for {source['filename']} ({error}). Trying the fallback.",
                      file=sys.stderr, flush=True)
            continue
        if digest.hexdigest() != source["sha256"]:
            raise ValueError(f"Download SHA-256 mismatch: {source['filename']}")
        return


def check_font(path: Path, expected_name: str) -> None:
    """Require the intended internal face, using Fontconfig rather than filenames."""
    result = subprocess.run(["fc-scan", "--format=%{postscriptname}\n", str(path)],
                            check=True, capture_output=True, text=True, timeout=30)
    names = set(result.stdout.replace(",", "\n").splitlines())
    if expected_name not in names:
        raise ValueError(f"{path.name} is not {expected_name}")


def extract_times(archive: Path, destination: Path) -> list[tuple[Path, str]]:
    """Preserve the four original Times filenames and verify their package bytes."""
    destination.mkdir()
    subprocess.run(["cabextract", "-q", "-d", str(destination), str(archive)], check=True, timeout=60)
    files = {path.name.lower(): path for path in destination.iterdir() if path.is_file()}
    fonts = []
    for filename, (name, expected_sha) in TIMES_FONTS.items():
        path = files.get(filename)
        if path is None or hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha:
            raise ValueError(f"Times payload SHA-256 mismatch: {filename}")
        fonts.append((path, name))
    return fonts


def install(sources: dict, destination: Path) -> None:
    """Validate all nine faces before installing into an empty build directory.

    Docker layer caching handles reuse.
    """
    if destination.is_symlink() or (destination.exists() and (
        not destination.is_dir() or any(destination.iterdir())
    )):
        raise ValueError(f"Font installation directory must be empty: {destination}")
    with tempfile.TemporaryDirectory(prefix="zufe-build-fonts-") as temporary:
        scratch, fonts = Path(temporary), []
        paths = []
        for source in sources.values():
            filename = source["filename"]
            if Path(filename).name != filename or filename in ("", ".", ".."):
                raise ValueError(f"Invalid source filename: {filename}")
            paths.append(scratch / filename)
        if len({path.name.casefold() for path in paths}) != len(paths):
            raise ValueError("Source filenames collide")
        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(download, sources.values(), paths))
        for (source_id, source), path in zip(sources.items(), paths):
            if source_id == "corefonts":
                fonts.extend(extract_times(path, scratch / "times"))
            else:
                fonts.append((path, source["postscript_name"]))
        if len(fonts) != 9 or {name for _, name in fonts} != REQUIRED_FACES:
            raise ValueError("Sources must provide exactly the nine original faces")
        if len({path.name.casefold() for path, _ in fonts}) != len(fonts):
            raise ValueError("Font filenames collide")
        for path, name in fonts:
            check_font(path, name)
        destination.mkdir(parents=True, exist_ok=True)
        for path, _ in fonts:
            target = destination / path.name
            shutil.copyfile(path, target)
            target.chmod(0o444)
    print(f"Installed nine original font faces in {destination}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, default=Path(__file__).with_name("sources.json"))
    parser.add_argument("--destination", type=Path, default=Path("/fonts"))
    args = parser.parse_args()
    try:
        sources = json.loads(args.sources.read_text(encoding="utf-8"))
        sources.pop("schema_version")
        install(sources, args.destination)
        return 0
    except (OSError, HTTPException, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"Font installation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
