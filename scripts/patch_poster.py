#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stateful Multi-Turn Poster Patch Engine (poster_state.json).
Ensures that when users ask for small edits ("改个时间", "换比亚迪红", "去掉二维码"),
the layout, theme, and locked hero image NEVER drift or regenerate unnecessarily.
"""
import argparse
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_template import render_state_to_html
from render_and_inspect import render_poster
from brand_vi import get_brand_palette, list_available_brands

THEME_PRESETS = {
    "byd_swiss_red": {"bg": "#F3F1EC", "surface": "#FFFFFF", "ink": "#111315", "muted": "#4B5058", "accent": "#D61F2C"},
    "byd_tech_dark": {"bg": "#070A12", "surface": "rgba(15,23,42,0.84)", "ink": "#F8FAFC", "muted": "#94A3B8", "accent": "#00E5FF"},
    "byd_security_amber": {"bg": "#0B1320", "surface": "#131F33", "ink": "#F8FAFC", "muted": "#B6C2D4", "accent": "#FFB800"},
    "byd_ceremony_gold": {"bg": "#0E0D0B", "surface": "rgba(229,195,132,0.05)", "ink": "#F5EFE6", "muted": "#C8BEA8", "accent": "#E5C384"},
}


def _set_by_path(obj: dict, path: str, value):
    """Supports dot + bracket index paths like 'content.title' or 'content.list_items[0].time'."""
    tokens = re.findall(r"[^.\[\]]+|\[\d+\]", path)
    cur = obj
    for idx, tok in enumerate(tokens[:-1]):
        nxt = tokens[idx + 1]
        if tok.startswith("["):
            cur = cur[int(tok[1:-1])]
        else:
            if tok not in cur or cur[tok] is None:
                cur[tok] = [] if nxt.startswith("[") else {}
            cur = cur[tok]
    last = tokens[-1]
    if last.startswith("["):
        cur[int(last[1:-1])] = value
    else:
        cur[last] = value


def render_session(session_dir: Path, state: dict, scale: int = 2, auto_long: bool = True) -> dict:
    session_dir.mkdir(parents=True, exist_ok=True)
    history = state.setdefault("render_history", [])
    rev = len(history) + 1

    # Save revision snapshot for rollback
    snap_dir = session_dir / "snapshots"
    snap_dir.mkdir(exist_ok=True)
    (snap_dir / f"state_v{rev}.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    html_path = session_dir / "poster.html"
    png_path = session_dir / f"poster_v{rev}.png"

    html_content = render_state_to_html(state)
    html_path.write_text(html_content, encoding="utf-8")

    report = render_poster(html_path, png_path, scale=scale, auto_long=auto_long)
    history.append({
        "rev": rev,
        "png": png_path.name,
        "pass": report["pass"],
        "errorCount": report["errorCount"],
        "warnCount": report["warnCount"],
    })
    (session_dir / "poster_state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"rev": rev, "html": str(html_path), "png": str(png_path), "report": report}


def patch_text(session_dir: Path, updates: dict[str, str], scale: int = 2) -> dict:
    state = json.loads((session_dir / "poster_state.json").read_text(encoding="utf-8"))
    # Lock visual assets explicitly during text patch
    state.setdefault("visual_assets", {})["hero_locked"] = True
    for k, v in updates.items():
        _set_by_path(state, k, v)
    return render_session(session_dir, state, scale=scale)


def patch_style(
    session_dir: Path,
    preset: str | None = None,
    tokens: dict | None = None,
    brand: str | None = None,
    brand_logo: bool | None = None,
    scale: int = 2,
) -> dict:
    state = json.loads((session_dir / "poster_state.json").read_text(encoding="utf-8"))
    va = state.setdefault("visual_assets", {})
    tt = va.setdefault("theme_tokens", {})
    if preset and preset in THEME_PRESETS:
        tt.update(copy.deepcopy(THEME_PRESETS[preset]))
    if brand:
        br = state.setdefault("brand", {})
        br["brand_id"] = brand
        br["use_brand_palette"] = True
        bp = get_brand_palette(brand, dark=False)
        if bp:
            for k in ("bg", "surface", "ink", "muted", "accent", "accent2"):
                if bp.get(k):
                    tt[k] = bp[k]
    if brand_logo is not None:
        br = state.setdefault("brand", {})
        br["use_brand_logo"] = bool(brand_logo)
    if tokens:
        tt.update({k: v for k, v in tokens.items() if v})
    return render_session(session_dir, state, scale=scale)


def patch_qr(session_dir: Path, enabled: bool, source_type: str = "url", value: str = "", caption: str = "扫码查看", scale: int = 2) -> dict:
    state = json.loads((session_dir / "poster_state.json").read_text(encoding="utf-8"))
    state["qrcode"] = {
        "enabled": enabled,
        "source_type": source_type if enabled else "none",
        "value": value if enabled else "",
        "caption": caption if enabled else "",
    }
    return render_session(session_dir, state, scale=scale)


def rollback_session(session_dir: Path, target_rev: int | None = None, scale: int = 2) -> dict:
    state = json.loads((session_dir / "poster_state.json").read_text(encoding="utf-8"))
    hist = state.get("render_history") or []
    if len(hist) < 2 and target_rev is None:
        raise ValueError("No previous revision available to rollback")
    rev = target_rev if target_rev is not None else hist[-2]["rev"]
    snap_path = session_dir / "snapshots" / f"state_v{rev}.json"
    restored = json.loads(snap_path.read_text(encoding="utf-8"))
    restored["render_history"] = hist
    return render_session(session_dir, restored, scale=scale)


def main():
    parser = argparse.ArgumentParser(description="Stateful Multi-Turn Poster Patch Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("session_dir", type=Path)
    p_init.add_argument("state_json", type=Path)
    p_init.add_argument("--scale", type=int, default=2)

    p_txt = sub.add_parser("patch-text")
    p_txt.add_argument("session_dir", type=Path)
    p_txt.add_argument("--set", action="append", required=True, help="key=value pairs, e.g. content.title=新标题")
    p_txt.add_argument("--scale", type=int, default=2)

    p_sty = sub.add_parser("patch-style")
    p_sty.add_argument("session_dir", type=Path)
    p_sty.add_argument("--preset", choices=list(THEME_PRESETS.keys()))
    p_sty.add_argument("--brand", choices=list_available_brands(), help="Opt-in official brand VI palette")
    p_sty.add_argument("--brand-logo", action="store_true", help="Enable opt-in official SVG brand logo")
    p_sty.add_argument("--no-brand-logo", action="store_true", help="Disable SVG brand logo (fallback to text)")
    p_sty.add_argument("--accent")
    p_sty.add_argument("--bg")
    p_sty.add_argument("--scale", type=int, default=2)

    p_qr = sub.add_parser("patch-qr")
    p_qr.add_argument("session_dir", type=Path)
    p_qr.add_argument("--enable", action="store_true")
    p_qr.add_argument("--disable", action="store_true")
    p_qr.add_argument("--url", default="")
    p_qr.add_argument("--caption", default="扫码查看")
    p_qr.add_argument("--scale", type=int, default=2)

    p_rb = sub.add_parser("rollback")
    p_rb.add_argument("session_dir", type=Path)
    p_rb.add_argument("--rev", type=int, default=None)
    p_rb.add_argument("--scale", type=int, default=2)

    args = parser.parse_args()
    if args.cmd == "init":
        st = json.loads(args.state_json.read_text(encoding="utf-8"))
        res = render_session(args.session_dir, st, scale=args.scale)
    elif args.cmd == "patch-text":
        kv = dict(item.split("=", 1) for item in args.set)
        res = patch_text(args.session_dir, kv, scale=args.scale)
    elif args.cmd == "patch-style":
        bl = True if args.brand_logo else (False if args.no_brand_logo else None)
        res = patch_style(
            args.session_dir,
            preset=args.preset,
            tokens={"accent": args.accent, "bg": args.bg},
            brand=args.brand,
            brand_logo=bl,
            scale=args.scale,
        )
    elif args.cmd == "patch-qr":
        res = patch_qr(args.session_dir, enabled=bool(args.enable and not args.disable), value=args.url, caption=args.caption, scale=args.scale)
    elif args.cmd == "rollback":
        res = rollback_session(args.session_dir, target_rev=args.rev, scale=args.scale)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
