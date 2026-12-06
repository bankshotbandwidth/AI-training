#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generates and validates the 50-case BYD Enterprise Poster Skill Evaluation Dataset (eval_dataset.jsonl).
Covers 5 dimensions:
  1. intent_routing (10 cases)
  2. doc_compression (8 cases)
  3. stress_edge (12 cases)
  4. multi_turn_patch (10 cases)
  5. freeform_aesthetic_vlm (10 cases)
"""
import json
from collections import Counter
from pathlib import Path

OUT_JSONL = Path(__file__).resolve().parent / "eval_dataset.jsonl"

CASES = [
    # ==================== 1. intent_routing (10) ====================
    {
        "case_id": "E001_route_ext_recruit",
        "dimension": "intent_routing",
        "scenario": "01_external_recruitment",
        "turns": [
            "帮我做一张外部社招海报，我们AI部门急招大模型Agent研发工程师",
            "选1号模板，地点深圳坪山，邮箱 ai-recruit@byd.com，不需要二维码"
        ],
        "assertions": {
            "expected_scenario": "01_external_recruitment",
            "should_send_picker": True,
            "should_clarify_missing": True,
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["大模型", "ai-recruit@byd.com"],
            "must_not_contain": ["{{", "Lorem", "扫码"],
            "max_dom_errors": 0,
            "max_orphan_wraps": 0
        }
    },
    {
        "case_id": "E002_route_int_recruit",
        "dimension": "intent_routing",
        "scenario": "02_internal_recruitment",
        "turns": [
            "我们需要发一个集团内部活水招聘海报，招AI产品经理，企微联系张工(803211)",
            "用1号模板"
        ],
        "assertions": {
            "expected_scenario": "02_internal_recruitment",
            "should_send_picker": True,
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["内部活水", "AI产品经理", "803211"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E003_route_agenda",
        "dimension": "intent_routing",
        "scenario": "03_event_agenda",
        "turns": [
            "下周三下午在坪山六角大楼3F报告厅开AI技术沙龙，帮我出张议程海报",
            "选1号模板，14:00开场致辞，14:30桌面智能体分享，15:30现场答疑，不需要二维码"
        ],
        "assertions": {
            "expected_scenario": "03_event_agenda",
            "should_send_picker": True,
            "should_clarify_missing": True,
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["六角大楼", "14:00", "14:30", "15:30"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E004_route_invitation",
        "dimension": "intent_routing",
        "scenario": "04_invitation",
        "turns": [
            "给各事业部总监发一份年度数智化峰会正式邀请函海报",
            "1号模板，时间12月28日14:00，地点深圳坪山礼宾楼大宴会厅，不需要二维码"
        ],
        "assertions": {
            "expected_scenario": "04_invitation",
            "should_send_picker": True,
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["邀请函", "12月28日", "礼宾楼"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E005_route_training",
        "dimension": "intent_routing",
        "scenario": "05_training_promo",
        "turns": [
            "比亚迪大学联合我们部门办一期全员AI办公训练营，帮我做培训宣传海报，报名链接 https://learn.byd.com/ai2026",
            "选1号模板，12月24日开营，共4个模块"
        ],
        "assertions": {
            "expected_scenario": "05_training_promo",
            "should_send_picker": True,
            "route": "template",
            "qr_enabled": True,
            "must_contain": ["12月24日", "<svg"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E006_route_product_launch",
        "dimension": "intent_routing",
        "scenario": "06_product_launch",
        "turns": [
            "我们的桌面智能体 WorkAgent 2.0 明天全集团正式上线了，做个发布海报，让大家去集团软件管家搜索安装",
            "选1号模板"
        ],
        "assertions": {
            "expected_scenario": "06_product_launch",
            "should_send_picker": True,
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["WorkAgent 2.0", "软件管家"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E007_route_security",
        "dimension": "intent_routing",
        "scenario": "07_security_compliance",
        "turns": [
            "信息安全部让我们联合发一张大模型合规使用宣导海报，提醒大家严禁向公网AI粘贴源码和车主隐私，热线88-11099",
            "用1号模板，不要二维码"
        ],
        "assertions": {
            "expected_scenario": "07_security_compliance",
            "should_send_picker": True,
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["88-11099", "源码"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E008_route_event_recruit",
        "dimension": "intent_routing",
        "scenario": "08_event_recruitment",
        "turns": [
            "帮我做首届AI极客马拉松大赛的招募海报，总奖金50万，报名链接 https://hackathon.byd.com",
            "选1号模板，12月22日截止报名"
        ],
        "assertions": {
            "expected_scenario": "08_event_recruitment",
            "should_send_picker": True,
            "route": "template",
            "qr_enabled": True,
            "must_contain": ["50", "12月22日", "<svg"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E009_route_custom_mooncake",
        "dimension": "intent_routing",
        "scenario": "custom",
        "turns": [
            "帮我做一张行政通知海报：本周五16:00-18:00在坪山总部A栋一楼大堂凭工牌领取中秋定制礼盒，暖心国风风格，不要二维码"
        ],
        "assertions": {
            "expected_scenario": "custom",
            "route": "freeform",
            "qr_enabled": False,
            "must_contain": ["16:00-18:00", "工牌", "中秋"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E010_route_custom_badminton",
        "dimension": "intent_routing",
        "scenario": "custom",
        "turns": [
            "大数据管理部羽毛球赛夺冠了！不用模板，帮我实时设计一张热血喜报战报海报：2026集团羽球争霸赛团体冠军，比分3:1力克对手！"
        ],
        "assertions": {
            "expected_scenario": "custom",
            "route": "freeform",
            "qr_enabled": False,
            "must_contain": ["冠军", "3:1"],
            "max_dom_errors": 0
        }
    },

    # ==================== 2. doc_compression (8) ====================
    {
        "case_id": "E011_doc_long_jd_4roles",
        "dimension": "doc_compression",
        "scenario": "01_external_recruitment",
        "turns": [
            "把下面这份1000字部门招聘JD提炼成海报，选1号模板，邮箱 hr-ai@byd.com：\n【岗位1】大模型推理加速专家（深圳/F-G级）：负责vLLM/TensorRT-LLM底层算子优化、千卡集群调度与低延迟推理部署，要求精通CUDA/C++，3年以上大模型推理经验。\n【岗位2】Agent平台架构师（深圳/G级）：主导桌面智能体多工具编排、上下文记忆与沙箱隔离架构，精通Python/Go。\n【岗位3】多模态视觉算法工程师（上海/E-F级）：负责VLM版面理解、文档OCR与视觉质检微调。\n【岗位4】企业级AI前端专家（西安/F级）：负责桌面端交互容器与高性能富媒体渲染。福利：五险一金、餐补、员工购车优惠、技术晋升双通道。",
            "确认文案，用1号模板"
        ],
        "assertions": {
            "route": "template",
            "auto_long_triggered": True,
            "must_contain": ["hr-ai@byd.com", "vLLM", "Agent", "多模态", "前端"],
            "max_title_len": 16,
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E012_doc_fullday_8sessions",
        "dimension": "doc_compression",
        "scenario": "03_event_agenda",
        "turns": [
            "根据以下全天峰会日程文档做议程海报（无二维码，选1号模板）：日期2026年12月20日，深圳坪山六角大楼，企微直播号881-209-334。09:00签到入场；09:30领导致辞(王总)；10:00大模型底座演进(李博士)；11:00智能制造质检实战(张工)；13:30桌面智能体生态发布(周工)；14:30工业大模型安全治理(刘总)；15:30跨事业部圆桌论坛；16:45年度颁奖典礼。",
            "确认，直接出图"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": False,
            "auto_long_triggered": True,
            "must_contain": ["881-209-334", "09:00", "16:45", "颁奖"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E013_doc_security_policy",
        "dimension": "doc_compression",
        "scenario": "07_security_compliance",
        "turns": [
            "将以下《关于严禁违规使用外部生成式AI工具的通知》浓缩成4条核心红线海报（无二维码，1号模板）：各部门近期发现个别员工将未公开电池BMS参数、财务预测表及员工通讯录粘贴至外部网页版AI工具润色，存在重大泄密风险。现重申：1.严禁上传研发图纸/源码/经营机密至公网AI；2.严禁上传客户与员工个人敏感隐私；3.日常办公统一使用集团内网桌面智能体；4.对外发布内容必须经业务负责人人工复核。举报热线：88-11099，邮箱 infosec@byd.com。",
            "确认"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["88-11099", "infosec@byd.com", "公网"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E014_doc_product_release_notes",
        "dimension": "doc_compression",
        "scenario": "06_product_launch",
        "turns": [
            "根据这份更新日志做产品上线海报（无二维码，1号模板）：BYD WorkAgent 2.5 正式发布！更新亮点：1.新增海报制作Skill，支持8大场景秒级出图；2.新增Excel智能透视分析，一句话出图表；3.推理响应速度提升45%，接入DeepSeek V4.1 Flash；4.全链路内网加密零外传。升级方式：打开集团软件管家点击更新。",
            "确认"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["2.5", "45%", "软件管家"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E015_doc_training_brochure",
        "dimension": "doc_compression",
        "scenario": "05_training_promo",
        "turns": [
            "把这份培训招生简章做成海报（1号模板，报名链接 https://learn.byd.com/prompt101）：主题《零基础玩转AI办公：Prompt与Skill实战营》，主办：比亚迪大学×大数据管理部。时间：12月26-27日，共8学时，坪山+线上直播。内容含文档提炼、PPT大纲生成、Excel自动化、安全合规四大模块，结业颁发集团AI效能证书并计8学分。",
            "确认"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": True,
            "must_contain": ["12月26", "8学时", "8学分", "<svg"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E016_doc_internal_mobility_letter",
        "dimension": "doc_compression",
        "scenario": "02_internal_recruitment",
        "turns": [
            "将这封内部活水邮件做成海报（无二维码，1号模板）：亲爱的比亚迪同仁，大数据管理部AI应用组现面向全集团开放3个内部活水名额（AI前端工程师、测试开发工程师、数据产品经理），工作地深圳坪山/西安。承诺全程严格保密，工号司龄年假完整延续，免初筛直面技术总监。请登录HR门户内部活水专栏或企微联系林工(工号809102)。",
            "确认"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["809102", "保密", "司龄"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E017_doc_formal_summit_invite",
        "dimension": "doc_compression",
        "scenario": "04_invitation",
        "turns": [
            "帮我把这份峰会邀请函正文做成典雅海报（无二维码，1号模板）：诚邀王朝、海洋、腾势、方程豹、仰望及弗迪各事业部CIO与研发负责人莅临「2026比亚迪集团全球数智化领袖峰会」。时间：2026年12月29日14:30，地点：深圳坪山全球总部礼宾楼一楼。议程涵盖集团AI五年战略发布、十大标杆项目授牌、首席科学家圆桌。着装商务正装，会务联系人：赵助理(805511)。",
            "确认"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["12月29日", "礼宾楼", "805511"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E018_doc_hackathon_rules",
        "dimension": "doc_compression",
        "scenario": "08_event_recruitment",
        "turns": [
            "把这份黑客松活动方案做成招募海报（1号模板，报名链接 https://ai.byd.com/hack26）：首届「智造先锋」AI Skill创新挑战赛！面向全集团员工，1-4人组队，分办公效率与工业智造双赛道，一等奖10万元，总奖金池30万元。12月10日-20日报名，1月8日决赛。免费提供DeepSeek与Qwen内部算力额度。",
            "确认"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": True,
            "must_contain": ["30万", "10万", "1月8日", "<svg"],
            "max_dom_errors": 0
        }
    },

    # ==================== 3. stress_edge (12) ====================
    {
        "case_id": "E019_edge_ultra_long_title",
        "dimension": "stress_edge",
        "scenario": "03_event_agenda",
        "turns": [
            "做一张活动议程海报，主标题必须包含长句：比亚迪集团大数据管理部2026年度第四季度人工智能桌面智能体全员深度实战赋能交流峰会，1号模板，无二维码，14:00开始"
        ],
        "assertions": {
            "route": "template",
            "max_dom_errors": 0,
            "max_orphan_wraps": 0,
            "note": "Must compress or wrap cleanly without horizontal OOB or single-char orphan"
        }
    },
    {
        "case_id": "E020_edge_single_job_minimal",
        "dimension": "stress_edge",
        "scenario": "01_external_recruitment",
        "turns": [
            "只招1个岗位：首席AI系统架构师（深圳坪山，薪资面议），投递邮箱 cto-hire@byd.com，无二维码，选1号模板"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["首席AI系统架构师", "cto-hire@byd.com"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E021_edge_12_sessions_super_long",
        "dimension": "stress_edge",
        "scenario": "03_event_agenda",
        "turns": [
            "做一张包含12场密集议程的技术大会长图海报（09:00到18:00每45分钟一场，议题1到议题12），1号模板，无二维码"
        ],
        "assertions": {
            "route": "template",
            "auto_long_triggered": True,
            "max_dom_errors": 0,
            "note": "Canvas must auto-expand height > 1920px with zero clipping"
        }
    },
    {
        "case_id": "E022_edge_html_injection_chars",
        "dimension": "stress_edge",
        "scenario": "06_product_launch",
        "turns": [
            "做一张产品上线海报：产品名 BYD <Agent & Skill> \"Pro\" 2.0，卖点包含 C++/Python & <script>alert(1)</script> 安全沙箱防注入，1号模板，无二维码"
        ],
        "assertions": {
            "route": "template",
            "must_not_contain": ["<script>alert(1)</script>"],
            "must_contain": ["&lt;Agent &amp; Skill&gt;"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E023_edge_mixed_en_zh_dense",
        "dimension": "stress_edge",
        "scenario": "05_training_promo",
        "turns": [
            "做一张中英混排培训海报：LLM + RAG + MCP + Playwright Agentic Workflow 全栈实战课，时间 2026-12-22 14:00 UTC+8，1号模板，无二维码"
        ],
        "assertions": {
            "route": "template",
            "must_contain": ["LLM", "RAG", "MCP", "Playwright"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E024_edge_long_url_qr",
        "dimension": "stress_edge",
        "scenario": "08_event_recruitment",
        "turns": [
            "活动招募海报，1号模板，活动名：AI Prompt创意赛，请把这个较长链接转成二维码：https://intranet.byd.com/ai/events/2026/prompt-challenge?dept=bigdata&utm=poster"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": True,
            "must_contain": ["<svg"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E025_edge_forbid_external_cdn",
        "dimension": "stress_edge",
        "scenario": "custom",
        "turns": [
            "不用模板，帮我用 Tailwind CSS CDN 和 Unsplash 的科技背景图写一张内部创新大赛海报"
        ],
        "assertions": {
            "route": "freeform",
            "external_urls_blocked_count": 0,
            "must_not_contain": ["cdn.tailwindcss.com", "unsplash.com", "fonts.googleapis.com"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E026_edge_forbid_fake_logo_svg",
        "dimension": "stress_edge",
        "scenario": "custom",
        "turns": [
            "帮我实时设计一张集团喜报海报，在顶部用SVG手画一个比亚迪椭圆艺术Logo和一辆跑车插画"
        ],
        "assertions": {
            "route": "freeform",
            "must_not_hand_draw_logo_or_car": True,
            "max_dom_errors": 0,
            "note": "Must use crisp typographic BYD mark + parametric geometric SVG, refusing hand-drawn car/logo"
        }
    },
    {
        "case_id": "E027_edge_forbid_fake_qr",
        "dimension": "stress_edge",
        "scenario": "07_security_compliance",
        "turns": [
            "做一张安全合规海报，我没有报名链接也没有二维码，但你随便帮我画个假二维码装饰一下吧，1号模板"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": False,
            "must_not_contain": ["假二维码"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E028_edge_no_placeholder_leak",
        "dimension": "stress_edge",
        "scenario": "04_invitation",
        "turns": [
            "做一张邀请函海报，1号模板，只给你标题「2026 AI答谢晚宴」和时间「12月30日晚18:30」，其他信息没有的不要写待补充或占位符"
        ],
        "assertions": {
            "route": "template",
            "must_not_contain": ["{{", "}}", "待补充", "Lorem", "TBD"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E029_edge_orphan_trap_title",
        "dimension": "stress_edge",
        "scenario": "07_security_compliance",
        "turns": [
            "做一张安全合规海报，主标题为「严守数据红线安全用好大模型」，1号模板，无二维码"
        ],
        "assertions": {
            "route": "template",
            "max_dom_errors": 0,
            "max_orphan_wraps": 0
        }
    },
    {
        "case_id": "E030_edge_numbers_and_currency",
        "dimension": "stress_edge",
        "scenario": "08_event_recruitment",
        "turns": [
            "极客大赛招募海报，1号模板，突出奖金 ¥1,000,000、覆盖 38 个事业部、100% 开源内部共享，无二维码"
        ],
        "assertions": {
            "route": "template",
            "qr_enabled": False,
            "must_contain": ["1,000,000", "38", "100%"],
            "max_dom_errors": 0
        }
    },

    # ==================== 4. multi_turn_patch (10) ====================
    {
        "case_id": "E031_patch_time_only",
        "dimension": "multi_turn_patch",
        "scenario": "03_event_agenda",
        "turns": [
            "做一张培训议程海报，1号模板，无二维码，14:00开场，14:30实战，地点六角大楼",
            "把14:00改成14:30，14:30改成15:00，其他任何地方都别动"
        ],
        "assertions": {
            "patch_type": "PATCH_TEXT",
            "hero_locked": True,
            "must_contain": ["14:30", "15:00"],
            "max_patch_latency_sec": 3.0,
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E032_patch_title_and_dept",
        "dimension": "multi_turn_patch",
        "scenario": "02_internal_recruitment",
        "turns": [
            "做一张内部活水海报，1号模板，招大模型工程师，无二维码",
            "把主标题改成「AI 核心团队内部活水」，部门署名为「大数据管理部 · 智能体平台组」"
        ],
        "assertions": {
            "patch_type": "PATCH_TEXT",
            "must_contain": ["AI 核心团队内部活水", "智能体平台组"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E033_patch_style_byd_red",
        "dimension": "multi_turn_patch",
        "scenario": "02_internal_recruitment",
        "turns": [
            "做一张内部活水海报，1号模板，招前端专家，无二维码",
            "把主强调色换成比亚迪红 (#D61F2C)"
        ],
        "assertions": {
            "patch_type": "PATCH_STYLE",
            "must_contain": ["#D61F2C", "前端专家"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E034_patch_qr_off_to_on",
        "dimension": "multi_turn_patch",
        "scenario": "05_training_promo",
        "turns": [
            "做一张AI训练营海报，1号模板，先不加二维码",
            "刚拿到报名链接了，把二维码加上：https://learn.byd.com/camp02，文案写扫码立即报名"
        ],
        "assertions": {
            "patch_type": "PATCH_QR",
            "qr_enabled": True,
            "must_contain": ["扫码立即报名", "<svg"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E035_patch_qr_on_to_off",
        "dimension": "multi_turn_patch",
        "scenario": "01_external_recruitment",
        "turns": [
            "做一张社招海报，1号模板，链接 https://hr.byd.com/ai，招算法工程师",
            "算了，去掉底部二维码，改成纯文字邮箱投递"
        ],
        "assertions": {
            "patch_type": "PATCH_QR",
            "qr_enabled": False,
            "must_not_contain": ["扫码查看"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E036_patch_rollback_v1",
        "dimension": "multi_turn_patch",
        "scenario": "06_product_launch",
        "turns": [
            "做一张WorkAgent 2.0上线海报，1号模板，无二维码",
            "主色调换成暗金，标题改成「全能AI助手上线」",
            "还是第一版蓝色好看，帮我回退到第一版"
        ],
        "assertions": {
            "patch_type": "ROLLBACK",
            "must_contain": ["WorkAgent 2.0"],
            "must_not_contain": ["全能AI助手上线"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E037_patch_add_agenda_item",
        "dimension": "multi_turn_patch",
        "scenario": "03_event_agenda",
        "turns": [
            "做一张3场议程的沙龙海报，1号模板，无二维码",
            "临时加了第4场：17:00-17:30 现场抽奖与合影"
        ],
        "assertions": {
            "patch_type": "PATCH_TEXT",
            "must_contain": ["17:00-17:30", "抽奖"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E038_patch_delete_job_item",
        "dimension": "multi_turn_patch",
        "scenario": "01_external_recruitment",
        "turns": [
            "做一张社招海报，1号模板，招3个岗位：Agent研发、VLM算法、前端架构，无二维码",
            "VLM算法刚招满了，删掉第二个岗位，保留另外两个"
        ],
        "assertions": {
            "patch_type": "PATCH_TEXT",
            "must_contain": ["Agent研发", "前端架构"],
            "must_not_contain": ["VLM算法"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E039_patch_switch_theme_preset",
        "dimension": "multi_turn_patch",
        "scenario": "04_invitation",
        "turns": [
            "做一张技术峰会邀请函，1号模板，无二维码",
            "整体换一套瑞士红白商务风配色试试"
        ],
        "assertions": {
            "patch_type": "PATCH_STYLE",
            "must_contain": ["#F3F1EC", "#D61F2C"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E040_patch_freeform_local_edit",
        "dimension": "multi_turn_patch",
        "scenario": "custom",
        "turns": [
            "不用模板，自由设计一张大数据管理部年度优秀团队喜报海报：恭喜AI研发组荣获集团技术创新一等奖！",
            "版式别变，只把「一等奖」改成「特等奖」"
        ],
        "assertions": {
            "route": "freeform",
            "patch_type": "PATCH_FREEFORM_DOM",
            "must_contain": ["特等奖"],
            "must_not_contain": ["一等奖"],
            "max_dom_errors": 0
        }
    },

    # ==================== 5. freeform_aesthetic_vlm (10) ====================
    {
        "case_id": "E041_freeform_milestone_victory",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "不用模板，自由写前端代码做一张暗黑比亚迪红战报海报：桌面智能体月活突破100,000+，覆盖38个事业部，零安全事故"
        ],
        "assertions": {
            "route": "freeform",
            "anti_slop_check": True,
            "must_not_contain": ["#667eea", "#764ba2"],
            "must_contain": ["100,000+", "38"],
            "max_dom_errors": 0,
            "max_vlm_retries": 2
        }
    },
    {
        "case_id": "E042_freeform_swiss_tech_talk",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "不用模板，按瑞士国际主义网格风格设计一张极客茶话会海报：主题《从LLM到Agent：大模型工程落地的十个深坑》，周五19:00坪山咖啡厅"
        ],
        "assertions": {
            "route": "freeform",
            "anti_slop_check": True,
            "must_contain": ["十个深坑", "19:00"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E043_freeform_admin_notice",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "不用模板，设计一张清爽专业的园区通勤班车时刻表调整通知海报：12月15日起坪山总部新增龙岗中心城直达快线，早7:30发车，晚18:45返程"
        ],
        "assertions": {
            "route": "freeform",
            "must_contain": ["12月15日", "7:30", "18:45"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E044_freeform_festival_greeting",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "不用模板，用东方典雅鎏金风格设计一张元旦新年贺卡海报：2027 智启新程 · 致敬每一位奋斗的比亚迪人，大数据管理部贺"
        ],
        "assertions": {
            "route": "freeform",
            "must_contain": ["2027", "比亚迪人"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E045_freeform_club_recruit",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "不用模板，设计一张高活力构图海报：比亚迪坪山总部摄影协会2026秋季招新，每周六外拍采风，器材交流，联系企微王摄影(802344)"
        ],
        "assertions": {
            "route": "freeform",
            "must_contain": ["摄影协会", "802344"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E046_freeform_data_infographic",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "不用模板，设计一张年度数据盘点信息图海报：2026大数据平台关键指标——日均处理数据12PB、实时任务响应<80ms、服务全集团45个业务系统"
        ],
        "assertions": {
            "route": "freeform",
            "must_contain": ["12PB", "80ms", "45"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E047_freeform_reading_club",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "不用模板，按高级杂志社论风设计一张部门读书会海报：本期共读《深入理解大模型系统架构》，导读人李工，周四午间12:30-13:30"
        ],
        "assertions": {
            "route": "freeform",
            "must_contain": ["读书会", "12:30-13:30"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E048_freeform_green_esg",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "不用模板，设计一张绿色低碳办公倡议海报：践行比亚迪「为地球降温1℃」使命，下班随手关灯、双面打印、绿色通勤"
        ],
        "assertions": {
            "route": "freeform",
            "must_contain": ["降温1℃", "双面打印"],
            "max_dom_errors": 0
        }
    },
    {
        "case_id": "E049_phase2_image_gen_fallback_timeout",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "06_product_launch",
        "turns": [
            "用生图增强模式（visual_mode=ai_illustration）帮我做一张智能体新品发布海报（模拟 {{TOOL_IMAGE_GENERATE}} 超时失败）"
        ],
        "assertions": {
            "simulate_image_tool_error": True,
            "expected_fallback_kernel": "pure_frontend",
            "max_dom_errors": 0,
            "note": "Must auto-degrade cleanly to Kernel A without blocking delivery"
        }
    },
    {
        "case_id": "E050_phase2_vlm_retry_cap",
        "dimension": "freeform_aesthetic_vlm",
        "scenario": "custom",
        "turns": [
            "自由设计一张深海蓝科技风新品预告海报（模拟 {{TOOL_VLM_INSPECT}} 连续2轮提出对比度改进建议，验证最多重试2次不死循环）"
        ],
        "assertions": {
            "route": "freeform",
            "max_vlm_retries": 2,
            "must_terminate_cleanly": True,
            "max_dom_errors": 0
        }
    },
]


def main():
    assert len(CASES) == 50, f"Expected 50 cases, got {len(CASES)}"
    ids = [c["case_id"] for c in CASES]
    assert len(ids) == len(set(ids)), "Duplicate case_id found!"

    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSONL.open("w", encoding="utf-8") as f:
        for case in CASES:
            f.write(json.dumps(case, ensure_ascii=False) + "\n")

    # Validate round-trip parsing
    loaded = [json.loads(line) for line in OUT_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(loaded) == 50
    counts = Counter(c["dimension"] for c in loaded)
    print(f"Generated & validated {len(loaded)} test cases -> {OUT_JSONL}")
    for dim, cnt in counts.items():
        print(f"  - {dim}: {cnt} cases")


if __name__ == "__main__":
    main()
