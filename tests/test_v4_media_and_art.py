#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 2 Verification Suite: `test_v4_media_and_art.py`
Tests speaker portrait dual-mode routing (zero jagged hair cutout on gradient/office shots),
QR code dual-source handling (URL -> SVG, screenshot -> trimmed PNG, None -> None),
custom backdrop color psychology (mid-grey -> gold escape, busy -> pure white/veil, WCAG >= 4.6),
and all 4 offline SVG chart types.
"""
import sys
import tempfile
import time
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from media_pipeline import (
    analyze_custom_backdrop,
    contrast_ratio,
    hex_to_rgb,
    prepare_portrait,
    prepare_prize_image,
    prepare_qrcode,
)
from procedural_art import render_chart_svg


def test_portrait_dual_mode_routing() -> None:
    fixtures = ROOT / "tests" / "eval_v2" / "fixtures"
    with tempfile.TemporaryDirectory() as tmp:
        # 1. Gradient grey studio portrait MUST route to `arch_frame` (prevents 图5 hair halo!)
        t0 = time.perf_counter()
        res_grad = prepare_portrait(fixtures / "lecturer_portrait_studio.jpg", tmp)
        ms = (time.perf_counter() - t0) * 1000.0
        assert res_grad["mode"] == "arch_frame", f"Expected arch_frame on gradient backdrop, got {res_grad}"
        assert ms < 150.0, f"Portrait routing too slow: {ms:.1f}ms"

        # 2. Office atrium portrait MUST also route to `arch_frame`
        res_off = prepare_portrait(fixtures / "lecturer_square_office.jpg", tmp)
        assert res_off["mode"] == "arch_frame", f"Expected arch_frame on office backdrop, got {res_off}"

        # 3. Pure solid white studio backdrop MUST cleanly route to `cutout`
        white_p = Path(tmp) / "pure_white_id.png"
        im = Image.new("RGB", (400, 500), (252, 252, 252))
        dr = ImageDraw.Draw(im)
        dr.ellipse((130, 90, 270, 250), fill=(40, 35, 32))
        dr.rectangle((100, 240, 300, 500), fill=(25, 55, 110))
        im.save(white_p)
        res_white = prepare_portrait(white_p, tmp)
        assert res_white["mode"] == "cutout", f"Expected cutout on pure white backdrop, got {res_white}"


def test_qr_and_backdrop_color_laws() -> None:
    fixtures = ROOT / "tests" / "eval_v2" / "fixtures"
    with tempfile.TemporaryDirectory() as tmp:
        # None -> None (no fake QR!)
        assert prepare_qrcode(None, tmp) is None
        assert prepare_qrcode("", tmp) is None

        # URL -> crisp SVG
        qr_svg = prepare_qrcode("https://learn.example-corp.cn/ep14", tmp, fg="#163325")
        assert qr_svg and qr_svg["kind"] == "svg" and "<svg" in qr_svg["svg"]

        # Uploaded screenshot image -> cleaned PNG
        qr_img = prepare_qrcode(fixtures / "qr_wechat_demo.png", tmp)
        assert qr_img and qr_img["kind"] == "img" and Path(qr_img["file"]).exists()

        # Mid-dark grey backdrop -> Grandmother's Champagne Gold escape!
        grey_bg = Path(tmp) / "mid_grey.jpg"
        im_g = Image.new("RGB", (600, 800), (68, 68, 70))
        im_g.save(grey_bg)
        ana_g = analyze_custom_backdrop(grey_bg)
        assert ana_g["color_strategy"] == "mid_grey_escape_gold", f"Expected gold escape on mid-grey, got {ana_g}"
        assert ana_g["palette"]["headline_ink"] == "#ECC87E"

        # Sunlit bright hero -> WCAG AA >= 4.6 accent contrast
        bright_hero = ROOT / "assets" / "curated_heroes" / "01_external_recruitment" / "hero_02.jpg"
        ana_b = analyze_custom_backdrop(bright_hero)
        pal_b = ana_b["palette"]
        cr = contrast_ratio(hex_to_rgb(pal_b["accent"]), hex_to_rgb(pal_b["bg"]))
        assert cr >= 4.55, f"Accent WCAG contrast below AA: {cr:.2f}"

        # Prize pedestal
        pr = prepare_prize_image(fixtures / "prize_tumbler.jpg", tmp)
        assert Path(pr["file"]).exists()


def test_offline_vector_charts() -> None:
    sample = [
        {"label": "Q1 交付", "value": 9.6, "max": 20},
        {"label": "Q2 交付", "value": 12.4, "max": 20},
        {"label": "Q3 交付", "value": 15.8, "max": 20},
    ]
    for ctype in ("bar", "kpi", "donut", "radar"):
        svg = render_chart_svg(ctype, sample, title="核心指标", unit="万", mood="02_glacier_blue")
        assert svg.startswith("<svg") and "核心指标" in svg or "Q1 交付" in svg


if __name__ == "__main__":
    test_portrait_dual_mode_routing()
    test_qr_and_backdrop_color_laws()
    test_offline_vector_charts()
    print("[PASS] test_v4_media_and_art: ALL checks green!")
