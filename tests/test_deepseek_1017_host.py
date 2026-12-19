"""Local contract tests. Synthetic API replies, real CLI assets, Chrome and files."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run_deepseek_1017 as h


def call(name, /, **args):
    return {"id": "test", "type": "function", "function": {"name": name, "arguments": h.dump(args)}}


def canvas(cmd, *args):
    return call("canvas", command=cmd, args=h.dump(args))


class Replay:
    """Never contact any model. Replies exercise only the host, never evaluate design."""
    def __init__(self, steps):
        self.steps = iter(steps)
        self.saw_image = False
        self.review_notes = []

    def chat(self, messages, tools, timeout):
        if isinstance(messages[-1]["content"], list):
            self.saw_image = True
            self.review_notes.append(messages[-1]["content"][0]["text"])
        return {"role": "assistant", "tool_calls": next(self.steps)}, {"prompt_tokens": 10}


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)/"run"
        self.opts = h.options(["--case", "C01", "--auto-confirm"])

    def test_batch_timing_separates_failed_replayed_and_revised_tasks(self):
        task = dict(case_id="task", source="api", rounds=[{}], active_ms=5000, wall_ms=9000,
                    await_user_ms=4000, status="DELIVERED", delivered=True,
                    events=[dict(action="model", active_ms=3000),dict(action="render_and_inspect", active_ms=1500)])
        failed = dict(task, status="TURN_LIMIT", delivered=False)
        report = h.timing_report([task,failed,dict(task, source="offline_replay"),dict(task,rounds=[{},{}])])
        self.assertEqual(report["delivered_single_request"]["count"],1)
        self.assertEqual(report["delivered_single_request"]["median_ms"],5000)
        self.assertEqual(report["tasks"][0]["model_ms"],3000)
        self.assertEqual(report["tasks"][0]["render_and_inspect_ms"],1500)
        self.assertIsNone(report["tasks"][1]["task_to_delivery_ms"])
        self.assertIsNone(h.timing_report([failed])["delivered_single_request"]["median_ms"])

    def test_catalog(self):
        self.assertEqual(len(h.cases()), 25)
        self.assertEqual(len(h.SPECS), len(h.TOOLS))
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "dummy"}):
            client = h.DeepSeek(h.options(["--probe", "--public"]))
            client.request = lambda path: {"data": [{"id": "deepseek-flash"}, {"id": "deepseek-v4-pro"}]}
            with self.assertRaisesRegex(h.Stop, "NO_1017"):
                client.probe()
            self.assertFalse(client.verified)
            with self.assertRaisesRegex(h.Stop, "PREFLIGHT"):
                client.chat([], [], 1)

    def test_aliyun_default_sdk_and_version_lock(self):
        import httpx
        from openai import OpenAI
        base = "https" + "://llm-example.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        sent = []
        obj = {"id": "test", "object": "chat.completion", "created": 1,
               "model": h.ALIYUN_MODEL, "choices": [{"index": 0, "finish_reason": "stop",
               "message": {"role": "assistant", "content": "OK"}}]}

        def respond(request, **kwargs):
            self.assertEqual(str(request.url), base + "/chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer dummy")
            sent.append(json.loads(request.content))
            return httpx.Response(200, json=obj, request=request)

        with patch.dict(
                os.environ, {"POSTER_ALIYUN_API_KEY": "dummy", "POSTER_ALIYUN_BASE_URL": base,
                             "DEEPSEEK_API_KEY": "unrelated"}), patch.object(httpx.Client, "send", side_effect=respond):
            client = h.DeepSeek(self.opts)
            self.addCleanup(client.sdk.close)
            self.assertIsInstance(client.sdk, OpenAI)
            client.probe()
            self.assertEqual(client.provider, "aliyun")
            self.assertEqual(len(sent), 1)
            self.assertEqual(sent[0]["model"], "deepseek-v4.1-flash-1017")
            self.assertFalse(sent[0]["enable_thinking"])
            self.assertNotIn("thinking", sent[0])
            image = {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}}
            client.chat([{"role": "user", "content": [image]}], h.TOOLS, 1)
            self.assertEqual(sent[-1]["tools"], h.TOOLS)
            self.assertEqual(sent[-1]["messages"][0]["content"][0], image)
            for model in ["deepseek-flash", "deepseek-v4.1-flash-1214", None]:
                obj["model"] = model
                with self.assertRaisesRegex(h.Stop, "VERSION_MISMATCH"):
                    client.chat([], [], 1)
            self.assertTrue(all(p["model"] == h.ALIYUN_MODEL for p in sent))

    def test_clean_clone_first_run_only_endpoint_is_saved(self):
        base = "https" + "://llm-example.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        config = self.work / "aliyun.local.json"
        with patch.object(h, "ALIYUN_CONFIG", config), patch.dict(
                os.environ, {"POSTER_ALIYUN_BASE_URL": "", "POSTER_ALIYUN_API_KEY": "dummy"}), \
                patch("sys.stdin.isatty", return_value=True), patch("getpass.getpass", return_value=base+"/") as ask:
            self.assertEqual(h.aliyun_base(), base)
            self.assertEqual(h.aliyun_base(), base)
            self.assertEqual(ask.call_count, 1)
            self.assertEqual(json.loads(config.read_text(encoding="utf-8")), {"base_url": base})
            config.unlink()
            ask.return_value = "invalid"
            with self.assertRaisesRegex(h.Stop, "INVALID_ALIYUN_BASE"):
                h.aliyun_base()
            self.assertFalse(config.exists())

    def test_aliyun_no_credential_or_provider_fallback(self):
        base = "https" + "://llm-example.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        with patch.dict(os.environ, {"POSTER_ALIYUN_API_KEY": "", "DEEPSEEK_API_KEY": "dummy",
                                     "POSTER_ALIYUN_BASE_URL": base}), patch("sys.stdin.isatty", return_value=False):
            with self.assertRaisesRegex(h.Stop, "MISSING_POSTER_ALIYUN_API_KEY"):
                h.DeepSeek(self.opts)
            for bad in [base + "?redirect", base.replace("https", "http"), base.replace(".com/", ".com.invalid/")]:
                os.environ["POSTER_ALIYUN_BASE_URL"] = bad
                with self.assertRaisesRegex(h.Stop, "INVALID_ALIYUN_BASE"):
                    h.DeepSeek(self.opts)

    def test_version_checks(self):
        with patch.dict(os.environ, {"POSTER_1017_BASE_URL": "https"+"://test.invalid",
                                     "POSTER_1017_API_KEY": "dummy", "POSTER_1017_MODEL": "private-alias"}):
            client = h.DeepSeek(h.options(["--internal","--probe"]))
        obj = {"model": "private-alias", "model_version": h.SNAPSHOT,
               "choices": [{"message": {"role": "assistant", "content": "OK"}}]}
        client.request = lambda *a: obj
        client.probe()
        self.assertTrue(client.verified)
        for val in ["DeepSeek-V4.1-Flash-1214", "not-"+h.SNAPSHOT, "deepseek-flash", None]:
            obj["model_version"] = val
            with self.assertRaises(h.Stop):
                client.chat([], [], 1)
        obj.pop("model_version")
        obj["model"] = h.SNAPSHOT
        with self.assertRaisesRegex(h.Stop, "VERSION_MISMATCH"):
            client.chat([], [], 1)
        client.response_name = None
        self.assertEqual(client.chat([], [], 1)[0]["content"], "OK")

    def test_1017_first_and_no_switch_on_failure(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "dummy"}):
            client = h.DeepSeek(h.options(["--allow-1214", "--probe"]))
        requests = []

        def request(path, payload=None, timeout=None):
            if path == "/models":
                return {"data": [{"id": "deepseek-flash"}, {"id": h.SNAPSHOT}]}
            requests.append(payload)
            if len(requests) > 1:
                raise h.Stop("HTTP_401")
            return {"model": h.SNAPSHOT, "choices": [{"message": {"role": "assistant", "content": "OK"}}]}

        client.request = request
        client.probe()
        self.assertEqual(client.snapshot, h.SNAPSHOT)
        self.assertEqual(requests[0]["messages"], [{"role": "user", "content": "Reply OK."}])
        with self.assertRaisesRegex(h.Stop, "HTTP_401"):
            client.chat([], [], 1)
        self.assertEqual([r["model"] for r in requests], [h.SNAPSHOT, h.SNAPSHOT])

    def test_authorized_public_fallback(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY":"dummy"}):
            client = h.DeepSeek(h.options(["--allow-1214","--probe"]))
        obj = {"model":"deepseek-flash","choices":[{"message":{"role":"assistant","content":"OK"}}]}
        client.request = lambda path,*a: {"data":[{"id":"deepseek-flash"}]} if path=="/models" else obj
        client.probe()
        self.assertEqual(client.snapshot,h.PUBLIC_RELEASE)
        self.assertIn("not_pinned",client.evidence)
        obj["model"]="deepseek-v4-pro"
        with self.assertRaisesRegex(h.Stop,"VERSION_MISMATCH"):
            client.chat([],[],1)

    def test_chart_session_and_structured_arguments(self):
        ids = [case["case_id"] for case in h.skill_trials()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("D04_kpi", ids)
        s = h.Session(self.work, self.opts, h.skill_trials()[2])
        data = [{"label": "完成率", "value": "87.30"}, {"label": "验收率", "value": "0.01"}]
        name, args = h.normalize_call("chart", {"type": "kpi", "items": data})
        a = s.invoke(name, args)
        b = s.canvas("chart", ["--type", "kpi", "--data", h.dump({"items": data})])
        self.assertEqual(a["source"], b["source"])
        self.assertEqual(a["rendered_count"], 2)
        self.assertNotEqual(a["embed"], b["embed"])
        self.assertNotIn("content", a)
        self.assertNotIn("完成率", h.dump(h.canvas_trace(args)))
        self.assertEqual(h.canvas_trace(args)["data_kind"], "list")
        self.assertEqual(h.normalize_call("canvas", {"command": "font-css", "args": []})[1]["args"], [])
        s.confirmed = True
        s.draft = '<div class="poster-canvas" style="width:1080px;height:1440px">'+a["embed"]+'</div>'
        with self.assertRaises(h.ToolInput):
            h.assemble(s.work, s.draft, "", {})
        with self.assertRaises(h.ToolInput):
            h.assemble(s.work, s.draft + a["embed"], "", s.charts)
        with self.assertRaises(h.ToolInput):
            h.normalize_call("chart", {"type": "kpi", "items": data, "output": "../out"})
        s.freeze("完成率 87.30%、验收率 0.01%")
        s.current = {}
        s.renders = 0
        original = s.draft
        s.draft = original.replace(a["embed"], "<p>87.30% 0.01%</p>")
        self.assertEqual(s.inspect()["error"], "CHART_NOT_EMBEDDED")
        s.draft = original.replace(a["embed"], '<svg><circle stroke-dasharray="0 100"/></svg>')
        with self.assertRaises(h.ToolInput):
            s.inspect()
        s.draft = original.replace(a["embed"], '<section style="display:flex">'+a["embed"]+'</section>')
        palette = s.canvas("mood-palette", ["02_glacier_blue"])
        report = s.inspect()
        self.assertTrue(report["pass"], report)
        doc = (s.work/"draft_v1.html").read_text(encoding="utf-8")
        self.assertIn((s.work/"chart_1.svg").read_text(encoding="utf-8"), doc)
        self.assertIn("@font-face", doc)
        self.assertIn(palette["css_vars"], doc)
        self.assertEqual(report["facts"]["matched"], 3)

    def test_unsupported_count_does_not_force_chart_embed(self):
        s=h.Session(self.work, self.opts, h.cases()[8])
        s.freeze("玩法：拼图、跳绳。")
        rows=[dict(label=k,value="1") for k in ("拼图","跳绳")]
        result=s.canvas("chart", ["--type","donut","--mode","count","--unit","人","--data",h.dump(rows)])
        self.assertEqual(result["error"],"UNSOURCED_CHART_DATA")
        self.assertFalse(s.chart_series or s.charts)

    def test_subset_needs_bar_without_blocking_another_metric(self):
        s = h.Session(self.work, self.opts, h.skill_trials()[3])
        s.freeze("部分渠道占比，展会 35%、门店 20%。另列完工率 80%。")
        rows=[dict(label="展会",value="35"),dict(label="门店",value="20")]
        result=s.canvas("chart", ["--type","kpi","--data",h.dump(rows)])
        self.assertEqual(result["error"],"PARTIAL_SHARE_NEEDS_BAR")
        self.assertFalse(s.chart_series)
        self.assertEqual(s.canvas("chart", ["--type","donut","--data",h.dump(rows)])["actual_type"], "bar")
        self.assertEqual(s.canvas("chart", ["--type","kpi","--data",
                         h.dump([dict(label="完工率",value="80")])])["actual_type"],"kpi")

    def test_decimal_equivalence_and_ambiguity(self):
        rows = [{"value": v} for v in ["30.0", "87.3", "-0", "0.1", "9.00", "15"]]
        self.assertEqual(h.restore_percent_precision(rows,["30%", "87.30%", "0%", "0.01%", "9%", "9.0%"]), 2)
        self.assertEqual([r["value"] for r in rows], ["30", "87.30", "-0", "0.1", "9.00", "15"])
        s = h.Session(self.work, self.opts, h.skill_trials()[3])
        s.freeze("来源 30%、20%。")
        args = ["--type","bar","--data",'[{"label":"A","value":30.0},{"label":"B","value":"20.0"}]']
        result = s.canvas("chart",args)
        self.assertEqual(result["precision_restored"],2)
        self.assertEqual([x["value"] for x in result["source"]],["30","20"])
        self.assertEqual(s.canvas("chart",args+["--unit","人"])["precision_restored"],0)

    def test_preparation_and_wrong_units(self):
        s=h.Session(self.work,self.opts,h.skill_trials()[3])
        args=dict(recipe="07",mood="02",scenario="01_external_recruitment",aspect="9:16")
        op=h.normalize_call("prepare_assets",args)
        with self.assertRaises(h.ToolInput):
            s.invoke(*op)
        with self.assertRaises(h.ToolInput):
            h.normalize_call("prepare_assets",dict(args,session="../other"))
        self.assertEqual(len(s.invoke(*h.normalize_call("prepare_picker",{}))["recipes"]),12)
        s.confirmed=True
        assets=s.invoke(*op)
        self.assertEqual(len(assets["heroes"]),3)
        self.assertEqual(assets["canvas"],dict(aspect="9:16",width=1080,height=1920,allow_long=False))
        for prompt,label,value in [("报名费用为0元","报名费用","0"),("线上 30 人、现场 20 人","线上","30")]:
            s.freeze(prompt)
            data=[dict(label=label,value=value)]
            result=s.invoke(*h.normalize_call("chart",dict(type="kpi",items=data)))
            self.assertEqual(result["error"],"CHART_UNIT_MISMATCH")
        self.assertFalse(s.chart_series)
        result=s.invoke(*h.normalize_call("chart",dict(type="donut",mode="count",unit="人",
            items=[dict(label="线上",value="30"),dict(label="现场",value="20")])))
        self.assertEqual(result["actual_type"],"donut")
        self.assertEqual(len(s.chart_series),1)

    def test_structured_and_special_requests(self):
        s=h.Session(self.work,self.opts,h.cases()[0])
        s.confirmed=True
        s.selection=dict(recipe="07",aspect="9:16")
        s.pending=[]
        s.renders=s.looks=0
        menus=lambda: {spec["function"]["name"] for spec in s.tool_menu()}
        self.assertIn("submit_layout",menus())
        self.assertFalse({"submit_draft","revise_draft","deliver"} & menus())
        with self.assertRaisesRegex(h.ToolInput,"submit_layout"):
            s.submit("submit_draft",dict(html="<main>skip</main>"))
        s.confirmation="严格锁版"
        with self.assertRaisesRegex(h.ToolInput,"LOCKED"):
            s.submit("submit_layout",dict(title="活动公告"))
        self.assertEqual(s.renders,0)
        self.assertNotIn("submit_draft",menus())
        s.confirmation="改用自由画布"
        self.assertNotIn("submit_layout",menus())
        self.assertIn("submit_draft",menus())

    def test_no_escape(self):
        s = h.Session(self.work, self.opts, h.cases()[0])
        for cmd, args in [("gen-hero", ["../bad.png"]), ("gen-hero", ["a.png","--aspect","99999x99999"]),
                          ("chart", ["--data", "../x.json"]), ("chart", ["--out", "x.svg"]),
                          ("list-heroes", ["--scenario", "../"]), ("clean-image", ["../x.jpg", "out.png"])]:
            with self.assertRaises(ValueError):
                s.canvas(cmd, h.dump(args))
        for code in ["<script>", '<img src="../a.png">', '<meta http-equiv="refresh">', '<img src="file:/a">']:
            with self.assertRaises(ValueError):
                h.assemble(s.work, '<div class="poster-canvas">'+code, "")
        self.assertIn("error", s.invoke("deliver", {"note": ""}))
        self.assertIn("error", s.invoke("write_draft", {"old": "", "html": "x"}))
        s.round_start -= 481
        with self.assertRaisesRegex(h.Stop, "TIME_BUDGET"):
            s.budget()

    def test_clarify(self):
        s = h.Session(self.work, self.opts, h.cases()[12])
        self.assertEqual(s.execute(Replay([[call("clarify", question="主题？")]])), "NEEDS_USER")
        self.assertTrue(s.stats["clarified"])
        self.assertEqual(s.stats["renders"], 0)
        self.assertFalse(s.stats["delivered"])

    def test_vision_fault(self):
        s = h.Session(self.work, self.opts, h.cases()[22])
        s.current = {}
        s.looks = 0
        s.candidate = ("unused", "unused", {})
        for _ in range(2):
            self.assertTrue(s.image("poster_final.png")["unavailable"])
        with self.assertRaises(ValueError):
            s.image("poster_final.png")

    def test_live_budgets_and_batch_protocol(self):
        self.assertEqual(self.opts.max_turns, 45)
        for n in (15,45,65):
            self.assertEqual(h.options(["--case","C01","--max-turns",str(n)]).max_turns,n)
        names = {t["function"]["name"] for t in h.LIVE_TOOLS}
        self.assertTrue({"submit_draft","revise_draft","read_image","deliver"} <= names)
        for edits in ([], [{"old":"","new":"x"}], [{"old":"x","new":42}], [{"old":"x","new":"y"}]*13):
            with self.assertRaises(h.ToolInput):
                h.normalize_call("revise_draft",{"edits":edits})

    def test_three_unsuccessful_renders_stop_before_next_model_call(self):
        session = h.Session(self.work,self.opts,dict(case_id="limit",turns=["生成报名海报"],fixtures=[]))
        session.confirmed = True
        def fail():
            session.renders += 1
            return {"pass":False, "issues":[{"type":"TEXT_COLLISION"}]}
        with patch.object(session,"inspect",side_effect=fail):
            replay = Replay([[call("submit_draft",html=f"<div>{n}</div>")] for n in range(3)])
            self.assertEqual(session.execute(replay),"RENDER_LIMIT")
        self.assertEqual(session.stats["turns"],3)
        self.assertFalse((self.work/"poster_final.png").exists())

    def test_live_batch_submission(self):
        case = {"case_id":"batch","turns":["做一张读书会海报，12月8日。"],"fixtures":[]}
        session = h.Session(self.work,self.opts,case)
        source = ('<style>*{margin:0}.poster-canvas{width:1080px;height:1440px;background:white;'
                  'color:#152030}h1{font-size:90px}p{font-size:52px}</style>'
                  '<div class="poster-canvas"><h1>读书会</h1><p>12月9日</p></div>')
        replay = Replay([
            [call("prepare_picker")], [call("confirm_design",recommendation="01+02")],
            [call("submit_draft",html=source)],
            [call("revise_draft",edits=[dict(old="12月9日",new="12月8日"),dict(old="missing",new="")])],
            [call("revise_draft",edits=[dict(old="12月9日",new="12月8日"),dict(old="52px",new="54px")]),
             call("deliver",note="premature")],
            [call("deliver",note="reviewed")]])
        self.assertEqual(session.execute(replay),"DELIVERED",session.stats)
        self.assertEqual(len(replay.review_notes),1)
        self.assertEqual(session.stats["renders"],2)
        self.assertEqual(session.stats["turns"],6)
        self.assertIn("12月8日",session.draft)
        self.assertIn("54px",session.draft)
        events=session.stats["events"]
        self.assertEqual([e["status"] for e in events if e["action"]=="deliver"],["error","ok"])
        stages=[e for e in events if e.get("group")]
        self.assertEqual([e["action"] for e in stages],["write_draft","render_and_inspect"]*2+["read_image"])
        self.assertTrue(all(a["end_ms"]<=b["offset_ms"] for a,b in zip(events,events[1:])))
        self.assertEqual(h.timing_report([session.stats])["tasks"][0]["render_and_inspect_ms"],
                         sum(e["active_ms"] for e in stages if e["action"]=="render_and_inspect"))

    def test_real_tools_and_patch(self):
        case = {"case_id": "offline_replay", "turns": ["模拟流程甲", "改为乙"], "fixtures": []}
        s = h.Session(self.work, self.opts, case)
        html = """<style>*{margin:0}.poster-canvas{width:1080px;height:1440px;font-family:var(--font-sans);
        background:url('bg.png') center/cover}h1{font-size:84px;padding:60px}</style>
        <div class="poster-canvas"><h1>模拟流程甲</h1></div>"""
        replay = Replay([
            [canvas("list-recipes"), canvas("mood-palette","--list")],
            [call("confirm_design", recommendation="01+02")],
            [canvas("list-recipes", "--get","01"), canvas("mood-palette","02_glacier_blue"),
             canvas("font-css"), canvas("gen-hero","bg.png","--aspect","3:4","--mood","02_glacier_blue")],
            [call("write_draft", old="", html=html), call("render_and_inspect")],
            [call("read_image", name="poster_final.png")], [call("deliver",note="ok")],
            [call("write_draft",old="流程甲",html="流程乙"),call("render_and_inspect")],
            [call("read_image", name="poster_final.png")], [call("deliver", note="ok")],
        ])
        status = s.execute(replay)
        self.assertEqual(status, "DELIVERED", h.dump(s.stats))
        self.assertTrue(replay.saw_image)
        self.assertTrue(all("立即调用 deliver" in note for note in replay.review_notes))
        self.assertEqual(s.stats["verified_turns"], 0)
        self.assertEqual(s.stats["rounds"][-1]["vision"], "offline_replay")
        self.assertEqual(s.stats["renders"], 2)
        for event in s.stats["events"]:
            self.assertEqual(event["status"], "ok", event)
        self.assertNotIn("模拟流程", (self.work/"telemetry.json").read_text(encoding="utf-8"))
        self.assertEqual(s.stats["rounds"][-1]["pngHeight"], 2880)
        self.assertTrue((self.work/"poster_final_share.jpg").is_file())
        self.assertIn("流程乙", json.loads((self.work/"dom_2.json").read_text(encoding="utf-8"))["renderedText"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
