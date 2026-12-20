"""Office poster typography. The composition, illustration budget and contacts are local."""
from functools import lru_cache
from html import escape
from classic import sheet, width_of
from font_loader import get_local_font_css
from scene_catalog import ASPECT_PRESETS
from office import groups, ROUTES

def department_lines(text, width, target, lines=3):
    """Prefer divisions at unit boundaries. Preserve the original string apart from line breaks."""
    if not text:return '',0
    choices=[]
    def boundary(i):
        if i==len(text):return 0
        if text[i:].lstrip().startswith(tuple('、，。)）·/—-')):return 90
        if text[i-1] in '（(':return 70
        if text[i-1] in ' /·—-':return 0
        if text[i].isspace():return 1
        if text[:i].endswith(('事业部','中心','公司','集团','分厂','工厂','研究院','业务部','实验室','委员会','研究所','部门','事业群','团队')):return 0
        if text[i-1] in '部科处室院厂组':return 2
        if text[i] in '部科处室院厂组':return 50
        if text[i-1].isascii() and text[i].isascii():return 45
        if text[:i].endswith(('制造','智能','技术','研发','项目','数字化','装备','开发','工厂','自动化','设计','业务','研究','管理')):return 8
        return 30
    for count in range(1,lines+1):
        if count>len(text):continue
        ideal=width_of(text)/count
        @lru_cache(None)
        def split(start,left):
            if not left:return (0,()) if start==len(text) else (float('inf'),())
            best=(float('inf'),())
            for end in range(start+1,len(text)-left+2):
                if left==1 and end!=len(text):continue
                part=text[start:end]
                if not part.strip():continue
                value,rows=split(end,left-1)
                score=value+(width_of(part)-ideal)**2+boundary(end)
                if score<best[0]:best=(score,(part,)+rows)
            return best
        score,parts=split(0,count)
        if not parts:continue
        px=min(target,int(width/(max(width_of(x.strip()) for x in parts)+.18)))
        # Penalize line breaks proportionally. Do not let a tiny single line beat a readable multi-line name.
        if px>=34:choices.append((px/(count**.55)-score*.12 - (10 if count>2 and len(text)<30 else 0),px,parts))
    if not choices:raise ValueError('DEPARTMENT_CAPACITY')
    _,size,rows=max(choices)
    value=escape('\n'.join(x.strip() for x in rows))
    return f'<h2 class="division" style="font-size:{size}px">{value}</h2>',len(rows)

def job_height(b,n,lines):
    """Reserve copy, QR and legible job rows first. Scale the illustration with open positions."""
    ratio=b['aspect']
    start,step,floor={'9:16':(645,61,155),'3:4':(457,44,86),'1:1':(287,33,50),
                      '16:9':(556,51,130),'2.35:1':(347,38,88)}[ratio]
    wide=ratio in ('16:9','2.35:1')
    height=start-(n-1)*step-38*max(0,lines-1)
    if not wide:
        height-=min(110,32*len(b['details'])+40*len(b['rows']))
        if b.get('qr') or b.get('qr_image'):height-=40
        if b.get('contact') or b.get('phone'):height-=25
        if b.get('brand'):height-=52
    return max(floor,height)

def lecture_heading(title):
    pivot=len(title)//2
    small=len(title)%2 and title[pivot] in "的与和在"
    left,right=title[:pivot],title[pivot+int(small):]
    mid='<em>'+title[pivot]+'</em>' if small else ''
    a=min(220,430//len(left))
    b=min(206,(354 if small else 431)//len(right))
    return (f'<h1><span style="font-size:{a}px">{left}</span>'
            f'<span style="font-size:{b}px">{mid}{right}</span></h1>')

def compose_office(b,d,image,qr,footer,heading):
    key=d['id']
    kind=ROUTES[key]
    records=b[kind]
    n=len(records)
    w,h=ASPECT_PRESETS[b['aspect']]
    wide=w>h
    shape='banner' if h<900 else 'land' if wide else 'square' if w==h else 'tall' if h>1500 else 'portrait'
    photos=any(r.get('image') or r.get('generated') for r in records)
    show_cover=kind=='jobs' or not photos or b.get('cover_image') or b.get('hero')
    classes=['poster-canvas','office',shape,kind,key,'n'+str(n)]
    if wide:classes.append('side')
    if photos:classes.append('photos')
    if show_cover:classes.append('illustrated')
    if n>=5:classes.append('many')
    if qr:classes.append('hascode')
    if any(r.get('note') for r in records):classes.append('annotated')
    if len(b['rows'])+len(b['details'])>1:classes.append('busy')
    if b.get('phone') or b.get('contact'):classes.append('contacts')
    if not b.get('hero') and not b.get('cover_image') and d['art'].endswith('.svg'):classes.append('vector')
    tag_text=b.get('tag','')
    division=''
    dept_lines=0
    cap=135 if wide else 160
    if kind=='jobs':
        dept=b.get('department','')
        if dept:
            classes.append('named')
            width=667 if wide else 943
            target=55 if wide or w==h else 65
            division,dept_lines=department_lines(dept,width,target)
            if dept_lines>1:classes.append('multiline')
            if dept_lines>2:classes.append('long')
    tag='<div class="tag"><i></i>'+escape(tag_text)+'</div>' if tag_text else ''
    number='<div class="number">'+escape(b['number'])+'</div>' if b.get('number') else ''
    zone=684 if wide else 935
    simple_photos=(photos and not show_cover and not qr and not b.get('brand')
                   and not b.get('number') and not b['rows'] and not b['details']
                   and len(b['title'])<=9 and len(tag_text)<=13
                   and max(len(b.get(k,'')) for k in ('date','place'))<=16)
    if wide and simple_photos and key=='faculty' and n==1:
        classes.append('profile')
        zone,cap=948,165
    if d.get('lecture'):
        classes.append('lecture')
    elif key=='faculty' and not show_cover and n==1 and not wide and w!=h and not qr and not b.get('number') and not b['rows'] and not b['details'] and 3<=len(b['title'])<=10 and len(tag_text)<=10:
        classes.append('vertical')
        cap=min(165 if shape=='portrait' else 192,int((910 if shape=='portrait' else 1240)/len(b['title'])))
        zone=2000
    if key=='rewards' and n==3 and photos and all(r.get('image') or r.get('generated') for r in records):
        classes.append('trio')
        if wide and simple_photos:
            classes.append('spread')
            zone,cap=1050,146 if shape=='land' else 114
    title=lecture_heading(b['title']) if d.get('lecture') else heading(b,key,zone,cap)
    hero='<figure><img class="art" alt="" src="'+escape(image)+'"></figure>' if show_cover else ''
    mark='<i class="signature"></i>' if width_of(b["title"])<=4 else ""
    banner='<header><div class="mast">'+mark+tag+title+division+number+'</div>'+hero+'</header>'
    if d.get('lecture'):
        banner='<div class="auditorium" style="background-image:url('+escape(image)+')"></div>'+banner
    parts=[]
    for i,(ident,vals,name) in enumerate(groups(b)):
        pic='<div class="pic"><img alt="" src="'+escape(name)+'"></div>' if name else ''
        label='<div class="primary">'+escape(vals[0])+'</div>'
        extra=''.join('<div class="'+field+'">'+escape(records[i][field])+'</div>'
                      for field in ('role','topic','label','count','place','note') if field in records[i])
        group=f'data-fact-group="{ident}" data-asset-group="{ident}"'
        text='<div class="caption">'+label+extra+'</div>'
        parts.append(f'<article {group} class="{"picture" if name else "plain"}">'+pic+text+'</article>')
    cols=(2 if n>=5 else 1) if kind=='jobs' else (1 if n==1 else 2 if n<=4 and n!=3 else 3)
    if kind=='prizes' and n==3 and not wide:cols=2
    data=f'<div class="list" style="--cols:{cols}">'+''.join(parts)+'</div>'
    foot=footer(b,qr,False)
    if not foot:classes.append('no-foot')
    css=sheet('common.css')+sheet('office.css')
    art_height=job_height(b,n,dept_lines) if kind=='jobs' else 0
    variables=f':root{{--w:{w}px;--h:{h}px;--art-h:{art_height}px}}'
    return ('<!doctype html><meta charset="UTF-8"><style>'+get_local_font_css()+variables+css+
            '</style><main lang="zh-CN" class="'+' '.join(classes)+'">'+banner+data+foot+'</main>')
