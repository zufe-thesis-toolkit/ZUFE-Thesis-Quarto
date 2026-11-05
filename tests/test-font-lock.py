"""Portable font selection contracts, using small generated fonts without licenses."""

import contextlib
import importlib.util
import io
import json
import os
import struct
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "font_lock",
    Path(__file__).resolve().parents[1] / "_extensions/zufe-thesis/font_lock.py",
)
fl = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fl)


def sfnt(name="TestSong", version="Version 1.0", offset=0):
    strings, records = b"", b""
    for key, value in [(5, version), (6, name)]:
        data = value.encode("utf-16-be")
        records += struct.pack(">HHHHHH", 3, 1, 1033, key, len(data), len(strings))
        strings += data
    table = struct.pack(">HHH", 0, 2, 30) + records + strings
    return (
        struct.pack(">IHHHH", 0x10000, 1, 0, 0, 0)
        + struct.pack(">4sIII", b"name", 0, offset + 28, len(table))
        + table
    )


class FontLockTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="zufe font 空格 ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.local = self.root / "fonts"
        self.local.mkdir()
        self.font = self.local / "song.ttf"
        self.font.write_bytes(sfnt())
        self.system = self.root / "system.ttf"
        self.system.write_bytes(sfnt(version="Version 2.0"))
        roles = {r: "song" for r in fl.CJK_ROLES}
        roles.update({r: {s: "song" for s in fl.SHAPES} for r in fl.LATIN_ROLES})
        self.lock = {
            "schema_version": 2,
            "fonts": {"song": {"postscript_name": "TestSong", "file": "song.ttf"}},
            "roles": roles,
        }
        self.path = self.root / "fonts.lock.json"
        self.report = self.root / "report.json"
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.lock), encoding="utf-8")

    def resolve(self, **kwargs):
        return fl.resolve(fl.load_lock(self.path), self.local, **kwargs)

    def test_cli_default_directory_follows_extension_not_working_directory(self):
        with (
            contextlib.chdir(self.root),
            patch.dict(os.environ, {}, clear=True),
            patch.object(sys, "argv", ["font_lock.py", "check"]),
            patch.object(fl, "prepare", return_value={"status": "prepared"}) as prepare,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(fl.main(), 0)
        self.assertEqual(
            prepare.call_args.args[2],
            Path(fl.__file__).resolve().parent / "zufe-quarto-assets" / "fonts",
        )

    def test_identity_has_no_version_or_hash(self):
        self.assertEqual(
            fl.font_faces(self.font),
            [{"face_index": 0, "postscript_names": ["TestSong"]}],
        )

    def test_folder_wins_without_system_lookup(self):
        with patch.object(
            fl, "discover_system", side_effect=AssertionError("must not query system")
        ):
            fonts, errors = self.resolve()
        self.assertFalse(errors)
        self.assertEqual(fonts["song"]["path"], str(self.font.resolve()))
        self.assertEqual(fonts["song"]["source"], "fonts-directory")

    def test_missing_folder_uses_same_system_family(self):
        self.font.unlink()
        self.local.rmdir()
        with patch.object(fl, "discover_system", return_value=[self.system]):
            fonts, errors = self.resolve()
        self.assertFalse(errors)
        self.assertEqual(fonts["song"]["source"], "system")

    def test_partial_folder_resolves_individual_missing_faces(self):
        self.lock["fonts"]["hei"] = {"postscript_name": "TestHei", "file": "hei.ttf"}
        self.lock["roles"]["heiti"] = "hei"
        self.save()
        self.system.write_bytes(sfnt(name="TestHei"))
        with patch.object(fl, "discover_system", return_value=[self.system]):
            fonts, errors = self.resolve()
        self.assertFalse(errors)
        self.assertEqual(fonts["song"]["source"], "fonts-directory")
        self.assertEqual(fonts["hei"]["source"], "system")

    def test_renamed_font_uses_internal_identity(self):
        renamed = self.local / "名称有空格.ttf"
        self.font.rename(renamed)
        fonts, errors = self.resolve(system=False)
        self.assertFalse(errors)
        self.assertEqual(fonts["song"]["path"], str(renamed.resolve()))

    def test_filename_cannot_disguise_wrong_family(self):
        self.font.write_bytes(sfnt("OtherSong"))
        with (
            patch.object(fl, "discover_system", return_value=[self.system]),
            self.assertRaisesRegex(fl.FontLockError, "song.ttf is not TestSong"),
        ):
            self.resolve()

    def test_no_cross_family_fallback(self):
        self.font.unlink()
        self.system.write_bytes(sfnt("OtherSong"))
        with patch.object(fl, "discover_system", return_value=[self.system]):
            fonts, errors = self.resolve()
        self.assertFalse(fonts)
        self.assertEqual(errors[0]["required"], "TestSong")

    def test_different_version_and_bytes_are_accepted(self):
        self.font.write_bytes(sfnt(version="Version 99.0") + b"new release packaging")
        fonts, errors = self.resolve(system=False)
        self.assertFalse(errors)
        self.assertNotIn("version", fonts["song"])
        self.assertNotIn("sha256", fonts["song"])

    def test_same_family_multiple_files_use_hint_then_stable_path(self):
        other = self.local / "a.ttf"
        other.write_bytes(sfnt(version="Version 99"))
        fonts, _ = self.resolve(system=False)
        self.assertEqual(Path(fonts["song"]["path"]), self.font.resolve())
        self.font.rename(self.local / "z.ttf")
        fonts, _ = self.resolve(system=False)
        self.assertEqual(Path(fonts["song"]["path"]), other.resolve())

    def test_collection_face_index_is_discovered(self):
        self.font.unlink()
        first = sfnt(name="Other", offset=20)
        second = sfnt(offset=20 + len(first))
        collection = self.local / "set.ttc"
        collection.write_bytes(
            b"ttcf"
            + struct.pack(">IIII", 0x10000, 2, 20, 20 + len(first))
            + first
            + second
        )
        fonts, errors = self.resolve(system=False)
        self.assertFalse(errors)
        self.assertEqual(fonts["song"]["face_index"], 1)

    def test_corrupt_local_font_is_an_error(self):
        self.font.write_bytes(b"broken")
        with self.assertRaisesRegex(fl.FontLockError, "Unreadable font"):
            self.resolve(system=False)

    def test_legacy_hash_and_version_fields_are_rejected(self):
        for field in ("version", "sha256", "face_index"):
            with self.subTest(field=field):
                self.lock["fonts"]["song"][field] = "not used"
                self.save()
                with self.assertRaises(fl.FontLockError):
                    fl.load_lock(self.path)
                del self.lock["fonts"]["song"][field]

    def test_duplicate_json_keys_rejected(self):
        self.path.write_text('{"schema_version":1,"schema_version":2}')
        with self.assertRaisesRegex(fl.FontLockError, "Duplicate"):
            fl.load_lock(self.path)

    def test_unknown_field_rejected(self):
        self.lock["fallback"] = True
        self.save()
        with self.assertRaises(fl.FontLockError):
            fl.load_lock(self.path)

    def test_tex_injection_is_not_a_filename(self):
        self.lock["fonts"]["song"]["file"] = "x}\\input{other}.ttf"
        self.save()
        with self.assertRaises(fl.FontLockError):
            fl.load_lock(self.path)

    def test_optical_size_gaps_rejected(self):
        self.lock["roles"]["latin-mono"]["regular"] = [
            {"range": "-9", "font": "song"},
            {"range": "10-", "font": "song"},
        ]
        self.save()
        with self.assertRaisesRegex(fl.FontLockError, "gaps"):
            fl.load_lock(self.path)

    def test_incomplete_roles_rejected(self):
        del self.lock["roles"]["heiti"]
        self.save()
        with self.assertRaises(fl.FontLockError):
            fl.load_lock(self.path)

    def test_report_cannot_overwrite_lock(self):
        before = self.path.read_bytes()
        with self.assertRaisesRegex(fl.FontLockError, "overwrite"):
            fl.prepare(self.path, self.path, self.local, system=False)
        self.assertEqual(before, self.path.read_bytes())

    def test_prepare_unicode_project_and_refresh_changed_source(self):
        before = self.path.read_bytes()
        with contextlib.chdir(self.root):
            report = fl.prepare(self.path, self.report, self.local, system=False)
            tex = Path(report["tex"]).read_text()
            self.assertIn("Path={.quarto/zufe-fonts/}", tex)
            self.assertIn(r"\renewcommand{\xihei}{\heiti}", tex)
            self.assertIn("AutoFakeBold,AutoFakeSlant", tex)
            self.assertNotIn("FakeBold=4", tex)
            self.font.write_bytes(sfnt(version="Version 3"))
            fl.prepare(self.path, self.report, self.local, system=False)
            self.assertEqual(
                Path(".quarto/zufe-fonts/song.ttf").read_bytes(), self.font.read_bytes()
            )
        self.assertEqual(before, self.path.read_bytes())

    def test_failure_clears_success_report(self):
        fl.write_json(self.report, {"status": "passed"})
        self.font.unlink()
        with self.assertRaisesRegex(
            fl.FontLockError, "Missing required fonts: TestSong"
        ):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.assertEqual(json.loads(self.report.read_text())["status"], "failed")

    def test_windows_system_and_user_registration(self):
        fake = types.SimpleNamespace(
            HKEY_LOCAL_MACHINE="machine", HKEY_CURRENT_USER="user"
        )
        fake.OpenKey = lambda hive, key: contextlib.nullcontext(hive)
        fake.QueryInfoKey = lambda key: (0, 1, 0)
        fake.EnumValue = lambda key, index: (
            "Test Font",
            "system.ttf" if key == "machine" else "user.ttf",
            1,
        )
        with (
            patch.dict(sys.modules, {"winreg": fake}),
            patch.dict(
                os.environ,
                {
                    "WINDIR": str(self.root / "win"),
                    "LOCALAPPDATA": str(self.root / "local"),
                },
            ),
        ):
            paths = fl.windows_font_paths()
        self.assertIn(self.root / "win/Fonts/system.ttf", paths)
        self.assertIn(self.root / "local/Microsoft/Windows/Fonts/user.ttf", paths)

    def test_linux_fontconfig(self):
        with (
            patch.object(fl.sys, "platform", "linux"),
            patch.object(fl, "command_lines", return_value=[str(self.system)]),
        ):
            self.assertIn(self.system.resolve(), fl.discover_system([]))

    def test_macos_coretext(self):
        with (
            patch.object(fl.sys, "platform", "darwin"),
            patch.object(fl, "mac_font_paths", return_value={self.system}),
            patch.object(fl, "command_lines", return_value=[]),
        ):
            self.assertIn(self.system.resolve(), fl.discover_system([]))

    def test_pdf_wrong_family_requires_review(self):
        self.audit_case(
            "ABCDEF+OtherSong CID TrueType Identity-H yes yes yes 4 0",
            "review_required",
        )

    def test_pdf_subset_prefix_and_math_are_accepted(self):
        self.audit_case(
            "ABCDEF+TestSong CID TrueType Identity-H yes yes yes 4 0\nBCDEFG+CMR10 Type 1 Builtin yes yes yes 5 0",
            "passed",
        )

    def test_pdf_unembedded_font_fails(self):
        with self.assertRaisesRegex(fl.FontLockError, "unembedded"):
            self.audit_case("TestSong CID TrueType Identity-H no no yes 4 0", "failed")

    def audit_case(self, lines, expected):
        fl.write_json(
            self.report,
            {"status": "prepared", "fonts": {"song": {"postscript_name": "TestSong"}}},
        )
        output = "name type encoding emb sub uni object ID\n----\n" + lines + "\n"
        with patch.object(
            fl.subprocess, "run", return_value=types.SimpleNamespace(stdout=output)
        ):
            report = fl.audit(self.report, self.root / "sample.pdf")
        self.assertEqual(report["status"], expected)

    def test_default_profile_binds_black_headings_and_song_body(self):
        lock = fl.load_lock(Path(fl.__file__).with_name("fonts.lock.json"))
        for role, name in [
            ("songti", "SimSun"),
            ("heiti", "SimHei"),
            ("kaishu", "KaiTi"),
            ("fangsong", "FangSong"),
            ("lishu", "LiSu"),
        ]:
            self.assertEqual(
                lock["fonts"][lock["roles"][role]]["postscript_name"], name
            )


if __name__ == "__main__":
    unittest.main()
