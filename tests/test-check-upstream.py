#!/usr/bin/env python3
"""Offline checks for release detection, failure reporting and Actions summaries."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_upstream", ROOT / "scripts/check-upstream.py")
CHECK = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CHECK
SPEC.loader.exec_module(CHECK)


class UpstreamReleaseCheck(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.manifest = self.directory / "upstream.json"
        self.baseline = {
            "repository": "sqsssq/ZUFE-Thesis",
            "tag": "v2.0.2",
            "commit": "a" * 40,
            "deviations": ["Retain bundled fonts."],
        }
        self.manifest.write_text(json.dumps(self.baseline), encoding="utf-8")
        environment = mock.patch.dict(os.environ, {}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)

    def response(self, tag="v2.0.2", **overrides):
        release = {"tag_name": tag, "draft": False, "prerelease": False}
        release.update(overrides)
        return io.BytesIO(json.dumps(release).encode())

    def run_check(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = CHECK.main(["--manifest", str(self.manifest)])
        return status, output.getvalue()

    def test_matching_release_succeeds_without_changing_baseline(self):
        before = self.manifest.read_bytes()
        with mock.patch.object(CHECK, "urlopen", return_value=self.response()) as fetch:
            status, output = self.run_check()
        self.assertEqual(status, 0)
        self.assertIn("Aligned:", output)
        self.assertIn(self.baseline["commit"], output)
        self.assertEqual(self.manifest.read_bytes(), before)
        request = fetch.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.github.com/repos/sqsssq/ZUFE-Thesis/releases/latest")
        self.assertEqual(fetch.call_args.kwargs, {"timeout": 15})
        self.assertIsNone(request.get_header("Authorization"))

    def test_new_release_fails_with_review_instruction_and_summary(self):
        summary = self.directory / "summary.md"
        summary.write_text("Existing step\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}), \
                mock.patch.object(CHECK, "urlopen", return_value=self.response("v2.1.0")):
            status, output = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("recorded v2.0.2, latest stable release v2.1.0", output)
        self.assertIn("https://github.com/sqsssq/ZUFE-Thesis/releases/tag/v2.1.0", output)
        self.assertIn("validate rendered PDFs before updating", output)
        self.assertTrue(summary.read_text().startswith("Existing step\n"))
        self.assertIn(output.strip(), summary.read_text())
        self.assertEqual(json.loads(self.manifest.read_text()), self.baseline)

    def test_invalid_manifests_do_not_contact_github(self):
        for field, value in (("repository", "https://example.org"), ("tag", ""),
                             ("commit", "main"), ("commit", None)):
            with self.subTest(field=field, value=value):
                self.manifest.write_text(json.dumps({**self.baseline, field: value}))
                with mock.patch.object(CHECK, "urlopen") as fetch:
                    status, output = self.run_check()
                self.assertEqual(status, 2)
                self.assertIn(f"Invalid upstream manifest field: {field}", output)
                fetch.assert_not_called()

    def test_missing_and_malformed_manifest_are_check_failures(self):
        self.manifest.unlink()
        with mock.patch.object(CHECK, "urlopen") as fetch:
            status, output = self.run_check()
            self.assertEqual(status, 2)
            self.assertIn("Cannot read upstream manifest", output)
            self.manifest.write_text("not json")
            self.assertEqual(self.run_check()[0], 2)
            self.manifest.write_text("[]")
            self.assertEqual(self.run_check()[0], 2)
            fetch.assert_not_called()

    def test_network_errors_are_not_reported_as_new_versions(self):
        errors = [
            HTTPError("https://api.github.com", 403, "Forbidden", None, None),
            HTTPError("https://api.github.com", 404, "Not found", None, None),
            HTTPError("https://api.github.com", 500, "Unavailable", None, None),
            URLError("offline"),
            TimeoutError("timed out"),
        ]
        for error in errors:
            with self.subTest(error=error), mock.patch.object(CHECK, "urlopen", side_effect=error):
                status, output = self.run_check()
                self.assertEqual(status, 2)
                self.assertIn("No version conclusion was reached", output)
                self.assertNotIn("Review required:", output)

    def test_drafts_prereleases_and_incomplete_responses_are_rejected(self):
        payloads = [
            {"tag_name": "v3.0.0", "draft": True, "prerelease": False},
            {"tag_name": "v3.0.0-rc1", "draft": False, "prerelease": True},
            {"tag_name": "v3.0.0"},
            {"draft": False, "prerelease": False},
            {"tag_name": "bad\nsummary", "draft": False, "prerelease": False},
            [],
        ]
        for payload in payloads:
            with self.subTest(payload=payload), mock.patch.object(
                    CHECK, "urlopen", return_value=io.BytesIO(json.dumps(payload).encode())):
                self.assertEqual(self.run_check()[0], 2)

    def test_invalid_json_is_a_check_failure(self):
        with mock.patch.object(CHECK, "urlopen", return_value=io.BytesIO(b"not json")):
            status, output = self.run_check()
        self.assertEqual(status, 2)
        self.assertIn("valid release JSON", output)

    def test_token_is_sent_only_in_header(self):
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "test-token"}), \
                mock.patch.object(CHECK, "urlopen", return_value=self.response()) as fetch:
            status, output = self.run_check()
        self.assertEqual(status, 0)
        self.assertEqual(fetch.call_args.args[0].get_header("Authorization"), "Bearer test-token")
        self.assertNotIn("test-token", output)

    def test_failure_is_written_to_actions_summary(self):
        summary = self.directory / "summary.md"
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}), \
                mock.patch.object(CHECK, "urlopen", side_effect=TimeoutError("timed out")):
            status, _ = self.run_check()
        self.assertEqual(status, 2)
        self.assertIn("Check failed:", summary.read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
