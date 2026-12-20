"""Plan one separate object photograph per requested prize. No network calls here."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import sys
from wan_asset import MODEL,inspect,read_json
from PIL.Image import DecompressionBombError

def public_subject(value):
    if not isinstance(value,str) or not 1<=len(value.strip())<=88 or re.search(
            r'[<>@\\/\r\n:：]|\d{7,}|\bsk-|https?|二维码|联系人|手机号|邮箱|内部|部门|讲师',value,re.I):
        raise ValueError('ONLY_PUBLIC_SUBJECT')
    return value.strip()

def plan_prizes(folder):
    from studio import normalize
    from office import fingerprints
    spec=normalize(read_json(folder/'brief.json'),paginating=True)
    if not spec.get('prizes'):raise ValueError('PRIZES_REQUIRED')
    fingerprints(folder,spec)
    todo=[]
    for i,item in enumerate(spec['prizes'],1):
        if 'generate' not in item or 'generated' in item:continue
        subject=public_subject(item['generate'])
        prompt=subject+'，单件物品的商品静物摄影，白色无缝背景，柔和自然侧光，物体完整居中，边缘预留一成空白，无人物、文字、商标、标识和水印'
        token=hashlib.sha256(json.dumps([i,item,prompt],sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:16]
        stem='prize_'+str(i)+'_'+token
        status='review' if (folder/(stem+'_result.json')).exists() else (
            'attempted' if (folder/(stem+'_attempt.json')).exists() else 'pending')
        todo.append(dict(index=i,job=stem,status=status,tool='text2img-drawer',arguments=dict(
            prompt=prompt,n=1,prompt_extend=False,watermark=False,negative_prompt='文字，标识，二维码，拼图',size='1280*1280')))
    return todo

def get_job(folder,index):
    for job in plan_prizes(folder):
        if job['index']==index:return job
    raise ValueError('NO_PENDING_PRIZE')

def bind(folder,index):
    spec=read_json(folder/'brief.json')
    job=get_job(folder,index)
    receipt=read_json(folder/(job['job']+'_result.json'))
    if not (receipt.get('model')==MODEL and receipt.get('ok') is True and receipt.get('dry_run') is False and
            receipt.get('image_count')==1 and isinstance(receipt.get('images'),list) and
            len(receipt['images'])==1 and isinstance(receipt['images'][0],dict)):
        raise ValueError('REQUIRE_SINGLE_RESULT')
    item=inspect(folder,receipt['images'][0])
    name=item['name']
    if receipt.get('hero')!=name or (item['width'],item['height'])!=(1280,1280):
        raise ValueError('BAD_PRIZE_RESULT')
    if name==spec.get('hero') or (folder/(name+'.wan.json')).exists() or any(
        r.get('generated')==name for r in spec['prizes']):raise ValueError('REUSED_IMAGE')
    for other in spec['prizes']:
        if other.get('generated') and read_json(folder/(other['generated']+'.prize.json'))['sha256']==item['sha256']:
            raise ValueError('DUPLICATE_PRIZE_PHOTO')
    row=spec['prizes'][index-1]
    record=dict(item,model=MODEL,prize=row['name'].strip(),subject=public_subject(row['generate']),job=job['job'])
    target=folder/(name+'.prize.json')
    if target.exists():
        if read_json(target)!=record:raise ValueError('RECORD_CONFLICT')
    else:
        with target.open('x',encoding='utf-8') as out:json.dump(record,out,ensure_ascii=False)
    if spec!=read_json(folder/'brief.json'):raise ValueError('STALE_BRIEF')
    row['generated']=name
    temp=folder/('prize-'+secrets.token_hex(8)+'.tmp')
    with temp.open('x',encoding='utf-8') as out:json.dump(spec,out,ensure_ascii=False,indent=2)
    temp.replace(folder/'brief.json')
    return dict(ok=True,index=index,generated=name)

def main():
    cli=argparse.ArgumentParser()
    sub=cli.add_subparsers(dest='action',required=True)
    for action in ['plan','register']:
        p=sub.add_parser(action)
        p.add_argument('session',type=Path)
        if action=='register':p.add_argument('--index',type=int,required=True)
    args=cli.parse_args()
    folder=args.session.resolve(strict=True)
    if args.action=='register':return bind(folder,args.index)
    jobs=plan_prizes(folder)
    return dict(pending=sum(j['status']=='pending' for j in jobs),jobs=jobs)

if __name__=='__main__':
    try:print(json.dumps(main(),ensure_ascii=False))
    except (KeyError,ValueError,TypeError,OSError,IndexError,DecompressionBombError) as exc:
        print(json.dumps(dict(ok=False,code=str(exc) if re.fullmatch('[A-Z_]+',str(exc)) else 'INVALID_PRIZE_INPUT')))
        sys.exit(2)
