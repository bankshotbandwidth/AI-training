"""Equivalent geometry notations and fully validated static viewport conditions."""

import unittest

from scripts.common import Reject
from scripts.composition import line_box
from scripts.security import sanitize_css


class Input(unittest.TestCase):
    def test_equivalent_box_forms(self):
        expected = line_box([8, 5, 100, 12])
        for entry in [
            {"x": 8, "y": 5, "w": 100, "h": 12},
            {"rect": [8, 5, 100, 12], "text": "测试"},
            {"id": "a", "x": 8, "y": 5, "width": 100, "height": 12},
        ]:
            self.assertEqual(line_box(entry), expected)
        for bad in [
            {"x": 8, "y": 5, "width": 100},
            {"x": 8, "y": 5, "w": 100, "h": 12, "rect": [1, 2, 3, 4]},
            {"rect": [0, 0, -2, 12]},
            {"rect": [0, float("nan"), 1, 12]},
        ]:
            self.assertRaises(ValueError, line_box, bad)

    def test_static_query(self):
        value = "#first{color:red}@media screen and (min-width:840px){#more{color:blue}}@media (max-width:839px){#other{color:white}}"
        for w, label, off in ((840, "more", "other"), (839, "other", "more")):
            output = sanitize_css(value, {}, width=w)
            self.assertNotIn("@", output)
            self.assertIn(label, output)
            self.assertNotIn(off, output)
            self.assertIn("first", output)

    def test_inactive_unsafe_branch_still_rejected(self):
        q = "@media (max-width:350px)"
        for x in (
            "@import 'remote';",
            "@media (min-width:40px){p{color:blue}}",
            "p{background:url('//outside.invalid/a')}",
            "p{background:url('')}",
            "p{content:'extra'}",
        ):
            self.assertRaises(Reject, sanitize_css, q + "{" + x + "}", {}, width=1080)
        for x in ["@font-face{}", "@media print{}", "@keyframes spin{}", "@media (max-width:1024em){}"]:
            self.assertRaises(Reject, sanitize_css, x, {}, width=480)

    def test_viewport_is_not_design_height(self):
        from scripts.briefing import author_canvas

        for sample in (320, 900, 1400):
            free = author_canvas({"width": 1000, "scale": 2, "viewport": sample})
            self.assertNotIn("height", free)
            self.assertNotIn("viewport", free)
            self.assertNotIn("scale", free)
        self.assertEqual(author_canvas({"width": 1000, "height": 700, "viewport": 450})["height"], 700)
        self.assertEqual(author_canvas({"width": 1000, "ratio": [2, 3]})["ratio"], [2, 3])
