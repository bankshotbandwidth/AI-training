"""V6 host CLI. One fixed job directory, a small JSON argument and no engine-side network."""

import argparse
import json
import os
import sys
from pathlib import Path

if __package__ in ("", None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "scripts"

from scripts.common import Reject, digest, parse, read_regular, require
from scripts.composition import CompositionSession, audition, measure
from scripts.hierarchy import scale_hint, summarize, validate
from scripts.progressive_search import wire
from scripts.surface import inventory, planned_body
from scripts.typography import menu, summary, trial


def catalog(query, *, detail=None, place=None):
    search = CompositionSession()
    result = search.search(query)
    if detail:
        result["details"] = search.details(detail)["details"]
        if place is not None:
            result["measurements"] = search.assess(detail, place)["measurements"]
    return search, result


def material(kind):
    if not kind:
        return None
    require(set(kind) == {"query", "id", "placement"}, "ART_SCHEMA")
    uid = kind["id"]
    info, _ = catalog(kind["query"])
    raw = info.verified_image(uid)
    details = info.details([uid])["details"][0]
    pose = kind["placement"]
    require(set(pose) == {"slot", "fit", "position", "lines"}, "PLACEMENT")
    measure(details, pose)
    return dict(bytes=raw, sha=digest(raw), id=uid, placement=pose, detail=details)


def dispatch(work, op, p):
    require(type(p) is dict, "REQUEST")
    if op == "doctor":
        from scripts.desktop import doctor

        return doctor(work)
    if op == "fonts":
        return menu()
    if op == "directory":
        return CompositionSession().directory()
    if op == "audition":
        return audition(p["query"], p["slot"], named=p.get("named", False), lines=p.get("lines", []))
    if op == "search":
        return catalog(p)[1]
    if op == "inspect":
        return catalog(p["query"], detail=p["ids"], place=p.get("placement"))[1]
    from scripts.briefing import (
        author_canvas,
        directions,
        intent_evidence,
        outline,
        production,
        verification,
        visual_question,
    )

    if op == "prompts":
        return dict(review=directions(), verify=verification(), **production())
    from scripts.storage import Ledger

    book = Ledger(work)
    with book.locked() as state:
        job = book.job

        def reading(report):
            if not state.get("author"):
                return {"available": False}
            return summarize(
                book.author().get("reading"),
                report.get("measurements"),
                book.intent(state).get("headline"),
            )

        if op == "font-trial":
            return trial(job, p)
        if op == "layout":
            import copy

            validate(p.get("reading", []), job)
            draft = copy.deepcopy(job)
            art = material(p.get("binding"))
            if art:
                require("artwork" not in draft["slots"], "RESERVED_NAME")
                draft["slots"] = {"artwork": dict(kind="background"), **draft["slots"]}
            return dict(body=planned_body(draft, p["intent"], art), canvas=author_canvas(job["canvas"]))
        if op == "inventory":
            return dict(
                canvas=author_canvas(job["canvas"]),
                body=inventory(job),
                scale=scale_hint(job["canvas"]["width"]),
            )
        if op == "status":
            status = book.status(state)
            if status["selected"]:
                from scripts.readability import summary as reading_summary

                current = book.report(status["selected"])
                status["selected_hierarchy"] = reading(current)
                status["selected_readability"] = reading_summary(
                    current.get("measurements"), book.intent(state).get("headline")
                )
            return status
        if op == "start":
            p = p.copy()
            permitted = p.pop("binding", None)
            art = material(permitted)
            reply = book.start(state, p, art, permitted)
        elif op == "review":
            return dict(
                **book.review(state), question=visual_question(p.get("task", ""), p.get("focus", ""))
            )
        elif op == "observe":
            book.record(state, p)
            r = book.report(state["count"])
            words = {z["id"]: z["text"] for z in job["facts"]}
            obs = outline(r, words, p["observation"], min(480, r["canvas"]["width"]))
            obs["意图核对"] = intent_evidence(r, words, book.intent(state), material(state.get("art")))
            obs["字体验证"] = summary(r)
            obs["阅读核对"] = reading(r)
            return dict(evidence=obs, remaining=2 - state["count"], **book.status(state))
        elif op == "revise":
            reply = book.revision(state, p, material(state.get("art")))
        elif op in ("keep", "rollback", "adopt"):
            return book.finish(state, op)
        else:
            raise Reject("UNKNOWN_OPERATION")
        data = {
            k: reply[k]
            for k in ["ok", "issue", "warnings", "hints", "pngWidth", "pngHeight"]
            if k in reply
        }
        data.update(book.status(state))
        if data["phase"] == "repair":
            data["repair_prompt"] = (
                "repair_layout"
                if reply["issue"]["code"]
                in {"TEXT_COLLISION", "TEXT_CLIPPED", "TEXT_INVISIBLE", "TEXT_NOT_PAINTED"}
                else "repair"
            )
        if not reply["ok"] and reply.get("measurements"):
            words = {z["id"]: z["text"] for z in job["facts"]}
            data["evidence"] = outline(reply, words, "", min(job["canvas"]["width"], 480))
            data["evidence"]["阅读核对"] = reading(reply)
            data["evidence"]["实测"] = intent_evidence(
                reply, words, {}, art if op == "start" else material(state.get("art"))
            )
        return data


def failure(exc):
    if isinstance(exc, Reject):
        issue = exc.issue
    elif isinstance(exc, ImportError):
        issue = dict(code="DEPENDENCY_MISSING", where=exc.name or "runtime")
    else:
        issue = dict(code="INVALID_DATA_OR_STATE")
    return dict(ok=False, issue=issue)


def invoke(work, op, payload):
    """Common structured error boundary for both host interfaces."""
    try:
        return dispatch(work, op, payload)
    except (
        Reject,
        ImportError,
        OSError,
        TypeError,
        ValueError,
        RecursionError,
        OverflowError,
        KeyError,
        IndexError,
    ) as exc:
        return failure(exc)


def main():
    if os.name == "posix":
        os.umask(0o077)
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Offline poster workflow")
    parser.add_argument(
        "op",
        choices=(
            "doctor",
            "directory",
            "fonts",
            "font-trial",
            "search",
            "audition",
            "inspect",
            "inventory",
            "layout",
            "start",
            "review",
            "observe",
            "revise",
            "keep",
            "rollback",
            "adopt",
            "status",
            "prompts",
        ),
    )
    parser.add_argument("--work", type=Path, default=Path.cwd())
    parser.add_argument("--input", help="A single JSON filename directly under work")
    parser.add_argument("--stdin", action="store_true")
    a = parser.parse_args()
    try:
        require(not (a.input and a.stdin), "TWO_INPUTS")
        data = {}
        if a.input:
            require(Path(a.input).name == a.input and a.input.endswith(".json"), "INVALID_REQUEST_FILE")
            loc = a.work.absolute() / a.input
            if os.name == "nt":
                from scripts.platform_io import local_name

                local_name(loc)
            require(loc.resolve() == loc, "INVALID_REQUEST_FILE")
            data = parse(read_regular(loc, 500000))
        if a.stdin:
            raw = sys.stdin.buffer.read(500001)
            require(len(raw) <= 500000, "REQUEST_LIMIT")
            data = parse(raw)
        result = invoke(a.work, a.op, data)
        print(wire(result))
        return 0 if result.get("ok", True) else 2
    except (Reject, ImportError) as e:
        print(wire(failure(e)))
    except (OSError, TypeError, ValueError, RecursionError, OverflowError, KeyError, IndexError):
        print(json.dumps({"ok": False, "issue": {"code": "INVALID_DATA_OR_STATE"}}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
