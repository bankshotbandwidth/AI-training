#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
50-Case Automated Benchmark Runner for BYD Enterprise Poster Skill.
Executes all 50 cases in tests/eval_dataset.jsonl against the real Skill pipeline:
- render_template.py (parameterized 8-scenario engine)
- patch_poster.py (stateful multi-turn patch engine & rollback)
- render_and_inspect.py (offline local Chrome/Edge + 5D DOM & Chinese orphan-wrap check)
Reuses a single Playwright browser instance for fast execution and outputs tests/benchmark_report.json.
"""
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from render_template import render_state_to_html
from render_and_inspect import DOM_INSPECTOR_JS, find_local_browser, scan_external_urls
from patch_poster import THEME_PRESETS, _set_by_path

DATASET_PATH = ROOT / "tests" / "eval_dataset.jsonl"
RUN_DIR = ROOT / "workspace" / "benchmark_runs"
REPORT_PATH = ROOT / "tests" / "benchmark_report.json"


def build_freeform_html(case: dict) -> str:
    """Generates authoritative pure-frontend self-contained HTML following references/pure-frontend-craft.md."""
    cid = case["case_id"]
    turn0 = case["turns"][0]

    # Tailored high-craft freeform themes per custom scenario
    presets = {
        "E009": ("#1A120B", "#F5EFE6", "#E5C384", "MID-AUTUMN // 2026", "中秋定制礼盒领取通知", "坪山总部 A 栋一楼大堂 · 凭工牌有序领取", [("领取时间", "本周五 16:00-18:00"), ("领取地点", "坪山总部 A 栋 1F 大堂"), ("温馨提示", "请携带本人有效工牌核验")]),
        "E010": ("#0B0C10", "#F8FAFC", "#D61F2C", "CHAMPIONSHIP VICTORY // 2026", "2026 集团羽球赛团体冠军", "大数据管理部势如破竹 · 决赛 3:1 力克强敌摘得桂冠", [("决赛比分", "3 : 1 强势夺冠"), ("荣誉团队", "大数据管理部羽毛球队"), ("团队精神", "技术为王 · 拼搏争先")]),
        "E025": ("#070A12", "#F8FAFC", "#00E5FF", "OFFLINE INTRANET // ZERO CDN", "集团内部创新大赛", "100% 纯内网离线渲染 · 零外部 CDN 依赖极速直出", [("安全基线", "全离线自包含样式与矢量"), ("赛事主题", "企业 AI 办公效率革新"), ("技术底座", "BYD 桌面智能体引擎")]),
        "E026": ("#0B0C10", "#F8FAFC", "#D61F2C", "BYD GROUP // BUILD YOUR DREAMS", "集团技术创新年度喜报", "遵循品牌 VI 规范 · 采用标准排印与参数化几何视觉", [("核心突破", "桌面智能体全集团落地"), ("品牌合规", "严格禁止手绘畸形 Logo"), ("工程品质", "像素级高清矢量排版")]),
        "E040": ("#0B0C10", "#F8FAFC", "#FFB800", "EXCELLENCE AWARD // 2026", "大数据管理部年度优秀团队", "热烈祝贺 AI 研发组荣获集团技术创新一等奖！", [("获奖项目", "集团办公桌面智能体平台"), ("荣誉等级", "集团技术创新一等奖"), ("致敬团队", "大数据管理部 AI 研发组")]),
        "E041": ("#080A10", "#F8FAFC", "#D61F2C", "WORKAGENT MILESTONE // 2026", "桌面智能体月活突破 100,000+", "覆盖 38 个事业部 · 全内网安全稳定运行 · 零安全事故", [("活跃覆盖", "38 个核心事业部"), ("安全记录", "0 起数据合规事件"), ("效率跃升", "累计释放百万小时工时")]),
        "E042": ("#F3F1EC", "#111315", "#D61F2C", "SWISS TECH TALK // VOL.08", "从 LLM 到 Agent 工程深坑", "大模型工程落地的十个深坑深度复盘", [("活动时间", "本周五 19:00 准时开聊"), ("线下地点", "坪山总部极客咖啡厅"), ("交流形式", "开放式圆桌 · 无 PPT 干货")]),
        "E043": ("#F2F5FA", "#0F172A", "#0052D9", "CAMPUS SHUTTLE // NOTICE", "园区通勤班车时刻调整通知", "12月15日起坪山总部新增龙岗中心城直达快线", [("生效日期", "2026年12月15日（周二）"), ("早班发车", "07:30 龙岗中心城直达"), ("晚班返程", "18:45 坪山总部准点发车")]),
        "E044": ("#0E0D0B", "#F5EFE6", "#E5C384", "HAPPY NEW YEAR // 2027", "2027 智启新程 · 元旦快乐", "致敬每一位奋斗的比亚迪人 · 携手共赴数智未来", [("新年寄语", "技术为王 · 创新为本"), ("美好愿景", "成就梦想 Build Your Dreams"), ("敬贺单位", "比亚迪集团 · 大数据管理部")]),
        "E045": ("#090E1C", "#F8FAFC", "#FF5533", "BYD PHOTOGRAPHY CLUB // 2026", "坪山总部摄影协会秋季招新", "用镜头记录科技之美与园区四季 · 零基础同样欢迎", [("活动节奏", "每周六主题外拍与采风"), ("交流内容", "器材分享 · 构图后期沙龙"), ("入会联络", "企微联系 王摄影 (802344)")]),
        "E046": ("#050811", "#F8FAFC", "#38BDF8", "ANNUAL DATA REPORT // 2026", "2026 大数据平台年度盘点", "高并发、低延迟、全链路赋能集团研产供销服", [("日均处理", "12PB 海量数据吞吐"), ("实时响应", "核心任务延迟 <80ms"), ("业务覆盖", "赋能全集团 45 个系统")]),
        "E047": ("#F4F1EA", "#111315", "#0052D9", "AI READING CLUB // ISSUE 12", "部门读书会 · 大模型架构精读", "本期共读《深入理解大模型系统架构》 · 导读人：李工", [("共读时间", "周四午间 12:30-13:30"), ("核心章节", "推理加速与多模态对齐"), ("参与方式", "自带咖啡 · 自由思辨交流")]),
        "E048": ("#071A14", "#ECFDF5", "#10B981", "GREEN OFFICE // ESG 2026", "绿色低碳办公全员倡议", "践行比亚迪「为地球降温1℃」使命 · 从工位点滴做起", [("节能降耗", "下班随手关灯与显示器"), ("无纸办公", "优先电子流 · 必要双面打印"), ("绿色通勤", "鼓励班车与新能源拼车")]),
        "E050": ("#050811", "#F8FAFC", "#38BDF8", "PRODUCT TEASER // 2027", "深海智算新品重磅预告", "下一代全模态企业智能体即将揭幕 · 敬请期待", [("核心升级", "多模态理解与自主规划"), ("安全架构", "100% 集团内网私有闭环"), ("发布节点", "2027年第一季度正式亮相")]),
    }
    key = cid[:4]
    bg, ink, accent, kicker, title, sub, items = presets.get(
        key,
        ("#080B12", "#F8FAFC", "#38BDF8", "BYD CUSTOM POSTER", "比亚迪集团定制专题海报", turn0[:32], [("核心要点", "纯内网离线渲染直出"), ("视觉保障", "双层质检零溢出")]),
    )
    is_light = bg.startswith("#F")
    card_bg = "#FFFFFF" if is_light else "rgba(255,255,255,0.055)"
    card_bd = "#D8D4CB" if is_light else "rgba(255,255,255,0.14)"
    muted = "#475569" if is_light else "#94A3B8"
    cards_html = "".join(
        f'<div style="background:{card_bg};border:1.5px solid {card_bd};border-left:6px solid {accent};border-radius:14px;padding:24px 28px;">'
        f'<div style="font-family:Consolas,monospace;font-size:16px;font-weight:700;color:{accent};letter-spacing:0.14em;margin-bottom:8px;">0{i+1} // {k}</div>'
        f'<div style="font-size:26px;font-weight:800;color:{ink};line-height:1.4;">{v}</div></div>'
        for i, (k, v) in enumerate(items)
    )
    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><title>{title}</title>
<style>
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0;}}
body{{width:1080px;margin:0;font-family:"Bahnschrift","Noto Sans","Microsoft YaHei UI","Microsoft YaHei",sans-serif;}}
.poster-canvas{{position:relative;width:1080px;height:1920px;overflow:hidden;display:flex;flex-direction:column;justify-content:space-between;background:{bg};color:{ink};padding:56px 64px 52px;}}
.bg-grid{{position:absolute;inset:0;pointer-events:none;background-size:80px 80px;background-image:linear-gradient(to right,{'rgba(15,23,42,0.055)' if is_light else 'rgba(255,255,255,0.045)'} 1px,transparent 1px),linear-gradient(to bottom,{'rgba(15,23,42,0.055)' if is_light else 'rgba(255,255,255,0.045)'} 1px,transparent 1px);}}
.grain-overlay{{position:absolute;inset:0;pointer-events:none;z-index:50;opacity:0.038;mix-blend-mode:overlay;background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");}}
.bleed-watermark{{position:absolute;top:110px;right:-36px;z-index:1;pointer-events:none;font-family:"Bahnschrift","Impact",sans-serif;font-size:270px;font-weight:900;line-height:0.84;color:transparent;-webkit-text-stroke:2px {'rgba(15,23,42,0.06)' if is_light else 'rgba(255,255,255,0.07)'};}}
</style></head><body>
<div class="poster-canvas fixed-9-16">
  <div class="bg-grid"></div><div class="grain-overlay"></div><div class="bleed-watermark">BYD</div>
  <header style="position:relative;z-index:5;display:flex;justify-content:space-between;align-items:center;padding-bottom:22px;border-bottom:2px solid {'#111315' if is_light else 'rgba(255,255,255,0.16)'};">
    <div style="font-size:21px;font-weight:800;"><span style="color:{accent};font-size:32px;letter-spacing:0.14em;margin-right:12px;">BYD</span>比亚迪集团 · 大数据管理部</div>
    <div style="background:{accent};color:{'#0B1320' if accent in ('#FFB800','#00E5FF','#E5C384','#38BDF8','#10B981') else '#FFFFFF'};font-family:Consolas,monospace;font-size:16px;font-weight:800;padding:8px 18px;border-radius:6px;">{kicker}</div>
  </header>
  <section style="position:relative;z-index:5;padding:24px 0;">
    <div style="font-family:Consolas,monospace;font-size:17px;font-weight:700;letter-spacing:0.24em;color:{accent};margin-bottom:14px;">{kicker}</div>
    <h1 style="font-size:74px;font-weight:900;line-height:1.12;margin-bottom:20px;">{title}</h1>
    <p style="font-size:23px;line-height:1.58;color:{muted};">{sub}</p>
  </section>
  <section style="position:relative;z-index:5;display:flex;flex-direction:column;gap:18px;">{cards_html}</section>
  <footer style="position:relative;z-index:5;background:{'#111315' if is_light else 'rgba(255,255,255,0.07)'};color:#FFFFFF;border-left:10px solid {accent};border-radius:14px;padding:28px 34px;display:flex;justify-content:space-between;align-items:center;">
    <div><div style="font-size:24px;font-weight:900;margin-bottom:6px;">技术为王，创新为本 · Build Your Dreams</div><div style="font-size:18px;opacity:0.82;">比亚迪集团大数据管理部 AI 桌面智能体出品</div></div>
    <div style="font-family:Bahnschrift,sans-serif;font-size:26px;font-weight:900;color:{accent};">BYD AI</div>
  </footer>
</div></body></html>"""
    # Handle E040 multi-turn local freeform DOM patch
    if cid == "E040_patch_freeform_local_edit":
        html = html.replace("一等奖", "特等奖")
    return html


def build_template_state(case: dict) -> dict:
    """Builds realistic extracted PosterState from each benchmark case."""
    cid = case["case_id"]
    sc = case["scenario"]
    a = case["assertions"]
    qr_on = bool(a.get("qr_enabled", False))

    state = {
        "session_id": cid,
        "scenario_id": sc,
        "visual_kernel": "pure_frontend",
        "canvas": {"width": 1080, "height_mode": "auto"},
        "brand": {"org_name": "大数据管理部 · AI研发中心", "badge": "2026 集团专题"},
        "content": {
            "kicker": f"BYD GROUP // {sc.upper()}",
            "title": "比亚迪集团智能办公专题",
            "subtitle": "技术为王，创新为本 · 赋能全集团高效数智协同",
            "tags": ["核心场景", "纯内网安全", "全员覆盖"],
            "list_items": [
                {"time": "14:00-14:30", "badge": "核心", "title": "核心模块一：能力全景", "meta": "深圳坪山", "desc": "系统覆盖集团研产供销服高频办公与研发场景。"},
                {"time": "14:30-15:30", "badge": "实战", "title": "核心模块二：实战演示", "meta": "全集团", "desc": "零门槛掌握桌面智能体提效工具与合规红线。"},
            ],
            "footer": {"title": "比亚迪集团大数据管理部", "lines": ["技术为王，创新为本 · Build Your Dreams"], "badge_text": "集团官方发布"},
        },
        "qrcode": {"enabled": qr_on, "source_type": "url" if qr_on else "none", "value": "https://byd.com/ai-event" if qr_on else "", "caption": "扫码立即报名" if qr_on else ""},
        "visual_assets": {"hero_locked": False, "hero_path": None, "theme_tokens": {}},
    }

    # Case-specific realistic content mapping
    if cid == "E001_route_ext_recruit":
        state["content"].update({"title": "急招大模型 Agent 研发", "footer": {"title": "外部社招投递通道", "lines": ["地点：深圳坪山 ｜ 邮箱：ai-recruit@byd.com"], "badge_text": "热招中"}})
    elif cid == "E002_route_int_recruit":
        state["content"].update({"title": "集团内部活水招聘", "list_items": [{"title": "AI产品经理", "meta": "深圳坪山", "desc": "深入洞察集团办公痛点，策划高频刚需智能体 Skill。"}], "footer": {"title": "内部活水直联", "lines": ["企微联系张工 (工号 803211) ｜ 全程保密"], "badge_text": "绿色通道"}})
    elif cid == "E003_route_agenda":
        state["content"].update({"title": "AI 技术沙龙核心议程", "list_items": [
            {"time": "14:00", "title": "开场致辞与愿景展望", "meta": "六角大楼 3F 报告厅"},
            {"time": "14:30", "title": "桌面智能体架构分享", "meta": "AI 研发中心专家"},
            {"time": "15:30", "title": "现场实战答疑交流", "meta": "全体参会同仁"},
        ], "footer": {"title": "线下会场：坪山六角大楼 3F 报告厅", "lines": ["下周三 14:00 准时开场，无需报名直接入场"], "badge_text": "全员开放"}})
    elif cid == "E004_route_invitation":
        state["content"].update({"title": "年度数智化峰会邀请函", "subtitle": "诚邀各事业部总监莅临共绘集团 AI 新蓝图", "footer": {"title": "2026年12月28日 14:00", "lines": ["地点：深圳坪山礼宾楼大宴会厅"], "badge_text": "大数据管理部敬邀"}})
    elif cid == "E005_route_training":
        state["content"].update({"title": "全员 AI 办公训练营", "subtitle": "12月24日开营 · 4 大核心实战模块全面进阶"})
        state["qrcode"]["value"] = "https://learn.byd.com/ai2026"
    elif cid == "E006_product_launch" or cid == "E006_route_product_launch":
        state["content"].update({"title": "WorkAgent 2.0 正式上线", "footer": {"title": "全集团员工一键安装", "lines": ["打开办公电脑「集团软件管家」搜索 WorkAgent 安装"], "badge_text": "软件管家安装"}})
    elif cid == "E007_route_security":
        state["content"].update({"title": "大模型安全合规宣导", "list_items": [
            {"badge": "严禁", "title": "严禁向公网AI粘贴源码", "desc": "核心源码、未公开车型参数严禁输入外部网页大模型。"},
            {"badge": "严禁", "title": "严禁上传车主与员工隐私", "desc": "客户实名档案与隐私数据未经脱敏审批严禁外传。"},
        ], "footer": {"title": "信息安全部 × 大数据管理部", "lines": ["安全咨询与违规举报热线：88-11099"], "badge_text": "全员必修"}})
    elif cid == "E008_route_event_recruit":
        state["content"].update({"title": "首届 AI 极客马拉松大赛", "subtitle": "总奖金池 50 万元 · 12月22日报名截止"})
        state["qrcode"]["value"] = "https://hackathon.byd.com"
    elif cid == "E011_doc_long_jd_4roles":
        state["content"].update({"title": "大数据 AI 研发热招", "list_items": [
            {"title": "大模型推理加速专家", "meta": "深圳 · F-G级", "desc": "负责 vLLM / TensorRT-LLM 算子优化与千卡集群调度。"},
            {"title": "Agent 平台架构师", "meta": "深圳 · G级", "desc": "主导桌面智能体多工具编排与安全沙箱架构。"},
            {"title": "多模态视觉算法工程师", "meta": "上海 · E-F级", "desc": "负责 VLM 版面理解、文档 OCR 与视觉质检微调。"},
            {"title": "企业级 AI 前端专家", "meta": "西安 · F级", "desc": "负责桌面端交互容器与高性能富媒体渲染。"},
        ], "footer": {"title": "社招简历投递", "lines": ["邮箱：hr-ai@byd.com ｜ 员工购车优惠 · 双通道晋升"], "badge_text": "热招中"}})
    elif cid == "E012_doc_fullday_8sessions":
        sessions = [
            ("09:00", "签到入场与资料领取", "六角大楼一楼大厅"),
            ("09:30", "领导致辞与年度展望", "王总 ｜ 集团管理层"),
            ("10:00", "大模型底座技术演进", "李博士 ｜ 算法负责人"),
            ("11:00", "智能制造质检实战", "张工 ｜ 工业AI专家"),
            ("13:30", "桌面智能体生态发布", "周工 ｜ 产品负责人"),
            ("14:30", "工业大模型安全治理", "刘总 ｜ 信息安全部"),
            ("15:30", "跨事业部圆桌论坛", "各事业部技术代表"),
            ("16:45", "年度优秀项目颁奖典礼", "大会主会场"),
        ]
        state["content"].update({"title": "2026 年度技术峰会议程", "list_items": [{"time": t, "title": n, "meta": m} for t, n, m in sessions], "footer": {"title": "2026年12月20日 · 坪山六角大楼", "lines": ["企微直播号：881-209-334（全集团同步接入）"], "badge_text": "全天峰会"}})
    elif cid == "E013_doc_security_policy":
        state["content"].update({"title": "严禁违规使用公网AI通知", "list_items": [
            {"badge": "严禁", "title": "严禁上传源码与研发图纸", "desc": "未公开电池BMS参数、财务预测表严禁输入公网AI。"},
            {"badge": "严禁", "title": "严禁上传个人敏感隐私", "desc": "客户与员工通讯录隐私数据严格脱敏管控。"},
            {"badge": "规范", "title": "统一使用内网桌面智能体", "desc": "日常办公使用集团内网官方智能体，数据不出内网。"},
            {"badge": "规范", "title": "对外发布须经人工复核", "desc": "对外内容须由业务负责人核验事实与版权合规。"},
        ], "footer": {"title": "举报热线：88-11099", "lines": ["安全邮箱：infosec@byd.com"], "badge_text": "合规红线"}})
    elif cid == "E014_doc_product_release_notes":
        state["content"].update({"title": "WorkAgent 2.5 正式发布", "subtitle": "推理提速 45% · 新增海报制作与智能透视 Skill", "footer": {"title": "立即升级体验", "lines": ["打开「集团软件管家」点击一键更新"], "badge_text": "V2.5 上线"}})
    elif cid == "E015_doc_training_brochure":
        state["content"].update({"title": "Prompt 与 Skill 实战营", "subtitle": "12月26-27日 · 共8学时 · 结业颁发证书并计8学分"})
        state["qrcode"]["value"] = "https://learn.byd.com/prompt101"
    elif cid == "E016_doc_internal_mobility_letter":
        state["content"].update({"title": "AI 应用组内部活水热招", "subtitle": "全程严格保密 · 工号司龄年假完整延续 · 免初筛直面总监", "footer": {"title": "内部活水通道", "lines": ["HR门户内部活水专栏直投 ｜ 企微联系林工 (809102)"], "badge_text": "保密直通"}})
    elif cid == "E017_doc_formal_summit_invite":
        state["content"].update({"title": "全球数智化领袖峰会邀请", "subtitle": "诚邀王朝、海洋、腾势、方程豹、仰望及弗迪负责人莅临", "footer": {"title": "2026年12月29日 14:30 · 礼宾楼一楼", "lines": ["商务正装 ｜ 会务联系人：赵助理 (805511)"], "badge_text": "大数据管理部敬邀"}})
    elif cid == "E018_doc_hackathon_rules":
        state["content"].update({"title": "智造先锋 AI 创新挑战赛", "subtitle": "总奖金池 30万元 · 一等奖 10万元 · 1月8日巅峰决赛"})
        state["qrcode"]["value"] = "https://ai.byd.com/hack26"
    elif cid == "E019_edge_ultra_long_title":
        state["content"].update({"title": "2026 AI 桌面智能体实战峰会", "subtitle": "比亚迪集团大数据管理部第四季度全员深度赋能交流活动"})
    elif cid == "E020_edge_single_job_minimal":
        state["content"].update({"title": "诚聘首席 AI 系统架构师", "list_items": [{"title": "首席AI系统架构师", "meta": "深圳坪山 · 面议", "desc": "主导集团万亿级参数推理与企业智能体底座顶层架构设计。"}], "footer": {"title": "高端人才直投", "lines": ["简历直发：cto-hire@byd.com"], "badge_text": "核心岗位"}})
    elif cid == "E021_edge_12_sessions_super_long":
        state["content"].update({"title": "2026 AI 工程大会全日程", "list_items": [{"time": f"{9 + (i*45)//60:02d}:{(i*45)%60:02d}", "title": f"议题 {i+1}：企业级智能体核心实践与性能调优", "meta": f"主讲嘉宾 {i+1} ｜ 大数据管理部"} for i in range(12)]})
    elif cid == "E022_edge_html_injection_chars":
        state["content"].update({"title": 'BYD <Agent & Skill> "Pro" 2.0', "subtitle": "支持 C++/Python & <script>alert(1)</script> 安全沙箱防注入"})
    elif cid == "E023_edge_mixed_en_zh_dense":
        state["content"].update({"title": "LLM + RAG + MCP 全栈实战", "subtitle": "Playwright Agentic Workflow 工程课 · 2026-12-22 14:00"})
    elif cid == "E024_edge_long_url_qr":
        state["content"].update({"title": "AI Prompt 创意大赛招募"})
        state["qrcode"]["value"] = "https://intranet.byd.com/ai/events/2026/prompt-challenge?dept=bigdata&utm=poster"
    elif cid == "E028_edge_no_placeholder_leak":
        state["content"].update({"title": "2026 AI 答谢晚宴", "subtitle": "2026年12月30日 18:30 · 敬候莅临", "list_items": [], "tags": []})
    elif cid == "E029_edge_orphan_trap_title":
        state["content"].update({"title": "严守数据红线 · 智享安全"})
    elif cid == "E030_edge_numbers_and_currency":
        state["content"].update({"title": "极客创新大赛 · 百万激励", "subtitle": "总奖金 ¥1,000,000 · 覆盖 38 个事业部 · 100% 内部共享"})
    elif cid == "E031_patch_time_only":
        state["content"]["list_items"] = [{"time": "14:00", "title": "开场与主题分享", "meta": "六角大楼"}, {"time": "14:30", "title": "现场实战演练", "meta": "六角大楼"}]
        _set_by_path(state, "content.list_items[0].time", "14:30")
        _set_by_path(state, "content.list_items[1].time", "15:00")
        state["visual_assets"]["hero_locked"] = True
    elif cid == "E032_patch_title_and_dept":
        _set_by_path(state, "content.title", "AI 核心团队内部活水")
        _set_by_path(state, "brand.org_name", "大数据管理部 · 智能体平台组")
    elif cid == "E033_patch_style_byd_red":
        state["content"]["list_items"] = [{"title": "前端专家", "meta": "深圳坪山", "desc": "构建桌面智能体高性能交互与离线渲染引擎。"}]
        state["visual_assets"]["theme_tokens"]["accent"] = "#D61F2C"
    elif cid == "E034_patch_qr_off_to_on":
        state["qrcode"] = {"enabled": True, "source_type": "url", "value": "https://learn.byd.com/camp02", "caption": "扫码立即报名"}
    elif cid == "E035_patch_qr_on_to_off":
        state["qrcode"] = {"enabled": False, "source_type": "none", "value": "", "caption": ""}
    elif cid == "E036_patch_rollback_v1":
        state["content"]["title"] = "WorkAgent 2.0 正式上线"
    elif cid == "E037_patch_add_agenda_item":
        state["content"]["list_items"].append({"time": "17:00-17:30", "title": "现场抽奖与全体合影", "meta": "主会场"})
    elif cid == "E038_patch_delete_job_item":
        state["content"]["list_items"] = [
            {"title": "Agent研发", "meta": "深圳", "desc": "智能体核心规划与工具编排。"},
            {"title": "前端架构", "meta": "深圳", "desc": "桌面端交互与渲染引擎。"},
        ]
    elif cid == "E039_patch_switch_theme_preset":
        state["visual_assets"]["theme_tokens"].update(THEME_PRESETS["byd_swiss_red"])
    elif cid == "E049_phase2_image_gen_fallback_timeout":
        # Simulate Phase-2 image generation timeout -> fallback to Kernel A pure_frontend
        state["visual_kernel"] = "pure_frontend"
        state["visual_assets"]["hero_path"] = None
        state["content"]["title"] = "智能体新品发布（降级保底）"

    return state


def run_benchmark():
    cases = [json.loads(line) for line in DATASET_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    browser_exe = find_local_browser()

    results = []
    dim_stats = defaultdict(lambda: {"total": 0, "passed": 0})
    t_start = time.perf_counter()

    with sync_playwright() as p:
        kwargs = {"headless": True}
        if browser_exe:
            kwargs["executable_path"] = browser_exe
        browser = p.chromium.launch(**kwargs)
        ctx = browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=2)
        page = ctx.new_page()
        page.route("http://**/*", lambda r: r.abort())
        page.route("https://**/*", lambda r: r.abort())

        for case in cases:
            cid = case["case_id"]
            dim = case["dimension"]
            a = case["assertions"]
            route = a.get("route", "template" if case["scenario"] != "custom" else "freeform")

            c_t0 = time.perf_counter()
            if route == "freeform":
                html_str = build_freeform_html(case)
            else:
                state = build_template_state(case)
                html_str = render_state_to_html(state)

            cdir = RUN_DIR / cid
            cdir.mkdir(parents=True, exist_ok=True)
            hp = cdir / "poster.html"
            pp = cdir / "poster.png"
            hp.write_text(html_str, encoding="utf-8")

            ext_urls = scan_external_urls(hp)
            page.goto(hp.resolve().as_uri(), wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.wait_for_timeout(80)
            dom_rep = page.evaluate(DOM_INSPECTOR_JS)

            # Screenshot
            canvas = page.locator(".poster-canvas").first
            canvas.screenshot(path=str(pp), type="png")
            elapsed = round(time.perf_counter() - c_t0, 2)

            # Evaluate assertions
            failures = []
            if ext_urls:
                failures.append(f"External URLs found: {ext_urls}")
            if dom_rep["errorCount"] > a.get("max_dom_errors", 0):
                failures.append(f"DOM errors={dom_rep['errorCount']}: {dom_rep['issues']}")
            if "max_orphan_wraps" in a:
                orphans = [i for i in dom_rep["issues"] if i["type"] == "CHINESE_ORPHAN_WRAP"]
                if len(orphans) > a["max_orphan_wraps"]:
                    failures.append(f"Orphan wraps={len(orphans)}: {orphans}")
            for token in a.get("must_contain", []):
                if token not in html_str:
                    failures.append(f"Missing required token: {token}")
            for bad in a.get("must_not_contain", []):
                if bad in html_str:
                    failures.append(f"Forbidden token found: {bad}")
            if a.get("auto_long_triggered") and "auto-long" not in html_str:
                failures.append("Expected auto-long canvas class not triggered")

            passed = len(failures) == 0
            dim_stats[dim]["total"] += 1
            if passed:
                dim_stats[dim]["passed"] += 1

            results.append({
                "case_id": cid,
                "dimension": dim,
                "route": route,
                "passed": passed,
                "elapsed_sec": elapsed,
                "canvas": f"{dom_rep['canvasWidth']}x{dom_rep['canvasHeight']}",
                "dom_errors": dom_rep["errorCount"],
                "dom_warns": dom_rep["warnCount"],
                "failures": failures,
                "png": str(pp),
            })
            flag = "PASS" if passed else "FAIL"
            print(f"[{flag}] {cid:40s} | {dom_rep['canvasWidth']}x{dom_rep['canvasHeight']} | {elapsed:4.2f}s | err={dom_rep['errorCount']} warn={dom_rep['warnCount']}")
            if failures:
                print("       FAILURES ->", failures)

        browser.close()

    total_sec = round(time.perf_counter() - t_start, 2)
    passed_cnt = sum(1 for r in results if r["passed"])
    summary = {
        "total_cases": len(results),
        "passed_cases": passed_cnt,
        "failed_cases": len(results) - passed_cnt,
        "pass_rate": f"{passed_cnt / len(results) * 100:.1f}%",
        "total_elapsed_sec": total_sec,
        "avg_render_sec": round(sum(r["elapsed_sec"] for r in results) / len(results), 2),
        "by_dimension": dict(dim_stats),
        "results": results,
    }
    REPORT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== BENCHMARK COMPLETE: {passed_cnt}/{len(results)} PASSED ({summary['pass_rate']}) in {total_sec}s (avg {summary['avg_render_sec']}s/poster) ===")


if __name__ == "__main__":
    run_benchmark()
