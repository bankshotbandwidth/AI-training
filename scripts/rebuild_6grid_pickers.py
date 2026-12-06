#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rebuilds all 8 scenario picker.png cards into gorgeous 6-grid numbered real-poster pickers:
  ① Pure-Frontend Graphic Craft (from template_library/<sc>/tpl_a_*/preview.png)
  ②~⑥ 5 De-Sci-Fi Curated Hero Poster Previews (rendered live with compose_blocks + bundled display fonts,
        using neutral multi-BU sample copy so employees see true finished poster aesthetics!)
"""
import json
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from compose_blocks import compose_blocks_to_html
from render_and_inspect import find_local_browser

LIB = ROOT / "template_library"
CUR = ROOT / "assets" / "curated_heroes"

SCENARIO_SAMPLES = {
    "01_external_recruitment": ("外部招聘", "BYD", "研发与技术中心", "2026 全球社招", "JOIN US // BUILD YOUR DREAMS", "诚聘核心技术与算法专家", "与顶尖工程师同行 · 极具竞争力薪酬与双通道晋升", "投递邮箱：talent@byd.com", "热招中"),
    "02_internal_recruitment": ("内部招聘（活水）", "", "集团内部活水平台", "内部转岗绿色通道", "INTERNAL MOBILITY // GROW", "跨界跃升 · 共创事业新舞台", "司龄福利无缝延续 · 全程严格保密 · 免初筛直面总监", "HR门户「内部活水」专栏一键直投", "保密直通"),
    "03_event_agenda": ("活动议程", "", "集团技术交流委员会", "2026 年度峰会", "ANNUAL TECH FORUM // AGENDA", "智能制造与 AI 工程峰会", "12月20日 09:30-17:00 · 总部国际报告厅及企微同步直播", "企微会议同步直播：881-209-334", "全员开放"),
    "04_invitation": ("商务邀请函", "", "年度创新峰会组委会", "尊享邀请函", "FORMAL INVITATION // 2026", "数智领航 · 智创未来盛典", "谨定于深圳全球总部礼宾楼隆重举行，诚邀拨冗莅临", "盛典时间：2026年12月28日 14:00", "诚挚敬邀"),
    "05_training_promo": ("培训宣传", "", "企业大学 · 数智学院", "实战赋能训练营", "HANDS-ON AI BOOTCAMP", "全员 AI 办公实战训练营", "4大核心模块 · 8学时真机实操 · 结业颁发效能证书", "线下工作坊 + 学习平台同步直播", "火热报名"),
    "06_product_launch": ("产品上线", "", "数字化产品研发团队", "V2.5 正式上线", "OFFICIAL RELEASE // 2026", "桌面智能体 2.5 全新发布", "推理提速 45% · 内置高频办公 Skill · 纯内网安全闭环", "打开「软件管家」搜索一键安装升级", "立即体验"),
    "07_security_compliance": ("安全合规", "", "信息安全与合规管理部", "全员安全必修", "SECURITY & COMPLIANCE // 2026", "严守数据红线 · 安全办公", "核心源码与敏感隐私严禁外传 · 统一使用内网官方工具", "内网安全咨询热线：88-11099", "合规红线"),
    "08_event_recruitment": ("活动招募", "", "集团团委 × 工会联合主办", "全员火热招募", "INNOVATION CHALLENGE // 2026", "首届全员极客创新挑战赛", "零门槛跨界组队 · 丰厚奖金激励 · 获奖作品全集团推广", "内网活动门户搜索大赛名称一键组队", "火热招募"),
}


def build_preview_spec(sc_id: str, hero: dict) -> dict:
    sc_name, bm, org, badge, kicker, title, sub, ft_title, ft_badge = SCENARIO_SAMPLES[sc_id]
    is_dark = hero["tone"] == "dark"
    slot = hero["slot_style"]

    if sc_id == "04_invitation" and not is_dark:
        theme = "byd_swiss_red"
        tokens = {"bg": "#F6F2EA", "surface": "rgba(255,255,255,0.78)", "ink": "#1C1917", "muted": "#57534E", "accent": "#9A6B2F", "border": "#D6C7B2"}
    elif sc_id == "04_invitation" and is_dark:
        theme = "byd_ceremony_gold"
        tokens = {}
    elif is_dark:
        theme = "byd_security_amber" if sc_id == "07_security_compliance" else "byd_tech_dark"
        tokens = {}
    else:
        theme = "byd_swiss_red"
        tokens = {"accent": "#0052D9"} if sc_id in ("02_internal_recruitment", "03_event_agenda", "05_training_promo", "06_product_launch") else {}

    hero_abs = str((CUR / hero["file"]).resolve())
    blocks = [
        {"type": "masthead", "brand_mark": bm, "org_name": org, "badge": badge},
        {"type": "hero", "kicker": kicker, "title": title, "subtitle": sub, "svg_type": "none"},
    ]
    ai_hero_cfg = {"enabled": False}
    if slot == "framed_cutout":
        blocks.append({"type": "framed_cutout", "hero_path": hero_abs, "height": 420, "left_badge": hero["style_tag"], "right_badge": sc_name})
    else:
        ai_hero_cfg = {"enabled": True, "hero_path": hero_abs, "slot_style": "top_feather", "stage_height": 580, "spacer_height": 330}

    blocks.extend([
        {"type": "kpi_wall", "items": [
            {"num": "01", "label": "核心亮点一", "sub": "按用户需求动态填充"},
            {"num": "02", "label": "核心亮点二", "sub": "支持多轮锁版微调"},
        ]},
        {"type": "footer", "title": ft_title, "lines": ["示例预览 · 实际出图按您的真实部门与文案动态生成"], "badge_text": ft_badge},
    ])

    return {
        "title": f"{sc_name}-{hero['id']}",
        "aspect_ratio": "9:16",
        "theme": theme,
        "theme_tokens": tokens,
        "ai_hero": ai_hero_cfg,
        "blocks": blocks,
    }


def main():
    manifest = json.loads((CUR / "manifest.json").read_text(encoding="utf-8"))
    by_sc = {}
    for h in manifest["heroes"]:
        by_sc.setdefault(h["scenario"], []).append(h)

    f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 36)
    f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 21)
    f_lbl = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 22)

    browser_exe = find_local_browser()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        with sync_playwright() as p:
            kwargs = {"headless": True}
            if browser_exe:
                kwargs["executable_path"] = browser_exe
            browser = p.chromium.launch(**kwargs)
            ctx = browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            page = ctx.new_page()
            page.route("http://**/*", lambda r: r.abort())
            page.route("https://**/*", lambda r: r.abort())

            for sc_id, meta in SCENARIO_SAMPLES.items():
                sc_name = meta[0]
                heroes = by_sc.get(sc_id, [])[:5]
                tpl_a_prev = sorted((LIB / sc_id).glob("tpl_a_*/preview.png"))[0]

                thumbs = [(tpl_a_prev, "① 纯前端高定版（零底图极速）", (56, 189, 248))]
                for idx, h in enumerate(heroes, start=2):
                    spec = build_preview_spec(sc_id, h)
                    html_str = compose_blocks_to_html(spec)
                    if sc_id == "04_invitation":
                        html_str = html_str.replace("font-family:var(--font-display);", "font-family:var(--font-serif);")
                    hp = tmp_dir / f"{sc_id}_{idx}.html"
                    pp = tmp_dir / f"{sc_id}_{idx}.png"
                    hp.write_text(html_str, encoding="utf-8")
                    page.goto(hp.resolve().as_uri(), wait_until="load")
                    page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                    page.wait_for_timeout(80)
                    page.locator(".poster-canvas").first.screenshot(path=str(pp), type="png")
                    nums = "②③④⑤⑥"
                    thumbs.append((pp, f"{nums[idx-2]} {h['style_tag']}", (251, 191, 36)))

                # Assemble 3x2 6-grid picker.png
                tw, th = 420, 746
                px, py, lh, hh = 28, 28, 52, 114
                W = px * 4 + tw * 3
                H = hh + py * 3 + (th + lh) * 2
                sheet = Image.new("RGB", (W, H), (11, 15, 25))
                draw = ImageDraw.Draw(sheet)
                draw.text((px, 24), f"【{sc_name}】海报风格选版卡（回复 1~6 选用，或回复 0 自由定制）", fill=(248, 250, 252), font=f_title)
                draw.text((px, 72), "① 为 100% 纯前端高定版  ｜  ②~⑥ 为 5 款离线设计师级精选底图版（实际出图自动替换为您的部门与文案）", fill=(148, 163, 184), font=f_sub)

                for i, (img_p, lbl, col) in enumerate(thumbs):
                    c, r = i % 3, i // 3
                    x = px + c * (tw + px)
                    y = hh + py + r * (th + lh + py)
                    im = Image.open(img_p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                    draw.rounded_rectangle([x - 3, y - 3, x + tw + 3, y + th + lh + 3], radius=12, fill=(22, 31, 48), outline=col, width=2)
                    sheet.paste(im, (x, y))
                    draw.text((x + 12, y + th + 12), lbl[:18], fill=col, font=f_lbl)

                out_picker = LIB / sc_id / "picker.png"
                sheet.save(out_picker, quality=92, optimize=True)
                print(f"[OK] Built 6-grid picker -> {out_picker.relative_to(ROOT).as_posix()} ({out_picker.stat().st_size/1024:.0f} KB)")

            browser.close()


if __name__ == "__main__":
    main()
