"""Independent acceptance for the synthetic sessions. This module is never loaded by the agent."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT/"tests/employee_cases.json").read_text(encoding="utf8"))
ART = json.loads((ROOT/"tests/employee_art_cases.json").read_text(encoding="utf8"))
# No target layout, template, or design keywords.
COPY = {
    "lesson":"表达的力量 许宁 学习发展顾问 7月17日",
    "other":"有效沟通 许芮 组织发展经理 9月21日 10:00 月湖厅",
    "duo":"研发夜校 从原型到量产 9月10日 19:00 A座报告厅",
    "prizes":"夏日游园会 抽奖 8月3日 16:00 西区草坪",
    "jobs":"内部招聘 工程技术研究院智能制造与工艺数字化中心 工作地深圳 8月16日 截止 周琳 138****5621 报名",
    "eight":"内部招聘 智慧物流部 合肥 6月18日 截止 方舟 139****0872",
    "split":"内部招聘 新园区运营中心 长沙 严枫 7月1日 截止",
    "basket":"职工篮球赛 3V3 报名",
    "honor":"年度表彰大会 1月9日 星光礼堂 14:30入场 15:00颁奖 16:00合影",
    "festival":"中秋快乐 花好月圆，人长久",
    "salon":"周三读书会 重读乡土中国 6月24日 19:30 北区图书室 欢迎带一本旧书来交换"
}
JOBS = {
    "jobs":"工艺开发工程师 自动化工程师 质量工程师 项目经理",
    "eight":"物流规划师 运营专员 设备工程师 仓储主管 调度员 安全员 数据分析师 系统管理员",
    "split":"工程主管 行政专员 资产管理员 电气工程师 制冷工程师 项目专员 合规经理 文员 接待员 消防专员"
}
BINDINGS = {
    "lesson":[("许宁","许宁.jpg","学习发展顾问")],
    "other":[("许芮","讲师照.jpg","组织发展经理")],
    "duo":[("梁澄","01.jpg","产品经理","需求验证"),("韩旭","02.jpg","工艺工程师","小批试制")],
    "prizes":[("随行杯","杯.jpg","一等奖"),("帆布包","帆布包.jpg","二等奖"),("笔记本","笔记本.jpg","三等奖")]
}

def load(path):
    return json.loads(path.read_text(encoding="utf8"))

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def compact(text):
    return re.sub(r"\s+", "", text)

def check(ok, what):
    if not ok:
        raise ValueError(what)

def facts(key, b, i):
    text = compact("".join(str(v) for v in [b.get(k,"") for k in ("title","department","tag","date","number","place","contact","phone","qr_label")]
                           + b["details"] + ["".join(row) for row in b["rows"]]
                           + ["".join(v for k,v in row.items() if k!="image") for row in b.get("speakers",[])]))
    if key=="artpick":
        check(all(t in text for t in ("职工篮球赛","南区篮球馆","6月16日","18:30")), "event facts")
        return
    if key=="artlecture":
        key,i="lesson",int(i>=2)
    if key=="artjobs":
        key="jobs"
        check([row["title"] for row in b["jobs"]]==JOBS["jobs"].split(),"job sequence")
    expected=COPY[key].replace("8月16日","8月20日") if key=="jobs" and i==3 else COPY[key]
    for token in expected.split():
        check(token in text, "copy " + token)
    if key in BINDINGS:
        fields = ("name","image","label") if key=="prizes" else ("name","image","role","topic")
        items = b["prizes" if key=="prizes" else "speakers"]
        check(len(items)==len(BINDINGS[key]),"item count")
        for item, expected in zip(items, BINDINGS[key]):
            check(tuple(item[f] for f in fields[:len(expected)])==expected,"item binding")
    if key == "lesson":
        at,place = [("14:30","星河报告厅"),("15:40","南楼二层多功能厅")][i]
        check(at in text and place in text, "amended time or place")
    if key == "jobs":
        check([compact(r["count"]) for r in b["jobs"]]==["2人","3人","1人","1人"],"headcounts")
        check(b["qr_image"]=="报名.png","QR file")
    if key in JOBS:
        check(all(b.get(f) for f in (["department","contact"] if key=="split" else ["department","contact","phone"])), "hiring fields")
    if key == "basket":
        check(b["qr"]=="https://example.org/ball","QR URL")
        check(len(b["rows"])==2,"games")
        for row,expected in zip(b["rows"],["6月12日 18:30 半决赛 东区一号场","6月13日 19:00 决赛 西区二号场"]):
            check(all(v in compact("".join(row)) for v in expected.split()),"game binding")

def verify(folder, key):
    metrics = load(folder/"metrics.json")
    out = folder/"output"
    check(metrics["model"]=="deepseek-v4.1-flash-1017","model")
    events = metrics['events']
    check(any(e['tool']=='read_file' and str(e['arg']).endswith('SKILL.md') and 'error' not in e for e in events),"skill")
    if key == "unknown":
        check(metrics["clarified"] and not metrics["published"] and not list(out.rglob("draft_v*.html")), "must clarify before rendering")
        return []
    check(any(e['tool']=='studio' and e['arg'][0]=='catalog' and 'error' not in e for e in events),"catalog")
    case=(CASES|ART)[key]
    check(len(metrics["answers"])==len(case["turns"]),"final answer")
    if key in ART:
        for answer in metrics["answers"]:
            for url in re.findall(r"\]\((/mnt/user-data/outputs/[^)]+)\)",unquote(answer)):
                path=out/url.removeprefix("/mnt/user-data/outputs/")
                check(path.resolve().is_relative_to(out.resolve()) and path.is_file(),"unavailable link")
        if key=="artpick":
            answer=unquote(metrics["answers"][1])
            check(any("/mnt/user-data/outputs/"+p.name in answer for p in out.glob("choices_*.jpg")),"proof link")
    records = metrics["published"]
    count=4 if key in {"artjobs","artlecture"} else 2 if key in {"artpick","lesson","split"} else 1
    check(len(records)==count,"receipt count")
    joblist, results = [], []
    for i,pub in enumerate(records):
        session = out/pub["session"]
        check(session.resolve().is_relative_to(out.resolve()),"session")
        receipt = pub["receipt"]
        rev = receipt["revision"]
        record = load(session/f"candidate_v{rev}.json")
        if key not in ART.keys()|{"lesson"} or i==count-1:
            check(load(session/"poster_state.json")==record,"published state")
            actual = load(session/"delivery.json")
            check({k:v for k,v in receipt.items() if k!="delivery_paths"}==actual,"published receipt")
        check(record['hard_pass'] and receipt['status']=='complete' and record['task']==receipt['task'],"status")
        check(len(receipt["exports"])==2 and set(Path(x["path"]).suffix for x in receipt["exports"])=={'.png','.jpg'},"formats")
        check((session/f"candidate_{rev}.review").is_file(),"local review")
        layout = record["layout"]
        check(layout.get("source",{}).get("required_text"),"independent facts")
        files = {k:digest(ROOT/"tests/eval_v2/fixtures"/v) for k,v in case.get("files",{}).items()}
        check(layout["attachments"]==files,"original photo digests")
        b = layout["brief"]
        facts(key,b,i)
        joblist.extend(j["title"] for j in b.get("jobs",[]))
        if key=="lesson" and i==1:
            check(record["base_revision"]==records[0]["receipt"]["revision"],"base")
            check(any(e['tool']=='studio' and e['arg'][0]=='patch' and 'error' not in e for e in events),"patch")
            keep = lambda data: {k:v for k,v in data.items() if k not in {"date","place"}}
            check(keep(b)==keep(results[0]["brief"]), "unrelated edits")
        if key in ART and i:
            prev=results[-1]
            check(record["base_revision"]==prev["receipt"]["revision"],"base")
            changed={k for k in set(b)|set(prev["brief"]) if b.get(k)!=prev["brief"].get(k)}
            expected=({"date"} if key=="artjobs" and i==3 else
                      {"date","place"} if key=="artlecture" and i==2 else {"art_id"})
            check(changed==expected,"unexpected field changes")
            check((layout["image_sha256"]!=prev["image"])==("art_id" in expected),"image change")
            if "art_id" in expected:
                check(layout["source"]==prev["facts"],"facts changed on swap")
            if key=="artlecture" and i==3:
                check(layout["image_sha256"]==results[0]["image"],"restore")
        turn=2 if key=="artpick" and i else i if key in ART or key=="lesson" else 0
        answer = unquote(metrics["answers"][turn])
        for item in receipt["exports"]:
            path = session/item["path"]
            check(path.resolve().is_relative_to(session.resolve()),"export path")
            url = '/mnt/user-data/outputs/'+path.relative_to(out).as_posix()
            check(url in answer,"link " + url)
            pos = 1 if path.suffix=='.png' else 2
            check(digest(path)==item["sha256"]==record["digests"][pos]==receipt["sha256"][item["source"]],"export digest")
            with Image.open(path) as im:
                check(list(im.size)==receipt["pixels"]==record["pixels"],"size")
                im.verify()
        results.append(dict(brief=b,session=session,receipt=receipt,image=layout["image_sha256"],facts=layout["source"]))
    if key in JOBS:
        check(joblist==JOBS[key].split(),"job sequence")
    if key=="artjobs":
        check([r["brief"].get("art_id") for r in results[1:]]==["sc02_07","sc01_04","sc01_04"],"team and bridge")
    if key=="artlecture":
        check(results[1]["brief"].get("art_id")=="sc05_13","tiered classroom")
    if key=="artpick":
        # Compare actual pixels for the requested second tile, independently of filenames.
        preview=next(p for p in out.glob("choices_*.jpg") if p.name in metrics["answers"][1])
        final=next(f["path"] for f in results[-1]["receipt"]["exports"] if f["path"].endswith(".png"))
        with Image.open(preview) as sheet, Image.open(out/final) as im:
            w,h=im.size
            scale=min(375/w,465/h)
            tw,th=round(w*scale),round(h*scale)
            tile=sheet.crop((36+tw,18,36+tw*2,18+th))
            size=(90,120)
            diff=ImageChops.difference(tile.convert("RGB").resize(size),im.convert("RGB").resize(size))
            check(max(ImageStat.Stat(diff).mean)<8,"preview position 2")
    return results

if __name__=="__main__":
    root=ROOT/"workspace/employee"/sys.argv[1]
    failures=[]
    for key in sys.argv[2:] or CASES:
        try:
            result=verify(root/key,key)
            print(key, "OK",len(result))
        except (ValueError, KeyError, IndexError, OSError, TypeError) as exc:
            print(key,"FAIL",exc)
            failures.append(key)
    sys.exit(bool(failures))
