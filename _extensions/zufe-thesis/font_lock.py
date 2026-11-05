# SPDX-License-Identifier: AGPL-3.0-or-later
"""Resolve exact font faces: project fonts first, then the same system family.

Python 3.10+, standard library only. No version/hash checks, installation or downloads.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

CJK_ROLES = ("songti", "heiti", "kaishu", "fangsong", "lishu")
LATIN_ROLES = ("latin-main", "latin-sans", "latin-mono")
SHAPES = ("regular", "bold", "italic", "bold_italic")
SUFFIXES = (".ttf", ".otf", ".ttc")
DEFAULT_FONT_DIR = Path(__file__).resolve().parent / "zufe-quarto-assets" / "fonts"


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


def command_lines(command: list[str]) -> list[str]:
    """Query an optional discovery tool without a shell or implicit downloads."""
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
    except (OSError, subprocess.SubprocessError):
        return []


def mac_font_paths() -> set[Path]:
    """Enumerate already available CoreText font URLs; never request activation."""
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
    array = descriptors(collection)
    paths = set()
    try:
        for i in range(count(array) if array else 0):
            url = attr(at(array, i), key)
            if not url:
                continue
            value = urlpath(url, 0)
            try:
                if value:
                    buf = ctypes.create_string_buffer(length(value) * 4 + 1)
                    if string(value, buf, len(buf), 0x08000100):
                        paths.add(Path(buf.value.decode("utf-8")))
            finally:
                if value:
                    release(value)
                release(url)
    finally:
        if array:
            release(array)
        if collection:
            release(collection)
    return paths


def windows_font_paths() -> set[Path]:
    """Read both per-user and system font registrations without admin privileges."""
    import winreg

    paths = set()
    system = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    user = (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        / "Microsoft/Windows/Fonts"
    )
    for hive, base in (
        (winreg.HKEY_LOCAL_MACHINE, system),
        (winreg.HKEY_CURRENT_USER, user),
    ):
        try:
            with winreg.OpenKey(
                hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
            ) as key:
                for index in range(winreg.QueryInfoKey(key)[1]):
                    _, value, _ = winreg.EnumValue(key, index)
                    if isinstance(value, str):
                        path = Path(os.path.expandvars(value))
                        paths.add(path if path.is_absolute() else base / path)
        except OSError:
            continue
    return paths


def discover_system(hints: list[str]) -> list[Path]:
    """Read native registrations, Fontconfig and TeX's installed font tree."""
    paths = {Path(p) for p in command_lines(["fc-list", "--format=%{file}\n"]) if p}
    if sys.platform == "darwin":
        paths.update(mac_font_paths())
        # Office fonts need not be registered with CoreText for other applications.
        for root in (Path("/Applications"), Path.home() / "Applications"):
            for app in ("Word", "Excel", "PowerPoint"):
                folder = root / f"Microsoft {app}.app/Contents/Resources/DFonts"
                if folder.is_dir():
                    paths.update(
                        p for p in folder.iterdir() if p.suffix.lower() in SUFFIXES
                    )
    elif sys.platform == "win32":
        paths.update(windows_font_paths())
    for hint in hints:
        paths.update(Path(p) for p in command_lines(["kpsewhich", "--all", hint]) if p)
    return sorted({p.resolve() for p in paths if p.is_file()}, key=str)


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
        for identity, font in lock["fonts"].items():
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", identity):
                raise FontLockError(f"Invalid font ID: {identity}")
            if set(font) != {"postscript_name", "file"}:
                raise FontLockError(
                    f"Font {identity} needs only postscript_name and file"
                )
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", font["postscript_name"]):
                raise FontLockError(f"Invalid PostScript face name: {identity}")
            if not re.fullmatch(
                r"[A-Za-z0-9_.-]+\.(ttf|otf|ttc)", font["file"], re.IGNORECASE
            ):
                raise FontLockError(f"Invalid filename: {identity}")
        used = set()
        for role, binding in lock["roles"].items():
            if role in CJK_ROLES:
                if not isinstance(binding, str) or binding not in lock["fonts"]:
                    raise FontLockError(f"Invalid binding for {role}")
                used.add(binding)
                continue
            if set(binding) != set(SHAPES):
                raise FontLockError(f"All four Latin shapes are required: {role}")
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
                        r"(?:\d+(?:\.\d+)?)?-(?:\d+(?:\.\d+)?)?", optical["range"]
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
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as exc:
        raise FontLockError(f"Malformed font lock: {exc}") from exc


def inventory(paths: list[Path], *, strict: bool = False) -> list[tuple[Path, dict]]:
    result = []
    for path in paths:
        try:
            result.extend((path.resolve(), face) for face in font_faces(path))
        except (OSError, FontLockError, struct.error) as exc:
            if strict:
                raise FontLockError(
                    f"Unreadable font in fonts directory: {path}: {exc}"
                ) from exc
    return result


def resolve(lock: dict, font_dir: Path, *, system: bool = True) -> tuple[dict, list]:
    """Select each face from the local directory before considering system candidates.

    Internal PostScript names distinguish SimHei from a different blackface family.
    Filename hints never establish identity. Collection face indices are discovered.
    Same-name releases are accepted; paths provide a deterministic tie-breaker.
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
    local = inventory(local_paths, strict=True)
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
        inventory(discover_system([lock["fonts"][key]["file"] for key in missing]))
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


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".font-report-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        os.replace(temporary, path)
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
            if name(identity).endswith(".ttc")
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
            SHAPES, ("Upright", "Bold", "Italic", "BoldItalic")
        ):
            value = binding[shape]
            identity = value if isinstance(value, str) else value[0]["font"]
            options.append(tex_shape + "Font={" + name(identity) + "}")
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


def prepare(
    lock_path: Path, report_path: Path, font_dir: Path, *, system: bool = True
) -> dict:
    """Resolve faces and create disposable safe-path copies for XeLaTeX.

    Copies are refreshed on every preparation. No content fingerprints are stored.
    Relative ASCII paths avoid TeX quoting issues in Unicode/space-containing projects.
    """
    if (
        report_path.resolve() == lock_path.resolve()
        or report_path.suffix.lower() in SUFFIXES
    ):
        raise FontLockError("Report path must not overwrite the font lock or a font")
    report = {
        "schema_version": 2,
        "status": "failed",
        "pdf_audit": "not_run",
        "font_directory": str(font_dir.resolve()),
    }
    try:
        lock = load_lock(lock_path)
        fonts, errors = resolve(lock, font_dir, system=system)
        report.update(fonts=fonts, roles=lock["roles"], missing=errors)
        if errors:
            raise FontLockError(
                "Missing required fonts: "
                + ", ".join(e["required"] for e in errors)
                + f". Put matching files in {font_dir}; no other family will be substituted."
            )
        cache = Path(".quarto/zufe-fonts")
        cache.mkdir(parents=True, exist_ok=True)
        for identity, row in fonts.items():
            source = Path(row["path"])
            with source.open("rb") as stream:
                signature = stream.read(4)
            suffix = (
                ".ttc"
                if signature == b"ttcf"
                else ".otf"
                if signature == b"OTTO"
                else ".ttf"
            )
            row["staged_file"] = identity + suffix
            target = cache / row["staged_file"]
            if source.resolve() == target.resolve():
                raise FontLockError(
                    "Build cache cannot be used as a source font directory"
                )
            shutil.copyfile(source, target)
        tex = cache / "fonts.tex"
        tex.write_text(latex_bindings(lock, fonts, cache), encoding="utf-8")
        report.update(status="prepared", tex=tex.as_posix())
        return report
    except (OSError, FontLockError) as exc:
        report["error"] = str(exc)
        raise
    finally:
        write_json(report_path, report)


def audit(report_path: Path, pdf: Path) -> dict:
    """Check embedded face names, separately reporting ordinary TeX math fonts."""
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report["status"] not in ("prepared", "passed", "review_required"):
        raise FontLockError("Cannot audit a failed preparation")
    report.pop("error", None)
    report.update(status="failed", pdf_audit="failed")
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
        write_json(report_path, report)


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
        if (
            args.report.resolve() == args.lock.resolve()
            or args.report.suffix.lower() in SUFFIXES
        ):
            raise FontLockError(
                "Report path must not overwrite the font lock or a font"
            )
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
    except (OSError, FontLockError) as exc:
        print(f"ZUFE fonts: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
