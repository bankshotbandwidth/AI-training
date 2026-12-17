"""Host-monotonic intervals and outcome denominators, also used for offline replay."""
import math
from collections import defaultdict


def union_ms(intervals):
    end = total = 0
    for a,b in sorted(intervals):
        total += max(0,b-max(a,end))
        end = max(b,end)
    return total


def policy(elapsed, valid=False, drafted=False, limit=480):
    left = max(0,limit-elapsed)
    if not left:
        action = "timeout"
    elif elapsed>=420:
        action = "check_or_publish"
    elif elapsed>=360:
        action = "publish" if valid else "essential_fix_only"
    elif elapsed>=300 and not valid:
        action = "simplify"
    elif elapsed>=240 and not drafted:
        action = "finish_draft"
    else:
        action = "continue"
    return action


def optional_fits(elapsed, required, optional, limit=480):
    return limit-elapsed >= required+optional


def percentiles(values):
    ordered = sorted(v for v in values if isinstance(v,(int,float)))
    return {"n":len(ordered), **{"p"+str(p):ordered[math.ceil(len(ordered)*p/100)-1]
            if ordered else None for p in (50,90,95)}}


def summarize(results):
    groups = defaultdict(list)
    for result in results:
        t = result["telemetry"]
        initial=dict(t,passed=result["hard_pass"])
        if len(t.get("rounds",[]))>1:
            initial.update(t["rounds"][0])
            initial.update(passed=initial.get("hard_pass"),status="DELIVERED" if initial.get("delivered") else "FAILED")
        groups[t.get("cohort") or "unknown"].append(initial)
        for edit in (t.get("rounds") or [])[1:]:
            groups["edit_"+edit.get("kind","other")].append(dict(edit,passed=edit.get("hard_pass")))
    summary = {}
    for name,rows in groups.items():
        waiting = [r for r in rows if r.get("status")=="NEEDS_USER"]
        requests = [r for r in rows if r.get("status") not in ("NEEDS_USER","CANCELLED")]
        ok = [r for r in requests if r.get("delivered") and r["passed"] and r.get("registration")!="failed"]
        timed = [r for r in ok if r.get("active_ms") is not None]
        attempts = [r for r in requests if r.get("first_pass") is not None]
        stage = defaultdict(list)
        for r in requests:
            events = defaultdict(list)
            for e in r.get("events",[]):
                if e.get("action")=="await_user":
                    continue
                if "offset_ms" in e and "duration_ms" in e:
                    events[e["action"]].append((e["offset_ms"],e["offset_ms"]+e.get("active_ms",e["duration_ms"])))
            for k,v in events.items():
                stage[k].append((union_ms(v),r.get("task_id")))
        summary[name] = dict(requests=len(requests),success=len(ok),failed=len(requests)-len(ok),
            pending=len(waiting),pending_ms=sum(r.get("await_user_ms",0) for r in waiting),
            cancelled=len(rows)-len(requests)-len(waiting),
            timeouts=sum(r.get("status")=="TIME_BUDGET" or (r.get("active_ms") or 0)>480000 for r in requests),
            wrong_delivery=sum(bool(r.get("delivered")) and not r["passed"] for r in requests),
            first_pass_rate=sum(bool(r["first_pass"]) for r in attempts)/len(attempts) if attempts else None,
            within={str(s):sum(r["active_ms"]<=s*1000 for r in timed)/len(requests) if requests else None
                    for s in (60,90,360,480)},
            completed={k:percentiles(r.get(k) for r in ok) for k in ("wall_ms","active_ms","first_valid_ms")},
            distributions={k:percentiles(r.get(k) for r in requests) for k in
              ("wall_ms","active_ms","turns","completion_tokens","prompt_tokens","tool_roundtrips",
               "render_count","vision_attempts","generation_count","preview_count","queue_ms","registration_ms")},
            slowest={k:sorted(v,key=lambda pair:-pair[0])[:10] for k,v in stage.items()})
    return summary
