"""Generate the future trial order without importing an API client. Optional offline measurements."""
from pathlib import Path
import hashlib
import json
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from canvas_tools import hero_candidates, CURATED_DIR
from canvas_facts import ASPECT_PRESETS

OUT=ROOT/"workspace/v4"
DEV=[1,3,4,7,8,9,10,13,17,19,23,25]


def schedule():
    cases=[json.loads(line) for line in (ROOT/"tests/eval_v2/cases.jsonl").read_text(encoding="utf-8").splitlines()]
    plan=[]
    for repeat in range(3):
        for i,num in enumerate(DEV):
            row=next(r for r in cases if r["case_id"].startswith(f"C{num:02}_"))
            assert row["split"]=="dev"
            inputs=hashlib.sha256(json.dumps(row,sort_keys=True).encode())
            for fixture in row["fixtures"]:
                inputs.update((ROOT/"tests/eval_v2/fixtures"/fixture).read_bytes())
            for version in (["v3","candidate"] if (i+repeat)%2==0 else ["candidate","v3"]):
                plan.append(dict(order=len(plan)+1,case_id=row["case_id"],version=version,
                                 target="cold" if repeat==0 else "warm",repeat=repeat+1,
                                 input_sha256=inputs.hexdigest(),status="planned"))
    (OUT/"trial_order.json").write_text(json.dumps(plan,indent=2),encoding="utf-8")
    return len(plan)


def crop_test():
    rows=json.loads((CURATED_DIR/"manifest.json").read_text(encoding="utf-8"))["heroes"]
    by_id={r["id"]:r for r in rows}
    stats=[]
    for scenario,aspect in (("08_event_recruitment","9:16"),("05_training_promo","16:9"),("03_event_agenda","2.35:1")):
        start=time.perf_counter()
        choices=hero_candidates(scenario,aspect,"left")
        ms=round(1000*(time.perf_counter()-start),2)
        for item in choices:
            meta=by_id[item["id"]]["composition"]
            l,t,r,b=meta["focus"]
            w,h=meta["source"]
            sw,sh=ASPECT_PRESETS[aspect]
            ratio=sw*h/(sh*w)
            x=(1-min(1,ratio))/2
            y=(1-min(1,1/ratio))/2
            before=1-max(0,min(r,1-x)-max(l,x))*max(0,min(b,1-y)-max(t,y))/((r-l)*(b-t))
            assert item["loss"]<=before+.002
            stats.append(dict(aspect=aspect,id=item["id"],center=round(before,3),suggested=item["loss"],lookup_ms=ms))
    return stats


def previews():
    from multi_variant import generate_three_variants
    from render_and_inspect import browser_batch
    brief=json.loads((ROOT/"references/brief-example.json").read_text(encoding="utf-8"))["archetype_example"]
    brief["items"].append(dict(time="11:00",title="合影留念",desc="在起点集合拍摄集体照"))
    brief["hero_path"]=str(ROOT/brief["hero_path"])
    measures=[]
    fingerprints=[]
    for scale in (1,2):
        batch=generate_three_variants(brief,OUT/f"preview_{scale}",hero_rows=2,scale=scale)
        assert batch["all_pass"] and batch["selectable_count"]==6
        measures.append(dict(scale=scale,elapsed_ms=batch["elapsed_ms"],attempts=batch["preview_count"],
                             browsers=batch["browser_launches"],peak_container_memory=None))
        layouts=[]
        with browser_batch() as browser:
            for item in batch["variants"]:
                page=browser.new_page(viewport=dict(width=1080,height=1920),device_scale_factor=scale)
                page.goto(Path(item["html_path"]).as_uri())
                page.evaluate("document.fonts.ready")
                layouts.append(page.evaluate("""() => {
                    const walks=document.createTreeWalker(document.querySelector('.poster-canvas'),NodeFilter.SHOW_TEXT);
                    const lines=[];let n;
                    while (n=walks.nextNode()){
                        if(!n.textContent.trim())continue;
                        const r=document.createRange();r.selectNodeContents(n);
                        lines.push([n.textContent,...[...r.getClientRects()].map(b=>[b.x,b.y,b.width,b.height].map(Math.round))]);
                    }
                    return lines;
                }"""))
                page.close()
        fingerprints.append(layouts)
    assert fingerprints[0]==fingerprints[1],"Scaled preview changed text layout"
    return measures


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    data=dict(planned=schedule(),crop_proxy=crop_test())
    if "--previews" in sys.argv:
        data.update(previews=previews(),same_lines=True)
    (OUT/"measurements.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    print(data)
