"""Exercise returned-image binding on every template without credentials or HTTP."""
from pathlib import Path
import json,sys,hashlib,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from studio import DESIGNS,stage,read_json
from wan_asset import plan,register
from render_and_inspect import browser_batch
from PIL import Image

class TestMock(unittest.TestCase):
    def test_designs(self):
        with browser_batch() as browser:
            for key,d in DESIGNS.items():
                with self.subTest(template=key),tempfile.TemporaryDirectory() as tmp:
                    place=Path(tmp).resolve()
                    brief=dict(d['sample'],mode='dynamic')
                    job=plan(brief,"清晨的风")
                    w,h=map(int,job['size'].split('*'))
                    (place/'brief.json').write_text(json.dumps(brief))
                    name='ai_hero_'+'8'*20+'_1.png'
                    fp=place/name
                    Image.new('RGB',(w,h),'#3a4445').save(fp)
                    item=dict(name=name,sha256=hashlib.sha256(fp.read_bytes()).hexdigest(),width=w,height=h)
                    register(place,dict(ok=True,model='wan2.6-t2i',image_count=1,dry_run=False,hero=name,images=[item]),bind=True)
                    r=stage(place,read_json(place/'brief.json'),browser=browser,scale=1)
                    self.assertTrue(r['pass'],r['issues'])
                    self.assertEqual(r['layout']['image_sha256'],item['sha256'])
                    self.assertIn(name,(place/'draft_v1.html').read_text())
                    print(key,r['facts']['status'],flush=True)
if __name__=='__main__':unittest.main()
