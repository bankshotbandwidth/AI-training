"""Programmatic desktop interface. The host supplies a private, fixed working directory."""

import json
import sys
import tempfile
from pathlib import Path

from .common import Reject, digest, parse, read_regular, require
from .platform_io import WINDOWS, local_name
from .poster import failure, invoke

VERSION = "6.1.0-rc.1"


class PosterSession:
    """Stable, JSON-compatible calls. No process-wide directory or stream changes."""

    def __init__(self, work):
        self._work = Path(work).absolute()

    def call(self, operation, payload=None):
        try:
            raw = json.dumps(
                {} if payload is None else payload, ensure_ascii=False, allow_nan=False
            ).encode()
            require(len(raw) <= 500000, "REQUEST_LIMIT")
            return invoke(self._work, operation, parse(raw))
        except (Reject, TypeError, ValueError, RecursionError, OverflowError) as exc:
            return failure(exc)

    def doctor(self):
        return self.call("doctor")

    def audition(self, query, slot, *, lines=None):
        return self.call(
            "audition", dict(query=query, slot=slot, named=True, lines=[] if lines is None else lines)
        )

    def start(self, draft):
        return self.call("start", draft)

    def keep(self):
        return self.call("keep")

    def status(self):
        return self.call("status")


def doctor(work):
    """Exercise an actual worker using a disposable, synthetic job. Never open the user's job."""
    out = dict(
        version=VERSION,
        platform=sys.platform,
        python=sys.version.split()[0],
        bits=64 if sys.maxsize > 2**32 else 32,
        ok=False,
        checks=[],
        stage="workspace",
    )
    try:
        root = Path(work).absolute()
        if WINDOWS:
            local_name(root)
        require(root.is_dir() and root.resolve() == root, "UNSAFE_WORK")
        out["stage"] = "dependencies"
        from . import render
        from .storage import Ledger

        if WINDOWS:
            import win32api
            import win32file
            import win32job

            require(all((win32api, win32file, win32job)), "WINDOWS_RUNTIME")
        else:
            import fcntl
            import resource

            require(all((fcntl, resource)), "POSIX_RUNTIME")
        require(render.browser_options()["chromium_sandbox"], "SANDBOX_REQUIRED")
        out["checks"].append("dependencies")
        out["stage"] = "workspace"
        with tempfile.TemporaryDirectory(dir=root, prefix=".v61-") as tmp:
            folder = Path(tmp)
            job = dict(
                id="probe",
                revision=1,
                mode="demo",
                assets={},
                slots={},
                facts=[dict(id="heading", text="文字检查")],
                canvas=dict(width=320, height=180, scale=1),
            )
            (folder / "job.json").write_bytes(json.dumps(job, ensure_ascii=False).encode())
            book = Ledger(folder)
            out["stage"] = "lock"
            with book.locked() as state:
                out["checks"].extend(["workspace", "lock"])
                out["stage"] = "worker"
                proof = book.start(
                    state,
                    {
                        "css": "#canvas{background:white;color:black;padding:28px;font:30px/1.5 StudioSans,sans-serif}"
                    },
                    None,
                    None,
                )
                if not proof["ok"]:
                    return dict(out, issue=proof["issue"])
                out["checks"].extend(["worker", "chromium"])
                out["chromium"] = proof["chromium"]
                out["stage"] = "fonts"
                require("StudioSans" in proof["typography"]["loaded"], "FONT_LOAD")
                out["checks"].append("StudioSans")
                out["stage"] = "export"
                for name, sig in proof["files"].items():
                    require(
                        digest(read_regular(book.root / "1" / name, 192_000_000)) == sig,
                        "PROOF_CHANGED",
                    )
                out["checks"].append("export")
                out["stage"] = "cleanup"
        return dict(out, ok=True, stage="ready")
    except (Reject, ImportError) as exc:
        return dict(out, issue=failure(exc)["issue"])
    except OSError:
        return dict(out, issue={"code": "HOST_IO_ERROR"})
