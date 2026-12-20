"""Build and smoke-test the V4 offline package. Only --candidate updates dist."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from package_security import INSTALL, PackageError, preflight, verify_archive


def build(root, *, candidate=False, check_only=False):
    if not __debug__:
        raise PackageError("Python optimization disables smoke checks. Run without -O.")
    checked = preflight(root)
    print("Security preflight passed:", len(checked), "files", flush=True)
    if check_only:
        return
    work = root / "workspace/v4"
    work.mkdir(parents=True, exist_ok=True)
    out = (root / "dist/byd-poster-maker-v4-candidate.zip" if candidate
           else work / "byd-poster-maker-v4-offline-test.zip")
    if out.is_symlink() or out.parent.resolve() != out.parent:
        raise PackageError("INVALID_OUTPUT")
    with tempfile.TemporaryDirectory(dir=out.parent) as staging:
        archive = Path(staging) / out.name
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as dest:
            for name, data in checked.items():
                dest.writestr(name, data)
        verify_archive(archive, checked)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory(dir=work, prefix="clean 离线 ") as temp:
            sandbox = Path(temp)
            with zipfile.ZipFile(archive) as z:
                z.extractall(sandbox / "final clean")
            smoke_test(root, sandbox)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
            raise PackageError("ARCHIVE_CHANGED")
        archive.replace(out)
    print("Verified", out.name, out.stat().st_size, "bytes", len(checked), "files", digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-only", action="store_true", help="scan sources without writing a ZIP")
    mode.add_argument("--candidate", action="store_true", help="replace the V4 candidate after all checks")
    args = parser.parse_args()
    try:
        build(Path(__file__).resolve().parents[1], candidate=args.candidate, check_only=args.check_only)
    except PackageError as error:
        sys.exit(f"Packaging blocked: {error}")


def smoke_test(root, sandbox):
    clean = sandbox / "final clean" / INSTALL
    session = sandbox / "final session"
    env={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ("API_KEY","SECRET","TOKEN","ALIYUN"))}
    env.update(PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1")
    assert all((clean/"assets"/"pickers"/f).is_file() for f in ("recipes_sheet.jpg","palettes_sheet.jpg"))
    def run(script,*args):
        res=subprocess.run([sys.executable, "scripts/"+script+".py", *args], cwd=clean,env=env, capture_output=True, text=True,encoding="utf-8")
        assert res.returncode==0, (res.stderr[:500],res.stdout[:300])
        return json.loads(res.stdout)
    office=sandbox/"内部招聘"
    office.mkdir()
    example=json.loads((clean/"assets/editions/internal/design.json").read_text())["sample"]
    example.update(edition="blue",phone="000 0000 0000",qr="https://example.org/jobs",qr_label="扫码报名")
    (office/"brief.json").write_text(json.dumps(example))
    new=run("studio","render",office)
    assert new["pass"] and not (office/"delivery.json").exists()
    first=run("studio","publish",office,new["record"])
    assert first==run("studio","publish",office,new["record"])
    (office/"patch.json").write_text(json.dumps(dict(phone="000 0000 0001")))
    edited=run("studio","patch",office,"--base","1")
    assert edited["pass"]
    second=run("studio","publish",office,edited["record"])
    assert second["revision"]==2 and len(second["exports"])==2
    state=json.loads((office/"poster_state.json").read_text())["layout"]
    choices=run("studio","options",office,"--query","跨海大桥","--base","2")
    assert choices["choices"][0]["id"]=="sc01_04"
    swapped=run("studio","swap",office,"--base","2","--id","sc01_04")
    assert swapped["pass"] and swapped["art_id"]=="sc01_04"
    third=run("studio","publish",office,swapped["record"])
    current=json.loads((office/"poster_state.json").read_text())["layout"]
    assert current["brief"]==dict(state["brief"],art_id="sc01_04")
    assert current["inset_sha256"]==state["inset_sha256"] and current["image_sha256"]!=state["image_sha256"]
    for receipt in (first,second,third):
        for item in receipt["exports"]:
            assert hashlib.sha256((office/item["path"]).read_bytes()).hexdigest()==item["sha256"]
    print("Internal hiring render, patch, search, swap, publish and verified exports passed")
    brief=json.loads((root/"references/brief-example.json").read_text(encoding="utf-8"))["archetype_example"]
    brief["items"].append(dict(time="11:00",title="合影留念",desc="在起点集合拍摄集体照"))
    (sandbox/"brief.json").write_text(json.dumps(brief),encoding="utf-8")
    picker=run("canvas_tools","prepare","picker","--session",session)
    assert len(picker["recipes"])==len(picker["palettes"])==12
    assets=run("canvas_tools","prepare","assets","--session",session,"--recipe","05","--mood","11","--scenario","03_event_agenda")
    assert len(assets["heroes"])==3
    controlled=sandbox/"controlled"
    controlled.mkdir()
    (controlled/"facts.json").write_text(json.dumps(dict(required_text=["图书室公告","暂停借阅"])))
    (controlled/"brief.json").write_text(json.dumps(dict(recipe="08",mood="02",aspect="3:4",
        title="图书室公告",items=["暂停借阅"])))
    draft=run("poster_layout",controlled,"--stage","1","0")
    assert draft["pass"] and draft["layout"]["route"]=="modules"
    assert not (controlled/"delivery.json").exists()
    receipt=run("render_and_inspect","publish",controlled/draft["record"])
    assert len(receipt["exports"])==2
    for item in receipt["exports"]:
        assert item["path"].startswith("exports/海报_图书室公告_")
        assert hashlib.sha256((controlled/item["path"]).read_bytes()).hexdigest()==item["sha256"]
    print("Controlled layout and named exports passed")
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
