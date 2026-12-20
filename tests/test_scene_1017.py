"""Explicitly opt in with --live. Synthetic design briefs only. No cloud image calls.
1017 chooses the template and writes fields. A fixed local host stages untrusted JSON.
This does not simulate a multimodal review or production registration.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from canvas_facts import compact
from studio import stage, normalize


DEPT = '智能制造事业群先进装备研究院自动化技术与智能工厂开发中心'
JOBS = ['视觉算法工程师', '负责产线缺陷检测', '设备开发工程师', '参与自动化设备开发',
        '工艺工程师', '推进工艺流程优化', '项目经理', '统筹新产线落地']
OPEN = ['视觉算法工程师','设备开发工程师','产品经理','质量工程师','数据分析师','工艺工程师','工业工程师','项目经理']
LOCATION = ['报名截止 8 月 16 日','工作地 深圳','林老师','000 0000 0000','扫码报名']
LINK = 'https://example.org/jobs'
HIRING = (f'内部招聘，部门全称“{DEPT}”。岗位和各自说明为' +
          '、'.join(a+'（'+b+'）' for a,b in zip(JOBS[::2],JOBS[1::2])) +
          '。报名截止 8 月 16 日，工作地 深圳，联系人林老师，手机号 000 0000 0000。'
          f'二维码 {LINK} 用途“扫码报名”。')
CASES = {
    'jobs': ('3:4', HIRING+'只用“内部招聘”当标题。', ['内部招聘',DEPT,*JOBS,*LOCATION]),
    'bridge': ('3:4', HIRING+'用大桥整版摄影，主标题“下一程”，标注“内部招聘”。', ['下一程','内部招聘',DEPT,*JOBS,*LOCATION]),
    'steel': ('3:4', HIRING+'想要冷色金属质感的整版摄影，标题“智造现场”，标注“内部招聘”。', ['智造现场','内部招聘',DEPT,*JOBS,*LOCATION]),
    'team': ('3:4', '做内部招聘，主标题“老同事，新搭档”，副题“内部招聘”，团队合影氛围的摄影。用户体验设计中心招交互设计师和用户研究员。6 月 20 日截止。',
             ['老同事，新搭档','内部招聘','用户体验设计中心','交互设计师','用户研究员','6 月 20 日截止']),
    'light': ('3:4', HIRING+'采用柔和光影的杂志排版，主标题“向光而行”，标注“内部招聘”。', ['向光而行','内部招聘',DEPT,*JOBS,*LOCATION]),
    'blue': ('3:4', HIRING+'蓝色双图杂志，主标题“从图纸到产线”，标注“内部招聘”。', ['从图纸到产线','内部招聘',DEPT,*JOBS,*LOCATION]),
    'dense': ('9:16', '标题“内部招聘”。设备研发部招'+'、'.join(OPEN)+'。林老师，000 0000 0000。', ['内部招聘','设备研发部',*OPEN,'林老师','000 0000 0000']),
    'faculty': ('3:4','讲座海报，标题“表达的力量”，讲师林然，职务为培训师。上传照片 lecturer_portrait_studio.jpg 是林然本人。6 月 12 日，报告厅。', ['表达的力量','林然','培训师','6 月 12 日','报告厅']),
    'prizes': ('3:4','标题“夏日抽奖”，一等奖随行杯用 prize_tumbler.jpg，二等奖帆布袋用 prize_tote_bag.jpg，三等奖笔记本用 prize_notebook.jpg。6 月 30 日，员工活动室。', ['夏日抽奖','一等奖','随行杯','二等奖','帆布袋','三等奖','笔记本','6 月 30 日','员工活动室']),
    'court': ('3:4','春季职工篮球赛，3V3，5 月 16 日，东区篮球场。08:30 参赛队签到，09:00 小组赛开赛。要有运动员的夜场摄影。', ['春季职工篮球赛','3V3','5 月 16 日','东区篮球场','08:30','参赛队签到','09:00','小组赛开赛']),
    'book': ('1:1','读书会，标题“重读一本书”，7 月 9 日，图书室。', ['重读一本书','7 月 9 日','图书室']),
    'festival': ('3:4','端午节，标题“端午安康”，配一句“粽香满园”。', ['端午安康','粽香满园']),
    'award': ('16:9','标题“年度表彰大会”，12 月 28 日，星光礼堂，18:30 入场，19:00 正式开始。', ['年度表彰大会','12 月 28 日','星光礼堂','18:30','入场','19:00','正式开始']),
    'count': ('3:4','校园招聘，标题“校园招聘”，2027 届，9 月 1 日，大学生活动中心。', ['校园招聘','2027 届','9 月 1 日','大学生活动中心']),
    'sport': ('3:4','标题“夏日足球联赛”，7 月 3 日，北区运动场。', ['夏日足球联赛','7 月 3 日','北区运动场']),
}


def run():
    import run_deepseek_1017 as host
    parser = argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true',required=True)
    parser.add_argument('batch',type=lambda s: s if re.fullmatch('[a-z0-9_-]{1,32}',s) else parser.error('batch'))
    parser.add_argument('cases',nargs='+',choices=list(CASES))
    args = parser.parse_args()
    client = host.DeepSeek(argparse.Namespace(internal=False, public=False, allow_1214=False, thinking='disabled'))
    client.probe()
    out = ROOT/'workspace'/'scene-1017'/args.batch
    out.mkdir(parents=True,exist_ok=False)
    print('Verified', client.snapshot, client.evidence, flush=True)
    context = '\n'.join((ROOT/file).read_text(encoding='utf8') for file in
                        ['SKILL.md','references/classics.md','references/office.md','references/fields.md'])
    failed = []
    for key in args.cases:
        aspect, prompt, expected = CASES[key]
        folder = out/key
        folder.mkdir()
        messages = [dict(role='system',content=context+'\n以上为测试宿主已提供的参考文件。本轮只填写 brief.json，宿主另行处理 facts.json、排版与验收。严格输出一个合法 JSON 对象。使用半角双引号。首字符 { 末字符 }，不写 Markdown 或解释。'),
                    dict(role='user',content=prompt+'画幅 '+aspect+'。用内置图做一张。保留原文，不添加文案。')]
        msg,usage = client.chat(messages,[],75)
        data = dict(model=client.response_name,usage=usage,ok=False)
        try:
            brief = json.loads(re.sub(r'^\x60\x60\x60(?:json)?|\x60\x60\x60$', '',msg['content'].strip()))
            b = normalize(brief)
            import shutil
            approved={'faculty':['lecturer_portrait_studio.jpg'],
                      'prizes':['prize_tumbler.jpg','prize_tote_bag.jpg','prize_notebook.jpg']}.get(key,[])
            photos=[v.get('image') for kind in ('speakers','prizes') for v in b.get(kind,[])]
            if b['mode']!='ready' or b.get('qr_image') or b.get('cover_image') or photos!=approved:
                raise ValueError('UNEXPECTED_MEDIA')
            if b.get('qr') != (LINK if LINK in prompt else None):
                raise ValueError('QR_SOURCE')
            for name in approved:
                shutil.copyfile(ROOT/'tests/eval_v2/fixtures'/name,folder/name)
            host.save(folder/'brief.json',brief)
            data.update(template=b['template'],edition=b.get('edition'))
            source=dict(aspect=aspect,required_text=expected,required_assets=approved)
            if LINK in prompt:
                source['required_groups']=[dict(id=f'item{i+1}',keep=JOBS[2*i:2*i+2],exact=True) for i in range(4)]
            host.save(folder/'facts.json',source)
            result = stage(folder,brief,source=source)
            text = compact(result.get('renderedText',''))
            missing = [s for s in expected if compact(s) not in text]
            data.update(ok=bool(result.get('pass') and not missing),missing=missing,
                        warnings=result.get('designWarnings'), issues=result.get('issues'),record=result.get('record'))
        except json.JSONDecodeError as err:
            data.update(reason='INVALID_JSON',position=err.pos,format_error=err.msg)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as err:
            data['reason']=str(err) if re.fullmatch('[A-Z_]+',str(err)) else type(err).__name__
        if not data['ok']:failed.append(key)
        host.save(folder/'result.json',data)
        print(key,data.get('template'),data.get('edition'),data['ok'],data.get('reason',''),flush=True)
    return bool(failed)


if __name__=='__main__':
    from run_deepseek_1017 import Stop
    try:
        sys.exit(run())
    except Stop as err:
        sys.exit(str(err))
