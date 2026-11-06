"""Offline integrity and acquisition-boundary tests for the runtime font cache."""
import argparse
import hashlib
import importlib.util
import json
import io
import shutil
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("font_setup", Path(__file__).with_name("setup.py"))
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)


def font_bytes(name):
    encoded = name.encode("utf-16-be")
    table = struct.pack(">HHH", 0, 1, 18) + struct.pack(">HHHHHH", 3, 1, 1033, 6, len(encoded), 0) + encoded
    return struct.pack(">IHHHH", 0x10000, 1, 0, 0, 0) + struct.pack(">4sIII", b"name", 0, 28, len(table)) + table


def cabinet_bytes(files):
    """Build a small uncompressed MSCF cabinet for the real cabextract path."""
    entries, payload = b"", b""
    for name, content in files.items():
        entries += struct.pack("<IIHHHH", len(content), len(payload), 0, 0, 0, 0x20)
        entries += name.replace("/", "\\").encode("ascii") + b"\0"
        payload += content
    data_offset = 44 + len(entries)
    header = struct.pack("<4sIIIIIBBHHHHH", b"MSCF", 0, data_offset + 8 + len(payload),
                         0, 44, 0, 3, 1, 1, len(files), 0, 0, 0)
    folder = struct.pack("<IHH", data_offset, 1, 0)
    return header + folder + entries + struct.pack("<IHH", 0, len(payload), len(payload)) + payload


class Response(io.BytesIO):
    def __init__(self, payload, *, status=200, headers=None, url="https://software.microsoft.com/test"):
        super().__init__(payload)
        self.status = status
        self.headers = headers or {}
        self.url = url


class RuntimeFontTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.cache = self.root / "cache"
        self.loader = setup.loader_module()
        self.specs = {"song": {"file": "song.ttf", "postscript_name": "TestSong"},
                      "hei": {"file": "hei.ttf", "postscript_name": "TestHei"}}
        (self.source / "renamed.ttf").write_bytes(font_bytes("TestSong"))

    def importing(self, **kwargs):
        return setup.import_fonts(self.source, self.cache, self.specs, self.loader,
                                  origin={"kind": "test"}, **kwargs)

    def test_partial_import_merges_then_verifies_exact_bytes(self):
        result = self.importing()
        self.assertEqual(result["missing"], ["hei"])
        self.assertEqual(result["fonts"]["song"]["source_file"], "renamed.ttf")
        with self.assertRaisesRegex(setup.SetupError, "Missing original"):
            setup.verify(self.cache, self.specs, self.loader)
        (self.source / "other.ttf").write_bytes(font_bytes("TestHei"))
        result = self.importing()
        self.assertEqual(result["status"], "verified")
        setup.verify(self.cache, self.specs, self.loader, expected_manifest=result["manifest_sha256"])
        (self.cache / "renamed.ttf").write_bytes(font_bytes("TestSong") + b"changed")
        with self.assertRaisesRegex(setup.SetupError, "modified"):
            setup.verify(self.cache, self.specs, self.loader)

    def test_required_source_faces_checked_before_cache_mutation(self):
        with self.assertRaisesRegex(setup.SetupError, "expected fonts"):
            self.importing(required=("hei",))
        self.assertFalse(self.cache.exists())

    def test_wrong_internal_name_rejected(self):
        (self.source / "song.ttf").write_bytes(font_bytes("WrongFamily"))
        with self.assertRaisesRegex(ValueError, "not TestSong"):
            self.importing()
        self.assertFalse(self.cache.exists())

    def test_unrecorded_font_rejected_before_loader_can_select_it(self):
        self.importing()
        (self.cache / "duplicate.ttf").write_bytes(font_bytes("TestSong"))
        with self.assertRaisesRegex(setup.SetupError, "Unrecorded"):
            setup.verify(self.cache, self.specs, self.loader, require_complete=False)

    def test_symlink_cannot_escape_cache(self):
        self.importing()
        (self.cache / "renamed.ttf").unlink()
        (self.cache / "renamed.ttf").symlink_to(self.source / "renamed.ttf")
        with self.assertRaisesRegex(setup.SetupError, "modified"):
            setup.verify(self.cache, self.specs, self.loader, require_complete=False)

    def test_pinned_download_guards_and_microsoft_redirects(self):
        payload = b"verified font bytes"
        source = {"url": "https://fs.microsoft.com/font", "filename": "font.download",
                  "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        for index, final in enumerate((source["url"], "https://cdn.microsoft.com/font")):
            with patch.object(setup, "urlopen", return_value=Response(payload, url=final)):
                path = setup.download_source(source, self.root / str(index), microsoft=True)
            self.assertEqual(path.read_bytes(), payload)
        for url in ("http://fs.microsoft.com/font", "https://microsoft.com.example.org/font",
                    "https://other.example/font"):
            for redirect in (False, True):
                with self.subTest(url=url, redirect=redirect), patch.object(
                    setup, "urlopen", return_value=Response(payload, url=url)
                ) as network:
                    candidate = {**source, "url": source["url"] if redirect else url}
                    with self.assertRaises(setup.SetupError):
                        setup.download_source(candidate, self.root / "rejected", microsoft=True)
                    self.assertEqual(network.call_count, int(redirect))
        with patch.object(setup, "urlopen") as network:
            with self.assertRaisesRegex(setup.SetupError, "SHA-256 checksum"):
                setup.download_source({**source, "sha256": "invalid"}, self.root)
            network.assert_not_called()

    def test_partial_download_resumes_and_checks_entire_file(self):
        payload = b"a remote archive body"
        source = {"filename": "archive.download", "url": "https://software.microsoft.com/test",
                  "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        (self.root / "archive.download.part").write_bytes(payload[:5])
        response = Response(payload[5:], status=206,
                            headers={"Content-Range": f"bytes 5-{len(payload)-1}/{len(payload)}"})
        with patch.object(setup, "urlopen", return_value=response) as network:
            result = setup.download_source(source, self.root, microsoft=True)
        self.assertEqual(network.call_args.args[0].headers["Range"], "bytes=5-")
        self.assertEqual(result.read_bytes(), payload)
        with patch.object(setup, "urlopen") as network:
            self.assertEqual(setup.download_source(source, self.root), result)
            network.assert_not_called()

    def test_server_ignoring_range_restarts_instead_of_corrupt_append(self):
        payload = b"whole file"
        source = {"filename": "archive.download", "url": "https://software.microsoft.com/test",
                  "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        (self.root / "archive.download.part").write_bytes(payload[:3])
        with patch.object(setup, "urlopen", return_value=Response(payload)):
            result = setup.download_source(source, self.root)
        self.assertEqual(result.read_bytes(), payload)

    def test_interrupted_transfer_retries_from_saved_bytes_with_bounded_attempts(self):
        payload = b"whole file"
        source = {"filename": "archive.download", "url": "https://software.microsoft.com/test",
                  "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        class InterruptedResponse(Response):
            def read(self, size=-1):
                if self.tell():
                    raise OSError("connection interrupted")
                return super().read(3)
        resumed = Response(payload[3:], status=206,
                           headers={"Content-Range": "bytes 3-9/10"})
        with patch.object(setup, "urlopen", side_effect=[InterruptedResponse(payload), resumed]) as network:
            result = setup.download_source(source, self.root)
        self.assertEqual(network.call_args.args[0].headers["Range"], "bytes=3-")
        self.assertEqual(result.read_bytes(), payload)
        result.unlink()
        (self.root / "archive.download.part").write_bytes(payload[:3])
        with patch.object(setup, "urlopen", side_effect=OSError("offline")) as network:
            with self.assertRaisesRegex(setup.SetupError, "three attempts"):
                setup.download_source(source, self.root)
        self.assertEqual(network.call_count, 3)
        self.assertEqual((self.root / "archive.download.part").read_bytes(), payload[:3])

    def test_wrong_range_and_source_hash_never_promote_download(self):
        payload = b"whole file"
        source = {"filename": "archive.download", "url": "https://software.microsoft.com/test",
                  "bytes": len(payload), "sha256": "0" * 64}
        partial = self.root / "archive.download.part"
        partial.write_bytes(payload[:3])
        with patch.object(setup, "urlopen", return_value=Response(payload[3:], status=206,
                          headers={"Content-Range": "bytes 1-9/10"})):
            with self.assertRaisesRegex(setup.SetupError, "unexpected byte range"):
                setup.download_source(source, self.root)
        self.assertEqual(partial.read_bytes(), payload[:3])
        with patch.object(setup, "urlopen", return_value=Response(payload)):
            with self.assertRaisesRegex(setup.SetupError, "SHA-256 mismatch"):
                setup.download_source(source, self.root)
        self.assertFalse((self.root / "archive.download").exists())
        self.assertFalse(partial.exists())

    def test_complete_bootstrap_never_contacts_network(self):
        (self.source / "other.ttf").write_bytes(font_bytes("TestHei"))
        self.importing()
        before = {path.name: path.read_bytes() for path in self.cache.iterdir()}
        with patch.object(setup, "urlopen") as network, patch.object(Path, "mkdir", side_effect=PermissionError):
            result = setup.bootstrap(argparse.Namespace(), self.cache, self.specs, self.loader)
            network.assert_not_called()
        self.assertEqual(result["status"], "verified")
        self.assertEqual({path.name: path.read_bytes() for path in self.cache.iterdir()}, before)

    def test_source_digest_mismatch_prevents_extraction(self):
        with self.assertRaisesRegex(setup.SetupError, "SHA-256 mismatch"):
            setup.obtain(str(self.source / "renamed.ttf"), "0" * 64, self.root / "out")

    def bootstrap_sources(self):
        lock = self.loader.load_lock(setup.asset("fonts.lock.json"))
        specs = {identity: lock["fonts"][identity] for identity in setup.IDS}
        names = {"song": "simsun.ttf", "hei": "SimHei.TTF", "kai": "simkai.ttf",
                 "fs": "simfang.ttf", "lisu": "simli.ttf"}
        payloads = {key: font_bytes(specs["li" if key == "lisu" else key]["postscript_name"])
                    for key in names}
        times = {"Times.TTF": font_bytes(specs["times"]["postscript_name"]),
                 "Timesbd.TTF": font_bytes(specs["times-bold"]["postscript_name"]),
                 "Timesi.TTF": font_bytes(specs["times-italic"]["postscript_name"]),
                 "Timesbi.TTF": font_bytes(specs["times-bi"]["postscript_name"])}
        payloads["corefonts"] = cabinet_bytes(times)
        sources = {key: {"url": f"https://fs.microsoft.com/{key}",
                        "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload),
                        "filename": names.get(key, "times32.exe"),
                        "cache_filename": key + ".download", "license_status": "not-verified",
                        "official_microsoft_source": key in ("song", "hei", "kai", "fs")}
                   for key, payload in payloads.items()}
        (self.root / "sources.json").write_text(json.dumps(sources))
        return specs, payloads, sources, times

    @unittest.skipUnless(shutil.which("cabextract"), "cabextract not installed")
    def test_empty_bootstrap_fetches_nine_faces_and_preserves_filenames(self):
        specs, payloads, sources, times = self.bootstrap_sources()
        def response(request, **kwargs):
            return Response(payloads[request.full_url.rsplit("/", 1)[1]], url=request.full_url)
        expected_times = {name.lower(): hashlib.sha256(data).hexdigest() for name, data in times.items()}
        with patch.object(setup, "SCRIPT_DIR", self.root), patch.object(setup, "urlopen", side_effect=response) as network, \
             patch.object(setup, "CORE_SHA", sources["corefonts"]["sha256"]), patch.object(setup, "CORE_FONTS", expected_times):
            result = setup.bootstrap(argparse.Namespace(media_cache=None, keep_media=True),
                                     self.cache, specs, self.loader)
        self.assertEqual(network.call_count, 6)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(set(result["fonts"]), set(setup.IDS))
        self.assertEqual(result["fonts"]["hei"]["file"], "SimHei.TTF")
        self.assertEqual(result["fonts"]["times"]["file"], "Times.TTF")
        self.assertTrue((self.cache / ".media/lisu.download").is_file())
        self.assertEqual(result["fonts"]["li"]["origin"]["license_status"], "not-verified")
        self.assertFalse(any(p.suffix.lower() in self.loader.SUFFIXES for p in (self.cache / ".media").iterdir()))
        before = (self.cache / "manifest.json").read_bytes()
        (self.root / "sources.json").write_text("source configuration changed")
        with patch.object(setup, "urlopen") as network, patch.object(Path, "mkdir", side_effect=PermissionError):
            setup.bootstrap(argparse.Namespace(), self.cache, specs, self.loader)
            network.assert_not_called()
        self.assertEqual((self.cache / "manifest.json").read_bytes(), before)

    def test_bad_direct_font_hash_never_imports_into_cache(self):
        specs, payloads, sources, _ = self.bootstrap_sources()
        payload = payloads["song"]
        with patch.object(setup, "SCRIPT_DIR", self.root), patch.object(
            setup, "urlopen", return_value=Response(payload[:-1] + b"x")
        ), patch.object(setup, "import_fonts") as importing:
            with self.assertRaisesRegex(setup.SetupError, "SHA-256 mismatch"):
                setup.bootstrap(argparse.Namespace(media_cache=None, keep_media=False),
                                self.cache, specs, self.loader)
        importing.assert_not_called()
        self.assertFalse((self.cache / "manifest.json").exists())
        self.assertFalse((self.cache / ".media/song.download").exists())
        self.assertFalse((self.cache / ".media/song.download.part").exists())

    def test_manifest_path_injection_rejected(self):
        self.importing()
        path = self.cache / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["fonts"]["song"]["file"] = "../source/renamed.ttf"
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(setup.SetupError, "Unexpected cache"):
            setup.verify(self.cache, self.specs, self.loader, require_complete=False)

    def interrupted_import(self):
        (self.source / "other.ttf").write_bytes(font_bytes("TestHei"))
        real_write = setup.write_manifest
        def fail_live_manifest(directory, manifest):
            if directory == self.cache:
                raise OSError("disk full during manifest commit")
            real_write(directory, manifest)
        with patch.object(setup, "write_manifest", side_effect=fail_live_manifest):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.importing()
        self.assertTrue((self.cache / ".font-transaction").is_dir())
        self.assertFalse((self.cache / "manifest.json").exists())

    def test_failed_manifest_commit_recovers_from_verified_journal_offline(self):
        self.interrupted_import()
        with self.assertRaisesRegex(setup.SetupError, "Unfinished font import"):
            setup.verify(self.cache, self.specs, self.loader)
        with patch.object(setup, "urlopen") as network:
            result = setup.bootstrap(argparse.Namespace(), self.cache, self.specs, self.loader)
            network.assert_not_called()
        self.assertEqual(result["status"], "verified")
        self.assertFalse((self.cache / ".font-transaction").exists())

    def test_recovery_refuses_changed_staged_payload_and_unknown_live_font(self):
        self.interrupted_import()
        staged = self.cache / ".font-transaction" / setup.payload_name("song")
        original = staged.read_bytes()
        staged.write_bytes(original + b"changed")
        with self.assertRaisesRegex(setup.SetupError, "Invalid staged"):
            setup.bootstrap(argparse.Namespace(), self.cache, self.specs, self.loader)
        staged.write_bytes(original)
        unknown = self.cache / "unknown.ttf"
        unknown.write_bytes(font_bytes("AnotherFont"))
        with self.assertRaisesRegex(setup.SetupError, "Unrecorded font outside"):
            setup.bootstrap(argparse.Namespace(), self.cache, self.specs, self.loader)
        self.assertTrue(unknown.exists())

    def test_interrupted_committed_journal_cleanup_does_not_block_cache(self):
        (self.source / "other.ttf").write_bytes(font_bytes("TestHei"))
        real_remove = shutil.rmtree
        def fail_cleanup(directory, *args, **kwargs):
            if Path(directory).name.startswith(".font-completed-"):
                next(Path(directory).glob("*.blob")).unlink()
                raise OSError("cleanup interrupted")
            return real_remove(directory, *args, **kwargs)
        with patch.object(setup.shutil, "rmtree", side_effect=fail_cleanup):
            with self.assertRaisesRegex(OSError, "cleanup interrupted"):
                self.importing()
        self.assertFalse((self.cache / ".font-transaction").exists())
        with patch.object(setup, "urlopen") as network:
            result = setup.bootstrap(argparse.Namespace(), self.cache, self.specs, self.loader)
        network.assert_not_called()
        self.assertEqual(result["status"], "verified")

    def test_process_lock_serializes_concurrent_cache_mutations(self):
        prefix = ("import importlib.util; from pathlib import Path; "
                  f"s=importlib.util.spec_from_file_location('setup',{str(Path(setup.__file__))!r}); "
                  "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); ")
        holder = prefix + f"\nwith m.mutation_lock(Path({str(self.cache)!r})):\n print('locked',flush=True)\n input()\n"
        waiter = prefix + f"\nwith m.mutation_lock(Path({str(self.cache)!r})):\n print('acquired',flush=True)\n"
        with subprocess.Popen([sys.executable, "-c", holder], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as first:
            self.assertEqual(first.stdout.readline().strip(), "locked")
            with subprocess.Popen([sys.executable, "-c", waiter], stdout=subprocess.PIPE, text=True) as second:
                with self.assertRaises(subprocess.TimeoutExpired):
                    second.communicate(timeout=0.1)
                first.communicate(input="\n", timeout=5)
                self.assertEqual(second.communicate(timeout=5)[0].strip(), "acquired")


if __name__ == "__main__":
    unittest.main()
