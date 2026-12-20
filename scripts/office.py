"""Bind files to the supplied copy and retain item order across revisions."""
import hashlib
import re

from color_extractor import checked_raster
from wan_asset import GENERATED, checked_bytes, inspect, read_json, MODEL

FIELDS = {
    'speakers': {'name': 22, 'role': 36, 'topic': 46},
    'prizes': {'name': 26, 'label': 18},
    'jobs': {'title': 40, 'count': 12, 'place': 26, 'note': 64},
}
ROUTES = {'faculty': 'speakers', 'rewards': 'prizes', 'internal': 'jobs', 'social': 'jobs', 'gradjobs': 'jobs'}
LIMITS = {'speakers': 3, 'prizes': 6, 'jobs': 8}
UPLOAD = re.compile(r'[\w-][\w ()（）-]{0,80}\.(png|jpe?g|webp)', re.I)

CONTACT_LABELS = {'contact':'联系人','phone':'手机号'}

def validate_contacts(b):
    """Preserve the original display form, including spacing, country codes and masks."""
    if not {'department','contact','phone'}.intersection(b):return
    if ROUTES.get(b['template'])!='jobs':raise ValueError('HIRING_FIELDS_ONLY')
    if b.get('department') and b.get('tag')==b['department']:b.pop('tag')
    if 'phone' in b:
        value=b['phone']
        digits=re.sub(r'[ +()（）.-]', '', value)
        if (not re.fullmatch(r'\+?[0-9０-９*＊xX()（） .-]+',value)
                or not 7<=len(digits)<=15 or not any(c.isdigit() for c in digits)):
            raise ValueError('INVALID_PHONE')
    for field,label in CONTACT_LABELS.items():
        if field in b and any(re.sub(r'\s+', '', v).startswith(label) for v in b['details']):
            raise ValueError('DUPLICATE_CONTACT_FIELD')

def filename(value):
    if not isinstance(value, str) or not UPLOAD.fullmatch(value):
        raise ValueError('LOCAL_IMAGE_ONLY')
    if value.lower().startswith(('candidate_', 'poster_', 'ai_hero_')) or value.lower() in ('poster.png','poster.jpg'):
        raise ValueError('RENAME_UPLOAD')
    return value

def bind_job_notes(jobs,details,clean):
    """Fold only unambiguous 'known title: note' lines into their own job."""
    rest=[]
    for line in details:
        parsed=re.fullmatch(r'([^：:]+)[：:]\s*(.+)',line)
        matches=[j for j in jobs if parsed and j['title']==parsed[1].strip()]
        if not matches:
            rest.append(line)
            continue
        if len(matches)!=1:raise ValueError('AMBIGUOUS_JOB_NOTE')
        note=clean(parsed[2],FIELDS['jobs']['note'])
        if matches[0].get('note',note)!=note:raise ValueError('CONFLICTING_JOB_NOTE')
        matches[0]['note']=note
    return rest


def normalize_lists(b, clean, *, paginating=False):
    if 'cover_image' in b:
        if b['mode']!='ready':raise ValueError('AMBIGUOUS_COVER')
        filename(b['cover_image'])
    kind=ROUTES.get(b['template'])
    if set(b).intersection(FIELDS) - {kind}:raise ValueError('TEMPLATE_ITEM_CONFLICT')
    if not kind:return
    records=b.get(kind)
    if not isinstance(records,list) or not records:raise ValueError('ITEMS_REQUIRED')
    if len(records)>100:raise ValueError('OVER_CAPACITY')
    if len(records)>LIMITS[kind] and not paginating:raise ValueError('SPLIT_PAGES')
    fields=FIELDS[kind]
    for i,row in enumerate(records):
        if kind=='jobs' and isinstance(row,str):
            records[i]=row={'title':row}
        extras={'speakers':{'image'},'prizes':{'image','generate','generated'},'jobs':set()}[kind]
        if not isinstance(row,dict) or next(iter(fields)) not in row or set(row)-fields.keys()-extras:
            raise ValueError('BAD_ITEM_FIELDS')
        for field,limit in fields.items():
            if field in row:row[field]=clean(row[field],limit)
        if 'image' in row:filename(row['image'])
        if 'generate' in row:
            if 'image' in row:raise ValueError('AMBIGUOUS_PRIZE')
            from prize_art import public_subject
            row['generate']=public_subject(row['generate'])
        if 'generated' in row and ('generate' not in row or not isinstance(row['generated'],str)
                or not GENERATED.fullmatch(row['generated'])):raise ValueError('INVALID_PRIZE_RECORD')
    if kind=='prizes':
        if any('generate' in r and 'generated' not in r for r in records) and not paginating:
            raise ValueError('PENDING_PRIZE_IMAGES')
    if kind=='jobs':
        b['details']=bind_job_notes(records,b['details'],clean)
    if kind=='jobs' and not paginating and len(records)>page_limit(b):
        raise ValueError('SPLIT_PAGES')

def page_limit(b):
    kind=ROUTES[b['template']]
    if kind!='jobs':return LIMITS[kind]
    detailed=any(r.get('note') or len(r['title'])>12 or len(r.get('place',''))>6 for r in b[kind])
    compact=b['aspect'] in ('1:1','2.35:1')
    if not detailed:return 6 if compact else 8
    if compact and any(len(r.get('note',''))>12 or len(r['title'])>12 for r in b[kind]):return 3
    return 4

def groups(b):
    kind=ROUTES.get(b['template'])
    if kind:
        for i,row in enumerate(b[kind],1):
            vals=[row[k] for k in FIELDS[kind] if k in row]
            yield 'item'+str(i), vals, row.get('image') or row.get('generated')

def add_facts(f,b):
    names=list(f.get('required_assets',[]))
    if b.get('cover_image'):names.append(b['cover_image'])
    links={}
    for key,vals,name in groups(b):
        f['required_groups'].append(dict(id=key,keep=vals,exact=True))
        f['only_text'].extend(vals)
        if name:
            names.append(name)
            links[name]=dict(id=key,label=vals[0],kind='item')
    if len(names)!=len(set(names)):raise ValueError('REPEATED_ATTACHMENT')
    if names:f['required_assets']=names
    if links:f['asset_labels']=links

def fingerprints(folder,b):
    for row in b.get('prizes',[]):
        if 'generated' in row:
            name=row['generated']
            record=read_json(folder/(name+'.prize.json'))
            if record.get('name')!=name or record.get('model')!=MODEL or (
                    record.get('prize'),record.get('subject'))!=(row['name'],row['generate']):
                raise ValueError('PRIZE_MISMATCH')
            inspect(folder,record)
    hashes={}
    names=[b.get('cover_image'), b.get('qr_image')]+[name for key,vals,name in groups(b)]
    for name in filter(None,names):
        if not UPLOAD.fullmatch(name):raise ValueError('LOCAL_IMAGE_ONLY')
        file=folder/name
        hashes[name]=hashlib.sha256(checked_bytes(file,32*1024*1024)).hexdigest()
        with checked_raster(file,root=folder) as im:
            if im.width*im.height>16777216 or getattr(im,'is_animated',False):raise ValueError('BAD_ATTACHMENT')
            im.load()
            if 'A' in im.getbands() and im.getchannel('A').getbbox() is None:raise ValueError('EMPTY_ATTACHMENT')
    return hashes
