"""Regenerate the local recipe sheet from actual templates using synthetic copy."""
import json
from pathlib import Path
from test_v4_design import ROOT,RECIPES,fill,browser_batch,DOM_INSPECTOR_JS


def preview(entry,i,mood):
    hero=ROOT/'assets/curated_heroes'
    by_id={r['id']:(hero/r['file']).as_uri() for r in json.loads((hero/'manifest.json').read_text())['heroes']}
    files=ROOT/'tests/eval_v2/fixtures'
    title=['山水之间','','园区运动日','年度交付里程碑','','新一代平台发布','','信息安全须知','年度创新榜','设计与增长','午间读书会','春日骑行计划'][i-1]
    tag=['春季画展','','趣味挑战','阶段成果','','新品发布','','安全月','团队荣誉','圆桌对话','阅读社','运动季'][i-1]
    art=['04_11','','08_11','04_04','','06_01','','07_02','04_01','02_07','05_12','08_15'][i-1]
    template=(RECIPES/entry['file']).read_text(encoding='utf8')
    if not art:
        return fill(template,i,mood)
    values=dict(TITLE=title,TAG=tag,HERO_URI=by_id['sc'+art],DATETIME_AND_PLACE='4月18日 · 文化中心',
        SHORT_DATE='04/18',SESSION_1_PLACE='东区球场',SESSION_2_PLACE='西区广场',
        SESSION_1_TIME='5月9日 14:00',SESSION_2_TIME='5月10日 15:00',PARTICIPATION_NOTE='全员开放 · 现场参与',
        PRIZE_ITEMS=''.join(f'<div class="prize-item"><img src="{(files/("prize_"+k+".jpg")).as_uri()}"><div class="prize-name">{v}</div></div>'
             for k,v in [('tumbler','保温杯'),('tote_bag','帆布袋'),('notebook','笔记本')]),
        MEGA_NUMBER='128,000',KPI_ITEMS=''.join(f'<div><div class="kpi-val">{x}</div><div class="kpi-lbl">{y}</div></div>'
             for x,y in [('96%','按期交付'),('32','覆盖城市'),('12','重点项目')]),
        SUBTITLE='产品体验开放日' if i==6 else '湖畔绿道 · 4月12日',PLACE_TEXT='创新展厅',
        RULE_ITEMS=''.join(f'<div class="rule-item">{x}</div>' for x in ('01　离开工位及时锁屏','02　不点陌生链接','03　敏感文件加密传输','04　异常及时上报')),
        FOOTER_LEFT='信息安全办公室',FOOTER_RIGHT='咨询分机 6100',FOOTER_NOTE='年度创新成果展示',CTA_TEXT='欢迎参加',
        RANK_ROWS=''.join(f'<div class="rank-row"><span class="rank-name">{k}　{v}</span><span class="rank-score">{100-k*2}</span></div>'
             for k,v in enumerate(['智造组','体验组','产品组','工程组','服务组'],1)),
        SPEAKER_CARDS=''.join(f'<div class="sp-card"><div class="sp-avatar"><img src="{(files/("lecturer_"+k+".jpg")).as_uri()}"></div><div class="sp-name">{v}</div><div class="sp-role">{role}</div></div>'
             for k,v,role in [('portrait_studio','林晓','交互设计师'),('square_office','夏阳','产品经理')]))
    for k,v in values.items():
        template=template.replace('{{'+k+'}}',v)
    return fill(template,i,mood)


def build():
    rows=json.loads((RECIPES/'index.json').read_text(encoding='utf8'))
    work=ROOT/'workspace/round7/wall'
    work.mkdir(parents=True,exist_ok=True)
    with browser_batch() as browser:
        page=browser.new_page(viewport=dict(width=1920,height=1920))
        cells=[]
        moods=('09','03','06','12','07','02','01','05','11','08','03','07')
        for i,(entry,mood) in enumerate(zip(rows,moods),1):
            source=work/'sample.html'
            source.write_text(preview(entry,i,mood),encoding='utf8')
            page.goto(source.as_uri())
            page.evaluate('document.fonts.ready')
            assert page.evaluate(DOM_INSPECTOR_JS)['pass'],i
            page.locator('.poster-canvas').screenshot(path=str(work/f'{i}.png'))
            cells.append(f'<article><header><b>{i:02d}</b> {entry["title"]}<small>{entry["aspect"]}</small></header>'
                         f'<section><img src="{i}.png"></section></article>')
        doc=work/'index.html'
        doc.write_text('''<meta charset="UTF-8"><style>
        *{box-sizing:border-box}body{margin:0;padding:46px 52px;background:#edf1f5;color:#122338;font:26px "PingFang SC",sans-serif}
        h1{margin:0 0 25px;font-size:44px}p{float:right;color:#4a5b70;margin-top:13px}
        main{display:grid;grid-template-columns:repeat(4,1fr);gap:32px}
        header{display:flex;align-items:center;gap:12px;margin-bottom:14px;font-weight:600}
        b{font:700 26px Helvetica;color:#145ca5}small{margin-left:auto;color:#45576b;font:21px Helvetica}
        section{height:512px;display:grid;place-items:center;background:#dfe6ef;border-radius:10px}
        img{display:block;max-width:418px;max-height:502px;box-shadow:0 4px 8px #142b451a}
        </style><p>任选编号搭配色板　·　实际排版按内容调整</p><h1>海报版式参考</h1><main>'''
                       +''.join(cells)+'</main>',encoding='utf8')
        page.goto(doc.as_uri())
        page.evaluate('document.fonts.ready')
        page.screenshot(path=str(ROOT/'assets/pickers/recipes_sheet.jpg'),quality=93,full_page=True)


if __name__=='__main__':
    build()
