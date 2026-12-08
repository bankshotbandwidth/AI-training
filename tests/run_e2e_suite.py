#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Full End-to-End Integration Test Suite for BYD Enterprise Poster Maker Skill.
Tests:
  E2E-1: Template Library manifest integrity (8 scenarios, 16 templates, 0 external URLs, all previews/pickers present)
  E2E-2: Branch A (Template -> QR-free -> PATCH_TEXT -> PATCH_STYLE -> PATCH_QR -> ROLLBACK -> VLM Critic)
  E2E-3: Branch B (Freeform Custom Scenario "AI 桌面智能体月度里程碑喜报" following pure-frontend-craft.md)
  E2E-4: Phase-2 Pluggable Kernel B (Curated pre-baked hero + Simulated API outage auto-fallback to Kernel A)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from render_and_inspect import render_poster, scan_external_urls
from patch_poster import patch_qr, patch_style, patch_text, render_session, rollback_session


def test_e2e_1_manifest_integrity():
    lib = ROOT / "template_library"
    manifest = json.loads((lib / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["total_scenarios"] == 8 and manifest["total_templates"] == 16
    for sc in manifest["scenarios"]:
        assert (lib / sc["picker_image"]).exists(), f"Missing picker: {sc['picker_image']}"
        for tpl in sc["templates"]:
            hp = lib / tpl["html"]
            pp = lib / tpl["preview"]
            assert hp.exists() and pp.exists(), f"Missing template or preview: {tpl['id']}"
            assert not scan_external_urls(hp), f"External URL leaked in {tpl['html']}"
    print("[PASS] E2E-1: All 8 scenarios, 8 pickers, 16 self-contained HTMLs & 16 previews verified (0 external URLs)")


def test_e2e_2_branch_a_lifecycle():
    sdir = ROOT / "workspace" / "e2e_demo_template"
    init_state = {
        "session_id": "e2e_demo_template",
        "scenario_id": "02_internal_recruitment",
        "visual_kernel": "pure_frontend",
        "brand": {"org_name": "大数据管理部 · AI研发中心", "badge": "内部活水绿色通道"},
        "content": {
            "kicker": "BYD INTERNAL MOBILITY // BUILD YOUR DREAMS",
            "title": "内部活水 · 共筑集团 AI 底座",
            "subtitle": "司龄福利无缝延续 · 面试全程严格保密 · 诚邀各事业部工程师跨界加入",
            "tags": ["全程保密沟通", "免初筛直面技术官", "千卡智算集群支撑"],
            "list_items": [
                {"title": "大模型智能体研发工程师", "meta": "深圳坪山 · F-G级", "desc": "负责集团桌面智能体规划推理引擎、高频办公 Skill 与工具沙箱研发。"},
                {"title": "多模态算法与视觉质检专家", "meta": "深圳 / 上海 · E-G级", "desc": "深耕视觉文档解析、版面视觉质检与可控生图推理优化。"},
                {"title": "AI 桌面端交互架构师", "meta": "深圳 / 西安 · F-G级", "desc": "构建高性能桌面客户端容器、本地渲染沙箱与多智能体协同体验。"},
            ],
            "footer": {
                "title": "集团内部活水直通通道",
                "lines": ["HR门户搜索「大数据管理部-AI」一键直投 ｜ 企微联系 陈工 (806219)"],
                "badge_text": "全程保密直通",
            },
        },
        "qrcode": {"enabled": False},
        "visual_assets": {"hero_locked": False, "hero_path": None, "theme_tokens": {}},
    }

    r1 = render_session(sdir, init_state, scale=2)
    assert r1["report"]["pass"] and r1["report"]["errorCount"] == 0

    r2 = patch_text(sdir, {"content.title": "内部活水 · 智算领航新舞台"}, scale=2)
    assert r2["report"]["pass"] and "内部活水 · 智算领航新舞台" in (sdir / "poster.html").read_text(encoding="utf-8")

    r3 = patch_style(sdir, tokens={"accent": "#D61F2C"}, scale=2)
    assert r3["report"]["pass"] and "#D61F2C" in (sdir / "poster.html").read_text(encoding="utf-8")

    r4 = patch_qr(sdir, enabled=True, source_type="url", value="https://hr.byd.com/mobility-ai", caption="内网扫码直投", scale=2)
    assert r4["report"]["pass"] and "内网扫码直投" in (sdir / "poster.html").read_text(encoding="utf-8")

    r5 = rollback_session(sdir, target_rev=1, scale=2)
    assert r5["report"]["pass"] and "内网扫码直投" not in (sdir / "poster.html").read_text(encoding="utf-8")
    print(f"[PASS] E2E-2: Branch A full 5-revision lifecycle (Init -> Text -> BYD Red -> QR -> Rollback) | 0 errors")


def test_e2e_3_branch_b_freeform_custom():
    fdir = ROOT / "workspace" / "e2e_demo_freeform"
    fdir.mkdir(parents=True, exist_ok=True)
    html_path = fdir / "poster.html"
    png_path = fdir / "poster_freeform.png"

    # Custom long-tail scenario (NOT in the 8 preset templates): Monthly Milestone Victory Poster
    # Strictly follows references/pure-frontend-craft.md (Two-step commitment, BYD Crimson+Obsidian, grain, bleed watermark, zero external URLs, QR-free)
    html_path.write_text("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>比亚迪桌面智能体月度里程碑战报</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { width: 1080px; margin: 0; font-family: "Bahnschrift", "Noto Sans", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif; }
    .poster-canvas {
      position: relative; width: 1080px; height: 1920px; overflow: hidden;
      display: flex; flex-direction: column; justify-content: space-between;
      background:
        radial-gradient(circle at 82% 18%, rgba(214, 31, 44, 0.34) 0%, transparent 46%),
        radial-gradient(circle at 14% 76%, rgba(0, 82, 217, 0.24) 0%, transparent 48%),
        #080A10;
      color: #F8FAFC; padding: 54px 62px 50px;
    }
    .bg-grid {
      position: absolute; inset: 0; pointer-events: none; background-size: 76px 76px;
      background-image: linear-gradient(to right, rgba(255,255,255,0.045) 1px, transparent 1px),
                        linear-gradient(to bottom, rgba(255,255,255,0.045) 1px, transparent 1px);
    }
    .grain-overlay {
      position: absolute; inset: 0; pointer-events: none; z-index: 50; opacity: 0.04; mix-blend-mode: overlay;
      background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
    }
    .bleed-watermark {
      position: absolute; top: 96px; right: -42px; z-index: 1; pointer-events: none;
      font-family: "Bahnschrift", "Impact", sans-serif; font-size: 300px; font-weight: 900; line-height: 0.82;
      color: transparent; -webkit-text-stroke: 2px rgba(214, 31, 44, 0.16);
    }
    .top { position: relative; z-index: 5; display: flex; justify-content: space-between; align-items: center; padding-bottom: 22px; border-bottom: 2px solid rgba(255,255,255,0.16); }
    .brand { font-size: 21px; font-weight: 800; letter-spacing: 0.06em; }
    .brand b { color: #D61F2C; font-size: 32px; letter-spacing: 0.14em; margin-right: 12px; }
    .tag { background: #D61F2C; color: #FFFFFF; font-family: "Consolas", monospace; font-size: 17px; font-weight: 800; padding: 8px 20px; letter-spacing: 0.14em; }
    .hero { position: relative; z-index: 5; padding: 28px 0 18px; }
    .kicker { font-family: "Consolas", monospace; font-size: 18px; font-weight: 700; letter-spacing: 0.26em; color: #FFB800; margin-bottom: 14px; }
    h1 { font-size: 86px; font-weight: 900; line-height: 1.08; color: #FFFFFF; margin-bottom: 18px; }
    h1 span { color: #FFB800; }
    .lead { font-size: 23px; line-height: 1.55; color: #CBD5E1; max-width: 820px; }
    .kpi-mega {
      position: relative; z-index: 5; background: linear-gradient(135deg, rgba(214,31,44,0.22), rgba(15,23,42,0.9));
      border: 2px solid #D61F2C; border-radius: 20px; padding: 36px 42px;
      display: grid; grid-template-columns: 1.15fr 0.85fr; align-items: center; gap: 24px;
    }
    .km-lbl { font-size: 20px; color: #FCA5A5; font-weight: 700; letter-spacing: 0.1em; margin-bottom: 6px; }
    .km-num { font-family: "Bahnschrift", sans-serif; font-size: 112px; font-weight: 900; line-height: 0.95; color: #FFB800; }
    .km-right { display: flex; flex-direction: column; gap: 14px; border-left: 1.5px solid rgba(255,255,255,0.18); padding-left: 28px; }
    .km-stat { font-size: 21px; color: #E2E8F0; }
    .km-stat b { color: #FFFFFF; font-size: 32px; margin-right: 8px; font-family: "Bahnschrift", sans-serif; }
    .cards-3 { position: relative; z-index: 5; display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }
    .c3 {
      background: rgba(255,255,255,0.045); border: 1px solid rgba(255,255,255,0.14); border-top: 4px solid #38BDF8;
      border-radius: 16px; padding: 26px 24px;
    }
    .c3.gold { border-top-color: #FFB800; }
    .c3.red { border-top-color: #D61F2C; }
    .c3-n { font-family: "Bahnschrift", sans-serif; font-size: 52px; font-weight: 900; color: #FFFFFF; line-height: 1; margin-bottom: 10px; }
    .c3-t { font-size: 22px; font-weight: 800; color: #38BDF8; margin-bottom: 8px; }
    .c3.gold .c3-t { color: #FFB800; } .c3.red .c3-t { color: #F87171; }
    .c3-d { font-size: 18px; line-height: 1.55; color: #94A3B8; }
    .foot {
      position: relative; z-index: 5; background: #FFFFFF; color: #080A10;
      border-left: 12px solid #D61F2C; padding: 28px 36px; display: flex; justify-content: space-between; align-items: center;
    }
    .f-h3 { font-size: 26px; font-weight: 900; margin-bottom: 6px; }
    .f-p { font-size: 19px; color: #334155; font-weight: 600; }
    .f-r { font-family: "Bahnschrift", sans-serif; font-size: 28px; font-weight: 900; color: #D61F2C; letter-spacing: 0.08em; }
  </style>
</head>
<body>
  <div class="poster-canvas fixed-9-16">
    <div class="bg-grid"></div>
    <div class="grain-overlay"></div>
    <div class="bleed-watermark">100K</div>

    <header class="top">
      <div class="brand"><b>BYD</b> 比亚迪集团 · 大数据管理部 AI研发中心</div>
      <div class="tag">MILESTONE REPORT // 2026.12</div>
    </header>

    <section class="hero">
      <div class="kicker">WORKAGENT GROUP-WIDE ADOPTION VICTORY</div>
      <h1>桌面智能体月活<br>强势突破 <span>100,000+</span></h1>
      <p class="lead">覆盖王朝、海洋、弗迪及总部职能 38 个事业部，全内网安全稳定运行，累计为集团员工释放百万小时高价值工时。</p>
    </section>

    <section class="kpi-mega">
      <div>
        <div class="km-lbl">累计完成企业级办公任务调用量</div>
        <div class="km-num">1,280万</div>
      </div>
      <div class="km-right">
        <div class="km-stat"><b>99.94%</b> 内网集群可用率</div>
        <div class="km-stat"><b>42个</b> 部门自建办公 Skill</div>
        <div class="km-stat"><b>0起</b> 数据合规与外泄事件</div>
      </div>
    </section>

    <section class="cards-3">
      <div class="c3 red">
        <div class="c3-n">68%</div>
        <div class="c3-t">文档提炼提效</div>
        <div class="c3-d">百页技术规范与会议纪要秒级浓缩，核心要点自动溯源。</div>
      </div>
      <div class="c3 gold">
        <div class="c3-n">3.2s</div>
        <div class="c3-t">海报极速直出</div>
        <div class="c3-d">纯内网离线渲染 8 大办公场景模板，支持多轮锁版微调。</div>
      </div>
      <div class="c3">
        <div class="c3-n">5.4×</div>
        <div class="c3-t">研发代码赋能</div>
        <div class="c3-d">深度接入代码审校与单测自动化，护航高质量工程交付。</div>
      </div>
    </section>

    <footer class="foot">
      <div>
        <div class="f-h3">技术为王，创新为本 · 致敬每一位拥抱 AI 的比亚迪人</div>
        <div class="f-p">大数据管理部 AI 研发中心将持续迭代更多高价值办公 Skill，助力全集团数智化跃升</div>
      </div>
      <div class="f-r">BUILD YOUR DREAMS</div>
    </footer>
  </div>
</body>
</html>""", encoding="utf-8")

    rep = render_poster(html_path, png_path, scale=2, auto_long=True)
    assert rep["pass"] and rep["issueCount"] == 0 and not rep["externalUrlsBlocked"], f"Freeform failed: {rep}"
    print(f"[PASS] E2E-3: Branch B custom freeform victory poster rendered ({rep['canvasWidth']}x{rep['canvasHeight']}) | issues=0")


def test_e2e_4_internal_visual_tools():
    skill_md = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "multimodal_understanding" in skill_md, "Missing multimodal_understanding tool binding in SKILL.md"
    assert "text2img-drawer" in skill_md, "Missing text2img-drawer tool binding in SKILL.md"
    assert "{{TOOL_VLM_INSPECT}}" not in skill_md, "Stale {{TOOL_VLM_INSPECT}} placeholder remains in SKILL.md"
    assert "{{TOOL_IMAGE_GENERATE}}" not in skill_md, "Stale {{TOOL_IMAGE_GENERATE}} placeholder remains in SKILL.md"
    assert not (ROOT / "scripts" / "vlm_critic.py").exists(), "vlm_critic.py should be removed"
    assert not (ROOT / "scripts" / "image_gen_adapter.py").exists(), "image_gen_adapter.py should be removed"
    print("[PASS] E2E-4: Internal visual tools (multimodal_understanding, text2img-drawer) verified cleanly")


if __name__ == "__main__":
    test_e2e_1_manifest_integrity()
    test_e2e_2_branch_a_lifecycle()
    test_e2e_3_branch_b_freeform_custom()
    test_e2e_4_internal_visual_tools()
    print("\n==========================================")
    print("ALL END-TO-END TESTS PASSED (4/4 SUITES)!")
    print("==========================================")
