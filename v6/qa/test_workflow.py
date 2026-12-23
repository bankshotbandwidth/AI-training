"""Real Chromium flow checks, with local receipts that never call a provider."""

import copy
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from scripts.changes import local_rules
from scripts.common import Reject, digest
from scripts.poster import dispatch
from scripts.storage import Ledger
from scripts.surface import inventory

SIMPLE = {
    "id": "studio",
    "revision": 1,
    "mode": "demo",
    "canvas": {"width": 640, "height": 800, "scale": 1},
    "preserve_order": True,
    "facts": [
        {"id": "head", "text": "交流日"},
        {"id": "when", "text": "周六 14:00", "group": "event"},
        {"id": "where", "text": "二楼多功能厅", "group": "event"},
    ],
    "slots": {},
    "assets": {},
}
STYLE = """#canvas{background:#fff;padding:54px;color:#142131;font:32px/1.6 sans-serif}
#head{font-size:60px;font-weight:bold} #event{position:absolute;top:390px;left:55px;width:480px}
#where{margin-top:13px;color:#969696}"""


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.put(SIMPLE)

    def put(self, data):
        (self.root / "job.json").write_text(json.dumps(data, ensure_ascii=False))

    def runop(self, name, **payload):
        return dispatch(self.root, name, payload)

    def start(self):
        out = self.runop("start", css=STYLE)
        self.assertTrue(out["ok"], out)
        return out

    def see(self):
        res = self.runop("review", task="通知时间与会场")
        return self.runop(
            "observe", attempt=res["attempt"], proof=res["proof"], observation="离线测试回执"
        )

    def edit(self, **style):
        return self.runop(
            "revise", changes=[dict(id="where", style=style)], reason="保留标题并核对末行"
        )

    def test_candidate_is_not_a_delivery(self):
        first = self.start()
        self.see()
        item = self.edit(color="#1a3242")
        self.assertEqual(item["phase"], "verify", item)
        self.assertGreater(item["diff"]["pixels"]["changed"], 0)
        self.assertEqual(item["diff"]["pixels"]["outside"], 0)
        self.assertEqual(item["selected"], 1)
        with self.assertRaises(Reject):
            self.runop("adopt")
        self.see()
        final = self.runop("adopt")
        self.assertEqual(final["selected"], 2)
        self.assertEqual(
            first["selected_sha256"], digest(Path(first["files"]["poster_final.png"]).read_bytes())
        )
        for command in ["revise", "review", "adopt", "start"]:
            with self.assertRaises(Reject):
                self.runop(command)

    def test_visual_reject_rolls_back(self):
        first = self.start()
        self.see()
        self.edit(color="#1a3242")
        self.see()
        self.assertEqual(first["selected_sha256"], self.runop("rollback")["selected_sha256"])
        self.assertEqual(self.runop("status")["phase"], "fallback")

    def test_moved_unrelated_field(self):
        self.start()
        self.see()
        out = self.runop(
            "revise", changes=[dict(id="when", style={"font-size": "46px"})], reason="字号"
        )
        self.assertIn("OUTSIDE_SCOPE", out["diff"]["problems"])
        self.assertEqual(out["selected"], 1)
        self.assertTrue(out["closed"])

    def test_covered_field(self):
        first = self.start()
        self.see()
        out = self.edit(color="#ffffff")
        self.assertEqual(out["selected_sha256"], first["selected_sha256"])
        self.assertEqual(out["phase"], "fallback")

    def test_new_warning(self):
        self.start()
        self.see()
        out = self.runop(
            "revise", changes=[dict(id="head", style={"color": "#bbb"})], reason="次级信息"
        )
        self.assertEqual(out["selected"], 1)
        self.assertIn("NEW_WARNINGS", out["diff"]["problems"])

    def test_invalid_edit_consumes_budget(self):
        self.start()
        self.see()
        x = self.runop("revise", css=STYLE, reason="整张覆盖")
        self.assertEqual(x["count"], 2)
        self.assertEqual(x["phase"], "fallback")
        with self.assertRaises(Reject):
            self.edit(color="black")

    def test_duplicate_review_and_wrong_receipt(self):
        self.start()
        r = self.runop("review")
        with self.assertRaises(Reject):
            self.runop("review")
        with self.assertRaises(Reject):
            self.runop("observe", attempt=1, proof="wrong", observation="invalid")
        self.assertFalse(bool(self.edit(color="black")["ok"]))
        self.assertIsNotNone(r["proof"])
        self.assertEqual(self.runop("status")["count"], 2)

    def test_preserve_on_timeout(self):
        self.start()
        self.see()
        with patch("scripts.storage.child", side_effect=Reject("JOB_TIMEOUT")):
            out = self.edit(color="blue")
        self.assertEqual((out["selected"], out["closed"]), (1, True))

    def test_old_repair_once(self):
        out = self.runop("start", css=STYLE + "#where{display:none}")
        self.assertEqual(out["phase"], "repair")
        repaired = self.runop("revise", css=STYLE)
        self.assertEqual(repaired["phase"], "repaired")
        self.see()
        with self.assertRaises(Reject):
            self.edit(color="black")
        self.assertEqual(self.runop("keep")["selected"], 2)

    def test_neither_passes(self):
        self.runop("start", css=STYLE + "#when{display:none}")
        self.assertEqual(self.runop("revise", css=STYLE + "#where{display:none}")["phase"], "no_export")
        self.assertIsNone(self.runop("status")["selected"])

    def test_mutable_input(self):
        self.start()
        self.put(dict(SIMPLE, mode="release"))
        with self.assertRaises(Reject):
            self.runop("status")

    def test_changed_current(self):
        f = Path(self.start()["files"]["poster_preview.jpg"])
        f.write_bytes(b"corrupt")
        with self.assertRaises(Reject):
            self.runop("keep")

    def test_simultaneous_revisions(self):
        self.start()
        self.see()

        def submit(name):
            try:
                return self.edit(color=name)["selected"]
            except Reject:
                return "denied"

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(
                sorted(str(x) for x in pool.map(submit, ["green", "blue"])), ["1", "denied"]
            )
        self.assertEqual(self.runop("status")["count"], 2)

    def test_interruption(self):
        self.start()
        self.see()
        with (
            patch("scripts.storage.child", side_effect=KeyboardInterrupt()),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.edit(color="green")
        status = self.runop("keep")
        self.assertTrue(status["closed"])
        self.assertEqual((status["count"], status["selected"]), (2, 1))

    def test_qr_redemption(self):
        copyjob = copy.deepcopy(SIMPLE)
        copyjob["assets"] = {"code": {"payload": "DEMO / QA"}}
        copyjob["slots"] = {
            "receipt": {"asset": "code", "kind": "qr", "group": "event", "caption": "where"}
        }
        self.put(copyjob)
        out = self.runop("start", css=STYLE + "#receipt{width:155px;height:155px;margin-top:10px}")
        self.assertTrue(out["ok"], out)
        self.see()
        changed = self.edit(color="#182537")
        self.assertEqual(changed["phase"], "verify")
        self.assertEqual(changed["diff"]["pixels"]["protected"], 0)
        self.assertEqual([x["decoded"] for x in Ledger(self.root).report(2)["qr"]], [1, 1])

    def test_gallery_restriction(self):
        with self.assertRaises(ValueError):
            self.runop(
                "start",
                css=STYLE,
                art="absent",
                binding=dict(query={"scene": "01"}, id="absent", placement={}),
            )

    def test_consistent_ids(self):
        self.assertEqual(inventory(SIMPLE).count("data-fact"), 3)
        for data in [
            {"id": "canvas", "style": {"color": "red"}},
            {"id": "where", "style": {"opacity": "0"}},
            {"id": "head", "style": {"color": "red;display:none"}},
            {"id": "head", "style": {"background-color": "url(somewhere)"}},
            {"id": "where", "style": {"font-size": "calc(var(--x))"}},
        ]:
            with self.assertRaises(Reject):
                local_rules(SIMPLE, [data])

    def test_untrusted_markup_rejected(self):
        out = self.runop("start", css=STYLE, body="<script>void 0</script>" + inventory(SIMPLE))
        self.assertEqual(out["issue"]["code"], "TAG_NOT_ALLOWED")

    def test_tall_bordered_and_shifted_canvas(self):
        for idx, n in enumerate([0, 7, 21]):
            self.put(dict(SIMPLE, revision=idx + 1, canvas={"width": 640, "height": 1300, "scale": 1}))
            r = self.runop("start", css=STYLE + "#canvas{border-top:" + str(n) + "px solid navy}")
            self.assertTrue(r["ok"], r)
        self.put(dict(SIMPLE, revision=4))
        r = self.runop("start", css=STYLE + "#canvas{top:26px}")
        self.assertEqual(r["issue"]["code"], "CANVAS_GEOMETRY")

    def test_gradient_cannot_impersonate_bitmap(self):
        for n, gradient in enumerate(
            (
                "linear-gradient(90deg,transparent,rgba(0,0,0,.42))",
                "linear-gradient(red,blue)",
                "url('')",
            )
        ):
            self.put(dict(SIMPLE, revision=n + 1))
            query = dict(context="活动")
            uid = self.runop("search", **query)["candidates"][0]["id"]
            spec = dict(
                id=uid,
                query=query,
                placement=dict(slot=[0, 230, 600, 125], position=[0.5, 0.5], fit="cover", lines=[]),
            )
            posted = self.runop(
                "start",
                art=uid,
                binding=spec,
                css=STYLE + "#artwork{background-image:" + gradient + "}",
            )
            if n == 0:
                self.assertTrue(posted["ok"], posted)
                self.assertEqual(Ledger(self.root).report(1)["gradient_slots"], ["artwork"])
            else:
                self.assertFalse(posted["ok"])
                self.assertEqual(
                    posted["issue"]["code"], ("ASSET_NOT_PAINTED" if n == 1 else "UNREGISTERED_URL")
                )
