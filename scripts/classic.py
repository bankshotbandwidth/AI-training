"""Six V1 compositions. Responsive type and image frames belong to the approved design."""
from html import escape
from pathlib import Path
from functools import lru_cache
from canvas_facts import ASPECT_PRESETS
from font_loader import get_local_font_css

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SERIES = ("full_bleed_overlay", "editorial_magazine", "vertical_oriental",
          "mega_number", "diagonal_kinetic", "ceremonial_center")

@lru_cache(maxsize=12)
def sheet(file):
    return (ASSETS/'classic'/file).read_text(encoding='utf-8')

def width_of(text):
    return sum(.56 if ch.isascii() else 1 for ch in text)

def title_lines(text, d, family, wide, square, banner):
    """Prefer a full line, then keep activity names together when breaking."""
    vertical = family == 3
    if vertical:
        if len(text)>12: raise ValueError('TITLE_CAPACITY')
        extent = 405 if banner else 550 if square else 635 if wide else 805
        available = 6 if not banner else 4
        count = len(text)
        if count > available:
            cut = (count+1)//2
            pieces = [text[:cut],text[cut:]]
        else:
            pieces = [text]
        size = min(161 if not (wide or square) else 126, int(extent/(max(map(len,pieces))+.25)/1.115))
    else:
        width = 915
        if wide:width=688 if family in (2,4,5,6) else 750
        if family == 6 and not wide: width=804
        if d['limit'] and not wide: width=d['limit']
        if d['id']=='three' and square: width=410
        if d['id']=='three' and d['compact']:width=557
        sizes = [160,156,140,126,139,122]
        maximum = sizes[family-1]
        if wide or square:maximum = min(maximum,120 if not banner else 112)
        if d['face']=='display': width *= 1.13
        if d['id']=='night' and not wide:maximum=136 if not square else 124
        pieces = [text]
        if width_of(text)*min(maximum,87)>width or (d['limit'] and len(text)>5 and not wide):
            splits=[d['cut'],'篮球赛','篮球联赛','足球联赛','马拉松','邀请函','读书会','发布会','黑客松','设计论坛','培训讲座','校园招聘','茶叙','交流会','表彰大会','分享会','答谢晚宴','周年庆典','运动会','报告会','音乐会']
            cuts=[len(text)-len(word) for word in splits if word and text.endswith(word) and len(text)-len(word)>=2]
            middle=min(cuts or range(2,len(text)-1),key=lambda k:abs(width_of(text[:k])-width_of(text[k:])))
            pieces=[text[:middle],text[middle:]]
        size=min(maximum,int(width/(max(map(width_of,pieces))+.08)))
    if size<76:raise ValueError('TITLE_CAPACITY')
    parts=''.join('<span>'+escape(line)+'</span>' for line in pieces)
    return f'<h1 style="font-size:{size}px">{parts}</h1>'

def compose_classic(b,d,image,qr,footer):
    idx=SERIES.index(d['series'])+1
    w,h=ASPECT_PRESETS[b['aspect']]
    wide,square,banner=w>h,w==h,h==766
    shape='banner wide' if banner else 'wide' if wide else 'square' if square else 'tall' if h==1920 else 'portrait'
    classes=['poster-canvas','classic','f'+str(idx),'k-'+d['id'],shape]
    rows=b['rows']
    if b.get('hero'):classes.append('dynamic')
    if qr:classes.append('with-qr')
    if b.get('brand'):classes.append('with-brand')
    if len(rows)==2 and max(sum(map(width_of,row)) for row in rows)<16:classes.append('pair')
    if len(rows)+len(b['details'])>=4 or sum(map(len,b['details']))>48:classes.append('dense')
    if not rows:classes.append('no-rows')
    if not b.get('number'):classes.append('unnumbered')
    if not b.get('place') and not b.get('date'):classes.append('no-date')
    if idx==4 and not b.get('number'): raise ValueError('NEED_REAL_NUMBER')
    if b.get('number') and idx==4 and not any(char.isdigit() for char in b['number']):
        raise ValueError('NEED_REAL_NUMBER')
    d=dict(d,compact=shape=='portrait')
    title=title_lines(b['title'],d,idx,wide,square,banner)
    tag='<div class="tag">'+escape(b['tag'])+'</div>' if b.get('tag') else ''
    number=''
    if b.get('number'):
        n=b['number']
        big=idx==4
        max_px=325 if big else 77
        zone=827 if not wide else 665
        if d['id']=='three' and shape in ('portrait','square'):zone=359
        if big and (square or wide):max_px=222 if not banner else 202
        if big and d['id']=='three' and square:max_px=273
        if big and d['id']=='three' and shape=='portrait':max_px=237
        if idx==5:zone=435
        size=min(max_px,int(zone/(width_of(n)+.02)))
        number=f'<div class="number" style="font-size:{size}px">{escape(n)}</div>'
    header='<header>'+tag+title+(number if idx not in (4,5) else '')+'</header>'
    figure='<figure><img alt="" class="art" src="'+escape(image)+'"></figure>'
    extra=number if idx in (4,5) else ''
    dark=idx==1 or d['id'] in ('spring','moon','dinner')
    foot=footer(b,qr,dark)
    if idx==5 and not wide:
        figure='<div class="slash">'+figure+extra+'</div>'
        extra=''
    if not foot:classes.append('no-foot')
    css=sheet('common.css')+sheet(d['series']+'.css')
    variables=(f':root{{--w:{w}px;--h:{h}px;--accent:{d["accent"]};--paper:{d["paper"]};'
               f'--ink:{d["ink"]};--face:var(--font-{d["face"]});--focus:{d["focus"]}}}')
    return ('<!doctype html><meta charset="UTF-8"><style>'+get_local_font_css()+variables+css+
            '</style><main lang="zh-CN" class="'+' '.join(classes)+'">'+extra+header+figure+foot+'</main>')
