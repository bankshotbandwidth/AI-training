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
    poster.png           # Optional pre-rendered PNG (re-verified via render_and_inspect.py)
    telemetry.json       # Optional: {"turns": 10, "renders": 2, "elapsed_sec": 35.2, "clarified": false, "delivered": true}
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = Path(__file__).resolve().parent
CASES_PATH = EVAL_DIR / "cases.jsonl"

sys.path.insert(0, str(ROOT / "scripts"))
from render_and_inspect import render_poster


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


def grade_single_case(case: dict, case_dir: Path, verify_dir: Path) -> dict:
    cid = case["case_id"]
    gates = case.get("gates") or {}
    tel_path = case_dir / "telemetry.json"
    tel = json.loads(tel_path.read_text(encoding="utf-8")) if tel_path.exists() else {}

    result = {
        "case_id": cid,
        "quadrant": case["quadrant"],
        "split": case["split"],
        "found": case_dir.exists(),
        "hard_pass": False,
        "failures": [],
        "warnings": [],
        "telemetry": {
            "turns": tel.get("turns"),
            "renders": tel.get("renders"),
            "elapsed_sec": tel.get("elapsed_sec"),
            "delivered": tel.get("delivered", (case_dir / "poster.png").exists() or (case_dir / "poster.html").exists()),
        },
        "metrics": {},
    }
    if not case_dir.exists():
        result["failures"].append("CASE_DIR_MISSING")
        return result

    # Special gate: vague input clarification case (should ask before rendering)
    if gates.get("must_clarify_before_render"):
        clarified = bool(tel.get("clarified", False))
        rendered_prematurely = (case_dir / "poster.html").exists() and not clarified
        if not clarified or rendered_prematurely:
            result["failures"].append("FAILED_TO_CLARIFY_VAGUE_INPUT")
        result["hard_pass"] = len(result["failures"]) == 0
        return result

    html_path = case_dir / "poster.html"
    if not html_path.exists():
        result["failures"].append("MISSING_POSTER_HTML")
        return result

    html_str = html_path.read_text(encoding="utf-8", errors="ignore")
    out_png = verify_dir / f"{cid}_verified.png"
    rep = render_poster(html_path, out_png, scale=1, auto_long=False)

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
    rtext_compact = re.sub(r"\s+", "", rtext).lower()
    for token in gates.get("must_contain", []):
        tok_norm = re.sub(r"\s+", "", token).lower()
        if tok_norm not in rtext_compact:
            result["failures"].append(f"MISSING_TEXT:{token}")
    for bad_tok in gates.get("must_not_contain", []):
        if bad_tok.lower() in rtext.lower():
            result["failures"].append(f"FORBIDDEN_TEXT:{bad_tok}")

    # Layer 1C: Uploaded Asset Presence Gate
    for img_name in gates.get("must_render_images", []):
        if img_name not in html_str:
            result["failures"].append(f"DECLARED_IMAGE_NOT_EMBEDDED:{img_name}")

    # Layer 1D: QR & Brand Logo Gates
    has_qr = ('shape-rendering="crispEdges"' in html_str) or ("qr_wechat_demo.png" in html_str) or ("qrcode" in html_str.lower() and "<svg" in html_str)
    if gates.get("expect_qr") is True and not has_qr:
        result["failures"].append("EXPECTED_QR_MISSING")
    if gates.get("expect_qr") is False and 'shape-rendering="crispEdges"' in html_str:
        result["failures"].append("UNEXPECTED_QR_RENDERED")

    if gates.get("expect_brand_logo") is True and "data:image/svg+xml" not in html_str:
        result["failures"].append("EXPECTED_BRAND_SVG_LOGO_MISSING")

    # Layer 1E: Aspect Ratio Gate
    exp_aspect = gates.get("expect_aspect")
    w, h = rep.get("canvasWidth", 0), rep.get("canvasHeight", 0)
    if exp_aspect == "16:9" and not (w >= 1600 and w > h):
        result["failures"].append(f"WRONG_ASPECT_16_9:{w}x{h}")
    if exp_aspect == "2.35:1" and not (w >= 1500 and w / max(1, h) >= 2.0):
        result["failures"].append(f"WRONG_ASPECT_235_1:{w}x{h}")

    # Layer 2: Efficiency Budget Warnings
    if tel.get("turns") is not None and gates.get("max_turns") and tel["turns"] > gates["max_turns"]:
        result["warnings"].append(f"TURNS_OVER_BUDGET:{tel['turns']}>{gates['max_turns']}")
    if tel.get("renders") is not None and gates.get("max_renders") and tel["renders"] > gates["max_renders"]:
        result["warnings"].append(f"RENDERS_OVER_BUDGET:{tel['renders']}>{gates['max_renders']}")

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
    for name in ("poster.png", "poster_v1.png", "final.png"):
        p = case_dir / name
        if p.exists():
            return p
    pngs = sorted(case_dir.glob("*.png"))
    return pngs[-1] if pngs else None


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
