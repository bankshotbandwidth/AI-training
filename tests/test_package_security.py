"""Regression fixtures stay in disposable directories. No release files are modified."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import package_security as guard
import test_v4_package as pack


class SecurityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "dist").mkdir()
        (self.root / "scripts").mkdir()
        self.name = guard.INSTALL + "/scripts/sample.py"
        self.source = self.root / "scripts/sample.py"
        self.source.write_bytes(b"pass")
        self.target = self.root / "dist/byd-poster-maker-v4-candidate.zip"
        self.target.write_bytes(b"previous")

    def test_allowlist_without_release_archives(self):
        manifest = self.root / "tests/v4_package_files.txt"
        manifest.parent.mkdir()
        manifest.write_bytes(Path(__file__).with_name(manifest.name).read_bytes())
        with patch.object(zipfile, "ZipFile", side_effect=AssertionError("ZIP dependency")):
            self.assertIn(guard.INSTALL + "/scripts/canvas_facts.py", guard.allowlist(self.root))
            manifest.write_text("SKILL.md\n", encoding="utf-8")
            with self.assertRaisesRegex(guard.PackageError, "ALLOWLIST_CHANGED"):
                guard.allowlist(self.root)

    def test_both_upload_findings_and_legacy_rules(self):
        for sample, code in [
            ("with Image.open(path) as im:", "OPEN_PATH"),
            ("with Image.open(path) as src:", "OPEN_PATH"),
            ("Image.open (\n  photo_path, formats=('PNG',))", "OPEN_PATH"),
            ("open(path, 'rb')", "OPEN_PATH"),
            ("base64 . b64encode(data)", "BASE64_ENCODE"),
            ("bits ^ 0x5412", "QR_XOR"),
        ]:
            with self.subTest(sample=sample), self.assertRaisesRegex(guard.PackageError, code):
                guard.scan(self.name, sample.encode())
        guard.scan(self.name, b'Image.open(stream, formats=("PNG",))')

    def test_illustrations_are_inert(self):
        name=guard.INSTALL+'/assets/plates/fixture.svg'
        for node in ['<script/>','<path onload="go"/>','<animate/>','<text>TEST</text>',
                     '<image href="local.jpg"/>','<rect fill="url(elsewhere)"/>','<style/>']:
            data='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 1400">'+node+'</svg>'
            with self.subTest(node=node), self.assertRaisesRegex(guard.PackageError,'INVALID_PLATE'):
                guard.scan(name,data.encode())

    def test_text_checks_and_redaction(self):
        for ext, sample in [("svg", 'href="https://example.invalid/x"'),
                            ("css", 'url(//example.invalid/x)'), ("json", '"api_key":"dummyvalue"'),
                            ("md", "/Users/example"), ("html", "POSTER_ALIYUN")]:
            with self.subTest(ext=ext), self.assertRaises(guard.PackageError) as caught:
                guard.scan("example." + ext, ("\n" + sample).encode())
            self.assertIn(":2 ", str(caught.exception))
            self.assertNotIn(sample, str(caught.exception))

    def test_static_style_and_image_validation(self):
        with self.assertRaises(guard.PackageError):
            guard.scan(guard.INSTALL + '/assets/classic/bad.css', b'p{background:url(unsafe)}')
        with self.assertRaises(guard.PackageError):
            guard.scan(guard.INSTALL + '/assets/css/poster-craft.css', b'@import "remote";')
        for ext in ('png','jpg'):
            with self.assertRaises(guard.PackageError):
                guard.scan(guard.INSTALL + '/assets/bad.'+ext,b'unsupported')

    def test_entry(self):
        for data in (b"---\nname: demo\n---\nlicense: Proprietary",
                     b"---\nlicense: Proprietary\n---\n" + b"x" * 7500):
            with self.assertRaisesRegex(guard.PackageError, "ENTRY_SIZE_OR_LICENSE"):
                guard.scan(guard.INSTALL + "/SKILL.md", data)

    def test_before_zip_and_previous_package_preserved(self):
        self.source.write_bytes(b"Image.open(path)")
        with patch.object(guard, "allowlist", return_value=[self.name]), \
                patch.object(zipfile, "ZipFile", side_effect=AssertionError("premature ZIP")), \
                self.assertRaisesRegex(guard.PackageError, "OPEN_PATH"):
            pack.build(self.root, candidate=True)
        self.assertEqual(self.target.read_bytes(), b"previous")

    def test_foreign_link(self):
        link = self.root / "scripts/link.py"
        try:
            link.symlink_to(self.source)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with patch.object(guard, "allowlist", return_value=[self.name.replace("sample", "link")]), \
                self.assertRaisesRegex(guard.PackageError, "INVALID_SOURCE"):
            guard.preflight(self.root)

    def test_content_or_extra_file(self):
        for name, text in [(self.name, b"fail"), ("../bad", b"pass")]:
            with zipfile.ZipFile(self.target, "w") as z:
                z.writestr(name, text)
            with self.assertRaises(guard.PackageError):
                guard.verify_archive(self.target, {self.name: b"pass"})

    def test_smoke_failure_preserves_candidate(self):
        with patch.object(guard, "allowlist", return_value=[self.name]), \
                patch.object(pack, "smoke_test", side_effect=RuntimeError("failed")), \
                self.assertRaisesRegex(RuntimeError, "failed"):
            pack.build(self.root, candidate=True)
        self.assertEqual(self.target.read_bytes(), b"previous")
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def test_no_optimized_bypass(self):
        proc = subprocess.run([sys.executable, "-B", "-O", pack.__file__, "--check-only"],
                              capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Packaging blocked", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
