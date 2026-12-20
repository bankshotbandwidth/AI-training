"""Make balanced, independent, reviewable candidates without dropping list entries."""
from copy import deepcopy
import json
from math import ceil
from pathlib import Path
import tempfile

from office import ROUTES, page_limit, fingerprints
from wan_asset import checked_bytes, read_json

def partition(b,limit=None):
    kind=ROUTES[b['template']]
    rows=b[kind]
    cap=page_limit(b)
    if limit is not None:
        if not 1<=limit<=cap:raise ValueError('INVALID_PAGE_LIMIT')
        cap=limit
    count=ceil(len(rows)/cap)
    size,extra=divmod(len(rows),count)
    start=0
    for i in range(count):
        end=start+size+int(i<extra)
        yield start+1,end,dict(b,**{kind:deepcopy(rows[start:end])})
        start=end

def stage_pages(folder,limit=None,browser=None):
    from studio import normalize, stage, source_facts, materials
    from render_and_inspect import browser_batch
    spec=normalize(read_json(folder/'brief.json'),paginating=True)
    if spec['template'] not in ROUTES:raise ValueError('LISTS_ONLY')
    if (folder/'facts.json').exists():raise ValueError('NEED_PER_PAGE_FACTS')
    materials(folder,spec)
    source_facts(spec)
    originals=fingerprints(folder,spec)
    plans=list(partition(spec,limit))
    for _,_,brief in plans:normalize(brief)
    root=Path(tempfile.mkdtemp(prefix='pages-',dir=folder))
    pages=[]
    def render(current):
        for i,(start,end,b) in enumerate(plans,1):
            target=root/('page-%02d'%i)
            target.mkdir()
            files=set(source_facts(b).get('required_assets',[]))
            if b.get('hero'):files.update([b['hero'],b['hero']+'.wan.json'])
            for row in b.get('prizes',[]):
                if row.get('generated'):files.add(row['generated']+'.prize.json')
            for filename in files:
                with (target/filename).open('xb') as stream:
                    stream.write(checked_bytes(folder/filename,32*1024*1024))
            if any(originals.get(k)!=v for k,v in fingerprints(target,b).items()):
                raise ValueError('ATTACHMENT_CHANGED')
            (target/'brief.json').write_text(json.dumps(b,ensure_ascii=False,indent=2),encoding='utf-8')
            result=stage(target,b,browser=current)
            page={k:result[k] for k in ('pass','preview','record','reason','issues','designWarnings','facts') if k in result}
            pages.append(dict(page,first=start,last=end,session=str(target.relative_to(folder))))
    if browser:render(browser)
    else:
        with browser_batch() as current:render(current)
    out={'pass':all(p['pass'] for p in pages),'total':len(spec[ROUTES[spec['template']]]),'pages':pages}
    (root/'pages.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    return out
