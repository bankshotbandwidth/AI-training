"""Internal mobility covers. Keep all the copy selectable, including the split title."""
from html import escape

from canvas_facts import ASPECT_PRESETS
from classic import sheet, width_of
from font_loader import get_local_font_css
from office import groups
from office_layout import department_lines
from scene_catalog import hero_file


def positions(brief):
    cells=[]
    for ident,values,_ in groups(brief):
        extra=''.join('<span>'+escape(value)+'</span>' for value in values[1:])
        cells.append(f'<article data-fact-group="{ident}"><strong>{escape(values[0])}</strong>'
                     +('<div>'+extra+'</div>' if extra else '')+'</article>')
    return '<section class="roles">'+''.join(cells)+'</section>'


def compose_recruitment(b, d, image, qr, footer, heading):
    key=d['edition']
    w,h=ASPECT_PRESETS[b['aspect']]
    side=w>h
    small=w==h or h<900
    n=len(b['jobs'])
    dept=b.get('department') or b.get('tag','')
    tag=b.get('tag','') if b.get('department') else ''
    info=dict(b)
    dark=key in ('team','steel')
    crowded=small or n>4 or len(dept)>35 or len(b['details'])+len(b['rows'])>1
    classes=['poster-canvas','hire',key,'side' if side else 'page']
    if small:classes.append('compact')
    if h>1500:classes.append('tall')
    if dark:classes.append('dark')
    if n>4:classes.append('many')
    if n==1:classes.append('single')
    if crowded:classes.append('busy')
    if b.get('cover_image'):classes.append('provided')

    # Put the dateline in the masthead, away from the QR code and contacts.
    meta=[]
    if tag:meta.append('<b>'+escape(tag)+'</b>')
    if b.get('number'):meta.append('<b>'+escape(b['number'])+'</b>')
    if not side and key!='sun':
        keys={'team':['date'],'bridge':['place'],'steel':['place']}.get(key,['place','date'])
        for k in keys:
            if info.get(k) and width_of(info[k])<=18:
                meta.append('<span>'+escape(info.pop(k))+'</span>')
    mast='<div class="mast">'+''.join(meta)+'</div>' if meta else ''
    target=48 if crowded else 56
    if key in ('bridge','steel','team'):target=43 if crowded else 48
    measure=780 if side else 961
    if key in ('bridge','team','steel') and not side and len(dept)<=35:measure=705
    if key=='press' and h>1500 and n>4 and len(dept)<13:target=78
    division,_=department_lines(dept,measure,target)
    # Give short headlines breathing room. Do not shrink jobs or department text.
    cap={'press':215,'bridge':169,'steel':208,'team':124,'sun':162,'blue':134}[key]
    if side:cap=min(cap,142 if not small else 112)
    if not side and crowded:cap=min(cap,130 if small else 169)
    split=key=='blue' and not side and not small and width_of(b['title'])<=10
    zone=775 if side else 484 if split else 958
    title=heading(b,'internal',zone,cap,two=split)
    if key=='press' and b['title']=='内部招聘':
        title=title.replace('内部招聘','内部<em>招聘</em>')
    art='<figure><img class="art" alt="" src="'+escape(image)+'"></figure>'
    inset=''
    if d.get('inset') and split:
        uri=hero_file({'art':d['inset']}).as_uri()
        inset='<figure class="inset"><img class="art" alt="" src="'+escape(uri)+'"></figure>'
    jobs=positions(b)
    if qr and not side and key in ('press','steel','bridge','team','blue'):
        # Move the code up into the jobs block. This keeps the contact line full width.
        from editions import qr_block
        code=qr_block(b,qr)
        jobs='<div class="apply">'+jobs+code+'</div>'
        qr=''
    foot=footer(info,qr,dark)
    if key=='sun' and not side and not small:
        body='<header>'+mast+title+division+'</header><section class="spread">'+art+jobs+'</section>'+foot
    elif key=='blue' and split:
        classes.append('diptych')
        body=(mast+'<section class="spread"><header>'+title+inset+'</header>'+art+'</section>'
              +division+jobs+foot)
    else:
        before=key in ('bridge','team','steel','sun')
        top='<header>'+mast+title+(division if before else '')+'</header>'
        story=top+art+('' if before else division)
        if side:
            body='<section class="story">'+story+'</section><aside>'+jobs+foot+'</aside>'
        else:
            body=story+jobs+foot
    variables=f':root{{--w:{w}px;--h:{h}px}}'
    css=sheet('common.css')+sheet('recruiting.css')
    return ('<!doctype html><meta charset="UTF-8"><style>'+get_local_font_css()+variables+css+
            '</style><main lang="zh-CN" class="'+' '.join(classes)+'">'+body+'</main>')
