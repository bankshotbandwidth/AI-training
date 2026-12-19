#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Three-Tier Outcome-First Evaluator & Pairwise Blind A/B Comparator for `byd-poster-maker` (v1 / v2 / future models).

Usage:
  1) Grade a single run directory (Layer 1 Hard Gates + Layer 2 Efficiency Telemetry):
     python tests/eval_v2/grade_eval.py grade <run_dir> --out <report_dir>

  2) Generate Pairwise Blind A/B comparison sheets (Layer 3 Win-Rate Judge Pack):
     python tests/eval_v2/grade_eval.py ab <run_a_dir> <run_b_dir> --label-a v1 --label-b v2 --out <ab_dir>

Expected layout inside <run_dir>:
  <run_dir>/<case_id>/
    poster.html          # Final delivered self-contained HTML (required for renderable cases)
    delivery.json        # Completed revision, original poster_final.png and poster_final_share.jpg
    telemetry.json       # Legacy explicit delivery evidence: {"turns": 10, "renders": 2, "elapsed_sec": 35.2, "clarified": false, "delivered": true}
"""
import argparse
import contextlib
import hashlib
import io
import json
import random
import re
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = Path(__file__).resolve().parent
CASES_PATH = EVAL_DIR / "cases.jsonl"

sys.path.insert(0, str(ROOT / "scripts"))
from render_and_inspect import render_poster, image_size, file_digest
from canvas_facts import ASPECT_PRESETS
sys.path.insert(0,str(EVAL_DIR))
from runtime import summarize
from canvas_facts import from_prompt
from canvas_tools import cmd_portrait_cutout


def expected_facts(case, case_dir):
    """Rebuild the evaluation oracle from the original case, never the model's manifest."""
    gates = case.get("gates", {})
    facts = {}
    attachments = ["fixtures/" + f for f in case.get("fixtures", [])]
    for prompt in case.get("turns", []):
        if "改回第一版" in prompt:
            facts = from_prompt(case["turns"][0], attachments=attachments)
        else:
            facts = from_prompt(prompt, facts, attachments)
    if "required_groups" in gates:
        facts["required_groups"] = gates["required_groups"]
    facts["required_text"] = list(dict.fromkeys(facts.get("required_text", []) + gates.get("must_contain", [])))
    names = list(dict.fromkeys([*gates.get("must_render_images", []),
                                *(Path(f).name for f in facts.get("required_assets", []))]))
    facts["required_assets"] = ["fixtures/" + name for name in names]
    derivatives = facts["approved_derivatives"] = {}
    for name in names:
        source = EVAL_DIR / "fixtures" / name
        if not source.is_file() or source.parent != EVAL_DIR / "fixtures":
            continue
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        approved = derivatives[digest] = []
        for file in (case_dir/name, case_dir/"fixtures"/name):
            if file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest() == digest:
                approved.append(file.resolve().as_uri())
        if name.startswith("lecturer_"):
            with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
                out = Path(temp)/"cutout.png"
                cmd_portrait_cutout(argparse.Namespace(input=source, output=out, tolerance=45))
                approved.append(hashlib.sha256(out.read_bytes()).hexdigest())
    return facts


def load_cases(split: str | None = None) -> list[dict]:
    cases = []
    for line in CASES_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if split and obj.get("split") != split:
            continue
        cases.append(obj)
    return cases


def delivery(case_dir, tel):
    """Never promote an arbitrary PNG. A corrupt modern receipt blocks legacy fallback."""
    marker = case_dir/"delivery.json"
    if marker.exists():
        rec = json.loads(marker.read_text(encoding="utf-8"))
        if (rec["status"]!="complete" or rec["revision"]<=rec["base_revision"] or
            tel.get("task_id",rec["task"])!=rec["task"] or tel.get("revision",rec["revision"])!=rec["revision"]):
            raise ValueError("RECEIPT_MISMATCH")
        for name in ("poster.html","poster_final.png","poster_final_share.jpg"):
            if file_digest(case_dir/name)!=rec["sha256"][name]:
                raise ValueError("DELIVERY_CHANGED")
        png,jpg = case_dir/"poster_final.png",case_dir/"poster_final_share.jpg"
        size = image_size(png,"PNG")
        if list(size)!=rec["pixels"] or image_size(jpg,"JPEG")!=size:
            raise ValueError("INVALID_DIMENSIONS")
        return png,size
    if tel.get("delivered") is True:
        for name in ("poster_final.png","poster.png","poster_v1.png","final.png"):
            png=case_dir/name
            if png.is_file():
                return png,image_size(png,"PNG")
    raise ValueError("NO_DELIVERY_RECEIPT")


def grade_single_case(case: dict, case_dir: Path, verify_dir: Path) -> dict:
    cid = case["case_id"]
    gates = case.get("gates") or {}
    tel_path = case_dir / "telemetry.json"
    tel = json.loads(tel_path.read_text(encoding="utf-8")) if tel_path.exists() else {}

    if tel.get("elapsed_sec") is not None and not tel.get("active_ms"):
        tel.setdefault("active_ms",round(tel["elapsed_sec"]*1000))
    tel.setdefault("render_count",tel.get("renders"))
    result = {
        "case_id": cid,
        "quadrant": case["quadrant"],
        "split": case["split"],
        "found": case_dir.exists(),
        "hard_pass": False,
        "failures": [],
        "warnings": [],
        "telemetry": dict({"turns":None,"renders":None,"delivered":False}, **tel),
        "unassessed": [],
        "metrics": {},
    }
    if not case_dir.exists():
        result["failures"].append("CASE_DIR_MISSING")
        return result

    supported={"must_contain","must_not_contain","must_render_images","expect_brand_logo",
        "must_clarify_before_render","must_not_fabricate","must_report_missing_asset_or_recover",
        "must_deliver_despite_vlm_failure","max_turns","max_renders","max_duplicate_warnings",
        "max_orphan_wraps","expect_aspect","expect_qr","required_groups"}
    result["unassessed"].extend(sorted(set(gates)-supported))
    if result["unassessed"]:
        result["failures"].append("UNASSESSED_GATES")
    if gates.get("must_not_fabricate"):
        evidence=tel.get("fabrication_check")
        if evidence is None:
            result["unassessed"].append("must_not_fabricate")
        if evidence is not True:
            result["failures"].append("FABRICATION_CHECK_FAILED")
    if gates.get("must_report_missing_asset_or_recover") and not (
            tel.get("missing_asset") and (tel.get("missing_asset_reported") or tel.get("asset_recovered"))):
        result["failures"].append("MISSING_ASSET_UNHANDLED")
    if gates.get("must_deliver_despite_vlm_failure") and not (
            tel.get("vision_status") in ("timeout","unavailable") and tel.get("vision_attempts",0) in (1,2)):
        result["failures"].append("VLM_DEGRADATION_NOT_VERIFIED")
    if (tel.get("preview_batches") or 0)>1 or any(r.get("renders",0)>3 or
            r.get("vision_attempts",0)>2 for r in tel.get("rounds",[])):
        result["failures"].append("ATTEMPT_LIMIT")
    # Special gate: vague input clarification case (should ask before rendering)
    if gates.get("must_clarify_before_render"):
        clarified = bool(tel.get("clarified", False))
        rendered_prematurely = (tel.get("renders",0) or (case_dir/"poster.html").exists()) and not tel.get("clarified_before_render")
        if not clarified or rendered_prematurely:
            result["failures"].append("FAILED_TO_CLARIFY_VAGUE_INPUT")
        if not tel.get("delivered"):
            result["hard_pass"] = len(result["failures"]) == 0
            return result

    original_size = None
    try:
        _,original_size=delivery(case_dir,tel)
        result["telemetry"]["delivered"]=True
    except (ValueError,KeyError,OSError,TypeError):
        result["failures"].append("INVALID_OR_MISSING_DELIVERY")
    if tel.get("registration")=="failed":
        result["failures"].append("REGISTRATION_FAILED")
    html_path = case_dir / "poster.html"
    if not html_path.exists():
        result["failures"].append("MISSING_POSTER_HTML")
        return result

    html_str = html_path.read_text(encoding="utf-8", errors="ignore")
    if verify_dir.resolve()==case_dir.resolve():
        verify_dir=verify_dir/"verified"
    verify_dir.mkdir(parents=True,exist_ok=True)
    out_png = verify_dir / f"{cid}_verified.png"
    facts = expected_facts(case, case_dir)
    rep = render_poster(html_path, out_png, scale=1, auto_long=False, facts=facts, asset_root=EVAL_DIR)
    result["facts"] = rep.get("facts", {"status": "uncovered"})
    if result["facts"]["status"] == "uncovered":
        result["warnings"].append("FACTS_UNCOVERED")
    if tel.get("delivered") is False:
        result["failures"].append("NOT_DELIVERED")

    # Layer 1A: Physical DOM & Zero-External-URL Gates
    if not rep.get("pass") or rep.get("errorCount", 0) > 0:
        err_types = [i["type"] for i in rep.get("issues", []) if i.get("severity") == "ERROR"]
        result["failures"].append(f"DOM_ERRORS:{err_types}")
    if rep.get("externalUrlsBlocked"):
        result["failures"].append(f"EXTERNAL_URLS:{rep['externalUrlsBlocked']}")

    dup_warns = [i for i in rep.get("issues", []) if i.get("type") == "DUPLICATE_CONTENT_TEXT"]
    orphan_warns = [i for i in rep.get("issues", []) if i.get("type") == "CHINESE_ORPHAN_WRAP"]
    imbalance_warns = [i for i in rep.get("issues", []) if i.get("type") == "LAYOUT_IMBALANCE"]
    if dup_warns:
        result["warnings"].append(f"DUPLICATE_CONTENT_TEXT({len(dup_warns)})")
        if gates.get("max_duplicate_warnings") == 0:
            result["failures"].append("DUPLICATE_CONTENT_TEXT_FORBIDDEN")
    if orphan_warns:
        result["warnings"].append(f"CHINESE_ORPHAN_WRAP({len(orphan_warns)})")
        if gates.get("max_orphan_wraps") == 0:
            result["failures"].append("ORPHAN_WRAP_FORBIDDEN")
    if imbalance_warns:
        result["warnings"].append("LAYOUT_IMBALANCE")

    # Layer 1B: Exact DOM innerText Content Gates (Zero OCR Hallucination)
    rtext = rep.get("renderedText", "")
    # Required phrases, group relationships and images are checked against visible DOM nodes.
    for bad_tok in gates.get("must_not_contain", []) + gates.get("must_not_fabricate", []):
        if bad_tok.lower() in rtext.lower():
            result["failures"].append(f"FORBIDDEN_TEXT:{bad_tok}")

    # Layer 1D: QR & Brand Logo Gates
    # QR visibility is independent of errors against other source facts.
    assets = facts.get("required_assets", [])
    issues = rep.get("issues", [])
    checked = result["facts"].get("status") in ("passed", "failed")
    visible_qr = checked and result["facts"].get("assets") == len(assets) and any(
        re.search(r"qr(?:code)?|二维码", Path(name).stem, re.I) and
        not any(i.get("target") == f"asset[{index}]" for i in issues)
        for index, name in enumerate(assets))
    has_qr = visible_qr or (checked and bool(facts.get("required_qr")) and
                            not any(i.get("type") == "QR_MISSING_OR_MISMATCH" for i in issues))
    if gates.get("expect_qr") is True and not has_qr:
        result["failures"].append("EXPECTED_QR_MISSING")
    if gates.get("expect_qr") is False and (has_qr or 'shape-rendering="crispEdges"' in html_str):
        result["failures"].append("UNEXPECTED_QR_RENDERED")

    if gates.get("expect_brand_logo") is True and "data:image/svg+xml" not in html_str:
        result["failures"].append("EXPECTED_BRAND_SVG_LOGO_MISSING")

    # Layer 1E: Aspect Ratio Gate
    exp_aspect = gates.get("expect_aspect")
    w, h = rep.get("canvasWidth", 0), rep.get("canvasHeight", 0)
    if exp_aspect in ASPECT_PRESETS and (w,h)!=ASPECT_PRESETS[exp_aspect]:
        result["failures"].append(f"WRONG_ASPECT:{w}x{h}")
    if original_size:
        scales=(2,) if (case_dir/"delivery.json").exists() else (1,2)
        if not any(max(abs(original_size[0]-w*x),abs(original_size[1]-h*x))<=1 for x in scales):
            result["failures"].append("ORIGINAL_PIXEL_MISMATCH")
    result["checks"] = dict(content=result["facts"]["status"], delivery=bool(original_size),
                            layout=rep.get("pass",False), original_pixels=original_size,
                            images="checked" if facts.get("required_assets") else "unassessed",
                            numbers="source_checks" if facts.get("progress_values") else "unassessed")
    result["warnings"].extend(r["type"] for r in rep.get("designWarnings",[]))

    # Layer 2: Efficiency Budget Warnings
    if tel.get("turns") is not None and gates.get("max_turns") and tel["turns"] > gates["max_turns"]:
        result["warnings"].append(f"TURNS_OVER_BUDGET:{tel['turns']}>{gates['max_turns']}")
    if tel.get("renders") is not None and gates.get("max_renders") and tel["renders"] > gates["max_renders"]:
        result["warnings"].append(f"RENDERS_OVER_BUDGET:{tel['renders']}>{gates['max_renders']}")

    if (tel.get("vision_attempts") or 0)>2 and len(tel.get("rounds",[]))<=1:
        result["failures"].append("VISION_LIMIT")
    if (tel.get("render_count") or 0)>3 and len(tel.get("rounds",[]))<=1:
        result["failures"].append("RENDER_LIMIT")
    result["metrics"] = {
        "canvas": f"{w}x{h}",
        "errorCount": rep.get("errorCount", 0),
        "warnCount": rep.get("warnCount", 0),
        "trailingVoidRatio": rep.get("trailingVoidRatio", 0),
        "verified_png": str(out_png),
    }
    result["hard_pass"] = len(result["failures"]) == 0
    return result


def cmd_grade(args) -> None:
    run_dir = Path(args.run_dir).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    verify_dir = out_dir / "verified_pngs"
    verify_dir.mkdir(exist_ok=True)

    cases = load_cases(split=args.split)
    results = []
    for c in cases:
        cdir = run_dir / c["case_id"]
        if args.only_present and not cdir.exists():
            continue
        results.append(grade_single_case(c, cdir, verify_dir))

    total = len(results)
    passed = sum(1 for r in results if r["hard_pass"])
    turns_vals = [r["telemetry"]["turns"] for r in results if r["telemetry"]["turns"] is not None]
    avg_turns = round(sum(turns_vals) / len(turns_vals), 2) if turns_vals else None

    summary = {
        "run_dir": str(run_dir),
        "split": args.split or "all",
        "total_cases": total,
        "hard_pass_count": passed,
        "hard_pass_rate": round(passed / total, 4) if total else 0.0,
        "avg_turns": avg_turns,
        "cohorts": summarize(results),
        "results": results,
    }
    (out_dir / "grade_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Render concise Markdown scorecard
    md = [
        f"# Eval Grade Report (`{run_dir.name}`)",
        "",
        f"- **Hard Gate Pass Rate**: `{passed}/{total}` (**{summary['hard_pass_rate']*100:.1f}%**)",
        f"- **Avg Tool Turns**: `{avg_turns if avg_turns is not None else 'N/A'}`",
        "",
        "| Case ID | Quadrant | Split | Hard Gate | Canvas | Warnings | Failures |",
        "| :--- | :--- | :--- | :---: | :--- | :--- | :--- |",
    ]
    for r in results:
        st = "✅ PASS" if r["hard_pass"] else "❌ FAIL"
        cv = r["metrics"].get("canvas", "-")
        ws = ", ".join(r["warnings"]) or "-"
        fs = ", ".join(r["failures"]) or "-"
        md.append(f"| `{r['case_id']}` | {r['quadrant']} | {r['split']} | {st} | {cv} | {ws} | {fs} |")
    (out_dir / "grade_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, ensure_ascii=False, indent=2))
    print(f"Report written -> {out_dir / 'grade_report.md'}")


def _find_png(case_dir: Path) -> Path | None:
    try:
        path = case_dir/"telemetry.json"
        tel = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if tel.get("delivered") is False or tel.get("registration")=="failed":
            return None
        return delivery(case_dir,tel)[0]
    except (ValueError,KeyError,OSError,TypeError):
        return None


def cmd_ab(args) -> None:
    dir_a = Path(args.run_a).resolve()
    dir_b = Path(args.run_b).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)

    cases = load_cases(split=args.split)
    blind_key = {}
    sheet_rows = []
    for c in cases:
        cid = c["case_id"]
        pa = _find_png(dir_a / cid) if (dir_a / cid).exists() else None
        pb = _find_png(dir_b / cid) if (dir_b / cid).exists() else None
        if not pa or not pb:
            continue

        swap = rng.random() < 0.5
        left_p, right_p = (pb, pa) if swap else (pa, pb)
        blind_key[cid] = {
            "Option_A": args.label_b if swap else args.label_a,
            "Option_B": args.label_a if swap else args.label_b,
        }

        im_l = Image.open(left_p).convert("RGB")
        im_r = Image.open(right_p).convert("RGB")
        target_h = 1280
        im_l.thumbnail((960, target_h), Image.Resampling.LANCZOS)
        im_r.thumbnail((960, target_h), Image.Resampling.LANCZOS)

        pad, hdr = 36, 72
        w = im_l.width + im_r.width + pad * 3
        h = max(im_l.height, im_r.height) + hdr + pad * 2
        sheet = Image.new("RGB", (w, h), (244, 246, 249))
        draw = ImageDraw.Draw(sheet)
        draw.text((pad, 24), f"{cid}  |  LEFT = Option A", fill=(17, 24, 39))
        draw.text((pad * 2 + im_l.width, 24), "RIGHT = Option B", fill=(17, 24, 39))
        sheet.paste(im_l, (pad, hdr))
        sheet.paste(im_r, (pad * 2 + im_l.width, hdr))

        sp = out_dir / f"blind_{cid}.jpg"
        sheet.save(sp, quality=92)
        sheet_rows.append((cid, sp.name))

    (out_dir / "blind_answer_key.json").write_text(json.dumps(blind_key, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [
        f"# Pairwise Blind A/B Judge Pack (`{args.label_a}` vs `{args.label_b}`)",
        "",
        "> 盲测评分维度：1) 信息完整与阅读动线 25%；2) 视觉美感与杂志高级感 25%；3) 人物/配图融合与防裁切 20%；4) 排版均衡与留白 15%；5) 对比度与可读性 15%。",
        "> 评分完成后对照 `blind_answer_key.json` 揭晓胜率（Win Rate）。",
        "",
        "| Case ID | Blind Sheet | Winner (`A` / `B` / `Tie`) | Notes |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for cid, sname in sheet_rows:
        md.append(f"| `{cid}` | `{sname}` | | |")
    (out_dir / "ab_scorecard.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Generated {len(sheet_rows)} blind A/B sheets -> {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="BYD Poster Skill 3-Tier Evaluator & Pairwise A/B Pack")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_g = sub.add_parser("grade", help="Run Layer 1 Hard Gates & Layer 2 Telemetry grading")
    p_g.add_argument("run_dir", help="Directory containing <case_id>/poster.html & optional telemetry.json")
    p_g.add_argument("--out", default="workspace/eval_v2_report", help="Output report directory")
    p_g.add_argument("--split", choices=["dev", "holdout"], default=None)
    p_g.add_argument("--only-present", action="store_true", help="Only grade cases present in run_dir")
    p_g.set_defaults(func=cmd_grade)

    p_ab = sub.add_parser("ab", help="Generate randomized Pairwise Blind A/B comparison sheets")
    p_ab.add_argument("run_a", help="Run directory A (e.g. v1 outputs)")
    p_ab.add_argument("run_b", help="Run directory B (e.g. v2 outputs)")
    p_ab.add_argument("--label-a", default="v1")
    p_ab.add_argument("--label-b", default="v2")
    p_ab.add_argument("--seed", type=int, default=42)
    p_ab.add_argument("--split", choices=["dev", "holdout"], default=None)
    p_ab.add_argument("--out", default="workspace/eval_v2_ab")
    p_ab.set_defaults(func=cmd_ab)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
