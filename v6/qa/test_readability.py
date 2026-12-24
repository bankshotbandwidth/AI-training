"""Counterexamples for edge geometry, photometry and CLI exposure. No poster policy here."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image
from scripts.common import digest
from scripts.poster import dispatch
from scripts.readability import measure_ink, nearest, ratios, sides, summary


class Geometry(unittest.TestCase):
    def test_edges_and_bounded_segments(self):
        frame = [20, 30, 50, 60]
        for b, expected in [
            ([34, 21, 12, 12], ["top"]),
            ([50, 85, 12, 19], ["bottom"]),
            ([13, 35, 10, 15], ["left"]),
            ([60, 35, 24, 18], ["right"]),
            ([12, 21, 17, 16], ["top", "left"]),
            ([19, 50, 68, 10], ["left", "right"]),
            ([13, 3, 7, 40], []),
            ([32, 0, 12, 30], []),
            ([66, 64, 2, 4], []),
            ([0, 90, 90, 12], []),
        ]:
            self.assertEqual([k for k, _ in sides(b, frame)], expected)

    def test_nearest_outside(self):
        rows = [
            ("a", 1, [25, 19, 46, 24], None),
            ("a", 2, [25, 26, 46, 29], None),
            ("b", 1, [22, 93, 48, 96], None),
            ("c", 1, [8, 40, 17, 60], None),
            ("d", 1, [79, 54, 99, 65], None),
            ("e", 1, None, None),
            ("x", 1, [2, 9, 4, 11], None),
        ]
        self.assertEqual(
            nearest(rows, [20, 30, 50, 60]),
            dict(top=[1, "a", 2], bottom=[3, "b", 1], left=[3, "c", 1], right=[9, "d", 1]),
        )

    def test_dark_area_not_lost(self):
        dark = np.zeros((24, 36, 3), np.uint8)
        backdrop = np.full_like(dark, 255)
        backdrop[16:] = 0
        mask = np.full((24, 36), 255, np.uint8)
        layout = {
            "fields": [dict(id="a", line_rects=[[0, 0, 36, 24]])],
            "media": [dict(id="p", rect=[0, 16, 36, 8])],
        }
        observed = measure_ink(dark, backdrop, mask, layout)
        self.assertEqual(observed["crossings"][0][-2:], [[288, 1.0, 1.0, 288], [576, 21.0, 21.0, 0]])
        self.assertEqual(observed["lines"][0][-1], [864, 1.0, 21.0, 288])
        self.assertTrue(np.isfinite(ratios(dark, backdrop)).all())

    def test_touching_box_with_no_ink_on_one_side(self):
        image = np.zeros((16, 12, 3), np.uint8)
        mask = np.zeros((16, 12), np.uint8)
        mask[:7] = 255
        layout = dict(
            fields=[dict(id="a", line_rects=[[0, 0, 12, 16]])],
            media=[dict(id="img", rect=[0, 8, 12, 8])],
        )
        out = measure_ink(image, 255 - image, mask, layout)
        self.assertIsNone(out["crossings"][0][5])
        self.assertEqual(out["crossings"][0][6][-1], 0)
        self.assertEqual(out["nearest"]["img"]["top"], [1, "a", 1])
        mask[:] = 0
        out = measure_ink(image, 255 - image, mask, layout)
        self.assertIsNone(out["lines"][0][-1])
        self.assertEqual(out["crossings"][0][5:], [None, None])

    def test_partial_and_legacy(self):
        img = np.zeros((10, 20, 3), np.uint8)
        m = dict(canvas=[20, 10], fields=[dict(id="x", line_rects=[[0, 0, 20, 10]], at360=[30])])
        self.assertFalse(summary(m)["实测笔画"])
        with patch("scripts.readability.MAX_REGION", 120):
            m["ink"] = measure_ink(img, img, img[:, :, 0], m)
        self.assertTrue(summary(m)["摘要截断"])
        self.assertFalse(summary(None)["available"])


class BrowserFeedback(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()

    def op(self, name, **arg):
        return dispatch(self.work, name, arg)

    def build(self, color):
        buf = io.BytesIO()
        Image.new("RGB", (660, 135), color).save(buf, format="PNG")
        b = buf.getvalue()
        assets = self.work / "assets"
        assets.mkdir()
        (assets / "local.png").write_bytes(b)
        self.job = dict(
            id="boundary",
            mode="demo",
            revision=1,
            canvas=dict(width=660, height=480, scale=2),
            assets=dict(art=dict(file="local.png", sha256=digest(b))),
            slots=dict(layer=dict(asset="art", kind="background")),
            facts=[dict(id="message", text="阅读空间"), dict(id="info", text="周末见")],
        )
        (self.work / "job.json").write_text(json.dumps(self.job, ensure_ascii=False))
        css = "#canvas{background:white;color:#0d1d2d;font:33px/1 StudioSans}#layer{position:absolute;width:660px;height:135px;top:167px;left:0}#message{position:absolute;left:70px;top:108px;font-size:80px;font-weight:750}#info{position:absolute;top:352px;left:70px}"
        first = self.op("start", css=css, intent=dict(headline="message", lines=["阅读空间"]))
        self.assertTrue(first["ok"], first)
        return first

    def observe(self):
        ticket = self.op("review", task="线下读书会")
        receipt = dict(attempt=ticket["attempt"], proof=ticket["proof"], observation="离线管道测试")
        return self.op("observe", **receipt)["evidence"]["意图核对"]["局部可读性"]

    def test_crossing_low_and_reversible(self):
        first = self.build("#1b3045")
        before = Path(first["files"]["poster_final.png"])
        obs = self.observe()
        self.assertEqual(obs["手机等效字号_按360宽"]["info"], [18.0])
        self.assertEqual(obs["跨边_字段行号图边位置_图内统计_图外该侧统计"][0][3], "top")
        self.assertGreater(obs["跨边_字段行号图边位置_图内统计_图外该侧统计"][0][5][3], 0)
        self.assertTrue(obs["局部反差低于3_字段行号墨迹xyxy统计"])
        self.assertEqual(self.op("status")["selected_readability"], obs)
        rev = self.op(
            "revise", reason="校验候选测量", changes=[dict(id="message", style={"top": "45px"})]
        )
        self.assertEqual(rev["phase"], "verify", rev)
        changed = self.observe()
        self.assertEqual(changed["跨边_字段行号图边位置_图内统计_图外该侧统计"], [])
        self.op("rollback")
        status = self.op("status")
        self.assertEqual(status["count"], 2)
        self.assertEqual(status["selected_readability"], obs)
        self.assertEqual(digest(before.read_bytes()), first["selected_sha256"])

    def test_legible_overlay_never_autochanged(self):
        r = self.build("#c3eef0")
        obs = self.observe()
        edge = obs["跨边_字段行号图边位置_图内统计_图外该侧统计"][0]
        self.assertTrue(edge[5] and edge[6])
        self.assertEqual(edge[5][3] + edge[6][3], 0)
        self.assertEqual(obs["局部反差低于3_字段行号墨迹xyxy统计"], [])
        final = self.op("keep")
        self.assertEqual(final["selected_sha256"], r["selected_sha256"])
        self.assertEqual(final["count"], 1)
