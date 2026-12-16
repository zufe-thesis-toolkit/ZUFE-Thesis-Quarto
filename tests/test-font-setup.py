"""Build-only font installation: source integrity, exact faces and failed downloads."""
import errno
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("font_setup", ROOT / ".docker/fonts/setup.py")
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)


def cabinet_bytes(files):
    """Build an uncompressed MSCF cabinet for the real cabextract path."""
    entries, payload = b"", b""
    for name, content in files.items():
        entries += struct.pack("<IIHHHH", len(content), len(payload), 0, 0, 0, 0x20)
        entries += name.encode("ascii") + b"\0"
        payload += content
    data_offset = 44 + len(entries)
    header = struct.pack("<4sIIIIIBBHHHHH", b"MSCF", 0, data_offset + 8 + len(payload),
                         0, 44, 0, 3, 1, 1, len(files), 0, 0, 0)
    return header + struct.pack("<IHH", data_offset, 1, 0) + entries + struct.pack(
        "<IHH", 0, len(payload), len(payload)) + payload


class Response(io.BytesIO):
    def __init__(self, payload, url="https://fs.microsoft.com/font"):
        super().__init__(payload)
        self.url = url


def source(filename, payload, **values):
    return {"filename": filename, "url": f"https://fs.microsoft.com/{filename}",
            "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(), **values}


class FontInstallerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.destination = self.directory / "installed"
        self.payload = b"downloaded font bytes"
        self.source = source("test.ttf", self.payload, official_microsoft_source=True)

    def test_fixed_sources_keep_the_minimal_download_and_nine_original_faces(self):
        sources = json.loads((ROOT / ".docker/fonts/sources.json").read_text())
        sources.pop("schema_version")
        self.assertEqual(sum(row["bytes"] for row in sources.values()), 60_061_768)
        self.assertEqual({row["postscript_name"] for key, row in sources.items() if key != "corefonts"},
                         {"SimSun", "SimHei", "KaiTi", "FangSong", "LiSu"})
        for row in sources.values():
            self.assertRegex(row["sha256"], r"^[0-9a-f]{64}$")
            setup.check_url(row["url"], row.get("official_microsoft_source", False))
        self.assertEqual([key for key, row in sources.items() if "fallback_url" in row], ["lisu"])
        self.assertEqual(sources["lisu"]["fallback_url"], "https://ghfast.top/" + sources["lisu"]["url"])

    def test_mirrored_download_alternates_routes_and_restarts_from_zero(self):
        direct = "https://raw.githubusercontent.com/example/font.ttf"
        mirror = "https://ghfast.top/" + direct
        item = source("simli.ttf", self.payload, fallback_url=mirror)
        item["url"] = direct
        target = self.directory / "font"
        for responses, order in (
            ([Response(self.payload, direct)], [direct]),
            ([TimeoutError(), Response(self.payload, mirror)], [direct, mirror]),
            ([Response(self.payload[:3], direct), OSError(), Response(self.payload, direct)],
             [direct, mirror, direct]),
            ([TimeoutError(), OSError(), TimeoutError(), Response(self.payload, mirror)],
             [direct, mirror, direct, mirror]),
        ):
            with self.subTest(order=order), patch.object(setup, "urlopen", side_effect=responses) as network:
                setup.download(item, target)
                self.assertEqual([call.args[0] for call in network.call_args_list], order)
                self.assertEqual(target.read_bytes(), self.payload)

        with patch.object(setup, "urlopen", side_effect=TimeoutError("offline")) as network:
            with self.assertRaisesRegex(OSError, "simli.ttf from ghfast.top, attempt 4/4"):
                setup.download(item, target)
            self.assertEqual([call.args[0] for call in network.call_args_list], [direct, mirror] * 2)

    def test_mirrored_download_shares_one_time_budget(self):
        item = source("simli.ttf", self.payload, fallback_url="https://ghfast.top/font")
        now = 0

        def stalled(url, timeout):
            nonlocal now
            now += 220 if now == 0 else timeout
            raise TimeoutError("stalled")

        with patch.object(setup, "monotonic", side_effect=lambda: now), patch.object(
            setup, "urlopen", side_effect=stalled
        ) as network:
            with self.assertRaisesRegex(OSError, "simli.ttf.*240"):
                setup.download(item, self.directory / "font")
            self.assertEqual([call.kwargs["timeout"] for call in network.call_args_list], [60, 20])

    def test_slow_response_cannot_reset_the_mirror_budget(self):
        now = 0

        class Trickle(Response):
            def read1(self, size):
                nonlocal now
                now += 40
                return super().read1(1)

        item = source("simli.ttf", self.payload, fallback_url="https://ghfast.top/font")
        with patch.object(setup, "monotonic", side_effect=lambda: now), patch.object(
            setup, "urlopen", return_value=Trickle(self.payload)
        ) as network:
            with self.assertRaisesRegex(TimeoutError, "240s budget exhausted"):
                setup.download(item, self.directory / "font")
            self.assertEqual(now, 240)
            network.assert_called_once()

    def test_mirror_does_not_bypass_hash_or_https(self):
        mirror = "https://ghfast.top/https://raw.githubusercontent.com/example/font.ttf"
        item = source("simli.ttf", self.payload, fallback_url=mirror)
        with patch.object(setup, "urlopen", side_effect=[OSError(), Response(b"x" * len(self.payload), mirror)]):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                setup.download(item, self.directory / "font")
        with patch.object(setup, "urlopen", side_effect=OSError()) as network:
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                setup.download({**item, "fallback_url": "http://invalid/"}, self.directory / "font")
            self.assertEqual(network.call_count, 1)

    def test_https_and_microsoft_origin_are_checked_before_use(self):
        target = self.directory / "download"
        for url in ("http://fs.microsoft.com/font", "https://microsoft.com.example.org/font"):
            for redirect in (False, True):
                with self.subTest(url=url, redirect=redirect), patch.object(
                    setup, "urlopen", return_value=Response(self.payload, url)
                ) as network:
                    candidate = {**self.source, "url": self.source["url"] if redirect else url}
                    with self.assertRaises(ValueError):
                        setup.download(candidate, target)
                    self.assertEqual(network.call_count, int(redirect))
        with patch.object(setup, "urlopen", return_value=Response(
            self.payload, "https://cdn.microsoft.com/font"
        )):
            setup.download(self.source, target)
        self.assertEqual(target.read_bytes(), self.payload)

    def test_bad_checksum_or_oversized_payload_is_not_retried(self):
        for payload in (b"x" * len(self.payload), self.payload + b"extra"):
            with self.subTest(payload=payload), patch.object(
                setup, "urlopen", return_value=Response(payload)
            ) as network:
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    setup.download(self.source, self.directory / "download")
                self.assertEqual(network.call_count, 1)

    def test_interrupted_download_restarts_and_retries_are_bounded(self):
        target = self.directory / "download"
        responses = [OSError("offline"), Response(self.payload[:5]), Response(self.payload)]
        with patch.object(setup, "urlopen", side_effect=responses) as network:
            setup.download(self.source, target)
        self.assertEqual(network.call_count, 3)
        self.assertEqual(target.read_bytes(), self.payload)
        with patch.object(setup, "urlopen", side_effect=OSError("offline")) as network:
            with self.assertRaisesRegex(OSError, "offline"):
                setup.download(self.source, target)
        self.assertEqual(network.call_count, 3)

    def test_failed_transfer_reports_source_attempt_and_progress(self):
        for size, reason in ((0, "timed out"), (5, "Incomplete response")):
            failures = [Response(self.payload[:size]) if size else TimeoutError(reason) for _ in range(3)]
            with self.subTest(size=size), patch.object(setup, "urlopen", side_effect=failures):
                with self.assertRaises(OSError) as raised:
                    setup.download(self.source, self.directory / "download")
                self.assertIn("test.ttf from fs.microsoft.com, attempt 3/3", str(raised.exception))
                self.assertIn(f"{size}/{len(self.payload)} bytes", str(raised.exception))
                self.assertIn(reason, str(raised.exception))

    def test_local_file_errors_never_trigger_another_request(self):
        item = source("simli.ttf", self.payload, fallback_url="https://ghfast.top/font")
        target = self.directory / "simli.ttf"
        for stage, code, reason in (
            ("open", errno.EACCES, "Permission denied"),
            ("write", errno.ENOSPC, "No space left on device"),
            ("close", errno.EIO, "Input/output error"),
        ):
            with self.subTest(stage=stage), patch.object(Path, "open") as opener, patch.object(
                setup, "urlopen", side_effect=lambda url, **kw: Response(self.payload, url)
            ) as network:
                error = OSError(code, reason)
                if stage == "open":
                    opener.side_effect = error
                elif stage == "write":
                    opener.return_value.__enter__.return_value.write.side_effect = error
                else:
                    opener.return_value.__exit__.side_effect = error
                with self.assertRaises(OSError) as raised:
                    setup.download(item, target)
                self.assertEqual(network.call_count, 0 if stage == "open" else 1)
                self.assertEqual(raised.exception.errno, code)
                self.assertIn(str(target), str(raised.exception))
                self.assertIn(reason, str(raised.exception))
                self.assertNotIn("ghfast.top", str(raised.exception))

    def test_response_read_error_after_partial_write_switches_routes(self):
        class Interrupted(Response):
            def read1(self, size):
                if self.tell():
                    raise ConnectionResetError("connection reset")
                return super().read1(5)

        item = source("simli.ttf", self.payload, fallback_url="https://ghfast.top/font")
        first = Interrupted(self.payload)
        target = self.directory / "font"
        with patch.object(setup, "urlopen", side_effect=[first, Response(self.payload)]) as network:
            setup.download(item, target)
        self.assertTrue(first.closed)
        self.assertEqual([call.args[0] for call in network.call_args_list], [item["url"], item["fallback_url"]])
        self.assertEqual(target.read_bytes(), self.payload)

    def test_existing_destination_is_rejected_before_network(self):
        self.destination.mkdir()
        marker = self.destination / "keep.ttf"
        marker.write_bytes(b"existing")
        alias = self.directory / "alias"
        alias.symlink_to(self.destination, target_is_directory=True)
        with patch.object(setup, "urlopen") as network:
            for target in (self.destination, alias):
                with self.subTest(target=target), self.assertRaisesRegex(ValueError, "must be empty"):
                    setup.install({}, target)
            network.assert_not_called()
        self.assertEqual(marker.read_bytes(), b"existing")

    def test_bad_source_does_not_create_an_installation(self):
        with patch.object(setup, "urlopen", return_value=Response(self.payload)):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                setup.install({"song": {**self.source, "sha256": "0" * 64}}, self.destination)
        self.assertFalse(self.destination.exists())

    def test_concurrent_download_failure_never_installs_or_leaves_scratch(self):
        sources = {name: source(name, self.payload, postscript_name=name)
                   for name in ("bad.ttf", "good.ttf")}
        started, paths = Barrier(2), []

        def fetch(candidate, path):
            paths.append(path)
            started.wait(timeout=5)
            path.write_bytes(self.payload)
            if candidate["filename"] == "bad.ttf":
                raise ValueError("bad checksum")

        with patch.object(setup, "download", side_effect=fetch), patch.object(
            setup, "check_font"
        ) as scan, patch.object(setup.shutil, "copyfile") as install:
            with self.assertRaisesRegex(ValueError, "bad checksum"):
                setup.install(sources, self.destination)
        self.assertEqual(len(paths), 2)
        self.assertFalse(self.destination.exists())
        self.assertTrue(all(not path.parent.exists() for path in paths))
        scan.assert_not_called()
        install.assert_not_called()

    def test_source_filename_collisions_are_rejected_before_download(self):
        sources = {name: source(name, self.payload, postscript_name=name)
                   for name in ("shared.ttf", "SHARED.TTF")}
        with patch.object(setup, "download") as download:
            with self.assertRaisesRegex(ValueError, "Source filenames collide"):
                setup.install(sources, self.destination)
        download.assert_not_called()
        self.assertFalse(self.destination.exists())

    def test_fontconfig_checks_internal_name_and_rejects_invalid_files(self):
        result = subprocess.CompletedProcess([], 0, stdout="SimSun\n")
        with patch.object(setup.subprocess, "run", return_value=result):
            setup.check_font(Path("renamed.ttf"), "SimSun")
            with self.assertRaisesRegex(ValueError, "not SimHei"):
                setup.check_font(Path("simhei.ttf"), "SimHei")
        if shutil.which("fc-scan"):
            invalid = self.directory / "invalid.ttf"
            invalid.write_bytes(b"SimSun")
            with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                setup.check_font(invalid, "SimSun")

    @unittest.skipUnless(shutil.which("cabextract"), "Requires the image's cabextract")
    def test_cold_install_checks_every_face_and_preserves_package_filenames(self):
        chinese = {"simsun.ttf": "SimSun", "simhei.ttf": "SimHei", "simkai.ttf": "KaiTi",
                   "simfang.ttf": "FangSong", "simli.ttf": "LiSu"}
        times = {name.replace("times", "Times").replace(".ttf", ".TTF"): ps.encode()
                 for name, (ps, _) in setup.TIMES_FONTS.items()}
        payloads = {name: ps.encode() for name, ps in chinese.items()}
        payloads["times32.exe"] = cabinet_bytes(times)
        sources = {name: source(name, payloads[name], postscript_name=ps) for name, ps in chinese.items()}
        sources["corefonts"] = source("times32.exe", payloads["times32.exe"])
        times_hashes = {name.lower(): (payload.decode(), hashlib.sha256(payload).hexdigest())
                        for name, payload in times.items()}

        def fetch(url, **_):
            return Response(payloads[url.rsplit("/", 1)[1]], url)

        def check_name(path, name):
            self.assertEqual(path.read_bytes().decode(), name)

        with patch.object(setup, "urlopen", side_effect=fetch) as network, patch.object(
            setup, "TIMES_FONTS", times_hashes
        ), patch.object(setup, "check_font", side_effect=check_name) as scan:
            setup.install(sources, self.destination)
        self.assertEqual(network.call_count, 6)
        self.assertEqual(scan.call_count, 9)
        expected = {**{name: ps.encode() for name, ps in chinese.items()}, **times}
        self.assertEqual({p.name for p in self.destination.iterdir()}, set(expected))
        for filename, content in expected.items():
            self.assertEqual((self.destination / filename).read_bytes(), content)
            self.assertFalse((self.destination / filename).stat().st_mode & 0o222)

        shutil.rmtree(self.destination)
        with patch.object(setup, "urlopen", side_effect=fetch), patch.object(
            setup, "TIMES_FONTS", times_hashes
        ), patch.object(setup, "check_font", side_effect=ValueError("wrong internal face")):
            with self.assertRaisesRegex(ValueError, "wrong internal face"):
                setup.install(sources, self.destination)
        self.assertFalse(self.destination.exists())

        archive = self.directory / "times.exe"
        archive.write_bytes(payloads["times32.exe"])
        with self.assertRaisesRegex(ValueError, "Times payload SHA-256"):
            setup.extract_times(archive, self.directory / "bad-times")


if __name__ == "__main__":
    unittest.main()
