"""Explicit author decisions, measured positions and negative controls."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.common import Reject
from scripts.composition import audition
from scripts.poster import dispatch
from scripts.surface import planned_body


class Intent(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.job = dict(
            id="demo",
            revision=1,
            mode="demo",
            preserve_order=True,
            canvas=dict(width=720, scale=1),
            assets={},
            slots={},
            facts=[
                dict(id="label", text="春季 /  星光 & 海"),
                dict(id="item", text="第一阶段", group="note"),
                dict(id="end", text="第二阶段", group="note"),
            ],
        )
        (self.work / "job.json").write_text(json.dumps(self.job))

    def command(self, op, **args):
        return dispatch(self.work, op, args)

    def observe(self):
        a = self.command("review", task="活动")
        return self.command(
            "observe", attempt=a["attempt"], proof=a["proof"], observation="本地自动化回执"
        )["evidence"]["意图核对"]

    def test_author_break_keeps_source(self):
        p = dict(headline="label", lines=["春季 /", "星光&海"])
        r = self.command(
            "start",
            intent=p,
            css="#canvas{padding:30px;font:28px/1.6 sans-serif;color:#103635;background:white}",
        )
        self.assertTrue(r["ok"], r)
        t = self.observe()
        self.assertTrue(t["逐行吻合"])
        self.assertEqual("".join(t["实际标题行"]), self.job["facts"][0]["text"])

    def test_rejected_replacement(self):
        for lines in [["春季", "星光 & 海"], ["<br>"], ["", "春季"], [9]]:
            with self.assertRaises(Reject):
                planned_body(self.job, dict(headline="label", lines=lines), None)

    def test_flow_and_binding(self):
        q = dict(scene="05", context="教室", top_k=3)
        slot = [0, 0, 720, 300]
        c = self.command("audition", query=q, slot=slot)["candidates"]
        self.assertTrue(c)
        p = dict(
            headline="label",
            lines=["春季 /  星光 & 海"],
            focus="whole",
            flow_from="item",
            why="标题借景",
        )
        b = dict(
            query=q,
            id=c[0]["id"],
            placement=dict(slot=slot, position=[0.5, 0.5], fit="cover", lines=[]),
        )
        r = self.command(
            "start",
            intent=p,
            art=b["id"],
            binding=b,
            css="#canvas{font:24px/1.5 sans-serif;color:black;background:white}#label{position:relative;background:white;width:55%;padding:16px}#note{padding:32px}",
        )
        self.assertTrue(r["ok"], r)
        a = self.observe()
        self.assertGreater(a["分区后首行距图底"], 20)
        self.assertAlmostEqual(a["核心框裁切后保留百分比"], c[0]["试放"]["居中铺满"][1], delta=0.15)
        self.assertEqual(a["实际图框"], slot)

    def test_layout_uses_group_boundary(self):
        body = planned_body(
            self.job,
            dict(flow_from="end"),
            dict(placement=dict(slot=[0, 0, 400, 312], position=[0.5, 0.5], fit="cover")),
        )
        self.assertIn("min-height:312px", body)
        self.assertLess(body.index("</header>"), body.index('data-group="note"'))

    def test_no_auto_band(self):
        from scripts.surface import inventory

        self.assertEqual(planned_body(self.job, dict(focus="detail"), None), inventory(self.job))
        with self.assertRaises(Reject):
            planned_body(self.job, dict(flow_from="label"), None)

    def test_all_collisions_sent(self):
        a = self.command(
            "start",
            css="#canvas{height:500px;font:24px/1.5 sans-serif}[data-fact]{position:absolute;top:45px}",
        )
        self.assertFalse(a["ok"])
        self.assertGreaterEqual(len(a["evidence"]["实测"]["同次实测问题"]), 3)

    def test_duplicate_budget(self):
        bad = "#canvas{height:4px;font-size:40px}"
        self.assertFalse(self.command("start", css=bad)["ok"])
        b = self.command("revise", css=bad, reason="原样")
        self.assertEqual(b["issue"]["code"], "UNCHANGED_REPAIR")
        self.assertTrue(b["closed"])
        self.assertEqual(self.command("status")["count"], 2)

    def test_repair_refreshes_declared_goal(self):
        self.assertFalse(
            self.command("start", css="#canvas{height:4px;font-size:40px}", intent={"why": "先前"})[
                "ok"
            ]
        )
        self.assertTrue(
            self.command(
                "revise", css="#canvas{padding:50px;font:24px/1.5 sans-serif}", intent={"why": "重排"}
            )["ok"]
        )
        self.assertEqual(self.observe()["作者意图"]["why"], "重排")

    def test_compare_shortlist_with_mixed_formats(self):
        q = {"context": "仪器", "scene": "05"}
        answer = audition(q, [0, 0, 700, 300])
        self.assertEqual(
            [x["id"] for x in answer["candidates"]],
            [x["id"] for x in self.command("search", **q)["candidates"]],
        )
        for c in answer["candidates"]:
            choices = c["试放"]
            self.assertGreaterEqual(choices["按核心居中铺满"][1], choices["居中铺满"][1] - 0.1)
            self.assertEqual(choices["完整放入"][1], 100)

    def test_author_gap_applied_once(self):
        q = dict(scene="05", context="课")
        c = self.command("search", **q)["candidates"][0]
        b = dict(
            query=q,
            id=c["id"],
            placement=dict(slot=[0, 0, 720, 220], position=[0.5, 0.5], fit="cover", lines=[]),
        )
        plan = dict(headline="label", lines=["春季 / 星光 & 海"], flow_from="label", gap=42)
        layout = self.command("layout", binding=b, intent=plan)
        self.assertIn("min-height:262px", layout["body"])
        out = self.command(
            "start",
            art=c["id"],
            binding=b,
            intent=plan,
            css="#canvas{background:white;color:black;font:24px/1.5 sans-serif}#artwork{background:#fff}.opening{position:relative;background:#eee}#label{margin-top:0}",
        )
        self.assertTrue(out["ok"], out)
        notes = self.observe()
        self.assertAlmostEqual(notes["分区后首行距图底"], 42, delta=7)

    def test_full_field_echo_is_lossless(self):
        lines = [f["text"] for f in self.job["facts"]]
        plan = dict(headline="label", lines=lines)
        body = planned_body(self.job, plan, None)
        self.assertNotIn("<br>", body)
        self.assertNotIn("第一阶段", body)
        with self.assertRaises(Reject):
            planned_body(self.job, dict(headline="label", lines=lines[::-1]), None)
        with self.assertRaises(Reject):
            planned_body(self.job, dict(headline="label", lines=[lines[0], "替换", lines[2]]), None)

    def test_zero_area_does_not_authorize_media(self):
        for rect in [[0, 0, 0, 0], [0, 20, 460, 0], [20, 20, 0, 150]]:
            self.assertEqual(audition({"scene": "03"}, rect)["candidates"], [])
        for rect in [[0, 0, 0, -1], [0, 50, 20, False], [0, 0, 0]]:
            with self.assertRaises(ValueError):
                audition({"scene": "03"}, rect)

    def test_invalid_first_short_repair(self):
        res = self.command(
            "start", css="#canvas{height:470px;font-size:26px}#label,#item{position:absolute;top:50px}"
        )
        self.assertFalse(res["ok"])
        fixed = self.command("revise", overrides="#label,#item{position:static}", reason="回到正常流")
        self.assertEqual(fixed["phase"], "repaired")
        self.assertEqual(self.command("status")["count"], 2)

    def test_append_cannot_mask_invalid_css(self):
        res = self.command("start", css="#canvas{background:url('')}")
        self.assertFalse(res["ok"])
        denied = self.command("revise", overrides="#canvas{background:white}")
        self.assertFalse(denied["ok"])
        self.assertEqual(denied["issue"]["code"], "UNREGISTERED_URL")

    def test_valid_first_rejects_append(self):
        self.assertTrue(
            self.command("start", css="#canvas{padding:20px;font:24px/1.5 sans-serif}")["ok"]
        )
        self.observe()
        self.assertEqual(
            self.command("revise", overrides="#canvas{padding:0}", reason="test")["phase"], "fallback"
        )

    def test_warning_survives_keep(self):
        r = self.command(
            "start", css="#canvas{font:42px/1.5 sans-serif;background:#fff;color:#aaa;padding:30px}"
        )
        self.assertTrue(r["ok"])
        self.observe()
        self.assertTrue(self.command("keep")["attention"])
        self.assertEqual(r["warnings"], self.command("status")["attention"])
