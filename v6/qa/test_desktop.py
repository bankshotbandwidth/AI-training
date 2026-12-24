"""Real CLI/API tests plus isolated Windows branch tests runnable on POSIX CI."""

import copy
import errno
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import platform_io as io
from scripts import storage
from scripts.common import Reject, read_regular
from scripts.desktop import PosterSession
from scripts.poster import dispatch

from qa import SKILL

QUERY = {"scene": "07", "context": "安全生产 安全第一", "top_k": 6}
SLOT = [0, 0, 1080, 550]
JOB = dict(
    id="sample",
    revision=1,
    mode="demo",
    canvas=dict(width=520, height=420, scale=1),
    facts=[dict(id="title", text="交流日")],
    assets={},
    slots={},
)
DRAFT = dict(
    css="#canvas{padding:34px;background:white;color:black;font:42px/1.5 StudioSans,sans-serif}"
)


class Desktop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="测试 空格 ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "job.json").write_text(json.dumps(JOB, ensure_ascii=False), encoding="utf-8-sig")
        self.s = PosterSession(self.root)
        self.cli = [sys.executable, "-B", str(SKILL / "scripts/poster.py")]

    def test_doctor_does_not_touch_current_job_or_budget(self):
        before = (self.root / "job.json").read_bytes()
        out = self.s.doctor()
        self.assertTrue(out["ok"], out)
        self.assertIn("lock", out["checks"])
        self.assertEqual(out["stage"], "ready")
        self.assertEqual([v.name for v in self.root.iterdir()], ["job.json"])
        self.assertEqual((self.root / "job.json").read_bytes(), before)
        self.assertEqual(self.s.status()["count"], 0)

    def test_doctor_reports_dependency_without_trace(self):
        with patch.dict(sys.modules, {"scripts.render": None, "scripts.storage": None}):
            r = self.s.doctor()
        self.assertFalse(r["ok"])
        self.assertEqual(r["issue"]["code"], "DEPENDENCY_MISSING")
        self.assertEqual(r["stage"], "dependencies")

    def test_readonly_without_posix_or_browser_imports(self):
        code = """import sys
for dep in ('fcntl','resource','numpy','playwright','win32file','msvcrt','scripts.storage'):
    sys.modules[dep]=None
from scripts.desktop import PosterSession
s=PosterSession('.')
assert len(s.audition({'scene':'07','context':'安全'},[0,0,1080,550])['candidates'])>0
assert s.call('directory')['目录']
assert s.call('prompts')['review']
"""
        subprocess.run([sys.executable, "-B", "-c", code], cwd=SKILL, check=True, timeout=12)

    def test_cli_bom_and_utf8_pipe(self):
        (self.root / "输入.json").write_text(
            json.dumps(QUERY, ensure_ascii=False), encoding="utf-8-sig"
        )
        env = dict(os.environ, PYTHONIOENCODING="ascii")
        p = subprocess.run(
            self.cli + ["search", "--work", str(self.root), "--input", "输入.json"],
            capture_output=True,
            env=env,
            check=True,
            timeout=12,
        )
        self.assertEqual(json.loads(p.stdout.decode("utf8")), self.s.call("search", QUERY))
        self.assertIn("交流日", (self.root / "job.json").read_text(encoding="utf-8-sig"))
        self.assertIn("data-fact", self.s.call("inventory")["body"])

    def test_named_unchanged_and_null_zones(self):
        seen = set()
        for query in [
            QUERY,
            dict(scene="05", context="工作坊", top_k=12),
            dict(scene="07", context="安全", top_k=12),
        ]:
            old = self.s.call("audition", dict(query=query, slot=SLOT))
            new = self.s.audition(query, SLOT, lines=[[65, 85, 380, 90]])
            self.assertEqual([r["id"] for r in old["candidates"]], [r["id"] for r in new["candidates"]])
            for a, b in zip(old["candidates"], new["candidates"]):
                seen.add(b["已标文字区"])
                for k, values in a["试放"].items():
                    row = b["试放"][k]
                    self.assertEqual(
                        [row["position"], row["core_pct"], row["core"], row["filled_pct"]], values
                    )
                    if not b["已标文字区"]:
                        self.assertIsNone(row["zone"])
                        self.assertIsNone(row["all_in_zone"])
                    self.assertIn("core_lines", row)
        self.assertEqual(seen, {False, True})
        self.assertEqual(self.s.audition(QUERY, [0, 0, 0, 200])["status"], "no_area")
        self.assertFalse(self.s.audition(QUERY, SLOT, lines=[[0, 0, 0, 0]])["ok"])

    def test_bound_api_submission_no_mutation_and_cli_resume(self):
        query = {"scene": "05", "context": "工作坊", "top_k": 3}
        slot = [0, 0, 520, 150]
        choice = self.s.audition(query, slot)["candidates"][0]
        point = choice["试放"]["居中铺满"]
        post = dict(
            art=choice["id"],
            binding=dict(
                query=query,
                id=choice["id"],
                placement=dict(slot=slot, fit=point["fit"], position=point["position"], lines=[]),
            ),
            css=DRAFT["css"] + "#canvas{padding-top:190px}",
        )
        frozen = copy.deepcopy(post)
        r = dispatch(self.root, "start", post)
        self.assertTrue(r["ok"], r)
        self.assertEqual(post, frozen)
        self.assertEqual(self.s.start(post)["issue"]["code"], "DRAFT_LIMIT")
        subprocess.run(
            self.cli + ["keep", "--work", str(self.root)], capture_output=True, check=True, timeout=10
        )
        r = self.s.status()
        self.assertTrue(r["closed"])
        self.assertEqual((r["selected"], r["count"], r["reviews"]), (1, 1, {}))

    def test_parallel_cli_start(self):
        (self.root / "draft.json").write_text(json.dumps(DRAFT), encoding="utf-8")
        procs = [
            subprocess.Popen(
                self.cli + ["start", "--work", str(self.root), "--input", "draft.json"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            for i in range(2)
        ]
        results = [json.loads(p.communicate(timeout=90)[0]) for p in procs]
        self.assertEqual(sorted(p.returncode for p in procs), [0, 2])
        self.assertEqual([r["issue"]["code"] for r in results if not r["ok"]], ["DRAFT_LIMIT"])
        self.assertEqual(self.s.keep()["count"], 1)

    def test_unbound_invalid_and_oversize(self):
        self.assertEqual(self.s.start(dict(DRAFT, art="absent"))["issue"]["code"], "BINDING_MISMATCH")
        self.assertEqual(self.s.call("start", {"css": "a" * 500001})["issue"]["code"], "REQUEST_LIMIT")
        self.assertEqual(self.s.status()["count"], 0)
        bad = self.s.start(dict(css="#title{unknown-property:1}"))
        self.assertEqual(bad["issue"]["code"], "CSS_PROPERTY")
        self.assertEqual((bad["count"], bad["phase"]), (1, "repair"))
        self.assertEqual(self.s.keep()["phase"], "no_export")

    def test_no_hardlink(self):
        f = self.root / "job.json"
        os.link(f, self.root / "copy.json")
        with self.assertRaises(Reject):
            read_regular(f, 2048)


class Platform(unittest.TestCase):
    def test_win_local_path(self):
        io.local_name(r"C:\工作 目录\job.json")
        for p in (
            r"\\server\share\work",
            r"C:\work\a:stream",
            r"C:\work\CON.txt",
            r"C:\work\bad. ",
            r"C:relative",
            r"C:\work\..\a",
            r"\\?\C:\a",
        ):
            with self.assertRaisesRegex(Reject, "UNSAFE_WINDOWS_PATH"):
                io.local_name(p)

    def test_retry_and_unlock_on_failure(self):
        crt = Mock()
        crt.LK_NBLCK = 2
        crt.LK_UNLCK = 0
        crt.locking.side_effect = [OSError(errno.EACCES, "busy"), None, None]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "lock"
            fd = os.open(f, os.O_RDWR | os.O_CREAT, 0o600)
            with (
                patch.object(io, "WINDOWS", True),
                patch.object(io, "descriptor", return_value=fd),
                patch.dict(sys.modules, {"msvcrt": crt}),
            ):
                with self.assertRaises(ValueError), io.exclusive(f):
                    raise ValueError()
            self.assertEqual(
                [args.args[1:] for args in crt.locking.call_args_list], [(2, 1), (2, 1), (0, 1)]
            )
            with f.open("r+b") as fp:
                crt.locking.side_effect = OSError(errno.EACCES, "busy")
                with self.assertRaisesRegex(Reject, "LOCK_TIMEOUT"):
                    io.lock_byte(fp.fileno(), crt, timeout=0)

    def test_win_handle_and_link_filter(self):
        class FakeError(Exception):
            pass

        for attrs, links, ok in [(0, 1, True), (1024, 1, False), (16, 1, False), (0, 2, False)]:
            api = Mock()
            api.FILE_FLAG_OPEN_REPARSE_POINT = 0x200000
            api.GetFileInformationByHandle.return_value = (attrs, 0, 0, 0, 0, 0, 0, links, 0, 1)
            const = SimpleNamespace(
                GENERIC_READ=1,
                GENERIC_WRITE=2,
                FILE_SHARE_READ=1,
                FILE_SHARE_WRITE=2,
                OPEN_EXISTING=3,
                OPEN_ALWAYS=4,
            )
            crt = Mock()
            p = Mock()
            p.resolve.return_value = p
            with (
                patch.object(io, "local_name"),
                patch.object(os, "O_BINARY", 0, create=True),
                patch.dict(
                    sys.modules,
                    {
                        "msvcrt": crt,
                        "win32file": api,
                        "win32con": const,
                        "pywintypes": SimpleNamespace(error=FakeError),
                    },
                ),
            ):
                if ok:
                    io.win_fd(p, False)
                    crt.open_osfhandle.assert_called_once()
                    self.assertEqual(api.CreateFile.call_args.args[5], 0x200000)
                else:
                    with self.assertRaisesRegex(Reject, "UNSAFE_FILE"):
                        io.win_fd(p, False)
                    api.CreateFile.return_value.Close.assert_called_once()
                    crt.open_osfhandle.assert_not_called()

    def test_win_job_timeout(self):
        job = Mock()
        job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 8192
        job.JOB_OBJECT_LIMIT_PROCESS_TIME = 2
        limits = {"LimitFlags": 0}
        job.QueryInformationJobObject.return_value = {"BasicLimitInformation": limits}
        process = Mock()
        process.poll.return_value = None
        process.communicate.side_effect = [subprocess.TimeoutExpired("worker", 50), (b"", None)]
        api = Mock()
        with (
            patch.object(storage, "WINDOWS", True),
            patch.object(io, "WINDOWS", True),
            patch.dict(
                sys.modules,
                {
                    "win32job": job,
                    "win32api": api,
                    "win32con": SimpleNamespace(PROCESS_SET_QUOTA=256, PROCESS_TERMINATE=1),
                    "pywintypes": SimpleNamespace(error=OSError),
                },
            ),
            patch.object(subprocess, "Popen", return_value=process) as launch,
        ):
            with self.assertRaisesRegex(Reject, "JOB_TIMEOUT"):
                storage.child("folder", "job", "pin")
        self.assertEqual(limits["LimitFlags"], 8194)
        token = process.communicate.call_args_list[0].kwargs["input"]
        self.assertEqual(len(token), 32)
        job.CreateJobObject.assert_called_once_with(None, "poster-" + token.decode("ascii"))
        with patch.dict(
            sys.modules,
            {"win32api": api, "win32job": job, "pywintypes": SimpleNamespace(error=OSError)},
        ):
            io.join_job(token)
            job.OpenJobObject.assert_called_once_with(
                job.JOB_OBJECT_ASSIGN_PROCESS, False, "poster-" + token.decode("ascii")
            )
            job.AssignProcessToJobObject.assert_called_once_with(
                job.OpenJobObject.return_value, api.GetCurrentProcess.return_value
            )
            job.OpenJobObject.return_value.Close.assert_called_once()
            with self.assertRaisesRegex(Reject, "WORKER_NOT_SUPERVISED"):
                io.join_job(b"")
            job.OpenJobObject.side_effect = OSError()
            with self.assertRaisesRegex(Reject, "WINDOWS_JOB_UNAVAILABLE"):
                io.join_job(token)
        job.CreateJobObject.return_value.Close.assert_called_once()
        self.assertFalse(launch.call_args.kwargs["start_new_session"])
        self.assertEqual(launch.call_args.kwargs["env"]["PYTHONIOENCODING"], "utf-8")
        process.kill.assert_called_once()
