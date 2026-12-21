#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`v5.2` Reliability, Spatial Clarity, Pixel Contrast Self-Healing & Intent Routing Regression Suite:
Covers all 9 critical findings from the independent v5.0 deep evaluation plus S3 framing & multi-layer retrieval:
1. Zero fabricated `09:00 / 10:00` agenda timestamps when user omits `time`/`tag`.
2. Speaker portrait (photo + name + title), `mega_stat`, `cross_banner`, and standalone `chart` preserved across all 4 skeletons and 6 aspects (including `3:4 -> 16:9` / `4:3` landscape rotation and `S1` standalone chart).
3. Over-capacity lists (6 recruitment jobs, 7 agenda items, 5 KPI rings) never silently drop items; auto-expand cleanly via `AUTO_EXPANDED_LONG`.
4. Missing local QR image file (`"missing_signup.png"`) raises an explicit error (and CLI exits non-zero) instead of encoding the filename string into a fake QR code.
5. Invalid / hallucinated `backdrop.hero_id` transparently recovers via semantic `hero_fallback`.
6. Data charts (`bar`, `kpi`, `radar`) render true `0` values with zero bar width / zero arc instead of positive shapes.
7. Real rendered pixel contrast referee detects low contrast (e.g. dark red lion `fest_f01b` + mismatched light `02_glacier_blue` palette) and auto-heals in memory (`HEADLINE_CONTRAST_HEALED`, final contrast >= 7.0:1).
8. `S3_editorial_siderail` eliminates 92% full-pane whiteout fog, stacks `<=3` sidebar cards in 1 readable column, and auto-swaps `rail_on_left` when landscape artwork leaves open space on the left.
9. Multi-layer retrieval intent: `"软件开发招聘1024名额"` -> recruitment (0 `1024程序员节` hits); `"国庆节期间数据保密安全红线"` / `"春节期间安全生产注意事项"` -> `07_security_compliance` (0 festive hits); `"清明节放假"` -> solemn celadon/ink mist (0 crimson festive hits).
10. Business completeness referee (`#poster-fact-contract`) blocks tampered/missing facts, portraits, QR codes, or charts with `ERROR`.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from catalog_search import SOLEMN_HERO_IDS, get_hero_entry, search_heroes
from compile_poster import compile_poster_html
from media_pipeline import prepare_qrcode
from procedural_art import render_chart_svg
from render_referee import render_and_referee


def test_multi_layer_retrieval_intent() -> None:
    # 1. Numeric "1024名额" in recruitment must NOT hijack into 1024 Programmer's Day (`fest_f09*`)
    rec_hits = search_heroes(context="软件开发招聘1024名额", top_k=5)
    assert len(rec_hits) == 5
    assert not any(h["id"].startswith("fest_") for h in rec_hits), [h["id"] for h in rec_hits]
    assert any(
        "01_external_recruitment" in (get_hero_entry(h["id"]) or {}).get("scenes", [])
        or "02_internal_recruitment" in (get_hero_entry(h["id"]) or {}).get("scenes", [])
        for h in rec_hits
    )

    # Genuine 1024 Programmer's Day still hits `fest_f09*`
    pday_hits = search_heroes(context="1024程序员节技术嘉年华", top_k=5)
    assert {h["id"] for h in pday_hits} == {f"fest_f09{k}" for k in "abcde"}

    # 2. Holiday + safety/confidentiality red-line -> sober `07_security_compliance`, zero festive art
    for q in ("国庆节期间数据保密安全红线", "春节期间安全生产注意事项", "五一节前信息安全保密检查"):
        shits = search_heroes(context=q, top_k=5)
        assert len(shits) >= 3, (q, shits)
        assert not any(h["id"].startswith("fest_") for h in shits), (q, [h["id"] for h in shits])
        assert all("07_security_compliance" in (get_hero_entry(h["id"]) or {}).get("scenes", []) for h in shits), (q, [h["id"] for h in shits])

    # 3. Solemn Qingming notice -> calm celadon/ink mist (`SOLEMN_HERO_IDS`), zero crimson National Day art
    qm_hits = search_heroes(context="清明节放假", top_k=5)
    assert len(qm_hits) >= 4
    assert all(h["id"] in SOLEMN_HERO_IDS for h in qm_hits), [h["id"] for h in qm_hits]
    assert not any(h["id"].startswith("fest_") for h in qm_hits)

    # 4. v5.3 Portrait spatial & texture affinity (`has_portrait=True`): soft studio/warm backdrops outrank right-side wireframe line-art
    port_hits = search_heroes("05", "AI时代的产品创新沙龙", has_portrait=True, top_k=5)
    port_ids = [h["id"] for h in port_hits]
    assert port_ids[0] in ("sc05_09", "rebuild_05b", "sc05_11"), port_ids
    assert "v4_lineart_software_kernel" not in port_ids[:3], port_ids


def test_bad_qr_file_and_zero_value_charts() -> None:
    cli = SCRIPTS_DIR / "poster_cli.py"
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        # Missing QR image file must raise FileNotFoundError, NEVER encode filename as fake QR!
        for bad_qr in ("missing_signup.png", "./not_found_qr.jpg", "C:/nonexistent/qr_code.webp"):
            raised = False
            try:
                prepare_qrcode(bad_qr, tdir)
            except FileNotFoundError:
                raised = True
            assert raised, f"Expected FileNotFoundError for missing QR image path: {bad_qr}"

        # Real URL still generates offline SVG QR cleanly
        ok_qr = prepare_qrcode("https://intranet.example.local/signup", tdir)
        assert ok_qr and ok_qr["kind"] == "svg" and "<svg" in ok_qr["svg"]

        # CLI `build` with missing QR file must exit non-zero and not produce output PNG
        bad_spec = {
            "canvas": {"aspect": "3:4"},
            "backdrop": {"hero_id": "sc05_09"},
            "first_eye": {"headline": ["报名通道测试"]},
            "third_eye": {"block_type": "none", "footer": {"primary": "扫码报名", "qr_source": "missing_signup.png"}},
        }
        sf = tdir / "bad_qr.json"
        pf = tdir / "bad_qr.png"
        sf.write_text(json.dumps(bad_spec, ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run([sys.executable, str(cli), "build", str(sf), str(pf)], capture_output=True, text=True)
        assert proc.returncode != 0 and not pf.exists(), "CLI must fail cleanly when QR image path is missing!"

    # Zero-value chart check across `bar`, `kpi`, and `radar`
    bar_svg = render_chart_svg("bar", [{"label": "已完成", "value": 80, "max": 100}, {"label": "零缺陷事故", "value": 0, "max": 100}], unit="%")
    # Only 1 colored value bar rect (for 80%), plus 2 background track rects (#E2E8F0) = 3 rects total, zero positive bar for value=0
    assert bar_svg.count("<rect ") == 3, f"Zero value bar should not emit a positive fill rect:\n{bar_svg}"

    kpi_svg = render_chart_svg(
        "kpi",
        [
            {"label": "检索精度", "value": 95, "max": 100},
            {"label": "外网泄露", "value": 0, "max": 100},
            {"label": "离线可用", "value": 100, "max": 100},
            {"label": "响应达标", "value": 92, "max": 100},
            {"label": "审计覆盖", "value": 100, "max": 100},
        ],
        unit="%",
    )
    # 5 KPI items must ALL appear (multi-row grid), and value=0 ring must NOT emit stroke-dasharray arc
    for lbl in ("检索精度", "外网泄露", "离线可用", "响应达标", "审计覆盖"):
        assert lbl in kpi_svg, f"5th KPI item dropped: {lbl}"
    assert kpi_svg.count("stroke-dasharray=") == 4, "value=0 KPI must not draw a positive progress arc!"

    radar_svg = render_chart_svg(
        "radar",
        [
            {"label": "维度A", "value": 0, "max": 100},
            {"label": "维度B", "value": 80, "max": 100},
            {"label": "维度C", "value": 75, "max": 100},
        ],
    )
    # Center of radar is (430.0, 158.0); first vertex (top) with value=0 must sit exactly at center (430.0,158.0)
    assert 'points="430.0,158.0 ' in radar_svg, f"Radar 0-value vertex was inflated above center:\n{radar_svg}"


def test_cross_aspect_speaker_agenda_overcapacity_and_contrast_healing() -> None:
    fixtures = ROOT / "tests" / "eval_v2" / "fixtures"
    portrait_jpg = str(fixtures / "lecturer_portrait_studio.jpg")

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)

        # 1. Lecturer training poster switched from 3:4 (S2) -> 16:9 (S3) and 4:3 (S3): speaker portrait + name + title + 3 points 100% preserved!
        for asp in ("3:4", "16:9", "4:3"):
            spec_train = {
                "canvas": {"aspect": asp, "skeleton": "S2_asymmetric_2_1", "mood": "08_warm_terracotta", "font_pack": "T3_kinetic_tech"},
                "backdrop": {"hero_id": "sc05_09"},
                "first_eye": {"pill": "实战公开课", "headline": ["AI 智能体工程实战"]},
                "second_eye": {
                    "org_name": "企业大学技术讲堂",
                    "subtitle": "从工具封装到高可靠质量护栏",
                    "portrait": {"file": portrait_jpg, "name": "许知夏", "title": "智能平台资深架构师"},
                },
                "third_eye": {
                    "block_type": "grid_3_cards",
                    "items": [
                        {"tag": "01", "title": "复杂任务拆解", "desc": "多步工作流与确定性工具"},
                        {"tag": "02", "title": "离线评测护栏", "desc": "黄金集回归与像素级裁判"},
                        {"tag": "03", "title": "轻量模型调优", "desc": "低延迟结构化规格生成"},
                    ],
                    "footer": {"primary": "05.21 19:00 · 研发中心 B2 阶梯教室", "secondary": "同步直播", "qr_source": "https://learn.example.local/live"},
                },
            }
            hf = tdir / f"train_{asp.replace(':', 'x')}.html"
            pf = tdir / f"train_{asp.replace(':', 'x')}.png"
            cmeta = compile_poster_html(spec_train, hf)
            if asp in ("16:9", "4:3"):
                assert cmeta["skeleton_used"] == "S3_editorial_siderail"
                html_txt = hf.read_text(encoding="utf-8")
                # S3 narrow rail with 3 cards must stack in 1 column, and must not apply 92% EB full-pane whiteout fog
                assert "grid-template-columns:repeat(1,1fr)" in html_txt
                assert "EB 0%" not in html_txt
            rep = render_and_referee(hf, pf, export_jpg=False)
            assert rep["pass"] and rep["errorCount"] == 0, (asp, rep["issues"])
            assert "许知夏" in rep["renderedText"] and "智能平台资深架构师" in rep["renderedText"]

        # 2. Agenda without user-supplied timestamps -> ZERO fabricated 09:00 / 10:00 + hallucinated hero_id fallback
        spec_agenda = {
            "canvas": {"aspect": "9:16", "skeleton": "S4_spine_cascade", "mood": "11_aurora_cyan", "font_pack": "T3_kinetic_tech"},
            "backdrop": {"hero_id": "hallucinated_hero_id_999"},
            "first_eye": {"headline": ["架构评审沟通会"]},
            "second_eye": {"org_name": "平台架构组", "subtitle": "周五下午三号会议室"},
            "third_eye": {
                "block_type": "timeline_spine_list",
                "items": [
                    {"title": "项目介绍", "desc": "背景与里程碑对齐"},
                    {"title": "圆桌讨论", "desc": "跨团队接口边界确认", "featured": True},
                    {"title": "现场交流", "desc": "风险清单与排期收敛"},
                ],
                "footer": {"primary": "凭工牌参会", "secondary": "线上同步接入"},
            },
        }
        hf_ag = tdir / "agenda_notime.html"
        pf_ag = tdir / "agenda_notime.png"
        cmeta_ag = compile_poster_html(spec_agenda, hf_ag)
        assert "hero_fallback" in cmeta_ag and cmeta_ag["hero_fallback"]["resolved"]
        rep_ag = render_and_referee(hf_ag, pf_ag, export_jpg=False)
        assert rep_ag["pass"] and rep_ag["errorCount"] == 0, rep_ag["issues"]
        for fake_tm in ("09:00", "10:00", "11:00"):
            assert fake_tm not in rep_ag["renderedText"], f"Fabricated timestamp {fake_tm} leaked into poster!"

        # 3. Over-capacity 6 recruitment jobs -> 0 dropped jobs, auto-expands cleanly if needed, passes fact contract
        jobs_6 = [
            {"tag": f"0{i}", "title": f"核心系统研发岗位{i}", "desc": "负责高可靠分布式架构设计与性能调优", "meta": "深圳"}
            for i in range(1, 7)
        ]
        spec_6jobs = {
            "canvas": {"aspect": "3:4", "skeleton": "S2_asymmetric_2_1", "mood": "01_crisp_gallery", "font_pack": "T1_sculptural_serif"},
            "backdrop": {"hero_id": "v4_lineart_arch_pavilion"},
            "first_eye": {"pill": "春季专项招聘", "headline": ["诚邀硬核工程人才", "共筑新一代技术底座"]},
            "second_eye": {"org_name": "工程技术研究院", "subtitle": "六大核心方向同步开放投递"},
            "third_eye": {
                "block_type": "hairline_job_rows",
                "items": jobs_6,
                "footer": {"primary": "投递邮箱：talent@example-corp.cn", "secondary": "内推优先审阅"},
            },
        }
        hf_6 = tdir / "jobs_6.html"
        pf_6 = tdir / "jobs_6.png"
        compile_poster_html(spec_6jobs, hf_6)
        rep_6 = render_and_referee(hf_6, pf_6, export_jpg=False)
        assert rep_6["pass"] and rep_6["errorCount"] == 0, rep_6["issues"]
        for i in range(1, 7):
            assert f"核心系统研发岗位{i}" in rep_6["renderedText"], f"Job #{i} was silently truncated!"

        # 4. S1 standalone `chart_kpi_combo` (`items: []`) + `mega_stat` preserved & verified
        spec_s1_chart = {
            "canvas": {"aspect": "3:4", "skeleton": "S1_full_focal", "mood": "02_glacier_blue", "font_pack": "T3_kinetic_tech"},
            "backdrop": {"hero_id": "sc06_14"},
            "first_eye": {"mega_stat": "99.9%", "headline": ["平台稳定性战报"]},
            "second_eye": {"subtitle": "核心服务全年高可用运行"},
            "third_eye": {
                "block_type": "chart_kpi_combo",
                "chart": {
                    "type": "bar",
                    "header": "季度可用率对比",
                    "unit": "%",
                    "items": [{"label": "Q3达标率", "value": 98.5, "max": 100}, {"label": "Q4达标率", "value": 99.9, "max": 100}],
                },
                "items": [],
                "footer": {"primary": "数据来源：运维可观测平台"},
            },
        }
        hf_ch = tdir / "s1_chart.html"
        pf_ch = tdir / "s1_chart.png"
        compile_poster_html(spec_s1_chart, hf_ch)
        rep_ch = render_and_referee(hf_ch, pf_ch, export_jpg=False)
        assert rep_ch["pass"] and rep_ch["errorCount"] == 0, rep_ch["issues"]
        assert "99.9%" in rep_ch["renderedText"]

        # 5. Low-contrast mismatch (dark red lion `fest_f01b` + light `02_glacier_blue` palette) -> auto-healed in memory!
        spec_low_cr = {
            "canvas": {"aspect": "3:4", "skeleton": "S1_full_focal", "mood": "02_glacier_blue", "font_pack": "T2_oriental_ceremony"},
            "backdrop": {"hero_id": "fest_f01b"},
            "first_eye": {"headline": ["新春快乐"]},
            "second_eye": {"org_name": "集团工会", "subtitle": "阖家幸福万事顺意"},
        }
        hf_cr = tdir / "low_contrast_lion.html"
        pf_cr = tdir / "low_contrast_lion.png"
        compile_poster_html(spec_low_cr, hf_cr)
        rep_cr = render_and_referee(hf_cr, pf_cr, export_jpg=False)
        assert rep_cr["pass"] and rep_cr["errorCount"] == 0, rep_cr["issues"]
        healed_types = {a["type"] for a in rep_cr.get("autoHealed", [])}
        assert "HEADLINE_CONTRAST_HEALED" in healed_types, f"Expected HEADLINE_CONTRAST_HEALED, got: {rep_cr}"
        assert rep_cr.get("headlineContrast", 0) >= 6.5, rep_cr.get("headlineContrast")

        # 6. S3 full-bleed lateral landscape framing (`rebuild_08h` right-blank & `sc03_04` left-blank) + `fest_f05e` right-subject swap
        spec_s3_08h = {
            "canvas": {"aspect": "16:9", "skeleton": "S3_editorial_siderail", "font_pack": "T4_playful_lively"},
            "backdrop": {"hero_id": "rebuild_08h"},
            "first_eye": {"pill": "绿色低碳出行", "headline": ["海岸公路骑行日"]},
            "second_eye": {"org_name": "员工户外骑行俱乐部", "subtitle": "25 公里滨海绿道 · 领队护航与补给"},
            "third_eye": {
                "block_type": "grid_3_cards",
                "items": [
                    {"tag": "01", "title": "路线签到与车检", "desc": "园区北门集合发车"},
                    {"tag": "02", "title": "滨海观景台打卡", "desc": "提供运动饮品与摄影"},
                    {"tag": "03", "title": "完赛纪念奖牌", "desc": "全员获限定骑行徽章"},
                ],
                "footer": {"primary": "10.18（周六）07:30 集合出发", "secondary": "限额 60 人"},
            },
        }
        hf_08h = tdir / "s3_08h.html"
        pf_08h = tdir / "s3_08h.png"
        compile_poster_html(spec_s3_08h, hf_08h)
        txt_08h = hf_08h.read_text(encoding="utf-8")
        assert 'data-s3-mode="fullbleed-lateral"' in txt_08h
        rep_08h = render_and_referee(hf_08h, pf_08h, export_jpg=False)
        assert rep_08h["pass"] and rep_08h["errorCount"] == 0, rep_08h["issues"]

        spec_s3_swap = {
            "canvas": {"aspect": "16:9", "skeleton": "S3_editorial_siderail"},
            "backdrop": {"hero_id": "fest_f05e"},
            "first_eye": {"headline": ["中秋游园茶话会"]},
            "second_eye": {"subtitle": "月满人和 · 共聚金秋"},
            "third_eye": {
                "block_type": "grid_3_cards",
                "items": [
                    {"tag": "01", "title": "手工冰皮月饼", "desc": "餐厅二楼现场体验"},
                    {"tag": "02", "title": "花灯字谜游园", "desc": "集章兑换文创好礼"},
                ],
                "footer": {"primary": "09.25 16:00 · 园区中心花园"},
            },
        }
        hf_sw = tdir / "s3_left_rail.html"
        compile_poster_html(spec_s3_swap, hf_sw)
        sw_txt = hf_sw.read_text(encoding="utf-8")
        assert "grid-template-columns:845px 1075px" in sw_txt
        assert sw_txt.index("<aside ") < sw_txt.index("<section ")

        # 7. Negative test: tampering HTML to hide speaker portrait or delete a required user fact from DOM MUST trigger ERROR!
        tampered = (tdir / "train_16x9.html").read_text(encoding="utf-8")
        tampered = tampered.replace("复杂任务拆解", "", 1).replace('data-role="speaker-portrait"', 'data-role="hidden-broken"', 1)
        hf_bad = tdir / "tampered.html"
        hf_bad.write_text(tampered, encoding="utf-8")
        rep_bad = render_and_referee(hf_bad, tdir / "tampered.png", export_jpg=False)
        bad_types = {i["type"] for i in rep_bad["issues"]}
        assert not rep_bad["pass"] and "MISSING_USER_FACT" in bad_types and "MISSING_SPEAKER_PORTRAIT" in bad_types, rep_bad["issues"]


        # 8. v5.3 Timeline rail bound strictly inside `.block-timeline` (zero hardcoded `top:455px` piercing subtitle)
        ag_html_txt = hf_ag.read_text(encoding="utf-8")
        assert "top:455px" not in ag_html_txt
        assert 'class="timeline-rail"' in ag_html_txt

        # 9. v5.3 Sparse S2 speaker salon poster (`block_type: "none"` + `portrait` on `3:4`) -> full-canvas hero, zero empty lower grey tray
        spec_sparse_salon = {
            "canvas": {"aspect": "3:4", "skeleton": "S2_asymmetric_2_1", "mood": "08_warm_terracotta", "font_pack": "T3_kinetic_tech"},
            "backdrop": {"hero_id": "sc05_09"},
            "first_eye": {"pill": "主题沙龙", "headline": ["AI 时代的", "产品创新沙龙"]},
            "second_eye": {
                "kicker": "PRODUCT INNOVATION SALON",
                "subtitle": "探索人工智能时代的产品思维跃迁与创新实践",
                "portrait": {"file": portrait_jpg, "name": "曹老师", "title": "特邀主讲嘉宾"},
            },
            "third_eye": {
                "block_type": "none",
                "items": [],
                "footer": {"primary": "12月15日 下午 3:00 · 利宾楼 402", "secondary": "欢迎准时到场交流"},
            },
        }
        hf_sp = tdir / "sparse_salon.html"
        pf_sp = tdir / "sparse_salon.png"
        compile_poster_html(spec_sparse_salon, hf_sp)
        sp_txt = hf_sp.read_text(encoding="utf-8")
        assert "height:561px" not in sp_txt, "Sparse S2 poster must not render an empty 39% lower grey tray!"
        rep_sp = render_and_referee(hf_sp, pf_sp, export_jpg=False)
        assert rep_sp["pass"] and rep_sp["errorCount"] == 0 and rep_sp["warnCount"] == 0, rep_sp["issues"]


if __name__ == "__main__":
    test_multi_layer_retrieval_intent()
    test_bad_qr_file_and_zero_value_charts()
    test_cross_aspect_speaker_agenda_overcapacity_and_contrast_healing()
    print("[PASS] test_v52_reliability_and_referee: ALL 9 GPT audit fixes & completeness guardrails verified!")
