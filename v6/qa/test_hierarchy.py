"""Tests of provenance, off-device scaling and goal propagation. No design ranking."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.briefing import visual_question
from scripts.common import Reject
from scripts.hierarchy import summarize, validate
from scripts.poster import dispatch

from qa.test_workflow import SIMPLE, STYLE

GOAL = [{"fields": ["when", "where"], "intent": "一起找到两项"}]


class Reading(unittest.TestCase):
    def test_links(self):
        self.assertEqual(validate(GOAL, SIMPLE), GOAL)
        self.assertEqual(validate([], SIMPLE), [])
        for keys in [["unregistered"], [], ["where", "where"], ["event"], [{}]]:
            with self.assertRaises(Reject):
                validate([dict(fields=keys, intent="定位")], SIMPLE)
        with self.assertRaises(Reject):
            validate([dict(GOAL[0], css="body")], SIMPLE)
        with self.assertRaises(Reject):
            validate([dict(GOAL[0], intent="")], SIMPLE)

    def test_overlap_and_mixed(self):
        m = dict(
            canvas=[720, 400],
            fields=[
                dict(id="head", fonts=[60], line_rects=[[0, 0, 200, 80]]),
                dict(id="when", fonts=[20, 30], weights=["400", "700"], line_rects=[[0, 100, 120, 40]]),
                dict(id="where", fonts=[24], line_rects=[[200, 120, 120, 40]]),
            ],
            media=[dict(id="a", rect=[0, 0, 200, 80]), dict(id="b", rect=[220, 0, 20, 80])],
        )
        info = summarize(GOAL, m, "head")
        goal = info["阅读组_目标_各项_纵向占比"][0]
        self.assertEqual(goal[1][0][1], [10, 15])
        self.assertEqual(goal[1][0][3], [33.3, 50.0])
        self.assertEqual(goal[2], 15)
        self.assertEqual(info["图框纵向占比%"], 20)
        self.assertEqual(info["末行或图框以下占比%"], 60)
        self.assertEqual(info["未分组文字"], ["head"])
        self.assertFalse(summarize(GOAL, None)["available"])
        self.assertIsNone(summarize(GOAL, m)["标题参照"])

    def test_independent(self):
        self.assertEqual(visual_question("强调左侧"), visual_question("强调右侧"))
        self.assertNotIn("强调左侧", visual_question("强调左侧"))
        self.assertIn("复查", visual_question("无", "复查"))
        self.assertLessEqual(len(visual_question("x" * 1000, "x" * 500)), 300)

    def test_selected_proof(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            (root / "job.json").write_text(json.dumps(SIMPLE))
            post = dict(css=STYLE, reading=GOAL, intent=dict(headline="head", lines=["交流日"]))
            self.assertTrue(dispatch(root, "start", post)["ok"])
            token = dispatch(root, "review", {"task": "机密提示"})
            self.assertNotIn("机密提示", token["question"])
            item = dict(proof=token["proof"], attempt=1, observation="交流日")
            observation = dispatch(root, "observe", item)["evidence"]["阅读核对"]
            self.assertEqual(observation["阅读组_目标_各项_纵向占比"][0][0], GOAL[0]["intent"])
            self.assertEqual(observation["标题参照"], "head")
            dispatch(root, "keep", {})
            self.assertEqual(dispatch(root, "status", {})["selected_hierarchy"], observation)
