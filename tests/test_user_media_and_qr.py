#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test Suite for User-Uploaded Media Gallery (prize/product/event photos)
and User-Uploaded Ready-Made QR Code Images across both `compose_blocks` and `layout_archetypes`.
"""
import sys
import uuid
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from compose_blocks import compose_blocks_to_html
from layout_archetypes import render_archetype_to_html
from patch_poster import render_session, patch_qr
from render_and_inspect import render_poster

CUR = ROOT / "assets" / "curated_heroes"
OUT = ROOT / "workspace" / "test_user_media_qr"
OUT.mkdir(parents=True, exist_ok=True)


def _make_sample_qr_png(path: Path):
    """Create a crisp synthetic QR-like PNG to simulate a user-uploaded WeChat group QR screenshot."""
    im = Image.new("RGB", (320, 320), (255, 255, 255))
    d = ImageDraw.Draw(im)
    # 3 finder squares + mock modules
    for ox, oy in [(24, 24), (216, 24), (24, 216)]:
        d.rectangle([ox, oy, ox + 80, oy + 80], fill=(15, 23, 42))
        d.rectangle([ox + 12, oy + 12, ox + 68, oy + 68], fill=(255, 255, 255))
        d.rectangle([ox + 24, oy + 24, ox + 56, oy + 56], fill=(15, 23, 42))
    for r in range(10):
        for c in range(10):
            if (r + c * 3) % 2 == 0 and not (r < 4 and c < 4) and not (r < 4 and c > 5) and not (r > 5 and c < 4):
                x, y = 24 + c * 27, 24 + r * 27
                d.rectangle([x, y, x + 20, y + 20], fill=(15, 23, 42))
    im.save(path)


def run_tests():
    qr_png = OUT / "uploaded_wechat_qr.png"
    _make_sample_qr_png(qr_png)

    # 1. Compose Blocks: Pingshan Sports Party with 3 user-uploaded prize photos + uploaded QR image
    spec = {
        "engine": "compose",
        "title": "冬日活力 · 趣味文体派对（含奖品图与现成二维码）",
        "aspect_ratio": "9:16",
        "auto_long": True,
        "auto_palette": "light",
        "footer_style": "tinted_card",
        "bg_pattern": "none",
        "ai_hero": {"enabled": True, "hero_path": str(CUR / "08_event_recruitment/hero_08.jpg"), "slot_style": "full_bleed_top", "stage_height": 500},
        "blocks": [
            {"type": "masthead", "org_name": "深圳比亚迪工会 · 人力资源处", "badge": "参与即有礼"},
            {
                "type": "hero",
                "kicker": "WINTER SPORTS PARTY // 12.08 - 12.09",
                "title": "冬日活力 · 趣味文体派对",
                "title_highlight": "趣味文体派对",
                "subtitle": "投壶、丢沙包等趣味互动小游戏，现场参与即领精美礼品，先到先得！",
                "svg_type": "none",
            },
            {
                "type": "timeline",
                "title": "双场次活动安排（18:00 - 19:30）",
                "items": [
                    {"time": "12月8日", "title": "一号食堂篮球场", "meta": "下班即刻开玩 · 无需报名"},
                    {"time": "12月9日", "title": "二期高管公寓篮球场", "meta": "坪山园区在职员工专享"},
                ],
            },
            {
                "type": "media_gallery",
                "title": "现场互动精美礼品实拍（部分展示）",
                "fit": "cover",
                "items": [
                    {"image_path": str(CUR / "08_event_recruitment/hero_01.jpg"), "caption": "定制环保帆布包", "desc": "实用百搭通勤好物"},
                    {"image_path": str(CUR / "08_event_recruitment/hero_05.jpg"), "caption": "冬季滋润护手霜", "desc": "暖心冬日随身礼"},
                    {"image_path": str(CUR / "08_event_recruitment/hero_09.jpg"), "caption": "珊瑚绒加厚毛巾", "desc": "柔软亲肤居家必备"},
                ],
            },
            {
                "type": "footer",
                "title": "扫码加入活动通知群 · 无需报名直接来嗨",
                "lines": ["主办单位：深圳比亚迪工会 · 人力资源处"],
                "qrcode": {"enabled": True, "source_type": "image", "image_path": str(qr_png), "caption": "扫码进活动群"},
            },
        ],
    }

    hp1 = OUT / "01_prize_gallery_with_qr_img.html"
    png1 = OUT / "01_prize_gallery_with_qr_img.png"
    hp1.write_text(compose_blocks_to_html(spec), encoding="utf-8")
    rep1 = render_poster(hp1, png1, scale=2, auto_long=True)
    assert rep1["pass"] and rep1["warnCount"] == 0 and not rep1["externalUrlsBlocked"], f"Test 1 failed: {rep1}"
    print(f"[PASS] UM-1: compose_blocks media_gallery (3 prize photos) + uploaded QR image -> {rep1['canvasWidth']}x{rep1['canvasHeight']} | 0 Error / 0 Warning")

    # 2. Layout Archetype (diagonal_kinetic) + uploaded QR image via patch_poster
    sdir = OUT / "arch_qr_img_session" / uuid.uuid4().hex
    brief = {
        "engine": "archetype",
        "archetype": "diagonal_kinetic",
        "org_name": "深圳比亚迪工会 · 人力资源处",
        "badge": "12.08 - 12.09",
        "kicker": "WINTER SPORTS PARTY // 坪山园区",
        "title": "冬日活力 · 趣味文体派对",
        "subtitle": "投壶、丢沙包等趣味互动小游戏，现场参与即领精美礼品！",
        "hero_path": str(CUR / "08_event_recruitment/hero_08.jpg"),
        "items": [
            {"title": "12.8 一号食堂篮球场", "desc": "18:00-19:30 无需报名"},
            {"title": "12.9 二期高管公寓球场", "desc": "18:00-19:30 双场接力"},
            {"title": "投壶 · 丢沙包领好礼", "desc": "帆布包护手霜先到先得"},
        ],
        "footer_title": "扫码进活动通知群 · 下班一起集合",
        "footer_lines": ["主办单位：深圳比亚迪工会 · 人力资源处"],
        "qrcode": {"enabled": False},
    }
    r1 = render_session(sdir, brief, scale=2)
    assert r1["report"]["pass"]
    r2 = patch_qr(sdir, enabled=True, image_path=str(qr_png), caption="扫码进活动群")
    assert r2["report"]["pass"] and r2["report"]["warnCount"] == 0, f"Test 2 failed: {r2}"
    assert "uploaded_wechat_qr.png" in (sdir / "poster.html").read_text(encoding="utf-8")
    print("[PASS] UM-2: layout_archetypes + patch-qr --image mounted uploaded QR PNG cleanly | 0 Error / 0 Warning")
    print("\nALL USER MEDIA GALLERY & UPLOADED QR TESTS PASSED (2/2)!")


if __name__ == "__main__":
    run_tests()
