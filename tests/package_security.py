"""Offline SkillHub checks. No application imports or access to model credentials."""
from pathlib import Path
import hashlib
import re
import stat
import zipfile

INSTALL = "byd-poster-maker-v3"
MAX_BYTES = 100_000_000
# Keep the reviewed set independent of any ZIP in dist.
NAMES_SHA256 = "4a48d6d3f43dd916d9890c1860f68d055a94ffc0e534c8a075cdc5aa298f04e3"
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
    "REMOTE_IMPORT": r"""@import\s+["']?https?:""",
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
    if suffix == ".png" or suffix == ".jpg":
        from PIL import Image
        from io import BytesIO
        try:
            with Image.open(BytesIO(data),formats=("PNG" if suffix==".png" else "JPEG",)) as img:
                if getattr(img,"is_animated",False) or img.width*img.height>16777216:
                    raise PackageError("INVALID_IMAGE")
                img.verify()
        except (OSError,ValueError,SyntaxError) as exc:
            raise PackageError("INVALID_IMAGE") from exc
        return
    if suffix in {".ttf", ".woff2"}:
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
    # The audited legacy SVG texture includes an internal url(%23noise) filter.
    # New or modified styles must be self-contained, without any URL references.
    if suffix==".css" and name==f"{INSTALL}/assets/css/poster-craft.css":
        if hashlib.sha256(data).hexdigest() != "f6d9f018c86dab6a6573c6ac3c26314e177ecde4b68f7a67e09b18f69c131c9b":
            raise PackageError(f"{name} LEGACY_STYLE_CHANGED")
    elif suffix==".css":
        rules=rules | {"NONSTATIC_STYLE": r'@import|url\s*\(|expression\s*\('}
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
