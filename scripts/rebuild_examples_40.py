#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rebuild all 40 finished example posters under examples/ using the latest v2.3+ engines:
  - render_template.py (8 pure-frontend editions with Upgrades 1-5)
  - layout_archetypes.py (6 gallery-grade archetypes with flex:1 zero-dead-whitespace & offline auto-palette)
  - compose_blocks.py (Upgrades 1-5, multi-aspect 3:4 & 16:9, 6-job auto-long, 4 footer styles, framed_cutout flex:1)

All 40 posters are rendered @2x offline and validated against the 5D DOM + CJK orphan-wrap inspector.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from render_template import render_state_to_html
from compose_blocks import compose_blocks_to_html
from layout_archetypes import render_archetype_to_html
from render_and_inspect import render_poster

CUR = ROOT / "assets" / "curated_heroes"
EXAMPLES_DIR = ROOT / "examples"
BUILD_DIR = ROOT / "workspace" / "_examples_build"
BUILD_DIR.mkdir(parents=True, exist_ok=True)


def h(rel_path: str) -> str:
    return str(CUR / rel_path)


POSTERS = [
    # ==========================================================================
    # 01 外部招聘（社招 / 校招）
    # ==========================================================================
    {
        "scenario": "01_external_recruitment",
        "name": "01_pure_frontend_campus_recruit",
        "engine": "template",
        "auto_long": False,
        "payload": {
            "scenario_id": "01_external_recruitment",
            "brand": {"brand_mark": "BYD", "org_name": "乘用车研究院 · 智驾算法中心"},
            "content": {
                "kicker": "2026 GLOBAL CAMPUS RECRUITING",
                "title": "奔赴下一代智能出行时代",
                "subtitle": "诚邀海内外 2026 届硕博英才，共筑端到端大模型与城市 NOA 核心引擎",
                "meta_tags": ["深圳总部 · 上海 · 西安", "技术双通道晋升", "顶级算力平台支持"],
                "list_items": [
                    {"title": "端到端智驾算法工程师", "desc": "负责 BEV+OCC 感知融合与规控大模型研发"},
                    {"title": "多模态座舱大模型工程师", "desc": "负责车端语音视觉交互与低延迟量化推理"},
                    {"title": "高性能车载中间件研发", "desc": "负责异构计算调度与车规级 RTOS 优化"},
                ],
                "footer_title": "扫码直通内推通道 · 免简历初筛",
                "footer_lines": ["投递截止：2026 年 11 月 30 日", "官网直投：job.byd.com"],
            },
            "qrcode": {"enabled": True, "value": "https://job.byd.com/campus2026", "caption": "扫码一键投递"},
        },
    },
    {
        "scenario": "01_external_recruitment",
        "name": "02_hero_sunlight_expert_hire",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "诚聘固态电池与热管理专家",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "minimal_line",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("01_external_recruitment/hero_05.jpg"), "slot_style": "full_bleed_top", "stage_height": 640},
            "blocks": [
                {"type": "masthead", "brand_mark": "BYD", "org_name": "工程研究院 · 电池架构部", "badge": "2026 专家社招"},
                {
                    "type": "hero",
                    "kicker": "SENIOR TALENT // BATTERY ARCHITECTURE",
                    "title": "诚聘固态电池与热管理专家",
                    "title_highlight": "固态电池",
                    "subtitle": "技术为王，创新为本 · 与顶尖材料与电化学团队共探下一代能源极限",
                    "svg_type": "none",
                },
                {
                    "type": "kpi_wall",
                    "items": [
                        {"value": "F-H级", "label": "核心技术专家岗", "note": "深圳 · 重庆 · 西安"},
                        {"value": "5天", "label": "极速面试定薪", "note": "直面研发总监"},
                    ],
                },
                {
                    "type": "process_steps",
                    "heading": "专家直通面试流程",
                    "steps": [
                        {"title": "邮件直投", "desc": "发送简历至专属邮箱"},
                        {"title": "架构深聊", "desc": "跳过初筛直面技术大牛"},
                        {"title": "极速录用", "desc": "5 个工作日内发 Offer"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "简历直投：battery-hr@byd.com",
                    "lines": ["邮件主题请注明：应聘岗位 + 姓名 + 工作年限"],
                    "badge_text": "热招中",
                },
            ],
        },
    },
    {
        "scenario": "01_external_recruitment",
        "name": "03_hero_glass_facade_overseas",
        "engine": "archetype",
        "archetype": "full_bleed_overlay",
        "auto_long": False,
        "payload": {
            "brand_mark": "BYD",
            "org_name": "国际合作事业部 · 欧洲大区",
            "badge": "全球人才招募",
            "kicker": "GO GLOBAL // EUROPE EXPANSION",
            "title": "扬帆出海 · 诚聘欧洲区骨干",
            "subtitle": "覆盖德国、英国、法国、匈牙利基地，携手定义全球新能源出行新格局",
            "hero_path": h("01_external_recruitment/hero_02.jpg"),
            "items": [
                {"time": "慕尼黑", "title": "欧洲大区渠道运营总监", "desc": "统筹核心国家经销商网络拓展与交付"},
                {"time": "布达佩斯", "title": "海外工厂供应链计划经理", "desc": "搭建本地化零部件齐套与精益排产体系"},
                {"time": "伦敦", "title": "品牌公关与媒体传播专家", "desc": "主导欧洲主流车展发布与本土口碑建设"},
            ],
            "footer_title": "全球化职业舞台 · 完善外派保障体系",
            "footer_lines": ["投递邮箱：global-career@byd.com"],
            "qrcode": {"enabled": True, "value": "https://job.byd.com/europe2026", "caption": "扫码查看职位"},
        },
    },
    {
        "scenario": "01_external_recruitment",
        "name": "04_hero_atrium_autumn_hire",
        "engine": "archetype",
        "archetype": "editorial_magazine",
        "auto_long": False,
        "payload": {
            "brand_mark": "BYD",
            "org_name": "人力资源处 · 校园招聘组",
            "badge": "2026 秋招启航",
            "kicker": "CAMPUS TOUR // 2026 AUTUMN",
            "title": "与时代同行 · 全球高校宣讲站",
            "subtitle": "走进全国 40+ 重点高校，现场直面技术大牛，投递即享 48 小时极速初面",
            "hero_path": h("01_external_recruitment/hero_06.jpg"),
            "items": [
                {"time": "10.14", "title": "清华大学 · 职业发展中心", "desc": "19:00-21:00 · 研发专场"},
                {"time": "10.18", "title": "上海交大 · 铁生馆 200 号", "desc": "18:30-20:30 · 智驾算法专场"},
                {"time": "10.22", "title": "西安交大 · 兴庆校区大厅", "desc": "19:00-21:00 · 电池制造专场"},
            ],
            "footer_title": "扫码预约宣讲席位 · 现场领定制伴手礼",
            "footer_lines": ["网申官网：job.byd.com"],
            "qrcode": {"enabled": True, "value": "https://job.byd.com/campus-tour", "caption": "扫码预约宣讲"},
        },
    },
    {
        "scenario": "01_external_recruitment",
        "name": "05_hero_flat_plane_intern",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "雏鹰起飞 · 暑期实习生招募令",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "accent_band",
            "bg_pattern": "dots",
            "blocks": [
                {"type": "masthead", "org_name": "软件与智能网联研究院", "badge": "暑期实习 · 高转正"},
                {
                    "type": "hero",
                    "kicker": "INTERNSHIP // RISING EAGLE",
                    "title": "雏鹰起飞 · 暑期实习招募",
                    "title_highlight": "雏鹰起飞",
                    "subtitle": "面向 2027 届海内外在校生，1对1 资深导师带教，核心项目真枪实弹",
                    "svg_type": "none",
                },
                {
                    "type": "framed_cutout",
                    "hero_path": h("01_external_recruitment/hero_08.jpg"),
                    "height": 420,
                    "left_badge": "2027 届在校生",
                    "right_badge": "免笔试直筛",
                },
                {
                    "type": "kpi_wall",
                    "items": [
                        {"value": "80%+", "label": "往届实习转正率", "note": "提前锁定秋招 SP Offer"},
                        {"value": "全包", "label": "实习住宿与餐补", "note": "免费园区公寓 + 班车"},
                    ],
                },
                {
                    "type": "process_steps",
                    "heading": "极速拿 Offer 路径",
                    "steps": [
                        {"title": "在线网申", "desc": "免笔试简历直筛"},
                        {"title": "双轮面试", "desc": "线上高效远程沟通"},
                        {"title": "入职报到", "desc": "弹性实习 2 个月起"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "扫码直投暑期实习简历",
                    "lines": ["投递截止：2026 年 5 月 31 日"],
                    "qrcode": {"enabled": True, "value": "https://job.byd.com/intern2026", "caption": "扫码投递实习"},
                },
            ],
        },
    },
    # ==========================================================================
    # 02 内部招聘（内部活水）
    # ==========================================================================
    {
        "scenario": "02_internal_recruitment",
        "name": "01_pure_frontend_huoshui_tech",
        "engine": "template",
        "auto_long": False,
        "payload": {
            "scenario_id": "02_internal_recruitment",
            "brand": {"brand_mark": "", "org_name": "弗迪电池 · 工艺工程部"},
            "content": {
                "kicker": "INTERNAL MOBILITY // 内部活水计划",
                "title": "跨越边界，解锁职业新赛段",
                "subtitle": "面向全集团在职满 1 年正式员工开放，保留司龄与职级，绿色通道免笔试",
                "meta_tags": ["司龄职级全保留", "原部门友好沟通", "深圳坪山 / 西安高新"],
                "list_items": [
                    {"title": "电芯极片工艺高级工程师", "desc": "主导新一代刀片电池高速涂布与辊压工艺良率提升"},
                    {"title": "智能制造产线自动化架构师", "desc": "负责视觉质检与产线 PLC/MES 闭环协同优化"},
                    {"title": "质量数据分析工程师", "desc": "搭建全流程 SPC 预警模型与根因定位看板"},
                ],
                "footer_title": "内部推荐与自荐通道",
                "footer_lines": ["登录内部 OA「活水广场」搜索岗位编号，或直接邮件联系 fudi-hr@example.com"],
            },
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "02_internal_recruitment",
        "name": "02_hero_sunlit_workspace_ai",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "聚光同行 · 寻找内部业务拍档",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "tinted_card",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("02_internal_recruitment/hero_04.jpg"), "slot_style": "full_bleed_top", "stage_height": 620},
            "blocks": [
                {"type": "masthead", "brand_mark": "方程豹", "org_name": "数字化营销中心", "badge": "内部活水 · 绿色通道"},
                {
                    "type": "hero",
                    "kicker": "INTERNAL TALENT // NEXT CHAPTER",
                    "title": "聚光同行 · 寻找内部拍档",
                    "title_highlight": "聚光同行",
                    "subtitle": "深耕硬派新能源用户生态，诚邀热爱产品与数据的内部伙伴加入",
                    "svg_type": "none",
                },
                {
                    "type": "kpi_wall",
                    "items": [
                        {"value": "100%", "label": "司龄绩效无缝衔接", "note": "安心转岗无顾虑"},
                        {"value": "7天", "label": "极速内部面谈反馈", "note": "严格保密沟通"},
                    ],
                },
                {
                    "type": "timeline",
                    "heading": "开放活水岗位",
                    "items": [
                        {"time": "产品岗", "title": "车联网 App 用户增长产品经理", "desc": "负责车主社区玩法、权益体系与月活留存增长"},
                        {"time": "研发岗", "title": "全栈前端高级开发工程师", "desc": "负责车控小程序与中台运营工作台体验升级"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "内网扫码直达活水报名表",
                    "lines": ["联系人：林经理（内网 IM 同名）"],
                    "qrcode": {"enabled": True, "value": "https://oa.internal/huoshui/fcb", "caption": "扫码内部报名"},
                },
            ],
        },
    },
    {
        "scenario": "02_internal_recruitment",
        "name": "03_hero_flat_stairs_growth",
        "engine": "archetype",
        "archetype": "editorial_magazine",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "集团财务共享服务中心",
            "badge": "2026 春季活水",
            "kicker": "CAREER UPGRADE // FINANCE DIGITAL",
            "title": "从核算走向业财融合新高度",
            "subtitle": "打造全球化智能财务底座，开放 RPA 自动化与海外税务核心岗位",
            "hero_path": h("02_internal_recruitment/hero_03.jpg"),
            "items": [
                {"time": "01", "title": "在线报名", "desc": "OA 提交活水意向"},
                {"time": "02", "title": "业务面谈", "desc": "双向沟通岗位匹配"},
                {"time": "03", "title": "平滑交接", "desc": "HR 协同办理调动"},
            ],
            "footer_title": "咨询通道：内网搜索「财务活水专员」",
            "footer_lines": ["报名窗口期：即日起至本月底 · 面向全员"],
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "02_internal_recruitment",
        "name": "04_hero_glass_blocks_6jobs_long",
        "engine": "compose",
        "auto_long": True,
        "payload": {
            "title": "多岗齐发 · 开启内部跃升新通道",
            "aspect_ratio": "9:16",
            "auto_long": True,
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "tinted_card",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("02_internal_recruitment/hero_06.jpg"), "slot_style": "top_feather", "stage_height": 560, "spacer_height": 320},
            "blocks": [
                {"type": "masthead", "org_name": "新能源工程院 · 联合活水专场", "badge": "6 大核心岗位热招"},
                {
                    "type": "hero",
                    "kicker": "INTERNAL MOBILITY // MULTI-ROLE",
                    "title": "多岗齐发 · 开启内部跃升通道",
                    "title_highlight": "多岗齐发",
                    "subtitle": "面向全集团在职员工开放 6 大核心方向，保留司龄职级，绿色通道免笔试",
                    "svg_type": "none",
                },
                {
                    "type": "timeline",
                    "heading": "本期开放 6 大内部活水岗位（支持跨基地）",
                    "items": [
                        {"time": "深圳坪山", "title": "01 / 动力电池系统热管理主任工程师", "desc": "负责下一代平台液冷与直冷热管理仿真架构设计"},
                        {"time": "深圳坪山", "title": "02 / 车规级功率半导体测试专家", "desc": "主导 SiC 模块可靠性验证标准与自动化测试台搭建"},
                        {"time": "西安高新", "title": "03 / 整车底盘域控软件高级工程师", "desc": "负责悬架与线控制动融合控制算法量产开发"},
                        {"time": "上海浦东", "title": "04 / 智能座舱多模态交互产品经理", "desc": "定义新一代语音大模型车控场景与生态体验"},
                        {"time": "长沙基地", "title": "05 / 智能工厂数字孪生架构师", "desc": "构建焊装与总装车间实时虚实联动监控平台"},
                        {"time": "合肥基地", "title": "06 / 精益供应链计划高级经理", "desc": "统筹多车型零部件拉动排产与库存周转优化"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "内网扫码一键自荐 · 严格保密沟通",
                    "lines": ["HR 接口人：陈老师（内网 IM 同名）· 报名截止本月底"],
                    "qrcode": {"enabled": True, "value": "https://oa.internal/huoshui/6jobs", "caption": "扫码一键自荐"},
                },
            ],
        },
    },
    {
        "scenario": "02_internal_recruitment",
        "name": "05_hero_arch_corridor_transfer",
        "engine": "archetype",
        "archetype": "full_bleed_overlay",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "海外乘用车交付中心",
            "badge": "内部骨干选拔",
            "kicker": "GLOBAL MOBILITY // 跨界远航",
            "title": "跨越山海 · 招募海外建厂先锋",
            "subtitle": "参与泰国、巴西、匈牙利标杆基地建设，享专项外派津贴与快速晋升通道",
            "hero_path": h("02_internal_recruitment/hero_09.jpg"),
            "items": [
                {"time": "1.5倍", "title": "外派专项津贴补贴", "desc": "含探亲机票与安家保障"},
                {"time": "优先", "title": "回流晋升管理序列", "desc": "集团重点骨干培养池"},
            ],
            "footer_title": "简历直投：overseas-inner@byd.com",
            "footer_lines": ["无需二维码，内网邮件直发并抄送部门 HRBP 即可"],
            "qrcode": {"enabled": False},
        },
    },
    # ==========================================================================
    # 03 活动议程（峰会 / 论坛）
    # ==========================================================================
    {
        "scenario": "03_event_agenda",
        "name": "01_pure_frontend_tech_summit",
        "engine": "template",
        "auto_long": False,
        "payload": {
            "scenario_id": "03_event_agenda",
            "brand": {"brand_mark": "BYD", "org_name": "工业互联网与智能制造委员会"},
            "content": {
                "kicker": "ANNUAL TECH SUMMIT // 活动议程",
                "title": "2026 智能制造数字化高峰论坛",
                "subtitle": "2026.10.24（周六）09:00-17:30 · 深圳坪山礼宾楼多功能厅",
                "meta_tags": ["主题演讲 × 6", "圆桌对话 × 1", "展区实机演示"],
                "list_items": [
                    {"time": "09:00 - 09:30", "title": "签到入场与智慧工厂成果展参观"},
                    {"time": "09:30 - 10:15", "title": "开幕致辞：以 AI 重塑百万级智造体系"},
                    {"time": "10:15 - 11:00", "title": "工业视觉大模型在焊装质检的规模化落地"},
                    {"time": "11:00 - 11:50", "title": "多基地柔性排产与数字孪生协同实践"},
                    {"time": "14:00 - 15:30", "title": "圆桌对话：面向全球基地的精益数字化演进"},
                    {"time": "15:30 - 17:00", "title": "年度优秀智造创新项目颁奖典礼"},
                ],
                "footer_title": "请参会嘉宾提前 15 分钟扫码签到入座",
                "footer_lines": ["会务联系：张老师（分机 68820）· 全程同步内网直播"],
            },
            "qrcode": {"enabled": True, "value": "https://event.internal/summit2026", "caption": "扫码预约席位"},
        },
    },
    {
        "scenario": "03_event_agenda",
        "name": "02_hero_auditorium_architecture",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "聚链成势 · 供应链协同峰会议程",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "minimal_line",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("03_event_agenda/hero_01.jpg"), "slot_style": "full_bleed_top", "stage_height": 540},
            "blocks": [
                {"type": "masthead", "org_name": "集团供应链管理部", "badge": "2026 年度大会"},
                {
                    "type": "hero",
                    "kicker": "EVENT AGENDA // SUPPLY CHAIN",
                    "title": "聚链成势 · 供应链峰会议程",
                    "title_highlight": "聚链成势",
                    "subtitle": "11 月 12 日（周四）13:30-17:30 · 六角大楼 B 栋报告厅",
                    "svg_type": "none",
                },
                {
                    "type": "guest_wall",
                    "heading": "特邀分享嘉宾",
                    "guests": [
                        {"name": "陈志远", "role": "供应链总监"},
                        {"name": "林婉清", "role": "战略采购负责人"},
                        {"name": "周明轩", "role": "物流数字化专家"},
                    ],
                },
                {
                    "type": "timeline",
                    "heading": "下午场核心议程",
                    "items": [
                        {"time": "13:30", "title": "嘉宾签到与年度优秀伙伴展墙打卡", "desc": "报告厅前厅接待处"},
                        {"time": "14:00", "title": "主旨报告：2026 全球供应链韧性与低碳转型", "desc": "供应链管理部负责人"},
                        {"time": "15:10", "title": "专题发布：SRM 3.0 智能协同平台上线", "desc": "数字供应链产品组"},
                        {"time": "16:20", "title": "分组研讨与闭幕总结", "desc": "各品类采购组同步交流"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "绿色会议 · 请自带水杯并提前入场",
                    "lines": ["会务组联系电话：0755-8988-XXXX"],
                    "badge_text": "线下+直播",
                },
            ],
        },
    },
    {
        "scenario": "03_event_agenda",
        "name": "03_hero_dark_architectural_forum",
        "engine": "archetype",
        "archetype": "mega_number",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "电子电气架构研究所",
            "badge": "闭门技术沙龙",
            "mega_stat": "4.0",
            "mega_label": "CLOSED-DOOR SALON // EEA 4.0",
            "title": "中央计算架构演进深度沙龙",
            "subtitle": "周三晚 19:00-21:00 · 研发中心 3 号楼创客空间",
            "hero_path": h("03_event_agenda/hero_05.jpg"),
            "items": [
                {"time": "19:00", "title": "开场破冰与架构痛点征集", "desc": "轻食茶歇 · 自由交流"},
                {"time": "19:20", "title": "深度拆解：车云一体 SOA 服务治理实践", "desc": "主讲人：王工（资深系统架构师）"},
                {"time": "20:10", "title": "开放辩论：舱驾融合芯片算力隔离方案", "desc": "全场自由提问与白板推演"},
            ],
            "footer_title": "仅限内部研发人员参加 · 席位限 40 人",
            "footer_lines": ["扫码预约座位，报名成功后自动发送日程邀请"],
            "qrcode": {"enabled": True, "value": "https://salon.internal/eea4", "caption": "扫码占座"},
        },
    },
    {
        "scenario": "03_event_agenda",
        "name": "04_hero_museum_hall_forum",
        "engine": "archetype",
        "archetype": "editorial_magazine",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "全球设计中心",
            "badge": "年度设计论坛",
            "kicker": "DESIGN FORUM // 2026",
            "title": "光影与形面 · 工业设计论坛",
            "subtitle": "11 月 20 日（周五）14:00-17:30 · 全球设计中心 1 号阶梯报告厅",
            "hero_path": h("03_event_agenda/hero_06.jpg"),
            "items": [
                {"time": "14:00", "title": "开场致辞：新能源时代的东方造型语言", "desc": "全球设计总监"},
                {"time": "14:40", "title": "可持续环保内饰材料创新趋势", "desc": "CMF 色彩材质实验室"},
                {"time": "15:30", "title": "AIGC 辅助草图到油泥模型提速", "desc": "数字造型研发组"},
                {"time": "16:30", "title": "自由交流与概念车模型品鉴", "desc": "设计中心中庭展区"},
            ],
            "footer_title": "欢迎各事业部产品、研发与设计同学报名参加",
            "footer_lines": ["扫码预约入场凭证 · 现场限量派发设计年鉴"],
            "qrcode": {"enabled": True, "value": "https://design.internal/forum2026", "caption": "扫码预约席位"},
        },
    },
    {
        "scenario": "03_event_agenda",
        "name": "05_hero_pastel_glass_ai_day",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "AI 驱动研发提效实战开放日",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "tinted_card",
            "bg_pattern": "none",
            "blocks": [
                {"type": "masthead", "org_name": "研发效能与工具链部", "badge": "TECH OPEN DAY"},
                {
                    "type": "hero",
                    "kicker": "ENGINEERING DAY // AI NATIVE",
                    "title": "AI 驱动研发提效实战开放日",
                    "title_highlight": "AI 驱动",
                    "subtitle": "本周五 14:00-17:00 · 研发大楼 A 栋阶梯教室（同步内网直播）",
                    "svg_type": "none",
                },
                {
                    "type": "framed_cutout",
                    "hero_path": h("03_event_agenda/hero_09.jpg"),
                    "height": 480,
                    "left_badge": "AI NATIVE",
                    "right_badge": "实机 Demo 演示",
                },
                {
                    "type": "guest_wall",
                    "heading": "一线实战讲师",
                    "guests": [
                        {"name": "赵明", "role": "工具链架构师"},
                        {"name": "许晴", "role": "测试效能专家"},
                        {"name": "刘洋", "role": "平台产品经理"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "扫码加入开放日直播与资料共享群",
                    "lines": ["会后统一发放全部实战脚本与 PPT 讲义"],
                    "qrcode": {"enabled": True, "value": "https://dev.internal/aiday2026", "caption": "扫码看直播"},
                },
            ],
        },
    },
    # ==========================================================================
    # 04 商务邀请函（品鉴 / 晚宴）
    # ==========================================================================
    {
        "scenario": "04_invitation",
        "name": "01_pure_frontend_obsidian_gala",
        "engine": "template",
        "auto_long": False,
        "payload": {
            "scenario_id": "04_invitation",
            "brand": {"brand_mark": "仰望", "org_name": "高端品牌体验中心"},
            "content": {
                "kicker": "EXCLUSIVE INVITATION // 敬呈尊鉴",
                "title": "仰望极致 · 私人品鉴晚宴",
                "subtitle": "诚邀阁下拨冗莅临，共鉴东方豪华工艺与易四方颠覆性技术美学",
                "meta_tags": ["2026 年 11 月 18 日 18:30", "深圳湾柏悦酒店 · 云端宴会厅", "正装出席"],
                "list_items": [
                    {"title": "红毯迎宾与鸡尾酒会", "desc": "高空观景露台 · 弦乐四重奏"},
                    {"title": "品牌美学私享品鉴", "desc": "设计师亲述东方极境座舱灵感"},
                    {"title": "米其林主厨定制晚宴", "desc": "星厨臻选菜单 · 佳酿品鉴"},
                ],
                "footer_title": "敬候光临 · 专席静候",
                "footer_lines": ["专属礼宾顾问：顾小姐 138-0000-8899（请于 11 月 12 日前回复席位确认）"],
            },
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "04_invitation",
        "name": "02_hero_oriental_ink_summit",
        "engine": "archetype",
        "archetype": "vertical_oriental",
        "auto_long": False,
        "payload": {
            "brand_mark": "王朝",
            "org_name": "品牌视觉与设计中心",
            "badge": "诚挚邀请",
            "kicker": "INVITATION // ORIENTAL AESTHETICS",
            "title": "山水入画 · 国潮雅集",
            "subtitle": "谨定于 2026 年 10 月 28 日 14:30，诚邀莅临深圳前海艺术中心，以千年东方山水意境，对话当代新能源汽车工业美学。",
            "hero_path": h("04_invitation/hero_02.jpg"),
            "items": [
                {"time": "14:30", "title": "焚香净手 · 签到入席", "meta": "宋韵茶歇与非遗漆艺"},
                {"time": "15:00", "title": "色彩材料与东方哲思", "meta": "首席设计师现场分享"},
                {"time": "16:15", "title": "实车光影鉴赏专访", "meta": "光影长廊自由品鉴"},
            ],
            "footer_title": "扫码填写回执 · 预留专属停车位",
            "footer_lines": ["着装建议：新中式或商务休闲"],
            "qrcode": {"enabled": True, "value": "https://rsvp.byd.com/oriental2026", "caption": "扫码确认赴约"},
        },
    },
    {
        "scenario": "04_invitation",
        "name": "03_hero_crimson_silk_partner",
        "engine": "archetype",
        "archetype": "ceremonial_center",
        "auto_long": False,
        "payload": {
            "brand_mark": "腾势",
            "org_name": "渠道发展与生态合作部",
            "badge": "VIP INVITATION",
            "kicker": "PARTNER GALA // 2026",
            "title": "同心致远 · 伙伴答谢宴",
            "subtitle": "感恩一路同行，诚邀各位战略合作伙伴齐聚鹏城，共绘 2027 新华章",
            "hero_path": h("04_invitation/hero_04.jpg"),
            "items": [
                {"time": "12月8日", "title": "18:00 签到 · 18:30 晚宴启幕", "desc": "福田香格里拉大宴会厅"},
                {"time": "特邀致谢", "title": "年度卓越战略合作伙伴颁奖", "desc": "共创豪华新能源服务标杆"},
                {"time": "华彩之夜", "title": "主厨定制晚宴与深度交流", "desc": "深圳市福田区益田路"},
            ],
            "footer_title": "贵宾专席 · 恭候莅临（凭函入场）",
            "footer_lines": ["回执联系人：周女士 0755-8988-6622"],
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "04_invitation",
        "name": "04_hero_champagne_silk_bright",
        "engine": "archetype",
        "archetype": "ceremonial_center",
        "auto_long": False,
        "payload": {
            "brand_mark": "腾势",
            "org_name": "深圳湾旗舰体验中心",
            "badge": "VIP 私享邀约",
            "kicker": "AFTERNOON TEA // PRIVATE PREVIEW",
            "title": "鎏金午后 · 尊享茶叙",
            "subtitle": "诚邀阁下于初冬暖阳午后莅临，品鉴定制花艺茶歇与旗舰座舱静谧体验",
            "hero_path": h("04_invitation/hero_07.jpg"),
            "items": [
                {"time": "11月28日", "title": "周六 14:30 - 17:00 优雅启幕", "desc": "深圳湾一号品牌展厅"},
                {"time": "限12席", "title": "一对一专属顾问静谧品鉴", "desc": "沉浸式体验旗舰豪华座舱"},
                {"time": "专属礼遇", "title": "定制花艺茶歇与伴手礼一份", "desc": "全程提供免费代客泊车"},
            ],
            "footer_title": "恭候阁下拨冗光临 · 凭邀约入场",
            "footer_lines": ["礼宾预约专线：0755-8888-9900"],
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "04_invitation",
        "name": "05_hero_celadon_tea_salon",
        "engine": "archetype",
        "archetype": "vertical_oriental",
        "auto_long": False,
        "payload": {
            "brand_mark": "海洋网",
            "org_name": "公关传播部",
            "badge": "诚挚邀请",
            "kicker": "MEDIA TEA SALON // 2026",
            "title": "清茗叙旧 · 媒体挚友茶会",
            "subtitle": "感恩一年相伴，诚邀各位媒体伙伴相聚香蜜湖畔临水雅间，烹茶畅谈，共话 2027 智行新篇。",
            "hero_path": h("04_invitation/hero_10.jpg"),
            "items": [
                {"time": "15:00", "title": "入园品茗 · 签到合影", "meta": "香蜜湖茶舍临水雅间"},
                {"time": "15:30", "title": "主理人面对面新品剧透", "meta": "轻松对谈深度交流"},
                {"time": "17:00", "title": "秋日私房晚宴致谢", "meta": "湖景露台用餐区"},
            ],
            "footer_title": "扫码填写赴约回执 · 安排专车接送",
            "footer_lines": ["联系人：苏女士 139-0000-7766"],
            "qrcode": {"enabled": True, "value": "https://rsvp.byd.com/ocean-tea", "caption": "扫码回复席位"},
        },
    },
    # ==========================================================================
    # 05 培训宣传（训练营 / 认证）
    # ==========================================================================
    {
        "scenario": "05_training_promo",
        "name": "01_pure_frontend_ai_bootcamp",
        "engine": "template",
        "auto_long": False,
        "payload": {
            "scenario_id": "05_training_promo",
            "brand": {"brand_mark": "", "org_name": "集团学习发展中心 · 数字化学院"},
            "content": {
                "kicker": "AI PRACTICAL BOOTCAMP // 实战赋能",
                "title": "零基础办公 AI 提效实战营",
                "subtitle": "3 天集中闯关 + 真实办公场景演练，结业颁发集团数字化认证证书",
                "meta_tags": ["全员免费报名", "脱产/线上双轨", "1对1 助教答疑"],
                "list_items": [
                    {"title": "提示词工程与公文纪要秒级提炼", "desc": "告别低效改稿，掌握结构化指令模板"},
                    {"title": "表格数据清洗与经营看板自动生成", "desc": "用智能体 5 分钟完成周报与图表可视化"},
                    {"title": "专属业务知识库与工作流搭建实战", "desc": "分组路演评审，输出可直接复用的部门提效工具"},
                ],
                "footer_title": "第 12 期火热招生中（限额 120 人）",
                "footer_lines": ["开营时间：11 月 6 日 - 8 日 · 报名截止：11 月 2 日 18:00"],
            },
            "qrcode": {"enabled": True, "value": "https://learn.internal/ai-camp12", "caption": "扫码抢占名额"},
        },
    },
    {
        "scenario": "05_training_promo",
        "name": "02_hero_sunlit_desk_leadership",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "从业务骨干到卓越团队带头人",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "minimal_line",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("05_training_promo/hero_01.jpg"), "slot_style": "full_bleed_top", "stage_height": 620},
            "blocks": [
                {"type": "masthead", "org_name": "人力资源处 · 领导力学院", "badge": "启航计划 第 8 期"},
                {
                    "type": "hero",
                    "kicker": "LEADERSHIP PROGRAM // 角色转身",
                    "title": "从业务骨干到卓越带头人",
                    "title_highlight": "卓越带头人",
                    "subtitle": "聚焦目标拆解、绩效辅导与跨部门协同，助力新任基层管理者稳健转身",
                    "svg_type": "none",
                },
                {
                    "type": "process_steps",
                    "heading": "三维学习地图",
                    "steps": [
                        {"title": "角色认知", "desc": "从个人贡献到团队拿结果"},
                        {"title": "带人育人", "desc": "高情商反馈与授权辅导"},
                        {"title": "实战复盘", "desc": "真实管理案例沙盘演练"},
                    ],
                },
                {
                    "type": "kpi_wall",
                    "items": [
                        {"value": "98.6%", "label": "往期学员满意度", "note": "累计赋能 1,200+ 管理者"},
                        {"value": "2天1夜", "label": "沉浸式封闭研习", "note": "含高管面对面答疑"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "请各部门 HRBP 于本周五前统一推荐名单",
                    "lines": ["课程咨询：学习平台搜索「启航计划」"],
                    "badge_text": "内部认证学分",
                },
            ],
        },
    },
    {
        "scenario": "05_training_promo",
        "name": "03_hero_flat_illustration_excel",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "金牌产品顾问实战特训",
            "aspect_ratio": "3:4",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "accent_band",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("05_training_promo/hero_02.jpg"), "slot_style": "top_feather", "stage_height": 420, "spacer_height": 230},
            "blocks": [
                {"type": "masthead", "brand_mark": "海洋网", "org_name": "终端零售培训部", "badge": "星火认证课"},
                {
                    "type": "hero",
                    "kicker": "RETAIL EXCELLENCE // 3:4 社群卡",
                    "title": "金牌产品顾问实战特训",
                    "title_highlight": "金牌产品顾问",
                    "subtitle": "拆解新能源核心卖点与试驾体验闭环，助你单月成交率翻倍",
                    "svg_type": "none",
                },
                {
                    "type": "timeline",
                    "heading": "今晚 19:30 直播两大干货",
                    "items": [
                        {"time": "模块一", "title": "三电技术通俗话术 3 分钟讲透", "desc": "客户听得懂、记得住的场景化表达"},
                        {"time": "模块二", "title": "高意向试驾黄金 15 分钟动线", "desc": "从上车体验到异议化解全流程示范"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "扫码进入今晚学习直播间",
                    "lines": ["完成课后测验即可领取官方认证电子徽章"],
                    "qrcode": {"enabled": True, "value": "https://learn.internal/ocean-star", "caption": "扫码进直播间"},
                },
            ],
        },
    },
    {
        "scenario": "05_training_promo",
        "name": "04_hero_bright_classroom_pmp",
        "engine": "archetype",
        "archetype": "editorial_magazine",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "集团项目管理办公室（PMO）",
            "badge": "2026 认证特训",
            "kicker": "PROJECT MANAGEMENT // 实战交付",
            "title": "复杂车型项目交付实战班",
            "subtitle": "聚焦里程碑风险预判、跨部门拉通与成本管控，资深整车 PM 倾囊相授",
            "hero_path": h("05_training_promo/hero_06.jpg"),
            "items": [
                {"time": "01", "title": "计划拆解", "desc": "WBS 关键路径精准排期"},
                {"time": "02", "title": "风险防控", "desc": "供应链与研发卡点预警"},
                {"time": "03", "title": "沙盘演练", "desc": "真实量产节点复盘推演"},
            ],
            "footer_title": "扫码报名第 6 期实战班（限 60 人）",
            "footer_lines": ["上课时间：11 月 14-15 日 · 总部培训中心 302 教室"],
            "qrcode": {"enabled": True, "value": "https://learn.internal/pmp6", "caption": "扫码报名课程"},
        },
    },
    {
        "scenario": "05_training_promo",
        "name": "05_hero_flat_lightbulb_python",
        "engine": "archetype",
        "archetype": "mega_number",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "数据能力赋能中心",
            "badge": "全员免费公开课",
            "mega_stat": "4周",
            "mega_label": "DATA LITERACY // 效率跃升",
            "title": "让数据开口 · 办公分析实战营",
            "subtitle": "告别重复复制粘贴！4 节实战课掌握自动化报表与经营看板搭建",
            "hero_path": h("05_training_promo/hero_08.jpg"),
            "items": [
                {"time": "每周二晚", "title": "1 小时高能直播实战", "desc": "支持回放 · 随到随学无压力"},
                {"time": "赠10套", "title": "现成业务看板模板大礼包", "desc": "覆盖销售、质量与人力常用报表"},
            ],
            "footer_title": "扫码立即加入第 9 期学习群",
            "footer_lines": ["完成结业小作业即得集团「数据达人」电子勋章"],
            "qrcode": {"enabled": True, "value": "https://learn.internal/data9", "caption": "扫码加入学习"},
        },
    },
    # ==========================================================================
    # 06 产品上线（系统发布 / 大屏）
    # ==========================================================================
    {
        "scenario": "06_product_launch",
        "name": "01_pure_frontend_dark_release",
        "engine": "template",
        "auto_long": False,
        "payload": {
            "scenario_id": "06_product_launch",
            "brand": {"brand_mark": "", "org_name": "企业信息化架构部"},
            "content": {
                "kicker": "PRODUCT LAUNCH // V3.0 正式发布",
                "title": "全域知识检索 3.0 焕新上线",
                "subtitle": "毫秒级跨系统精准问答，打通研发文档、流程制度与项目复盘资产",
                "meta_tags": ["响应提速 3.8 倍", "支持表格与图纸解析", "内网全员免申请开通"],
                "list_items": [
                    {"title": "自然语言秒查流程制度", "desc": "无需翻找目录，一句话直达最新报销、差旅与审批细则"},
                    {"title": "多模态图纸与规范溯源", "desc": "支持技术标准 PDF 精准定位页码，句句有出处防幻觉"},
                    {"title": "部门私有空间一键挂载", "desc": "细粒度权限继承 OA 组织架构，数据安全不出内网"},
                ],
                "footer_title": "立即体验：内网浏览器访问 search.internal",
                "footer_lines": ["首次登录自动同步您的部门权限 · 问题反馈请联系 IT 服务台"],
            },
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "06_product_launch",
        "name": "02_hero_apple_mesh_16_9_screen",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "新一代智慧办公门户正式启航",
            "aspect_ratio": "16:9",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "tinted_card",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("06_product_launch/hero_03.jpg"), "slot_style": "side_feather"},
            "blocks": [
                {"type": "masthead", "org_name": "数字化协同产品部", "badge": "2026 秋季发布"},
                {
                    "type": "hero",
                    "kicker": "RELEASE V4.0 // NEXT-GEN WORKSPACE",
                    "title": "新一代智慧办公门户正式启航",
                    "title_highlight": "智慧办公门户",
                    "subtitle": "统一待办审批、移动会议与智能助手，让全集团每天节省 30 分钟",
                    "svg_type": "none",
                },
                {
                    "type": "svg_bar_chart",
                    "heading": "核心场景处理效率实测提升（对比旧版）",
                    "unit": "%",
                    "bars": [
                        {"label": "审批耗时缩短", "value": 68, "display": "68%"},
                        {"label": "会议纪要提速", "value": 85, "display": "85%"},
                        {"label": "移动端流畅度", "value": 96, "display": "96%", "highlight": True},
                    ],
                },
                {
                    "type": "footer",
                    "title": "今日起全集团分批自动推送升级",
                    "lines": ["内网应用商店搜索「智慧门户」即可抢先体验"],
                    "badge_text": "16:9 大屏版",
                },
            ],
        },
    },
    {
        "scenario": "06_product_launch",
        "name": "03_hero_dark_silk_v2_upgrade",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "差旅报销进入「免贴票」时代",
            "aspect_ratio": "9:16",
            "theme": "byd_tech_dark",
            "auto_palette": "dark",
            "footer_style": "tinted_card",
            "bg_pattern": "none",
            "ai_hero": {"enabled": False},
            "blocks": [
                {"type": "masthead", "org_name": "财务数字化运营中心", "badge": "重磅升级 V2.5"},
                {
                    "type": "hero",
                    "kicker": "SMART EXPENSE // ZERO FRICTION",
                    "title": "差旅报销进入免贴票时代",
                    "title_highlight": "免贴票时代",
                    "subtitle": "全面对接数电发票与商旅平台，行程结束自动归集生成报销单",
                    "svg_type": "none",
                },
                {
                    "type": "framed_cutout",
                    "hero_path": h("06_product_launch/hero_05.jpg"),
                    "height": 460,
                    "left_badge": "V2.5 极速到账",
                    "right_badge": "全程无纸化",
                },
                {
                    "type": "comparison",
                    "left_title": "旧版报销方式",
                    "left_items": ["手动下载发票逐张核验", "平均审批到账 5 个工作日", "纸质单据邮寄归档繁琐"],
                    "right_title": "新版 V2.5 体验",
                    "right_items": ["数电票自动归集秒级查重", "合规单据 24 小时极速到账", "全程无纸化电子档案存证"],
                },
                {
                    "type": "footer",
                    "title": "扫码查看 1 分钟极速上手指南",
                    "lines": ["上线时间：2026 年 11 月 1 日 00:00"],
                    "qrcode": {"enabled": True, "value": "https://finance.internal/expense25", "caption": "扫码看操作指南"},
                },
            ],
        },
    },
    {
        "scenario": "06_product_launch",
        "name": "04_hero_frosted_cards_oa",
        "engine": "archetype",
        "archetype": "mega_number",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "企业数字化流程部",
            "badge": "V5.0 正式发布",
            "mega_stat": "V5.0",
            "mega_label": "MOBILE OA 5.0 // LIGHTWEIGHT",
            "title": "移动审批中心 5.0 轻盈上线",
            "subtitle": "全新极简卡片交互 + AI 智能摘要，3 秒读懂长单据，批量审批一滑即过",
            "hero_path": h("06_product_launch/hero_07.jpg"),
            "items": [
                {"time": "72%", "title": "单据阅读耗时缩短", "desc": "AI 自动提取核心金额与风险点"},
                {"time": "88%", "title": "页面启动响应提速", "desc": "弱网环境秒开无卡顿"},
                {"time": "97%", "title": "首批内测员工满意度", "desc": "卡片手势批量审批极速通过"},
            ],
            "footer_title": "今日起打开手机 OA 自动无感升级",
            "footer_lines": ["如需反馈建议，请点击客户端右上角「体验官吐槽」"],
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "06_product_launch",
        "name": "05_hero_swiss_wave_bi_16_9",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "全域经营洞察平台 V2.0 上线",
            "aspect_ratio": "16:9",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "minimal_line",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("06_product_launch/hero_09.jpg"), "slot_style": "side_feather"},
            "blocks": [
                {"type": "masthead", "org_name": "经营分析与决策平台组", "badge": "NEW RELEASE V2.0"},
                {
                    "type": "hero",
                    "kicker": "SMART BI // REAL-TIME INSIGHT",
                    "title": "全域经营洞察平台 V2.0 上线",
                    "title_highlight": "V2.0 上线",
                    "subtitle": "产销存全链路分钟级刷新，支持自然语言语音问数与异常波动自动归因",
                    "svg_type": "none",
                },
                {
                    "type": "kpi_wall",
                    "items": [
                        {"value": "分钟级", "label": "全球基地数据同步", "note": "告别次日 T+1 等待"},
                        {"value": "1句提问", "label": "自然语言自动出图", "note": "内置 200+ 经营指标口径"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "内网访问 bi.internal 立即体验 V2.0",
                    "lines": ["兼容会议室 4K 大屏与 iPad 移动看板"],
                    "badge_text": "16:9 横屏版",
                },
            ],
        },
    },
    # ==========================================================================
    # 07 安全合规（红线 / 宣贯）
    # ==========================================================================
    {
        "scenario": "07_security_compliance",
        "name": "01_pure_frontend_redline_alert",
        "engine": "template",
        "auto_long": False,
        "payload": {
            "scenario_id": "07_security_compliance",
            "brand": {"brand_mark": "", "org_name": "集团信息安全管理委员会"},
            "content": {
                "kicker": "SECURITY REDLINE // 全员必读",
                "title": "守护核心资产 · 严守保密红线",
                "subtitle": "研发图纸、算法代码与经营数据是企业生命线，任何违规外传将严肃追责",
                "meta_tags": ["零容忍红线", "全链路水印溯源", "全员年度必签"],
                "list_items": [
                    {"title": "严禁上传内部资料至公网大模型", "desc": "源代码、设计图纸、会议纪要仅限使用公司内网部署的 AI 工具"},
                    {"title": "严禁手机翻拍涉密屏幕与白板", "desc": "办公区涉密讨论与核心代码界面禁止拍照发微信群或朋友圈"},
                    {"title": "严禁私接非受控移动存储介质", "desc": "U 盘、移动硬盘须经审批加密后方可在指定终端使用"},
                ],
                "footer_title": "发现泄密隐患请第一时间上报",
                "footer_lines": ["信息安全 24 小时应急专线：400-800-XXXX · 举报邮箱：sec@byd.com"],
            },
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "07_security_compliance",
        "name": "02_hero_flat_compliance_phishing",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "警惕伪装邮件 · 守牢账号第一关",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "accent_band",
            "bg_pattern": "none",
            "ai_hero": {"enabled": True, "hero_path": h("07_security_compliance/hero_01.jpg"), "slot_style": "full_bleed_top", "stage_height": 620},
            "blocks": [
                {"type": "masthead", "org_name": "网络安全与攻防实验室", "badge": "安全月专题"},
                {
                    "type": "hero",
                    "kicker": "ANTI-PHISHING // 安全意识",
                    "title": "警惕伪装邮件 · 守牢账号关",
                    "title_highlight": "警惕伪装邮件",
                    "subtitle": "不轻信陌生「薪资调整」「密码过期」链接，做到三核实再点击",
                    "svg_type": "none",
                },
                {
                    "type": "process_steps",
                    "heading": "识别钓鱼邮件三步法",
                    "steps": [
                        {"title": "查发件域名", "desc": "核对后缀是否拼写异常"},
                        {"title": "慎点附件链接", "desc": "绝不在外链输入域密码"},
                        {"title": "一键举报", "desc": "点击客户端「举报钓鱼」"},
                    ],
                },
                {
                    "type": "quote_callout",
                    "quote": "安全无小事，每一次谨慎核实都是对公司与个人最大的保护。",
                    "author": "集团信息安全中心",
                },
                {
                    "type": "footer",
                    "title": "扫码参加 3 分钟反钓鱼闯关测验",
                    "lines": ["满分即可计入本年度安全必修学分"],
                    "qrcode": {"enabled": True, "value": "https://sec.internal/phishing-quiz", "caption": "扫码安全测验"},
                },
            ],
        },
    },
    {
        "scenario": "07_security_compliance",
        "name": "03_hero_architectural_grid_integrity",
        "engine": "archetype",
        "archetype": "editorial_magazine",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "集团审计监察处",
            "badge": "阳光合规倡议",
            "kicker": "INTEGRITY & COMPLIANCE // 廉洁共建",
            "title": "风清气正 · 共筑阳光生态",
            "subtitle": "坚持公平、公正、公开原则，与全体员工及合作伙伴携手守护廉洁底线",
            "hero_path": h("07_security_compliance/hero_03.jpg"),
            "items": [
                {"time": "零容忍", "title": "商业贿赂与利益输送", "desc": "查实一律严肃处理"},
                {"time": "100%", "title": "举报人信息严格保密", "desc": "最高给予专项奖励"},
            ],
            "footer_title": "官方廉洁举报直通渠道 · 全员共守",
            "footer_lines": ["专属邮箱：audit@byd.com · 电话：0755-8988-XXXX"],
            "qrcode": {"enabled": False},
        },
    },
    {
        "scenario": "07_security_compliance",
        "name": "04_hero_ceramic_shield_data",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "敬畏用户隐私 · 守好数据安全门",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "tinted_card",
            "bg_pattern": "none",
            "blocks": [
                {"type": "masthead", "org_name": "法务与数据合规部", "badge": "隐私保护周"},
                {
                    "type": "hero",
                    "kicker": "DATA PRIVACY // COMPLIANCE",
                    "title": "敬畏用户隐私 · 守好安全门",
                    "title_highlight": "用户隐私",
                    "subtitle": "严格落实最小必要收集与脱敏使用原则，让每一位车主安心信赖",
                    "svg_type": "none",
                },
                {
                    "type": "framed_cutout",
                    "hero_path": h("07_security_compliance/hero_06.jpg"),
                    "height": 500,
                    "left_badge": "隐私合规",
                    "right_badge": "最小必要原则",
                },
                {
                    "type": "process_steps",
                    "heading": "日常数据处理三原则",
                    "steps": [
                        {"title": "最小授权", "desc": "按岗位按需申请查询权限"},
                        {"title": "导出必脱敏", "desc": "手机号身份证号严禁明文"},
                        {"title": "用完即清", "desc": "临时报表定期彻底销毁"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "数据合规咨询邮箱：privacy@byd.com",
                    "lines": ["全员请于月底前完成学习平台《数据保护必修课》"],
                    "badge_text": "合规护航",
                },
            ],
        },
    },
    {
        "scenario": "07_security_compliance",
        "name": "05_hero_swiss_crosshair_safety",
        "engine": "archetype",
        "archetype": "mega_number",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "EHS 安全环保管理部",
            "badge": "安全生产月",
            "mega_stat": "100%",
            "mega_label": "WORKPLACE SAFETY // ZERO ACCIDENT",
            "title": "人人讲安全 · 筑牢园区防线",
            "subtitle": "实验室规范操作、通道严禁堆物、下班断电巡检，把隐患消除在萌芽状态",
            "hero_path": h("07_security_compliance/hero_09.jpg"),
            "items": [
                {"time": "零堵塞", "title": "消防通道时刻保持畅通", "desc": "严禁堆放杂物与违规充电"},
                {"time": "24小时", "title": "园区应急值守极速响应", "desc": "发现隐患随手拍一键上报"},
            ],
            "footer_title": "扫码进入「安全隐患随手拍」小程序",
            "footer_lines": ["有效上报隐患即可获得 EHS 安全积分兑换礼品"],
            "qrcode": {"enabled": True, "value": "https://ehs.internal/report", "caption": "扫码随手拍"},
        },
    },
    # ==========================================================================
    # 08 活动招募（赛事 / 社团）
    # ==========================================================================
    {
        "scenario": "08_event_recruitment",
        "name": "01_pure_frontend_hackathon",
        "engine": "template",
        "auto_long": False,
        "payload": {
            "scenario_id": "08_event_recruitment",
            "brand": {"brand_mark": "", "org_name": "研发青年创新协会"},
            "content": {
                "kicker": "HACKATHON 2026 // 48 小时极客狂欢",
                "title": "代码燃梦 · 创意黑客松招募",
                "subtitle": "不限部门、不限岗位！3-5 人自由组队，用 48 小时把你的奇思妙想变成真实 Demo",
                "meta_tags": ["总奖金池 20 万元", "全天披萨咖啡管够", "跨界组队更精彩"],
                "list_items": [
                    {"title": "赛道一：AI 智能体办公提效", "desc": "打造最受员工欢迎的自动化效率小工具"},
                    {"title": "赛道二：车机趣味交互新玩法", "desc": "探索下一代智能座舱影音、亲子与露营场景"},
                    {"title": "赛道三：绿色园区低碳创意", "desc": "用技术让园区通勤、餐饮与节能更聪明"},
                ],
                "footer_title": "即日起开放组队报名（截止 10 月 20 日）",
                "footer_lines": ["比赛地点：坪山六角大楼创客中心 · 单人报名可由组委会协助匹配队友"],
            },
            "qrcode": {"enabled": True, "value": "https://hack.internal/2026", "caption": "扫码立即组队"},
        },
    },
    {
        "scenario": "08_event_recruitment",
        "name": "02_hero_ribbon_family_day",
        "engine": "compose",
        "auto_long": False,
        "payload": {
            "title": "温暖相伴 · 园区家庭日招募伙伴",
            "aspect_ratio": "9:16",
            "theme": "byd_swiss_red",
            "auto_palette": "light",
            "footer_style": "accent_band",
            "bg_pattern": "none",
            "blocks": [
                {"type": "masthead", "org_name": "集团工会 · 文化活动组", "badge": "志愿者招募令"},
                {
                    "type": "framed_cutout",
                    "hero_path": h("08_event_recruitment/hero_01.jpg"),
                    "height": 520,
                    "left_badge": "FAMILY DAY 2026",
                    "right_badge": "11.15 深圳园区",
                },
                {
                    "type": "hero",
                    "kicker": "VOLUNTEER CALL // 温暖同行",
                    "title": "温暖相伴 · 家庭日招募伙伴",
                    "title_highlight": "温暖相伴",
                    "subtitle": "11 月 15 日（周日）邀你化身最美东道主，为 3,000 组员工家庭传递欢笑",
                    "svg_type": "none",
                },
                {
                    "type": "kpi_wall",
                    "items": [
                        {"value": "80名", "label": "热心志愿者席位", "note": "引导 / 摄影 / 亲子互动"},
                        {"value": "专属礼包", "label": "定制卫衣 + 志愿证书", "note": "含精美午餐与调休补贴"},
                    ],
                },
                {
                    "type": "footer",
                    "title": "扫码报名加入志愿者大家庭",
                    "lines": ["报名截止：11 月 5 日 · 11 月 10 日统一线上培训"],
                    "qrcode": {"enabled": True, "value": "https://union.internal/familyday2026", "caption": "扫码报名志愿"},
                },
            ],
        },
    },
    {
        "scenario": "08_event_recruitment",
        "name": "03_hero_campus_green_running",
        "engine": "archetype",
        "archetype": "diagonal_kinetic",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "员工跑团俱乐部",
            "badge": "5KM / 10KM",
            "kicker": "RUN TOGETHER // 秋季健康跑",
            "title": "向阳奔跑 · 金秋园区健康跑",
            "subtitle": "11 月 22 日周日 07:30 鸣枪开跑，完赛即领定制纪念奖牌与运动大礼包",
            "hero_path": h("08_event_recruitment/hero_03.jpg"),
            "items": [
                {"title": "07:30 集结热身", "desc": "南广场领速干服与补给包"},
                {"title": "08:00 鸣枪开跑", "desc": "打卡最美园区林荫赛道"},
                {"title": "09:30 颁奖抽奖", "desc": "运动手表跑鞋 50 份好礼"},
            ],
            "footer_title": "全员免费参与 · 限额 500 人报满即止",
            "footer_lines": ["活动时间：11 月 22 日（周日）上午 · 支持部门组团打卡"],
            "qrcode": {"enabled": True, "value": "https://club.internal/run2026", "caption": "扫码抢参赛名额"},
        },
    },
    {
        "scenario": "08_event_recruitment",
        "name": "04_hero_clay_trophy_badminton",
        "engine": "archetype",
        "archetype": "diagonal_kinetic",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "集团文体协会 · 羽毛球俱乐部",
            "badge": "火热报名中",
            "kicker": "BADMINTON CUP // 10TH EDITION",
            "title": "羽你同行 · 第十届羽毛球赛",
            "subtitle": "男单、女单、混双、团体赛四大项目齐开，以球会友，挥拍燃动金秋",
            "hero_path": h("08_event_recruitment/hero_08.jpg"),
            "items": [
                {"title": "4 大竞技项目", "desc": "单打 / 双打 / 团体赛全开"},
                {"title": "双组别分级", "desc": "新手娱乐组 & 竞技高手组"},
                {"title": "丰厚赛事奖品", "desc": "专业球拍与定制荣誉奖杯"},
            ],
            "footer_title": "扫码报名锁定参赛资格（截止 11 月 10 日）",
            "footer_lines": ["比赛地点：园区综合体育馆 2 楼羽毛球场"],
            "qrcode": {"enabled": True, "value": "https://club.internal/badminton10", "caption": "扫码报名比赛"},
        },
    },
    {
        "scenario": "08_event_recruitment",
        "name": "05_hero_autumn_ginkgo_hiking",
        "engine": "archetype",
        "archetype": "full_bleed_overlay",
        "auto_long": False,
        "payload": {
            "brand_mark": "",
            "org_name": "摄影与户外徒步社团",
            "badge": "周末轻户外",
            "kicker": "WEEKEND ESCAPE // PHOTO WALK",
            "title": "漫步金秋 · 梧桐山摄影徒步",
            "subtitle": "8 公里轻松休闲路线，摄影达人随行指导构图，欢迎携带家人好友同行",
            "hero_path": h("08_event_recruitment/hero_09.jpg"),
            "items": [
                {"time": "08:30", "title": "园区东门集合乘大巴出发", "desc": "免费提供饮用水与能量零食包"},
                {"time": "09:30", "title": "林荫栈道轻徒步 & 秋色外拍", "desc": "全程平坦缓坡，新手友好无压力"},
                {"time": "14:00", "title": "山脚农家午餐与作品评选", "desc": "16:30 愉快返程"},
            ],
            "footer_title": "扫码报名抢占 45 座大巴席位",
            "footer_lines": ["费用说明：社团补贴，员工及家属均免费参与"],
            "qrcode": {"enabled": True, "value": "https://club.internal/hiking2026", "caption": "扫码报名徒步"},
        },
    },
]


def build_all(only: str = ""):
    t0 = time.time()
    results = []
    targets = [p for p in POSTERS if p["engine"] != "template" and (not only or only in p["scenario"] or only in p["name"])]
    print(f"Rebuilding {len(targets)} example posters...")

    for idx, item in enumerate(targets, 1):
        scen = item["scenario"]
        name = item["name"]
        engine = item["engine"]
        auto_long = bool(item.get("auto_long", False))

        if engine == "template":
            html_str = render_state_to_html(item["payload"])
            tag = "template"
        elif engine == "compose":
            html_str = compose_blocks_to_html(item["payload"])
            tag = f"compose({item['payload'].get('aspect_ratio','9:16')})"
        elif engine == "archetype":
            arch = item["archetype"]
            html_str = render_archetype_to_html(item["payload"], arch)
            tag = f"arch({arch})"
        else:
            raise ValueError(f"Unknown engine: {engine}")

        html_path = BUILD_DIR / f"{scen}__{name}.html"
        html_path.write_text(html_str, encoding="utf-8")

        out_dir = EXAMPLES_DIR / scen
        out_dir.mkdir(parents=True, exist_ok=True)
        out_png = out_dir / f"{name}.png"

        rep = render_poster(html_path, out_png, scale=2, auto_long=auto_long)
        errs = [i for i in rep.get("issues", []) if i.get("severity") == "ERROR"]
        warns = [i for i in rep.get("issues", []) if i.get("severity") == "WARNING"]
        blocked = rep.get("externalUrlsBlocked", [])
        status = "PASS" if (not errs and not warns and not blocked) else "ISSUE"
        w = rep.get("canvasWidth") or rep.get("viewportWidth")
        ht = rep.get("canvasHeight") or rep.get("viewportHeight")
        print(f"[{idx:02d}/{len(targets):02d}] {status:5s} | {scen}/{name} | {tag:24s} | {w}x{ht} | E={len(errs)} W={len(warns)}")
        for iss in errs + warns:
            print(f"       -> [{iss.get('severity')}] {iss.get('code')}: {iss.get('message')}")
        if blocked:
            print(f"       -> [BLOCKED] {blocked}")
        results.append({
            "scenario": scen,
            "name": name,
            "tag": tag,
            "status": status,
            "errors": errs,
            "warnings": warns,
            "blocked": blocked,
            "png": str(out_png),
        })

    passed = sum(1 for r in results if r["status"] == "PASS")
    print(f"\nDone in {time.time() - t0:.1f}s | {passed}/{len(results)} PASS (0 Error / 0 Warning)")
    report_path = BUILD_DIR / "rebuild_report.json"
    report_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    if passed != len(results):
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rebuild all 40 example posters with latest engines")
    parser.add_argument("--only", default="", help="Filter by scenario or poster name substring")
    args = parser.parse_args()
    build_all(args.only)
