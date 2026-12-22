"""Offline tests for the Poster DeerFlow + DeepSeek-1017 harness.
Only test_real_lead_graph_offline requires the optional pinned DeerFlow environment."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests/eval"))
import run_1017 as base
import run_deerflow as df
import run_deerflow_suite as suite


class PosterDeerFlowTests(unittest.TestCase):
    def test_all_eval_v2_cases_prepare_offline(self):
        cases = suite.all_cases()
        self.assertEqual(len(cases), 25)
        for c in cases:
            cid = c["case_id"]
            with self.subTest(case_id=cid), tempfile.TemporaryDirectory() as tmp:
                opts = base.parse_args(["--case", cid])
                turns, files, meta = base.prepare(opts, Path(tmp))
                self.assertEqual(meta["case_id"], cid)
                self.assertEqual(len(turns), len(c["turns"]))
                self.assertEqual(len(files), len(c.get("fixtures", [])))
                for fname in c.get("fixtures", []):
                    self.assertTrue((Path(tmp) / "inputs" / fname).is_file())
                    self.assertTrue((Path(tmp) / "fixtures" / fname).is_file())

    def test_suite_case_selection(self):
        self.assertEqual(len(suite.select_cases(["all"])), 25)
        self.assertEqual(len(suite.select_cases(["smoke"])), 3)
        self.assertEqual(suite.select_cases(["C01"]), ["C01_std_ext_recruit"])
        self.assertGreater(len(suite.select_cases(["dev"])), 0)
        self.assertGreater(len(suite.select_cases(["holdout"])), 0)

    def test_paths_stay_within_local_tools_policy(self):
        path = df.relative_arg
        self.assertEqual(path("/mnt/user-data/uploads/photo.jpg"), "inputs/photo.jpg")
        self.assertEqual(path("/mnt/user-data/outputs/poster_final.png"), "poster_final.png")
        self.assertEqual(path("/mnt/skills/public/byd-poster-maker-v5/SKILL.md"), "SKILL.md")
        with tempfile.TemporaryDirectory() as tmp:
            tools = base.LocalTools(ROOT, Path(tmp))
            for name in (
                "/mnt/user-data/uploads/a.json",
                "/mnt/user-data/workspace/../a.json",
                "/mnt/skills/public/byd-poster-maker-v5/SKILL.md",
                "/mnt/skills/other/a.md",
                "fixtures/lecturer_square_office.jpg",
            ):
                with self.assertRaises(ValueError):
                    tools.path(path(name), write=True)

    def test_local_poster_cli_search_and_spec_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            tools = base.LocalTools(ROOT, work)
            res = tools.invoke("poster", {"args": ["search-heroes", "--scene", "01", "--aspect", "9:16", "--top-k", "3"]}, 30)
            self.assertTrue(res["ok"])
            self.assertGreaterEqual(res["count"], 1)

            # Reject external image URL in backdrop, but allow URL in qr_source
            bad_spec = work / "bad.json"
            bad_spec.write_text(json.dumps({"backdrop": {"custom_image": "https://evil.example/a.png"}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                tools.invoke("poster", {"args": ["build", "bad.json", "out.png"]}, 30)

            good_qr_spec = work / "good_qr.json"
            good_qr_spec.write_text(json.dumps({"third_eye": {"footer": {"qr_source": "https://example.com/ok"}}}), encoding="utf-8")
            # validate_spec should accept http(s) in qr_source without raising
            from local_poster_tools import validate_spec
            validate_spec(good_qr_spec)

    def test_budget_counts_failed_visual_requests_and_final_answer(self):
        client = Mock(calls=[], visual_calls=0, bailian=True)
        client.chat.side_effect = [base.Stop("HTTP_429"), {"content": "done"}]
        session = df.Session(client, None, base.parse_args(["--max-rounds", "2"]), {})
        with self.assertRaisesRegex(base.Stop, "HTTP_429"):
            session.chat([], visual=True)
        self.assertEqual(session.chat([{"role": "user"}])["content"], "done")
        with self.assertRaisesRegex(base.Stop, "ROUND_LIMIT"):
            session.chat([])
        self.assertEqual(client.chat.call_count, 2)
        self.assertEqual(session.report["attempts"], 2)

    @unittest.skipUnless(importlib.util.find_spec("deerflow"), "optional DeerFlow environment")
    def test_real_lead_graph_offline(self):
        for flag in ("--fixture", "--summary-fixture"):
            subprocess.run([sys.executable, __file__, flag], cwd=ROOT, check=True, timeout=90)


def offline_graph():
    client = base.Client(base.PUBLIC, "fixture-only", time.monotonic() + 80, "enabled")
    client.model = base.TARGET
    client.calls.append({"probe": True})
    calls = [
        ("read_file", dict(path="/mnt/skills/public/byd-poster-maker-v5/SKILL.md")),
        ("ask_clarification", dict(question="请补充岗位名称与投递方式", clarification_type="missing_info")),
        ("poster", dict(args=["search-heroes", "--scene", "01", "--aspect", "9:16", "--top-k", "3"])),
        ("write_file", dict(path="/mnt/user-data/workspace/spec.json", content='{"canvas":{"aspect":"9:16"}}')),
    ]

    def fake_chat(messages, *, tools):
        assert sorted(t["function"]["name"] for t in tools) == df.ALLOWED
        assert df.SKILL_NAME in str(messages[0])
        i = len(client.calls)
        if i == 2:
            assert any("byd-poster-maker-v5" in str(m) for m in messages if m["role"] == "tool")
            assert any("剩余请求 24" in str(m) for m in messages if m["role"] == "tool")
            assert any(m.get("reasoning_content") == "fixture-private" for m in messages)
        client.calls.append({})
        if i > len(calls):
            return dict(content="完成")
        name, args = calls[i - 1]
        return dict(content="", reasoning_content="fixture-private", tool_calls=[
            dict(id=f"call_{i}", type="function", function=dict(name=name, arguments=json.dumps(args)))])

    client.chat = fake_chat
    report = {"tools": []}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        work.mkdir()
        case_meta = base.resolve_case("C13")
        status = df.run_agent(
            client, base.LocalTools(ROOT, work),
            ["帮我做一张招聘海报", "招电池热管理专家，深圳坪山"], [],
            base.parse_args(["--case", "C13"]), report, case_meta=case_meta,
        )
        assert status == "INTERACTION_REVIEW"
        assert report["skill_listed"] and report["tools"][0]["scope"] == "skill"
        assert [e["name"] for e in report["tools"]] == [n for n, _ in calls]
        assert all(e["ok"] for e in report["tools"])
        assert report["attempts"] == 5 and len(report["timings"]) == 2
        assert (work / "spec.json").read_text(encoding="utf-8") == '{"canvas":{"aspect":"9:16"}}'
        assert "fixture-private" not in json.dumps(report)
        for file in work.parent.rglob("*"):
            if file.is_file():
                assert b"fixture-private" not in file.read_bytes()


def offline_summary():
    client = base.Client(base.PUBLIC, "fixture-only", time.monotonic() + 80, "enabled")
    client.model = base.TARGET
    client.calls.append({"probe": True})
    normal = 0

    def fake_chat(messages, *, tools):
        nonlocal normal
        client.calls.append({})
        if not tools:
            return dict(content="offline summary marker")
        normal += 1
        if normal == 7:
            assert "offline summary marker" in str(messages)
            return dict(content="完成")
        return dict(content="", tool_calls=[dict(
            id=f"step{normal}", type="function",
            function=dict(name="poster", arguments=json.dumps({"args": ["search-heroes", "--scene", f"0{min(normal, 8)}", "--top-k", "2"]}))
        )])

    client.chat = fake_chat
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        work.mkdir()
        report = {"tools": []}
        case_meta = base.resolve_case("C13")
        options = base.parse_args(["--case", "C13", "--summary-tokens", "500"])
        df.run_agent(client, base.LocalTools(ROOT, work), ["test"], [], options, report, case_meta=case_meta)
        n = sum(bool(c.get("summary")) for c in client.calls)
        assert n > 0 and normal == 7 and report["attempts"] == n + normal


if __name__ == "__main__":
    if sys.argv[1:] == ["--summary-fixture"]:
        offline_summary()
    elif sys.argv[1:] == ["--fixture"]:
        offline_graph()
    else:
        unittest.main()
