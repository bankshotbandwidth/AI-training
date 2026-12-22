"""Local, per-run file and Poster CLI tools for the 1017 & DeerFlow evaluator. No shell or model client."""
from __future__ import annotations

import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
import time


def tool(name, desc, required, **props):
    def schema(kind):
        return ({"type": "array", "items": {"type": "string"}} if kind == "array"
                else {"type": kind})
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "additionalProperties": False,
                           "required": required, "properties": {k: schema(v) for k, v in props.items()}}}}


TOOLS = [
    tool("read_file", "读取会话文件、SKILL.md 或 references 下的资料。支持目录、文本、JSON、YAML、HTML、CSS、CSV。offset 为字符偏移，query 可定位下一处原文并返回附近内容。",
         ["path"], path="string", offset="integer", query="string"),
    tool("write_file", "在会话目录中写 spec.json、draft_v1.html 或说明文档。append=true 可分段追加；改一处可传唯一原文 old_text 和替换片段 content，省去整篇重写。",
         ["path", "content"], path="string", content="string", append="boolean", old_text="string"),
    tool("poster", '运行本地海报 CLI 命令（poster_cli.py）。args 只传子命令和各参数，如 ["search-heroes","--scene","01","--aspect","9:16","--context","新能源研发"] 或 ["build","spec.json","poster_final.png","--jpg"]。'
         '所有路径使用相对会话目录的路径。可用子命令：search-heroes, inspect-media, pickers, brand, build, render-html。',
         ["args"], args="array"),
    tool("read_image", "按需看生成的海报成图（如 poster_final.png）、风格速览图（pickers）、内置底图或用户上传图片。question 可说明要核查的问题，最多两次；不可用时离线兜底。",
         ["path"], path="string", question="string"),
    tool("text2img-drawer", "请求宿主生图。若不可用，回退到离线 264 底图库。", ["prompt"], prompt="string"),
]

FILES = {".txt", ".md", ".csv", ".json", ".yaml", ".yml", ".html", ".css", ".svg"}
NO_VALUE = {"--jpg", "--no-auto-long", "--has-portrait", "--dark", "--help"}
VALUE = {"--html", "--scale", "--scene", "--aspect", "--context", "--tone",
         "--carrier", "--top-k", "--kind", "--out-dir", "--copy-to"}
COMMANDS = {"search-heroes", "inspect-media", "pickers", "brand", "build", "render-html"}


def relative(s):
    if (not isinstance(s, str) or not s or re.search(r'[\x00-\x1f:*?"<>|\\]', s)
            or PureWindowsPath(s).anchor or s.startswith("-")
            or any(p == ".." or p.rstrip(" .") != p or
                   re.fullmatch(r"(?i)(con|aux|nul|prn|lpt\d|com\d)(\..*)?", p)
                   for p in Path(s).parts)):
        raise ValueError("Use relative paths with / inside this session")
    return s


def validate_spec(path: Path):
    """Validate poster spec JSON syntax and indirect paths before invoking the compiler."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ValueError("Poster spec root must be a JSON object")

    def visit(v, key=""):
        if isinstance(v, dict):
            for k, child in v.items():
                visit(child, str(k))
        elif isinstance(v, list):
            for child in v:
                visit(child, key)
        elif isinstance(v, str):
            val = v.strip()
            if not val:
                return
            # qr_source may legitimately be an http(s) URL to encode as QR code.
            if key == "qr_source" and re.match(r"^https?://", val, re.I):
                return
            if (key in {"src", "image", "image_path", "custom_image", "photo", "logo_path", "qr_source"}
                    or re.match(r"^(?:[A-Za-z]:|[/\\]{2}|file:)", val, re.I)
                    or ".." in val.replace("\\", "/").split("/")):
                if key not in {"qr_source"} and re.match(r"^https?://", val, re.I):
                    raise ValueError(f"External URL not allowed in {key}: offline skill only")
                relative(val)

    visit(data)


class LocalTools:
    def __init__(self, root: Path, work: Path):
        self.root, self.work = root.resolve(), work.resolve()
        self.exports: dict[Path, dict] = {}
        self.export_ready_at: float | None = None
        self.build_count = 0
        self.last_html: Path | None = None
        self.last_spec: Path | None = None

    def path(self, name: str, write: bool = False) -> Path:
        rel = Path(relative(name))
        prefix = rel.parts[0] if rel.parts else ""
        low = prefix.lower()
        if low == "assets":
            if write or rel.as_posix() not in {
                "assets/pickers",
                "assets/pickers/recipes_sheet.jpg",
                "assets/pickers/palettes_sheet.jpg",
            }:
                raise ValueError("Only assets/pickers is readable. Use poster search-heroes or poster brand for assets.")
            base = self.root / "assets" / "pickers"
        elif low in {"references", "skill.md"}:
            if write:
                raise ValueError("Read only")
            base = self.root / prefix
        else:
            base = self.work
        p = ((self.root if base != self.work else self.work) / rel).resolve()
        if not p.is_relative_to(base) or (write and (not rel.parts or low in {"inputs", "fixtures"})):
            raise ValueError("Outside writable area")
        return p

    def image_path(self, name: str) -> Path:
        """Allow reading session images, pickers, or curated_heroes returned by search-heroes."""
        rel_str = relative(name)
        if rel_str.startswith("assets/curated_heroes/"):
            base = (self.root / "assets" / "curated_heroes").resolve()
            src = (self.root / rel_str).resolve()
            if src.is_relative_to(base) and src.is_file():
                return src
            raise ValueError("Hero image not found in curated_heroes")
        return self.path(rel_str)

    def invoke(self, name: str, params: dict, remaining: float):
        if name in {"read_image", "text2img-drawer"}:
            return {"available": False, "message": "未接入宿主视觉或生图工具。请按离线兜底继续，不要声称已读图。"}

        if name == "read_file":
            p = self.path(params["path"])
            if p.is_dir():
                return sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())[:300]
            if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                raise ValueError("Use read_image for images")
            if p.suffix.lower() not in FILES or p.stat().st_size > 5_000_000:
                raise ValueError("Unsupported or large input")
            text = p.read_text(encoding="utf-8-sig")
            start = max(0, int(params.get("offset", 0)))
            query = params.get("query")
            if query:
                hit = text.find(query, start)
                if hit < 0:
                    return {"content": "", "match": None, "length": len(text)}
                lo = max(0, hit - 300)
                return {"content": text[lo:hit + len(query) + 300], "offset": lo,
                        "match": hit, "length": len(text)}
            return {"content": text[start:start + 12000], "length": len(text)}

        if name == "write_file":
            p = self.path(params["path"], write=True)
            if p.suffix.lower() not in {".json", ".html", ".css", ".md", ".yaml", ".yml", ".txt"}:
                raise ValueError("Write a spec JSON, HTML draft, or note only")
            content = params["content"]
            if not isinstance(content, str):
                raise ValueError("Expected text content")
            if "old_text" in params:
                old = params["old_text"]
                if not isinstance(old, str) or not old or params.get("append"):
                    raise ValueError("Provide a nonempty old_text without append")
                original = p.read_text(encoding="utf-8")
                if old not in original or original.find(old) != original.rfind(old):
                    raise ValueError("old_text must match exactly once. Locate it with read_file query.")
                content = original.replace(old, content, 1)
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a" if params.get("append") else "w", encoding="utf-8") as f:
                f.write(content)
            return {"written": params["path"], "bytes": p.stat().st_size}

        if name != "poster":
            raise ValueError("Unknown tool")
        return self.poster(params["args"], remaining)

    def poster(self, args: list[str], remaining: float):
        if not isinstance(args, list) or not args or not all(isinstance(s, str) for s in args):
            raise ValueError("args must be a string array")
        cmd, *rest = args
        if cmd not in COMMANDS:
            raise ValueError("Unknown poster command")
        if "--help" in rest and rest != ["--help"]:
            raise ValueError("Use --help separately")

        positional: list[str] = []
        html_out: Path | None = None
        i = 0
        while i < len(rest):
            s = rest[i]
            i += 1
            if s in NO_VALUE:
                continue
            if s in VALUE:
                if i >= len(rest):
                    raise ValueError(f"Missing value for {s}")
                val = rest[i]
                i += 1
                if val.startswith("-"):
                    raise ValueError(f"Missing option value for {s}")
                if s in {"--html", "--out-dir", "--copy-to"}:
                    p = self.path(val, write=True)
                    if s == "--html":
                        html_out = p
                elif s == "--scale":
                    if not 0.5 <= float(val) <= 3.0:
                        raise ValueError("Invalid scale (0.5..3.0)")
                elif s == "--top-k":
                    if not 1 <= int(val) <= 24:
                        raise ValueError("Invalid top-k (1..24)")
                continue
            if s.startswith("-"):
                raise ValueError(f"Unknown option: {s}")
            positional.append(s)

        out_png: Path | None = None
        if rest != ["--help"]:
            if cmd == "build":
                if len(positional) != 2:
                    raise ValueError("build requires <spec.json> <out.png>")
                spec_p = self.path(positional[0], write=False)
                out_png = self.path(positional[1], write=True)
                if out_png.suffix.lower() != ".png":
                    raise ValueError("Output must be a .png file")
                validate_spec(spec_p)
                self.last_spec = spec_p
                html_out = html_out or (out_png.parent / "draft_v1.html")
            elif cmd == "render-html":
                if len(positional) != 2:
                    raise ValueError("render-html requires <draft.html> <out.png>")
                html_in = self.path(positional[0], write=False)
                out_png = self.path(positional[1], write=True)
                if out_png.suffix.lower() != ".png":
                    raise ValueError("Output must be a .png file")
                html_out = html_in
            elif cmd == "inspect-media":
                if len(positional) != 1:
                    raise ValueError("inspect-media requires <file>")
                self.path(positional[0], write=False)
            elif cmd == "brand":
                if len(positional) != 1:
                    raise ValueError("brand requires <brand_id>")

        env = {k: v for k, v in os.environ.items()
               if not re.search("KEY|SECRET|TOKEN|PASSWORD|CREDENTIAL|AUTH", k, re.I)}
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(self.root / "scripts" / "poster_cli.py"), cmd, *rest],
            cwd=self.work, env=env, capture_output=True, encoding="utf-8", errors="replace",
            timeout=min(120, max(5, remaining)),
        )
        if rest == ["--help"]:
            return {"ok": proc.returncode == 0, "help": (proc.stdout or proc.stderr)[:4000]}
        try:
            result = json.loads(proc.stdout)
        except ValueError:
            return {"ok": False, "returncode": proc.returncode, "detail": (proc.stderr or proc.stdout)[-2400:]}

        if isinstance(result, dict):
            if "ok" not in result:
                if cmd == "build":
                    result["ok"] = proc.returncode == 0 and result.get("status") == "ok"
                elif cmd == "render-html":
                    result["ok"] = proc.returncode == 0 and bool(result.get("pass"))
                else:
                    result["ok"] = proc.returncode == 0 and "error" not in result

            if cmd in {"build", "render-html"}:
                self.build_count += 1
                render_rep = result.get("render", result) if cmd == "build" else result
                passed = bool(render_rep.get("pass"))
                if out_png and out_png.is_file():
                    self.export_ready_at = time.monotonic()
                    if html_out and html_out.is_file():
                        self.last_html = html_out
                    checks = {
                        "file_exists": True,
                        "referee_pass": passed,
                        "zero_errors": len(render_rep.get("errors") or []) == 0,
                    }
                    self.exports[out_png] = checks
                    result["verification"] = dict(checks)
                    result["out_png"] = out_png.relative_to(self.work).as_posix()
                    if html_out and html_out.is_file():
                        result["draft_html"] = html_out.relative_to(self.work).as_posix()
        return result
