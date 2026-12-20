"""Fixed editable print layouts. No model-supplied markup or arbitrary CSS."""
from html import escape
import re
import unicodedata
from font_loader import get_local_font_css
from brand_vi import get_brand_logo_data_uri
from scene_catalog import ROOT,ASPECT_PRESETS

def units(text):
    return sum(1 if unicodedata.east_asian_width(c) in "WF" else .59 for c in text)

def heading(b,key,width,maximum,*,two=False):
    title=b["title"]
    lines=[title]
    if (two and units(title)>4) or units(title)*min(96,maximum)>width:
        endings=("一本书","职工篮球赛","篮球联赛","篮球比赛","篮球赛","文体派对","产品发布","校园招聘","招聘","分享会","安全周","讲座","设计展","联赛","论坛","邀请函","派对")
        cuts=[len(title)-len(t) for t in endings if title.endswith(t) and len(title)-len(t)>=2]
        m=min(cuts,key=lambda c:abs(units(title[:c])-units(title[c:]))) if cuts else min(range(2,max(3,len(title)-1)),key=lambda n:abs(units(title[:n])-units(title[n:])))
        if title[m:]: lines=[title[:m],title[m:]]
    weights=[min(maximum,int(width/max(units(v)+.12,1))) for v in lines]
    if min(weights)<76: raise ValueError("TITLE_CAPACITY")
    bits=''.join(f'<span style="font-size:{size}px">{escape(t)}</span>' for t,size in zip(lines,weights))
    return f'<h1 style="font-size:{max(weights)}px">'+bits+'</h1>'

def qr_block(b,qr):
    return '<div class="qr" data-qr>'+qr+'<div>'+escape(b.get("qr_label",""))+'</div></div>' if qr else ''

def footer(b,qr,big):
    groups=[]
    for i,row in enumerate(b.get("rows",[])):
        group=''.join(f'<div>{escape(x)}</div>' for x in row)
        groups.append(f'<section class="entry" data-fact-group="s{i+1}">{group}</section>')
    rows='<div class="groups">'+''.join(groups)+'</div>' if groups else ''
    extras=''.join('<p>'+escape(x)+'</p>' for x in b.get("details",[]))
    if b.get('contact') or b.get('phone'):
        from office import CONTACT_LABELS
        cells=''.join(f'<div class="{key}"><span>{label}</span><b>{escape(b[key])}</b></div>'
                      for key,label in CONTACT_LABELS.items() if b.get(key))
        extras+='<div class="reach">'+cells+'</div>'
    date=''.join('<div>'+escape(b[k])+'</div>' for k in ("date","place") if b.get(k))
    if date: date='<div class="when">'+date+'</div>'
    if not any([rows,extras,date,qr,b.get('brand')]):return ''
    mark=""
    if b.get('brand'):
        logo,_=get_brand_logo_data_uri(b["brand"],big)
        if not logo: raise ValueError("INVALID_BRAND")
        mark='<div class="brand"><img src="'+logo+'"></div>'
    code=qr_block(b,qr)
    return '<footer><div class="info">'+mark+date+rows+extras+'</div>'+code+'</footer>'

def compose(b,d,image,qr):
    from art_library import finish
    return finish(_compose(b,d,image,qr),b,d)

def _compose(b,d,image,qr):
    if d['id']=='internal':
        from recruiting import compose_recruitment
        return compose_recruitment(b,d,image,qr,footer,heading)
    if d.get('kind')=='office':
        from office_layout import compose_office
        return compose_office(b,d,image,qr,footer,heading)
    if 'series' in d:
        from classic import compose_classic
        return compose_classic(b,d,image,qr,footer)
    key=d['id']
    w,h=ASPECT_PRESETS[b["aspect"]]
    wide=w>h
    square=w==h
    ratio="wide" if wide else "square" if square else "tall" if h==1920 else "portrait"
    dark=key in ('court','forum','gala','launch')
    ink='#fbf4df' if dark else '#192e39'
    dense=len(b.get("details",[]))+len(b.get("rows",[]))>=4 or sum(len(x) for x in b.get('details',[]))>70
    flags=[ratio,key,b.get('palette','original')]
    if dense:flags.append("dense")
    if len(b.get("rows",[]))==2 and max(sum(units(v) for v in row) for row in b["rows"])<12: flags.append('pair')
    if not (b.get('date') or b.get('place')):flags.append('no-date')
    if not b.get('rows') and not b.get('details'):flags.append('short')
    if b.get('hero'):flags.append('dynamic')
    number='<div class="number">'+escape(b['number'])+'</div>' if b.get('number') else ''
    tag='<div class="tag">'+escape(b['tag'])+'</div>' if b.get('tag') else ''
    if not number:flags.append('unnumbered')
    width=850 if not wide else 790
    sizes={
        "court":(570 if not wide else 760,179,True),
        "dragon":(841 if not wide else 743,204,False),
        "hire":(width,171,False),"gala":(width,146,False),
        "tea":(width,160,False),"forum":(855 if not wide else 778,143,False),
        "read":(576 if not wide else 688,134,True),
        "launch":(width,131,False),"paper":(width,174,False),
        "fair":(width,145,False),"safe":(width,144,False),"ride":(width,183,False)}
    x,s,two=sizes[key]
    if square or h<860 or dense:s=int(s*.86)
    headline=heading(b,key,x,s,two=two)
    art='<figure><img class="art" src="'+escape(image)+'"></figure>'
    # Each family has its own visual anchor, rhythm, decoration and information treatment.
    if key=="court":
        motif='<div class="stripes"><i></i><i></i><i></i></div>'
        head=tag+headline+number+motif
    elif key=="dragon":
        head='<div class="seal">'+tag+'</div>'+headline+number
    elif key=="hire":
        head=tag+number+headline+'<div class="arrow"></div>'
    elif key=="paper":
        head=tag+headline+number
        art+='<i class="crease"></i>'
    elif key=="gala":
        head='<div class="crown"></div>'+tag+headline+number
    elif key=="tea":
        head=tag+headline+number
        art+='<i class="sun"></i>'
    elif key=="read":
        head=tag+headline+number
        art+='<i class="bookmark"></i>'
    elif key=="forum":
        head=tag+headline+number
        art+='<div class="orbit"></div>'
    elif key=="launch":
        head=tag+headline+number+'<div class="pulse"></div>'
    elif key=="ride":
        head=tag+headline+number
        art+='<div class="trail"></div>'
    elif key=="safe":
        head=tag+headline+number
        art+='<div class="corners"></div>'
    else:
        head=tag+headline+number
        art+='<i class="rivet"></i>'
    footer_html=footer(b,qr,dark)
    accent='#a0bbff' if 'night' in flags else d["accent"]
    css=(ROOT/'assets/print.css').read_text(encoding="utf-8")
    template=(ROOT/'assets/editions'/key/'layout.css').read_text(encoding="utf-8")
    root=f':root{{--accent:{accent};--ink:{ink};--w:{w}px;--h:{h}px}}'
    return ('<!DOCTYPE html><meta charset="UTF-8"><style>'+get_local_font_css()+root+css+template+
            '</style><main class="poster-canvas '+' '.join(flags)+'">'+art+'<header>'+head+'</header>'+footer_html+'</main>')
