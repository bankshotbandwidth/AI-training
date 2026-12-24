"""Single-host immutable proofs, fixed two-render budget, fail-closed publication."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from .common import JOB_LIMIT, MAX_HTML, Reject, digest, parse, read_regular, require
from .facts import parse_job
from .hierarchy import validate as bind_reading
from .materialize import materialize, placement_css, validate_source
from .platform_io import WINDOWS, exclusive, local_name, supervised
from .surface import planned_body, surface
from .typography import summary

ROOT = Path(__file__).resolve().parents[1]
PRODUCTS = ("poster_final.png", "poster_final_share.jpg", "poster_preview.jpg")
STATE_LIMIT = 2_000_000


def binary(obj):
    return (json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()


def atomic(target, blob):
    tmp = target.with_name(".part-" + uuid.uuid4().hex)
    with tmp.open("xb") as stream:
        stream.write(blob)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, target)


def child(folder, job, pin):
    # The fixed entry point is the only child. No model input becomes a command.
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        in (
            "HOME",
            "PATH",
            "LANG",
            "LC_ALL",
            "TMPDIR",
            "PLAYWRIGHT_BROWSERS_PATH",
            "PLAYWRIGHT_CHROMIUM_PATH",
        )
    }
    if WINDOWS:
        for name in (
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "LOCALAPPDATA",
            "APPDATA",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
            "COMSPEC",
        ):
            if name in os.environ:
                env[name] = os.environ[name]
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    try:
        proc = subprocess.Popen(
            [sys.executable, "-B", "-m", "scripts.worker", str(folder), str(job), pin],
            env=env,
            cwd=ROOT,
            stdin=subprocess.PIPE if WINDOWS else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=not WINDOWS,
        )
    except OSError as exc:
        raise Reject("WORKER_START_FAILED") from exc
    try:
        with supervised() as token:
            buf, _ = proc.communicate(input=token, timeout=50)
    except BaseException as exc:
        # Closing the Windows job above also cleans up descendants on interruption.
        try:
            if WINDOWS:
                if proc.poll() is None:
                    proc.kill()
            else:
                os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate(timeout=5)
        if isinstance(exc, subprocess.TimeoutExpired):
            raise Reject("JOB_TIMEOUT") from None
        raise
    require(proc.returncode == 0, "WORKER_FAILED")
    result = parse(buf)
    require(type(result.get("ok")) is bool, "WORKER_FAILED")
    return result


class Ledger:
    """The host owns the root and supplies one external job.json per version."""

    def __init__(self, work):
        self.work = Path(work).absolute()
        if WINDOWS:
            local_name(self.work)
        require(self.work.resolve() == self.work and self.work.is_dir(), "UNSAFE_WORK")
        self.source = self.work / "job.json"
        buf = read_regular(self.source, JOB_LIMIT)
        self.pin = digest(buf)
        self.job = parse_job(buf)
        self.root = self.work / ("proof-" + self.job["id"] + "-r" + str(self.job["revision"]))
        require(self.root.resolve() == self.root, "UNSAFE_STORE")
        self.root.mkdir(mode=0o700, exist_ok=True)
        self.statefile = self.root / "state.json"

    def save(self, s):
        data = binary(s)
        require(len(data) <= STATE_LIMIT, "STATE_LIMIT")
        atomic(self.statefile, data)

    @contextmanager
    def locked(self):
        require(self.root.resolve() == self.root, "UNSAFE_STORE")
        with exclusive(self.root / ".lock"):
            validate_source(self.source, self.pin)
            if self.statefile.exists():
                s = parse(read_regular(self.statefile, STATE_LIMIT))
                require(s["source"] == self.pin, "SOURCE_CHANGED")
            else:
                s = dict(
                    source=self.pin,
                    count=0,
                    closed=False,
                    selected=None,
                    phase="empty",
                    proofs={},
                    reviews={},
                    attempts=[],
                )
            self.assert_integrity(s)
            yield s

    def assert_integrity(self, s):
        validate_source(self.source, self.pin)
        for entry in self.job["assets"].values():
            if "file" in entry:
                leaf = entry["file"]
                require(
                    isinstance(leaf, str)
                    and leaf == Path(leaf).name
                    and leaf not in ("", ".", "..")
                    and "\\" not in leaf,
                    "BAD_ASSET_PATH",
                )
                f = self.work / "assets" / leaf
                if WINDOWS:
                    local_name(f)
                require(
                    f == f.resolve() and digest(read_regular(f, 16_000_000)) == entry.get("sha256"),
                    "ASSET_HASH",
                )
        for n, files in s["proofs"].items():
            require(n in ("1", "2") and set(files) == set(PRODUCTS) | {"report.json"}, "STATE_INVALID")
            folder = self.root / n
            require(folder.resolve() == folder, "UNSAFE_STORE")
            for name, h in files.items():
                require(digest(read_regular(folder / name, 192_000_000)) == h, "PROOF_CHANGED")
        if s.get("author"):
            require(
                digest(read_regular(self.root / "author.json", 500000)) == s["author"], "DRAFT_CHANGED"
            )
        if s["selected"]:
            require(str(s["selected"]) in s["proofs"], "STATE_INVALID")

    def report(self, n):
        return parse(read_regular(self.root / str(n) / "report.json", STATE_LIMIT))

    def author(self):
        return parse(read_regular(self.root / "author.json", 500000))

    def intent(self, s):
        return s.get("rendered_intent", {})

    def start(self, s, payload, art, kind):
        require(s["count"] == 0 and s["phase"] == "empty" and not s["closed"], "DRAFT_LIMIT")
        require(
            type(payload) is dict and not set(payload) - {"css", "body", "art", "intent", "reading"},
            "BAD_DRAFT",
        )
        require(payload.get("art", "none") == (art["id"] if art else "none"), "BINDING_MISMATCH")
        require(isinstance(payload.get("css"), str) and payload["css"].strip(), "BAD_CSS")
        if "reading" in payload:
            bind_reading(payload["reading"], self.job)
        data = binary(payload)
        require(len(data) <= 500000, "DRAFT_LIMIT")
        atomic(self.root / "author.json", data)
        s.update(author=digest(data), art=kind)
        return self._render(s, payload, art)

    def _reserve(self, s, n):
        require(n in (1, 2) and s["count"] + 1 == n and not s["closed"], "SUBMIT_LIMIT")
        s.update(count=n, phase="rendering")
        s["attempts"].append({"n": n, "status": "reserved"})
        self.save(s)

    def rejected(self, s, n, issue):
        result = dict(ok=False, issue=issue)
        self._record(s, n, result)
        self.save(s)
        return result

    def _record(self, s, n, report):
        s["attempts"][-1].update(
            status="valid" if report["ok"] else "rejected", code=report.get("issue", {}).get("code")
        )
        if report["ok"]:
            if n == 1 or "1" not in s["proofs"]:
                s.update(selected=n, phase="review" if n == 1 else "repaired")
            else:
                s["phase"] = "verify"
        else:
            if n == 1:
                s["phase"] = "repair"
            else:
                s.update(closed=True, phase="fallback" if s["selected"] else "no_export")

    def _render(self, s, payload, art, targets=None):
        n = 2 if targets is not None else 1
        if n == 1:
            self._reserve(s, n)
        started = time.monotonic()
        try:
            with tempfile.TemporaryDirectory(dir=self.root, prefix=".render-") as t:
                tmp = Path(t)
                job, file, pin = materialize(self.job, self.work, tmp, art)
                if n == 1:
                    s["bound"] = pin
                else:
                    require(pin == s.get("bound"), "RESOURCE_CHANGED")
                body = payload.get("body")
                if "intent" in payload:
                    require(body is None, "CUSTOM_BODY_INTENT")
                    body = planned_body(job, payload["intent"], art)
                draft = surface(
                    job,
                    placement_css(art)
                    + (
                        "#canvas{isolation:isolate} :where([data-slot=artwork]){z-index:-1}"
                        if art and "intent" in payload
                        else ""
                    )
                    + payload["css"],
                    body,
                ).encode()
                require(len(draft) <= MAX_HTML, "HTML_LIMIT")
                stage = tmp / "render"
                stage.mkdir()
                (stage / "draft.html").write_bytes(draft)
                report = child(stage, file, pin)
                if report["ok"]:
                    s["rendered_intent"] = payload.get("intent", {})
                    require(
                        report["draft_sha256"] == digest(draft)
                        and report["slots"] == len(job["slots"]),
                        "DRAFT_CHANGED",
                    )
                    require(set(report["files"]) == set(PRODUCTS), "EXPORT_MISSING")
                    require(not art or "studioArt" in report["assets"], "ART_NOT_BOUND")
                    for fn, h in report["files"].items():
                        require(digest(read_regular(stage / fn, 192_000_000)) == h, "PROOF_CHANGED")
                    self.assert_integrity(s)
                    (stage / "draft.html").unlink()
                    if n == 2 and "1" in s["proofs"]:
                        from .changes import compare

                        s["diff"] = compare(
                            job,
                            self.report(1),
                            report,
                            targets,
                            self.root / "1" / PRODUCTS[0],
                            stage / PRODUCTS[0],
                        )
                    blob = binary(report)
                    require(len(blob) <= STATE_LIMIT, "REPORT_LIMIT")
                    (stage / "report.json").write_bytes(blob)
                    require(not (self.root / str(n)).exists(), "PROOF_EXISTS")
                    os.replace(stage, self.root / str(n))
                    s["proofs"][str(n)] = {**report["files"], "report.json": digest(blob)}
                else:
                    atomic(self.root / ("rejected-" + str(n) + ".json"), binary(report))
        except Reject as exc:
            report = dict(ok=False, issue=exc.issue)
        except (OSError, TypeError, ValueError, KeyError, OverflowError, RecursionError):
            report = dict(ok=False, issue={"code": "RENDER_FAILED"})
        self._record(s, n, report)
        s["attempts"][-1].update(elapsed=round(time.monotonic() - started, 4))
        if s.get("diff", {}).get("problems"):
            s.update(phase="fallback", closed=True)
        self.assert_integrity(s)
        self.save(s)
        return report

    def revision(self, s, payload, art):
        require(s["phase"] in ("review", "repair") and not s["closed"], "REVISION_CLOSED")
        valid = s["phase"] == "review"
        self._reserve(s, 2)
        try:
            require(type(payload) is dict, "INVALID_EDIT")
            base = self.author()
            if valid:
                require("1" in s["reviews"] and s["reviews"]["1"].get("receipt"), "NO_REVIEW")
                require(
                    set(payload) == {"changes", "reason"}
                    and isinstance(payload["reason"], str)
                    and payload["reason"].strip(),
                    "EDIT_ONLY",
                )
                from .changes import local_rules

                suffix, targets = local_rules(self.job, payload["changes"])
                base["css"] += suffix
            else:
                require(
                    set(payload) <= {"css", "body", "reason", "intent", "overrides"}
                    and ("css" in payload) != ("overrides" in payload),
                    "REPAIR_ONLY",
                )
                value = payload.get("css", payload.get("overrides"))
                require(type(value) is str and value.strip() and len(value) <= 120000, "REPAIR_ONLY")
                if "overrides" in payload:
                    require("body" not in payload, "REPAIR_ONLY")
                    # No bypass: all previous rules and the appended CSS pass the entire static verifier.
                    base["css"] += "\n" + value
                else:
                    base["css"] = value
                if "body" in payload:
                    base.pop("intent", None)
                    base["body"] = payload["body"]
                if "intent" in payload:
                    base.pop("body", None)
                    require(type(payload["intent"]) is dict, "BAD_INTENT")
                    base["intent"] = payload["intent"]
                original = self.author()
                if (
                    type(original.get("intent", {})) is dict
                    and base["css"] == original["css"]
                    and base.get("body") == original.get("body")
                    and all(
                        base.get("intent", {}).get(k) == original.get("intent", {}).get(k)
                        for k in ("headline", "lines", "flow_from", "gap")
                    )
                ):
                    return self.rejected(
                        s,
                        2,
                        {
                            "code": "UNCHANGED_REPAIR",
                            "where": "",
                            "detail": "No layout changes submitted",
                        },
                    )
                targets = []
            s.update(instruction=digest(binary(payload)), targets=targets)
        except Reject as exc:
            return self.rejected(s, 2, exc.issue)
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            return self.rejected(s, 2, {"code": "INVALID_EDIT"})
        return self._render(s, base, art, targets)

    def review(self, s):
        require(
            not s["closed"] and s["phase"] in ("review", "verify", "repaired"), "NO_REVIEWABLE_PROOF"
        )
        n = str(s["count"])
        require(n not in s["reviews"] and len(s["reviews"]) < 2, "REVIEW_LIMIT")
        sha = s["proofs"][n][PRODUCTS[2]]
        s["reviews"][n] = dict(proof=sha)
        self.save(s)
        return dict(attempt=int(n), proof=sha, preview=str(self.root / n / PRODUCTS[2]))

    def record(self, s, item):
        n = str(s["count"])
        vote = s["reviews"].get(n)
        require(not s["closed"] and vote and not vote.get("receipt"), "REVIEW_LIMIT")
        require(item.get("proof") == vote["proof"] and item.get("attempt") == int(n), "WRONG_RECEIPT")
        msg = item.get("observation")
        require(isinstance(msg, str) and 0 < len(msg.strip()) <= 12000, "EMPTY_RECEIPT")
        vote.update(receipt=digest(msg.encode("utf8")))
        self.save(s)

    def finish(self, s, choice):
        require(choice in ("keep", "adopt", "rollback"), "UNKNOWN_DECISION")
        if s["closed"]:
            require(choice != "adopt", "CLOSED")
            return self.status(s)
        require(s["count"] >= 1, "NO_DRAFT")
        if choice == "adopt":
            require(
                s["phase"] == "verify"
                and s["reviews"].get("2", {}).get("receipt")
                and not s["diff"]["problems"],
                "UNVERIFIED",
            )
            s.update(selected=2, phase="adopted")
        elif s["selected"] is None:
            s.update(phase="no_export")
        elif s["phase"] == "repaired":
            s.update(phase="repaired")
        else:
            s.update(phase="kept" if s["count"] == 1 else "fallback")
        s.update(closed=True)
        self.assert_integrity(s)
        self.save(s)
        return self.status(s)

    def status(self, s):
        info = {k: s[k] for k in ("closed", "phase", "selected", "count", "attempts", "reviews")}
        info.update(diff=s.get("diff"), mode=self.job["mode"])
        if s["selected"]:
            n = str(s["selected"])
            # Keep objective warnings visible even when the model elects to retain this proof.
            current = self.report(int(n))
            info["attention"] = current.get("warnings", [])
            info["typography"] = summary(current)
            info["selected_sha256"] = s["proofs"][n][PRODUCTS[0]]
            info["files"] = {k: str(self.root / n / k) for k in PRODUCTS}
        return info
