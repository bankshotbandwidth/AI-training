"""Regression tests for subject selection, palette locks and caption binding."""
import itertools
import json
from pathlib import Path
import tempfile
import unittest
from PIL.ImageColor import getrgb

import run_deepseek_1017 as host
from canvas_facts import bind_assets, check_facts, ASPECT_PRESETS
from canvas_tools import CURATED_DIR, frame_plan, hero_candidates, fit_frame
from color_extractor import (CURATED_MOOD_PALETTES, get_mood_palette, sample_art, paired_colors,
                             resolve_palette, _contrast_ratio)
from render_and_inspect import browser_batch, DOM_INSPECTOR_JS

LIB = json.loads((CURATED_DIR/'manifest.json').read_text(encoding='utf-8'))['heroes']
SCENES = sorted({r['scenario'] for r in LIB})


class Catalog(unittest.TestCase):
    def test_recall(self):
        for zones,tones,goal in (([None],['light'],[24,59]),([None,'top','left','right','bottom'],['light','dark'],[64,109])):
            results=[hero_candidates(*q) for q in itertools.product(SCENES,ASPECT_PRESETS,zones,tones)]
            found=[len({item['id'] for row in results for item in row[:k]}) for k in (1,3)]
            self.assertTrue(all(n>=m for n,m in zip(found,goal)),found)
        for i,q,want in json.loads((host.EVAL/'visual_probes.json').read_text(encoding='utf-8')):
            for frames in (None,frame_plan('07','9:16')):
                rows=hero_candidates(SCENES[i-1],'9:16',subject=q,frames=frames)
                direct=[r['id'][2:] for r in rows if r['match']=='direct']
                if want:
                    self.assertIn(direct[0],want.split(),q)
                else:
                    self.assertFalse(direct,q)

    def test_constraints(self):
        for q,want in [('篮球赛','08_11'),('图书室','01_14 05_09'),('书籍','05_12'),
                       ('真实园区建筑','08_03'),('不要汽车，只用篮球','08_11')]:
            r=hero_candidates(SCENES[2],'3:4',subject=q)[0]
            self.assertEqual(r['match'],'direct')
            self.assertIn(r['id'][2:],want.split())
        self.assertFalse(any('篮球' in r['style'] for r in hero_candidates(SCENES[7],'3:4',subject='不要篮球图')))
        self.assertFalse(any(r['match']=='direct' for r in hero_candidates(SCENES[2],'3:4',subject='篮球场集合的读书会')))
        self.assertEqual(hero_candidates(SCENES[4],'3:4',chosen='sc01_05',subject='篮球')[0]['id'],'sc01_05')
        self.assertEqual(len([r for r in LIB if r['composition']['reviewed']]),120)

    def test_frames(self):
        f=fit_frame(dict(source=[1000,500],reviewed=True,focus_box=[.72,.2,.96,.8]),('split',500,500),True)[1]
        self.assertEqual(f['slot_keep_pct'],50)
        self.assertGreater(f['position'][0],.9)
        self.assertLessEqual(len(frame_plan('07','3:4',5)),2)
        self.assertNotEqual(frame_plan('07','9:16',4),frame_plan('07','9:16',16))

    def test_palette(self):
        minimum=21
        count=0
        for item in LIB:
            samples={d:sample_art(CURATED_DIR/item['file'],d)['palette'] for d in (False,True)}
            for mood in CURATED_MOOD_PALETTES.values():
                sample=samples[mood['dark']]
                self.assertEqual(resolve_palette(mood,sample,'photo')['accent'],sample['accent'])
                pal=resolve_palette(mood,sample)
                self.assertEqual(resolve_palette(mood,sample,'locked')['bg'],mood['bg'])
                for k in ('ink','accent','surface'):
                    self.assertEqual(pal[k],mood[k])
                colors={**pal,**paired_colors(pal)}
                for fg,bg in itertools.product(('ink','muted-text','accent-text','detail'),('bg','surface')):
                    minimum=min(minimum,_contrast_ratio(getrgb(colors[fg]),getrgb(colors[bg])))
                    count+=1
        print('Text/surface pairs',count,'min',minimum)
        self.assertGreaterEqual(minimum,4.5)

    def test_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=host.Session(Path(tmp)/'test',host.options(['--case','C01']),host.cases()[0])
            s.confirmed=True
            s.freeze('图书室搬迁，色板用09。')
            data=s.invoke(*host.normalize_call('prepare_assets',dict(recipe='08',mood='01',scenario=SCENES[2],
                aspect='9:16',color_mode='hybrid')))
            self.assertEqual(data['color_mode'],'locked')
            self.assertTrue(data['subject_matches'])
            self.assertEqual(data['tones'][0]['accent'],get_mood_palette('09')['accent'])
            self.assertIn('--palette-lock:1',s.palette_css)


class Rendering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx=browser_batch()
        cls.addClassCleanup(ctx.__exit__,None,None,None)
        cls.page=ctx.__enter__().new_page(viewport={'width':1080,'height':1920})

    def test_labels(self):
        for name in ('C09','R33'):
            case=next(c for c in host.cases()+host.skill_trials() if c['case_id'].startswith(name))
            facts=host.from_prompt(case['turns'][0],attachments=['fixtures/'+f for f in case['fixtures']])
            links=facts['asset_labels']
            spec=host.validate(dict(required_assets=list(links),asset_labels=links))
            markup=''
            for file,link in links.items():
                src=host.encoded((host.EVAL/file).read_bytes(),host.MEDIA[Path(file).suffix])
                markup+=f"""<section data-asset-group="{link['id']}"><img width="180" height="180"
                   src="{src}"><div>{link['label']}</div></section>"""
            def check(body):
                self.page.set_content('<main class="poster-canvas" style="display:flex;gap:40px">'+body+'</main>')
                return [e['type'] for e in check_facts(self.page,spec,bind_assets(spec,host.EVAL))[1]]
            self.assertFalse(check(markup))
            a,b,qr=[v['label'] for v in links.values()][0:2]+[list(links.values())[-1]['label']]
            other='报名' if name=='C09' else '活动通知微信群'
            for bad in (markup.replace(a,'TEMP').replace(b,a).replace('TEMP',b),
                        markup.replace(qr,other),markup.replace(qr,f'<span hidden>{qr}</span>')):
                self.assertIn('ASSET_LABEL_MISMATCH',check(bad))
            if name=='C09':
                self.assertIn('深圳园区工会',facts['required_text'])
                self.assertIn('ASSET_LABEL_MISMATCH',check(markup.replace(qr,qr+'扫码报名')))

    def test_locks_without_tone(self):
        facts=host.validate(host.from_prompt('标题色用#121D55'))
        css=get_mood_palette('09')['css_vars'].replace(':root {',':root { --palette-lock:1;')
        self.page.set_content(f'<style>{css}</style><main class="poster-canvas"><h1 style="color:#ff0033">测试</h1></main>')
        self.assertIn('TONE_OVERRIDE',{e['type'] for e in self.page.evaluate(DOM_INSPECTOR_JS)['issues']})
        self.assertIn('EXPLICIT_COLOR_MISSING',{e['type'] for e in check_facts(self.page,facts,[])[1]})
        self.page.set_content('<main class="poster-canvas"><h1 style="color:#121D55">测试</h1></main>')
        self.assertFalse(check_facts(self.page,facts,[])[1])

    def test_fit(self):
        for fit,w,h,expect in [('cover',1080,270,'HERO_CROP'),('contain',358,226,'LOW_FRAME_FILL')]:
            self.page.set_content(f"""<main class="poster-canvas" style="width:1080px;height:1440px">
                <img style="width:{w}px;height:{h}px;object-fit:{fit}"
                src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='200'/%3E"></main>""")
            r=self.page.evaluate(DOM_INSPECTOR_JS)
            self.assertIn(expect,{x['type'] for x in r['designWarnings']})
            self.assertEqual(r['composition']['frames'][0]['keep'],.25 if fit=='cover' else 1)
            self.assertTrue(r['pass'])


if __name__=='__main__':
    unittest.main(verbosity=2)
