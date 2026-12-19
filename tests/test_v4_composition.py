"""Free canvas composition checks, local Chromium and no model credentials."""
from pathlib import Path
import tempfile
import unittest
from PIL import Image
import run_deepseek_1017 as host
from canvas_tools import composition_options
from canvas_facts import check_facts
from render_and_inspect import browser_batch, DOM_INSPECTOR_JS


class Composition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = browser_batch()
        cls.addClassCleanup(ctx.__exit__,None,None,None)
        cls.page = ctx.__enter__().new_page(viewport=dict(width=1080,height=1440))

    def load(self, body):
        self.page.set_content('<main class="poster-canvas" style="width:1080px;height:1440px;position:relative;font-size:32px">'+body+'</main>')
        return self.page.evaluate(DOM_INSPECTOR_JS)

    def test_actual_paint(self):
        palette = '<style>.poster-canvas[data-tone="t1"]{--ink:#201918;--accent:#843D27;--bg:#FFF8EE}</style>'
        for tone,style,bad in [('t1','color:#00A564',True), ('t1','background:#0055ff',True),
                               ('t1','border:2px solid #FC00D1',True), ('t1','color:var(--accent)',False),
                               ('t1','color:#333',False), ('','color:#00A564',False)]:
            self.page.set_content(palette+f'<div class="poster-canvas" data-tone="{tone}" '
                f'style="width:1080px;height:1440px"><h1 style="{style}">春季讲堂</h1></div>')
            r=self.page.evaluate(DOM_INSPECTOR_JS)
            self.assertEqual(r['paint']['verified'],bool(tone))
            self.assertEqual("TONE_OVERRIDE" in {i["type"] for i in r["issues"]},bad)

    def test_space_between_subjects(self):
        body = "<p>春季</p>"*7+'<div style="position:absolute;bottom:90px">入场说明</div>'
        r=self.load(body)
        self.assertIn('ISOLATED_FOOTER',{w['type'] for w in r['designWarnings']})
        self.assertTrue(r['pass'])
        r=self.load(body+'<svg width="600" height="800"></svg>')
        self.assertNotIn('ISOLATED_FOOTER',{w['type'] for w in r['designWarnings']})

    def test_subject_across_collections(self):
        from canvas_tools import hero_candidates
        args=('01_external_recruitment','16:9')
        with_topic=hero_candidates(*args,subject='建筑')
        self.assertTrue(all('建筑' in r['style'] for r in with_topic))
        self.assertEqual(len(with_topic),3)
        self.assertEqual(hero_candidates(*args),hero_candidates(*args,subject='未命中的主题'))
        self.assertEqual(hero_candidates(*args,chosen='sc01_05',subject='建筑')[0]['id'],'sc01_05')

    def test_overflow_budget(self):
        for delta in (12, 175):
            report = self.load(f'<svg style="display:block" width="30" height="{1440+delta}"></svg>')
            issue = next(i for i in report["issues"] if i["type"] == "CANVAS_VERTICAL_OVERFLOW")
            self.assertEqual(issue["overflowPx"], delta)
            self.assertIn(f"{delta}px", issue["repair"])
            self.assertFalse(report["pass"])

    def test_title(self):
        phrase = "从2到10的旅程"
        for title, passed in [('<h1>从2到<span style="display:block">10的旅程</span></h1>',True),
                              ('<h1>从2到1<span style="display:block">0的旅程</span></h1>',False),
                              ('<h1>从2到<span hidden>10的旅程</span></h1>',False),
                              ('<h1>从2到</h1><h2>10的旅程</h2>',False)]:
            self.load(title)
            self.assertEqual(not check_facts(self.page,dict(required_text=[phrase]),[])[1],passed)

    def test_actual_photo_occlusion(self):
        import io
        for mode, fill, above, expected in [("RGB","red",1,True),("RGB","red",-1,False),
                                             ("RGBA",(0,0,0,0),1,False)]:
            buf=io.BytesIO()
            Image.new(mode,(120,100),fill).save(buf,format='PNG')
            src=host.encoded(buf.getvalue(),'image/png')
            report=self.load('<h1 style="position:relative;margin:0;font-size:104px">科技创新工作坊</h1>'
                             f'<img src="{src}" style="position:absolute;top:0;left:0;object-fit:cover;'
                             f'z-index:{above};width:470px;height:200px">')
            self.assertEqual("TITLE_BEHIND_PHOTO" in {r["type"] for r in report["issues"]},expected)
            self.assertEqual(report["composition"]["titlePx"],104)

    def test_visual_hints_nonblocking(self):
        for size,expected in [(44,True),(116,False)]:
            r=self.load(f'<div>季度服务看板</div><h1 style="font-size:{size}px">季度服务看板</h1>'
                        '<div>一级</div><div>二级</div><div>三级</div>')
            self.assertTrue(r["pass"])
            codes={w["type"] for w in r["designWarnings"]}
            self.assertIn("REPEATED_SHORT_COPY",codes)
            self.assertEqual("FLAT_TYPE_SCALE" in codes,expected)
        self.assertNotIn("REPEATED_SHORT_COPY", {w["type"] for w in self.load(
            '<h1>春季说明大会</h1><div data-allow-dup="true">春季说明大会</div>')["designWarnings"]})

    def test_heading_orphan(self):
        for heading,orphan in [("城市手工<br>展",True),("城市<br>手工展",False)]:
            report=self.load('<div class="title" style="font-size:100px">'+heading+'</div>')
            self.assertEqual(report["composition"]["titleRows"],2)
            self.assertEqual("TITLE_ORPHAN" in {r["type"] for r in report["designWarnings"]},orphan)

    def test_tool_menu(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=host.Session(Path(tmp)/"case", host.options(["--case","C01","--auto-confirm"]),host.cases()[0])
            s.candidate=None
            def names():
                return {t["function"]["name"] for t in s.tool_menu()}
            self.assertEqual(names(),{"prepare_picker","clarify"})
            s.canvas("prepare",["picker"])
            self.assertEqual(names(),{"confirm_design","clarify"})
            s.confirmed=True
            self.assertIn("prepare_assets",names())
            self.assertIn("submit_draft",names())
            s.canvas("prepare",["assets","--mood","05","--scenario","03_event_agenda"])
            self.assertTrue(s.tones)
            s.canvas("mood-palette",["05"])
            self.assertTrue(s.tones)
            s.canvas("mood-palette",["06"])
            self.assertFalse(s.tones)

    def test_direction_tracks_geometry(self):
        base=dict(id="t1",path="x.jpg",ratio=2,detail_xy=[.8,.5],quiet="left",busy=False)
        def option(ratio):
            return composition_options([dict(base,ratio=ratio)],[{"path":"x.jpg"}],"1:1")[0]
        self.assertEqual(option(2)["cover_pct"],50)
        self.assertNotEqual(option(2)["idea"],option(.5)["idea"])
        self.assertEqual(option(1)["cover_pct"],100)

    def test_budget_and_terminal_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=host.Session(Path(tmp)/"case", host.options(["--case","C01","--auto-confirm"]),host.cases()[0])
            s.candidate = ("valid",)
            s.looks=1
            s.checked=True
            s.renders=2
            self.assertFalse(s.final_review())
            s.renders=3
            self.assertTrue(s.final_review())
            self.assertEqual({t["function"]["name"] for t in host.FINAL_TOOLS},{"deliver","report_blocker"})
            with self.assertRaisesRegex(host.Stop,"VISUAL_REJECTED"):
                s.invoke("report_blocker",{"reason":"遮挡"})
            self.assertFalse(s.stats["delivered"])
            s.pending=[]
            s.previews=0
            for i in range(4):
                name=f"img{i}.png"
                Image.new("RGB",(640,480),"red").save(s.work/name)
                s.tones[str(i)]=dict(id=str(i),path=name)
            d={}
            s.preview_art(d)
            s.preview_art(d)
            self.assertEqual((s.previews,len(s.pending)),(2,2))
            self.assertEqual(d["preview_ids"],["0","1"])


if __name__=="__main__":
    unittest.main(verbosity=2)
