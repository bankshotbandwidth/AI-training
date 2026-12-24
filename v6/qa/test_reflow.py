"""Fixed-canvas reflow and attachment positioning, isolated from business inputs."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.common import Reject, digest
from scripts.poster import dispatch
from scripts.storage import Ledger
from scripts.visual_check import _offset

from qa import SKILL
from qa.test_workflow import SIMPLE

FLOW = """#canvas{padding:30px;color:#142131;background:white;font:24px/1.5 sans-serif}
#head{font-size:32px} #event{padding:20px;background:#e2ecff;margin-top:40px}"""


class Reflow(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()

    def start(self, job, css):
        (self.root / "job.json").write_text(json.dumps(job))
        return dispatch(self.root, "start", dict(css=css))

    def edit(self, source, goal):
        self.assertTrue(source["ok"], source)
        review = dispatch(self.root, "review", {})
        dispatch(self.root, "observe", dict(attempt=1, proof=review["proof"], observation="本地回归"))
        return dispatch(
            self.root,
            "revise",
            dict(changes=[dict(id="head", style={"font-size": goal})], reason="核实内容移动"),
        )

    def test_translated_group(self):
        for i, (size, dy) in enumerate([("40px", 12), ("24px", -12)]):
            out = self.edit(self.start(dict(SIMPLE, revision=i + 1), FLOW), size)
            self.assertEqual(out["phase"], "verify", out.get("diff"))
            self.assertEqual(out["diff"]["reflow"]["dy"], dy)
            self.assertEqual(out["selected"], 1)
            self.assertNotIn("交流日", str(Ledger(self.root).report(1)["flow"]))
            dispatch(self.root, "rollback", {})

    def test_background_drift_rollback(self):
        out = self.edit(
            self.start(
                SIMPLE,
                FLOW
                + "#canvas{background:linear-gradient(white,#ccd4ff)}#event{background:transparent}",
            ),
            "40px",
        )
        self.assertIn("OUTSIDE_SCOPE", out["diff"]["problems"])
        self.assertEqual(out["selected"], 1)

    def test_positioned_descendants_no_exemption(self):
        out = self.edit(self.start(SIMPLE, FLOW + "#where{position:relative;top:5px}"), "40px")
        self.assertIn("OUTSIDE_SCOPE", out["diff"]["problems"])

    def test_position_tokens(self):
        self.assertEqual(_offset("0%", 120, ""), 0)
        self.assertEqual(_offset("100%", 120, ""), 120)
        self.assertEqual(_offset("calc(100% - 8px)", 120, ""), 112)
        self.assertRaises(Reject, _offset, "unknown", 120, "")

    def test_real_attachment(self):
        blob = (SKILL / "assets/backgrounds/campus_bus.jpg").read_bytes()
        (self.root / "assets").mkdir()
        (self.root / "assets/photo.jpg").write_bytes(blob)
        job = dict(
            SIMPLE,
            assets={"composite": {"file": "photo.jpg", "sha256": digest(blob)}},
            slots={"photo": {"kind": "image", "asset": "composite"}},
        )
        style = (
            FLOW
            + "#photo{position:absolute;left:40px;top:300px;width:320px;height:420px;object-fit:contain;object-position:left bottom}"
        )
        self.assertTrue(self.start(job, style)["ok"])
        covered = (
            style
            + "#canvas::after{content:'';position:absolute;top:650px;left:40px;width:160px;height:50px;background:black}"
        )
        self.assertEqual(
            self.start(dict(job, revision=2), covered)["issue"]["code"], "ATTACHMENT_OBSCURED"
        )
        offset = style + "#photo{object-position:50% 140%}"
        self.assertEqual(
            self.start(dict(job, revision=3), offset)["issue"]["code"], "ATTACHMENT_CROPPED"
        )
