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
import art_library
from make_qrcode import generate_qr_svg
from wan_asset import read_json,valid_hero,GENERATED,checked_bytes

TEXT=("title","tag","number","date","place","qr_label","department","contact","phone")
FIELDS=set(TEXT)|set(office.FIELDS)|{"edition","art_id","cover_image","template","mode","aspect","hero","palette","details","rows","qr","qr_image","brand"}
CAP={"department":48,"contact":24,"phone":32,"title":20,"tag":22,"number":10,"date":40,"place":44,"qr_label":16}

def clean(value,limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or re.search(r'[\x00-\x1f<>]',value):
        raise ValueError("BAD_TEXT_OR_CAPACITY")
    return value.strip()

def normalize(spec,*,paginating=False):
    b=deepcopy(spec)
    if not isinstance(b,dict) or set(b)-FIELDS or "title" not in b: raise ValueError("INVALID_FIELDS")
    for k in TEXT:
        if k!='title' and b.get(k) in ('',None):
            b.pop(k,None)
        elif k in b:
            b[k]=clean(b[k],CAP[k])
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
    if b['template']=='day' and len(b['rows'])==1 and b.get('date'):
        date=compact(b['date'])
        if re.fullmatch(r'(?:[0-9]{4}年)?[0-9]{1,2}月[0-9]{1,2}日',date) and compact(b['rows'][0][0]).startswith(date):
            raise ValueError('DUPLICATE_GAME_DATE')
    if b.get('tag') and compact(b['tag']) in compact(b['title']):b.pop('tag')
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
    if 'art_id' in b:
        if b['mode']!='ready' or b.get('cover_image'):raise ValueError('ART_SOURCE_CONFLICT')
        if not isinstance(b['art_id'],str) or not b['art_id']:raise ValueError('INVALID_ART_ID')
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

def group_matches(fields, row, prize):
    # Accept label-first prize notes, or an extra field separated by a visible
    # divider. Never compare a bag of words across rows, or merge numeric tokens.
    if fields==row or (prize and len(row)==2 and fields==row[::-1]):
        return True
    if len(fields)!=len(row)+1:
        return False
    for i,cell in enumerate(row):
        if fields[:i]!=row[:i] or fields[i+2:]!=row[i+1:]:continue
        if any(cell==fields[i]+sep+fields[i+1] for sep in ('·','｜','|','、')):
            return True
        if re.fullmatch(r'.+日',fields[i]) and re.fullmatch(r'\d{1,2}:\d{2}',fields[i+1]) and cell==fields[i]+fields[i+1]:
            return True
    return False

def frozen(b,source):
    f=source_facts(b)
    if source is None:return f
    validate(deepcopy(source))
    if source.get("aspect",b["aspect"])!=b["aspect"]:raise ValueError("ASPECT_CONFLICT")
    if source.get('required_qr',f.get('required_qr'))!=f.get('required_qr'):raise ValueError('QR_MISMATCH')
    if source.get('allow_long'):raise ValueError("FIXED_ASPECT_ONLY")
    if set(source.get('required_assets',[]))-set(f.get('required_assets',[])):raise ValueError('UNSUPPORTED_REQUIRED_MEDIA')
    if source.get('only_text'):f["only_text"]=source["only_text"]
    for text in source.get("required_text",[]):
        if text not in f['required_text']:f['required_text'].append(text)
    remaining=[(list(map(compact,g["keep"])), 'prizes' in b and g['id'].startswith('item'))
               for g in f["required_groups"]]
    for g in source.get('required_groups',[]):
        fields=list(map(compact,g['keep']))
        for i,(row,prize) in enumerate(remaining):
            if group_matches(fields,row,prize):
                remaining.pop(i)
                break
        else:
            raise ValueError("ROW_SOURCE_CONFLICT")
    for name,link in source.get('asset_labels',{}).items():
        bound=f.setdefault('asset_labels',{}).setdefault(name,link)
        if (compact(bound['label']),bound['kind'])!=(compact(link['label']),link['kind']):
            raise ValueError('ASSET_SOURCE_CONFLICT')
    return validate({**source,**f})

def materials(folder,b):
    office.check_request(folder,b)
    d=art_library.bind(b,office.lecture_design(folder,b,pick(b)))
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
    if not (folder/'delivery.json').exists():
        b=art_library.first_art(b)
    d,art,qr=materials(folder,b)
    facts=frozen(b,source)
    assets=office.fingerprints(folder,b)
    prior=read_json(folder/"delivery.json") if (folder/"delivery.json").exists() else {}
    if base is None:base=prior.get('revision',0)
    if base!=prior.get("revision",0):raise ValueError("STALE_REVISION")
    history=[]
    if prior:
        old=read_json(folder/'poster_state.json')
        if old['revision']!=base or old['task']!=prior['task']:raise ValueError('STALE_REVISION')
        history=old.get('layout',{}).get('art_history',[])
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
    if b['mode']=='ready' and not b.get('cover_image'):
        r['art_id']=art_library.key_of(d['art'])
        history=[*history,r['art_id']]
    r['layout']['art_history']=list(dict.fromkeys(history))
    if d.get('inset'):
        r['layout']['inset_sha256']=file_digest(hero_file({'art':d['inset']}))
    if assets and office.fingerprints(folder,b)!=assets:raise ValueError('ATTACHMENT_CHANGED')
    if r.get('pass') and scale==2:
        r["record"]=stage_revision(folder,html,png,r,revision,base,prior)
    r["preview"]=png.name if r.get('pass') else None
    return r

def patch(folder,delta,base,source=None,browser=None):
    if not (folder/'poster_state.json').is_file():raise ValueError('NO_PUBLISHED_REVISION')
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
        elif k in FIELDS-{'mode','template','palette','hero','edition','art_id'}:
            if v is None:b.pop(k,None)
            else:b[k]=v
        else:raise ValueError('LOCKED_DESIGN')
    if b.get('cover_image'):b.pop('art_id',None)
    updated=normalize(b)
    assets=office.fingerprints(folder,updated)
    for name,digest in state['layout'].get('attachments',{}).items():
        if name in assets and assets[name]!=digest:raise ValueError('ATTACHMENT_CHANGED')
    prior_source=state['layout']['source']
    if prior_source and source is None:raise ValueError("REFRESH_SOURCE_FACTS")
    if prior_source and source==prior_source:
        # An unchanged independent checklist must not still require an edited date or place.
        required=[compact(t) for t in source.get('required_text',[])]
        for key in ('date','place'):
            old=compact(state['layout']['brief'].get(key,''))
            new=compact(updated.get(key,''))
            if any(t and t in old and t not in new for t in required):
                raise ValueError('REFRESH_SOURCE_FACTS')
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
    for name in ('render','patch','publish','fallback','pages','options','swap'):
        p=cmd.add_parser(name)
        p.add_argument('session',type=Path)
        if name=="pages":p.add_argument("--limit",type=int)
        if name=='publish':p.add_argument("record")
        if name in ('patch','options','swap'):
            p.add_argument('--base',type=int,required=name!='options')
        if name in ('options','swap'):
            p.add_argument('--skip',action='append',default=[])
            selection=p.add_mutually_exclusive_group()
            selection.add_argument('--query',default='')
            if name=='options':p.add_argument('--preview',action='store_true')
            else:
                selection.add_argument('--id',dest='chosen')
                selection.add_argument('--original',action='store_true')
    args=cli.parse_args()
    if args.action=='catalog':
        return catalog(args.query,args.series)
    folder=args.session.resolve(strict=True)
    if args.action=="pages":
        from office_pages import stage_pages
        return stage_pages(folder,args.limit)
    if args.action=="publish":
        receipt=publish(folder,args.record)
        # Expand against the caller's session path, never persist a machine path.
        paths=[(args.session/item['path']).as_posix() for item in receipt['exports']]
        return dict(receipt,delivery_paths=paths)
    if args.action=='options':
        result=art_library.options(folder,args.base,args.query,args.skip,args.preview)
        if 'sheet' in result:
            result['sheet_path']=(args.session/result['sheet']).as_posix()
            result['notice']='只提供 sheet_path 这一个对照图链接，编号对应 choices 顺序。没有单张文件，不要编造路径，不要发布。'
        return result
    if args.action=='swap':
        return summary(art_library.swap(folder,args.base,args.query,args.chosen,args.original,args.skip))
    source=read_json(folder/'facts.json') if (folder/'facts.json').exists() else None
    if args.action=='patch':
        if not (folder/'poster_state.json').is_file():raise ValueError('NO_PUBLISHED_REVISION')
        r=patch(folder,read_json(folder/'patch.json'),args.base,source)
    else:
        if (args.action=='render' and not (folder/'delivery.json').exists() and
                (folder/'patch.json').is_file() and (folder/'brief.json').is_file() and
                (folder/'patch.json').stat().st_mtime_ns>(folder/'brief.json').stat().st_mtime_ns):
            raise ValueError('NO_PUBLISHED_REVISION')
        b=read_json(folder/'brief.json')
        if args.action=='fallback':
            if b.get("mode")!="dynamic":raise ValueError("DYNAMIC_ONLY")
            b["mode"]="ready"
            b.pop("hero",None);b.pop("palette",None)
        r=stage(folder,b,source=source)
        if args.action=='fallback':r['fallback']="使用模板预置图"
    return summary(r)

def summary(r):
    return {k:r[k] for k in ('pass','art_id','preview','record','reason','failedStage','exception','facts','issues','readability','designWarnings','pngWidth','pngHeight','fallback') if k in r}

HINTS={
    'DUPLICATE_GAME_DATE':'单场日期在日程和页脚重复。无独立议程时，时间并入 date，场馆填 place。需要保留日程时仅删重复日期。同步核对 facts.json。',
    'ATTACHMENT_ONLY':'此版的图片区已用于讲师或奖品，没有可替换的底图。若需换附件，请确认替换对象。',
    'PROTECTED_COVER':'当前主图为上传图或生成图。请确认是否要移除上传图或重做主图，不能自动替换。',
    'NO_ART_MATCH':'没有命中这个题材，原稿未动。可用 options 展示备选并让用户选，或请用户提供图片。',
    'ART_EXHAUSTED':'没有更多符合条件的未用图。可放宽筛选、用 --original 或选用之前的 ID。',
    'INVALID_ART_ID':'请从本版 options 返回的 choices 中取 id，还原初稿用 swap --original。',
    'ART_SOURCE_CONFLICT':'内置选图只用于 ready，不能同时传 cover_image 或动态主图。',
    'CONFIRM_SPEAKER_PHOTOS':'先询问用户每张照片对应谁。不可按顺序推断或擅改文件名。每人一句明确确认，由宿主保存原话后再试。',
    'UNCONFIRMED_TAG':'用户原话中未找到 tag。不要补标签，检查 brief.json 与 facts.json，保留原有活动名与所有业务信息。',
    'NO_PUBLISHED_REVISION':'尚无发布回执。修改 brief.json 和 facts.json 后重新 render，不能 patch 候选。',
    'REFRESH_SOURCE_FACTS':'先把 facts.json 中旧时间或地点等改为本轮原话，保留未改的必保项，再用相同 --base 重试 patch。',
    'ROW_SOURCE_CONFLICT':'对照原话检查 facts.json。每个 keep 对应 rows 中同一整行，字段同列同序。清单随姓名/奖品名/岗位名分组，见 fields.md。不能漏项或串行。',
    'INVALID_FIELDS':'brief 须有 title。不要放 facts 字段。可选键见 fields.md 和 office.md，删除未定义的键。',
    'BAD_TEXT_OR_CAPACITY':'文案一律非空字符串。检查 title 最长20字，number 最长10字，空字段省略，rows 每列最长45字。',
    'BAD_ITEM_FIELDS':'对照 office.md 的示例。speakers 用 name/role/topic/image，prizes 用 name/label/image，jobs 用 title/count/place/note。',
    'ROW_NEEDS_TWO_OR_THREE_FIELDS':'每个 rows 行用两到三个非空字符串，日期和时间可写在同一列。同步事实表。',
    'PAGE_TEXT_CONFLICT':'核对 facts.json 中 unmatched 指向的 required_text 下标，从 0 起。部门、内部招聘、联系人姓名分别单列，不能拼成长标题或加字段标签。对照原文保留每项，有漏项就补 brief，再用 pages。',
    'NEED_PER_PAGE_FACTS':'有额外核对要求，须按页保留事实表，分别 render。',
    'SPLIT_PAGES':'核对清单总数并按 office.md 分页，限定一张时先征询用户。禁止截断。',
    'INVALID_INPUT_OR_FILE':'确认 brief.json 已写入、JSON 合法、图片文件名与目录一致，字段契约见 fields.md。',
    'UNSUPPORTED_REQUIRED_MEDIA':'required_assets 只放本次实际使用的附件文件名，不填预览图或内置主图。'
}

def error_report(err):
    code=str(err) if re.fullmatch("[A-Z_]+",str(err)) else "INVALID_INPUT_OR_FILE"
    result={"pass":False,"reason":code}
    if code in HINTS:result['hint']=HINTS[code]
    if code=='PAGE_TEXT_CONFLICT':result['unmatched']=getattr(err,'unmatched',[])
    return result

if __name__=="__main__":
    try:
        result=main()
        print(json.dumps(result,ensure_ascii=False))
        if isinstance(result,dict) and result.get("pass") is False:sys.exit(2)
    except (TypeError,ValueError,KeyError,IndexError,OSError,AttributeError,DecompressionBombError) as err:
        print(json.dumps(error_report(err),ensure_ascii=False))
        sys.exit(2)
