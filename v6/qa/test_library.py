"""Scope, registration and lookup properties independent of artwork identifiers."""

import unittest

from scripts.asset_search import AssetIndex, read_catalog
from scripts.composition import CompositionSession, measure


class Library(unittest.TestCase):
    def test_progressive_full_consistency(self):
        full, signature = read_catalog()
        deep = AssetIndex(full, signature)
        s = CompositionSession()
        self.assertEqual(s.index["source"], signature)
        for code in s.vocab["scenes"]:
            q = {"scene": code, "context": s.vocab["scenes"][code], "top_k": 8}
            self.assertEqual(
                [r["id"] for r in s.search(q)["candidates"]],
                [r["id"] for r in deep.search(q)["candidates"]],
            )

    def test_focus_queries(self):
        s = CompositionSession()
        for query in (
            "工程师",
            "毕业生",
            "讲师",
            "耳机",
            "文件夹",
            "芯片",
            "篮球",
            "市集",
            "灯笼",
            "粽子",
        ):
            r = s.search(dict(context=query, subjects=[query]))
            self.assertTrue(r["candidates"], query)
            uid = r["candidates"][0]["id"]
            detail = s.details([uid])["details"][0]
            self.assertGreater(len(s.verified_image(uid)), 5000)
            m = measure(
                detail, dict(slot=[0, 0, 1000, 800], fit="cover", position=[0.5, 0.5], lines=[])
            )
            self.assertTrue(0 <= m["core_pct"] <= 100)
            s.search({"context": "unassigned", "mode": "original"})
            with self.assertRaises(ValueError):
                s.verified_image(uid)

    def test_unique_and_available(self):
        c, _ = read_catalog()
        ids = {row["id"] for row in c["assets"]}
        self.assertEqual(len(ids), c["source"]["indexed"])
        self.assertEqual(
            sum(r["origin"]["collection"] == "V6" for r in c["assets"]), c["source"]["new_art"]
        )

    def test_multiple_domains(self):
        c, sig = read_catalog()
        s = CompositionSession()
        full = AssetIndex(c, sig)
        choices = list(s.vocab["scenes"])
        for a, b in zip(choices, choices[1:] + choices[:1]):
            query = dict(scene=[a, b], top_k=11)
            expected = [r["id"] for r in full.search(query)["candidates"]]
            self.assertEqual(
                expected,
                [r["id"] for r in s.search(dict(scene=a[:2] + "、" + b[:2], top_k=11))["candidates"]],
            )
            self.assertEqual(
                expected, [r["id"] for r in s.search(dict(scene=[b, a], top_k=11))["candidates"]]
            )
        for bad in [[], "01、", "01、00", ["01", False], "01,02,03,04"]:
            with self.assertRaises(ValueError):
                s.search(dict(scene=bad))
