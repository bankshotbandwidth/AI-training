"""No new image generation. The browser tests use a private disposable session."""
from pathlib import Path
import json,os,tempfile,sys,hashlib,unittest,shutil
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from studio import normalize,frozen,DESIGNS,ASPECT_PRESETS,pick,hero_file,LIBRARY,stage,publish,patch,materials,read_json
from wan_asset import plan,register
from render_and_inspect import browser_batch
from PIL import Image

def simulated_receipt(folder):
    """Use only a packaged plate. No recorded provider or personal data in tests."""
    b=dict(DESIGNS['court']['sample'],mode='dynamic',palette='night')
    name='ai_hero_'+'4'*20+'_1.png'
    photo=folder/name
    shutil.copyfile(ROOT/'assets/plates/night.png',photo)
    with Image.open(photo) as im:
        item=dict(name=name,width=im.width,height=im.height,sha256=hashlib.sha256(photo.read_bytes()).hexdigest())
    (folder/'brief.json').write_text(json.dumps(b))
    receipt=dict(ok=True,model='wan2.6-t2i',dry_run=False,image_count=1,hero=name,images=[item])
    register(folder,receipt,bind=True)
    return read_json(folder/'brief.json')


class Routing(unittest.TestCase):
    def test_templates_and_channel(self):
        self.assertEqual(len(LIBRARY),120)
        self.assertEqual(len(DESIGNS),46)
        for k,d in DESIGNS.items():
            b=normalize(d["sample"])
            self.assertEqual(b["mode"],"ready")
            self.assertTrue(hero_file(d).is_file())
            self.assertEqual(pick(b)["id"],k)
            preferred=dict(court="day",dragon="duanwu",forum="tech",gala="honor",hire="intern",night="day",ride="cycle",tea="gather",three="day")
            self.assertEqual(pick(dict(b,template="auto"))["id"],preferred.get(k,k))
            with self.assertRaises(ValueError):plan(b,"样品")
            for a in ASPECT_PRESETS:
                args=plan(dict(b,mode="dynamic",aspect=a,title="需要保留在本地",details=["private@example.org"]), "春日花朵",extend=False)
                self.assertNotIn("需要保留",args["prompt"])
                self.assertNotIn("private",args["prompt"])
                self.assertEqual(args['n'],1)
                self.assertIn("春日花朵",args['prompt'])
                self.assertNotIn('title',args)
    def test_six_classic_families(self):
        from scene_catalog import catalog,SERIES
        self.assertEqual([len(catalog(series=v)) for v in SERIES.values()],[4,4,8,5,4,4])
        for item in catalog():
            if item["series"]=="早期款": continue
            d=DESIGNS[item["template"]]
            self.assertEqual(catalog(d['scene'])['template'],d['id'])
            self.assertEqual(catalog(d["id"])["template"],d["id"])
        self.assertEqual([item["template"] for item in catalog("篮球赛")["alternatives"]],["night","three"])
        for key,name in [('magnolia','春分'),('lotus','大暑'),('leaves','秋分'),('snow','冬至')]:
            self.assertEqual(catalog('二十四节气'+name)['template'],key)
        self.assertEqual(catalog("新车发布会")["template"],"motor")
        self.assertEqual(catalog("3V3篮球赛")["template"],"three")
        self.assertEqual(catalog("女篮夜场篮球")["template"],"night")
        self.assertEqual(catalog("技术论坛")["template"],"tech")
        self.assertEqual(catalog("黑客马拉松")["template"],"hack")
    def test_numbers_cannot_be_invented(self):
        for name in ("intern","result","hack","count","three"):
            b=normalize(DESIGNS[name]["sample"])
            del b["number"]
            with tempfile.TemporaryDirectory() as tmp,self.assertRaisesRegex(ValueError,"NEED_REAL_NUMBER"):
                stage(Path(tmp),b)
    def test_reject_unapproved_inputs(self):
        for change in [dict(mode="free"),dict(mode="canvas"),dict(css="color:green"),dict(html="foo"),
                dict(template="../abc"),dict(art="/etc/file"),dict(logo="custom.svg"),dict(title='<svg>'),
                dict(aspect="4:3"),dict(rows=[["08:30"]]),dict(hero='other.png')]:
            with self.assertRaises(ValueError): normalize({**DESIGNS['court']['sample'],**change})
        with self.assertRaises(ValueError): pick(dict(title="未识别主题"))
        with self.assertRaises(ValueError): plan(dict(template="court",mode="dynamic"),"a@b.com")
    def test_frozen_source_pairing(self):
        b=normalize(DESIGNS['court']['sample'])
        f=frozen(b,None)
        b["rows"][0][0]="09:00"
        with self.assertRaises(ValueError):frozen(b,f)
    def test_group_scope(self):
        def facts(*row):return dict(required_groups=[dict(id='g1',keep=list(row),exact=True)])
        b=normalize(dict(template='day',title='篮球赛',rows=[
            ['5月1日','10:00','初赛 · 东区'],['5月2日','14:00','复赛 · 西区']]))
        frozen(b,facts('5月1日','10:00','初赛','东区'))
        for wrong in [('5月1日','14:00','初赛','东区'),('5月1日','10:00','东区','初赛')]:
            with self.assertRaisesRegex(ValueError,'ROW_SOURCE_CONFLICT'):frozen(b,facts(*wrong))
        rewards=normalize(dict(title='抽奖',prizes=[dict(name='水杯',label='一等奖'),dict(name='杯套',label='二等奖')]))
        frozen(rewards,facts('一等奖','水杯'))
        with self.assertRaisesRegex(ValueError,'ROW_SOURCE_CONFLICT'):frozen(rewards,facts('二等奖','水杯'))
        with self.assertRaisesRegex(ValueError,'INVALID_FACT_GROUP'):
            frozen(rewards,dict(required_groups=[{'keep':['水杯']}]))
        self.assertNotIn('tag',normalize(dict(template='day',title='篮球赛',tag='')))
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,'NO_PUBLISHED_REVISION'):
                patch(Path(tmp),{'tag':None},1)

    def test_no_fake_art(self):
        b=normalize(dict(DESIGNS['court']['sample'],mode="dynamic",hero='ai_hero_'+'b'*20+'_1.png'))
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);(d/'brief.json').write_text(json.dumps(b))
            Image.new('RGB',(480,320)).save(d/b['hero'])
            with self.assertRaises(ValueError):materials(d,b)
            with self.assertRaises(ValueError):register(d,{"ok":True,"dry_run":True},bind=True)
            self.assertEqual(read_json(d/'brief.json'),b)
    def test_reviewed_wan_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp).resolve()
            x=simulated_receipt(f)
            self.assertTrue(materials(f,x)[1].is_file())
            with self.assertRaises(ValueError):materials(f,dict(x,template='hire'))
            (f/x["hero"]).write_bytes(b'changed')
            with self.assertRaises(ValueError):materials(f,x)

class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session=browser_batch()
        cls.engine=cls.session.__enter__()
    @classmethod
    def tearDownClass(cls):cls.session.__exit__(None,None,None)
    def test_simulated_replay_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp).resolve()
            b=simulated_receipt(d)
            a=stage(d,b,browser=self.engine)
            self.assertTrue(a['pass'],a.get('issues'))
            self.assertFalse((d/'delivery.json').exists())
            old=publish(d,a['record'])
            self.assertEqual(publish(d,a['record']),old)
            for change in [dict(mode='ready'),dict(template='gala'),dict(hero='../test')]:
                with self.assertRaises(ValueError):patch(d,change,1)
            updated=patch(d,{"rows.1.0":"10:15","place":"北区篮球馆"},1,browser=self.engine)
            self.assertTrue(updated['pass'],updated['issues'])
            self.assertEqual(a['layout']['image_sha256'],updated['layout']['image_sha256'])
            self.assertNotIn("09:00",updated['renderedText'])
            for expected in ('10:15','08:30','北区篮球馆','3V3'):self.assertIn(expected,updated['renderedText'])
            new=publish(d,updated['record'])
            self.assertEqual(new['revision'],2)
            self.assertEqual(len(list((d/'exports').glob('*'))),4)
            with self.assertRaises(ValueError):publish(d,a['record'])
    def test_missing_copy_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp).resolve()
            r=stage(d,DESIGNS['court']['sample'],source={"required_text":["须携带工牌"]},browser=self.engine)
            self.assertFalse(r["pass"])
            self.assertNotIn('record',r)
    def test_qr_and_brand(self):
        d=ROOT/'workspace/qr'
        for label,kw in [('url',dict(qr='https://example.org/work',brand='byd')),('file',dict(qr_image='wechat.png'))]:
            with self.subTest(label=label):
                folder=d/label
                folder.mkdir(exist_ok=True,parents=True)
                if label=='file':shutil.copyfile(ROOT/'tests/eval_v2/fixtures/qr_wechat_demo.png',folder/'wechat.png')
                r=stage(folder,dict(DESIGNS["court"]["sample"],qr_label="扫码报名",**kw),browser=self.engine)
                self.assertTrue(r['pass'],r['issues'])
                self.assertIn("扫码报名",r['renderedText'])
                publish(folder,r["record"])
if __name__=='__main__':unittest.main(verbosity=2)
