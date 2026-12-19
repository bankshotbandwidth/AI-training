"""D09/D15. Real computed styles, full compositions and optional blinded pairs."""
import json
from pathlib import Path
import random
import re
import subprocess
import sys
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from render_and_inspect import browser_batch, DOM_INSPECTOR_JS, render_poster
from font_loader import get_local_font_css
from color_extractor import list_mood_palettes,get_mood_palette

OUT=ROOT/"workspace/v4/design"
RECIPES=ROOT/"references/recipes"
WALL=(ROOT/"assets/curated_heroes/05_training_promo/hero_13.jpg").as_uri()
PORTRAIT=(ROOT/"tests/eval_v2/fixtures/lecturer_portrait_studio.jpg").as_uri()


def fill(template,recipe,mood,idx=0):
    title={2:["从原型到量产","光影与构图","精益生产实践","用户调研方法"],
           5:["技术开放日","阅读分享会","创新论坛","设计交流日"],
           7:["春季招聘","研发岗位招聘","加入设计团队","校园招聘"]}.get(recipe,["开放日"])
    topics=["开场与介绍","主题分享","交流讨论","现场问答","案例讲解","圆桌讨论","作品展示","闭幕致辞"]
    roles=["产品设计师","研究员","视觉设计师","测试工程师","数据分析师","结构工程师"]
    hero = {7:"01_external_recruitment/hero_02.jpg",5:"03_event_agenda/hero_06.jpg"}.get(recipe)
    values=dict(HERO_URI=(ROOT/"assets/curated_heroes"/hero).as_uri() if hero else WALL,PORTRAIT_CUTOUT_URI=PORTRAIT,TITLE=title[idx],SPEAKER_NAME="林晓",
        TAG="公开课" if recipe==2 else "招募" if recipe==7 else "活动",
        DATE_TEXT="12月18日",TIME_RANGE="14:30–16:30",DATE_AND_PLACE="12月18日 · 报告厅",
        MEGA_NUMBER="128",DATETIME="12月18日 14:30",CHANNEL="报告厅",PERKS_OR_CONTACT="弹性工时 · 简历投递 join@example.org",
        SPEAKER_CARDS='<div class="sp-card"><div class="sp-name">林晓</div><div class="sp-role">讲师</div></div>',
        KPI_ITEMS='<div><div class="kpi-val">32</div><div class="kpi-lbl">本季</div></div>',
        RANK_ROWS='<div class="rank-row"><span class="rank-name">甲组</span><span class="rank-score">85</span></div>',
        RULE_ITEMS='<div class="rule-item">请按时签到</div>',PRIZE_ITEMS='<div class="prize-card">笔记本</div>',
        TIMELINE_ITEMS="".join(f'<div class="tl-item"><span class="tl-time">{i+9:02}:00</span>'
            f'<span class="tl-topic">{topic}</span></div>' for i,topic in enumerate(topics[:[4,5,6,8][idx]])),
        ROLE_CARDS="".join(f'<div class="role-card"><div class="role-name">{role}</div>'
            f'<div class="role-desc">岗位 {i+1} · 全职</div></div>' for i,role in enumerate(roles[:[4,6,3,5][idx]])))
    body=re.sub(r"\{\{(\w+)\}\}",lambda m:values.get(m[1],"现场交流"),template)
    if idx==3 and recipe==2:
        body=re.sub(r'<img class="portrait"[^>]*>|<div class="arch-bg"></div>',"",body)
    return ('<meta charset="utf-8"><style>*{box-sizing:border-box;margin:0}'+get_local_font_css()
            +get_mood_palette(mood)["css_vars"]+'</style>'+body)


def matrix(browser):
    counts=Counter()
    failures=[]
    page=browser.new_page(viewport={"width":1920,"height":1920})
    for path in sorted(RECIPES.glob("*.html")):
        num=int(path.name[:2])
        for mood in list_mood_palettes():
            name=path.name[:2]+"_"+mood["id"][:2]
            html=OUT/"sample.html"
            html.write_text(fill(path.read_text(encoding="utf-8"),num,mood["id"]),encoding="utf-8")
            page.goto(html.as_uri())
            page.evaluate("document.fonts.ready")
            report=page.evaluate(DOM_INSPECTOR_JS)
            assert report["pass"],(name,report["issues"])
            assert report["colors"]
            for row in report["colors"]:
                if "sample" not in row:
                    if row["ratio"]<row["threshold"]:
                        failures.append((name,row))
            counts["computed"]+=1
            if mood["dark"] and num in (2,5,7,10):
                r=render_poster(html,OUT/(name+".png"),scale=1,browser=browser)
                assert r["pass"],r["issues"]
                counts["full"]+=1
    page.close()
    assert counts==dict(computed=144,full=12)
    assert not failures, failures[:20]
    print(dict(counts))


def pairs(browser):
    rng=random.Random(20261217)
    key={}
    for num in (2,5,7):
        path=next(RECIPES.glob(f"{num:02}_*.html"))
        old=subprocess.check_output(["git","show","f940741:"+path.relative_to(ROOT).as_posix()],cwd=ROOT).decode()
        for idx in range(4):
            case=len(key)+1
            key[case]=rng.choice("AB")
            for side in "AB":
                current=side==key[case]
                sample=fill(path.read_text(encoding="utf-8") if current else old,num,["01","03","08","11"][idx],idx)
                sample=sample.replace("特邀主讲","主讲")
                html=OUT/"sample.html"
                html.write_text(sample,encoding="utf-8")
                page=browser.new_page(viewport={"width":1080,"height":1920})
                page.goto(html.as_uri())
                page.evaluate("document.fonts.ready")
                report=page.evaluate(DOM_INSPECTOR_JS)
                if current:
                    assert report["pass"],(case,report["issues"])
                page.locator(".poster-canvas").screenshot(path=str(OUT/f"{case}{side}.png"))
                page.close()
    (OUT/"key.json").write_text(json.dumps(key))
    (OUT/"review.html").write_text(REVIEW,encoding="utf-8")
    # Smoke-check timing and transitions without producing any reviewer votes.
    test=browser.new_page()
    test.goto((OUT/"review.html").as_uri())
    test.locator("button").click()
    test.locator("img").wait_for()
    test.locator('input[name="A"]').wait_for(timeout=6000)
    test.close()
    print("12 randomized pairs ready")


REVIEW="""<!doctype html><meta charset=utf-8><title>海报盲评</title>
<style>body{font:18px system-ui;text-align:center;background:#edf0f5}img{width:360px;margin:8px;vertical-align:top}
button,input,select{font:inherit;padding:8px;margin:8px} .full img{width:45%;max-width:1080px}</style>
<h2 id="title">海报盲评 · 12 组</h2><div id="view"></div><form id="form"><button>开始</button></form>
<script>
let i=1,phase=0,rows=[],row={};const form=document.querySelector('form'),view=document.querySelector('#view');
form.onsubmit=e=>{e.preventDefault();Object.assign(row,Object.fromEntries(new FormData(form)));
if(phase===3){rows.push(row);row={};i++;phase=0}
if(i>12){view.innerHTML='';form.innerHTML='<a download="votes.json">保存答卷</a>';
form.firstChild.href=URL.createObjectURL(new Blob([JSON.stringify(rows)]));return}
document.querySelector('#title').textContent=i+' / 12';
if(phase<2){let s='AB'[phase++];view.className='';form.innerHTML='';
let img=new Image();img.onload=()=>{view.replaceChildren(img);setTimeout(()=>{view.innerHTML='';
form.innerHTML=s+' 的主题与行动 <input required name="'+s+'"><button>下一步</button>'},3000)};
img.src=i+s+'.png';return}
phase=3;view.className='full';view.innerHTML=['A','B'].map(s=>'<img src="'+i+s+'.png">').join('');
form.innerHTML=['焦点','构图','图文契合','阅读舒适度','整体偏好'].map(k=>k+'<select required name="'+k+'"><option value="">请选择</option><option>A</option><option>B</option><option>平局</option></select>').join('')+'<button>完成本组</button>'}
</script>"""


def tally(files):
    """Independent scorer adds A_ok and B_ok booleans to each recognition answer."""
    key=json.loads((OUT/"key.json").read_text())
    assert len(set(map(Path,files)))>=3
    votes=[json.loads(Path(f).read_text(encoding="utf-8")) for f in files]
    assert all(len(v)==12 for v in votes)
    wins=recognition=0
    for idx in range(12):
        side=key[str(idx+1)]
        wins+=sum(v[idx]["整体偏好"]==side for v in votes)>len(votes)/2
        for v in votes:
            recognition+=int(v[idx][side+"_ok"])-int(v[idx][("B" if side=="A" else "A")+"_ok"])
    print(dict(wins=wins,recognition_delta=recognition,expand=wins>=8 and recognition>=0))


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    if "--tally" in sys.argv:
        tally(sys.argv[2:])
    else:
        with browser_batch() as browser:
            matrix(browser)
            if "--pairs" in sys.argv:
                pairs(browser)
