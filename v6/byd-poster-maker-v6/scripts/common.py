"""Only a trusted host may choose input roots, job files, and the release store."""

import hashlib
import json
import os
import re
import stat
from pathlib import Path

ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}\Z")
MAX_PIXELS = 32_000_000
MAX_SIDE = 16000
MAX_HTML = 320_000
JOB_LIMIT = 256_000
ORIGIN = "https://poster.invalid/"
ASSET = ORIGIN + "assets/"


class Reject(Exception):
    def __init__(self, code, where="", detail=""):
        self.issue = dict(code=code, where=where, detail=detail)
        super().__init__(code)


def require(cond, code, where="", detail=""):
    if not cond:
        raise Reject(code, where, detail)


def ident(value):
    require(isinstance(value, str) and ID.fullmatch(value), "BAD_ID")
    return value


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(p: Path, limit: int) -> bytes:
    """Read pinned bytes once. The parent directory belongs to the caller."""
    from .platform_io import WINDOWS, descriptor, local_name

    try:
        if WINDOWS:
            local_name(p)
        before = p.lstat()
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "UNSAFE_FILE")
        require(before.st_size <= limit, "FILE_LIMIT")
        fd = descriptor(p)
        with os.fdopen(fd, "rb") as f:
            actual = os.fstat(fd)
            require(os.path.samestat(before, actual) and actual.st_nlink == 1, "UNSAFE_FILE")
            data = f.read(limit + 1)
            require(actual.st_size == len(data) <= limit, "FILE_LIMIT")
            return data
    except OSError as exc:
        raise Reject("FILE_UNAVAILABLE") from exc


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "DUPLICATE_KEY")
    return obj


def dump(p, obj):
    p.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def parse(blob):
    return json.loads(blob.decode("utf-8-sig"), object_pairs_hook=unique_keys)
