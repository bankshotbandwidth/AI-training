"""Run the 25 eval_v2 poster scenarios under the real DeerFlow lead agent. Each task gets its own process."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import getpass
import json
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import run_1017 as base
import run_deerflow

SMOKE_PREFIXES = ("C01", "C07", "C13")


def all_cases() -> list[dict]:
    return base.load_eval_v2_cases()


def select_cases(tokens: list[str]) -> list[str]:
    cases = all_cases()
    selected: list[str] = []
    for tok in tokens:
        low = tok.lower()
        if low == "all":
            selected.extend(c["case_id"] for c in cases)
        elif low == "dev":
            selected.extend(c["case_id"] for c in cases if c.get("split") == "dev")
        elif low == "holdout":
            selected.extend(c["case_id"] for c in cases if c.get("split") == "holdout")
        elif low == "smoke":
            for pref in SMOKE_PREFIXES:
                selected.append(base.resolve_case(pref)["case_id"])
        elif low in {"q1", "q2", "q3", "q4", "q5"}:
            selected.extend(c["case_id"] for c in cases if c.get("quadrant", "").lower().startswith(low + "_"))
        else:
            selected.append(base.resolve_case(tok)["case_id"])
    # Deduplicate preserving order
    seen: set[str] = set()
    return [cid for cid in selected if not (cid in seen or seen.add(cid))]


class SnapshotTools(base.LocalTools):
    """Preserve each successful poster build locally, even if a later turn overwrites it."""
    sequence = 0

    def invoke(self, name, params, remaining):
        value = super().invoke(name, params, remaining)
        if (name == "poster" and params["args"][:1] in (["build"], ["render-html"])
                and isinstance(value, dict) and value.get("ok") and value.get("out_png")):
            png_path = (self.work / value["out_png"]).resolve()
            if png_path in self.exports and png_path.is_file():
                self.sequence += 1
                shutil.copyfile(png_path, self.work.parent / f"export-{self.sequence}.png")
                if self.last_html and self.last_html.is_file():
                    shutil.copyfile(self.last_html, self.work.parent / f"export-{self.sequence}.html")
        return value


def usage_metrics(report: dict) -> dict:
    summaries = [c for c in report.get("calls", []) if c.get("summary")]
    builds = [t for t in report.get("tools", []) if t.get("command") in {"build", "render-html"}]
    searches = [t for t in report.get("tools", []) if t.get("command") == "search-heroes"]
    metrics = dict(
        summaries=len(summaries),
        summary_seconds=round(sum(c["seconds"] for c in summaries), 3),
        builds=len(builds),
        searches=len(searches),
        visual_requests=report.get("visual_requests", 0),
    )
    for key in ("prompt_tokens", "completion_tokens"):
        metrics[key] = report.get(key)
        metrics["summary_" + key] = (
            sum(c[key] for c in summaries) if all(c.get(key) is not None for c in summaries) else None
        )
    return metrics


def export_for_grade_eval(case_id: str, run_path: Path, report: dict, eval_dir: Path) -> None:
    """Copy final HTML/PNG and telemetry.json into tests/eval_v2/grade_eval.py layout."""
    dst = eval_dir / case_id
    dst.mkdir(parents=True, exist_ok=True)
    work = run_path / "work"
    # Find latest HTML and PNG
    html_candidates = sorted(work.glob("draft*.html"), key=lambda p: p.stat().st_mtime)
    if not html_candidates:
        html_candidates = sorted(run_path.glob("export-*.html"), key=lambda p: p.stat().st_mtime)
    if html_candidates:
        shutil.copyfile(html_candidates[-1], dst / "poster.html")
    png_candidates = sorted(
        [work / rel for rel in (report.get("exports") or {}) if (work / rel).is_file()],
        key=lambda p: p.stat().st_mtime,
    )
    if png_candidates:
        shutil.copyfile(png_candidates[-1], dst / "poster_final.png")
    telemetry = {
        "case_id": case_id,
        "status": report.get("status"),
        "harness": report.get("harness"),
        "verified_model": report.get("verified_model"),
        "turns": report.get("rounds", 0),
        "renders": sum(t.get("command") in {"build", "render-html"} for t in report.get("tools", [])),
        "visual_requests": report.get("visual_requests", 0),
        "elapsed_s": report.get("elapsed_s"),
        "run_dir": str(run_path),
    }
    (dst / "telemetry.json").write_text(json.dumps(telemetry, ensure_ascii=False, indent=2), encoding="utf-8")


def worker(case_id: str, summary_tokens: int = 0, max_rounds: int = 25, seconds: int = 300):
    logging.disable(logging.CRITICAL)

    def driver(client, local, turns, files, options, report, case_meta=None):
        report["scenario"] = case_id
        return run_deerflow.run_agent(client, local, turns, files, options, report, case_meta=case_meta)

    return base.main(
        ["--case", case_id, "--max-rounds", str(max_rounds), "--seconds", str(seconds),
         "--summary-tokens", str(summary_tokens)],
        driver=driver,
        local_factory=SnapshotTools,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="List all eval_v2 scenarios offline")
    mode.add_argument("--run", nargs="+", help="Case IDs/prefixes (e.g. C01 C07) or group: smoke|dev|holdout|q1..q5|all")
    mode.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--jobs", type=int, default=1, choices=range(1, 6))
    parser.add_argument("--max-rounds", type=int, default=25)
    parser.add_argument("--seconds", type=int, default=300)
    parser.add_argument("--summary-tokens", type=int, default=0, help="Native DeerFlow trigger, 0 disables")
    parser.add_argument("--export-eval-dir", type=Path, default=None,
                        help="Export results into a directory ready for tests/eval_v2/grade_eval.py")
    args = parser.parse_args()
    if args.summary_tokens < 0:
        parser.error("summary-tokens cannot be negative")
    if args.list:
        for c in all_cases():
            print(f"{c['case_id']}\t{c.get('quadrant','')}\t{c.get('split','')}\tturns={len(c.get('turns',[]))}")
        return 0
    if args.worker:
        return worker(args.worker, args.summary_tokens, args.max_rounds, args.seconds)

    labels = select_cases(args.run)
    if not labels:
        parser.error("No matching cases found")

    url = base.default_base()
    key_name = base.endpoint(url)
    key = os.getenv(key_name)
    if not key and sys.stdin.isatty():
        key = getpass.getpass(key_name + ": ")
    if not key:
        raise base.Stop("MISSING_" + key_name)

    home = base.ROOT / "workspace" / "ds1017"
    home.mkdir(parents=True, exist_ok=True)
    batch = Path(tempfile.mkdtemp(prefix="suite-", dir=home))
    print("Suite:", batch, flush=True)
    eval_dir = args.export_eval_dir.resolve() if args.export_eval_dir else None

    def run(case_id: str):
        log = batch / (case_id + ".log")
        with log.open("wb") as out:
            result = subprocess.run(
                [sys.executable, "-X", "utf8", __file__, "--worker", case_id,
                 "--summary-tokens", str(args.summary_tokens),
                 "--max-rounds", str(args.max_rounds), "--seconds", str(args.seconds)],
                env={**os.environ, key_name: key, "DS1017_BASE_URL": url},
                stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
            )
        run_path = next((Path(line[5:]) for line in log.read_text(encoding="utf-8", errors="replace").splitlines()
                         if line.startswith("Run: ")), None)
        entry = {"case_id": case_id, "exit": result.returncode, "status": "NO_REPORT"}
        if run_path and run_path.parent == home and (run_path / "report.json").is_file():
            report = json.loads((run_path / "report.json").read_text(encoding="utf-8"))
            entry.update(usage_metrics(report))
            entry.update(run=run_path.name, status=report["status"], requests=report.get("attempts"),
                         first_checked_export_s=report.get("first_checked_export_s"))
            if eval_dir:
                export_for_grade_eval(case_id, run_path, report, eval_dir)
        print(case_id, entry["status"], flush=True)
        return entry

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        entries = list(pool.map(run, labels))
    (batch / "index.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    return max(abs(e["exit"]) or int(e["status"] == "NO_REPORT") for e in entries)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except base.Stop as exc:
        raise SystemExit(str(exc)) from None
