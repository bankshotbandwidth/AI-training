"""Failure reproductions from the first paired 1017 pass."""
from pathlib import Path
import json
import tempfile
import unittest
import run_deepseek_1017 as host
from canvas_facts import from_prompt
from canvas_tools import hero_candidates
from render_and_inspect import scan_external_urls


class Regression(unittest.TestCase):
    def test_time_and_aspect(self):
        f=from_prompt('9:16 竖版，急招3个岗位：交互设计师、研发工程师、产品经理。')
        self.assertEqual(f['aspect'],'9:16')
        self.assertEqual(f['required_text'],['急招','交互设计师','研发工程师','产品经理'])
        self.assertIn('9:16',from_prompt('9:16 海报，上午9:16签到')['required_text'])
        self.assertNotIn('aspect',from_prompt('5月7日 9:16 会议'))
        self.assertIn('9:16-10:30',from_prompt('时间 9:16-10:30')['required_text'])

    def test_heading(self):
        html='<style>.h1{font-size:120px}</style><main class="poster-canvas"><h1>校招</h1></main>'
        self.assertIn('<h1 class="h1">',host.assemble(Path('.'),html,''))
        for x in ('<h1 class="title">','<h1 style="font-size:80px">'):
            self.assertIn(x,host.assemble(Path('.'),html.replace('<h1>',x),''))
        self.assertIn('<h1>',host.assemble(Path('.'),html.replace('</style>','h1{color:black}</style>'),''))

    def test_context(self):
        a=hero_candidates('03_event_agenda','3:4',subject='图书馆内景照片')
        self.assertIn(a[0]['id'],('sc01_14','sc05_09'))
        self.assertEqual(a[0]['match'],'direct')
        with tempfile.TemporaryDirectory() as tmp:
            s=host.Session(Path(tmp)/'s',host.options(['--case','C01']),host.cases()[0])
            s.confirmed=True
            s.freeze('闭馆通知。请用图书馆照片。')
            d=s.canvas('prepare',['assets','--recipe','08','--mood','09','--aspect','3:4',
                '--subject','报告厅','--color-mode','locked','--scenario','03_event_agenda'])
            self.assertTrue(d['subject_matches'])
            self.assertEqual(d['color_mode'],'hybrid')
            self.assertEqual(s.current['retrieval'][0]['heroes'][0]['match'],'direct')

    def test_mixed(self):
        rows=json.loads((host.EVAL/'visual_pairs.json').read_text(encoding='utf8'))
        with tempfile.TemporaryDirectory() as tmp:
            s=host.Session(Path(tmp)/'s',host.options(['--case','C01']),host.cases()[0])
            s.confirmed=True
            s.freeze(rows[9][1])
            self.assertEqual(s.facts['progress_values'],{'处理率':'83.5%','满意率':'95.0%'})
            d=s.canvas('prepare',['assets','--recipe','04','--mood','07'])
            self.assertIn('多图',d['usage'])
            for kind,unit,items in [('bar','条',[('甲组',36),('乙组',29),('丙组',18)]),
                                    ('kpi','%',[('处理率','83.5'),('满意率','95.0')])]:
                info=s.canvas('chart',['--type',kind,'--unit',unit,'--data',
                    json.dumps([dict(label=k,value=v) for k,v in items],ensure_ascii=False)])
                self.assertEqual(info['actual_type'],kind)
                self.assertEqual(info['rendered_count'],len(items))

    def test_local_font_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'sample.html'
            local='url("data:font/woff2;base64,'+'ABCD'*1000+'")'
            for prefix in [local,'url("data:font/woff2;base64,invalid...")','']:
                src.write_text(prefix+'<IMG SRC="https://example.org/test.png">'+local+
                               'url(https://example.org/other.jpg)')
                self.assertEqual(scan_external_urls(src),['https://example.org/test.png','https://example.org/other.jpg'])


if __name__=='__main__':
    unittest.main(verbosity=2)
