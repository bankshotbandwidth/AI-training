"""Offline SkillHub checks. No application imports or access to model credentials."""
from pathlib import Path
import hashlib
import re
import stat
import zipfile

INSTALL = "byd-poster-maker-v3"
MAX_BYTES = 100_000_000
# Keep the reviewed set independent of any ZIP in dist.
NAMES_SHA256 = "d004836eab8ca5387f7c6766117127753b35cf35fc8e2fbb034885dd9d032295"
CODE_RULES = {
    "OPEN_PATH": r"\bopen\s*\(\s*(?:\w+_)?path\s*[,)]",
    "BASE64_ENCODE": r"\bbase64\s*\.\s*b64encode\b",
    "QR_XOR": r"\^\s*0x5412\b",
}
TEXT_RULES = {
    "CREDENTIAL": r"\bsk-(?:ws-|[\w-]{14,})|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
                  r"""\b(?:api[_-]?key|access[_-]?token|password|secret)["']?\s*[:=]\s*["'][^"'\s]{6,}""",
    "PRIVATE_CONFIG": r"maas\.aliyuncs|POSTER_ALIYUN|@byd\.|/Users/|/home/|[A-Z]:[\\/]+Users[\\/]",
    "SENSITIVE_FILE": r"(?:^|[/\\])\.(?:ssh|aws|gnupg)[/\\]|/etc/(?:shadow|passwd)\b",
    "REMOTE_ASSET": r"""(?:\b(?:src|href|action)\s*=\s*|\burl\(\s*|@import\s+)["']?(?:https?:)?//""",
}


class PackageError(ValueError):
    """A blocking finding. Never include matched source text in the message."""


def allowlist(root):
    manifest = root / "tests/v4_package_files.txt"
    if manifest.resolve() != manifest.absolute() or not manifest.is_file():
        raise PackageError("INVALID_ALLOWLIST")
    names = [f"{INSTALL}/{entry}" for entry in manifest.read_text(encoding="utf-8").splitlines()]
    digest = hashlib.sha256("\n".join(sorted(names)).encode()).hexdigest()
    if digest != NAMES_SHA256 or len(names) != len(set(names)) or any("\n" in n for n in names):
        raise PackageError("ALLOWLIST_CHANGED")
    return names


def scan(name, data):
    suffix = Path(name).suffix.lower()
    if suffix in {".jpg", ".ttf", ".woff2"}:
        return
    if suffix not in {".py", ".md", ".json", ".html", ".css", ".svg"}:
        raise PackageError(f"{name} UNSUPPORTED_TYPE")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise PackageError(f"{name} INVALID_UTF8") from None
    if name == f"{INSTALL}/SKILL.md":
        header = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
        if len(data) >= 7500 or not header or not re.search(
                r"(?m)^license:[ \t]*Proprietary[ \t]*\r?$", header[1]):
            raise PackageError(f"{name} ENTRY_SIZE_OR_LICENSE")
    rules = TEXT_RULES | CODE_RULES if suffix == ".py" else TEXT_RULES
    for code, pattern in rules.items():
        hit = re.search(pattern, text, re.I | re.M)
        if hit:
            line = text.count("\n", 0, hit.start()) + 1
            raise PackageError(f"{name}:{line} {code}")


def preflight(root):
    """Return the exact checked byte snapshot. Do not open any output before this succeeds."""
    root = root.resolve(strict=True)
    checked = {}
    for name in allowlist(root):
        relative = Path(name).relative_to(INSTALL)
        if ("\\" in name or relative.is_absolute() or ".." in relative.parts or
                relative.parts[0] not in {"SKILL.md", "scripts", "references", "assets"}):
            raise PackageError("INVALID_MEMBER_PATH")
        source = root / relative
        if source.resolve() != source or not source.is_file() or source.stat().st_nlink > 1:
            raise PackageError(f"{name} INVALID_SOURCE")
        data = source.read_bytes()
        scan(name, data)
        checked[name] = data
    return checked


def verify_archive(archive, checked):
    """Read every member back through ZipFile (including CRC) before any extraction."""
    if archive.stat().st_size >= MAX_BYTES:
        raise PackageError("PACKAGE_TOO_LARGE")
    with zipfile.ZipFile(archive) as z:
        if sorted(z.namelist()) != sorted(checked):
            raise PackageError("PACKAGE_MEMBERS_CHANGED")
        for info in z.infolist():
            expected = checked[info.filename]
            if stat.S_ISLNK(info.external_attr >> 16) or info.file_size != len(expected):
                raise PackageError("INVALID_ARCHIVE_MEMBER")
            data = z.read(info)
            if data != expected:
                raise PackageError(f"{info.filename} CONTENT_CHANGED")
            scan(info.filename, data)
