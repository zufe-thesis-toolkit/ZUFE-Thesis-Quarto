"""Docker font selection contracts using small generated font fixtures."""

import concurrent.futures
import contextlib
import copy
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
    "fonts",
    Path(__file__).resolve().parents[1] / "_extensions/zufe-thesis/fonts.py",
)
fl = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fl)
fixed_profile = fl.font_profile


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


class FontTests(unittest.TestCase):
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
        self.profile = {
            "schema_version": 2,
            "fonts": {"song": {"postscript_name": "TestSong", "file": "song.ttf"}},
            "roles": roles,
        }
        self.report = self.root / "report.json"
        profile = patch.object(fl, "font_profile", side_effect=lambda: copy.deepcopy(self.profile))
        profile.start()
        self.addCleanup(profile.stop)

    def resolve(self, **kwargs):
        return fl.resolve(self.profile, self.local, **kwargs)

    def test_cli_font_directory_defaults_to_volume_and_accepts_override(self):
        for environment, expected in (({}, Path("/fonts")), ({"ZUFE_FONT_DIR": "/private-fonts"}, Path("/private-fonts"))):
            with (
                self.subTest(environment=environment),
                contextlib.chdir(self.root),
                patch.dict(os.environ, environment, clear=True),
                patch.object(sys, "argv", ["fonts.py", "check"]),
                patch.object(fl, "prepare", return_value={"status": "prepared"}) as prepare,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(fl.main(), 0)
            self.assertEqual(prepare.call_args.args[1], expected)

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
        self.profile["fonts"]["hei"] = {"postscript_name": "TestHei", "file": "hei.ttf"}
        self.profile["roles"]["heiti"] = "hei"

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
            self.assertRaisesRegex(fl.FontError, "song.ttf is not TestSong"),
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
        with self.assertRaisesRegex(fl.FontError, "Unreadable font"):
            self.resolve(system=False)

    def test_unrelated_corrupt_font_does_not_block_matching_fonts(self):
        (self.local / "unrelated.ttf").write_bytes(b"broken")
        fonts, errors = self.resolve(system=False)
        self.assertFalse(errors)
        self.assertEqual(fonts["song"]["postscript_name"], "TestSong")

    def test_report_does_not_overwrite_source_or_unknown_json(self):
        for filename in ("index.qmd", "settings.json", "chapter.tex"):
            with self.subTest(filename=filename):
                destination = self.root / filename
                original = b'{"user": "keep this source"}\n'
                destination.write_bytes(original)
                with self.assertRaises(fl.FontError):
                    fl.prepare(destination, self.local, system=False)
                self.assertEqual(destination.read_bytes(), original)

    def test_report_rejects_symlink_and_hardlink_inputs(self):
        original = self.font.read_bytes()
        try:
            self.report.symlink_to(self.font)
        except OSError:
            self.skipTest("Creating symlinks requires additional privileges")
        with self.assertRaisesRegex(fl.FontError, "link"):
            fl.prepare(self.report, self.local, system=False)
        self.report.unlink()
        os.link(self.font, self.report)
        with self.assertRaisesRegex(fl.FontError, "link"):
            fl.prepare(self.report, self.local, system=False)
        self.assertEqual(self.font.read_bytes(), original)

    def test_existing_malformed_report_is_preserved_with_friendly_error(self):
        for content in (b"\xff\xfe", b"[]", b'{"status": []}', b"{incomplete"):
            self.report.write_bytes(content)
            with self.assertRaises(fl.FontError):
                fl.audit(self.report, self.root / "any.pdf")
            self.assertEqual(self.report.read_bytes(), content)

    def test_unmarked_report_is_preserved_even_at_default_path(self):
        with contextlib.chdir(self.root):
            result = fl.prepare(self.report, self.local, system=False)
            del result["generator"]
            original = json.dumps(result)
            for destination in (self.report, Path(".quarto/fonts.used.json")):
                destination.write_text(original)
                with self.assertRaisesRegex(fl.FontError, "not a font report"):
                    fl.prepare(destination, self.local, system=False)
                self.assertEqual(destination.read_text(), original)

    def test_prepare_unicode_project_and_refresh_changed_source(self):
        with contextlib.chdir(self.root):
            report = fl.prepare(self.report, self.local, system=False)
            self.assertRegex(Path(report["tex"]).parent.name, r"^run-[0-9a-f]{32}$")
            tex = Path(report["tex"]).read_text()
            self.assertIn("Path={" + str(Path(report["tex"]).parent) + "/}", tex)
            self.assertIn(r"\renewcommand{\xihei}{\heiti}", tex)
            self.assertIn("AutoFakeBold,AutoFakeSlant", tex)
            self.assertNotIn("FakeBold=4", tex)
            self.font.write_bytes(sfnt(version="Version 3"))
            later = fl.prepare(self.report, self.local, system=False)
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

    def test_snapshot_preserves_source_basename_and_case(self):
        original = self.font.rename(self.local / "Timesi.TTF")
        with contextlib.chdir(self.root):
            result = fl.prepare(self.report, self.local, system=False)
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
        self.profile["fonts"]["hei"] = {"postscript_name": "TestHei", "file": "hei.ttf"}
        self.profile["roles"]["heiti"] = "hei"

        with contextlib.chdir(self.root), patch.object(fl.shutil, "copyfile", wraps=fl.shutil.copyfile) as copy:
            result = fl.prepare(self.report, self.local, system=False)
            copy.assert_called_once()
            self.assertEqual({row["staged_file"] for row in result["fonts"].values()}, {"Original.TTC"})
            tex = Path(result["tex"]).read_text()
            self.assertIn("FontIndex=0", tex)
            self.assertIn("FontIndex=1", tex)
            self.assertEqual((Path(result["tex"]).parent / collection.name).read_bytes(), collection.read_bytes())

    def test_conflicting_source_basenames_fail_before_copy_and_preserve_prior_snapshot(self):
        with contextlib.chdir(self.root):
            prior = fl.prepare(self.report, self.local, system=False)
            prior_files = {path: path.read_bytes() for path in Path(prior["tex"]).parent.iterdir()}
            self.font.unlink()
            self.profile["fonts"]["hei"] = {"postscript_name": "TestHei", "file": "hei.ttf"}
            self.profile["roles"]["heiti"] = "hei"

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
                    self.assertRaisesRegex(fl.FontError, "basenames collide"),
                ):
                    fl.prepare(self.report, self.local)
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
                    self.assertRaisesRegex(fl.FontError, "not safe for TeX"),
                ):
                    fl.prepare(self.report, self.local, system=False)
                create.assert_not_called()
                self.assertEqual(renamed.read_bytes(), sfnt())
            finally:
                renamed.rename(self.font)

    def test_failure_clears_success_report(self):
        with contextlib.chdir(self.root):
            fl.prepare(self.report, self.local, system=False)
        self.font.unlink()
        with (
            self.assertRaisesRegex(
                fl.FontError, "Missing required fonts: TestSong"
            ),
            contextlib.chdir(self.root),
        ):
            fl.prepare(self.report, self.local, system=False)
        self.assertEqual(json.loads(self.report.read_text())["status"], "failed")

    def test_failed_staging_removes_its_partial_snapshot(self):
        with (
            contextlib.chdir(self.root),
            patch.object(fl.shutil, "copyfile", side_effect=OSError("copy failed")),
            self.assertRaisesRegex(fl.FontError, "copy failed"),
        ):
            fl.prepare(self.report, self.local, system=False)
        self.assertFalse(list((self.root / ".quarto/zufe-fonts").glob("run-*")))
        self.assertEqual(json.loads(self.report.read_text())["status"], "failed")

    def test_changed_source_identity_during_copy_is_rejected(self):
        def changed_copy(source, destination):
            destination.write_bytes(sfnt("ChangedFamily"))

        with (
            contextlib.chdir(self.root),
            patch.object(fl.shutil, "copyfile", side_effect=changed_copy),
            self.assertRaisesRegex(fl.FontError, "identity changed"),
        ):
            fl.prepare(self.report, self.local, system=False)
        self.assertFalse(list((self.root / ".quarto/zufe-fonts").glob("run-*")))
        self.assertEqual(self.font.read_bytes(), sfnt())

    def test_interrupted_copy_removes_its_partial_snapshot(self):
        with (
            contextlib.chdir(self.root),
            patch.object(fl.shutil, "copyfile", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            fl.prepare(self.report, self.local, system=False)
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
            self.assertRaisesRegex(fl.FontError, "symbolic link"),
        ):
            fl.prepare(self.report, self.local, system=False)
        self.assertEqual(list(self.local.iterdir()), [self.font])
        self.assertEqual(self.font.read_bytes(), sfnt())

    def test_cache_preserves_ignore_rules_and_hides_fonts_and_latest_report(self):
        with contextlib.chdir(self.root):
            Path(".quarto").mkdir()
            guard = Path(".quarto/.gitignore")
            guard.write_text("existing-rule/\n")
            result = fl.prepare(self.report, self.local, system=False)
            self.assertEqual(
                guard.read_text(), "existing-rule/\n/zufe-fonts/\n/fonts.used.json\n"
            )
            self.assertTrue(Path(result["report"]).is_file())

    def test_parallel_preparations_keep_separate_font_snapshots(self):
        directories = [self.root / "first-fonts", self.root / "second-fonts"]
        for version, directory in enumerate(directories):
            directory.mkdir()
            for face in fl.FONT_FACES.values():
                (directory / face["file"]).write_bytes(
                    sfnt(face["postscript_name"], version=f"Version {version}")
                )

        def run(directory):
            completed = subprocess.run(
                [
                    sys.executable,
                    str(Path(fl.__file__).resolve()),
                    "prepare",
                    "--no-system",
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
            results = list(executor.map(run, directories))
        self.assertNotEqual(results[0]["tex"], results[1]["tex"])
        for report, directory in zip(results, directories):
            cache = self.root / Path(report["tex"]).parent
            for face in fl.FONT_FACES.values():
                self.assertEqual(
                    (cache / face["file"]).read_bytes(),
                    (directory / face["file"]).read_bytes(),
                )
            saved = fl.read_report(self.root / report["report"])
            self.assertEqual(saved["font_directory"], str(directory.resolve()))
        self.assertEqual(
            fl.read_report(self.root / ".quarto/fonts.used.json")["status"], "prepared"
        )

    def test_system_discovery_combines_fontconfig_and_tex_paths(self):
        missing = self.root / "missing.ttf"
        with patch.object(fl, "command_lines", side_effect=[
            [str(self.system), str(missing), str(self.local)],
            [str(self.font), str(self.system)],
        ]) as command:
            paths = fl.discover_system(["song.ttf"])
        self.assertEqual(set(paths), {self.font.resolve(), self.system.resolve()})
        self.assertEqual([call.args[0] for call in command.call_args_list], [
            ["fc-list", "--format=%{file}\n"], ["kpsewhich", "--all", "song.ttf"],
        ])

    def test_unreadable_system_path_keeps_other_candidates_and_reports_failure(self):
        original_stat = Path.stat
        def stat(path, **kwargs):
            if path == self.system:
                raise PermissionError("font path inaccessible")
            return original_stat(path, **kwargs)
        diagnostics = []
        with patch.object(fl, "command_lines", return_value=[str(self.system), str(self.font)]), \
             patch.object(Path, "stat", stat):
            paths = fl.discover_system([], diagnostics=diagnostics)
        self.assertEqual(paths, [self.font.resolve()])
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("font path inaccessible", diagnostics[0])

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
                        "fonts.py",
                        action,
                        "--font-dir",
                        str(self.local),
                        "--report",
                        str(self.report),
                    ]
                    with (
                        contextlib.chdir(self.root),
                        patch.object(sys, "argv", argv),
                        patch.object(fl.subprocess, "run", side_effect=[
                            PermissionError("fontconfig unavailable"),
                            subprocess.CompletedProcess(["kpsewhich"], 0,
                                stdout=str(self.system) + "\n" if found else ""),
                        ]),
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
                        "fontconfig unavailable", report["discovery_warnings"][0]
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
        with self.assertRaisesRegex(fl.FontError, "unembedded"):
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
                    prepared = fl.prepare(self.report, self.local, system=False)
                    snapshot = Path(prepared["report"])
                    files = {
                        path: path.read_bytes()
                        for path in snapshot.parent.iterdir()
                        if path != snapshot
                    }
                    with patch.object(fl.subprocess, "run", side_effect=[failure, valid]) as run:
                        with self.assertRaises(fl.FontError):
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
            with self.assertRaises(fl.FontError):
                fl.audit(self.report, missing)
        report = fl.read_report(self.report)
        self.assertEqual(report["pdf"], str(missing.resolve()))
        self.assertEqual(report["pdf_audit"], "failed")
        for field in ("embedded_fonts", "tex_math_fonts", "fonts_outside_lock", "unembedded_fonts"):
            self.assertNotIn(field, report)
        self.assertNotIn("pdf_presence", report["fonts"]["song"])

    def test_pdf_audit_rejects_failed_preparation(self):
        self.font.unlink()
        with contextlib.chdir(self.root), self.assertRaises(fl.FontError):
            fl.prepare(self.report, self.local, system=False)
        before = self.report.read_bytes()
        with patch.object(fl.subprocess, "run") as run:
            with self.assertRaisesRegex(fl.FontError, "failed preparation"):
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
        profile = fixed_profile()
        for role, name in [
            ("songti", "SimSun"),
            ("heiti", "SimHei"),
            ("kaishu", "KaiTi"),
            ("fangsong", "FangSong"),
            ("lishu", "LiSu"),
        ]:
            self.assertEqual(
                profile["fonts"][profile["roles"][role]]["postscript_name"], name
            )
        for shape, name in [
            ("regular", "TimesNewRomanPSMT"),
            ("bold", "TimesNewRomanPS-BoldMT"),
            ("italic", "TimesNewRomanPS-ItalicMT"),
            ("bold_italic", "TimesNewRomanPS-BoldItalicMT"),
        ]:
            identity = profile["roles"]["latin-main"][shape]
            self.assertEqual(profile["fonts"][identity]["postscript_name"], name)


if __name__ == "__main__":
    unittest.main()
