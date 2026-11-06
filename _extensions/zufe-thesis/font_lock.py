# SPDX-License-Identifier: AGPL-3.0-or-later
"""Resolve exact font faces: project fonts first, then the same system family.

Python 3.10+, standard library only. No pinned versions/hashes, installation or downloads.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

CJK_ROLES = ("songti", "heiti", "kaishu", "fangsong", "lishu")
LATIN_ROLES = ("latin-main", "latin-sans", "latin-mono")
SHAPES = ("regular", "bold", "italic", "bold_italic")
EXTRA_SHAPES = ("slanted", "bold_slanted", "small_caps", "small_caps_slanted")
SUFFIXES = (".ttf", ".otf", ".ttc")
DEFAULT_FONT_DIR = Path(__file__).resolve().parent / "zufe-quarto-assets" / "fonts"
REPORT_GENERATOR = "zufe-thesis/font-lock"
REPORT_STATUSES = {"failed", "prepared", "passed", "review_required"}


class FontLockError(ValueError):
    """Missing or invalid font identity prevents rendering."""


def font_faces(path: Path) -> list[dict]:
    """Read SFNT name tables without loading glyph outlines or needing fontTools.

    Supports static TTF/OTF/TTC. Collection indices are zero based. Corrupt and
    variable fonts are rejected rather than making a best-effort identity guess.
    """
    size = path.stat().st_size
    with path.open("rb") as stream:

        def read(offset: int, count: int) -> bytes:
            if offset < 0 or count < 0 or offset + count > size or count > 16_000_000:
                raise FontLockError(f"Invalid font table: {path}")
            stream.seek(offset)
            return stream.read(count)

        head = read(0, 12)
        if head[:4] == b"ttcf":
            count = struct.unpack_from(">I", head, 8)[0]
            if not 1 <= count <= 1024:
                raise FontLockError(f"Invalid collection: {path}")
            offsets = struct.unpack(f">{count}I", read(12, 4 * count))
        else:
            offsets = (0,)
        result = []
        for index, offset in enumerate(offsets):
            header = read(offset, 12)
            if header[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
                raise FontLockError(f"Unsupported font: {path}")
            count = struct.unpack_from(">H", header, 4)[0]
            tables = {}
            for tag, _, start, length in struct.iter_unpack(
                ">4sIII", read(offset + 12, count * 16)
            ):
                tables[tag] = (start, length)
            if b"fvar" in tables:
                raise FontLockError(f"Variable fonts are not supported: {path}")
            if b"name" not in tables:
                continue
            table = read(*tables[b"name"])
            if len(table) < 6:
                raise FontLockError(f"Invalid name table: {path}")
            _, count, strings = struct.unpack_from(">HHH", table)
            if 6 + count * 12 > len(table):
                raise FontLockError(f"Invalid name records: {path}")
            names: dict[int, set[str]] = {}
            for n in range(count):
                platform, _encoding, _language, key, length, start = struct.unpack_from(
                    ">HHHHHH", table, 6 + n * 12
                )
                if key != 6 or platform not in (0, 1, 3):
                    continue
                if strings + start + length > len(table):
                    raise FontLockError(f"Invalid name string: {path}")
                raw = table[strings + start : strings + start + length]
                try:
                    value = raw.decode(
                        "utf-16-be" if platform in (0, 3) else "mac_roman"
                    )
                except UnicodeError:
                    continue
                names.setdefault(key, set()).add(value)
            result.append(
                {
                    "face_index": index,
                    "postscript_names": sorted(names.get(6, [])),
                }
            )
        return result


def record_discovery_failure(
    diagnostics: list[str] | None, source: str, error: Exception
) -> None:
    """Record which discovery source could not be fully inspected."""
    if diagnostics is not None:
        diagnostics.append(f"{source}: {type(error).__name__}: {error}")


def command_lines(
    command: list[str], *, diagnostics: list[str] | None = None
) -> list[str]:
    """Query an optional discovery tool without a shell or implicit downloads.

    Missing tools and kpsewhich's no-match exit are expected. Other failures
    append a diagnostic when a collector is supplied, and return no candidates.
    """
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=True,
        )
        return result.stdout.splitlines()
    except FileNotFoundError:
        return []
    except subprocess.CalledProcessError as exc:
        # kpsewhich 用退出码 1 表示没有匹配文件，这不是扫描故障。
        if not (command[0] == "kpsewhich" and exc.returncode == 1 and not exc.stderr):
            record_discovery_failure(diagnostics, " ".join(command), exc)
        return []
    except (OSError, subprocess.SubprocessError) as exc:
        record_discovery_failure(diagnostics, " ".join(command), exc)
        return []


def mac_font_paths(*, diagnostics: list[str] | None = None) -> set[Path]:
    """Enumerate already available CoreText font URLs; never request activation.

    Unreadable descriptors append diagnostics without discarding other paths.
    Framework loading failures propagate to the system discovery coordinator.
    """
    cf = ctypes.CDLL(
        "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
    )
    ct = ctypes.CDLL("/System/Library/Frameworks/CoreText.framework/CoreText")
    ptr = ctypes.c_void_p

    def bind(lib, name, result, *args):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, list(args)
        return fn

    create = bind(ct, "CTFontCollectionCreateFromAvailableFonts", ptr, ptr)
    descriptors = bind(ct, "CTFontCollectionCreateMatchingFontDescriptors", ptr, ptr)
    count = bind(cf, "CFArrayGetCount", ctypes.c_long, ptr)
    at = bind(cf, "CFArrayGetValueAtIndex", ptr, ptr, ctypes.c_long)
    attr = bind(ct, "CTFontDescriptorCopyAttribute", ptr, ptr, ptr)
    urlpath = bind(cf, "CFURLCopyFileSystemPath", ptr, ptr, ctypes.c_long)
    length = bind(cf, "CFStringGetLength", ctypes.c_long, ptr)
    string = bind(
        cf,
        "CFStringGetCString",
        ctypes.c_bool,
        ptr,
        ptr,
        ctypes.c_long,
        ctypes.c_uint32,
    )
    release = bind(cf, "CFRelease", None, ptr)
    key = ptr.in_dll(ct, "kCTFontURLAttribute")
    collection = create(None)
    if not collection:
        raise OSError("CoreText did not create an available-font collection")
    array = None
    paths = set()
    try:
        array = descriptors(collection)
        for i in range(count(array) if array else 0):
            url = value = None
            try:
                url = attr(at(array, i), key)
                if not url:
                    continue
                value = urlpath(url, 0)
                if value:
                    buf = ctypes.create_string_buffer(length(value) * 4 + 1)
                    if not string(value, buf, len(buf), 0x08000100):
                        raise OSError(
                            "CoreText could not convert the font path to UTF-8"
                        )
                    paths.add(Path(buf.value.decode("utf-8")))
            except (OSError, UnicodeError) as exc:
                record_discovery_failure(diagnostics, f"CoreText descriptor {i}", exc)
            finally:
                if value:
                    release(value)
                if url:
                    release(url)
    finally:
        if array:
            release(array)
        if collection:
            release(collection)
    return paths


def windows_font_paths(*, diagnostics: list[str] | None = None) -> set[Path]:
    """Read per-user and system font registrations without admin privileges.

    Missing keys are normal. Unreadable keys or values append diagnostics and
    do not prevent inspecting the remaining registrations.
    """
    import winreg

    paths = set()
    system = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    user = (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local")))
        / "Microsoft/Windows/Fonts"
    )
    for hive, base, label in (
        (winreg.HKEY_LOCAL_MACHINE, system, "HKEY_LOCAL_MACHINE"),
        (winreg.HKEY_CURRENT_USER, user, "HKEY_CURRENT_USER"),
    ):
        try:
            with winreg.OpenKey(
                hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
            ) as key:
                for index in range(winreg.QueryInfoKey(key)[1]):
                    try:
                        _, value, _ = winreg.EnumValue(key, index)
                    except OSError as exc:
                        record_discovery_failure(
                            diagnostics, f"Windows Fonts {label} value {index}", exc
                        )
                        continue
                    if isinstance(value, str):
                        path = Path(os.path.expandvars(value))
                        paths.add(path if path.is_absolute() else base / path)
        except FileNotFoundError:
            continue
        except OSError as exc:
            record_discovery_failure(diagnostics, f"Windows Fonts {label}", exc)
    return paths


def directory_font_paths(
    folder: Path, *, recursive: bool = False, diagnostics: list[str] | None = None
) -> set[Path]:
    """Inspect a known font directory, keeping readable siblings after failures.

    Missing directories are normal. Recursion stays within the supplied tree
    and does not follow directory symlinks; no application or download is started.
    """
    paths = set()
    pending = [folder]
    while pending:
        current = pending.pop()
        try:
            for path in current.iterdir():
                try:
                    if recursive:
                        entry_stat = path.lstat()
                        if stat.S_ISDIR(entry_stat.st_mode):
                            # Windows junction 仍报告为目录；避免跨出字体树或循环。
                            reparse_point = getattr(
                                stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400
                            )
                            if (
                                not getattr(entry_stat, "st_file_attributes", 0)
                                & reparse_point
                            ):
                                pending.append(path)
                            continue
                    if path.suffix.lower() in SUFFIXES:
                        paths.add(path)
                except FileNotFoundError:
                    continue
                except OSError as exc:
                    record_discovery_failure(diagnostics, str(path), exc)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as exc:
            record_discovery_failure(diagnostics, str(current), exc)
    return paths


def discover_system(
    hints: list[str], *, diagnostics: list[str] | None = None
) -> list[Path]:
    """Read native registrations, Fontconfig and TeX's installed font tree.

    A failed source appends diagnostics and leaves other candidates available.
    Missing optional tools, directories and files are not discovery failures.
    """
    paths = {
        Path(p)
        for p in command_lines(
            ["fc-list", "--format=%{file}\n"], diagnostics=diagnostics
        )
        if p
    }
    directories: list[tuple[Path, bool]] = []
    if sys.platform == "darwin":
        try:
            paths.update(mac_font_paths(diagnostics=diagnostics))
        except (OSError, AttributeError, ValueError) as exc:
            record_discovery_failure(diagnostics, "CoreText", exc)
        directories.extend(
            (folder, True)
            for folder in (
                Path("/System/Library/Fonts"),
                Path("/Library/Fonts"),
                Path.home() / "Library/Fonts",
            )
        )
        # Office 私有字体不一定注册到 CoreText；Spotlight 补充已移动的应用位置。
        apps = {
            root / f"Microsoft {app}.app"
            for root in (Path("/Applications"), Path.home() / "Applications")
            for app in ("Word", "Excel", "PowerPoint")
        }
        query = " || ".join(
            f'kMDItemCFBundleIdentifier == "com.microsoft.{app}"'
            for app in ("Word", "Excel", "Powerpoint")
        )
        apps.update(
            Path(path)
            for path in command_lines(["mdfind", query], diagnostics=diagnostics)
            if Path(path).is_absolute() and Path(path).suffix.lower() == ".app"
        )
        directories.extend(
            (app / "Contents/Resources/DFonts", False) for app in sorted(apps)
        )
        directories.append(
            (
                Path.home()
                / "Library/Group Containers/UBF8T346G9.Office/FontCache/4/CloudFonts",
                True,
            )
        )
    elif sys.platform == "win32":
        try:
            paths.update(windows_font_paths(diagnostics=diagnostics))
        except (OSError, ImportError) as exc:
            record_discovery_failure(diagnostics, "Windows Fonts registry", exc)
        local_app_data = Path(
            os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))
        )
        directories.extend(
            (folder, True)
            for folder in (
                Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
                local_app_data / "Microsoft/Windows/Fonts",
                local_app_data / "Microsoft/FontCache/4/CloudFonts",
            )
        )
    # 只检查已知字体根目录；不遍历整个应用数据目录，也不读取 PreviewFont。
    for folder, recursive in directories:
        paths.update(
            directory_font_paths(folder, recursive=recursive, diagnostics=diagnostics)
        )
    for hint in hints:
        paths.update(
            Path(p)
            for p in command_lines(
                ["kpsewhich", "--all", hint], diagnostics=diagnostics
            )
            if p
        )
    existing = set()
    for path in sorted(paths, key=str):
        try:
            if stat.S_ISREG(path.stat().st_mode):
                existing.add(path.resolve())
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as exc:
            record_discovery_failure(diagnostics, str(path), exc)
    return sorted(existing, key=str)


def unique_fields(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise FontLockError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def load_lock(path: Path) -> dict:
    """Validate identities and bindings; there is no executable TeX in this format."""
    try:
        lock = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields
        )
        if (
            set(lock) != {"schema_version", "fonts", "roles"}
            or lock["schema_version"] != 2
        ):
            raise FontLockError("Expected schema_version=2 with fonts and roles only")
        if set(lock["roles"]) != set(CJK_ROLES + LATIN_ROLES) or not lock["fonts"]:
            raise FontLockError(
                "All five Chinese and three Latin font roles are required"
            )
        identities = set()
        for identity, font in lock["fonts"].items():
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,120}", identity) or reserved_filename(
                identity
            ):
                raise FontLockError(f"Invalid font ID: {identity}")
            if identity.casefold() in identities:
                raise FontLockError(f"Font IDs differ only by case: {identity}")
            identities.add(identity.casefold())
            if set(font) != {"postscript_name", "file"}:
                raise FontLockError(
                    f"Font {identity} needs only postscript_name and file"
                )
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", font["postscript_name"]):
                raise FontLockError(f"Invalid PostScript face name: {identity}")
            if (
                not re.fullmatch(
                    r"[A-Za-z0-9_.-]+\.(ttf|otf|ttc)", font["file"], re.IGNORECASE
                )
                or len(font["file"]) > 240
                or reserved_filename(font["file"])
            ):
                raise FontLockError(f"Invalid filename: {identity}")
        used = set()
        for role, binding in lock["roles"].items():
            if role in CJK_ROLES:
                if not isinstance(binding, str) or binding not in lock["fonts"]:
                    raise FontLockError(f"Invalid binding for {role}")
                used.add(binding)
                continue
            if not set(SHAPES) <= set(binding) <= set(SHAPES + EXTRA_SHAPES):
                raise FontLockError(
                    f"Invalid Latin shapes (four basic shapes required): {role}"
                )
            for shape in binding.values():
                if isinstance(shape, str):
                    if shape not in lock["fonts"]:
                        raise FontLockError(f"Unknown font: {shape}")
                    used.add(shape)
                    continue
                if not isinstance(shape, list) or not shape:
                    raise FontLockError(f"Invalid optical size mapping: {role}")
                end = 0.0
                for optical in shape:
                    if (
                        set(optical) != {"range", "font"}
                        or optical["font"] not in lock["fonts"]
                    ):
                        raise FontLockError(f"Invalid optical font: {role}")
                    if not re.fullmatch(
                        r"(?:[0-9]+(?:\.[0-9]+)?)?-(?:[0-9]+(?:\.[0-9]+)?)?",
                        optical["range"],
                    ):
                        raise FontLockError(f"Invalid optical size range: {role}")
                    low, high = optical["range"].split("-")
                    lower, upper = (
                        float(low or 0),
                        float(high) if high else float("inf"),
                    )
                    if lower != end or upper <= lower:
                        raise FontLockError(
                            "Optical ranges must cover all sizes without gaps"
                        )
                    end = upper
                    used.add(optical["font"])
                if end != float("inf"):
                    raise FontLockError("Optical ranges must have an open upper bound")
        if used != set(lock["fonts"]):
            raise FontLockError("Remove unused fonts from the manifest")
        return lock
    except (
        KeyError,
        TypeError,
        AttributeError,
        UnicodeError,
        json.JSONDecodeError,
    ) as exc:
        raise FontLockError(f"Malformed font lock: {exc}") from exc


def reserved_filename(name: str) -> bool:
    """Identify Windows device names, including names with a file extension."""
    return bool(
        re.fullmatch(
            r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])", name.split(".")[0], re.IGNORECASE
        )
    )


def inventory(
    paths: list[Path],
    *,
    required_filenames: set[str] | None = None,
    diagnostic_filenames: set[str] | None = None,
    diagnostics: list[str] | None = None,
) -> list[tuple[Path, dict]]:
    """Read font faces, rejecting invalid required local filenames.

    Failed system candidates matching diagnostic_filenames only append warnings;
    other copies can still satisfy the requested internal identity.
    """
    result = []
    for path in paths:
        try:
            result.extend((path.resolve(), face) for face in font_faces(path))
        except (OSError, FontLockError, struct.error) as exc:
            if required_filenames and path.name.casefold() in required_filenames:
                raise FontLockError(
                    f"Unreadable font in fonts directory: {path}: {exc}"
                ) from exc
            if diagnostic_filenames and path.name.casefold() in diagnostic_filenames:
                record_discovery_failure(diagnostics, str(path), exc)
    return result


def resolve(
    lock: dict,
    font_dir: Path,
    *,
    system: bool = True,
    diagnostics: list[str] | None = None,
) -> tuple[dict, list]:
    """Select each face from the local directory before considering system candidates.

    Internal PostScript names distinguish SimHei from a different blackface family.
    Filename hints never establish identity. Collection face indices are discovered.
    Same-name releases are accepted; paths provide a deterministic tie-breaker.
    System discovery failures append to diagnostics without weakening identity
    matching or changing the selected-font and missing-font return values.
    """
    if font_dir.exists() and not font_dir.is_dir():
        raise FontLockError(f"Font directory is not a directory: {font_dir}")
    local_paths = sorted(
        (
            p
            for p in font_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in SUFFIXES
        ),
        key=str,
    )
    # 无关的损坏/可变字体不应阻止可用字族；约定文件名损坏则明确报错。
    local = inventory(
        local_paths,
        required_filenames={font["file"].casefold() for font in lock["fonts"].values()},
    )
    selected, missing = {}, []

    def choose(identity: str, spec: dict, candidates: list, source: str) -> bool:
        matches = [
            (path, face)
            for path, face in candidates
            if spec["postscript_name"] in face["postscript_names"]
        ]
        matches.sort(
            key=lambda row: (
                row[0].name.lower() != spec["file"].lower(),
                str(row[0]),
                row[1]["face_index"],
            )
        )
        if not matches:
            return False
        path, face = matches[0]
        selected[identity] = {
            "postscript_name": spec["postscript_name"],
            "path": str(path),
            "face_index": face["face_index"],
            "source": source,
        }
        return True

    for identity, spec in lock["fonts"].items():
        named = [
            (path, face)
            for path, face in local
            if path.name.lower() == spec["file"].lower()
        ]
        if named and not any(
            spec["postscript_name"] in face["postscript_names"] for _, face in named
        ):
            raise FontLockError(
                f"{spec['file']} is not {spec['postscript_name']}; remove or replace the wrong font file"
            )
        if not choose(identity, spec, local, "fonts-directory"):
            missing.append(identity)
    system_fonts = (
        inventory(
            discover_system(
                [lock["fonts"][key]["file"] for key in missing], diagnostics=diagnostics
            ),
            diagnostic_filenames={
                lock["fonts"][key]["file"].casefold() for key in missing
            },
            diagnostics=diagnostics,
        )
        if missing and system
        else []
    )
    errors = []
    for identity in missing:
        spec = lock["fonts"][identity]
        if not choose(identity, spec, system_fonts, "system"):
            errors.append(
                {
                    "font": identity,
                    "required": spec["postscript_name"],
                    "file_hint": spec["file"],
                }
            )
    return selected, errors


def read_report(path: Path) -> dict:
    """Read a report owned by this tool, accepting legacy reports only at the default path.

    Invalid or unrelated JSON is never adopted as an output file. Legacy reports
    have no generator marker, so their complete preparation structure is checked.
    """
    try:
        report = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields
        )
        if not isinstance(report, dict):
            raise FontLockError("Expected a font report object")
        if (
            report.get("schema_version") != 2
            or report.get("status") not in REPORT_STATUSES
            or not isinstance(report.get("font_directory"), str)
            or not isinstance(report.get("pdf_audit"), str)
        ):
            raise FontLockError("Invalid font report fields")
        if report.get("generator") != REPORT_GENERATOR:
            legacy = (
                "generator" not in report
                and path.name == "fonts.used.json"
                and path.parent.name == ".quarto"
                and (
                    (
                        isinstance(report.get("fonts"), dict)
                        and isinstance(report.get("roles"), dict)
                        and set(report["roles"]) == set(CJK_ROLES + LATIN_ROLES)
                        and isinstance(report.get("missing"), list)
                    )
                    or (
                        report["status"] == "failed"
                        and set(report)
                        == {
                            "schema_version",
                            "status",
                            "pdf_audit",
                            "font_directory",
                            "error",
                        }
                        and isinstance(report["error"], str)
                    )
                )
            )
            if not legacy:
                raise FontLockError(
                    "Existing JSON is not a font report owned by this tool"
                )
        if report["status"] != "failed" or "fonts" in report:
            fonts = report.get("fonts")
            if not isinstance(fonts, dict) or (
                report["status"] != "failed" and not fonts
            ):
                raise FontLockError("Font report has no resolved fonts")
            for row in fonts.values():
                if (
                    not isinstance(row, dict)
                    or not isinstance(row.get("postscript_name"), str)
                    or not re.fullmatch(r"[A-Za-z0-9_.-]+", row["postscript_name"])
                    or not isinstance(row.get("path"), str)
                    or type(row.get("face_index")) is not int
                    or row["face_index"] < 0
                    or row.get("source") not in ("fonts-directory", "system")
                ):
                    raise FontLockError("Invalid resolved font in report")
        return report
    except (UnicodeError, json.JSONDecodeError, TypeError, KeyError) as exc:
        raise FontLockError(f"Malformed font report {path}: {exc}") from exc


def validate_report_destination(path: Path, protected: tuple[Path, ...] = ()) -> None:
    """Reject source files, links and unknown existing files before any report write."""
    if path.suffix.lower() != ".json" or reserved_filename(path.name):
        raise FontLockError(
            "Report path must be a .json file, never a source or font file"
        )
    if path.is_symlink() or (path.exists() and path.stat().st_nlink > 1):
        raise FontLockError(f"Report path must not be a symbolic or hard link: {path}")
    for source in protected:
        if path.resolve() == source.resolve() or (
            path.exists() and source.exists() and path.samefile(source)
        ):
            raise FontLockError(
                f"Report path must not overwrite an input file: {source}"
            )
    if path.exists():
        if not path.is_file():
            raise FontLockError(f"Report path is not a file: {path}")
        read_report(path)


def write_json(path: Path, data: dict, protected: tuple[Path, ...] = ()) -> None:
    """Atomically create or replace a tool-owned report without adopting other files."""
    validate_report_destination(path, protected)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".font-report-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        # 写出前再次验证归属；原子替换让并行读者只看到完整报告。
        validate_report_destination(path, protected)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def create_render_cache() -> Path:
    """Create an isolated render directory under the guarded Quarto cache."""
    cache_root = Path(".quarto/zufe-fonts")
    for directory in (cache_root.parent, cache_root):
        if directory.is_symlink():
            raise FontLockError(f"Build cache must not be a symbolic link: {directory}")
        directory.mkdir(exist_ok=True)
    # 随机标识只含十六进制字符，不让 Pandoc 为缓存名插入 TeX 转义。
    cache = cache_root / ("run-" + uuid.uuid4().hex)
    cache.mkdir(mode=0o700)
    return cache


def protect_build_reports() -> None:
    """Preserve existing Quarto ignore rules while hiding our fonts and latest report."""
    directory = Path(".quarto")
    if directory.is_symlink():
        raise FontLockError("Build cache must not be a symbolic link: .quarto")
    directory.mkdir(exist_ok=True)
    guard = directory / ".gitignore"
    if guard.is_symlink():
        raise FontLockError(f"Cache ignore file must not be a symbolic link: {guard}")
    original = guard.read_text(encoding="utf-8") if guard.exists() else ""
    additions = [
        line
        for line in ("/zufe-fonts/", "/fonts.used.json")
        if line not in original.splitlines()
    ]
    if not additions:
        return
    fd, temporary = tempfile.mkstemp(prefix=".ignore-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(
                original + ("\n" if original and not original.endswith("\n") else "")
            )
            stream.write("\n".join(additions) + "\n")
        if guard.is_symlink():
            raise FontLockError(
                f"Cache ignore file must not be a symbolic link: {guard}"
            )
        os.replace(temporary, guard)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def latex_bindings(lock: dict, fonts: dict, cache: Path) -> str:
    """Keep upstream AutoFakeBold/Slant for CJK and real Latin face/size choices."""
    lines = [r"\tracinglostchars=3"]

    def name(identity):
        return fonts[identity]["staged_file"]

    def face_options(identity):
        return (
            [f"FontIndex={fonts[identity]['face_index']}"]
            if name(identity).lower().endswith(".ttc")
            else []
        )

    def common(role):
        return [
            "IgnoreFontspecFile",
            "Path={" + cache.as_posix() + "/}",
            "NFSSFamily=zufelock" + role.replace("-", ""),
        ]

    def emit(command, identity, role, options):
        lines.append(
            command
            + "["
            + ",".join(common(role) + options + face_options(identity))
            + "]{"
            + name(identity)
            + "}"
        )

    for role in CJK_ROLES:
        identity = lock["roles"][role]
        emit(
            r"\setCJKfamilyfont{" + role + "}",
            identity,
            role,
            ["AutoFakeBold", "AutoFakeSlant"],
        )
        lines.extend(
            [
                "\\providecommand{\\" + role + "}{}",
                "\\renewcommand{\\" + role + "}{\\CJKfamily{" + role + "}}",
            ]
        )
    for command, role in (
        (r"\setCJKmainfont", "songti"),
        (r"\setCJKsansfont", "heiti"),
        (r"\setCJKmonofont", "fangsong"),
    ):
        emit(
            command,
            lock["roles"][role],
            role + "default",
            ["AutoFakeBold", "AutoFakeSlant"],
        )
    for alias, role in (
        ("mystsong", "songti"),
        ("mystkaiti", "kaishu"),
        ("xihei", "heiti"),
    ):
        lines.extend(
            [
                "\\providecommand{\\" + alias + "}{}",
                "\\renewcommand{\\" + alias + "}{\\" + role + "}",
            ]
        )
    for role, command in zip(
        LATIN_ROLES, (r"\setmainfont", r"\setsansfont", r"\setmonofont")
    ):
        binding = lock["roles"][role]
        options = []
        for shape, tex_shape in zip(
            SHAPES + EXTRA_SHAPES,
            (
                "Upright",
                "Bold",
                "Italic",
                "BoldItalic",
                "Slanted",
                "BoldSlanted",
                "sc",
                "scsl",
            ),
        ):
            if shape not in binding:
                continue
            value = binding[shape]
            identity = value if isinstance(value, str) else value[0]["font"]
            features = face_options(identity)
            if isinstance(value, list):
                sizes = []
                for optical in value:
                    font = optical["font"]
                    sizes.append(
                        "{"
                        + ",".join(
                            [
                                "Size={" + optical["range"] + "}",
                                "Font={" + name(font) + "}",
                            ]
                            + face_options(font)
                        )
                        + "}"
                    )
                features.append("SizeFeatures={" + ",".join(sizes) + "}")
            if shape in ("small_caps", "small_caps_slanted"):
                # 显式绑定原生 NFSS 字形，避免 fontspec 对缺失字形退回普通字体。
                options.append(
                    "FontFace={m}{"
                    + tex_shape
                    + "}{"
                    + ",".join(["Font={" + name(identity) + "}"] + features)
                    + "}"
                )
            else:
                options.append(tex_shape + "Font={" + name(identity) + "}")
                if features:
                    options.append(tex_shape + "Features={" + ",".join(features) + "}")
        upright = binding["regular"]
        emit(
            command,
            upright if isinstance(upright, str) else upright[0]["font"],
            role,
            options,
        )
    return "\n".join(lines) + "\n"


def snapshot_sources(fonts: dict) -> dict[str, Path]:
    """Plan copies that retain original basenames without ambiguous collisions.

    All names and byte comparisons are checked before a snapshot is created.
    Multiple faces may share an identical source file. Case-only name variants
    are rejected so the original spelling is preserved on every filesystem.
    """
    sources: dict[str, Path] = {}
    names: dict[str, tuple[str, bytes]] = {}
    for row in fonts.values():
        source = Path(row["path"])
        name = source.name
        if (
            not re.fullmatch(r"[A-Za-z0-9_.-]+\.(ttf|otf|ttc)", name, re.IGNORECASE)
            or len(name) > 240
            or reserved_filename(name)
        ):
            raise FontLockError(f"Source font basename is not safe for TeX: {name}")
        digest = hashlib.sha256()
        with source.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        fingerprint = digest.digest()
        key = name.casefold()
        if key in names:
            previous_name, previous_fingerprint = names[key]
            if previous_fingerprint != fingerprint:
                raise FontLockError(f"Source font basenames collide with different bytes: {name}")
            if previous_name != name:
                raise FontLockError(f"Source font basenames differ only by case: {previous_name}, {name}")
        else:
            names[key] = (name, fingerprint)
            sources[name] = source
        row["staged_file"] = name
    return sources


def prepare(
    lock_path: Path, report_path: Path, font_dir: Path, *, system: bool = True
) -> dict:
    """Resolve faces into an independent, disposable render snapshot.

    Each successful call returns its own ``tex`` and ``report`` paths. Earlier
    snapshots remain valid when another document is prepared. ``report_path``
    receives a compatibility copy of the latest result; concurrent renders must
    use their snapshot report. Source basenames and case are preserved; unsafe
    TeX filenames and conflicting copies are rejected before snapshot creation.
    Incomplete system scans are recorded in discovery_warnings and printed to
    stderr, including when the available candidates satisfy every font role.
    """
    protected = (lock_path,)
    validate_report_destination(report_path, protected)
    protect_build_reports()
    cache = None
    published = False
    diagnostics: list[str] = []
    report = {
        "generator": REPORT_GENERATOR,
        "schema_version": 2,
        "status": "failed",
        "pdf_audit": "not_run",
        "font_directory": str(font_dir.resolve()),
        "discovery_warnings": diagnostics,
    }
    try:
        lock = load_lock(lock_path)
        fonts, errors = resolve(lock, font_dir, system=system, diagnostics=diagnostics)
        protected += tuple(Path(row["path"]) for row in fonts.values())
        validate_report_destination(report_path, protected)
        report.update(fonts=fonts, roles=lock["roles"], missing=errors)
        if errors:
            raise FontLockError(
                "Missing required fonts: "
                + ", ".join(e["required"] for e in errors)
                + f". Put matching files in {font_dir}; no other family will be substituted."
            )
        sources = snapshot_sources(fonts)
        cache = create_render_cache()
        for name, source in sources.items():
            shutil.copyfile(source, cache / name)
        for row in fonts.values():
            target = cache / row["staged_file"]
            copied = font_faces(target)
            if not any(
                face["face_index"] == row["face_index"]
                and row["postscript_name"] in face["postscript_names"]
                for face in copied
            ):
                raise FontLockError(f"Font identity changed while copying: {row['path']}")
        tex = cache / "fonts.tex"
        tex.write_text(latex_bindings(lock, fonts, cache), encoding="utf-8")
        snapshot = cache / "fonts.used.json"
        report.update(status="prepared", tex=tex.as_posix(), report=snapshot.as_posix())
        write_json(snapshot, report, protected)
        write_json(report_path, report, protected)
        published = True
        return report
    except (OSError, UnicodeError, FontLockError) as exc:
        report.update(status="failed", pdf_audit="not_run")
        report.pop("tex", None)
        report.pop("report", None)
        report["error"] = str(exc)
        write_json(report_path, report, protected)
        raise FontLockError(str(exc)) from exc
    finally:
        for warning in diagnostics:
            print(
                f"ZUFE fonts: system font discovery incomplete: {warning}",
                file=sys.stderr,
            )
        if cache is not None and not published:
            shutil.rmtree(cache)


def audit(report_path: Path, pdf: Path) -> dict:
    """Check embedded face names, separately reporting ordinary TeX math fonts.

    An audit failure can be retried with the same prepared snapshot. A failed
    preparation (pdf_audit=not_run) must still be corrected before auditing.
    """
    validate_report_destination(report_path, (pdf,))
    report = read_report(report_path)
    if report["status"] == "failed" and report["pdf_audit"] != "failed":
        raise FontLockError("Cannot audit a failed preparation")
    if not report.get("fonts"):
        raise FontLockError("Font report has no resolved fonts")
    # 重试只保留字体准备结果，不能把上一份 PDF 的检查数据带入本次失败报告。
    for field in ("embedded_fonts", "tex_math_fonts", "fonts_outside_lock", "unembedded_fonts"):
        report.pop(field, None)
    for row in report["fonts"].values():
        row.pop("pdf_presence", None)
    report.pop("error", None)
    report["generator"] = REPORT_GENERATOR
    report.update(status="failed", pdf_audit="failed", pdf=str(pdf.resolve()))
    try:
        result = subprocess.run(
            ["pdffonts", str(pdf)],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        names, unembedded = set(), []
        for line in result.stdout.splitlines()[2:]:
            fields = line.split()
            if len(fields) < 7:
                continue
            name = re.sub(r"^[A-Z]{6}\+", "", fields[0]).removesuffix("-Identity-H")
            names.add(name)
            if fields[-5] != "yes":
                unembedded.append(name)
        if not names:
            raise FontLockError("No fonts found in PDF")
        expected = {row["postscript_name"] for row in report["fonts"].values()}
        math_fonts = {
            name
            for name in names
            if re.fullmatch(r"(?:CM(?:R|MI|SY|EX|TI|BX)|MSAM|MSBM)\d+", name)
        }
        extra = sorted(names - expected - math_fonts)
        report.update(
            pdf=str(pdf.resolve()),
            embedded_fonts=sorted(names),
            tex_math_fonts=sorted(math_fonts),
            fonts_outside_lock=extra,
            unembedded_fonts=unembedded,
        )
        for row in report["fonts"].values():
            row["pdf_presence"] = (
                "embedded" if row["postscript_name"] in names else "unused"
            )
        if unembedded:
            raise FontLockError(
                "PDF contains unembedded fonts: " + ", ".join(unembedded)
            )
        report.update(
            status="review_required" if extra else "passed",
            pdf_audit="extra_fonts" if extra else "matched_names",
        )
        return report
    except (OSError, subprocess.SubprocessError, FontLockError) as exc:
        report["error"] = str(exc)
        raise FontLockError(str(exc)) from exc
    finally:
        write_json(report_path, report, (pdf,))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "check", "audit"))
    parser.add_argument(
        "--lock", type=Path, default=Path(__file__).with_name("fonts.lock.json")
    )
    parser.add_argument(
        "--font-dir",
        type=Path,
        default=Path(os.environ.get("ZUFE_FONT_DIR", DEFAULT_FONT_DIR)),
    )
    parser.add_argument("--report", type=Path, default=Path(".quarto/fonts.used.json"))
    parser.add_argument(
        "--no-system", action="store_true", help="Test only the supplied directory"
    )
    parser.add_argument("--pdf", type=Path)
    args = parser.parse_args()
    try:
        validate_report_destination(args.report, (args.lock,))
        if args.action == "audit":
            if args.pdf is None:
                raise FontLockError("audit requires --pdf")
            report = audit(args.report, args.pdf)
        else:
            report = prepare(
                args.lock, args.report, args.font_dir, system=not args.no_system
            )
        print(json.dumps(report, ensure_ascii=False))
        return 0 if report["status"] in ("prepared", "passed") else 1
    except (OSError, UnicodeError, FontLockError) as exc:
        print(f"ZUFE fonts: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
