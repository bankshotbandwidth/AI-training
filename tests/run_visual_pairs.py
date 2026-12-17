"""Serial, counterbalanced DeerFlow comparison. Only synthetic cases and pinned 1017."""
import argparse
import contextlib
import getpass
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT/'workspace/round8'
OLD = WORK/'base'
DATA = ROOT/'tests/eval_v2/visual_pairs.json'
FROZEN = ROOT/'tests/eval_v2/baseline_7c.json'
HISTORY = 'C01 C03 C08 C09 D04 D06 R31 R32 R33 R34'.split()


def read(p):
    return json.loads(p.read_text(encoding='utf-8'))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def validate():
    if digest(FROZEN) != '688b651ae7e17d3b7da339137c88a744dc7b2594fd596497f469e0f9fb65c96c':
        raise ValueError('Unknown baseline manifest')
    for name,expected in read(FROZEN).items():
        if not (OLD/name).is_file():
            raise ValueError("Missing local baseline. See docs/DEEPSEEK_1017_TESTING.md")
        if digest(OLD/name) != expected:
            raise ValueError('Baseline mismatch '+name)


def schedule(repeats, history):
    for r in range(1, repeats+1):
        for i in range(1,13):
            for version in ('AB' if (i+r)%2==0 else 'BA'):
                yield (version, r, 'V%02d'%i)
    if history:
        for i,k in enumerate(HISTORY):
            for version in ('BA' if i%2==0 else 'AB'):
                yield (version,1,k)


def worker(version):
    logging.disable(logging.CRITICAL)
    src = OLD if version=='A' else ROOT
    sys.path.insert(0,str(src/'tests'))
    import run_deerflow as graph
    h=graph.base
    h.ALIYUN_CONFIG=ROOT/'workspace/deepseek/aliyun.local.json'
    opts=h.options(['--aliyun','--auto-confirm','--case','C01','--max-turns','65','--thinking','disabled'])
    try:
        client=h.DeepSeek(opts)
        client.probe()
    except h.Stop as exc:
        print(str(exc),flush=True)
        return
    print('READY',flush=True)
    for line in sys.stdin:
        folder,k=json.loads(line)
        if k in HISTORY:
            case=next(c for c in h.cases()+h.skill_trials() if c['case_id'].startswith(k+'_'))
        else:
            category,prompt,*files=read(DATA)[int(k[1:])-1]
            case=dict(case_id=k,split='dev',turns=[prompt],fixtures=files)
        with contextlib.redirect_stdout(sys.stderr):
            session=graph.GraphSession(Path(folder)/case['case_id'],opts,case)
            status=session.execute(client)
        stats=session.stats
        if (stats.get('returned_model')!=h.ALIYUN_MODEL or stats.get('source')!='api' or
                stats.get('endpoint')!='aliyun' or stats.get('verified_turns')!=stats.get('turns')):
            status='UNVERIFIED_'+status
        print(json.dumps([status,stats.get('active_ms')]),flush=True)


def summarize(out):
    results={}
    for v in 'AB':
        rows=[read(p) for p in sorted(out.glob(v+'/*/*/telemetry.json'))]
        delivered=[a for a in rows if a.get('status')=='DELIVERED' and a.get('delivered')
                   and a.get('verified_turns')==a.get('turns') and a.get('source')=='api'
                   and a.get('returned_model')=='deepseek-v4.1-flash-1017']
        full=sorted(a['active_ms'] for a in delivered)
        results[v]=dict(requests=len(rows),delivered=len(full),first_pass=sum(bool(a.get('first_pass')) for a in rows))
        if full:
            results[v].update(median=statistics.median(full),p90=full[math.ceil(.90*len(full))-1],
                              first=statistics.median(a['first_candidate_ms'] for a in delivered),
                              renders=sum(a['renders'] for a in rows),turns=sum(a['turns'] for a in rows),
                              tokens=sum(a['prompt_tokens'] for a in rows),
                              output_tokens=sum(a['completion_tokens'] for a in rows),
                              reads=sum(a['rounds'][0].get('vision_attempts',0) for a in rows))
    a,b=results.values()
    expected=len(read(out/'inputs.json')['tasks'])//2
    results['time_gate']=bool(a['requests']==b['requests']==expected and b['delivered']>=a['delivered']>0 and b['median']<=1.05*a['median']
                              and b['p90']<=1.05*a['p90'] and b['first']<=a['first']+500)
    (out/'summary.json').write_text(json.dumps(results,indent=2))
    print(results)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--repeats',type=int,choices=[1,2,3],default=3)
    p.add_argument('--history',action='store_true')
    p.add_argument('--run',action='store_true',help='Send the fixed synthetic cases to Aliyun (paid)')
    p.add_argument('--dialog',action='store_true',help='Use hidden macOS input directly in this process')
    p.add_argument('--worker',choices=['A','B'],help=argparse.SUPPRESS)
    opts=p.parse_args()
    if opts.worker:
        return worker(opts.worker)
    validate()
    tasks=list(schedule(opts.repeats,opts.history))
    print(len(tasks),'planned tasks. Test set',digest(DATA)[:12],flush=True)
    if not opts.run:
        return
    key=os.environ.pop('POSTER_ALIYUN_API_KEY','').strip()
    if not key and opts.dialog:
        result=subprocess.run(['osascript','-e','text returned of (display dialog "仅供此次海报对照测试使用，请输入阿里云百炼 API Key" default answer "" with hidden answer buttons {"取消","继续"} default button "继续" cancel button "取消" with title "DeepSeek 1017")'],
                              capture_output=True,text=True)
        key=result.stdout.strip() if result.returncode==0 else ''
        del result
    elif not key and sys.stdin.isatty():
        key=getpass.getpass('Aliyun API key (hidden): ').strip()
    if not key:
        raise SystemExit('MISSING_POSTER_ALIYUN_API_KEY')
    out=WORK/(time.strftime('paired-%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:6])
    out.mkdir()
    print(out,flush=True)
    sources=read(FROZEN)
    current={k:digest(ROOT/k) for k in [*sources,'tests/eval_v2/visual_pairs.json','tests/run_visual_pairs.py']}
    (out/'inputs.json').write_text(json.dumps(dict(candidate=current,baseline=digest(FROZEN),tasks=tasks,
                                                prompts=digest(DATA)),indent=2))
    processes={}
    try:
        for version in 'AB':
            child=processes[version]=subprocess.Popen([sys.executable,'-B',__file__,'--worker',version],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=dict(os.environ,POSTER_ALIYUN_API_KEY=key),text=True)
            code=child.stdout.readline().strip()
            if code!='READY':
                raise SystemExit(code or 'WORKER_START_ERROR')
        del key
        for version,r,k in tasks:
            child=processes[version]
            folder=out/version/(str(r) if k.startswith('V') else 'history')
            child.stdin.write(json.dumps([str(folder),k])+'\n')
            child.stdin.flush()
            status,ms=json.loads(child.stdout.readline())
            print(version,r,k,status,ms,flush=True)
            # One graph reaching its recursion ceiling is a failed case, not a batch configuration failure.
            if status=='HOST_GraphRecursionError':
                continue
            if status.startswith(('UNVERIFIED','HOST_','HTTP_','VERSION_','RESPONSE_NOT_VERIFIED')):
                raise SystemExit(status)
    finally:
        for child in processes.values():
            child.stdin.close()
            child.wait()
        summarize(out)
    validate()
    if current!={k:digest(ROOT/k) for k in current}:
        raise SystemExit('Candidate changed during comparison')


if __name__=='__main__':
    main()
