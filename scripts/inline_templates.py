#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import re
from pathlib import Path

craft_css = Path(r"d:\04_个人\海报制作skill\assets\css\poster-craft.css").read_text(encoding="utf-8")
src_dir = Path(r"d:\04_个人\海报制作skill\templates")
lib_dir = Path(r"d:\04_个人\海报制作skill\template_library")

mapping = [
    ("01_pure_recruit_swiss.html", "01_external_recruitment/tpl_a_swiss_editorial/template.html", True),
    ("01_hybrid_recruit_ai.html", "01_external_recruitment/tpl_b_arch_hero/template.html", True),
    ("02_pure_agenda_dark_bento.html", "03_event_agenda/tpl_a_dark_timeline/template.html", False),
    ("02_hybrid_agenda_ai.html", "03_event_agenda/tpl_b_optical_stage/template.html", False),
    ("04_pure_invitation_editorial.html", "04_invitation/tpl_a_oriental_gold/template.html", False),
    ("04_hybrid_invitation_ai.html", "04_invitation/tpl_b_silk_gala/template.html", False),
    ("05_hybrid_launch_ai_hero.html", "06_product_launch/tpl_b_crystal_core/template.html", False),
    ("03_pure_security_constructivist.html", "07_security_compliance/tpl_a_hazard_grid/template.html", False),
    ("03_hybrid_security_ai.html", "07_security_compliance/tpl_b_titanium_shield/template.html", False),
    ("06_hybrid_recruit_event_framed.html", "08_event_recruitment/tpl_b_ribbon_framed/template.html", False),
]

for src_name, dst_rel, is_ext_recruit in mapping:
    html = (src_dir / src_name).read_text(encoding="utf-8")
    html = html.replace(
        '<link rel="stylesheet" href="../assets/css/poster-craft.css">',
        f"<style>\n{craft_css}\n</style>",
    )
    html = re.sub(r"\.\./assets/ai_heroes/[^\"']+", "./assets/hero.jpg", html)
    html = re.sub(r"\.\./assets/qrcodes/[^\"']+", "./assets/qr.svg", html)

    if is_ext_recruit:
        html = html.replace("社招 &amp; 集团内部活水同步开启", "2026 全球社会招聘 · 热招中")
        html = html.replace("2026 社招 &amp; 内部活水热招", "2026 全球社会招聘 · 热招中")
        html = html.replace("内部活水保密直通", "技术为王 · 创新为本")
        html = html.replace("高额伯乐内推激励", "成就梦想 · 全球舞台")
        html = html.replace("投递与活水咨询通道", "外部社招快速投递通道")
        html = html.replace("投递方式（内部活水全程保密直通）", "外部社招快速投递通道（Build Your Dreams）")
        html = html.replace(
            "<b>内部活水：</b>集团 HR 门户搜索「大数据管理部-AI」一键申请，或企微直联 <b>陈工（工号 806219）</b>",
            "<b>官网直投：</b>登录比亚迪招聘官网 <b>job.byd.com</b> 搜索「大数据管理部-AI」一键投递",
        )
        html = html.replace(
            "<b>内部活水：</b>集团 HR 门户搜「大数据管理部-AI」直投，或企微联系 <b>陈工 (806219)</b>",
            "<b>官网直投：</b>登录比亚迪招聘官网 <b>job.byd.com</b> 搜索「大数据管理部-AI」",
        )

    dst = lib_dir / dst_rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(html, encoding="utf-8")
    print("Inlined ->", dst_rel)
