"""Inspect both arms with one DOM inspector. Never infer adoption from copied files."""
from collections import Counter
from pathlib import Path
import argparse
import json
import hashlib
import math
import re
import statistics
import sys
import time

import run_deepseek_1017 as host
from canvas_facts import _VISIBLE, _image_ref, check_facts, bind_assets, compact, from_prompt
from color_extractor import get_mood_palette
from render_and_inspect import browser_batch, DOM_INSPECTOR_JS,file_digest
from procedural_graphics import chart_metadata

ROOT=host.ROOT
CATALOG=ROOT/'assets/curated_heroes'
PROBES=json.loads((host.EVAL/'visual_pairs.json').read_text(encoding='utf8'))
# Only briefs with an explicit catalog subject and an available image. Upload-led
# shoots and chart briefs have separate denominators.
ACCEPT={
    'V01':['sc01_08'],'V02':['sc08_03','sc01_02','sc01_06'],'V07':['sc01_14','sc05_09'],
    'V08':['sc03_01','sc03_06','sc03_11'],'V11':['sc01_03','sc05_03','sc05_10'],
    'V12':['sc08_15']}
REQUIRED=[
    ['春季','实习','交互设计师','产品助理','杭州','join@example.org'],
    ['研发中心','社会招聘','深圳','急招','测试工程师','算法工程师','产品工程师','talent@example.org'],
    ['如何读懂一本书','何平','编辑','4月13日','14:00','二楼报告厅'],
    ['把想法变成原型','李文','设计总监','6月12日','15:00','创意工坊','访谈','草图','验证','报名'],
    ['纸上春天','4月9日','13:00','工坊','笔记本','帆布袋'],
    ['职工协会','春日篮球赛','4月12日','14:00','东区球场','员工','免费','保温杯','笔记本','活动通知微信群'],
    ['图书室','4月15日','09:00','暂停借阅','4月18日','10:00','恢复开放','7120'],
    ['协作设计论坛','5月20日','东区报告厅','开场','案例分享','圆桌讨论','闭幕'],
    ['月度目标达成','89.5%','96.0%','98.3%','交付率','准时率','合格率'],
    ['体验反馈','甲组','乙组','丙组','36','29','18','83.5%','95.0%','处理率','满意率'],
    ['风的形状','纸艺展','6月16日','东区展厅'],['一起出发','骑行日','5月9日','08:30','西门广场']]
def read(p):
    return json.loads(p.read_text(encoding='utf8'))


def brief(k):
    if k.startswith('V'):
        group,prompt,*files=PROBES[int(k[1:])-1]
        return prompt,files,REQUIRED[int(k[1:])-1]
    case=next(x for x in host.cases()+host.skill_trials() if x['case_id'].startswith(k+'_'))
    return case['turns'][0],case['fixtures'],case.get('gates',{}).get('must_contain',case.get('check',{}).get('required_text',[]))


def timing(t):
    return {k:t.get(k) for k in ['active_ms','first_candidate_ms','delivered_ms','renders','turns','first_pass',
                                'vision_attempts','prompt_tokens','completion_tokens','status','registration_ms']} | {
        'model_ms':sum(e['duration_ms'] for e in t['events'] if e['action']=='model'),
        'render_ms':sum(e['duration_ms'] for e in t['events'] if e['action']=='render_and_inspect'),
        'prepare_ms':sum(e['duration_ms'] for e in t['events'] if e['action']=='canvas.prepare'),
        'previews':sum(e.get('bundled_previews',0) for e in t['events'])}


def audit(page,folder,files):
    t=read(folder/'telemetry.json')
    k=t['case_id'][:3]
    assert (t.get('source')=='api' and t['endpoint']=='aliyun' and t['returned_model']==host.ALIYUN_MODEL
            and t['turns']>0 and t['turns']==t['verified_turns'] and t.get('skill_read') and t['harness']=='deerflow'),folder
    prompt,uploads,required=brief(k)
    result=dict(case=k,**timing(t),uploads=uploads,eligible=k in ACCEPT)
    assert all(t[key]==sum(e.get(key,0) for e in t['events'] if e['action']=='model')
               for key in ('prompt_tokens','completion_tokens')),folder
    result['attempts']=[]
    for p in sorted(folder.glob('dom_*.json')):
        d=read(p)
        result['attempts'].append([v['type'] for v in d.get('issues',[]) if v['severity']=='ERROR'])
    if t['status']!='DELIVERED':
        return result
    assert t['rounds'][0]['acknowledged'] and t['rounds'][0]['vision']=='sent_to_verified_model'
    receipt=read(folder/'delivery.json')
    assert receipt['status']=='complete' and receipt['revision']==t['revision']
    assert all(file_digest(folder/f)==v for f,v in receipt['sha256'].items())
    state=read(folder/('state_v%d.json'%t['revision']))['selection']
    page.goto((folder/'poster.html').resolve().as_uri())
    page.evaluate('document.fonts.ready')
    w,h=page.locator('.poster-canvas').first.evaluate('el=>[el.offsetWidth,el.offsetHeight]')
    page.set_viewport_size(dict(width=w,height=h))
    rep=page.evaluate(DOM_INSPECTOR_JS)
    dom=page.evaluate(_VISIBLE,False)
    names=[files.get(_image_ref(x),'other') for x in dom['images']]
    images=[x for x in names if x.startswith('sc')]
    actual=page.evaluate("""()=>{
      let root=document.querySelector('.poster-canvas'),s=getComputedStyle(root);
      const role=k=>s.getPropertyValue('--'+k).trim().toUpperCase();
      let rect=root.getBoundingClientRect();
      let things=[...root.querySelectorAll('img,svg')].map(e=>{
        let box=e.getBoundingClientRect(),st=getComputedStyle(e);
        if(st.visibility==='hidden'||+st.opacity<.05)return null;
        return {x:(box.x-rect.x)/rect.width,y:(box.y-rect.y)/rect.height,
                w:box.width/rect.width,h:box.height/rect.height,chart:!!e.closest('[data-chart]')};
      }).filter(Boolean).sort((a,b)=>b.w*b.h-a.w*a.h);
      return {accent:role('accent'),ink:role('ink'),bg:role('bg'),detail:role('detail'),largest:things[0]||{}}
    }""")
    facts=from_prompt(prompt,attachments=['fixtures/'+n for n in uploads])
    facts['required_assets']=['fixtures/'+n for n in uploads]
    orig=bind_assets(facts,host.EVAL)
    checks,issues=check_facts(page,facts,orig)
    text=compact(''.join(dom['fragments']))
    missing=[x for x in required if compact(x) not in text]
    tone=state.get('tone') or {}
    comp=rep['composition']
    largest=actual.pop('largest')
    mood=get_mood_palette(state['mood']) if state.get('mood') else None
    codes=[v['type'] for v in rep['designWarnings']]
    chart_colors=[]
    # Test keys are outside the generator. These include raw units because a
    # correct heading is insufficient evidence for an individual chart value.
    expected = {'V10':[('甲组','36条'),('乙组','29条'),('丙组','18条')],
                'D06':[('文学','30%'),('科普','20%'),('线上','30人'),('现场','20人')]}
    for label,value in expected.get(k,[]):
        matching=[row for row in dom['chartRows'] if compact(label) in [compact(a) for a in row]]
        if len(matching)!=1 or not any(compact(v)==value for v in matching[0]):
            missing.append(label+value)

    for chart in page.locator('[data-chart]').evaluate_all("els=>els.map(e=>e.dataset.chart)"):
        svg=folder/(chart+'.svg')
        if svg.is_file():
            chart_colors.append(chart_metadata(svg.read_text())['palette']['accent'])
    used_colors={c.upper() for c in rep.get('paint',{}).get('used',[])}
    result.update(accent_visible=bool(used_colors & {actual['accent'],actual['detail']}) or
                  actual['accent'] in chart_colors,missing=missing,issues=sorted({x['type'] for x in issues}),visible=names,heroes=images,
        match=bool(set(images)&set(ACCEPT.get(k,[]))),uploads_ok=sum(x in names for x in uploads),
        ratio_leak=k=='V02' and '9:16' in text,recipe=state.get('recipe'),mood=state.get('mood'),
        mode=state.get('color_mode','legacy'),tone_path=tone.get('path'),
        mode_match=bool(mood and mood['accent'].upper()==actual['accent']),charts=chart_colors,colors=actual,
        family=comp['titleFamily'],title_left=comp['titleLeft'],title_top=comp['titleTop'],title_px=comp['titlePx'],
        gap=(comp.get('voidBand') or {}).get('height',0),gap_pct=round((comp.get('voidBand') or {}).get('height',0)/h*100,2),
        trailing=rep['trailingVoidRatio'],size=[w,h],largest=largest,frames=comp.get('frames'),warnings=codes,
        text=rep['renderedText'][:500],pixels=receipt['pixels'],candidates=t['rounds'][0].get('candidates',[]))
    return result


def collect(root,history=False):
    target=root/'inspection.json'
    data=read(target) if target.exists() else {}
    version=hashlib.sha256("".join(file_digest(p) for p in [
        Path(__file__),ROOT/"scripts/canvas_facts.py",ROOT/"scripts/render_and_inspect.py",
        CATALOG/"manifest.json",host.EVAL/"visual_pairs.json",host.EVAL/"skill_trials.jsonl",
        host.EVAL/"cases.jsonl"]).encode()).hexdigest()
    data={k:v for k,v in data.items() if v.get('inspector')==version}
    files={file_digest(CATALOG/r['file']):r['id'] for r in read(CATALOG/'manifest.json')['heroes']}
    files.update({file_digest(p):p.name for p in (host.EVAL/'fixtures').iterdir() if p.is_file()})
    paths={p.parent.relative_to(root).as_posix():p for p in root.glob('*/*/*/telemetry.json')}
    if history and not any(k.startswith("A/history/") for k in paths):
        old=ROOT/read(ROOT/'workspace/round6/paths.json')['d']
        paths.update({'A/history/'+p.parent.name:p for p in old.glob('*/telemetry.json')})
    pending=[(rel,p) for rel,p in sorted(paths.items()) if rel not in data and read(p).get('status')]
    # Large inlined font payloads can reach tens of MB per page. Recycle before
    # the browser retains a large session history.
    for i in range(0,len(pending),8):
        with browser_batch() as b:
            for rel,p in pending[i:i+8]:
                page=b.new_page(viewport=dict(width=1920,height=1920),java_script_enabled=False)
                page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
                v=audit(page,p.parent,files)
                page.close()
                data[rel]=dict(v,inspector=version)
                target.write_text(json.dumps(data,ensure_ascii=False,indent=2))
                print(rel,v['status'],v.get('missing',[]),v.get('issues',[]),v.get('heroes',[]),v.get('gap_pct','-'),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('--history',action='store_true')
    args=ap.parse_args()
    collect(args.folder,args.history)
