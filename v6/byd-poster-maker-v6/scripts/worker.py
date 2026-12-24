"""One supervised render, with limits independent of page code."""

import json
import sys
from pathlib import Path

from .common import JOB_LIMIT, MAX_HTML, Reject, digest, read_regular, require
from .facts import parse_job


def main():
    stage = Path(sys.argv[1])
    src = Path(sys.argv[2])
    observed = {}
    draft = None
    try:
        if sys.platform == "win32":
            from .platform_io import join_job

            join_job(sys.stdin.buffer.read(32))
        else:
            import resource

            resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
            resource.setrlimit(resource.RLIMIT_FSIZE, (192_000_000, 192_000_000))
        from .render import render

        data = read_regular(src, JOB_LIMIT)
        require(digest(data) == sys.argv[3], "SOURCE_CHANGED")
        job = parse_job(data)
        draft = read_regular(stage / "draft.html", MAX_HTML)
        print(
            json.dumps(
                {"ok": True, **render(job, src.parent, draft, stage, observed=observed)},
                ensure_ascii=False,
            )
        )
    except ImportError as exc:
        print(json.dumps({"ok": False, "issue": {"code": "DEPENDENCY_MISSING", "where": exc.name}}))
    except Reject as exc:
        failure = {"ok": False, "issue": exc.issue}
        if observed:
            failure["measurements"] = observed
        if draft and exc.issue["code"] in {
            "UNBOUND_TEXT",
            "UNREGISTERED_URL",
            "CSS_PROPERTY",
            "GENERATED_COPY",
            "BAD_URL",
            "CSS_FUNCTION",
            "FACT_CHANGED",
            "FACT_MISSING",
            "FACT_GROUP",
            "WRONG_ASSET_KIND",
            "SLOT_MISMATCH",
            "ASSET_GROUP",
            "FACT_DUPLICATE",
        }:
            from .feedback import hints

            failure["hints"] = hints(draft, job)
        print(json.dumps(failure, ensure_ascii=False))


if __name__ == "__main__":
    main()
