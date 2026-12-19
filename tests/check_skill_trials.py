"""Recheck local API trial outputs against input fixtures. Never invoke a model or publish files."""
import argparse
import json
import math
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from run_deepseek_1017 import ALIYUN_MODEL, skill_trials
from canvas_facts import ASPECT_PRESETS, bind_assets, check_facts, compact
from eval_v2.grade_eval import expected_facts
from color_extractor import _contrast_ratio
from render_and_inspect import DEFAULT_CHROME_ARGS, DOM_INSPECTOR_JS, find_local_browser


def min_chart_contrast(page):
    # Sample the computed text fill over solid CSS surfaces. Ignore gradients
    # and photos behind the first nearly opaque card. Inspect the PNG as well.
    pairs = page.evaluate(r"""() => {
      const rgb = css => (css.match(/[\d.]+/g)||[]).map(Number);
      const pairs = [];
      for (const el of document.querySelectorAll('[data-chart] svg [data-item-id] :is(text,tspan)')) {
        const fg = rgb(getComputedStyle(el).fill);
        for (let n=el; n; n=n.parentElement) {
          const bg = rgb(getComputedStyle(n).backgroundColor);
          if (bg.length>=3 && (bg[3]??1)>=.9) {
            if(fg.length>=3) pairs.push([fg.slice(0,3),bg.slice(0,3)]);
            break;
          }
        }
      }
      return pairs;
    }""")
    return min((_contrast_ratio(fg,bg) for fg,bg in pairs), default=0)


def check_chart(page, spec):
    # Read the actual SVG in the page, independent of metadata and tool return counts.
    groups = page.locator(".poster-canvas [data-chart] > svg [data-item-id]")
    rows = []
    for g in groups.all():
        labels = [compact(x) for x in g.locator("text").all_text_contents()]
        if any(label in labels for label, _ in spec["rows"]):
            rows.append((g, labels))
    if len(rows) != len(spec["rows"]):
        return False
    owners = set()
    for (group, labels), (label, value) in zip(rows, spec["rows"]):
        if label not in labels or value not in labels or not group.is_visible():
            return False
        owners.add(group.evaluate("el => el.closest('[data-chart]').dataset.chart"))
        if spec["type"] == "kpi":
            arcs = group.locator("circle[stroke-dasharray]")
            expected = float(value[:-1])/100
            if not expected and arcs.count() == 0:
                continue
            if not expected or arcs.count() != 1 or not math.isclose(ratio(arcs), expected):
                return False
        if spec["type"] == "bar":
            bars = group.locator("rect")
            if bars.count() != 2 or not math.isclose(
                    float(bars.last.get_attribute("width"))/float(bars.first.get_attribute("width")),
                    float(value[:-1])/100):
                return False
    if len(owners) != 1:
        return False
    if spec["type"] == "donut":
        svg = rows[0][0].locator("xpath=ancestor::*[local-name()='svg'][1]")
        arcs = svg.locator("circle[stroke-dasharray]").all()
        counts = [float(v[:-1]) for _,v in spec["rows"]]
        return len(arcs) == len(counts) and all(
            math.isclose(ratio(arc), n/sum(counts)) for arc,n in zip(arcs,counts))
    return True


def ratio(arc):
    return float(arc.get_attribute("stroke-dasharray").split()[0]) / (math.tau * float(arc.get_attribute("r")))


def check_case(browser, folder, case):
    log = json.loads((folder/"telemetry.json").read_text(encoding="utf-8"))
    last = log["rounds"][-1]
    events = log["events"]
    result = dict(case=case["case_id"], status=log["status"], turns=log["turns"],
                  errors=sum(e["status"]=="error" for e in events), renders=log["renders"],
                  seconds=log["elapsed_sec"], vision=last["vision"], passed=False)
    if not (log["status"] == "DELIVERED" and log["delivered"] and last["delivered"]
            and log.get("source") == "api" and log["endpoint"] == "aliyun"
            and log["returned_model"] == ALIYUN_MODEL and log["verified_turns"] == log["turns"]
            and last["vision"] == "sent_to_verified_model" and last.get("picker_confirmed")):
        return result
    png = folder/"poster_final.png"
    with Image.open(png) as im:
        result["pixels"] = list(im.size)
        im.verify()
    with Image.open(folder/"poster_final_share.jpg") as jpg:
        jpg.verify()
    rev = last["revision"]
    doc = folder/"poster.html"
    if (result["pixels"] != [last["pngWidth"], last["pngHeight"]]
            or png.read_bytes() != (folder/f"candidate_{rev}.png").read_bytes()
            or doc.read_bytes() != (folder/f"draft_v{rev}.html").read_bytes()):
        return result
    page = browser.new_page(viewport={"width":1200, "height":2160}, java_script_enabled=False)
    try:
        page.route("**/*", lambda r: r.continue_() if r.request.url == doc.as_uri() else r.abort())
        page.goto(doc.as_uri())
        page.evaluate("document.fonts.ready")
        spec = case["check"]
        # Recreate assets from fixtures, including independently cut out portraits.
        # A matching filename or a digest written by the generator is insufficient.
        assets = spec.get("required_assets", [])
        oracle = expected_facts(dict(case, gates={"must_render_images": [Path(a).name for a in assets]}), folder)
        approved = oracle["approved_derivatives"]
        for name in assets:
            file = folder / name
            if not file.is_file() or file.read_bytes() != (Path(__file__).parent/"eval_v2"/name).read_bytes():
                return result
        spec = dict(spec, asset_labels=oracle.get("asset_labels",{}))
        result["facts"], issues = check_facts(page, spec, bind_assets(spec, folder, approved))
        if issues:
            result["issues"] = [issue["target"] for issue in issues]
        if spec.get("aspect"):
            w,h = ASPECT_PRESETS[spec["aspect"]]
            if result["pixels"][0] * h != result["pixels"][1] * w:
                return result
        specs = case.get("charts", [])
        result["charts"] = [check_chart(page, spec) for spec in specs]
        svgs = page.locator(".poster-canvas [data-chart] > svg")
        result["passed"] = not issues and svgs.count() == len(specs) and all(result["charts"])
        if len(assets)>1:
            warnings = page.evaluate(DOM_INSPECTOR_JS)["designWarnings"]
            result["photo_warnings"] = [w for w in warnings if w["type"]=="PHOTO_OVERLAP"]
        if specs:
            contrast = min_chart_contrast(page)
            result["min_text_contrast"] = round(contrast, 2)
            size = page.evaluate("""() => Math.min(...[...document.querySelectorAll(
              '[data-chart] svg [data-item-id] :is(text,tspan)')].map(el=>{
                const m=el.getScreenCTM();
                return parseFloat(getComputedStyle(el).fontSize)*Math.hypot(m.c,m.d);
              }))""")
            result["min_font_px"] = round(size,2) if math.isfinite(size) else None
            result["passed"] &= contrast >= 4.5 and math.isfinite(size) and size >= 13
    finally:
        page.close()
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=find_local_browser(), args=DEFAULT_CHROME_ARGS)
        results = []
        try:
            for case in skill_trials():
                folder = args.run.resolve()/case["case_id"]
                if (folder/"telemetry.json").exists():
                    result = check_case(browser, folder, case)
                    results.append(result)
                    print(json.dumps(result, ensure_ascii=False), flush=True)
        finally:
            browser.close()
    return 0 if results and all(row["passed"] for row in results) else 2


if __name__ == "__main__":
    raise SystemExit(main())
