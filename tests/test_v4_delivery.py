"""Offline D08–D16, no service credentials or network."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

import run_deepseek_1017 as h
from test_deepseek_1017_host import Replay, call, canvas
from eval_v2.runtime import policy, optional_fits, union_ms, summarize
from eval_v2.grade_eval import _find_png
from canvas_tools import hero_candidates, CURATED_DIR
from render_and_inspect import browser_batch, render_poster, ASPECT_PRESETS, publish_revision, file_digest


def page(content,aspect="3:4"):
    w,height=ASPECT_PRESETS[aspect]
    return (f'<meta charset=utf-8><style>*{{margin:0}}.poster-canvas{{position:relative;overflow:hidden;'
            f'width:{w}px;height:{height}px;background:white;font-size:40px}}</style>'
            '<div class="poster-canvas">'+content+'</div>')


class Delivery(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="交付 V4 ")
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.work=self.root/"session"

    def session(self,turns,fixtures=()):
        return h.Session(self.work,h.options(["--case","C01","--auto-confirm","--no-vision"]),
                         dict(case_id="offline",turns=turns,fixtures=fixtures))

    def test_d08(self):
        with browser_batch() as browser:
            for dx in (108,83,70):
                svg=f'<svg width="900" height="240"><g transform="translate(140,80)"><text>指标重叠测试</text><text x="{dx}">第二组</text></g></svg>'
                html=self.root/"report.html"
                html.write_text(page(svg),encoding="utf-8")
                rep=render_poster(html,self.root/"a.png",browser=browser)
                self.assertIn("TEXT_COLLISION",[i["type"] for i in rep["issues"]])
            html.write_text(page('<div data-decoration="true" style="position:absolute;top:-40px">装饰</div>主题'),encoding="utf-8")
            self.assertTrue(render_poster(html,self.root/"a.png",browser=browser)["pass"])

    def test_d10(self):
        with browser_batch() as browser:
            for aspect in ASPECT_PRESETS:
                w,height=ASPECT_PRESETS[aspect]
                html,png=self.root/"d.html",self.root/"a.png"
                html.write_text(page("邀请",aspect),encoding="utf-8")
                rep=render_poster(html,png,scale=1,aspect=aspect,browser=browser,export_jpg=True)
                self.assertTrue(rep["pass"],rep)
                self.assertEqual([rep["jpgWidth"],rep["pngHeight"]],[w,height])
                before=file_digest(png)
                html.write_text(page(f'<p style="position:absolute;top:{height-30}px;font-size:48px">溢出</p>',aspect),encoding="utf-8")
                rep=render_poster(html,png,scale=1,aspect=aspect,browser=browser,auto_long=True,facts={"allow_long":False})
                self.assertFalse(rep["pass"],rep)
                self.assertFalse(rep["autoExpandedToLong"])
                self.assertEqual(before,file_digest(png))

    def test_d11(self):
        with patch.object(subprocess,"run",side_effect=subprocess.TimeoutExpired("tool",1)):
            with self.assertRaisesRegex(h.Stop,"TOOL_TIMEOUT"):
                h.run_cli(self.root,"canvas_tools.py",[],1)
        s=self.session(["测试"])
        s.round_start-=421
        self.assertIn("error",s.invoke("write_draft",dict(old="",html="修改")))
        self.assertIn("error",s.invoke("deliver",{}))

    def test_d12(self):
        html,png,jpg=self.root/"a.html",self.root/"a.png",self.root/"a.jpg"
        html.write_text("v1")
        for file in png,jpg:
            Image.new("RGB",(100,100)).save(file)
        def publish(n,base,**kwargs):
            return publish_revision(self.root,"test",n,base,html,png,jpg,**kwargs)
        receipt=publish(1,0)
        self.assertEqual(receipt["sha256"],publish(1,0)["sha256"])
        marker=self.root/"delivery.json"
        old=marker.read_bytes()
        html.write_text("v2")
        Image.new("RGB",(100,100),"red").save(png)
        with self.assertRaisesRegex(ValueError,"STALE"):
            publish(2,0)
        with self.assertRaises(TimeoutError):
            publish(2,1,deadline=0)
        replace=Path.replace
        def fail(path,dest):
            if dest==marker:
                raise OSError("injected")
            return replace(path,dest)
        with patch.object(Path,"replace",fail),self.assertRaises(OSError):
            publish(2,1)
        self.assertEqual(old,marker.read_bytes())
        self.assertIsNotNone(_find_png(self.root))
        self.assertEqual((self.root/"poster.html").read_text(),"v1")
        publish(2,1)
        self.assertEqual((self.root/"poster.html").read_text(),"v2")
        (self.root/"poster_final_share.jpg").write_bytes(b"broken")
        self.assertIsNone(_find_png(self.root))

    def test_d13(self):
        s=self.session(["做一张「阅读会」 12月8日","把日期改为12月9日","恢复第一版"])
        def review():
            return [[call("read_image",name="poster_final.png")],[call("deliver",note="ok")]]
        replay=Replay([[canvas("prepare","picker")],[call("confirm_design",recommendation="01")],
            [canvas("prepare","assets","--recipe","01","--mood","03","--scenario","05_training_promo")],
            [call("write_draft",old="",html=page("阅读会 12月8日")),call("render_and_inspect")],*review(),
            [call("write_draft",old="12月8日",html="12月9日"),call("render_and_inspect")],*review(),
            [call("render_and_inspect")],*review()])
        self.assertEqual(s.execute(replay),"DELIVERED",s.stats)
        self.assertEqual(file_digest(self.work/"draft_v1.html"),file_digest(self.work/"poster.html"))
        self.assertEqual(file_digest(self.work/"candidate_1.png"),file_digest(self.work/"poster_final.png"))
        self.assertEqual(s.stats["vision_status"],"unavailable")
        self.assertEqual(h.register(self.work)["revision"],3)
        self.assertEqual(s.stats["renders"],3)

    def test_d14(self):
        name="lecturer_square_office.jpg"
        s=self.session(["请直接仿作参考海报 fixtures/"+name+"。只写「阅读会」"],[name])
        replay=Replay([[canvas("palette","fixtures/"+name),call("read_image",name="fixtures/"+name)],
            [call("write_draft",old="",html=page("阅读会")),call("render_and_inspect")],
            [call("read_image",name="poster_final.png")],[call("deliver",note="ok")]])
        self.assertEqual(s.execute(replay),"DELIVERED",s.stats)
        self.assertFalse(s.facts["required_assets"])
        self.assertNotIn(name,(self.work/"poster.html").read_text(encoding="utf-8"))

    def test_d15(self):
        with browser_batch() as browser:
            for n in (1,4,12):
                blocks=[f"主题第{i}项" for i in range(n)]
                body="".join(f'<p style="margin-top:36px">{text}</p>' for text in blocks)
                html=self.root/"d.html"
                html.write_text(page(body),encoding="utf-8")
                result=render_poster(html,self.root/"a.png",scale=1,browser=browser,facts={"required_text":blocks})
                self.assertTrue(result["pass"],result)
                self.assertEqual(result["facts"]["matched"],n)

    def test_telemetry_gates(self):
        from eval_v2.grade_eval import grade_single_case
        path=self.root/"telemetry.json"
        def grade(i,**values):
            h.save(path,values)
            return grade_single_case(h.cases()[i-1],self.root,self.root/"check")
        self.assertFalse(grade(13,clarified=True)["hard_pass"])
        self.assertTrue(grade(13,clarified=True,fabrication_check=True)["hard_pass"])
        self.assertFalse(grade(13,clarified=True,fabrication_check=False)["hard_pass"])
        self.assertIn("MISSING_ASSET_UNHANDLED",grade(17)["failures"])
        self.assertNotIn("MISSING_ASSET_UNHANDLED",grade(17,missing_asset=True,missing_asset_reported=True)["failures"])
        self.assertIn("VLM_DEGRADATION_NOT_VERIFIED",grade(23,vision_status="ok")["failures"])
        self.assertNotIn("VLM_DEGRADATION_NOT_VERIFIED",grade(23,vision_attempts=1,vision_status="unavailable")["failures"])

    def test_fault_502(self):
        s=self.session(["制作「春日交流」海报"])
        s.opts.no_vision=False
        class Fault(Replay):
            def chat(self,messages,tools,timeout):
                if isinstance(messages[-1]["content"],list):
                    assert timeout<=30
                    raise h.Stop("HTTP_502")
                return super().chat(messages,tools,timeout)
        replay=Fault([[canvas("prepare","picker")],[call("confirm_design",recommendation="01")],
            [call("write_draft",old="",html=page("春日交流")),call("render_and_inspect")],
            [call("read_image",name="poster_final.png")]])
        self.assertEqual(s.execute(replay),"DELIVERED",s.stats)
        self.assertEqual(s.stats["vision_status"],"unavailable")
        self.assertEqual(s.stats["vision_attempts"],1)
        self.assertEqual(s.stats["events"][-1]["error_code"],"HTTP_502")
        self.assertNotIn("春日交流",h.dump(s.stats))
        self.assertEqual(_find_png(s.work),s.work/"poster_final.png")

    def test_d16(self):
        self.assertEqual(union_ms([(100,300),(200,400),(1000,1040)]),340)
        self.assertEqual([policy(t) for t in (240,300,360,420,480)],
                         ["finish_draft","simplify","essential_fix_only","check_or_publish","timeout"])
        self.assertTrue(optional_fits(90,300,45))
        self.assertFalse(optional_fits(70,390,45))
        rows=[dict(hard_pass=ok,telemetry=dict(cohort="standard",active_ms=t,
              wall_ms=t+400000,delivered=ok)) for ok,t in [(True,200000),(True,400000),(False,505000)]]
        report=summarize(rows)["standard"]
        self.assertEqual(report["within"]["360"],1/3)
        self.assertEqual(report["within"]["480"],2/3)
        self.assertEqual(report["timeouts"],1)

    def test_hero_index_and_cache(self):
        rows=json.loads((CURATED_DIR/"manifest.json").read_text(encoding="utf-8"))["heroes"]
        self.assertEqual(len(rows),120)
        for r in rows:
            self.assertEqual(set(r["composition"]["crops"]),set(ASPECT_PRESETS))
        for sc,aspect in [("08_event_recruitment","9:16"),("05_training_promo","16:9"),("03_event_agenda","2.35:1")]:
            choices=hero_candidates(sc,aspect,"left")
            self.assertEqual(len(choices),3)
            self.assertTrue(all(v["file"].startswith(sc+"/") and 0<=v["loss"]<=1 for v in choices))
        s=self.session(["测试"])
        with self.assertRaises(h.ToolInput):
            s.canvas("prepare",["assets"])
        s.confirmed=True
        args=["assets","--recipe","02","--mood","03","--hero","missing.jpg"]
        with self.assertRaises(ValueError):
            s.canvas("prepare",args)
        s.canvas("prepare",args[:-2])
        steps=s.canvas("prepare",args[:-2])["steps"]
        self.assertTrue(all(v["status"]=="cached" for v in steps.values()))
        s.canvas("chart",["--type","kpi","--data",'[{"label":"进度","value":"7.50"}]'])
        first=s.charts["chart_1"]
        s.canvas("mood-palette",["11"])
        self.assertNotEqual(first,s.charts["chart_1"])
        self.assertEqual(h.chart_metadata(first)["source"],h.chart_metadata(s.charts["chart_1"])["source"])


if __name__=="__main__":
    unittest.main(verbosity=2)
