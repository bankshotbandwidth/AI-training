"""Run a small, registered-only synthetic suite through the pinned DeerFlow 1017 worker."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from run_visual_pairs import DATA, HISTORY, ROOT, digest, read, worker


def run(cases, key):
    out = ROOT/"workspace/round9"/(time.strftime("live-%Y%m%d-%H%M%S-")+uuid.uuid4().hex[:6])
    out.mkdir(parents=True)
    print(out,flush=True)
    src = ["SKILL.md","tests/run_deerflow.py","tests/run_deepseek_1017.py","tests/run_layout_trials.py"]
    src += [n for n in (ROOT/"tests/v4_package_files.txt").read_text().splitlines() if n.endswith((".py",".html"))]
    (out/"inputs.json").write_text(json.dumps(dict(cases=cases, prompts=digest(DATA),
        files={k:digest(ROOT/k) for k in src}),indent=2))
    with subprocess.Popen([sys.executable,"-B",str(Path(__file__).resolve()),"--worker"],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
            env=dict(os.environ,POSTER_ALIYUN_API_KEY=key)) as proc:
        try:
            result = proc.stdout.readline().strip()
            if result!="READY":
                raise SystemExit("1017 probe failed: "+result[:80])
            for k in cases:
                proc.stdin.write(json.dumps([str(out),k])+"\n")
                proc.stdin.flush()
                status,ms=json.loads(proc.stdout.readline())
                print(k,status,ms,flush=True)
                if status.startswith("UNVERIFIED") or "AUTH" in status or "MISMATCH" in status:
                    raise SystemExit("MODEL_OR_ENDPOINT_UNVERIFIED")
        finally:
            proc.stdin.close()
    if proc.returncode:
        raise SystemExit("WORKER_FAILED")
    for p in sorted(out.glob("*/telemetry.json")):
        data=read(p)
        print(p.parent.name,data["route"],data["renders"],data["status"],flush=True)


def main():
    allowed = [f"V{i:02d}" for i in range(1,13)]+HISTORY
    parser=argparse.ArgumentParser()
    parser.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
    parser.add_argument("--cases",nargs="+",choices=allowed)
    parser.add_argument("--dialog",action="store_true",help="Use hidden local macOS input")
    parser.add_argument("--run",action="store_true",help="Paid API calls, synthetic inputs only")
    args=parser.parse_args()
    if args.worker:
        return worker("B")
    cases=args.cases or ["V02","V03","V06","V08","V10","V12"]
    if not args.run:
        print("Planned",cases)
        return
    key=os.environ.pop("POSTER_ALIYUN_API_KEY","").strip()
    if not key and args.dialog:
        dialog='text returned of (display dialog "海报 V4 跨场景实测。请输入百炼 API Key，仅供本轮合成用例使用，不保存。" default answer "" with hidden answer buttons {"取消","继续"} default button "继续" cancel button "取消" with title "DeepSeek 1017")'
        result=subprocess.run(["osascript","-e",dialog],capture_output=True,text=True)
        key=result.stdout.strip() if result.returncode==0 else ""
        del result
    if not key:
        raise SystemExit("MISSING_POSTER_ALIYUN_API_KEY")
    run(cases,key)


if __name__=="__main__":
    main()
