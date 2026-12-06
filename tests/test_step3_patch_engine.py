#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for Step 3: Stateful Multi-Turn Poster Patch Engine."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from patch_poster import patch_qr, patch_style, patch_text, render_session, rollback_session


def run_tests():
    with tempfile.TemporaryDirectory() as tmp:
        sdir = Path(tmp) / "sess_001"
        init_state = {
            "session_id": "sess_001",
            "scenario_id": "03_event_agenda",
            "visual_kernel": "pure_frontend",
            "brand": {"org_name": "大数据管理部 · AI研发中心", "badge": "VOL.15"},
            "content": {
                "kicker": "AI TECH SALON",
                "title": "桌面智能体实战培训",
                "subtitle": "手把手构建高可用办公自动化 Skill",
                "list_items": [
                    {"time": "14:00 - 14:30", "title": "开场与架构解读", "meta": "陈工 ｜ AI架构师"},
                    {"time": "14:30 - 15:30", "title": "实战编写与质检闭环", "meta": "周工 ｜ 产品负责人"},
                ],
                "footer": {"title": "坪山总部六角大楼 3F 报告厅", "lines": ["企微会议：892-401-668"], "badge_text": "全员开放"},
            },
            "qrcode": {"enabled": False},
            "visual_assets": {"hero_locked": False, "hero_path": None, "theme_tokens": {}},
        }

        # 1. Init v1 (no QR)
        r1 = render_session(sdir, init_state, scale=1)
        assert r1["rev"] == 1 and r1["report"]["pass"]
        assert "扫码报名" not in (sdir / "poster.html").read_text(encoding="utf-8")
        print("[PASS] Step 3.1: Init v1 (QR-free) rendered cleanly")

        # 2. Patch text -> locks hero, updates title & list item[0].time
        r2 = patch_text(sdir, {"content.title": "桌面智能体高阶实战营", "content.list_items[0].time": "14:30 - 15:00"}, scale=1)
        html2 = (sdir / "poster.html").read_text(encoding="utf-8")
        st2 = json.loads((sdir / "poster_state.json").read_text(encoding="utf-8"))
        assert r2["rev"] == 2 and r2["report"]["pass"]
        assert "桌面智能体高阶实战营" in html2 and "14:30 - 15:00" in html2
        assert st2["visual_assets"]["hero_locked"] is True
        print("[PASS] Step 3.2: PATCH_TEXT updated title & item[0].time with hero_locked=True")

        # 3. Patch QR ON -> embeds crisp SVG QR
        r3 = patch_qr(sdir, enabled=True, source_type="url", value="https://ai.byd.com/salon15", caption="扫码报名参会", scale=1)
        html3 = (sdir / "poster.html").read_text(encoding="utf-8")
        assert r3["rev"] == 3 and r3["report"]["pass"]
        assert "扫码报名参会" in html3 and "<svg" in html3
        print("[PASS] Step 3.3: PATCH_QR enabled inline vector QR SVG")

        # 4. Patch style -> BYD Crimson accent
        r4 = patch_style(sdir, tokens={"accent": "#D61F2C"}, scale=1)
        html4 = (sdir / "poster.html").read_text(encoding="utf-8")
        assert r4["rev"] == 4 and r4["report"]["pass"] and "#D61F2C" in html4
        print("[PASS] Step 3.4: PATCH_STYLE applied BYD Crimson (#D61F2C)")

        # 5. Rollback to v1 -> restores original title & QR-free state
        r5 = rollback_session(sdir, target_rev=1, scale=1)
        html5 = (sdir / "poster.html").read_text(encoding="utf-8")
        assert r5["rev"] == 5 and r5["report"]["pass"]
        assert "桌面智能体实战培训" in html5 and "扫码报名参会" not in html5
        print("[PASS] Step 3.5: ROLLBACK restored v1 cleanly")

    print("\nALL STEP 3 UNIT TESTS PASSED (5/5)!")


if __name__ == "__main__":
    run_tests()
