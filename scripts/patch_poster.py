#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stateful Multi-Turn Poster Patch Engine (poster_state.json).
Supports ALL 3 rendering engines seamlessly without layout drift:
  - engine="archetype" : 6 gallery-grade composition archetypes (layout_archetypes.py) [DEFAULT PRIMARY]
  - engine="compose"   : Multi-aspect / auto-long / 10-block Lego engine (compose_blocks.py)
  - engine="template"  : Legacy/fallback parameterized template engine (render_template.py)

Ensures that when users ask for small edits ("改个时间", "换比亚迪红", "加腾势Logo", "去掉二维码"),
the active engine, archetype, theme, and locked hero image NEVER drift or revert.
"""
import argparse
import uuid
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_template import render_state_to_html
from compose_blocks import compose_blocks_to_html
from layout_archetypes import agenda_items, render_archetype_to_html
from render_and_inspect import publish_revision, render_poster
from brand_vi import get_brand_palette, list_available_brands

THEME_PRESETS = {
    "byd_swiss_red": {"bg": "#F3F1EC", "surface": "#FFFFFF", "ink": "#111315", "muted": "#4B5058", "accent": "#D61F2C"},
    "byd_tech_dark": {"bg": "#070A12", "surface": "rgba(15,23,42,0.84)", "ink": "#F8FAFC", "muted": "#94A3B8", "accent": "#00E5FF"},
    "byd_security_amber": {"bg": "#0B1320", "surface": "#131F33", "ink": "#F8FAFC", "muted": "#B6C2D4", "accent": "#FFB800"},
    "byd_ceremony_gold": {"bg": "#0E0D0B", "surface": "rgba(229,195,132,0.05)", "ink": "#F5EFE6", "muted": "#C8BEA8", "accent": "#E5C384"},
}


def _set_by_path(obj: dict, path: str, value):
    """Supports dot + bracket index paths like 'title', 'items[0].time', 'content.title'."""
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


def _detect_engine(state: dict) -> str:
    eng = str(state.get("engine") or "").strip().lower()
    if eng in ("archetype", "compose", "template"):
        return eng
    if state.get("archetype"):
        return "archetype"
    if isinstance(state.get("blocks"), list) and state["blocks"]:
        return "compose"
    return "template"


def _render_html_by_engine(state: dict) -> tuple[str, bool]:
    """Dispatch HTML generation to the active engine and return (html_str, auto_long)."""
    eng = _detect_engine(state)
    if eng == "archetype":
        return render_archetype_to_html(state, archetype=state.get("archetype")), False
    if eng == "compose":
        return compose_blocks_to_html(state), bool(state.get("auto_long", False))
    return render_state_to_html(state), True


def render_session(session_dir: Path, state: dict, scale: int = 2, auto_long: bool | None = None, *, restore=None) -> dict:
    session_dir.mkdir(parents=True, exist_ok=True)
    state = copy.deepcopy(state)
    history = state.setdefault("render_history", [])
    base = len(history)
    rev = base + 1
    eng = _detect_engine(state)
    agenda = agenda_items(state) if eng == "archetype" else None
    if restore:
        html_content = restore.read_text(encoding="utf-8")
        eng_auto_long = state.get("auto_long", eng == "template")
    else:
        html_content, eng_auto_long = _render_html_by_engine(state)
    folder = session_dir / "revisions" / uuid.uuid4().hex
    folder.mkdir(parents=True)
    html, png = folder/"poster.html", folder/"poster.png"
    html.write_text(html_content, encoding="utf-8")
    aspect = state.get("aspect_ratio") or state.get("aspect") or ("9:16" if eng=="archetype" else None)
    report = render_poster(html, png, scale=scale, export_jpg=True, aspect=aspect,
                           facts=state.get("facts"), asset_root=session_dir,
                           auto_long=eng_auto_long if auto_long is None else auto_long, agenda=agenda)
    (folder/"report.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    if not report["pass"]:
        return dict(rev=rev, engine=eng, html=str(html), png=None, report=report)
    snaps = session_dir/"snapshots"
    snaps.mkdir(exist_ok=True)
    legacy = session_dir/f"poster_v{rev}.png"
    history.append(dict(rev=rev, engine=eng, png=legacy.name, **{"pass":True},
                        errorCount=report["errorCount"], warnCount=report["warnCount"]))
    task = state.setdefault("task_id", uuid.uuid4().hex)
    state.update(revision=rev, base_revision=base, hard_pass=True, publish_state="complete")
    snap = folder/"state.json"
    snap.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    receipt=publish_revision(session_dir, task, rev, base, html, png, folder/"poster_share.jpg",
                     title=report.get("exportTitle",""),
                     extra={legacy:png, session_dir/"poster_state.json":snap,
                            snaps/f"state_v{rev}.json":snap, snaps/f"poster_v{rev}.html":html})
    return dict(rev=rev, engine=eng, html=str(session_dir/"poster.html"), png=str(legacy),
                exports=receipt["exports"], report=report)


def patch_text(session_dir: Path, updates: dict[str, str], scale: int = 2) -> dict:
    state = json.loads((session_dir / "poster_state.json").read_text(encoding="utf-8"))
    eng = _detect_engine(state)
    if eng == "template":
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
    archetype: str | None = None,
    scale: int = 2,
) -> dict:
    state = json.loads((session_dir / "poster_state.json").read_text(encoding="utf-8"))
    eng = _detect_engine(state)

    warnings: list[str] = []
    if archetype:
        if eng == "archetype":
            state["archetype"] = archetype
        else:
            msg = f"--archetype is only supported when engine='archetype' (current engine is '{eng}'); ignored."
            warnings.append(msg)
            print(f"[WARN] {msg}", file=sys.stderr)

    if eng == "template":
        va = state.setdefault("visual_assets", {})
        tt = va.setdefault("theme_tokens", {})
    else:
        tt = state.setdefault("theme_tokens", {})

    if preset and preset in THEME_PRESETS:
        tt.update(copy.deepcopy(THEME_PRESETS[preset]))
    if brand:
        if eng == "template":
            br = state.setdefault("brand", {})
            br["brand_id"] = brand
            br["use_brand_palette"] = True
            bp = get_brand_palette(brand, dark=False)
            if bp:
                for k in ("bg", "surface", "ink", "muted", "accent", "accent2"):
                    if bp.get(k):
                        tt[k] = bp[k]
        else:
            state["brand_id"] = brand
            state["use_brand_palette"] = True
            state["auto_palette"] = False
            bp = get_brand_palette(brand, dark=bool(state.get("brand_palette_dark", False)))
            if bp:
                tt.update({k: v for k, v in bp.items() if k in ("bg", "surface", "ink", "muted", "accent", "accent2", "border")})
    if brand_logo is not None:
        if eng == "template":
            state.setdefault("brand", {})["use_brand_logo"] = bool(brand_logo)
        else:
            state["use_brand_logo"] = bool(brand_logo)
    if tokens:
        tt.update({k: v for k, v in tokens.items() if v})
    res = render_session(session_dir, state, scale=scale)
    if warnings:
        res["warnings"] = warnings
    return res


def patch_qr(
    session_dir: Path,
    enabled: bool,
    source_type: str = "url",
    value: str = "",
    image_path: str = "",
    caption: str = "扫码查看",
    scale: int = 2,
) -> dict:
    state = json.loads((session_dir / "poster_state.json").read_text(encoding="utf-8"))
    eng = _detect_engine(state)
    eff_type = "image" if (enabled and image_path) else (source_type if enabled else "none")
    qr_obj = {
        "enabled": enabled,
        "source_type": eff_type,
        "value": (image_path if eff_type == "image" else value) if enabled else "",
        "image_path": image_path if (enabled and image_path) else "",
        "caption": caption if enabled else "",
    }
    if eng == "compose":
        for blk in (state.get("blocks") or []):
            if blk.get("type") == "footer":
                blk["qrcode"] = qr_obj
                break
    else:
        state["qrcode"] = qr_obj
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
    saved = session_dir/"snapshots"/f"poster_v{rev}.html"
    return render_session(session_dir, restored, scale=scale, restore=saved if saved.exists() else None)


def main():
    parser = argparse.ArgumentParser(description="Stateful Multi-Turn Poster Patch Engine (3-Engine Unified)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("session_dir", type=Path)
    p_init.add_argument("state_json", type=Path)
    p_init.add_argument("--scale", type=int, default=2)

    p_txt = sub.add_parser("patch-text")
    p_txt.add_argument("session_dir", type=Path)
    p_txt.add_argument("--set", action="append", required=True, help="key=value pairs, e.g. title=新标题 or items[0].time=15:00")
    p_txt.add_argument("--scale", type=int, default=2)

    p_sty = sub.add_parser("patch-style")
    p_sty.add_argument("session_dir", type=Path)
    p_sty.add_argument("--preset", choices=list(THEME_PRESETS.keys()))
    p_sty.add_argument("--brand", choices=list_available_brands(), help="Opt-in official brand VI palette")
    p_sty.add_argument("--brand-logo", action="store_true", help="Enable opt-in official SVG brand logo")
    p_sty.add_argument("--no-brand-logo", action="store_true", help="Disable SVG brand logo (fallback to text)")
    p_sty.add_argument("--archetype", default=None, help="Switch layout archetype (when engine=archetype)")
    p_sty.add_argument("--accent")
    p_sty.add_argument("--bg")
    p_sty.add_argument("--scale", type=int, default=2)

    p_qr = sub.add_parser("patch-qr")
    p_qr.add_argument("session_dir", type=Path)
    p_qr.add_argument("--enable", action="store_true")
    p_qr.add_argument("--disable", action="store_true")
    p_qr.add_argument("--url", default="")
    p_qr.add_argument("--image", default="", help="Local path to user-uploaded QR code image")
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
            archetype=args.archetype,
            scale=args.scale,
        )
    elif args.cmd == "patch-qr":
        res = patch_qr(
            args.session_dir,
            enabled=bool(args.enable and not args.disable),
            value=args.url,
            image_path=args.image,
            caption=args.caption,
            scale=args.scale,
        )
    elif args.cmd == "rollback":
        res = rollback_session(args.session_dir, target_rev=args.rev, scale=args.scale)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
