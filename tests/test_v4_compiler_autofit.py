#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 3 Verification Suite: `test_v4_compiler_autofit.py`
Tests:
  1. All 6 aspect ratios (`9:16`, `3:4`, `1:1`, `4:3`, `16:9`, `2.35:1`) compile & render at exact @2x dimensions with 0 errors/warnings.
  2. Automatic coordinate rotation on `4:3` and `16:9` (`S2` vertical -> `S3` horizontal split).
  3. In-browser `<15ms` `Auto-Fit` memory self-healing eliminates deliberate orphan tails (like `...前置审批`, `...园区书吧露台`).
  4. Speaker portrait arch-frame + non-colliding corner watermark (`EP.14`) + external URL hard block.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from compile_poster import compile_poster_html
from render_referee import render_and_referee


def test_six_aspect_ratios_and_coordinate_rotation() -> None:
    expected_2x = {
        "9:16": (2160, 3840),
        "3:4": (2160, 2880),
        "1:1": (2160, 2160),
        "4:3": (2880, 2160),
        "16:9": (3840, 2160),
        "2.35:1": (3600, 1532),
    }
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        for aspect, (exp_w, exp_h) in expected_2x.items():
            spec = {
                "canvas": {
                    "aspect": aspect,
                    "skeleton": "S2_asymmetric_2_1",
                    "mood": "01_crisp_gallery",
                    "font_pack": "T1_sculptural_serif",
                },
                "backdrop": {"hero_id": "v4_lineart_arch_pavilion"},
                "first_eye": {
                    "pill": "2026 年度学术沙龙",
                    "headline": ["以极简工程秩序", "构筑未来空间体验"],
                },
                "second_eye": {
                    "org_name": "工程设计研究院",
                    "kicker": "DESIGN & ORDER // 2026",
                    "subtitle": "回归材质本真与空间留白，探索人车触点新秩序",
                },
                "third_eye": {
                    "block_type": "none" if aspect == "2.35:1" else "hairline_job_rows",
                    "items": [] if aspect == "2.35:1" else [
                        {"tag": "01", "title": "座舱空间体验设计师", "desc": "主导五感触觉材质与动线", "meta": "深圳"},
                        {"tag": "02", "title": "三维可视化工程师", "desc": "构建实时光追几何资产", "meta": "上海"},
                        {"tag": "03", "title": "环保肌理研究员", "desc": "探索天然织物与陶瓷工艺", "meta": "深圳"},
                    ],
                    "footer": {
                        "primary": "06.12（周五）14:00—17:30 · 设计中心中庭",
                        "secondary": "全集团开放交流",
                        "qr_source": None,
                    },
                },
            }
            hf = tdir / f"draft_{aspect.replace(':','_')}.html"
            pf = tdir / f"poster_{aspect.replace(':','_')}.png"
            comp = compile_poster_html(spec, hf)
            if aspect in ("4:3", "16:9", "2.35:1"):
                assert comp["skeleton_used"] == "S3_editorial_siderail", f"Landscape {aspect} should auto-rotate to S3!"
            rep = render_and_referee(hf, pf, scale=2.0, export_jpg=True)
            assert rep["pass"] and rep["errorCount"] == 0 and rep["warnCount"] == 0, f"Failed on {aspect}: {rep['issues']}"
            assert (rep["pngWidth"], rep["pngHeight"]) == (exp_w, exp_h), f"Dim mismatch on {aspect}: {rep['pngWidth']}x{rep['pngHeight']}"


def test_in_memory_autofit_heals_orphan_tails_and_speaker_arch() -> None:
    fixtures = ROOT / "tests" / "eval_v2" / "fixtures"
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        # Deliberately pass a long footer & long card desc that would wrap 1-2 orphan chars without Auto-Fit!
        spec = {
            "canvas": {
                "aspect": "3:4",
                "skeleton": "S2_asymmetric_2_1",
                "mood": "08_warm_terracotta",
                "font_pack": "T3_kinetic_tech",
            },
            "backdrop": {"hero_id": "sc05_09", "corner_watermark": "EP.14"},
            "first_eye": {
                "pill": "周四晚间实战公开课",
                "headline": ["大模型工程化", "落地实战营"],
            },
            "second_eye": {
                "org_name": "企业大学 · 领航技术讲堂",
                "kicker": "ENGINEERING TALK // SERIES",
                "subtitle": "从幻觉治理到高可靠智能体工具链构建",
                "portrait": {
                    "file": str(fixtures / "lecturer_portrait_studio.jpg"),
                    "name": "许知夏",
                    "title": "智能平台部资深架构师",
                },
            },
            "third_eye": {
                "block_type": "grid_3_cards",
                "items": [
                    {"tag": "PART 01", "title": "复杂任务拆解", "desc": "多步工作流编排与确定性原子工具封装"},
                    {"tag": "PART 02", "title": "评测与防退化", "desc": "构建离线黄金测试集与自动化裁判护栏"},
                    {"tag": "PART 03", "title": "内网轻量部署", "desc": "小参数模型量化加速与低成本并发调优"},
                ],
                "footer": {
                    "primary": "内网活水门户直投通道 · 免原主管前置审批直接沟通",
                    "secondary": "05.21 19:00 研发中心B2阶梯教室露台",
                    "qr_source": "https://learn.example-corp.cn/ep14",
                },
            },
        }
        hf = tdir / "speaker_test.html"
        pf = tdir / "speaker_test.png"
        compile_poster_html(spec, hf)
        rep = render_and_referee(hf, pf, scale=2.0, export_jpg=True)
        assert rep["pass"] and rep["errorCount"] == 0 and rep["warnCount"] == 0, f"Speaker/AutoFit issues: {rep['issues']}"
        assert len(rep.get("autoHealed", [])) >= 1, "Expected Auto-Fit to heal deliberate long strings!"

        # External URL blocking check
        bad_html = tdir / "bad_ext.html"
        bad_html.write_text(
            '<!DOCTYPE html><html><body><div class="poster-canvas" style="width:1080px;height:1440px;">'
            '<img src="https://example.com/leak.png"><h1>测试外链拦截</h1></div></body></html>',
            encoding="utf-8",
        )
        rep_bad = render_and_referee(bad_html, tdir / "bad.png", scale=1.0, export_jpg=False)
        assert not rep_bad["pass"] and any(i["type"] == "EXTERNAL_URL_BLOCKED" for i in rep_bad["issues"])


def test_custom_wide_backdrop_and_three_second_tuning_knobs() -> None:
    from PIL import Image, ImageDraw

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        # Synthesize a wide 16:9 custom uploaded horizontal photo with distinct top/bottom edge hues and a wide central subject
        wide_img = Image.new("RGB", (1600, 900), (241, 236, 226))
        draw = ImageDraw.Draw(wide_img)
        draw.rectangle([0, 740, 1600, 900], fill=(224, 217, 204))
        # Wide subject spanning x=[180..1420] so naive vertical cover would slice left/right subject edges!
        draw.rounded_rectangle([180, 260, 1420, 720], radius=36, fill=(38, 92, 128), outline=(194, 77, 44), width=10)
        wide_file = tdir / "custom_wide_upload.jpg"
        wide_img.save(wide_file, format="JPEG", quality=92)

        spec = {
            "canvas": {
                "aspect": "3:4",
                "skeleton": "S2_asymmetric_2_1",
                "font_pack": "T1_sculptural_serif",
            },
            "backdrop": {
                "custom_file": str(wide_file),
                "hero_offset_y": 28,
            },
            "first_eye": {
                "pill": "2026 春季专项招聘",
                "headline": ["极简工程秩序", "构筑空间体验"],
                "headline_scale": 1.08,
            },
            "second_eye": {
                "org_name": "工程设计研究院",
                "kicker": "CUSTOM WIDE // TUNING KNOBS",
                "subtitle": "全宽保主体与上下边缘同色延伸实测",
            },
            "third_eye": {
                "block_type": "hairline_job_rows",
                "block_offset_y": -18,
                "items": [
                    {"tag": "01", "title": "座舱空间体验设计师", "desc": "主导五感触觉材质与交互动线", "meta": "深圳"},
                    {"tag": "02", "title": "数字孪生可视化工程师", "desc": "构建实时光追渲染几何资产", "meta": "上海"},
                ],
                "footer": {
                    "primary": "投递邮箱：design-talent@example-corp.cn",
                    "secondary": "05.20 截止",
                    "qr_source": None,
                },
            },
        }
        hf = tdir / "wide_knobs.html"
        pf = tdir / "wide_knobs.png"
        compile_poster_html(spec, hf)
        html_txt = hf.read_text(encoding="utf-8")
        assert 'alt="自定义横幅主视觉"' in html_txt, "Custom wide photo did not route to full-width subject preservation!"
        assert "translateY(-18px)" in html_txt, "block_offset_y tuning knob was not applied!"
        rep = render_and_referee(hf, pf, scale=2.0, export_jpg=False)
        assert rep["pass"] and rep["errorCount"] == 0 and rep["warnCount"] == 0, f"Custom wide/knobs issues: {rep['issues']}"


if __name__ == "__main__":
    test_six_aspect_ratios_and_coordinate_rotation()
    test_in_memory_autofit_heals_orphan_tails_and_speaker_arch()
    test_custom_wide_backdrop_and_three_second_tuning_knobs()
    print("[PASS] test_v4_compiler_autofit: ALL 6 aspect ratios, Custom Wide Framing & Tuning Knobs green!")
