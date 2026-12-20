"""Two art sources, one set of approved finished templates. Stage, inspect, publish, revise."""
import argparse
from copy import deepcopy
import hashlib
from html import escape
import json
from pathlib import Path
from PIL.Image import DecompressionBombError
import re
import sys
from urllib.parse import urlsplit

from canvas_facts import ASPECT_PRESETS,compact,validate
from color_extractor import checked_raster
from scene_catalog import DESIGNS,catalog,pick,hero_file,ROOT,LIBRARY
from editions import compose
import office
from make_qrcode import generate_qr_svg
from wan_asset import read_json,valid_hero,GENERATED,checked_bytes

TEXT=("title","tag","number","date","place","qr_label","department","contact","phone")
FIELDS=set(TEXT)|set(office.FIELDS)|{"edition","cover_image","template","mode","aspect","hero","palette","details","rows","qr","qr_image","brand"}
CAP={"department":48,"contact":24,"phone":32,"title":20,"tag":22,"number":10,"date":40,"place":44,"qr_label":16}

def clean(value,limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or re.search(r'[\x00-\x1f<>]',value):
        raise ValueError("BAD_TEXT_OR_CAPACITY")
    return value.strip()

def normalize(spec,*,paginating=False):
    b=deepcopy(spec)
    if not isinstance(b,dict) or set(b)-FIELDS or "title" not in b: raise ValueError("INVALID_FIELDS")
    for k in TEXT:
        if k in b:b[k]=clean(b[k],CAP[k])
    for key,cap in (("rows",6),("details",7)):
        if not isinstance(b.setdefault(key,[]),list) or len(b[key])>cap:raise ValueError("OVER_CAPACITY")
    for r in b["rows"]:
        if not isinstance(r,list) or len(r) not in (2,3):raise ValueError("ROW_NEEDS_TWO_OR_THREE_FIELDS")
        for i,v in enumerate(r):r[i]=clean(v,45)
    b['details']=[clean(v,90) for v in b['details']]
    if b.setdefault("aspect","3:4") not in ASPECT_PRESETS:raise ValueError("INVALID_ASPECT")
    if b.setdefault("mode","ready") not in ("ready","dynamic"):raise ValueError("INVALID_MODE")
    design=pick(b)
    b["template"]=design["id"]
    if b["template"]=="internal":b["edition"]=design["edition"]
    office.validate_contacts(b)
    if b.get('palette','original')!='original' and (b['mode'],b['template'],b.get('palette'))!=('dynamic','court','night'):
        raise ValueError("INVALID_PALETTE")
    if b.get("brand") and b["brand"] not in ("byd","dynasty","ocean","denza","yangwang","fangchengbao","findreams"):
        raise ValueError("INVALID_BRAND")
    if b.get('qr') and b.get('qr_image'):raise ValueError("DUPLICATE_QR")
    if b.get("qr_label") and not (b.get("qr") or b.get("qr_image")): raise ValueError("NEED_QR")
    if b.get('qr'):
        url=clean(b['qr'],512)
        if urlsplit(url).scheme not in ('http','https') or not urlsplit(url).hostname:
            raise ValueError('URL_ONLY')
    if b.get("mode")=="ready" and 'hero' in b:raise ValueError("READY_HAS_FIXED_ART")
    office.normalize_lists(b,clean,paginating=paginating)
    return b

def source_facts(b):
    # Freeze structured input before layout. Each multi-field event has its own group.
    texts=[b[k] for k in TEXT if k in b]+b["details"]
    keep=[dict(id=f"s{i+1}",keep=row[:],exact=True) for i,row in enumerate(b["rows"])]
    f=dict(aspect=b["aspect"],required_text=texts,required_groups=keep,
           only_text=texts+[s for row in b["rows"] for s in row])
    if b.get('qr'):
        raw=generate_qr_svg(b["qr"])
        f['required_qr']=hashlib.sha256(re.search(r'<path d="([^"]+)"',raw)[1].encode()).hexdigest()
    if b.get("qr_image"): f['required_assets']=[b['qr_image']]
    for k,label in office.CONTACT_LABELS.items():
        if k in b:f['only_text'].append(label)
    office.add_facts(f,b)
    return f

def frozen(b,source):
    f=source_facts(b)
    if not source:return f
    if source.get("aspect",b["aspect"])!=b["aspect"]:raise ValueError("ASPECT_CONFLICT")
    if source.get('required_qr',f.get('required_qr'))!=f.get('required_qr'):raise ValueError('QR_MISMATCH')
    if source.get('allow_long'):raise ValueError("FIXED_ASPECT_ONLY")
    if set(source.get('required_assets',[]))-set(f.get('required_assets',[])):raise ValueError('UNSUPPORTED_REQUIRED_MEDIA')
    if source.get('only_text'):f["only_text"]=source["only_text"]
    for text in source.get("required_text",[]):
        if text not in f['required_text']:f['required_text'].append(text)
    remaining=[list(map(compact,group["keep"])) for group in f["required_groups"]]
    for g in source.get('required_groups',[]):
        fields=list(map(compact,g['keep']))
        if fields not in remaining:raise ValueError("ROW_SOURCE_CONFLICT")
        remaining.remove(fields)
    for name,link in source.get('asset_labels',{}).items():
        bound=f.setdefault('asset_labels',{}).setdefault(name,link)
        if (compact(bound['label']),bound['kind'])!=(compact(link['label']),link['kind']):
            raise ValueError('ASSET_SOURCE_CONFLICT')
    return validate({**source,**f})

def materials(folder,b):
    d=pick(b)
    if b.get('cover_image'):
        art=folder/office.filename(b['cover_image'])
    elif b['mode']=='ready':
        art=hero_file(d).resolve(strict=True)
        if not art.is_relative_to(ROOT/'assets'):raise ValueError("BAD_ART")
    else:
        name=b.get('hero','')
        if not valid_hero(folder,name): raise ValueError("NEED_REVIEWED_WAN_HERO")
        art=folder/name
        record=read_json(folder/(name+'.wan.json'))
        if record.get('edition')!=d.get('edition') or record.get("template")!=d["id"] or record.get('palette')!=b.get('palette','original'):
            raise ValueError("ART_TEMPLATE_MISMATCH")
    qr=""
    if b.get("qr"):qr=generate_qr_svg(b["qr"])
    if b.get("qr_image"):
        name=b["qr_image"]
        if not re.fullmatch(r"[\w-]{1,64}\.(?:png|jpg|jpeg|webp)",name,re.I):raise ValueError("LOCAL_QR_ONLY")
        with checked_raster(folder/name,root=folder) as im:
            if im.width*im.height>16000000 or getattr(im,"is_animated",False):raise ValueError('BAD_QR_IMAGE')
            im.load()
        qr='<img src="'+escape(name)+'">'
    return d,art,qr

def stage(folder,spec,*,source=None,base=None,browser=None,scale=2):
    from render_and_inspect import render_poster,stage_revision,file_digest
    b=normalize(spec)
    d,art,qr=materials(folder,b)
    facts=frozen(b,source)
    assets=office.fingerprints(folder,b)
    prior=read_json(folder/"delivery.json") if (folder/"delivery.json").exists() else {}
    if base is None:base=prior.get('revision',0)
    if base!=prior.get("revision",0):raise ValueError("STALE_REVISION")
    revision=base+1
    while any((folder/f).exists() for f in (f"draft_v{revision}.html",f"candidate_{revision}.png",
                    f"candidate_{revision}_share.jpg",f"candidate_v{revision}.json")):revision+=1
    html=folder/f"draft_v{revision}.html"
    png=folder/f"candidate_{revision}.png"
    design=compose(b,d,art.as_uri(),qr)
    with html.open('x',encoding='utf-8') as stream:stream.write(design)
    r=render_poster(html,png,scale=scale,export_jpg=scale==2,aspect=b['aspect'],facts=facts,asset_root=folder,browser=browser)
    r['exportTitle']=b['title']
    r['layout']=dict(brief=b,mode=b['mode'],template=d['id'],art=b.get('cover_image',d['art']) if b['mode']=='ready' else b['hero'],
                     attachments=assets,
                     image_sha256=file_digest(art),source=source or {},facts=facts)
    if d.get('inset'):
        r['layout']['inset_sha256']=file_digest(hero_file({'art':d['inset']}))
    if assets and office.fingerprints(folder,b)!=assets:raise ValueError('ATTACHMENT_CHANGED')
    if r.get('pass') and scale==2:
        r["record"]=stage_revision(folder,html,png,r,revision,base,prior)
    r["preview"]=png.name if r.get('pass') else None
    return r

def patch(folder,delta,base,source=None,browser=None):
    state=read_json(folder/'poster_state.json')
    if state['revision']!=base:raise ValueError('STALE_REVISION')
    b=deepcopy(state['layout']['brief'])
    if not isinstance(delta,dict) or not delta:raise ValueError('BAD_PATCH')
    for k,v in delta.items():
        item_match=re.fullmatch(r'(speakers|prizes|jobs)\.(\d+)(?:\.([a-z]+))?',k)
        if item_match:
            group,i,field=item_match.groups()
            records=b[group]
            if field is None:records[int(i)]=v
            elif v is None:records[int(i)].pop(field,None)
            else:records[int(i)][field]=v
            continue
        m=re.fullmatch(r'(rows|details)\.(\d+)(?:\.(\d+))?',k)
        if m:
            item=b[m[1]]
            if m[3] is not None:
                if m[1]!='rows': raise ValueError('BAD_PATCH')
                item[int(m[2])][int(m[3])]=v
            else:item[int(m[2])]=v
        elif k in FIELDS-{'mode','template','palette','hero','edition'}:
            if v is None:b.pop(k,None)
            else:b[k]=v
        else:raise ValueError('LOCKED_DESIGN')
    updated=normalize(b)
    assets=office.fingerprints(folder,updated)
    for name,digest in state['layout'].get('attachments',{}).items():
        if name in assets and assets[name]!=digest:raise ValueError('ATTACHMENT_CHANGED')
    if state['layout']['source'] and source is None:raise ValueError("REFRESH_SOURCE_FACTS")
    return stage(folder,b,source=source,base=base,browser=browser)

def publish(folder,record):
    from render_and_inspect import promote,file_digest
    if not re.fullmatch(r"candidate_v[1-9][0-9]*\.json",record):raise ValueError('INVALID_RECORD')
    state=read_json(folder/record)
    layout=state['layout']
    b=normalize(layout['brief'])
    d,art,qr=materials(folder,b)
    if office.fingerprints(folder,b)!=layout.get('attachments',{}):raise ValueError('ATTACHMENT_CHANGED')
    if d.get('inset') and layout.get('inset_sha256')!=file_digest(hero_file({'art':d['inset']})):
        raise ValueError('INSET_CHANGED')
    if file_digest(art)!=layout["image_sha256"]:raise ValueError("HERO_CHANGED")
    if state['files'][0]!=f"draft_v{state['revision']}.html" or checked_bytes(folder/state["files"][0],4000000).decode()!=compose(b,d,art.as_uri(),qr):
        raise ValueError('DRAFT_CHANGED')
    return promote(folder/record)

def main():
    cli=argparse.ArgumentParser(description="成品模板与万相换图")
    cmd=cli.add_subparsers(dest="action",required=True)
    c=cmd.add_parser("catalog")
    c.add_argument("--query")
    c.add_argument("--series")
    for name in ('render','patch','publish','fallback','pages'):
        p=cmd.add_parser(name)
        p.add_argument('session',type=Path)
        if name=="pages":p.add_argument("--limit",type=int)
        if name=='publish':p.add_argument("record")
        if name=='patch':p.add_argument("--base",type=int,required=True)
    args=cli.parse_args()
    if args.action=='catalog':
        return catalog(args.query,args.series)
    folder=args.session.resolve(strict=True)
    if args.action=="pages":
        from office_pages import stage_pages
        return stage_pages(folder,args.limit)
    if args.action=="publish":return publish(folder,args.record)
    source=read_json(folder/'facts.json') if (folder/'facts.json').exists() else None
    if args.action=='patch':
        r=patch(folder,read_json(folder/'patch.json'),args.base,source)
    else:
        b=read_json(folder/'brief.json')
        if args.action=='fallback':
            if b.get("mode")!="dynamic":raise ValueError("DYNAMIC_ONLY")
            b["mode"]="ready"
            b.pop("hero",None);b.pop("palette",None)
        r=stage(folder,b,source=source)
        if args.action=='fallback':r['fallback']="使用模板预置图"
    return {k:r[k] for k in ('pass','preview','record','reason','failedStage','exception','facts','issues','readability','designWarnings','pngWidth','pngHeight','fallback') if k in r}

if __name__=="__main__":
    try:
        result=main()
        print(json.dumps(result,ensure_ascii=False))
        if isinstance(result,dict) and result.get("pass") is False:sys.exit(2)
    except (TypeError,ValueError,KeyError,IndexError,OSError,AttributeError,DecompressionBombError) as err:
        print(json.dumps({"pass":False,"reason":str(err) if re.fullmatch("[A-Z_]+",str(err)) else "INVALID_INPUT_OR_FILE"}))
        sys.exit(2)
