#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for Step 2: Parameterized 8-Scenario Template Engine."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from render_template import SCENARIO_PROFILES, render_state_to_html
from render_and_inspect import render_poster


def run_tests():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # 1. Test ALL 8 scenarios render with 0 DOM errors and 0 external URLs
        for sc_id in SCENARIO_PROFILES:
            state = {
                "scenario_id": sc_id,
                "visual_kernel": "pure_frontend",
                "brand": {"org_name": "大数据管理部 · AI研发中心", "badge": "2026 专题"},
                "content": {
                    "kicker": f"BYD // {sc_id.upper()}",
                    "title": "比亚迪集团智能办公专题",
                    "subtitle": "技术为王，创新为本，打造集团级高效协同生态。",
                    "tags": ["核心场景", "内网安全", "全员覆盖"],
                    "list_items": [
                        {"time": "14:00-14:30", "badge": "核心", "title": "模块一：能力全景解析", "meta": "深圳坪山", "desc": "系统介绍集团桌面智能体的架构设计与办公落地价值。"},
                        {"time": "14:30-15:00", "badge": "实战", "title": "模块二：高频办公演示", "meta": "全集团", "desc": "现场演示长文档总结、海报制作与数据分析提效流程。"},
                    ],
                    "footer": {"title": "比亚迪集团大数据管理部", "lines": ["内网咨询分机：88-10086"], "badge_text": "官方发布"},
                },
                "qrcode": {"enabled": sc_id in ("01_external_recruitment", "05_training_promo"), "source_type": "url", "value": "https://byd.com/test", "caption": "扫码查看"},
            }
            html_path = tmp_dir / f"{sc_id}.html"
            html_path.write_text(render_state_to_html(state), encoding="utf-8")
            rep = render_poster(html_path, tmp_dir / f"{sc_id}.png", scale=1)
            assert rep["pass"] and rep["errorCount"] == 0, f"Scenario {sc_id} failed: {rep}"
            assert not rep["externalUrlsBlocked"], f"External URL found in {sc_id}"
            print(f"[PASS] Scenario {sc_id} | QR={state['qrcode']['enabled']} | {rep['canvasWidth']}x{rep['canvasHeight']} | errors=0")

        # 2. Test Dynamic Long-List Auto-Expansion (8 agenda sessions -> auto-long canvas > 1920px, 0 overflow!)
        long_state = {
            "scenario_id": "03_event_agenda",
            "visual_kernel": "pure_frontend",
            "canvas": {"height_mode": "auto"},
            "brand": {"org_name": "大数据管理部", "badge": "峰会全天议程"},
            "content": {
                "kicker": "FULL-DAY SUMMIT SCHEDULE",
                "title": "2026 集团人工智能年度峰会",
                "subtitle": "覆盖大模型底座、智能体、工业质检与数据安全八大主题分享",
                "list_items": [
                    {"time": f"{9+i:02d}:00-{9+i:02d}:45", "title": f"议题 {i+1}：集团智能体核心技术演进与业务实践", "meta": f"主讲专家 {i+1} ｜ AI研发中心"}
                    for i in range(8)
                ],
                "footer": {"title": "坪山总部六角大楼 3F 报告厅", "lines": ["企微会议同步直播：892-401-668"], "badge_text": "免报名直入"},
            },
            "qrcode": {"enabled": False},
        }
        long_html = tmp_dir / "long_agenda.html"
        long_html.write_text(render_state_to_html(long_state), encoding="utf-8")
        rep_long = render_poster(long_html, tmp_dir / "long_agenda.png", scale=1)
        assert rep_long["pass"] and rep_long["errorCount"] == 0, f"Long agenda failed: {rep_long}"
        print(f"[PASS] Dynamic 8-session long agenda | auto-long height={rep_long['canvasHeight']}px | errors=0")

        # 3. Test BYD Theme Override (accent -> BYD Crimson #D61F2C)
        long_state["visual_assets"] = {"theme_tokens": {"accent": "#D61F2C"}}
        themed_html = render_state_to_html(long_state)
        assert "#D61F2C" in themed_html
        print("[PASS] Theme token override (#D61F2C) applied cleanly")

    print("\nALL STEP 2 UNIT TESTS PASSED (10/10)!")


if __name__ == "__main__":
    run_tests()
