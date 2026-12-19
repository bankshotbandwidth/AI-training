"""Summarize verified local paired inspections, separating complete pairs from failures."""
from pathlib import Path
import statistics, math, json, sys
from collections import Counter
from PIL.ImageColor import getrgb

def read(p):
 return json.loads(p.read_text(encoding='utf8'))
def p50(xs):
 return round(statistics.median(xs),2) if xs else None
def p90(xs):
 return round(sorted(xs)[math.ceil(.9*len(xs))-1],2) if xs else None
def ratio(n,d):
 return f'{n}/{d}'
def layout(x):
 a=x['largest']
 if not a:return '文字'
 if a.get('chart'):return '图表主导'
 if a['w']<.69 and a['h']>.33:return '侧栏人像或窄图'
 if a['w']<.55 and a['h']<.34:return '多图或小图'
 if a['w']>=.7 and a['h']>.69:return '全幅'
 if x['title_top'] is not None and x['title_top']>=a['y']+a['h']-.04:return '上图下题'
 if x['title_top'] is not None and x['title_top']<a['y']-.04:return '上题下图'
 return '图上题字'
def tint(x):
 r,g,b=getrgb(x)
 return r>g>b
def agg(rows):
 ok=[a for a in rows if a['status']=='DELIVERED']
 get=lambda name:[a[name] for a in ok if a.get(name)!=None]
 mean=lambda key:round(statistics.mean(a[key] for a in rows if a.get(key)!=None),2)
 hit=[x for x in rows if x['eligible']]
 used=[x for x in ok if x.get('tone_path')]
 uploads=[x for x in rows if x['uploads']]
 a=dict(n=len(rows),ok=len(ok),first=sum(1 for x in rows if x['first_pass']),all_p50=p50([x['active_ms']for x in rows]),
        all_p90=p90([x['active_ms']for x in rows]),p50=p50(get('active_ms')),p90=p90(get('active_ms')),first_p50=p50(get('first_candidate_ms')),
        first_all=p50([x['first_candidate_ms'] for x in rows if x.get('first_candidate_ms')]),
        failed=[x['case'] for x in rows if x['status']!='DELIVERED'],
        hits=ratio(sum(1 for x in hit if x.get('match')),len(hit)),
        upload=ratio(sum(x.get('uploads_ok',0) for x in uploads),sum(len(x['uploads']) for x in uploads)),
        uploaded=ratio(sum(x.get('uploads_ok',0) for x in uploads),sum(len(x['uploads']) for x in uploads if x['status']=='DELIVERED')),
        uploads_paired=ratio(sum(x.get('uploads_ok',0)==len(x['uploads']) and 'ASSET_LABEL_MISMATCH' not in x.get('issues',[]) for x in uploads),len(uploads)),
        hero_count=len({h for x in ok for h in x['heroes']}),hero_uses=sum(bool(x['heroes']) for x in ok),
        gap=p50(get('gap_pct')),gap90=p90(get('gap_pct')),trailing=p50(get('trailing')),
        footer=sum('ISOLATED_FOOTER' in x['warnings'] for x in ok),
        crop=sum('HERO_CROP' in x['warnings'] or 'PHOTO_CROP' in x['warnings'] for x in ok),
        orphan=sum('TITLE_ORPHAN' in x['warnings'] for x in ok),
        dup=sum('REPEATED_SHORT_COPY' in x['warnings'] for x in ok),
        risks=sum(bool(x.get('issues') or x.get('missing') or x.get('ratio_leak')) for x in ok),
        colors=dict(Counter(x['colors']['accent'] for x in ok)),families=dict(Counter(get('family'))),
        accent_match=ratio(sum(x['mode_match'] for x in used),len(used)),
        warm=ratio(sum(tint(x['colors']['accent']) for x in used if x['colors']['accent']),len(used)),
        moods=dict(Counter(get('mood'))),layout=dict(Counter(layout(x) for x in ok)),
        modes=dict(Counter(get('mode'))))
 for name in ('turns','renders','vision_attempts','prompt_tokens','completion_tokens','model_ms','prepare_ms','render_ms','previews'):
  a[name]=mean(name)
 a["total_tokens"]=round(statistics.mean(r["prompt_tokens"]+r["completion_tokens"] for r in rows),2)
 a["tokens_sum"]=sum(r["prompt_tokens"]+r["completion_tokens"] for r in rows)
 a["sum_input"]=sum(r["prompt_tokens"] for r in rows)
 a["sum_output"]=sum(r["completion_tokens"] for r in rows)
 a["accent_visible"]=ratio(sum(bool(x.get('accent_visible')) for x in used),len(used))
 a["qualified"]=a["ok"]-a["risks"]
 a["gap_over_20"]=sum(v>20 for v in get("gap_pct"))
 a["trailing_over_28"]=sum(v>.28 for v in get("trailing"))
 a["max_layout"]=max(a["layout"].values(),default=0)
 a["hero_uses_per_catalog"]=ratio(a["hero_count"],120)
 a["tokens_per_delivery"]=round(a["tokens_sum"]/len(ok),2) if ok else None
 return a

def groups(data,include_history=False):
 rows={}
 for name in ('A','B'):
  rows[name]={k[2:]:x for k,x in data.items() if k.startswith(name+'/') and (include_history or '/history/' not in k)}
 common=[k for k in sorted(rows['A'].keys()&rows['B'].keys()) if all(rows[v][k]['status']=='DELIVERED' for v in ('A','B'))]
 return {v:agg(list(r.values())) for v,r in rows.items() if r} | {v+'_common':agg([r[k] for k in common]) for v,r in rows.items() if common}

def summarize(root):
 data=read(root/'inspection.json')
 summary=groups(data, include_history=any(a[0]=='A' and a[2] in {'C01','C03','C08','C09','D04','D06','R31','R32','R33','R34'} for a in read(root/'inputs.json')['tasks']))
 for v in ('A','B'):
  h=[x for k,x in data.items() if k.startswith(v+'/history/')]
  if h:summary[v+'_history']=agg(h)
 (root/'visual-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
 for v,a in summary.items():print(v,*[str(k)+'='+str(a.get(k)) for k in ('n','ok','first','p50','p90','first_p50','hits','upload','accent_match','warm','gap','footer','risks')])
 return summary
if __name__=='__main__':
 for folder in sys.argv[1:]:summarize(Path(folder))
