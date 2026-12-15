"""Check release selection and import failures without network access."""

import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("sync_typst", Path(__file__).parents[1] / "scripts/sync-typst.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.layout = self.root / "layout"
        self.source = self.layout / "SOURCES.md"
        self.raw = {
            "lib.typ": b"new",
            "assets/review/sources.json": b"{}",
            "src/pages/bachelor.typ": b"../../assets/school/" * 3,
            "src/pages/graduate.typ": b"../../assets/school/" * 3,
            "src/document.typ": b"set document(title: config.title, author: if config.anonymous" +
                f' {{ ("ZUFE-Thesis-Typst", "浙江财经大学学位论文", "https://github.com/{sync.REPO}") }}'.encode(),
            "src/styles/math-layout.typ": r"请用 \\ 分行".encode(),
        }
        for name in self.raw:
            path = self.layout / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"old")
        self.raw["SOURCES.md"] = b"Apache + MIT"
        (self.layout / "LICENSE").write_bytes(b"Apache")
        (self.root / "LICENSE").write_bytes(b"MIT")
        for name in sync.LOGOS:
            path = self.root / "zufe-quarto-assets/InitFile" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"logo")
            self.raw["assets/school/" + name] = b"logo"
        self.source.write_text(f"[ZUFE-Thesis-Typst v1.0.9](https://github.com/{sync.REPO}/tree/{'a'*40}/.zufe) `{'0'*64}`")

    def release(self, tag="v1.0.10", **overrides):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for name, data in self.raw.items():
                z.writestr(".zufe/" + name, data)
            z.writestr(".github/workflows/private.yml", "not bundled")
        data = buf.getvalue()
        asset = dict(name=sync.PACKAGE, id=123, digest="sha256:" + hashlib.sha256(data).hexdigest())
        meta = dict(tag_name=tag, assets=[asset], draft=False, prerelease=False) | overrides
        return [json.dumps(meta), json.dumps({"sha": "b"*40}), data]

    def test_update_then_offline_check_and_noop(self):
        release = self.release()
        ref = self.root / "upstream"
        with patch.object(sync, "api", side_effect=release * 2) as api:
            self.assertEqual(sync.sync(self.layout, reference=ref), "v1.0.10")
            self.assertIsNone(sync.sync(self.layout))
            self.assertEqual(api.call_count, 5)
        self.assertEqual((self.layout / "lib.typ").read_bytes(), b"new")
        self.assertFalse((self.layout / "assets/school").exists())
        self.assertEqual({p.relative_to(ref).as_posix() for p in ref.rglob("*") if p.is_file()}, self.raw.keys() - {"SOURCES.md"})
        archive = self.root / "release.zip"
        archive.write_bytes(release[-1])
        sync.sync(self.layout, archive)
        (self.layout / "lib.typ").write_bytes(b"drift")
        with self.assertRaisesRegex(ValueError, "differs"):
            sync.sync(self.layout, archive)

    def test_reject_invalid_release_before_writing(self):
        for release in (self.release(prerelease=True), self.release(draft=True), self.release("v1.0.8"),
                        self.release("v1.0.9"), self.release("v1.0.10-rc1"), self.release()[:2] + [b"tampered"]):
            with patch.object(sync, "api", side_effect=release), self.assertRaises(ValueError):
                sync.sync(self.layout)
        for name in ("src/document.typ", "assets/school/emblem.png", "SOURCES.md", "fonts/private.ttf", "../escape"):
            with patch.dict(self.raw, {name: b"unexpected"}), patch.object(sync, "api", side_effect=self.release()):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    sync.sync(self.layout)
        self.assertEqual((self.layout / "lib.typ").read_bytes(), b"old")
        self.assertIn("v1.0.9", self.source.read_text())


if __name__ == "__main__":
    unittest.main()
