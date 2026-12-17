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

    def chat(self, messages, tools, timeout):
        if isinstance(messages[-1]["content"], list):
            self.saw_image = True
        return {"role": "assistant", "tool_calls": next(self.steps)}, {"prompt_tokens": 10}


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)/"run"
        self.opts = h.options(["--case", "C01", "--auto-confirm"])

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
