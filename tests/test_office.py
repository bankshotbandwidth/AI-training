"""Offline regression cases for assigned photographs and paging."""
from pathlib import Path
import hashlib,json,sys,unittest,tempfile,shutil
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from studio import normalize,stage,patch,publish,read_json,DESIGNS,frozen,source_facts
from render_and_inspect import browser_batch
from office_pages import partition,stage_pages
from prize_art import bind,plan_prizes
from PIL import Image
from copy import deepcopy
from wan_asset import MODEL

def save(p,b):p.write_text(json.dumps(b,ensure_ascii=False))
def receipt(folder,job,n):
    filename='ai_hero_'+str(n)*20+'_1.png'
    p=folder/filename
    Image.new('RGB',(1280,1280),('red','blue','green')[n-1]).save(p)
    item=dict(name=filename,width=1280,height=1280,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    data=dict(model=MODEL,dry_run=False,ok=True,image_count=1,hero=filename,images=[item])
    save(folder/(job['job']+'_result.json'),data)
    return data

class Input(unittest.TestCase):
    def test_frozen_page_assignment(self):
        from office_pages import distribute
        spec=normalize(dict(title='产品部内部招聘',department='产品部',
                            jobs=['项目专员','工程师','运营专员']),paginating=True)
        self.assertEqual(spec['title'],'内部招聘')
        plans=list(partition(spec,2))
        src={'required_text':['产品部','运营专员','工程师','项目专员']}
        pages=distribute(spec,plans,src)
        self.assertIn('产品部',pages[1]['required_text'])
        self.assertNotIn('工程师',pages[1]['required_text'])
        self.assertIn('运营专员',pages[1]['required_text'])
        from studio import error_report
        with self.assertRaises(ValueError) as problem:
            distribute(spec,plans,dict(required_text=['产品部内部招聘','项目专员','未提供的岗位']))
        self.assertEqual(error_report(problem.exception)['unmatched'],[0,2])
        for extra,code in [({'required_text':['漏掉的岗位']},'PAGE_TEXT_CONFLICT'),
                           ({'only_text':['岗位']},'NEED_PER_PAGE_FACTS'),
                           ({'required_assets':['missing.jpg']},'UNSUPPORTED_REQUIRED_MEDIA')]:
            with self.assertRaisesRegex(ValueError,code):distribute(spec,plans,extra)

    def test_recruitment(self):
        for text,key in [('内部招聘','internal'),('内部转岗','internal'),('内招','internal'),('社会招聘','social'),('社招','social'),('校园招聘','gradjobs')]:
            self.assertEqual(normalize(dict(title=text,jobs=['研发工程师']))['template'],key)
        with self.assertRaisesRegex(ValueError,'CHOOSE_RECRUITMENT_TYPE'):normalize(dict(title='岗位',jobs=['无职责']))
        for size in [3,4,8,9,12,17,36,100]:
            jobs=['岗位'+str(i) for i in range(size)]
            b=normalize(dict(title='内招',jobs=jobs),paginating=True)
            parts=[x['jobs'] for _,_,x in partition(b)]
            self.assertLessEqual(max(map(len,parts)),8)
            self.assertLessEqual(max(map(len,parts))-min(map(len,parts)),1)
            self.assertEqual([v['title'] for part in parts for v in part],jobs)
    def test_job_binding(self):
        b=dict(title='内部招聘',jobs=['交互设计师','研究员'],details=['研究员：用户访谈','欢迎报名'])
        norm=normalize(b)
        self.assertEqual(norm['jobs'][1],dict(title='研究员',note='用户访谈'))
        self.assertEqual(norm['details'],['欢迎报名'])
        self.assertEqual(norm['edition'],'press')
        self.assertEqual(norm,normalize(norm))
        with self.assertRaisesRegex(ValueError,'CONFLICTING_JOB_NOTE'):
            normalize(dict(b,jobs=[dict(title='研究员',note='产品原型')]))
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS_JOB_NOTE'):
            normalize(dict(b,jobs=['研究员','研究员']))
        for edition in ['other',None,1]:
            with self.assertRaisesRegex(ValueError,'UNKNOWN_EDITION'):normalize(dict(b,edition=edition))
        with self.assertRaisesRegex(ValueError,'INTERNAL_EDITION_ONLY'):
            normalize(dict(b,template='social',edition='bridge'))

    def test_fields(self):
        from office_layout import department_lines
        from canvas_facts import compact
        b=dict(title='内部招聘',department='智能制造事业群先进装备研究院自动化技术与智能工厂开发中心',contact='林老师',phone='+86 138 **** 1234',jobs=['测试工程师'])
        normalized=normalize(b)
        frozen_source=source_facts(normalized)
        for name in ['department','contact','phone']:
            self.assertIn(b[name],frozen_source['required_text'])
            alternate=b.copy()
            del alternate[name]
            self.assertNotIn(name,normalize(alternate))
        self.assertNotIn('contact',normalize(dict(title='内部招聘',tag='设备部',jobs=['项目经理'])))
        for bad in ['181','123@abc','<1234567>','xxxxxxxxxxx',12345678900]:
            with self.assertRaises(ValueError):normalize(dict(b,phone=bad))
        for width in (667,943):
            for value in (b['department'],'部门名称'*12):
                html,lines=department_lines(value,width,152)
                self.assertGreater(lines,1)
                self.assertIn(compact(value),compact(html))
        with self.assertRaises(ValueError):normalize(dict(b,department='名'*49))
        with self.assertRaises(ValueError):normalize(dict(b,details=['联系人 赵老师']))
        b=normalize(dict(b,jobs=['技术员'+str(i) for i in range(13)]),paginating=True)
        for _,_,doc in partition(b):
            self.assertEqual([doc[k] for k in ('department','phone','contact')],[b[k] for k in ('department','phone','contact')])

    def test_check_request(self):
        from office import check_request
        b=normalize(dict(title='分享会',speakers=[dict(name='任澄',image='a.jpg'),dict(name='柳尧',image='b.jpg')]))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for words in ['', '任澄、柳尧，照片是a.jpg、b.jpg。', '任澄用b.jpg；柳尧用a.jpg。', '任澄不用a.jpg；柳尧用b.jpg。']:
                (root/'request.txt').write_text(words,encoding='utf8')
                with self.assertRaisesRegex(ValueError,'CONFIRM_SPEAKER_PHOTOS'):
                    check_request(root,b)
            (root/'request.txt').write_text('研发夜校。任澄用a.jpg；柳尧用b.jpg。',encoding='utf8')
            check_request(root,dict(b,tag='研发夜校'))
            with self.assertRaisesRegex(ValueError,'UNCONFIRMED_TAG'):
                check_request(root,dict(b,tag='新编课名'))
            (root/'request.txt').unlink()
            check_request(root,dict(b,speakers=[dict(name='任澄',image='任澄.jpg'),dict(name='柳尧',image='柳尧.jpg')]))
        shared=normalize(dict(title='内部招聘',place='深圳',jobs=[dict(title=t,place='深圳') for t in ['质检员','文员']]))
        self.assertEqual(shared['place'],'工作地 深圳')
        self.assertEqual(shared['jobs'],[dict(title='质检员'),dict(title='文员')])

    def test_sources(self):
        spec=normalize(dict(title='课程',speakers=[dict(name='陶老师',image='a.png'),dict(name='张老师',image='b.png')]))
        f=source_facts(spec)
        self.assertEqual(f['asset_labels']['a.png']['label'],'陶老师')
        spec['speakers'][0]['image'],spec['speakers'][1]['image']='b.png','a.png'
        with self.assertRaisesRegex(ValueError,'ASSET_SOURCE_CONFLICT'):frozen(spec,f)
        for bad in ('/a.jpg','../x.png','https://example.org/img.jpg','bad.svg','poster_final.png'):
            with self.assertRaises(ValueError):normalize(dict(title='内招',jobs=['产品经理'],cover_image=bad))
        with self.assertRaises(ValueError):normalize(dict(title='活动',prizes=[dict(name='A',image='a.png',generate='杯子')]))
        with self.assertRaises(ValueError):normalize(dict(title='课程',speakers=[dict(name='A',generate='人物')]))
        with self.assertRaises(ValueError):normalize(dict(title='活动',prizes=[dict(name='A',generate='a@company.xyz')]))

class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=browser_batch()
        cls.browser=cls.context.__enter__()
    @classmethod
    def tearDownClass(cls):cls.context.__exit__(None,None,None)
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root=Path(work.name).resolve()
    def test_wide_photo_layouts(self):
        prizes=deepcopy(DESIGNS['rewards']['sample'])
        for i,item in enumerate(prizes['prizes']):
            item['image']=f'item{i}.png'
            Image.new('RGB',(640,640),(40*i,100,180)).save(self.root/item['image'])
        lecture=deepcopy(DESIGNS['faculty']['sample'])
        lecture['speakers'][0]['image']='person.png'
        Image.new('RGB',(540,720),'gray').save(self.root/'person.png')
        for aspect in ('16:9','2.35:1'):
            result=stage(self.root,dict(prizes,aspect=aspect),browser=self.browser,scale=1)
            self.assertTrue(result['pass'],result['issues'])
            frames=result['composition']['frames']
            self.assertEqual(len(frames),3)
            self.assertEqual(len({f['y'] for f in frames}),1)
            self.assertLess(frames[0]['x'],result['canvasWidth']*.1)
            self.assertTrue(all(f['keep']==1 and f['fill']>.65 for f in frames))
            result=stage(self.root,dict(lecture,aspect=aspect),browser=self.browser,scale=1)
            self.assertTrue(result['pass'],result['issues'])
            frame=result['composition']['frames'][0]
            self.assertEqual(frame['keep'],1)
            self.assertGreater(frame['height'],result['canvasHeight']*.6)
    def test_recruitment_editions(self):
        base=DESIGNS['internal']['sample']
        for key in ('press','bridge','steel','team','sun','blue'):
            with self.subTest(key=key):
                s=dict(base,edition=key,department='智能制造事业群先进装备研究院自动化技术与智能工厂开发中心',
                       phone='000 0000 0000',contact='林老师',qr='https://example.org/jobs',qr_label='扫码报名')
                result=stage(self.root,s,browser=self.browser,scale=1)
                self.assertTrue(result['pass'],result['issues'])
                self.assertEqual(len(result['composition']['frames']),2 if key=='blue' else 1)
                self.assertEqual(result['layout']['brief']['edition'],key)
        with self.assertRaisesRegex(ValueError,'UNKNOWN_EDITION'):normalize(dict(base,edition='ceremony'))

    def test_density_and_local_revision(self):
        spec=dict(title='内部招聘',department='智能制造事业群先进装备研究院自动化技术与智能工厂开发中心',
                  contact='林老师',phone='000 0000 0000',date='8 月 16 日截止',place='深圳',qr='https://example.org/jobs',qr_label='扫码报名')
        heights=[]
        for n in [2,4,8]:
            result=stage(self.root,dict(spec,jobs=['岗位'+str(i+1) for i in range(n)]),browser=self.browser)
            self.assertTrue(result['pass'],result['issues'])
            heights.append(result['composition']['frames'][0]['height'])
        self.assertGreater(heights[0],heights[1])
        self.assertGreater(heights[1],heights[2])
        first=publish(self.root,result['record'])
        edited=patch(self.root,dict(phone='000 0000 0001'),first['revision'],browser=self.browser)
        self.assertTrue(edited['pass'],edited['issues'])
        self.assertEqual(edited['layout']['brief'],dict(result['layout']['brief'],phone='000 0000 0001'))
        self.assertEqual(edited['layout']['image_sha256'],result['layout']['image_sha256'])
        self.assertEqual(edited['layout']['facts']['required_qr'],result['layout']['facts']['required_qr'])
        self.assertNotIn('000 0000 0000',edited['renderedText'])
        self.assertIn('000 0000 0001',edited['renderedText'])
        publish(self.root,edited['record'])

    def test_mixed_prizes(self):
        folder=self.root
        Image.new('RGB',(960,960),'orange').save(folder/'local.png')
        spec=dict(title='内部员工游园会',tag='保密团队',prizes=[dict(name='帆布包',image='local.png'),
            dict(name='奖品乙',generate='柠檬黄马克杯'),dict(name='奖品丙',generate='浅蓝手账本')])
        save(folder/'brief.json',spec)
        jobs=plan_prizes(folder)
        self.assertEqual([j['index'] for j in jobs],[2,3])
        self.assertNotIn('团队',str(jobs));self.assertNotIn('员工',str(jobs));self.assertNotIn('奖品乙',str(jobs))
        with self.assertRaisesRegex(ValueError,'PENDING_PRIZE_IMAGES'):normalize(spec)
        first=receipt(folder,jobs[0],1)
        second=receipt(folder,jobs[1],2)
        save(folder/(jobs[0]['job']+'_result.json'),dict(first,dry_run=True))
        with self.assertRaises(ValueError):bind(folder,2)
        save(folder/(jobs[0]['job']+'_result.json'),first)
        bind(folder,3)
        self.assertEqual([j['index'] for j in plan_prizes(folder)],[2])
        bind(folder,2)
        self.assertEqual(plan_prizes(folder),[])
        with self.assertRaises(ValueError):bind(folder,3)
        b=read_json(folder/'brief.json')
        self.assertEqual(b['prizes'][0]['image'],'local.png')
        self.assertEqual(b['prizes'][1]['generated'],first['hero'])
        self.assertEqual(b['prizes'][2]['generated'],second['hero'])
        r=stage(folder,b,browser=self.browser)
        self.assertTrue(r['pass'],r['issues'])
        self.assertEqual(r['facts']['assets'],3)
        publish(folder,r['record'])
        Image.new('RGB',(720,600),'yellow').save(folder/'new.png')
        r=patch(folder,{'prizes.0.image':'new.png'},1,browser=self.browser)
        self.assertTrue(r['pass'],r['issues'])
        self.assertEqual(r['layout']['brief']['prizes'][1:],b['prizes'][1:])
        publish(folder,r['record'])
        Image.new('RGB',(960,960),'green').save(folder/'new.png')
        with self.assertRaisesRegex(ValueError,'ATTACHMENT_CHANGED'):patch(folder,{'place':'南门'},2,browser=self.browser)
        b['prizes'][1]['generated']=second['hero']
        with self.assertRaises(ValueError):stage(folder,b,browser=self.browser)
    def test_user_hero_and_speaker(self):
        folder=self.root
        shutil.copyfile(ROOT/'assets/plates/portrait.png',folder/'主讲人.png')
        spec=dict(title='产品工作坊',speakers=[dict(name='顾宁',image='主讲人.png',role='培训师')],date='7 月 10 日')
        r=stage(folder,spec,browser=self.browser)
        self.assertTrue(r['pass'],r['issues'])
        publish(folder,r['record'])
        r=patch(folder,{'speakers.0.role':'主讲人'},1,browser=self.browser)
        self.assertTrue(r['pass'],r['issues'])
        Image.new('RGB',(512,512),'grey').save(folder/'主讲人.png')
        with self.assertRaisesRegex(ValueError,'ATTACHMENT_CHANGED'):publish(folder,r['record'])
        self.assertEqual(read_json(folder/'delivery.json')['revision'],1)
        for k in ('motor','tech','moon','three','football','dinner'):
            with self.subTest(key=k):
                result=stage(folder,dict(DESIGNS[k]['sample'],cover_image='主讲人.png'),browser=self.browser,scale=1)
                self.assertTrue(result['pass'],result['issues'])
                self.assertEqual(result['facts']['assets'],1)
        (folder/'soft.png').symlink_to(folder/'主讲人.png')
        with self.assertRaises(ValueError):stage(folder,dict(spec,cover_image='soft.png'),browser=self.browser)
    def test_lecture_owned_portrait(self):
        for filename in ['lecturer_square_office.jpg','lecturer_portrait_studio.jpg']:
            fixture=ROOT/'tests/eval_v2/fixtures'/filename
            shutil.copyfile(fixture,self.root/filename)
            speaker=dict(name='林桐',role='培训师',image=filename)
            b=dict(title='发言的艺术',speakers=[speaker],date='9月16日 15:00',place='星海厅')
            result=stage(self.root,b,browser=self.browser)
            self.assertTrue(result['pass'],result['issues'])
            self.assertEqual(result['layout']['art'],'sc03_06')
            self.assertEqual(result['layout']['attachments'][filename],hashlib.sha256(fixture.read_bytes()).hexdigest())
            publish(self.root,result['record'])
            speaker['fit']='contain'
            full=stage(self.root,b,browser=self.browser,scale=1)
            self.assertTrue(full['pass'],full['issues'])
            self.assertEqual(full['composition']['frames'][0]['keep'],1)
            self.assertNotEqual(full['layout']['art'],'sc03_06')

    def test_jobs_pages(self):
        folder=self.root
        b=dict(title='内部招聘',tag='技术中心',jobs=['岗位'+str(i+1) for i in range(13)],date='8 月 2 日截止')
        save(folder/'brief.json',b)
        save(folder/'facts.json',{'required_text':['技术中心',*b['jobs']]})
        with self.assertRaisesRegex(ValueError,'SPLIT_PAGES'):normalize(b)
        result=stage_pages(folder,browser=self.browser)
        self.assertTrue(result['pass'],result)
        self.assertEqual([(x['first'],x['last']) for x in result['pages']],[(1,7),(8,13)])
        jobs=[]
        for page in result['pages']:
            target=folder/page['session']
            publish(target,page['record'])
            self.assertTrue((target/'facts.json').is_file())
            jobs.extend(read_json(target/'brief.json')['jobs'])
            self.assertEqual(read_json(target/'brief.json')['date'],b['date'])
        self.assertEqual([x['title'] for x in jobs],b['jobs'])
    def test_qr_and_amounts(self):
        for k in ['faculty','rewards','social','internal','gradjobs']:
            b=deepcopy(DESIGNS[k]['sample'])
            b.update(qr='https://example.org/form',qr_label='扫码报名')
            if k=='internal':b['jobs']=[dict(title='设计师',count='2 人',place='深圳'),dict(title='算法工程师',count='3 人',place='上海'),dict(title='人事专员',count='1 人',place='北京')]
            with self.subTest(template=k):
                r=stage(self.root,b,browser=self.browser,scale=1)
                self.assertTrue(r['pass'],r['issues'])
if __name__=='__main__':unittest.main(verbosity=2)
