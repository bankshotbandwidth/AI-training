"""File and worker isolation for a trusted, private local work directory."""

import errno
import os
import stat
import time
import uuid
from contextlib import contextmanager
from pathlib import PureWindowsPath

from .common import Reject, require

WINDOWS = os.name == "nt"


def local_name(p):
    """Reject device aliases, alternate streams, network roots and ambiguous leaves."""
    win = PureWindowsPath(p)
    require(
        win.is_absolute()
        and len(win.drive) == 2
        and all(
            ":" not in s and not s.endswith((" ", ".")) and not PureWindowsPath(s).is_reserved()
            for s in win.parts[1:]
        ),
        "UNSAFE_WINDOWS_PATH",
    )


def win_fd(p, lock):
    import msvcrt

    import win32con as c
    import win32file as files
    from pywintypes import error

    local_name(p)
    require(p.resolve() == p, "UNSAFE_FILE")
    # Deny delete sharing while the handle is held. Locks share writes with contenders.
    access = c.GENERIC_READ | (c.GENERIC_WRITE if lock else 0)
    sharing = c.FILE_SHARE_READ | (c.FILE_SHARE_WRITE if lock else 0)
    try:
        h = files.CreateFile(
            str(p),
            access,
            sharing,
            None,
            c.OPEN_ALWAYS if lock else c.OPEN_EXISTING,
            files.FILE_FLAG_OPEN_REPARSE_POINT,
            None,
        )
        try:
            info = files.GetFileInformationByHandle(h)
            require(
                not (info[0] & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_DIRECTORY))
                and info[7] == 1
                and p.resolve() == p,
                "UNSAFE_FILE",
            )
            raw = h.Detach()
        except BaseException:
            h.Close()
            raise
    except error as exc:
        raise Reject("LOCK_UNAVAILABLE" if lock else "FILE_UNAVAILABLE") from exc
    try:
        return msvcrt.open_osfhandle(raw, os.O_BINARY | (os.O_RDWR if lock else os.O_RDONLY))
    except BaseException:
        files.CloseHandle(raw)
        raise


def descriptor(p, *, lock=False):
    if WINDOWS:
        return win_fd(p, lock)
    flags = os.O_RDWR | os.O_CREAT if lock else os.O_RDONLY
    return os.open(p, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)


def lock_byte(fd, crt, timeout=65):
    deadline = time.monotonic() + timeout
    os.lseek(fd, 0, os.SEEK_SET)
    while True:
        try:
            crt.locking(fd, crt.LK_NBLCK, 1)
            return
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise Reject("LOCK_UNAVAILABLE") from exc
            if time.monotonic() >= deadline:
                raise Reject("LOCK_TIMEOUT") from exc
            time.sleep(0.05)


@contextmanager
def exclusive(p):
    with os.fdopen(descriptor(p, lock=True), "r+b") as f:
        fd = f.fileno()
        st = os.fstat(fd)
        require(
            stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and os.path.samestat(st, p.lstat()),
            "UNSAFE_LOCK",
        )
        if WINDOWS:
            import msvcrt

            lock_byte(fd, msvcrt)
            try:
                yield
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_EX)
            yield


@contextmanager
def supervised():
    """A short-lived job name travels only over the parent-to-worker pipe."""
    if not WINDOWS:
        yield None
        return
    import win32job
    from pywintypes import error

    token = uuid.uuid4().hex
    job = None
    try:
        try:
            job = win32job.CreateJobObject(None, "poster-" + token)
            kind = win32job.JobObjectExtendedLimitInformation
            options = win32job.QueryInformationJobObject(job, kind)
            limits = options["BasicLimitInformation"]
            limits["LimitFlags"] |= (
                win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | win32job.JOB_OBJECT_LIMIT_PROCESS_TIME
            )
            limits["PerProcessUserTimeLimit"] = 25 * 10_000_000
            win32job.SetInformationJobObject(job, kind, options)
        except error as exc:
            raise Reject("WINDOWS_JOB_UNAVAILABLE") from exc
        yield token.encode("ascii")
    finally:
        if job is not None:
            job.Close()


def join_job(token):
    """Join from the actual Python process, including when a venv launcher is its parent."""
    require(
        len(token) == 32 and all(ch in b"0123456789abcdef" for ch in token), "WORKER_NOT_SUPERVISED"
    )
    import win32api
    import win32job
    from pywintypes import error

    try:
        h = win32job.OpenJobObject(
            win32job.JOB_OBJECT_ASSIGN_PROCESS, False, "poster-" + token.decode("ascii")
        )
        try:
            win32job.AssignProcessToJobObject(h, win32api.GetCurrentProcess())
        finally:
            # Only the parent keeps a handle while Chromium runs.
            h.Close()
    except error as exc:
        raise Reject("WINDOWS_JOB_UNAVAILABLE") from exc
