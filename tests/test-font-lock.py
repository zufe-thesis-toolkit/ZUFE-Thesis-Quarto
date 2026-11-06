"""Portable font selection contracts, using small generated fonts without licenses."""

import concurrent.futures
import contextlib
import importlib.util
import io
import json
import os
import struct
import subprocess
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

    def test_packaging_stages_directory_and_system_fonts_without_filename_collisions(self):
        spec = importlib.util.spec_from_file_location("packaging_checks", Path(__file__).with_name("test-packaging.py"))
        packaging = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(packaging)
        # 两个系统路径可有同名字体文件；离线副本仍须保留两个不同字形。
        self.lock["fonts"]["hei"] = {"postscript_name": "TestHei", "file": "hei.ttf"}
        self.lock["roles"]["heiti"] = "hei"
        self.save()
        other = self.root / "other/system.ttf"
        other.parent.mkdir()
        other.write_bytes(sfnt("TestHei"))
        for mode in ("mixed", "system-only", "cross-hint"):
            if mode == "system-only":
                self.font.unlink()
                self.local.rmdir()
            if mode == "cross-hint":
                # 系统文件可以合法地与另一字形的提示名同名。
                self.system = self.system.rename(self.root / "hei.ttf")
            with self.subTest(mode=mode), patch.object(
                packaging.font_loader, "discover_system", return_value=[self.system, other]
            ):
                destination = self.root / mode
                selected = packaging.stage_test_fonts(self.local, destination, self.path)
                self.assertEqual(selected["song"]["source"], "fonts-directory" if mode == "mixed" else "system")
                self.assertEqual(selected["hei"]["source"], "system")
                copied, missing = fl.resolve(fl.load_lock(self.path), destination, system=False)
                self.assertFalse(missing)
                self.assertEqual(set(copied), {"song", "hei"})
        with patch.object(packaging.font_loader, "discover_system", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "Missing required fonts"):
                packaging.stage_test_fonts(self.local, self.root / "missing", self.path)
        self.assertFalse((self.root / "missing").exists())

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

    def test_unreadable_matching_system_candidate_warns_and_uses_another_copy(self):
        self.font.unlink()
        broken = self.root / "song.ttf"
        unrelated = self.root / "unrelated.ttf"
        broken.write_bytes(b"broken")
        unrelated.write_bytes(b"broken")
        read_faces = fl.font_faces
        for error in (None, PermissionError("font cannot be opened")):
            with self.subTest(error=type(error).__name__):

                def font_faces(path, error=error):
                    if path == broken and error is not None:
                        raise error
                    return read_faces(path)

                diagnostics = []
                with (
                    patch.object(
                        fl,
                        "discover_system",
                        return_value=[broken, unrelated, self.system],
                    ),
                    patch.object(fl, "font_faces", side_effect=font_faces),
                ):
                    fonts, errors = self.resolve(diagnostics=diagnostics)
                self.assertFalse(errors)
                self.assertEqual(fonts["song"]["path"], str(self.system.resolve()))
                self.assertEqual(len(diagnostics), 1)
                self.assertIn(str(broken), diagnostics[0])
                self.assertNotIn(str(unrelated), diagnostics[0])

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

    def test_unrelated_corrupt_font_does_not_block_matching_fonts(self):
        (self.local / "unrelated.ttf").write_bytes(b"broken")
        fonts, errors = self.resolve(system=False)
        self.assertFalse(errors)
        self.assertEqual(fonts["song"]["postscript_name"], "TestSong")

    def test_case_colliding_ids_are_rejected_before_staging(self):
        self.lock["fonts"]["SONG"] = {"postscript_name": "TestHei", "file": "hei.ttf"}
        self.lock["roles"]["heiti"] = "SONG"
        self.save()
        with self.assertRaisesRegex(fl.FontLockError, "only by case"):
            fl.load_lock(self.path)

    def test_windows_device_names_are_rejected_on_every_platform(self):
        for name in ("CON", "aux", "NUL", "COM1", "lpt9"):
            with self.subTest(name=name):
                self.lock["fonts"][name] = self.lock["fonts"]["song"]
                self.save()
                with self.assertRaisesRegex(fl.FontLockError, "Invalid font ID"):
                    fl.load_lock(self.path)
                del self.lock["fonts"][name]
                self.lock["fonts"]["song"]["file"] = name + ".ttf"
                self.save()
                with self.assertRaisesRegex(fl.FontLockError, "Invalid filename"):
                    fl.load_lock(self.path)
                self.lock["fonts"]["song"]["file"] = "song.ttf"

    def test_invalid_utf8_lock_has_a_domain_error(self):
        self.path.write_bytes(b"\xff\xfe")
        with self.assertRaisesRegex(fl.FontLockError, "Malformed font lock"):
            fl.load_lock(self.path)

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

    def test_report_does_not_overwrite_source_or_unknown_json_even_on_failure(self):
        for filename in ("index.qmd", "settings.json", "chapter.tex"):
            for valid_lock in (True, False):
                with self.subTest(filename=filename, valid_lock=valid_lock):
                    destination = self.root / filename
                    original = b'{"user": "keep this source"}\n'
                    destination.write_bytes(original)
                    lock = self.path if valid_lock else self.root / "missing.json"
                    with self.assertRaises(fl.FontLockError):
                        fl.prepare(lock, destination, self.local, system=False)
                    self.assertEqual(destination.read_bytes(), original)

    def test_report_rejects_symlink_and_hardlink_inputs(self):
        original = self.path.read_bytes()
        try:
            self.report.symlink_to(self.path)
        except OSError:
            self.skipTest("Creating symlinks requires additional privileges")
        with self.assertRaisesRegex(fl.FontLockError, "link"):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.report.unlink()
        os.link(self.path, self.report)
        with self.assertRaisesRegex(fl.FontLockError, "link"):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.assertEqual(self.path.read_bytes(), original)

    def test_existing_malformed_report_is_preserved_with_friendly_error(self):
        for content in (b"\xff\xfe", b"[]", b'{"status": []}', b"{incomplete"):
            self.report.write_bytes(content)
            with self.assertRaises(fl.FontLockError):
                fl.audit(self.report, self.root / "any.pdf")
            self.assertEqual(self.report.read_bytes(), content)

    def test_only_default_report_can_migrate_legacy_ownership(self):
        with contextlib.chdir(self.root):
            result = fl.prepare(self.path, self.report, self.local, system=False)
            del result["generator"]
            self.report.write_text(json.dumps(result))
            with self.assertRaisesRegex(fl.FontLockError, "not a font report"):
                fl.prepare(self.path, self.report, self.local, system=False)
            default = Path(".quarto/fonts.used.json")
            default.write_text(json.dumps(result))
            fl.prepare(self.path, default, self.local, system=False)
            self.assertEqual(
                json.loads(default.read_text())["generator"], fl.REPORT_GENERATOR
            )

    def test_prepare_unicode_project_and_refresh_changed_source(self):
        before = self.path.read_bytes()
        with contextlib.chdir(self.root):
            report = fl.prepare(self.path, self.report, self.local, system=False)
            self.assertRegex(Path(report["tex"]).parent.name, r"^run-[0-9a-f]{32}$")
            tex = Path(report["tex"]).read_text()
            self.assertIn("Path={" + str(Path(report["tex"]).parent) + "/}", tex)
            self.assertIn(r"\renewcommand{\xihei}{\heiti}", tex)
            self.assertIn("AutoFakeBold,AutoFakeSlant", tex)
            self.assertNotIn("FakeBold=4", tex)
            self.font.write_bytes(sfnt(version="Version 3"))
            later = fl.prepare(self.path, self.report, self.local, system=False)
            self.assertNotEqual(report["tex"], later["tex"])
            self.assertEqual(
                (Path(later["tex"]).parent / "song.ttf").read_bytes(),
                self.font.read_bytes(),
            )
            self.assertNotEqual(
                (Path(report["tex"]).parent / "song.ttf").read_bytes(),
                self.font.read_bytes(),
            )
            self.assertEqual(Path(report["tex"]).read_text(), tex)
            self.assertTrue(Path(report["report"]).is_file())
        self.assertEqual(before, self.path.read_bytes())

    def test_snapshot_preserves_source_basename_and_case(self):
        original = self.font.rename(self.local / "Timesi.TTF")
        with contextlib.chdir(self.root):
            result = fl.prepare(self.path, self.report, self.local, system=False)
            snapshot = Path(result["tex"]).parent
            self.assertEqual(result["fonts"]["song"]["staged_file"], "Timesi.TTF")
            self.assertEqual((snapshot / original.name).read_bytes(), original.read_bytes())
            self.assertFalse((snapshot / "song.ttf").exists())
            self.assertIn("ItalicFont={Timesi.TTF}", Path(result["tex"]).read_text())

    def test_snapshot_shares_identical_collection_and_keeps_uppercase_extension(self):
        self.font.unlink()
        first = sfnt(name="TestHei", offset=20)
        second = sfnt(offset=20 + len(first))
        collection = self.local / "Original.TTC"
        collection.write_bytes(
            b"ttcf" + struct.pack(">IIII", 0x10000, 2, 20, 20 + len(first))
            + first + second
        )
        self.lock["fonts"]["hei"] = {"postscript_name": "TestHei", "file": "hei.ttf"}
        self.lock["roles"]["heiti"] = "hei"
        self.save()
        with contextlib.chdir(self.root), patch.object(fl.shutil, "copyfile", wraps=fl.shutil.copyfile) as copy:
            result = fl.prepare(self.path, self.report, self.local, system=False)
            copy.assert_called_once()
            self.assertEqual({row["staged_file"] for row in result["fonts"].values()}, {"Original.TTC"})
            tex = Path(result["tex"]).read_text()
            self.assertIn("FontIndex=0", tex)
            self.assertIn("FontIndex=1", tex)
            self.assertEqual((Path(result["tex"]).parent / collection.name).read_bytes(), collection.read_bytes())

    def test_conflicting_source_basenames_fail_before_copy_and_preserve_prior_snapshot(self):
        with contextlib.chdir(self.root):
            prior = fl.prepare(self.path, self.report, self.local, system=False)
            prior_files = {path: path.read_bytes() for path in Path(prior["tex"]).parent.iterdir()}
            self.font.unlink()
            self.lock["fonts"]["hei"] = {"postscript_name": "TestHei", "file": "hei.ttf"}
            self.lock["roles"]["heiti"] = "hei"
            self.save()
            for index, filename in enumerate(("shared.ttf", "SHARED.TTF")):
                song = self.root / str(index) / "song/shared.ttf"
                hei = self.root / str(index) / "hei" / filename
                for path, name in ((song, "TestSong"), (hei, "TestHei")):
                    path.parent.mkdir(parents=True)
                    path.write_bytes(sfnt(name))
                with (
                    self.subTest(filename=filename),
                    patch.object(fl, "discover_system", return_value=[song, hei]),
                    patch.object(fl.shutil, "copyfile") as copy,
                    patch.object(fl, "create_render_cache") as create,
                    self.assertRaisesRegex(fl.FontLockError, "basenames collide"),
                ):
                    fl.prepare(self.path, self.report, self.local)
                copy.assert_not_called()
                create.assert_not_called()
                self.assertEqual({path: path.read_bytes() for path in prior_files}, prior_files)

    def test_unsafe_source_basename_fails_before_snapshot_creation(self):
        for filename in ("name with spaces.ttf", "name%.ttf", "名称.ttf", "CON.ttf"):
            renamed = self.font.rename(self.local / filename)
            try:
                with (
                    self.subTest(filename=filename),
                    contextlib.chdir(self.root),
                    patch.object(fl, "create_render_cache") as create,
                    self.assertRaisesRegex(fl.FontLockError, "not safe for TeX"),
                ):
                    fl.prepare(self.path, self.report, self.local, system=False)
                create.assert_not_called()
                self.assertEqual(renamed.read_bytes(), sfnt())
            finally:
                renamed.rename(self.font)

    def test_failure_clears_success_report(self):
        with contextlib.chdir(self.root):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.font.unlink()
        with (
            self.assertRaisesRegex(
                fl.FontLockError, "Missing required fonts: TestSong"
            ),
            contextlib.chdir(self.root),
        ):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.assertEqual(json.loads(self.report.read_text())["status"], "failed")

    def test_failed_staging_removes_its_partial_snapshot(self):
        with (
            contextlib.chdir(self.root),
            patch.object(fl.shutil, "copyfile", side_effect=OSError("copy failed")),
            self.assertRaisesRegex(fl.FontLockError, "copy failed"),
        ):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.assertFalse(list((self.root / ".quarto/zufe-fonts").glob("run-*")))
        self.assertEqual(json.loads(self.report.read_text())["status"], "failed")

    def test_changed_source_identity_during_copy_is_rejected(self):
        def changed_copy(source, destination):
            destination.write_bytes(sfnt("ChangedFamily"))

        with (
            contextlib.chdir(self.root),
            patch.object(fl.shutil, "copyfile", side_effect=changed_copy),
            self.assertRaisesRegex(fl.FontLockError, "identity changed"),
        ):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.assertFalse(list((self.root / ".quarto/zufe-fonts").glob("run-*")))
        self.assertEqual(self.font.read_bytes(), sfnt())

    def test_interrupted_copy_removes_its_partial_snapshot(self):
        with (
            contextlib.chdir(self.root),
            patch.object(fl.shutil, "copyfile", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.assertFalse(list((self.root / ".quarto/zufe-fonts").glob("run-*")))

    def test_cache_symlink_does_not_modify_source_font_directory(self):
        cache = self.root / ".quarto"
        cache.mkdir()
        try:
            (cache / "zufe-fonts").symlink_to(self.local, target_is_directory=True)
        except OSError:
            self.skipTest("Creating symlinks requires additional privileges")
        with (
            contextlib.chdir(self.root),
            self.assertRaisesRegex(fl.FontLockError, "symbolic link"),
        ):
            fl.prepare(self.path, self.report, self.local, system=False)
        self.assertEqual(list(self.local.iterdir()), [self.font])
        self.assertEqual(self.font.read_bytes(), sfnt())

    def test_failed_legacy_default_report_can_be_replaced(self):
        with contextlib.chdir(self.root):
            Path(".quarto").mkdir()
            default = Path(".quarto/fonts.used.json")
            default.write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "status": "failed",
                        "pdf_audit": "not_run",
                        "font_directory": str(self.local),
                        "error": "old missing lock",
                    }
                )
            )
            fl.prepare(self.path, default, self.local, system=False)
            self.assertEqual(fl.read_report(default)["status"], "prepared")

    def test_cache_preserves_ignore_rules_and_hides_fonts_and_latest_report(self):
        with contextlib.chdir(self.root):
            Path(".quarto").mkdir()
            guard = Path(".quarto/.gitignore")
            guard.write_text("existing-rule/\n")
            result = fl.prepare(self.path, self.report, self.local, system=False)
            self.assertEqual(
                guard.read_text(), "existing-rule/\n/zufe-fonts/\n/fonts.used.json\n"
            )
            self.assertTrue(Path(result["report"]).is_file())

    def test_parallel_preparations_keep_separate_font_snapshots(self):
        other = self.root / "other-fonts"
        other.mkdir()
        (other / "song.ttf").write_bytes(sfnt("TestHei"))
        other_lock = self.root / "other.lock.json"
        data = json.loads(self.path.read_text())
        data["fonts"]["song"]["postscript_name"] = "TestHei"
        other_lock.write_text(json.dumps(data))

        def run(lock, directory):
            completed = subprocess.run(
                [
                    sys.executable,
                    str(Path(fl.__file__).resolve()),
                    "prepare",
                    "--no-system",
                    "--lock",
                    str(lock),
                    "--font-dir",
                    str(directory),
                ],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            return json.loads(completed.stdout)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            a = executor.submit(run, self.path, self.local)
            b = executor.submit(run, other_lock, other)
            results = (a.result(), b.result())
        self.assertNotEqual(results[0]["tex"], results[1]["tex"])
        for report, expected in zip(results, ("TestSong", "TestHei")):
            cache = self.root / Path(report["tex"]).parent
            self.assertEqual(
                fl.font_faces(cache / "song.ttf")[0]["postscript_names"], [expected]
            )
            saved = fl.read_report(self.root / report["report"])
            self.assertEqual(saved["fonts"]["song"]["postscript_name"], expected)
        self.assertEqual(
            fl.read_report(self.root / ".quarto/fonts.used.json")["status"], "prepared"
        )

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

    def test_windows_unreadable_value_keeps_later_values_and_other_hive(self):
        fake = types.SimpleNamespace(
            HKEY_LOCAL_MACHINE="machine", HKEY_CURRENT_USER="user"
        )
        fake.OpenKey = lambda hive, key: contextlib.nullcontext(hive)
        fake.QueryInfoKey = lambda key: (0, 3 if key == "machine" else 1, 0)

        def enum_value(key, index):
            if key == "machine" and index == 1:
                raise OSError("one registration cannot be read")
            return "Test Font", f"{key}-{index}.ttf", 1

        fake.EnumValue = enum_value
        diagnostics = []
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
            paths = fl.windows_font_paths(diagnostics=diagnostics)
        self.assertEqual(
            paths,
            {
                self.root / "win/Fonts/machine-0.ttf",
                self.root / "win/Fonts/machine-2.ttf",
                self.root / "local/Microsoft/Windows/Fonts/user-0.ttf",
            },
        )
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("HKEY_LOCAL_MACHINE value 1", diagnostics[0])
        self.assertIn("one registration cannot be read", diagnostics[0])

    def test_windows_missing_hive_is_quiet_but_unreadable_hive_is_reported(self):
        fake = types.SimpleNamespace(
            HKEY_LOCAL_MACHINE="machine", HKEY_CURRENT_USER="user"
        )
        fake.QueryInfoKey = lambda key: (0, 1, 0)
        fake.EnumValue = lambda key, index: ("User Font", str(self.system), 1)
        for error in (FileNotFoundError("not installed"), PermissionError("denied")):
            with self.subTest(error=type(error).__name__):

                def open_key(hive, key, error=error):
                    if hive == "machine":
                        raise error
                    return contextlib.nullcontext(hive)

                fake.OpenKey = open_key
                diagnostics = []
                with patch.dict(sys.modules, {"winreg": fake}):
                    paths = fl.windows_font_paths(diagnostics=diagnostics)
                self.assertEqual(paths, {self.system})
                self.assertEqual(
                    len(diagnostics), int(isinstance(error, PermissionError))
                )
                if diagnostics:
                    self.assertIn("HKEY_LOCAL_MACHINE", diagnostics[0])

    @unittest.skipUnless(
        sys.platform == "win32", "Requires native Windows registration"
    )
    def test_native_windows_registration_finds_readable_font(self):
        paths = fl.windows_font_paths(diagnostics=[])
        self.assertTrue(any(fl.inventory([path]) for path in paths if path.is_file()))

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
            patch.object(fl, "directory_font_paths", return_value=set()),
        ):
            self.assertIn(self.system.resolve(), fl.discover_system([]))

    def test_macos_unreadable_office_directory_keeps_other_discovery_sources(self):
        fc_font = self.root / "fontconfig.ttf"
        fc_font.write_bytes(sfnt())
        tex_font = self.root / "tex.ttf"
        tex_font.write_bytes(sfnt())
        word = Path("/Applications/Microsoft Word.app/Contents/Resources/DFonts")
        excel = Path("/Applications/Microsoft Excel.app/Contents/Resources/DFonts")

        def entries(folder):
            if folder == word:
                yield self.font
                raise PermissionError("Office directory became unreadable")
            if folder == excel:
                yield self.system
            else:
                raise FileNotFoundError(str(folder))

        diagnostics = []
        with (
            patch.object(fl.sys, "platform", "darwin"),
            patch.object(fl, "mac_font_paths", return_value=set()),
            patch.object(
                fl, "command_lines", side_effect=[[str(fc_font)], [], [str(tex_font)]]
            ) as command,
            patch.object(Path, "iterdir", entries),
        ):
            paths = fl.discover_system(["tex.ttf"], diagnostics=diagnostics)
        self.assertEqual(
            set(paths),
            {p.resolve() for p in (self.font, self.system, fc_font, tex_font)},
        )
        self.assertEqual(
            command.call_args_list[-1].args[0], ["kpsewhich", "--all", "tex.ttf"]
        )
        self.assertEqual(len(diagnostics), 1)
        self.assertIn(str(word), diagnostics[0])
        self.assertIn("PermissionError", diagnostics[0])

    def test_macos_coretext_failure_keeps_fontconfig_and_tex_candidates(self):
        for error in (OSError("load failed"), AttributeError("missing symbol")):
            with self.subTest(error=type(error).__name__):
                diagnostics = []
                with (
                    patch.object(fl.sys, "platform", "darwin"),
                    patch.object(fl, "mac_font_paths", side_effect=error),
                    patch.object(
                        fl,
                        "command_lines",
                        side_effect=[[str(self.system)], [], [str(self.font)]],
                    ),
                    patch.object(Path, "iterdir", side_effect=FileNotFoundError),
                ):
                    paths = fl.discover_system(["song.ttf"], diagnostics=diagnostics)
                self.assertEqual(
                    set(paths), {self.system.resolve(), self.font.resolve()}
                )
                self.assertEqual(len(diagnostics), 1)
                self.assertIn("CoreText", diagnostics[0])
                self.assertIn(str(error), diagnostics[0])

    def test_macos_unreadable_descriptor_keeps_other_paths_and_releases_objects(self):
        released = []
        font_paths = [str(self.font), "unreadable", str(self.system)]

        def attribute(index, key):
            if index == 1:
                raise OSError("descriptor cannot be read")
            return font_paths[index]

        def copy_string(value, buffer, capacity, encoding):
            buffer.value = value.encode("utf-8")
            return True

        cf = types.SimpleNamespace(
            CFArrayGetCount=lambda array: 3,
            CFArrayGetValueAtIndex=lambda array, index: index,
            CFURLCopyFileSystemPath=lambda url, style: url,
            CFStringGetLength=lambda value: len(value),
            CFStringGetCString=copy_string,
            CFRelease=lambda value: released.append(value),
        )
        ct = types.SimpleNamespace(
            CTFontCollectionCreateFromAvailableFonts=lambda options: "collection",
            CTFontCollectionCreateMatchingFontDescriptors=lambda collection: "array",
            CTFontDescriptorCopyAttribute=attribute,
        )
        pointer = types.SimpleNamespace(in_dll=lambda library, key: "url-key")
        diagnostics = []
        with (
            patch.object(fl.ctypes, "CDLL", side_effect=[cf, ct]),
            patch.object(fl.ctypes, "c_void_p", pointer),
        ):
            paths = fl.mac_font_paths(diagnostics=diagnostics)
        self.assertEqual(paths, {self.font, self.system})
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("CoreText descriptor 1", diagnostics[0])
        self.assertEqual(released[-2:], ["array", "collection"])
        self.assertEqual(released.count(str(self.font)), 2)
        self.assertEqual(released.count(str(self.system)), 2)

    @unittest.skipUnless(sys.platform == "darwin", "Requires native macOS CoreText")
    def test_native_macos_coretext_finds_readable_font(self):
        paths = fl.mac_font_paths(diagnostics=[])
        self.assertTrue(any(fl.inventory([path]) for path in paths if path.is_file()))

    def test_windows_directories_find_user_system_and_cached_office_fonts(self):
        system_dir = self.root / "windows/Fonts"
        local_data = self.root / "local"
        user_dir = local_data / "Microsoft/Windows/Fonts"
        cache = local_data / "Microsoft/FontCache/4"
        expected = {
            system_dir / "system.ttf",
            user_dir / "user.ttf",
            cache / "CloudFonts/Family/12345.ttf",
        }
        for path in expected | {cache / "PreviewFont/preview.ttf"}:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(sfnt())
        diagnostics = []
        with (
            patch.object(fl.sys, "platform", "win32"),
            patch.dict(
                os.environ,
                {"WINDIR": str(system_dir.parent), "LOCALAPPDATA": str(local_data)},
            ),
            patch.object(
                fl, "windows_font_paths", side_effect=OSError("registry unavailable")
            ),
            patch.object(fl, "command_lines", return_value=[]),
        ):
            paths = fl.discover_system([], diagnostics=diagnostics)
        self.assertEqual(set(paths), {p.resolve() for p in expected})
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("registry unavailable", diagnostics[0])

    def test_macos_moved_office_and_cached_fonts_exclude_preview_fonts(self):
        moved_app = self.root / "Moved apps/Microsoft Word.app"
        cache = self.root / "Library/Group Containers/UBF8T346G9.Office/FontCache/4"
        expected = {
            moved_app / "Contents/Resources/DFonts/app.ttf",
            cache / "CloudFonts/Family/98765.ttf",
            self.root / "Library/Fonts/user.ttf",
        }
        for path in expected | {cache / "PreviewFont/preview.ttf"}:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(sfnt())
        scan = fl.directory_font_paths

        def local_directories(folder, **kwargs):
            # 本例只扫描临时根目录，不借用执行机器的字体。
            return scan(folder, **kwargs) if folder.is_relative_to(self.root) else set()

        def commands(command, **kwargs):
            return [str(moved_app), "relative.app"] if command[0] == "mdfind" else []

        with (
            patch.object(fl.sys, "platform", "darwin"),
            patch.object(Path, "home", return_value=self.root),
            patch.object(fl, "mac_font_paths", return_value=set()),
            patch.object(fl, "command_lines", side_effect=commands),
            patch.object(fl, "directory_font_paths", side_effect=local_directories),
        ):
            paths = fl.discover_system([])
        self.assertEqual(set(paths), {p.resolve() for p in expected})
        self.assertTrue(
            all(
                fl.font_faces(path)[0]["postscript_names"] == ["TestSong"]
                for path in paths
            )
        )

    def test_recursive_directory_failure_preserves_siblings_and_reports_failure(self):
        unreadable = self.local / "denied"
        unreadable.mkdir()
        valid = self.local / "readable/family/123.ttf"
        valid.parent.mkdir(parents=True)
        valid.write_bytes(sfnt())
        original_iterdir = Path.iterdir

        def entries(folder):
            if folder == unreadable:
                raise PermissionError("one subdirectory denied")
            return original_iterdir(folder)

        diagnostics = []
        with patch.object(Path, "iterdir", entries):
            paths = fl.directory_font_paths(
                self.local, recursive=True, diagnostics=diagnostics
            )
        self.assertEqual(paths, {self.font, valid})
        self.assertEqual(len(diagnostics), 1)
        self.assertIn(str(unreadable), diagnostics[0])

    def test_directory_scan_does_not_follow_directory_symlinks(self):
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "outside.ttf").write_bytes(sfnt())
        link = self.local / "linked"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Host does not permit directory symlinks")
        self.assertEqual(
            fl.directory_font_paths(self.local, recursive=True), {self.font}
        )

    def test_directory_scan_does_not_follow_windows_junctions(self):
        junction = self.local / "redirected"
        junction.mkdir()
        (junction / "outside.ttf").write_bytes(sfnt())
        original_lstat = Path.lstat

        def lstat(path, **kwargs):
            if path == junction:
                return types.SimpleNamespace(st_mode=0o040755, st_file_attributes=0x400)
            return original_lstat(path, **kwargs)

        with patch.object(Path, "lstat", lstat):
            paths = fl.directory_font_paths(self.local, recursive=True)
        self.assertEqual(paths, {self.font})

    def test_optional_discovery_commands_distinguish_missing_from_failure(self):
        cases = (
            (["fc-list"], FileNotFoundError("not installed"), False),
            (["fc-list"], PermissionError("not executable"), True),
            (["fc-list"], subprocess.TimeoutExpired(["fc-list"], 30), True),
            (["fc-list"], subprocess.CalledProcessError(1, ["fc-list"]), True),
            (
                ["kpsewhich", "absent.ttf"],
                subprocess.CalledProcessError(1, ["kpsewhich"]),
                False,
            ),
        )
        for command, error, warned in cases:
            with self.subTest(command=command, error=type(error).__name__):
                diagnostics = []
                with patch.object(fl.subprocess, "run", side_effect=error):
                    self.assertEqual(
                        fl.command_lines(command, diagnostics=diagnostics), []
                    )
                self.assertEqual(bool(diagnostics), warned)

    def test_cli_reports_incomplete_discovery_on_success_and_missing_font(self):
        self.font.unlink()
        for action in ("prepare", "check"):
            for found in (True, False):
                with self.subTest(action=action, found=found):
                    stdout, stderr = io.StringIO(), io.StringIO()
                    argv = [
                        "font_lock.py",
                        action,
                        "--lock",
                        str(self.path),
                        "--font-dir",
                        str(self.local),
                        "--report",
                        str(self.report),
                    ]
                    with (
                        contextlib.chdir(self.root),
                        patch.object(sys, "argv", argv),
                        patch.object(fl.sys, "platform", "darwin"),
                        patch.object(
                            fl,
                            "mac_font_paths",
                            side_effect=OSError("CoreText unavailable"),
                        ),
                        patch.object(
                            fl,
                            "command_lines",
                            return_value=[str(self.system)] if found else [],
                        ),
                        patch.object(Path, "iterdir", side_effect=FileNotFoundError),
                        contextlib.redirect_stdout(stdout),
                        contextlib.redirect_stderr(stderr),
                    ):
                        self.assertEqual(fl.main(), 0 if found else 1)
                    report = fl.read_report(self.report)
                    self.assertEqual(
                        report["status"], "prepared" if found else "failed"
                    )
                    self.assertEqual(len(report["discovery_warnings"]), 1)
                    self.assertIn(
                        "CoreText unavailable", report["discovery_warnings"][0]
                    )
                    self.assertIn("system font discovery incomplete", stderr.getvalue())
                    if found:
                        self.assertEqual(
                            json.loads(stdout.getvalue())["discovery_warnings"],
                            report["discovery_warnings"],
                        )
                        snapshot = fl.read_report(self.root / report["report"])
                        self.assertEqual(
                            snapshot["discovery_warnings"], report["discovery_warnings"]
                        )
                    else:
                        self.assertIn(
                            "Missing required fonts: TestSong", stderr.getvalue()
                        )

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

    def test_pdf_audit_failure_can_retry_without_preparing_again(self):
        header = "name type encoding emb sub uni object ID\n----\n"
        valid = types.SimpleNamespace(
            stdout=header + "ABCDEF+TestSong CID TrueType Identity-H yes yes yes 4 0\n"
        )
        failures = [
            FileNotFoundError("pdffonts unavailable"),
            subprocess.CalledProcessError(1, ["pdffonts", "missing.pdf"]),
            subprocess.TimeoutExpired("pdffonts", 30),
            types.SimpleNamespace(stdout=header),
            types.SimpleNamespace(
                stdout=header + "TestSong CID TrueType Identity-H no no yes 4 0\n"
            ),
        ]
        with contextlib.chdir(self.root):
            for failure in failures:
                with self.subTest(failure=failure):
                    prepared = fl.prepare(self.path, self.report, self.local, system=False)
                    snapshot = Path(prepared["report"])
                    files = {
                        path: path.read_bytes()
                        for path in snapshot.parent.iterdir()
                        if path != snapshot
                    }
                    with patch.object(fl.subprocess, "run", side_effect=[failure, valid]) as run:
                        with self.assertRaises(fl.FontLockError):
                            fl.audit(snapshot, self.root / "first.pdf")
                        failed = fl.read_report(snapshot)
                        self.assertEqual((failed["status"], failed["pdf_audit"]), ("failed", "failed"))
                        result = fl.audit(snapshot, self.root / "corrected.pdf")
                    self.assertEqual(run.call_count, 2)
                    self.assertEqual(result["status"], "passed")
                    self.assertEqual(result["pdf_audit"], "matched_names")
                    self.assertEqual(result["pdf"], str((self.root / "corrected.pdf").resolve()))
                    self.assertNotIn("error", result)
                    self.assertEqual(result["unembedded_fonts"], [])
                    self.assertEqual(files, {path: path.read_bytes() for path in files})

    def test_pdf_retry_does_not_reuse_previous_pdf_observations(self):
        self.audit_case("TestSong CID TrueType Identity-H yes yes yes 4 0", "passed")
        missing = self.root / "missing.pdf"
        with patch.object(fl.subprocess, "run", side_effect=FileNotFoundError("pdffonts")):
            with self.assertRaises(fl.FontLockError):
                fl.audit(self.report, missing)
        report = fl.read_report(self.report)
        self.assertEqual(report["pdf"], str(missing.resolve()))
        self.assertEqual(report["pdf_audit"], "failed")
        for field in ("embedded_fonts", "tex_math_fonts", "fonts_outside_lock", "unembedded_fonts"):
            self.assertNotIn(field, report)
        self.assertNotIn("pdf_presence", report["fonts"]["song"])

    def test_pdf_audit_rejects_failed_preparation(self):
        self.font.unlink()
        with contextlib.chdir(self.root), self.assertRaises(fl.FontLockError):
            fl.prepare(self.path, self.report, self.local, system=False)
        before = self.report.read_bytes()
        with patch.object(fl.subprocess, "run") as run:
            with self.assertRaisesRegex(fl.FontLockError, "failed preparation"):
                fl.audit(self.report, self.root / "sample.pdf")
        run.assert_not_called()
        self.assertEqual(self.report.read_bytes(), before)

    def audit_case(self, lines, expected):
        fl.write_json(
            self.report,
            {
                "generator": fl.REPORT_GENERATOR,
                "schema_version": 2,
                "status": "prepared",
                "font_directory": str(self.local),
                "pdf_audit": "not_run",
                "fonts": {
                    "song": {
                        "postscript_name": "TestSong",
                        "path": str(self.font),
                        "face_index": 0,
                        "source": "fonts-directory",
                    }
                },
            },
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
        for shape, name in [
            ("regular", "TimesNewRomanPSMT"),
            ("bold", "TimesNewRomanPS-BoldMT"),
            ("italic", "TimesNewRomanPS-ItalicMT"),
            ("bold_italic", "TimesNewRomanPS-BoldItalicMT"),
        ]:
            identity = lock["roles"]["latin-main"][shape]
            self.assertEqual(lock["fonts"][identity]["postscript_name"], name)


if __name__ == "__main__":
    unittest.main()
