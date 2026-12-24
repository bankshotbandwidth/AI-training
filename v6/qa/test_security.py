"""Independent negative tests. Patterns appear only in the test tree, never in the package."""

import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools import package as guard


class Rules(unittest.TestCase):
    def test_code_rules(self):
        for data, msg in [
            ("open(path)", "OPEN_PATH"),
            ("Image.open(some_path)", "OPEN_PATH"),
            ('open (ctx.png_path, "rb")', "OPEN_PATH"),
            ("open(  a_PATH )", "OPEN_PATH"),
            ("data=base64.b64encode(raw)", "BASE64_ENCODE"),
            ("base64 . b64encode (raw)", "BASE64_ENCODE"),
            ("delta = flags ^ 0x5412", "QR_XOR"),
            ("exec(expr)", "DYNAMIC_EXEC"),
            ("import requests", "UNSAFE_RUNTIME_IMPORT"),
            ("import subprocess", "UNEXPECTED_SUBPROCESS"),
            ("os.system(command)", "SHELL"),
        ]:
            with self.subTest(msg=msg), self.assertRaisesRegex(guard.Blocked, msg):
                guard.scan("scripts/a.py", data.encode())
        for data in [b"with Image.open(io.BytesIO(data)) as im:\n    im.load()", b"limit=0x5412"]:
            guard.scan("scripts/a.py", data)

    def test_windows_dependency_pin(self):
        data = (guard.SKILL / "requirements.txt").read_bytes()
        guard.scan("requirements.txt", data)
        for altered in (
            data.replace(b"==311", b">=311"),
            data.replace(b"win32", b"linux"),
            data + b"unknown==1\n",
        ):
            with self.assertRaisesRegex(guard.Blocked, "REQUIREMENTS"):
                guard.scan("requirements.txt", altered)

    def test_private_text(self):
        for value in [
            "https://outside.invalid/doc",
            "url(//host.invalid/x)",
            "/Users/someone/Documents",
            'token="not-real"\npassword="fake-value"',
            "@byd.invalid",
            "/etc/passwd",
            "data:image/png;base64,aGVsbG8=",
            ".ssh/private",
        ]:
            with self.subTest(value=value), self.assertRaises(guard.Blocked):
                guard.scan("references/help.md", value.encode())

    def test_entry(self):
        base = (guard.SKILL / "SKILL.md").read_bytes()
        for data in (
            base + b"x" * 8000,
            base.replace(b"Proprietary", b"private"),
            base + b"read_file",
            base + b"{{TOOL_X}}",
            base.replace(b"read_image", b"other"),
        ):
            with self.assertRaises(guard.Blocked):
                guard.scan("SKILL.md", data)

    def test_extra_member(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "fake.zip"
            with zipfile.ZipFile(p, "x") as z:
                z.writestr("../unsafe.md", b"out")
            with self.assertRaisesRegex(guard.Blocked, "MEMBER_LIST"):
                guard.verify(p, {"SKILL.md": b"ok"})

    def test_links(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            real = root / "file"
            real.write_bytes(b"ok")
            self.assertEqual(guard.checked(real), b"ok")
            symbolic = root / "symbolic"
            symbolic.symlink_to(real)
            with self.assertRaises(guard.Blocked):
                guard.checked(symbolic)
            os.link(real, root / "copy")
            with self.assertRaises(guard.Blocked):
                guard.checked(real)

    def test_changed_probe(self):
        with self.assertRaisesRegex(guard.Blocked, "UNAPPROVED_BROWSER_PROBE"):
            guard.scan("scripts/dom_check.js", b"()=>({})")

    def test_missing_and_stowaway(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / "notes.md").write_text("extra")
            with self.assertRaisesRegex(guard.Blocked, "UNREVIEWED_FILE"):
                guard.preflight(root)

    def test_script_or_corrupt_image(self):
        for name, data in [
            ("scripts/hack.js", b"fetch('')"),
            ("assets/broken.jpg", b"invalid"),
            ("scripts/sample.pickle", b"bin"),
        ]:
            with self.assertRaises(guard.Blocked):
                guard.scan(name, data)

    def test_checked_whitelist(self):
        names = guard.approved_names()
        self.assertEqual(len(set(names)), len(names))
        self.assertTrue(
            {"SKILL.md", "scripts/poster.py", "assets/catalog.json", "references/commands.md"}
            < set(names)
        )

    def test_static_build(self):
        window = guard.preflight()
        self.assertEqual(len(window), len(guard.approved_names()))
