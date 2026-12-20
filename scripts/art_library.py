"""Offline, slot-specific image search. Queries never become filenames or poster copy."""
from contextlib import nullcontext
from pathlib import Path
import re
import tempfile

from scene_catalog import ROOT, LIBRARY, ASPECT_PRESETS, pick
from wan_asset import read_json
import office

INDEX = read_json(ROOT/'assets/curated_heroes/pairings.json')
PLATES = INDEX['plates']
ORIGINALS = {entry['file']: key for key,entry in PLATES.items()}
POOLS = INDEX['pools']
MEDIA = {'photo':'摄影','ink':'水墨插画','illustration':'插画','render':'三维渲染'}
MEDIUM = re.compile(r'摄影|照片|写实|实拍|插画|插图|手绘|photo|illustration')
STOP = {'不要','不想要','不喜欢','别用','去掉','排除','换掉'}
def key_of(art):
    return ORIGINALS.get(art,art)

def resolve(key):
    if key in LIBRARY:return key
    return PLATES[key]['file']

def indoor(b):
    venues=[b.get('place','')]+[field for row in b['rows'] for field in row]
    return any(re.search('篮球馆|体育馆|室内球场|室内篮球场',v) for v in venues)

def first_art(b):
    """Avoid showing an outdoor court as an indoor venue. Freeze the choice in the first draft."""
    if (b['mode']=='ready' and b['template']=='day' and not b.get('cover_image') and
            'art_id' not in b and indoor(b)):
        return dict(b,art_id='court')
    return b

def slot(b,d):
    if d.get('lecture'):return 'lecture'
    if b['template']=='internal':return b['edition']
    if b['template'] in ('faculty','rewards') and any(
            row.get('image') or row.get('generated') for row in b[office.ROUTES[b['template']]]):
        raise ValueError('ATTACHMENT_ONLY')
    return b['template']

def item(k):
    if k in PLATES:
        return PLATES[k]['label'],PLATES[k]['label'],1
    entry=LIBRARY[k]
    meta=entry['composition']
    label=entry['style_tag']
    tokens=[label,*meta.get('subjects',[]),INDEX['terms'].get(k,''),MEDIA.get(meta.get('medium'),'')]
    if entry.get('tone')=='dark':tokens.append('暗色')
    return label,' '.join(tokens).lower(),meta['source'][0]/meta['source'][1]

def matches(value,query):
    if not query:return [],[]
    if re.search('生产线|产线|车间|实景|实拍原图',query) and query not in value:return [],[]
    # A medium by itself cannot satisfy a subject request such as 海豚照片.
    style=MEDIUM.search(query)
    core=MEDIUM.sub('',query).strip(' 的风格图')
    if core and style:
        direct,related=matches(value,core)
        if not (direct or related):return [],[]
        want=style.group()
        if not any(matches(value,want)):return [],[]
        return direct,related
    direct,related=[],[]
    if query in value:direct.append(query)
    # Keep place and scene descriptors such as 落地窗 when sent as separate keywords.
    direct.extend(t for t in query.split() if len(t)>=2 and t in value)
    for group in INDEX['synonyms']:
        wanted=[word for word in group if word in query]
        if not wanted:continue
        direct.extend(word for word in wanted if word in value)
        if not any(word in value for word in wanted):
            related.extend(word for word in group if word in value)
    return list(dict.fromkeys(direct)),list(dict.fromkeys(related))

def terms(query):
    if not query:return '',[]
    if len(query)>120 or re.search(r'[<>/\\\x00-\x1f]',query):raise ValueError('BAD_ART_QUERY')
    value=query.strip().lower()
    if value in ('换一张','换张图','再换一张','再来一张','换个背景','随便换一张'):return '',[]
    yes,no=[],[]
    for phrase in re.split(r'[,，。；;、\s]+|换成|改成|想要一张',value):
        neg=next((t for t in sorted(STOP,key=len,reverse=True) if phrase.startswith(t)),None)
        if neg:no.append(phrase[len(neg):])
        else:yes.append(phrase)
    return ' '.join(yes).strip(),no

def ranked(role,aspect,query='',used=(),skip=()):
    """Prioritise literal matches, then aliases; never silently swap a fallback."""
    wanted,no=terms(query)
    pool=POOLS[role]
    wide=aspect in ('16:9','2.35:1')
    ratio=1.85 if role in ('press','blue','lesson','faculty','tech','design','salon') else (
        1.45 if wide else .74 if role in ('sun','lecture','moon','spring','portrait','motor','night','gather') else 1.18)
    rows=[]
    for order,k in enumerate(pool):
        if k in used or k in skip:continue
        label,meta,source_ratio=item(k)
        if any(any(matches(meta,n)) for n in no):continue
        direct,related=matches(meta,wanted)
        kind='direct' if direct else 'related' if related else 'fallback' if wanted else 'browse'
        priority={'direct':0,'related':1,'browse':2,'fallback':3}[kind]
        fit=min(ratio/source_ratio,source_ratio/ratio)
        # In the manifest a crop stores the cut-off fraction of the focal area last.
        crop=LIBRARY[k]['composition'].get('crops',{}).get(aspect) if k in LIBRARY else None
        penalty=2*crop[2] if crop else 0
        rank=(priority,-sum(len(t) for t in direct),-len(related),order-2*fit+penalty,order)
        rows.append((rank,dict(id=k,label=label,match=kind,terms=(direct or related)[:3])))
    rows=[v for _,v in sorted(rows)]
    hits=[v for v in rows if v['match']!='fallback']
    return hits or rows

def bind(b,d):
    if 'art_id' not in b:return d
    if b['mode']!='ready' or b.get('cover_image'):raise ValueError('ART_SOURCE_CONFLICT')
    key=b['art_id']
    if not isinstance(key,str) or key not in POOLS[slot(b,d)] or key==key_of(d['art']):
        raise ValueError('INVALID_ART_ID')
    return dict(d,art=resolve(key),replacement=key)

def finish(html,b,d):
    """Keep the typography and all box geometry. Only the primary image may move."""
    key=d.get('replacement')
    if not key:return html
    x,y=INDEX['focus'].get(key,[50,50])
    if d.get('lecture'):
        rule=f'.faculty.lecture .auditorium{{background-position:{x}% {y}%}}'
    else:
        rule=f'figure:not(.inset) > img.art{{object-position:{x}% {y}%!important}}'
    if key=='touring' and b['aspect']=='9:16':
        # Keep the complete car in frame on the narrowest canvas.
        rule+='.k-motor figure img.art{object-fit:contain;background:linear-gradient(#7fa9c9 23%,#213349 69%)}'
    # Shape light and shadow in the text areas, without changing the text colours.
    rule+=(ROOT/'assets/classic/replacement.css').read_text(encoding='utf-8')
    return html.replace('</style>',rule+'</style>',1)

def snapshot(folder,base=None):
    from studio import normalize
    if not (folder/'delivery.json').exists():
        if base is not None:raise ValueError('NO_PUBLISHED_REVISION')
        b=normalize(read_json(folder/'brief.json'))
        facts=read_json(folder/'facts.json') if (folder/'facts.json').exists() else None
        return b,[],None,facts
    receipt=read_json(folder/'delivery.json')
    state=read_json(folder/'poster_state.json')
    rev=state['revision']
    if receipt['revision']!=rev or (base is not None and base!=rev) or receipt['task']!=state['task']:
        raise ValueError('STALE_REVISION')
    layout=state['layout']
    b=normalize(layout['brief'])
    if office.fingerprints(folder,b)!=layout.get('attachments',{}):raise ValueError('ATTACHMENT_CHANGED')
    return b,layout.get('art_history',[]),rev,layout.get('source') or None

def context(folder,base):
    b,history,rev,source=snapshot(folder,base)
    if b.get('cover_image') or b['mode']!='ready':raise ValueError('PROTECTED_COVER')
    d=office.lecture_design(folder,b,pick(b))
    role=slot(b,d)
    default=key_of(d['art'])
    current=b.get('art_id',default)
    first=history[0] if history and history[0] in POOLS[role] else default
    excluded=set(history)|{default,current}
    if role in ('day','night','three','court') and indoor(b):
        excluded.add('sc08_11')
    return b,role,first,current,excluded,rev,source

def options(folder,base=None,query='',skip=(),preview=False,browser=None):
    b,role,default,current,used,rev,source=context(folder,base)
    rows=ranked(role,b['aspect'],query,used,skip)[:10]
    result=dict(template=b['template'],slot=role,aspect=b['aspect'],base=rev,current=current,
                original=default,choices=rows,exhausted=not rows,
                fallback=bool(rows and rows[0]['match']=='fallback'))
    if preview and rows:
        result['sheet']=board(folder,b,rows,source,browser)
    return result

def swap(folder,base,query='',chosen=None,original=False,skip=(),browser=None):
    from studio import stage
    b,role,default,current,used,rev,source=context(folder,base)
    if base is None:raise ValueError('NO_PUBLISHED_REVISION')
    if sum(bool(x) for x in (query,chosen,original))>1 or chosen=='':
        raise ValueError('INVALID_ART_ID')
    if original:
        if current==default:raise ValueError('ALREADY_ORIGINAL')
        if default in POOLS[role]:b['art_id']=default
        else:b.pop('art_id',None)
    else:
        if chosen:
            if chosen==current:raise ValueError('SAME_ART')
            if chosen not in POOLS[role]:raise ValueError('INVALID_ART_ID')
        else:
            rows=ranked(role,b['aspect'],query,used,skip)
            if not rows:raise ValueError('ART_EXHAUSTED')
            if rows[0]['match']=='fallback':raise ValueError('NO_ART_MATCH')
            chosen=rows[0]['id']
        b['art_id']=chosen
    return stage(folder,b,source=source,base=rev,browser=browser)

def board(folder,b,rows,source,browser):
    """One proof sheet without creating candidates, revisions or replacing exports."""
    from studio import materials, frozen
    from editions import compose
    from render_and_inspect import browser_batch, render_poster
    from PIL import Image, ImageDraw, ImageFont
    from color_extractor import checked_raster
    import uuid
    w,h=ASPECT_PRESETS[b['aspect']]
    scale=min(375/w,465/h)
    width,height=round(w*scale),round(h*scale)
    n=len(rows)
    cols=2 if n==4 else min(3 if w>h or n<=6 or n==9 else 4,n)
    gap=18
    sheet=Image.new('RGB',(gap+(width+gap)*cols,gap+(height+gap+36)*((len(rows)+cols-1)//cols)),'#e9e9e6')
    pen=ImageDraw.Draw(sheet)
    font=ImageFont.truetype(str(ROOT/'assets/fonts/BarlowCondensed-Bold.ttf'),22)
    session=browser_batch() if browser is None else nullcontext(browser)
    with tempfile.TemporaryDirectory(dir=folder) as temp,session as browser:
        for i,row in enumerate(rows):
            spec=dict(b,art_id=row['id'])
            d,image,qr=materials(folder,spec)
            html=compose(spec,d,image.as_uri(),qr)
            target=folder/('proof_'+uuid.uuid4().hex+'.html')
            preview=Path(temp)/'preview.png'
            with target.open('x',encoding='utf8') as stream:stream.write(html)
            try:
                result=render_poster(target,preview,scale=scale,aspect=b['aspect'],facts=frozen(spec,source),
                                     asset_root=folder,browser=browser)
                if not result.get('pass'):raise ValueError('ART_PREVIEW_FAILED')
                x=gap+(i%cols)*(width+gap)
                y=gap+(i//cols)*(height+gap+36)
                with checked_raster(preview,root=Path(temp)) as im:sheet.paste(im,(x,y))
                pen.text((x+4,y+height+8),f"{i+1:02}   /   {row['id']}",fill='#162839',font=font)
            finally:
                target.unlink(missing_ok=True)
    name='choices_'+uuid.uuid4().hex[:10]+'.jpg'
    with (folder/name).open('xb') as stream:sheet.save(stream,format='JPEG',quality=92)
    return name
