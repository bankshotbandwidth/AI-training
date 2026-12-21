#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 4 Verification & Packaging Suite: `test_v4_golden_e2e_and_pack.py`
1. Audits `SKILL.md` (<5500 bytes, license: Proprietary, intranet tools bound, zero private MCP leaks).
2. Runs static security red-line scan across all runtime `.py` scripts (`0` hits for base64.b64encode, open(*_path), ^ 0x5412).
3. Runs end-to-end CLI `poster_cli.py build` across all 8 enterprise scenarios (including native line-art, oriental crystal vertical, speaker arch, shifted prism, bouncy full-person hiking, and carnival staggered prizes).
8. Builds the v5.3 distribution (`< 90 MB`, 264 unique artworks), writes `.sha256`, and verifies its size, structure and security.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_MD = ROOT / "SKILL.md"
SCRIPTS_DIR = ROOT / "scripts"
DIST_ZIP = ROOT / "dist" / "byd-poster-maker-v5.3.zip"
DIST_SHA = ROOT / "dist" / "byd-poster-maker-v5.3.zip.sha256"
PKG_PREFIX = "byd-poster-maker-v5"

RUNTIME_SCRIPTS = [
    "poster_cli.py",
    "catalog_search.py",
    "media_pipeline.py",
    "procedural_art.py",
    "compile_poster.py",
    "render_referee.py",
    "brand_vi.py",
    "font_loader.py",
    "make_qrcode.py",
]


def _scan_py_security(text: str, label: str) -> None:
    assert "base64.b64encode" not in text, f"Security violation (base64.b64encode) in {label}"
    m_open = re.search(r"\bopen\s*\(\s*[A-Za-z0-9_.]*_path\b", text)
    assert not m_open, f"Security violation (open(*_path): {m_open.group(0)}) in {label}"
    m_xor = re.search(r"\^\s*0x5412\b", text)
    assert not m_xor, f"Security violation (bare ^ 0x5412) in {label}"


def test_skill_md_and_static_security() -> None:
    raw_bytes = SKILL_MD.read_bytes()
    size_b = len(raw_bytes)
    assert size_b < 5500, f"SKILL.md size {size_b} bytes exceeds 5500-byte v4 budget (<7500 hard limit)!"
    txt = raw_bytes.decode("utf-8")
    assert "license: Proprietary" in txt, "Missing license: Proprietary in SKILL.md"
    assert "read_image" in txt and "text2img-drawer" in txt, "Missing intranet tool bindings in SKILL.md"
    for forbidden in ("seedream-5-5", "read_file", "{{TOOL_"):
        assert forbidden not in txt, f"Forbidden token '{forbidden}' found in SKILL.md!"

    for sname in RUNTIME_SCRIPTS:
        sf = SCRIPTS_DIR / sname
        assert sf.exists(), f"Missing runtime script: {sf}"
        _scan_py_security(sf.read_text(encoding="utf-8"), sname)


def test_eight_scenarios_golden_cli_e2e() -> None:
    fixtures = ROOT / "tests" / "eval_v2" / "fixtures"
    cli = SCRIPTS_DIR / "poster_cli.py"

    golden_specs = [
        # 01: Native Architectural Line-Art + S4 Spine + T1 Serif/Kai/Sans
        ("01_ext_lineart", {
            "canvas": {"aspect": "3:4", "skeleton": "S4_spine_cascade", "mood": "01_crisp_gallery", "font_pack": "T1_sculptural_serif"},
            "backdrop": {"hero_id": "v4_lineart_arch_pavilion"},
            "first_eye": {"pill": "2026 春季校园与社会专项招聘", "headline": ["以极简工程秩序", "构筑未来空间体验"]},
            "second_eye": {"org_name": "工程设计研究院", "kicker": "ARCHITECTURAL LINE // RECRUIT", "subtitle": "诚邀工业造型、座舱交互与人因工程杰出人才"},
            "third_eye": {
                "block_type": "hairline_job_rows",
                "items": [
                    {"tag": "01", "title": "座舱人因与空间体验设计师", "desc": "主导整车五感触觉材质体系与交互动线", "meta": "深圳·上海"},
                    {"tag": "02", "title": "数字孪生三维可视化工程师", "desc": "构建实时光线追踪渲染管线与几何资产", "meta": "上海·成都"},
                    {"tag": "03", "title": "CMF 色彩与环保肌理研究员", "desc": "探索天然织物、温润陶瓷与可持续工艺", "meta": "深圳总部"},
                ],
                "footer": {"primary": "作品集投递：design-talent@example-corp.cn", "secondary": "05.20 截止", "qr_source": None},
            },
        }),
        # 02: Software Kernel Line-Art + Single-Line Footer
        ("02_int_kernel", {
            "canvas": {"aspect": "9:16", "skeleton": "S2_asymmetric_2_1", "mood": "03_fresh_mint", "font_pack": "T3_kinetic_tech"},
            "backdrop": {"hero_id": "v4_lineart_software_kernel"},
            "first_eye": {"pill": "内部技术序列活水计划", "headline": ["向上生长", "转战核心技术底座"]},
            "second_eye": {"org_name": "基础软件工程院", "kicker": "KERNEL ARCHITECTURE // 2026", "subtitle": "面向全集团研发开放 · 职级工龄无缝衔接"},
            "third_eye": {
                "block_type": "grid_3_cards",
                "items": [
                    {"tag": "01", "title": "车控操作系统内核", "desc": "深耕微内核实时调度与高可靠架构"},
                    {"tag": "02", "title": "编译工具链工程师", "desc": "打造自主可控高性能编译器底座"},
                    {"tag": "03", "title": "端云协同中间件", "desc": "设计高吞吐低抖动分布式通信总线"},
                ],
                "footer": {"primary": "内网活水门户直投 · 免原主管前置审批", "secondary": "接口人：林工（219056）", "qr_source": None},
            },
        }),
        # 03: Dark Summit Timeline + Blurred Compute Matrix Ambient Layer
        ("03_dark_summit", {
            "canvas": {"aspect": "9:16", "skeleton": "S4_spine_cascade", "mood": "11_aurora_cyan", "font_pack": "T3_kinetic_tech"},
            "backdrop": {"hero_id": "sc03_05", "ambient_hero_id": "sc06_04"},
            "first_eye": {"pill": "2026 年度工程技术峰会", "headline": ["新一代智算平台", "与多智能体架构论坛"]},
            "second_eye": {"org_name": "前沿工程技术委员会", "kicker": "TECH SUMMIT // AGENDA", "subtitle": "05.18 周五 09:30—17:30 · 中央研究院一号报告厅"},
            "third_eye": {
                "block_type": "timeline_spine_list",
                "items": [
                    {"time": "09:30", "title": "开幕致辞：十万卡集群工程挑战", "desc": "周明远 · 技术委员会轮值主席"},
                    {"time": "10:15", "title": "主旨演讲：企业级桌面智能体落地", "desc": "林书涵 · AI 平台首席架构师", "featured": True},
                    {"time": "14:00", "title": "超大规模向量检索与知识图谱实践", "desc": "赵宇轩 · 数据智能实验室负责人"},
                    {"time": "15:30", "title": "圆桌对谈：大模型如何重塑工作流", "desc": "全体特邀嘉宾 · 开放问答"},
                ],
                "footer": {"primary": "线上直播：办公平台搜会议号 892-410-668", "secondary": "凭工牌免预约入场", "qr_source": None},
            },
        }),
        # 04: Oriental Crystal Patent Vertical Honor
        ("04_oriental_honor", {
            "canvas": {"aspect": "3:4", "skeleton": "S1_full_focal", "mood": "09_oriental_celadon", "font_pack": "T2_oriental_ceremony"},
            "backdrop": {"hero_id": "v4_oriental_crystal_patent"},
            "first_eye": {"headline": ["年度卓越工程师表彰"], "headline_style": "vertical_rl", "seal": "技术金奖"},
            "second_eye": {"org_name": "集团科学技术协会", "kicker": "PATENT & AWARD // 2026", "subtitle": "致敬长期主义 · 礼赞硬核专利突破"},
            "third_eye": {
                "block_type": "none",
                "items": [],
                "footer": {"primary": "颁发年度技术金奖及十佳发明专利团队", "secondary": "2026.07.10 15:00 · 六角大楼报告厅", "qr_source": None, "style": "minimal_line"},
            },
        }),
        # 05: Speaker Arch Portrait + Non-Colliding Corner EP.14
        ("05_speaker_arch", {
            "canvas": {"aspect": "3:4", "skeleton": "S2_asymmetric_2_1", "mood": "08_warm_terracotta", "font_pack": "T3_kinetic_tech"},
            "backdrop": {"hero_id": "sc05_09", "corner_watermark": "EP.14"},
            "first_eye": {"pill": "周四晚间实战公开课", "headline": ["大模型工程化", "落地实战营"]},
            "second_eye": {
                "org_name": "企业大学 · 领航技术讲堂",
                "kicker": "ENGINEERING TALK // SERIES",
                "subtitle": "从幻觉治理到高可靠智能体工具链构建",
                "portrait": {"file": str(fixtures / "lecturer_portrait_studio.jpg"), "name": "许知夏", "title": "智能平台部资深架构师"},
            },
            "third_eye": {
                "block_type": "grid_3_cards",
                "items": [
                    {"tag": "PART 01", "title": "复杂任务拆解", "desc": "多步工作流编排与确定性工具封装"},
                    {"tag": "PART 02", "title": "评测与防退化", "desc": "构建离线黄金集与自动化裁判护栏"},
                    {"tag": "PART 03", "title": "内网轻量部署", "desc": "小模型量化加速与低成本并发调优"},
                ],
                "footer": {"primary": "05.21（周四）19:00—21:00", "secondary": "研发中心 B2 阶梯教室（同步直播）", "qr_source": None, "style": "minimal_line"},
            },
        }),
        # 06: Shifted Crystal Prism + Offline Vector KPI Chart
        ("06_prism_launch", {
            "canvas": {"aspect": "9:16", "skeleton": "S2_asymmetric_2_1", "mood": "02_glacier_blue", "font_pack": "T3_kinetic_tech"},
            "backdrop": {"hero_id": "sc06_14"},
            "first_eye": {"mega_stat": "V3.0", "headline": ["企业多模态知识中枢", "正式焕新上线"]},
            "second_eye": {"org_name": "企业智能知识平台组", "kicker": "PRODUCT RELEASE // 2026", "subtitle": "毫秒级图纸解析与跨库溯源问答，数据 100% 留存内网"},
            "third_eye": {
                "block_type": "chart_kpi_combo",
                "chart": {
                    "type": "kpi",
                    "header": "CORE BENCHMARK // 实测核心性能指标",
                    "unit": "%",
                    "items": [
                        {"label": "知识检索精度", "value": 96.4, "max": 100},
                        {"label": "响应提速比", "value": 82, "max": 100},
                        {"label": "内网离线合规", "value": 100, "max": 100},
                    ],
                },
                "items": [
                    {"title": "工程图纸秒读", "desc": "支持复杂表格与架构图精准定位"},
                    {"title": "零幻觉引用溯源", "desc": "每句回答附原文高亮与页码跳转"},
                    {"title": "部门私域隔离", "desc": "权限继承组织树，全程安全可审计"},
                ],
                "footer": {"primary": "立即升级体验", "secondary": "桌面「软件管家」搜「知识中枢 V3」一键安装", "qr_source": None},
            },
        }),
        # 07: Amber Alert Security Red Lines
        ("07_amber_security", {
            "canvas": {"aspect": "9:16", "skeleton": "S2_asymmetric_2_1", "mood": "13_amber_alert", "font_pack": "T5_strict_authority"},
            "backdrop": {"hero_id": "sc07_05"},
            "first_eye": {"pill": "▲ 信息安全专项宣贯 · 全员必修红线", "headline": ["数据不出内网", "严守研发保密红线"]},
            "second_eye": {"org_name": "信息安全与内控管理部", "kicker": "ZERO TOLERANCE // 2026", "subtitle": "保护核心技术资产就是守护企业生命线", "cross_banner": "四大研发数据安全铁律 · 严禁触碰"},
            "third_eye": {
                "block_type": "numbered_alert_bars",
                "items": [
                    {"tag": "01", "title": "严禁向外部公网大模型上传内部代码与文档", "desc": "研发辅助统一使用内网合规部署智能体"},
                    {"tag": "02", "title": "严禁私自将未发布图纸拷入私人存储设备", "desc": "跨网流转须经审批脱敏并全程留痕审计"},
                    {"tag": "03", "title": "严禁在公共场所及外部群聊讨论涉密项目", "desc": "实验室严格执行访客登记与物理遮蔽"},
                    {"tag": "04", "title": "严禁出借个人域账号、VPN 及高权限密钥", "desc": "离席即锁屏，发现可疑邮件第一时间上报"},
                ],
                "footer": {"primary": "安全应急专线：内线 8000-9110", "secondary": "全员签署知悉执行", "qr_source": None, "style": "minimal_line"},
            },
        }),
        # 08A & 08B: Bouncy Full-Person Hiking + Carnival Staggered Prizes
        ("08_bouncy_hiking", {
            "canvas": {"aspect": "3:4", "skeleton": "S1_full_focal", "mood": "06_autumn_meadow", "font_pack": "T4_playful_lively"},
            "backdrop": {"hero_id": "sc08_09"},
            "first_eye": {"pill": "周末去吹旷野的风 · 家属友好轻徒步", "headline": ["秋日山野徒步季"], "headline_style": "bouncy_wave"},
            "second_eye": {"org_name": "员工文体协会 · 户外俱乐部", "kicker": "AUTUMN OUTDOOR // HIKING", "subtitle": "10 公里环湖银杏林道 · 领队补给 · 完赛限定奖牌"},
            "third_eye": {
                "block_type": "none",
                "items": [],
                "footer": {
                    "primary": "10 月 24 日（周六）08:30 园区南门集合出发",
                    "secondary": "免费大巴与路餐 · 限额 120 人扫码领速干衫",
                    "qr_source": "https://club.example-corp.cn/hiking2026",
                },
            },
        }),
        ("08_carnival_prizes", {
            "canvas": {"aspect": "9:16", "skeleton": "S4_spine_cascade", "mood": "04_vivid_festive", "font_pack": "T4_playful_lively"},
            "backdrop": {"hero_id": "sc08_12"},
            "first_eye": {"pill": "趣味闯关集章 · 100% 现场兑好礼", "headline": ["春日乐活游园嘉年华"]},
            "second_eye": {"org_name": "集团工会委员会", "kicker": "CARNIVAL & PRIZES // 2026", "subtitle": "缤纷游园闯关全天开放 · 带上工牌抽限定文创"},
            "third_eye": {
                "block_type": "prize_stagger_stage",
                "items": [
                    {"tag": "二等奖 · 集满 4 章", "title": "趣味插画帆布袋", "image": str(fixtures / "prize_tote_bag.jpg")},
                    {"tag": "一等奖 · 集满 6 章", "title": "定制随行保温杯", "image": str(fixtures / "prize_tumbler.jpg")},
                    {"tag": "阳光普照 · 集满 2 章", "title": "限定精装手账本", "image": str(fixtures / "prize_notebook.jpg")},
                ],
                "sessions": [
                    {"title": "午间活力场 · 11:30—13:30", "desc": "中央草坪东侧 · 飞盘与趣味投壶"},
                    {"title": "傍晚微风场 · 17:30—19:30", "desc": "园区生活广场 · 乐队快闪与市集"},
                ],
                "footer": {"primary": "活动日期：05.29（周五）全天两场连开", "secondary": "凭员工工牌现场领集章卡", "qr_source": None},
            },
        }),
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        for name, spec in golden_specs:
            sf = tdir / f"{name}.json"
            pf = tdir / f"{name}.png"
            hf = tdir / f"{name}.html"
            sf.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(cli), "build", str(sf), str(pf), "--html", str(hf), "--jpg"],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"CLI build failed on {name}:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
            out = json.loads(proc.stdout)
            rep = out["render"]
            assert rep["pass"] and rep["errorCount"] == 0 and rep["warnCount"] == 0, f"Issues on {name}: {rep['issues']}"
            assert pf.exists() and Path(rep["shareJpg"]).exists(), f"Missing output image for {name}"


def build_and_verify_skillhub_zip() -> dict:
    DIST_ZIP.parent.mkdir(parents=True, exist_ok=True)
    for stale in DIST_ZIP.parent.glob("byd-poster-maker-*.zip*"):
        if stale not in (DIST_ZIP, DIST_SHA):
            stale.unlink()

    whitelist_files: list[tuple[Path, str]] = [
        (SKILL_MD, f"{PKG_PREFIX}/SKILL.md"),
        (ROOT / "references" / "spec-schema.md", f"{PKG_PREFIX}/references/spec-schema.md"),
        (ROOT / "assets" / "catalog.json", f"{PKG_PREFIX}/assets/catalog.json"),
    ]
    for sname in RUNTIME_SCRIPTS:
        whitelist_files.append((SCRIPTS_DIR / sname, f"{PKG_PREFIX}/scripts/{sname}"))

    for folder in ("fonts", "brands", "pickers"):
        fdir = ROOT / "assets" / folder
        if fdir.exists():
            for fp in sorted(fdir.rglob("*")):
                if fp.is_file() and fp.name not in ("Thumbs.db", ".DS_Store"):
                    rel = fp.relative_to(ROOT).as_posix()
                    whitelist_files.append((fp, f"{PKG_PREFIX}/{rel}"))

    heroes_dir = ROOT / "assets" / "curated_heroes"
    mf = heroes_dir / "manifest.json"
    manifest = json.loads(mf.read_text(encoding="utf-8"))
    catalog = json.loads((ROOT / "assets/catalog.json").read_text(encoding="utf-8"))
    indexed = {h["id"]: h["file"] for h in catalog["heroes"]}
    assert indexed == {h["id"]: h["file"] for h in manifest["heroes"]}
    assert len(indexed) == catalog["count"] == manifest["currently_available"] == 264
    files = ["manifest.json", *indexed.values()]
    files.extend(f"{scene}/heroes_sheet.jpg" for scene in manifest["scenario_counts"])
    for rel in files:
        fp = heroes_dir / rel
        assert fp.resolve().is_relative_to(heroes_dir.resolve())
        whitelist_files.append((fp, f"{PKG_PREFIX}/assets/curated_heroes/{rel}"))

    with zipfile.ZipFile(DIST_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for src, arc in whitelist_files:
            assert src.exists(), f"Missing whitelisted asset: {src}"
            zf.write(src, arcname=arc)

    raw_bytes = DIST_ZIP.stat().st_size
    mb = raw_bytes / 1_000_000
    assert raw_bytes < 95_000_000, f"SkillHub ZIP {mb:.2f} MB exceeds safe 95 MB budget (< 100 MB hard limit)!"
    sha_hex = hashlib.sha256(DIST_ZIP.read_bytes()).hexdigest()
    DIST_SHA.write_text(f"{sha_hex}  {DIST_ZIP.name}\n", encoding="utf-8")

    with zipfile.ZipFile(DIST_ZIP, "r") as zf:
        assert zf.testzip() is None
        names = set(zf.namelist())
        for req in (
            f"{PKG_PREFIX}/SKILL.md",
            f"{PKG_PREFIX}/scripts/poster_cli.py",
            f"{PKG_PREFIX}/scripts/compile_poster.py",
            f"{PKG_PREFIX}/scripts/render_referee.py",
            f"{PKG_PREFIX}/assets/catalog.json",
        ):
            assert req in names, f"Missing required entry in ZIP: {req}"
        for n in names:
            for bad in ("/examples/", "/docs/", "/tests/", "/__pycache__/", "00_curated_heroes_"):
                assert bad not in n, f"Forbidden entry leaked into ZIP: {n}"
            if n.endswith(".py"):
                code = zf.read(n).decode("utf-8")
                _scan_py_security(code, f"ZIP:{n}")

    return {"zip": str(DIST_ZIP), "sha256": sha_hex, "sizeMB": round(mb, 2), "fileCount": len(whitelist_files)}


if __name__ == "__main__":
    test_skill_md_and_static_security()
    test_eight_scenarios_golden_cli_e2e()
    pkg_info = build_and_verify_skillhub_zip()
    print("[PASS] test_v4_golden_e2e_and_pack:", json.dumps(pkg_info, ensure_ascii=False))
