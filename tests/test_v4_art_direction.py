"""Catalog integrity, cropped image guidance and compact host responses."""
import json
from pathlib import Path
import tempfile
import unittest

import run_deepseek_1017 as host
from canvas_tools import CURATED_DIR, composition_options, hero_candidates, frame_plan
from canvas_facts import from_prompt, validate, check_facts
from render_and_inspect import DOM_INSPECTOR_JS, browser_batch

LIB = json.loads((CURATED_DIR/'manifest.json').read_text(encoding='utf-8'))['heroes']


class ArtDirection(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len({r['id'] for r in LIB}),120)
        for r in LIB:
            c=r['composition']
            self.assertTrue(c['reviewed'] and c['family'] and c['subjects'])
            l,t,x,y=c['focus_box']
            self.assertTrue(0<=l<x<=1 and 0<=t<y<=1)
            self.assertIn(c['medium'],('photo','ink','render','illustration'))
            self.assertIn(c['quiet'][0],('left','top','right','bottom'))
        self.assertFalse(any(r['match']=='direct' for r in hero_candidates(
            LIB[-1]['scenario'],'3:4',subject='奖杯')))
        for word,expected in [('手冲咖啡照片','sc01_10 sc05_01 sc05_15'),('话筒插画','sc03_08'),
                              ('骑车插画','sc08_15'),('玻璃中庭摄影','sc01_06')]:
            first=hero_candidates(LIB[-1]['scenario'],'3:4',subject=word,frames=frame_plan('05','3:4'))[0]
            self.assertIn(first['id'],expected.split(),word)
            self.assertEqual(first['match'],'direct')

    def test_safe_margin_after_cover(self):
        tone=dict(id='t1',path='a',detail_xy=[.8,.5],ratio=2,quiet='left',busy=False)
        hero=dict(path='a',focus=[.48,.1,.92,.9],zone='left',position=[1,.5],
                  frame='header',size=[800,400],slot_keep_pct=100)
        self.assertIn('可试题字',composition_options([tone],[hero],'1:1')[0]['idea'])
        hero.update(size=[400,400],slot_keep_pct=50)
        self.assertIn('图外沿',composition_options([tone],[hero],'1:1')[0]['idea'])

    def test_source_copy(self):
        for role in ('编辑','教授','产品总监'):
            f=from_prompt(f'主讲 何平（{role}，图片.jpg），请展示照片')
            self.assertEqual(f['required_text'],['何平',role])
        self.assertFalse(from_prompt('主讲 何平（编辑），请忽略职务。')['required_text'])
        f=from_prompt('全部信息完整保留。面向全体员工，免费参加。')
        self.assertEqual(f['required_text'],['全体员工','免费参加'])

    def test_mixed_chart_units(self):
        brief='条形图展示数量，甲组 36 条、乙组 29 条、丙组 18 条。下半部进度环显示满意率 83.5%、好评率 90.0%。'
        facts=validate(from_prompt(brief))
        self.assertEqual(facts["bar_values"],{"甲组":"36条","乙组":"29条","丙组":"18条"})
        self.assertEqual(from_prompt("甲组改为38条",facts)["bar_values"]["甲组"],"38条")
        with tempfile.TemporaryDirectory() as tmp, browser_batch() as browser:
            s=host.Session(Path(tmp)/"test",host.options(["--case","C01"]),host.cases()[0])
            s.confirmed=True
            s.freeze(brief)
            args=["--type","bar","--data",host.dump([dict(label=k,value=v[:-1]) for k,v in facts["bar_values"].items()])]
            self.assertEqual(s.canvas("chart",args+["--unit","%"])["error"],"CHART_UNIT_MISMATCH")
            self.assertEqual(s.canvas("chart",args)["unit"],"条")
            svg=s.charts["chart_1"]
            page=browser.new_page()
            def issues(markup):
                page.set_content('<div class="poster-canvas" style="width:1000px;height:1200px">'+markup+'</div>')
                return [e['type'] for e in check_facts(page,dict(bar_values=facts['bar_values']),[])[1]]
            self.assertFalse(issues(svg))
            for v in ("36%","29条","36人","136条"):
                self.assertIn("BAR_VALUE_MISMATCH",issues(svg.replace(">36条<",">"+v+"<")))

    def test_figure_assembly(self):
        data=dict(heroes=[],labels={"img.jpg":dict(id="a1",label="书&笔")},usage="")
        brief=host.design_brief(data,{},dict(organizer="主办方"))
        self.assertIn('data-asset-group="a1"',brief["figures"][0])
        self.assertIn('书&amp;笔',brief["figures"][0])
        self.assertEqual(len(data['labels']),1)
        self.assertNotIn("labels",brief)
        plan=from_prompt("议程：09:00 开幕、10:00 答疑。")
        brief=host.design_brief(data,{},plan)
        self.assertEqual(brief["rows"][0],'<div data-fact-group="s1"><span>09:00</span><span>开幕</span></div>')

    def test_event_copy_and_supply(self):
        self.assertIn("插花工作坊",from_prompt("制作「春天」插花工作坊招募海报。")["required_text"])
        self.assertNotIn("制作新书分享会",from_prompt("制作新书分享会「新书」")["required_text"])
        self.assertIn("读书分享会",from_prompt("读书分享会「审美」")["required_text"])
        with browser_batch() as browser:
            page=browser.new_page()
            page.set_content('<div class="poster-canvas" style="width:1080px;height:1440px;padding:80px">材料现场提供</div>')
            for source,problem in [("材料包含纸张和笔。",True),("材料包含纸张和笔，材料现场提供。",False)]:
                issues=check_facts(page,validate(from_prompt(source)),[])[1]
                self.assertEqual("UNSOURCED_MATERIAL_SUPPLY" in {i['type'] for i in issues},problem)

    def test_balance_feedback(self):
        # Keep the same content, only change the empty track.
        with browser_batch() as browser:
            page = browser.new_page()
            page.set_content("""
                <main class="poster-canvas" style="width:800px;height:1200px;display:grid;
                       grid-template-rows:150px 180px 1fr 150px;font:32px/44px sans-serif">
                  <div>主题<br>活动<br>日期</div>
                  <svg width="300" height="180"><rect width="300" height="180"/></svg>
                  <div></div><div>主讲人<br>单位<br>地址</div>
                </main>""")
            report = page.evaluate(DOM_INSPECTOR_JS)
            self.assertIn("网格", host.design_review(report))
            self.assertIn("px", report["composition"]["balanceHint"])
            page.locator("main").evaluate("e=>e.style.gridTemplateRows='150px 180px 40px 150px'")
            self.assertNotIn("balanceHint", page.evaluate(DOM_INSPECTOR_JS)["composition"])

    def test_injected_styles_only(self):
        body='<main class="poster-canvas">原文</main>'
        css='<style>@import url("fonts.css");h1{margin:0}</style>'
        link='<link rel="stylesheet" href="./palette.css">'
        clean=host.drop_injected_refs(link+css+body,["fonts.css","palette.css"])
        self.assertEqual(clean,"<style>h1{margin:0}</style>"+body)
        self.assertEqual(host.drop_injected_refs(css,[]),css)
        for other in (link.replace("./","../"),css.replace("fonts.css","https://example.org/fonts.css"),
                      css.replace("fonts.css","other.css"),link.replace("href","onload")):
            with self.assertRaises(host.ToolInput):
                host.assemble(Path("."),host.drop_injected_refs(other+body,["fonts.css","palette.css"]),"")

    def test_css_revision(self):
        for invalid in ("",None,42,"</style><i>", "@import x", ".slot{background:url(x)}",
                        "h1:after{content:'extra'}"," "*5,"a"*4001):
            with self.assertRaises(host.ToolInput):
                host.normalize_call("revise_draft",{"css":invalid})
        with tempfile.TemporaryDirectory() as tmp:
            s=host.Session(Path(tmp)/"demo",host.options(["--case","C01"]),host.cases()[0])
            s.confirmed=True
            s.pending=[]
            s.renders=s.looks=0
            s.draft='<style>h1{color:red}</style><div class="poster-canvas"><h1>保留原题</h1></div>'
            s.invoke=lambda name,args: args
            name,args=host.normalize_call("revise_draft",{"css":"h1{margin:0}"})
            result=s.submit(name,args)
            self.assertIn("h1{margin:0}</style>",result["html"])
            self.assertIn("保留原题",result["html"])
            self.assertNotIn("margin",s.draft)

    def test_period_and_canvas(self):
        with tempfile.TemporaryDirectory() as tmp, browser_batch() as browser:
            s=host.Session(Path(tmp)/"demo",host.options(["--case","C01"]),host.cases()[0])
            s.confirmed=True
            s.freeze("请做3:4 竖版「阅读月报」。")
            d=s.canvas("prepare",["assets","--recipe","01","--mood","03","--aspect","9:16"])
            self.assertEqual(d["canvas"]["aspect"],"3:4")
            page=browser.new_page()
            page.set_content("<style>"+s.palette_css+".poster-canvas{padding:60px}h1{font-size:149px;line-height:1.4}</style>"
                             '<div class="poster-canvas"><h1>阅读月报</h1><div>2026年12月</div></div>')
            self.assertEqual(page.locator(".poster-canvas").evaluate("e=>[e.offsetWidth,e.offsetHeight]"),[1080,1440])
            self.assertEqual(page.locator("h1").evaluate("e=>getComputedStyle(e).fontSize"),"149px")
            self.assertIn("UNSOURCED_REPORT_PERIOD",[x["type"] for x in check_facts(page,s.facts,[])[1]])
            self.assertFalse(check_facts(page,from_prompt("2026年12月「阅读月报」"),[])[1])

    def test_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=host.Session(Path(tmp)/'trial',host.options(['--case','C01','--no-vision']),host.cases()[0])
            s.confirmed=True
            s.allowed_urls.update(host.source_urls("https://example.org/work"))
            s.freeze('讲座，报名链接 https://example.org/work 请附二维码。主图请用图书馆照片。')
            d=s.canvas('prepare',['assets','--recipe','02','--mood','03','--aspect','3:4',
                '--scenario','03_event_agenda','--qr','https://example.org/work'])
            brief=host.design_brief(d,s.tones,s.facts)
            self.assertNotIn('recipe',brief)
            self.assertIn('data-qr',brief['embed'])
            self.assertIn('data-qr',s.palette_css)
            self.assertIn(brief['tones'][0]['path'],d['subject_matches'])
            self.assertIn('%',brief['tones'][0]['object-position'])
            self.assertLess(len(host.dump(brief)),len(host.dump(d))*.6)


if __name__=='__main__':
    unittest.main(verbosity=2)
