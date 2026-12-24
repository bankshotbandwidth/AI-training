"""Package only independently enumerated source bytes. Fail before opening any output."""

import argparse
import ast
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from PIL import Image

BASE = Path(__file__).resolve().parents[1]
NAME = "byd-poster-maker-v6"
SKILL = BASE / NAME
ARCHIVE = BASE / "dist" / "byd-poster-maker-v6.1-rc.1.zip"
NAMES = "f81f1940520cdb3727ef6a5e86af521887f0ed7a563bc0638a5800d15ea275e2"
JS = {
    "scripts/dom_check.js": "580e62854fa63d9122bcbfacb07c4f494e408eb70d7e0dc82261457cd29240e3",
    "scripts/layout_metrics.js": "a05375b0032f4f8e27f6f7a6a197294b65fcabc7c16e3af465a5c1bc107f028a",
}
FONT_FILES = {
    "assets/fonts/BarlowCondensed-Bold.ttf": "e476562ec9c1e16cf16475895b511f08c804f438cc9a9f80a44ea50a0eeb5b65",
    "assets/fonts/HarmonyOS.md": "327e0147d4a3ca2d89e81abce45b210576b0f9fe2b29d900f64b58039f12a102",
    "assets/fonts/HarmonyOS_SansSC_Bold.ttf": "c215d8ab1cb6709fec2e063f8213e9af86d7587d345b56325e36b67d6b947d98",
    "assets/fonts/Huiwen-Mincho.ttf": "d9bf89b5dd508efbbe380e0fec1d7c112693eb72b180f77433d90ffa06efc7bd",
    "assets/fonts/LXGWWenKai-Medium.ttf": "0a6d76f03038bbeb2dabc9e9ec3f4e1d39993f632c6f51ed3b6eda5f9719f8b3",
    "assets/fonts/MaShanZheng-Regular.ttf": "81367d7f68a5349b6c186cf6a73748a977d901c8dbf7327b3f8980c10ae666a0",
    "assets/fonts/Notices.md": "fb12468f09662ffafe0d76a5fc363ce20af43573f7058ce8b1b80e26c078bb4f",
    "assets/fonts/NotoSansSC-Variable.ttf": "555f29984e52ade213bf2f01298c239a7e50069b65180da486adebdcbd62eba7",
    "assets/fonts/NotoSerifSC-Variable.ttf": "c0555f13f8420af3fb88b850aab10a9d8df6a578e03c6c48a93a203f8b8b4e63",
    "assets/fonts/SmileySans-Oblique.woff2": "731f22973349404b15a88a99ef3b5dd4104c0965c23b7e485c1f11e84fea99e2",
    "assets/fonts/ZCOOLQingKeHuangYou-Regular.ttf": "638adb78167a127f517d55499912ffe1585a7572182782611ffee879d24add10",
    "assets/fonts/catalog.json": "563a994f17107162f7af3351c18e9da10a2253be71541ebeeb4979ad73904c68",
    "assets/fonts/font-preview.webp": "3ab1a892a46d24a3d57170db5e74cd71656ac83a3c7ea5827876cb1853dbd2ce",
}
MAX_BYTES = 100_000_000
PY_RULES = {
    "OPEN_PATH": r"\bopen\s*\(\s*(?:[A-Za-z0-9_.]*_)?path\b",
    "BASE64_ENCODE": r"\bbase64\s*\.\s*b64encode\b",
    "QR_XOR": r"\^\s*0x5412\b",
    "SHELL": r"\bshell\s*=\s*True\b|\bos\.(?:system|popen|spawn\w*)\s*\(",
    "DYNAMIC_EXEC": r"\b(?:eval|exec|__import__)\s*\(",
}
ALL_RULES = {
    "CREDENTIAL": r"\bsk-(?:ws-|[\w-]{14,})|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"""\b(?:api[_-]?key|access[_-]?token|password|secret)["']?\s*[:=]\s*["'][^"'\s]{6,}|(?:ghp_|github_pat_)[A-Za-z0-9_]{12,}""",
    "LOCAL": r"maas\.aliyuncs|POSTER_ALIYUN|DASHSCOPE_API_KEY|DS1017_BASE_URL|@(?:byd|fdbatt)\.|/Users/|/home/|[A-Z]:[\\/]+Users[\\/]|applink\.feishu\.cn",
    "SENSITIVE_FILE": r"(?:^|[/\\])\.(?:ssh|aws|gnupg)[/\\]|/etc/(?:shadow|passwd)\b",
    "REMOTE_IMPORT": r"""@import\s+["']?https?:""",
    "REMOTE_ASSET": r"""(?:\b(?:src|href|action)\s*=\s*|\burl\(\s*|@import\s+)["']?(?:https?:)?//""",
    "EXTERNAL_NETWORK": r"https?://(?!(?:poster\.invalid/|www\.w3\.org/200[0-9]/))",
    "LITERAL_PAYLOAD": r"\bdata:(?:image|application)/[^,]{0,48};base64,",
}
JS_RULES = {
    "DYNAMIC_SCRIPT": r"\b(?:eval|Function|fetch|WebSocket|XMLHttpRequest|importScripts)\s*\(|document\.cookie|localStorage|sessionStorage"
}
DENIED_IMPORTS = set(
    "requests urllib socket http ssl pickle marshal ctypes ftplib smtplib paramiko importlib runpy multiprocessing webbrowser".split()
)


class Blocked(ValueError):
    pass


def enforce(ok, name):
    if not ok:
        raise Blocked(name)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def checked(p, limit=16_000_000):
    enforce(p.absolute() == p.resolve(), "SYMLINK")
    st = p.lstat()
    enforce(st.st_nlink == 1 and stat.S_ISREG(st.st_mode) and st.st_size <= limit, "UNSAFE_SOURCE")
    with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        actual = os.fstat(stream.fileno())
        enforce(os.path.samestat(st, actual) and actual.st_nlink == 1, "SOURCE_REPLACED")
        raw = stream.read(limit + 1)
    enforce(len(raw) == st.st_size, "CHANGED_DURING_SCAN")
    return raw


def approved_names():
    raw = checked(BASE / "qa/files.txt")
    enforce(digest(raw) == NAMES, "ALLOWLIST_CHANGED")
    keys = raw.decode().splitlines()
    enforce(
        keys == sorted(set(keys)) and len(set(s.casefold() for s in keys)) == len(keys), "DUPLICATE"
    )
    for fn in keys:
        p = PurePosixPath(fn)
        enforce(
            str(p) == fn
            and not p.is_absolute()
            and not set(p.parts)
            & {".", "..", "__pycache__", "examples", "workspace", "outputs", "template_library", "dist"}
            and re.fullmatch(r"[A-Za-z0-9_/-][A-Za-z0-9_./-]+", fn)
            and not any(t.startswith(".") for t in p.parts),
            "UNSAFE_MEMBER",
        )
        enforce(
            fn in ("SKILL.md", "requirements.txt") or p.parts[0] in ("assets", "scripts", "references"),
            "INSTALL_ROOT",
        )
    return keys


def scan(name, raw):
    suffix = PurePosixPath(name).suffix
    if name.startswith("assets/fonts/") or suffix in {".ttf", ".woff2", ".webp"}:
        enforce(name in FONT_FILES and digest(raw) == FONT_FILES[name], "FONT_FILE_DRIFT")
        if suffix in {".ttf", ".woff2"}:
            enforce(raw[:4] == (b"wOF2" if suffix == ".woff2" else b"\x00\x01\x00\x00"), "FONT_FORMAT")
            return
        if suffix == ".webp":
            with Image.open(io.BytesIO(raw), formats=["WEBP"]) as image:
                enforce(image.size == (1560, 1930) and not image.is_animated, "FONT_SPECIMEN")
                image.load()
            return
    if suffix == ".jpg":
        enforce(raw[:2] == b"\xff\xd8" and raw[-2:] == b"\xff\xd9", "INVALID_JPEG")
        with Image.open(io.BytesIO(raw), formats=["JPEG"]) as im:
            enforce(
                im.width * im.height <= 16_000_000
                and im.getexif().get(274, 1) == 1
                and 34853 not in im.getexif(),
                "INVALID_RASTER",
            )
            im.load()
        return
    enforce(suffix in (".md", ".txt", ".json", ".jsonl", ".py", ".js"), "UNSUPPORTED")
    t = raw.decode("utf-8-sig")
    enforce("\0" not in t, "BINARY_TEXT")
    rules = ALL_RULES.copy()
    if suffix == ".py":
        rules.update(PY_RULES)
    if suffix == ".js":
        rules.update(JS_RULES)
    for code, pattern in rules.items():
        hit = re.search(pattern, t, re.I | re.M)
        if hit:
            raise Blocked("%s line %s %s" % (name, t.count("\n", 0, hit.start()) + 1, code))
    if name == "SKILL.md":
        enforce(len(raw) < 5500 and t.startswith("---\n") and "\n---\n" in t, "ENTRY_SIZE_OR_FORMAT")
        front = t.split("\n---\n")[0]
        enforce(
            all(
                (" \n" + front + "\n").find("\n" + v + "\n") >= 0
                for v in ["name: " + NAME, "license: Proprietary"]
            )
            and "\ndescription: " in front,
            "FRONTMATTER",
        )
        enforce(
            all(k in t for k in ("read_image", "text2img-drawer"))
            and not any(k in t for k in ("seedream-5-5", "read_file", "{{TOOL_")),
            "TOOL_CONTRACT",
        )
    if suffix == ".py":
        tree = ast.parse(t, filename=name)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                modules = (
                    [node.module or ""]
                    if isinstance(node, ast.ImportFrom)
                    else [x.name for x in node.names]
                )
                enforce(
                    all(m.split(".")[0] not in DENIED_IMPORTS for m in modules), "UNSAFE_RUNTIME_IMPORT"
                )
                enforce(
                    "subprocess" not in modules or name == "scripts/storage.py", "UNEXPECTED_SUBPROCESS"
                )
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
            ):
                enforce(
                    name == "scripts/storage.py"
                    and node.func.attr == "Popen"
                    and node.args
                    and isinstance(node.args[0], ast.List)
                    and not any(v.arg == "shell" for v in node.keywords),
                    "UNSAFE_PROCESS",
                )
                args = node.args[0].elts
                enforce(
                    len(args) == 7
                    and ast.unparse(args[0]) == "sys.executable"
                    and [ast.literal_eval(e) for e in args[1:4]] == ["-B", "-m", "scripts.worker"],
                    "WORKER_COMMAND",
                )
    elif suffix == ".js":
        enforce(name in JS and JS[name] == digest(raw), "UNAPPROVED_BROWSER_PROBE")
    elif suffix == ".json":
        json.loads(t)
    elif suffix == ".jsonl":
        for line in t.splitlines():
            json.loads(line)
    elif suffix == ".txt":
        enforce(
            name == "requirements.txt"
            and t.splitlines()[-1:] == ['pywin32==311; sys_platform == "win32"']
            and all(re.fullmatch(r"[a-zA-Z0-9-]+==[0-9.]+", z) for z in t.splitlines()[:-1]),
            "REQUIREMENTS",
        )


def membership(members):
    for link in re.findall(r"\]\(([^)]+)\)", members["SKILL.md"].decode()):
        enforce(link in members and link.startswith("references/"), "BROKEN_REFERENCE")
    enforce({k for k in members if k.startswith("assets/fonts/")} == set(FONT_FILES), "FONT_MANIFEST")
    fontlist = json.loads(members["assets/fonts/catalog.json"])["fonts"]
    enforce(len(set(f["alias"].casefold() for f in fontlist)) == len(fontlist) == 9, "FONT_ALIASES")
    for f in fontlist:
        key = "assets/fonts/" + f["file"]
        enforce(
            re.fullmatch(r"[a-zA-Z0-9_-]+\.(ttf|woff2)", f["file"])
            and f["sha256"] == FONT_FILES[key] == digest(members[key]),
            "FONT_MANIFEST",
        )
    enforce("HarmonyOS Sans Fonts" in members["SKILL.md"].decode(), "FONT_ATTRIBUTION")
    c = json.loads(members["assets/catalog.json"])
    prefix = "assets/progressive/"
    idx = json.loads(members[prefix + "index.json"])
    rt = members[prefix + "routes.json"]
    enforce(
        digest(members["assets/catalog.json"]) == idx["source"] and digest(rt) == idx["routes"],
        "CATALOG_DRIFT",
    )
    records = c["assets"]
    route = json.loads(rt)
    enforce(len(records) == idx["count"] == c["source"]["indexed"] == len(route["locations"]), "COUNT")
    enforce(c["source"]["new_art"] <= 50, "GENERATION_LIMIT")
    enforce(
        len({r["id"] for r in records}) == len({r["media"]["sha256"] for r in records}) == len(records),
        "DUPLICATE_ASSET",
    )
    enforce(sum(m.endswith(".jpg") for m in members) == len(records), "UNMANAGED_IMAGE")
    for n, r in enumerate(records):
        uid = r["id"]
        expected = f"backgrounds/{uid}.jpg"
        enforce(re.fullmatch(r"[a-z0-9_-]+", uid) and r["media"]["path"] == expected, "MEDIA_PATH")
        payload = members["assets/" + expected]
        details = members[prefix + "details/" + uid + ".json"]
        enforce(json.loads(details)["sha256"] == digest(payload) == r["media"]["sha256"], "ASSET_HASH")
        with Image.open(io.BytesIO(payload), formats=["JPEG"]) as im:
            enforce(im.size == (r["media"]["width"], r["media"]["height"]), "WRONG_DIMS")
        name, start, count, sig = route["locations"][n]
        data = members[prefix + "catalogs/" + name + ".jsonl"][start : start + count]
        enforce(
            digest(data) == sig
            and json.loads(data)["id"] == uid
            and json.loads(data)["detail_hash"] == digest(details),
            "ROUTE_HASH",
        )


def preflight(folder=SKILL):
    enforce(folder.absolute() == folder.resolve(), "UNSAFE_ROOT")
    names = approved_names()
    actual = []
    for f in folder.rglob("*"):
        enforce(not f.is_symlink(), "SYMLINK")
        if not f.is_dir():
            actual.append(f.relative_to(folder).as_posix())
    enforce(sorted(actual) == names, "UNREVIEWED_FILE_OR_MISSING_MEMBER")
    files = {}
    for name in names:
        blob = checked(folder / name)
        scan(name, blob)
        files[name] = blob
    membership(files)
    return files


def verify(zfile, canonical):
    enforce(zfile.is_file() and not zfile.is_symlink() and zfile.stat().st_size < MAX_BYTES, "ZIP_SIZE")
    with zipfile.ZipFile(zfile) as z:
        enforce(z.namelist() == [NAME + "/" + k for k in canonical] and not z.comment, "MEMBER_LIST")
        for fd in z.infolist():
            name = fd.filename.split("/", 1)[1]
            enforce(
                stat.S_ISREG(fd.external_attr >> 16)
                and not fd.flag_bits & 1
                and fd.file_size == len(canonical[name])
                and fd.compress_type == zipfile.ZIP_DEFLATED
                and not fd.extra
                and not fd.comment,
                "MEMBER_TYPE",
            )
            data = z.read(fd)
            enforce(data == canonical[name], "ZIP_CHANGED")
            scan(name, data)
    return digest(checked(zfile, MAX_BYTES - 1))


def smoke(archive, canonical):
    with tempfile.TemporaryDirectory(prefix="v6-audit-") as d:
        top = Path(d).resolve()
        # Extract only verified bytes using the pinned member names. Never extract arbitrary paths.
        with zipfile.ZipFile(archive) as z:
            for name, data in canonical.items():
                member = z.read(NAME + "/" + name)
                enforce(data == member, "ZIP_CHANGED")
                out = top / NAME / name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(member)
        enforce(canonical == preflight(top / NAME), "EXTRACTION_MISMATCH")
        subprocess.run(
            [sys.executable, "-B", str(BASE / "qa/smoke.py"), str(top / NAME)],
            check=True,
            cwd=top,
            env={
                k: v
                for k, v in os.environ.items()
                if k
                in (
                    "PATH",
                    "HOME",
                    "LANG",
                    "LC_ALL",
                    "TMPDIR",
                    "PLAYWRIGHT_BROWSERS_PATH",
                    "PLAYWRIGHT_CHROMIUM_PATH",
                )
            },
            timeout=160,
        )


def package(check_only=False, verify_only=False):
    canonical = preflight()
    print("checked", len(canonical), "files", flush=True)
    if check_only:
        return
    dst = ARCHIVE.parent
    enforce(dst.absolute() == dst.resolve(), "UNSAFE_DIST")
    dst.mkdir(exist_ok=True)
    enforce(
        not [
            p
            for p in dst.iterdir()
            if p.name not in (ARCHIVE.name, ARCHIVE.name + ".sha256") or p.is_symlink()
        ],
        "UNRELATED_DIST_FILES",
    )
    if verify_only:
        checksum = verify(ARCHIVE, canonical)
        enforce(
            checked(dst / (ARCHIVE.name + ".sha256")).decode() == checksum + "  " + ARCHIVE.name + "\n",
            "ARCHIVE_DIGEST",
        )
        smoke(ARCHIVE, canonical)
    else:
        with tempfile.TemporaryDirectory(prefix=".next-", dir=dst) as d:
            stage = Path(d) / ARCHIVE.name
            with zipfile.ZipFile(
                stage, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=False
            ) as z:
                for name, data in canonical.items():
                    info = zipfile.ZipInfo(NAME + "/" + name, (2026, 1, 1, 0, 0, 0))
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
            checksum = verify(stage, canonical)
            smoke(stage, canonical)
            enforce(checksum == verify(stage, canonical) and preflight() == canonical, "SOURCE_CHANGED")
            stamp = stage.with_name(stage.name + ".sha256")
            stamp.write_text(checksum + "  " + stage.name + "\n")
            os.replace(stage, ARCHIVE)
            os.replace(stamp, dst / stamp.name)
    print(ARCHIVE.name, ARCHIVE.stat().st_size, checksum)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--verify", action="store_true")
    a = p.parse_args()
    package(a.check, a.verify)
