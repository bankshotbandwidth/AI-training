"""Build an offline candidate from the existing release allowlist. No overwrite of dist."""
from pathlib import Path
import tempfile
import hashlib, json, re, sys, subprocess, zipfile
import os
def main():
    env={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ("API_KEY","SECRET","TOKEN","ALIYUN"))}
    env.update(PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1")
    root = Path.cwd()
    work = root / "workspace/v4"
    work.mkdir(parents=True,exist_ok=True)
    sandbox = Path(tempfile.mkdtemp(dir=work,prefix="clean 离线 "))
    out = work / "byd-poster-maker-v4-offline-test.zip"
    clean = sandbox / "final clean" / "byd-poster-maker-v3"
    session = sandbox / "final session"
    with zipfile.ZipFile("dist/byd-poster-maker-v3.zip") as src, zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as dest:
        for file in src.namelist()+["byd-poster-maker-v3/scripts/canvas_facts.py"]:
            rel = Path(file).relative_to("byd-poster-maker-v3")
            assert not rel.is_absolute() and ".." not in rel.parts
            assert rel.parts[0] in ("assets", "references", "SKILL.md", "scripts")
            data=rel.read_bytes()
            if rel.suffix==".py":
                assert not re.search(rb'base64\.b64encode|\bopen\s*\(\s*(?:\w+_)?path\s*[,)]|\^\s*0x5412',data), str(rel)
            if rel.suffix in (".py",".md",".json"):
                assert not re.search(rb'sk-ws-|maas\.aliyuncs|/Users/|POSTER_ALIYUN',data), str(rel)
            if file.endswith("SKILL.md"):
                assert len(data)<7500 and b'license: Proprietary' in data
            dest.writestr(file, data)
    assert out.stat().st_size<100000000
    with zipfile.ZipFile(out) as z:
        print("zip",out.stat().st_size,len(z.namelist()),hashlib.sha256(out.read_bytes()).hexdigest())
        assert z.testzip() is None
        z.extractall(clean.parent)
    assert all((clean/"assets"/"pickers"/f).is_file() for f in ("recipes_sheet.jpg","palettes_sheet.jpg"))
    def run(script,*args):
        res=subprocess.run([sys.executable, "scripts/"+script+".py", *args], cwd=clean,env=env, capture_output=True, text=True,encoding="utf-8")
        assert res.returncode==0, (res.stderr[:500],res.stdout[:300])
        return json.loads(res.stdout)
    brief=json.loads((root/"references/brief-example.json").read_text(encoding="utf-8"))["archetype_example"]
    brief["items"].append(dict(time="11:00",title="合影留念",desc="在起点集合拍摄集体照"))
    (sandbox/"brief.json").write_text(json.dumps(brief),encoding="utf-8")
    picker=run("canvas_tools","prepare","picker","--session",session)
    assert len(picker["recipes"])==len(picker["palettes"])==12
    assets=run("canvas_tools","prepare","assets","--session",session,"--recipe","05","--mood","11","--scenario","03_event_agenda")
    assert len(assets["heroes"])==3
    report=run("multi_variant",sandbox/"brief.json",session/"variants","--hero-rows","2","--scale","1")
    assert report["all_pass"] and report["selectable_count"]==6
    print("previews", report["elapsed_ms"],report["browser_launches"],report["selectable_count"])
    chosen=report["variants"][2]
    r=run("patch_poster","init",session,chosen["brief_path"],"--scale","2")
    assert r["report"]["pass"] and r["report"]["agenda"]["matched"]==4
    print("Selected", r["report"]["pngWidth"], r["report"]["pngHeight"], r["report"]["agenda"])
    r=run("patch_poster","patch-text",session,"--set","items[0].time=08:20","--scale","1")
    assert r["report"]["pass"] and "08:20" in r["report"]["renderedText"]
    print("patch passed")
    from shutil import copyfile
    test = session/"通道 A"
    test.mkdir(exist_ok=True)
    copyfile(root/"tests/eval_v2/fixtures/prize_tumbler.jpg",test/"奖品 (1).jpg")
    facts = dict(required_groups=[dict(id="s1",keep=["12月8日","18:00–19:30","甲场"]),dict(id="s2",keep=["12月9日","18:00–19:30","乙场"])],required_assets=["奖品 (1).jpg"])
    (test/"facts.json").write_text(json.dumps(facts,ensure_ascii=False))
    body = """<meta charset="utf-8"><style>*{margin:0}.poster-canvas{width:1080px;height:1440px;font-size:32px} h1{font-size:80px}</style><div class="poster-canvas"><h1>场地安排</h1><p data-fact-shared="s1 s2">18:00-19:30</p><p data-fact-group="s1">12月8日 甲场</p><p data-fact-group="s2">12月9日 乙场</p><img style="width:200px;object-fit:contain" src="奖品 (1).jpg"></div>"""
    def inspect(markup):
        (test/"draft.html").write_text(markup)
        result = subprocess.run([sys.executable,"scripts/render_and_inspect.py",test/"draft.html",test/"poster_final.png","--jpg","--facts",test/"facts.json"],cwd=clean,env=env,capture_output=True,text=True)
        r=json.loads(result.stdout)
        print(result.returncode, r["facts"], [item["type"] for item in r["issues"]])
        return r["pass"]
    assert inspect(body)
    r=run("render_and_inspect",test/"draft.html",test/"candidate_1.png","--stage","1","0","--jpg","--facts",test/"facts.json")
    rec=test/r["record"]
    delivered=run("render_and_inspect","publish",rec)
    assert delivered["revision"]==1 and delivered==run("render_and_inspect","publish",rec)
    print("Offline receipt verified twice")
    previous = (test/"poster_final.png").read_bytes()
    assert not inspect(body.replace("甲场","丙场").replace("乙场","甲场").replace("丙场","乙场"))
    assert not inspect(body.replace("width:200px","display:none;width:200px"))
    assert (test/"poster_final.png").read_bytes() == previous

    def chart(name, kind, values, *args):
        path = test/(name+".svg")
        result=run("canvas_tools","chart","--type",kind,"--data",json.dumps([dict(label="指标"+str(i+1),value=v) for i,v in enumerate(values)]),*args,"-o",path)
        assert result["input_count"] == result["rendered_count"] == len(values)
        print(name, result["actual_type"],result["fallback_reason"],result["rendered_count"])
        return result, path.read_text()
    k, a = chart("five","kpi",[0,"0.01","99.99",100,80])
    assert k["actual_type"]=="kpi"
    s,b = chart("partial","donut",[30,20],"--mode","share")
    assert s["actual_type"]=="bar" and s["fallback_reason"]=="INCOMPLETE_SHARE"
    c,d = chart("count","donut",[30,20],"--mode","count","--unit","人")
    assert c["actual_type"]=="donut"
    n,e = chart("signed","radar",[-12,0,125])
    assert n["actual_type"]=="bar" and "-12%" in e
    (test/"sample.html").write_text('<meta charset="utf-8"><style>*{margin:0}.poster-canvas{width:1080px;padding:32px;box-sizing:border-box}</style><div class="poster-canvas">'+a+b+d+e+"</div>")
    r=run("render_and_inspect",test/"sample.html",test/"sample.png","--scale","1")
    assert r["pass"], r["issues"]
    print(r["pngWidth"],r["pngHeight"],r["issues"])
    print("ALL CLEAN CHECKS PASSED")


if __name__=="__main__":
    main()
