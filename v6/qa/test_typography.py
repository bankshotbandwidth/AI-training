"""Exercise the public CLI operations with no model, network, or scenario-specific logic."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import typography
from scripts.common import Reject
from scripts.poster import dispatch
from scripts.resources import Resource
from scripts.security import sanitize

from tools import package


class Typography(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()

    def start(self, words, css):
        job = dict(
            id="letters",
            revision=1,
            mode="demo",
            assets={},
            slots={},
            preserve_order=True,
            canvas=dict(width=1100, scale=1),
            facts=[dict(id="part" + str(n), text=w) for n, w in enumerate(words)],
        )
        (self.work / "job.json").write_text(json.dumps(job, ensure_ascii=False))
        result = dispatch(
            self.work,
            "start",
            dict(
                css="#canvas{padding:50px;background:white;color:#173725;font-size:60px;line-height:1.65;font-synthesis:none}"
                + css
            ),
        )
        self.assertTrue(result.get("ok"), result)
        return result, json.loads(
            Path(result["files"]["poster_final.png"]).with_name("report.json").read_text()
        )["typography"]

    def test_all_native_families_match(self):
        rows = dispatch(self.work, "fonts", {})["faces"]
        words = ["2026" if row["alias"] == "StudioDigits" else "一起成长" for row in rows]
        css = "".join(
            "#part%d{font-family:%s,sans-serif;font-weight:%d}" % (i, r["alias"], r["weight"][-1])
            for i, r in enumerate(rows)
        )
        status, info = self.start(words, css)
        self.assertEqual(len(info["fields"]), 9)
        self.assertEqual(len(info["loaded"]), 9)
        self.assertEqual(status["typography"]["review"], [])
        for actual, face in zip(info["fields"], rows):
            self.assertEqual(actual["requested"], face["alias"])
            self.assertEqual(actual["state"], "matched")
            self.assertTrue(actual["actual"][0]["web"])

    def test_mixing_and_weight(self):
        result, info = self.start(
            ["2026年", "申报", "活动"],
            "#part0,#part1{font-family:StudioDigits,StudioSans,sans-serif;font-weight:700}#part2{font-family:StudioHarmony;font-weight:300}",
        )
        self.assertEqual([r["state"] for r in info["fields"]], ["mixed", "fallback", "matched"])
        self.assertEqual(info["fields"][2]["available"], [700])
        self.assertEqual(len(result["typography"]["review"]), 3)
        self.assertEqual(dispatch(self.work, "status", {})["typography"], result["typography"])

    def test_unregistered_family_keeps_system_choice(self):
        _, info = self.start(["年度计划"], "#part0{font-family:sans-serif}")
        self.assertEqual(info["loaded"], [])
        self.assertEqual(info["fields"][0]["state"], "untracked")

    def test_measurement_does_not_commit_a_proof(self):
        job = dict(
            id="measure",
            revision=1,
            mode="demo",
            assets={},
            slots={},
            canvas=dict(width=960, scale=1),
            facts=[dict(id="subject", text="一起成长，向新而行")],
        )
        (self.work / "job.json").write_text(json.dumps(job, ensure_ascii=False))
        q = dict(
            id="subject",
            width=520,
            options=[
                dict(family=name, size=62, tracking=0, weight=weight)
                for name, weight in [("StudioSans", 720), ("StudioKinetic", 400)]
            ],
        )
        result = dispatch(self.work, "font-trial", q)
        self.assertEqual([r["state"] for r in result["trials"]], ["matched", "matched"])
        self.assertLess(result["trials"][0]["remaining"], 0)
        self.assertGreater(result["trials"][1]["remaining"], 0)
        self.assertEqual(dispatch(self.work, "status", {})["count"], 0)
        self.assertFalse(any(self.work.rglob("*.png")))

    def test_trial_rejects_foreign_text_and_values(self):
        job = dict(facts=[dict(id="a", text="非空")], canvas=dict(width=600))
        face = dict(family="StudioSans", size=50, tracking=0, weight=500)
        q = dict(id="a", width=400, options=[face])
        for args in [
            dict(q, id="b"),
            dict(q, width=-5),
            dict(q, words="额外文案"),
            dict(q, options=[face] * 7),
            dict(q, options=[dict(face, family="../../file")]),
            dict(q, options=[dict(face, size=True)]),
            dict(q, options=[dict(face, tracking=float("inf"))]),
        ]:
            with self.assertRaises(Reject):
                typography.trial(job, args)

    def test_reserved_external_name(self):
        with self.assertRaisesRegex(Reject, "RESERVED_FONT"):
            sanitize(
                '<!doctype html><html><body><main data-canvas=""></main></body></html>',
                {"studiosans": Resource("studiosans", "font/woff2", b"wOF2")},
                local_faces=typography.LocalFaces(),
            )

    def test_hash_check(self):
        r = typography.catalog()["StudioBrush"]
        with self.assertRaisesRegex(Reject, "FONT_HASH"):
            typography.data(dict(r, sha256="0" * 64))
        with self.assertRaisesRegex(Reject, "FONT_PATH"):
            typography.data(dict(r, file="../forged.ttf"))
        with (
            patch.object(typography, "CATALOG", "0" * 64),
            self.assertRaisesRegex(Reject, "FONT_CATALOG_HASH"),
        ):
            typography.menu()

    def test_sealed_font_bytes_and_notice(self):
        for name in package.FONT_FILES:
            payload = (package.SKILL / name).read_bytes()
            package.scan(name, payload)
            with self.assertRaisesRegex(package.Blocked, "FONT_FILE_DRIFT"):
                package.scan(name, payload[:-1])
        with self.assertRaisesRegex(package.Blocked, "FONT_FILE_DRIFT"):
            package.scan("assets/fake.ttf", b"not a typeface")
