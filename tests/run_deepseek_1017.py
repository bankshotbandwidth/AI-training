"""T00: Alibaba Cloud DeepSeek 1017 by default. Test host only, never ship in dist."""
from __future__ import annotations

import argparse
import binascii
import getpass
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "tests" / "eval_v2"
PUBLIC_HOST = "api.deepseek.com"
ALIYUN_MODEL = "deepseek-v4.1-flash-1017"
ALIYUN_CONFIG = ROOT / "workspace" / "deepseek" / "aliyun.local.json"
SNAPSHOT = "DeepSeek-V4.1-Flash-1017"
PUBLIC_RELEASE = "DeepSeek-V4.1-Flash-1214"
LIMIT = 480
clock = time.monotonic


class Stop(Exception):
    """Only fixed diagnostic codes, never forward request data or raw HTTP errors."""


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def save(target, value):
    tmp = target.with_suffix(".tmp")
    tmp.write_text(dump(value), encoding="utf-8")
    tmp.replace(target)


def pinned(name):
    return bool(re.fullmatch(r"(?:deepseek-ai/)?(?:deepseek|ds)[-_ ]?v4[._]1[-_ ]flash[-_ ]1017",
                             str(name), re.I))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def aliyun_base():
    value = os.getenv("POSTER_ALIYUN_BASE_URL", "").strip()
    first_run = False
    if not value and ALIYUN_CONFIG.is_file():
        config = json.loads(ALIYUN_CONFIG.read_text(encoding="utf-8-sig"))
        if not isinstance(config, dict) or set(config) != {"base_url"}:
            raise Stop("INVALID_ALIYUN_CONFIG")
        value = config["base_url"]
    if not value and not ALIYUN_CONFIG.exists() and sys.stdin.isatty():
        value = getpass.getpass("Beijing workspace Base URL (hidden, saved locally without key): ").strip()
        first_run = True
    if not value:
        raise Stop("MISSING_POSTER_ALIYUN_BASE_URL")
    if not isinstance(value, str) or not re.fullmatch(
            r"https://llm-[a-z0-9-]+\.cn-beijing\.maas\.aliyuncs\.com/compatible-mode/v1/?", value):
        raise Stop("INVALID_ALIYUN_BASE")
    value = value.rstrip("/")
    if first_run:
        ALIYUN_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        with ALIYUN_CONFIG.open("x", encoding="utf-8") as dest:
            dest.write(dump({"base_url": value}))
    return value


class DeepSeek:
    def __init__(self, args):
        self.internal = args.internal
        self.allow_1214 = args.allow_1214
        self.aliyun = not (args.internal or args.public or args.allow_1214)
        self.provider = "aliyun" if self.aliyun else "internal" if self.internal else "public"
        self.snapshot = SNAPSHOT
        self.evidence = "version_id"
        self.response_name = None
        self.model = os.getenv("POSTER_1017_MODEL", "") if args.internal else ""
        if self.aliyun:
            self.base = aliyun_base()
            self.model = ALIYUN_MODEL
        elif args.internal:
            self.base = os.getenv("POSTER_1017_BASE_URL", "").rstrip("/")
        else:
            self.base = "https" + "://" + PUBLIC_HOST
        u = urllib.parse.urlsplit(self.base)
        if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise Stop("INVALID_HTTPS_BASE")
        if args.internal and u.hostname == PUBLIC_HOST:
            raise Stop("USE_PUBLIC_MODE")
        self.thinking = args.thinking
        var = "POSTER_1017_API_KEY" if args.internal else "DEEPSEEK_API_KEY"
        if self.aliyun:
            var = "POSTER_ALIYUN_API_KEY"
        self._key = os.environ.pop(var, "").strip()
        if not self._key and sys.stdin.isatty():
            self._key = getpass.getpass(var + " (hidden): ").strip()
        if not self._key:
            raise Stop("MISSING_" + var)
        if self.aliyun:
            try:
                import httpx
                from openai import OpenAI
            except ImportError:
                raise Stop("INSTALL_OPENAI_SDK") from None
            self.sdk = OpenAI(api_key=self._key, base_url=self.base, max_retries=0,
                              http_client=httpx.Client(follow_redirects=False))
        else:
            self.http = urllib.request.build_opener(NoRedirect())
        self.verified = False

    def request(self, path, payload=None, timeout=20):
        if self.aliyun:
            from openai import APIStatusError, OpenAIError
            if path != "/chat/completions" or not payload or payload.get("model") != ALIYUN_MODEL:
                raise Stop("UNPINNED_REQUEST")
            try:
                response = self.sdk.chat.completions.create(**payload, timeout=timeout)
                return response.model_dump(exclude_unset=True)
            except APIStatusError as exc:
                raise Stop("HTTP_" + str(exc.status_code)) from None
            except (OpenAIError, OSError, ValueError, AttributeError):
                raise Stop("NETWORK_OR_INVALID_RESPONSE") from None
        req = urllib.request.Request(
            self.base + path, data=None if payload is None else dump(payload).encode(),
            headers={"Authorization": "Bearer " + self._key, "Content-Type": "application/json"})
        try:
            with self.http.open(req, timeout=timeout) as res:
                obj = json.loads(res.read(4_000_000))
            if not isinstance(obj, dict) or "error" in obj:
                raise Stop("API_ERROR")
            return obj
        except urllib.error.HTTPError as exc:
            raise Stop("HTTP_" + str(exc.code)) from None
        except (OSError, ValueError):
            raise Stop("NETWORK_OR_INVALID_RESPONSE") from None

    def probe(self):
        if not self.model:
            ids = [str(r.get("id", "")) for r in self.request("/models").get("data", [])]
            self.model = next((i for i in ids if pinned(i)), "")
            if not self.model and self.allow_1214 and not self.internal and "deepseek-flash" in ids:
                self.model = "deepseek-flash"
                self.snapshot = PUBLIC_RELEASE
                print("No 1017 in public catalog; using authorized public Flash (1214 alias as of 2026-12-17).")
            if not self.model:
                known = [s for s in ids if re.fullmatch(r"deepseek[-.a-z0-9]{1,60}", s, re.I)]
                if not self.internal:
                    print("Public catalog:", ", ".join(known) or "(no recognized names)")
                raise Stop("NO_1017_IN_CATALOG")
        if not self.internal and self.snapshot == SNAPSHOT and not pinned(self.model):
            raise Stop("UNPINNED_REQUEST")
        # Never send the Skill or task to an unverified endpoint during preflight.
        self.chat([{"role": "user", "content": "Reply OK."}], [], 20, preflight=True)
        self.verified = True

    def chat(self, messages, tools, timeout, preflight=False):
        if not preflight and not self.verified:
            raise Stop("PREFLIGHT_REQUIRED")
        body = dict(model=self.model, messages=messages, stream=False,
                    max_tokens=64 if preflight else 8192)
        if tools:
            body["tools"] = tools
        if self.aliyun and self.thinking != "default":
            body["extra_body"] = {"enable_thinking": self.thinking == "enabled"}
        elif self.thinking != "default":
            body["thinking"] = {"type": self.thinking}
        obj = self.request("/chat/completions", body, timeout)
        returned, version = obj.get("model"), obj.get("model_version")
        if self.aliyun:
            if returned != ALIYUN_MODEL or (version is not None and not pinned(version)):
                raise Stop("VERSION_MISMATCH")
        elif self.snapshot == PUBLIC_RELEASE:
            match = re.fullmatch(r"(?:deepseek-ai/)?deepseek[-_]v4[._]1[-_]flash[-_]1214", str(returned), re.I)
            if self.internal or not self.allow_1214 or (not match and returned not in ("deepseek-flash", "deepseek-v4-flash")):
                raise Stop("VERSION_MISMATCH")
            if version is not None and str(version).lower() != PUBLIC_RELEASE.lower():
                raise Stop("VERSION_MISMATCH")
            self.evidence = "version_id" if match or version else "public_alias_2026-12-17_not_pinned"
        elif not pinned(returned) and not (
                self.internal and returned == self.model and pinned(version)):
            raise Stop("RESPONSE_NOT_VERIFIED_1017")
        elif version is not None and not pinned(version):
            raise Stop("VERSION_MISMATCH")
        if self.response_name and self.response_name != returned:
            raise Stop("VERSION_MISMATCH")
        self.response_name = returned
        choice = (obj.get("choices") or [{}])[0]
        if choice.get("finish_reason") in ("length", "content_filter"):
            raise Stop("INCOMPLETE_RESPONSE")
        msg = choice.get("message", {})
        if msg.get("role") != "assistant":
            raise Stop("INVALID_ASSISTANT_RESPONSE")
        # Some thinking endpoints require the original message on the following request.
        # Keep it in memory only, never serialize the conversation into the workspace.
        return msg, obj.get("usage") or {}


def tool(name, desc, /, **fields):
    schema = {"type": "object", "additionalProperties": False, "required": list(fields),
              "properties": {key: {"type": "string", "description": hint} for key, hint in fields.items()}}
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": schema}}


TOOLS = [
    tool("canvas", "执行 canvas_tools.py 的单个离线命令。工作目录为会话目录。"
         "list-recipes、mood-palette --list、list-heroes 自动复制速览图。"
         "chart、qrcode 返回 SVG，font-css 自动装配。", command="子命令",
         args="其余参数的 JSON 字符串数组，例 [\"--get\",\"05\"]。chart --data 仅允许内联 JSON。"),
    tool("confirm_design", "展示两张已复制的选型墙并等待用户选择。", recommendation="推荐编号与简要理由"),
    tool("clarify", "信息太模糊时一次性追问，不能猜事实。", question="所需的关键信息"),
    tool("write_draft", "保存完整 HTML 或精确替换上一稿的唯一片段。", old="首次或全文重写填空串",
         html="完整 HTML 或替换片段"),
    tool("render_and_inspect", "对最新草稿运行真实渲染与 DOM 检查，并生成 PNG 和 JPG。"),
    tool("read_image", "读取会话图像，传入同一 DeepSeek 模型下一轮检查。", name="会话图片相对路径"),
    tool("text2img-drawer", "模拟未启用的内网生图工具，失败后使用离线素材。", prompt="底图需求"),
    tool("deliver", "登记当前已通过检查的成品，结束本轮。", note="简短交付说明及微调建议"),
]
SPECS = {t["function"]["name"]: t["function"]["parameters"]["required"] for t in TOOLS}

HOST = """你是内网桌面智能体，使用下附真实 Skill 制作海报。所有设计、选型和 HTML 由你决定。
工具映射：脚本由同名工具代理，canvas 代理 canvas_tools.py，禁止通过 shell 操作。
首次先调用 canvas 拿双墙，再 confirm_design；极模糊时先 clarify。附件按给定相对路径访问。
资源均使用工具给出的相对路径，不写绝对路径。不要外链或 JavaScript。font-css 的样式由宿主按请求自动装配。
用 write_draft 写真实 HTML，根为 .poster-canvas。render_and_inspect 后用 read_image 看 poster_final.png，
用 deliver 完成本轮。不要用自然语言假装已执行工具。核字以 DOM 为准。无需输出思维过程。
本次模拟自由画布通道 A。每次请求限 3 次成品渲染、2 次成品读图；按剩余秒数收敛，不为轻微警告反复重绘。
以下是实际加载的 SKILL.md：
"""

# Only passive local media from this session is available to generated markup.
CSP = ("<meta charset=utf-8><meta http-equiv=\"Content-Security-Policy\" "
       "content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
       "font-src data:; base-uri 'none'; form-action 'none'; object-src 'none'\">")
MEDIA = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
         ".webp": "image/webp", ".woff2": "font/woff2", ".ttf": "font/ttf", ".otf": "font/otf"}


def asset(work, name, output=False):
    if not isinstance(name, str) or not re.fullmatch(r"(?:fixtures/|fonts/)?[\w .-]{1,120}", name):
        raise ValueError("invalid relative asset")
    p = (work / name).resolve()
    if not p.is_relative_to(work.resolve()) or p.suffix.lower() not in MEDIA:
        raise ValueError("invalid media")
    if output and (p.exists() or "/" in name or name.startswith(("poster", "draft", "candidate"))
                   or p.suffix.lower() not in (".png", ".jpg")):
        raise ValueError("use a new png or jpg name")
    if not output and (not p.is_file() or p.stat().st_size > 32_000_000):
        raise ValueError("missing asset")
    return p


def encoded(data, mime):
    return "data:" + mime + ";base64," + binascii.b2a_base64(data, newline=False).decode("ascii")


def assemble(work, html, fonts):
    if not re.search(r"\bposter-canvas\b", html) or len(html) > 180_000:
        raise ValueError("invalid canvas")
    if re.search(r"<\s*(?:script|iframe|frame|object|embed|base|link|form|video|audio)\b"
                 r"|http-equiv|@import|(?:file|javascript):|\b(?:srcset|on\w+)\s*=", html, re.I):
        raise ValueError("active markup")
    if fonts and "@font-face" not in html:
        html = "<style>" + fonts + "</style>" + html
    used = set()
    cache = {}

    def inline(match):
        url = match["value"]
        if url.startswith(("#", "data:")):
            return match[0]
        name = url.removeprefix("./")
        if name not in cache:
            p = asset(work, name)
            used.add(name)
            cache[name] = encoded(p.read_bytes(), MEDIA[p.suffix.lower()])
        return match["prefix"] + '"' + cache[name] + '"'

    html = re.sub(r"""(?P<prefix>\bsrc\s*=\s*|\burl\(\s*)(?P<q>["']?)(?P<value>[^"')<>]+?)(?P=q)(?=[\s)>/]|$)""",
                  inline, html, flags=re.I)
    return "<!doctype html>" + CSP + "<!-- assets: " + ", ".join(sorted(used)) + " -->" + html


def run_cli(work, script, argv, seconds):
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "USERPROFILE", "HOME", "TEMP", "TMP", "TMPDIR",
                            "LOCALAPPDATA", "APPDATA", "LANG", "PLAYWRIGHT_CHROMIUM_PATH", "PLAYWRIGHT_BROWSERS_PATH",
                            "LD_LIBRARY_PATH", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "PROGRAMFILES"}}
    env["PYTHONUTF8"] = "1"
    try:
        result = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *argv], cwd=work,
                                env=env, capture_output=True, timeout=seconds, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise Stop("TOOL_TIMEOUT") from None
    if result.returncode and script != "render_and_inspect.py":
        raise ValueError("invalid tool arguments")
    return result.stdout.decode("utf-8").strip()


class Session:
    def __init__(self, work, opts, case):
        self.work, self.opts, self.case = work, opts, case
        work.mkdir(parents=True)
        self.skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.messages = [{"role": "system", "content": HOST + self.skill}]
        self.start = self.round_start = clock()
        self.wait = self.round_wait = 0
        self.draft = self.fonts = ""
        self.candidate = None
        self.confirmed = False
        self.rev = 0
        self.stats = dict(case_id=case["case_id"], turns=0, renders=0, tool_calls=0,
                          verified_turns=0, delivered=False, clarified=False,
                          feedback_mode="auto" if opts.auto_confirm else "interactive",
                          route="canvas", thinking=opts.thinking, preferred_snapshot=SNAPSHOT,
                          endpoint="offline",
                          skill_sha256=hashlib.sha256(self.skill.encode()).hexdigest(),
                          events=[], rounds=[], prompt_tokens=0, completion_tokens=0)

    def elapsed(self):
        return clock() - self.round_start - self.round_wait

    def budget(self):
        left = self.opts.seconds - self.elapsed()
        if left <= 0:
            raise Stop("TIME_BUDGET")
        return left

    def record(self, action, start, **info):
        event = dict(action=action, duration_ms=round((clock()-start)*1000),
                     offset_ms=round((start-self.start)*1000), **info)
        self.stats["events"].append(event)
        self.flush()

    def flush(self):
        wall = clock() - self.start
        self.stats.update(elapsed_sec=round(wall-self.wait, 3), wall_ms=round(wall*1000),
                          await_user_ms=round(self.wait*1000), active_ms=round((wall-self.wait)*1000))
        save(self.work / "telemetry.json", self.stats)

    def canvas(self, cmd, raw_args):
        args = json.loads(raw_args)
        if not isinstance(args, list) or len(args) > 32 or any(
                not isinstance(a, str) or len(a) > 16000 or "\0" in a for a in args):
            raise ValueError
        # Exact options; no argparse abbreviations, paths in --data or free-form output flags.
        pos, values, switches = {
            "list-recipes": (0, ["--get"], []),
            "list-heroes": (0, ["--scenario"], []),
            "mood-palette": (int("--list" not in args), [], ["--list"]),
            "font-css": (0, [], []), "brand": (1, [], ["--dark"]),
            "qrcode": (1, [], []), "palette": (1, ["--mode"], []),
            "portrait-cutout": (2, [], []), "clean-image": (2, [], ["--white-bg"]),
            "gen-hero": (1, ["--style", "--aspect", "--mood", "--safe-zone", "--seed"], []),
            "chart": (0, ["--type", "--data", "--title", "--unit", "--center-value", "--mood", "--uid"], []),
        }[cmd]
        if "--copy-sheet" in args:
            j = args.index("--copy-sheet")
            del args[j:j+2]
        if len(args) < pos or any(v.startswith("-") for v in args[:pos]):
            raise ValueError
        i = pos
        while i < len(args):
            flag = args[i]
            i += 1
            if flag in switches:
                continue
            if flag not in values or i == len(args) or args[i].startswith("-"):
                raise ValueError
            val = args[i]
            i += 1
            if flag == "--scenario" and not re.fullmatch(r"0[1-8]_[a-z_]+", val):
                raise ValueError
            if flag == "--aspect" and val not in ("9:16", "3:4", "16:9", "1:1", "2.35:1"):
                raise ValueError
            if flag == "--data":
                items = json.loads(val)
                if not isinstance(items, list) or not 1 <= len(items) <= 32:
                    raise ValueError
            if flag == "--uid" and not re.fullmatch(r"\w+", val):
                raise ValueError
        if cmd == "list-heroes" and "--scenario" not in args:
            return {"scenarios": sorted(p.name for p in (ROOT/"assets/curated_heroes").glob("0[1-8]_*") if p.is_dir())}
        if cmd in ("list-recipes", "list-heroes") or "--list" in args:
            args += ["--copy-sheet", "."]
        if cmd in ("portrait-cutout", "clean-image", "palette"):
            asset(self.work, args[0])
        if cmd in ("portrait-cutout", "clean-image", "gen-hero"):
            asset(self.work, args[pos-1], output=True)
        raw = run_cli(self.work, "canvas_tools.py", [cmd, *args], min(20, self.budget()))
        if cmd == "font-css":
            fonts = ROOT / "assets/fonts"
            (self.work/"fonts").mkdir(exist_ok=True)
            for f in fonts.iterdir():
                if f.is_file() and f.as_uri() in raw and f.suffix in MEDIA:
                    shutil.copyfile(f, self.work/"fonts"/f.name)
                    raw = raw.replace(f.as_uri(), "fonts/" + f.name)
            self.fonts = raw
            return {"auto_inject": True, "variables": raw[raw.rfind(":root"):]}
        if cmd in ("chart", "qrcode") or "--get" in args:
            return {"content": raw}
        data = json.loads(raw)
        if cmd == "list-heroes":
            for row in data["heroes"]:
                f = Path(row["path"]).resolve()
                if not f.is_relative_to(ROOT/"assets/curated_heroes"):
                    raise ValueError
                name = row["id"] + f.suffix
                shutil.copyfile(f, self.work/name)
                row["path"] = name
        if "sheet_path" in data:
            data["sheet_path"] = Path(data["sheet_path"]).name
        for entry in data.get("recipes", []):
            entry.pop("path", None)
        # Remove absolute paths from the response to the model.
        for k in ("uri", "output", "hero_uri", "input", "path", "source", "output_uri"):
            data.pop(k, None)
        if cmd in ("portrait-cutout", "clean-image", "gen-hero"):
            data["asset"] = args[pos-1]
        return data

    def inspect(self):
        if not self.confirmed or not self.draft or self.renders >= 3:
            raise ValueError("need confirmed design, draft or remaining renders")
        html = assemble(self.work, self.draft, self.fonts)
        self.rev += 1
        self.renders += 1
        self.stats["renders"] += 1
        self.candidate = None
        self.checked = False
        draft = self.work/f"draft_v{self.rev}.html"
        png = self.work/f"candidate_{self.rev}.png"
        draft.write_text(html, encoding="utf-8")
        result = json.loads(run_cli(self.work, "render_and_inspect.py",
                                   [draft.name, png.name, "--scale", "2", "--jpg", "--auto-long"],
                                   min(self.budget(), 60)))
        save(self.work/f"dom_{self.rev}.json", result)
        if result.get("pass") and png.exists() and result.get("jpgPath") and not result.get("externalUrlsBlocked"):
            self.candidate = (draft, png, result)
            self.current.setdefault("first_valid_ms", round(self.elapsed()*1000))
        return {k: result[k] for k in ("pass", "errorCount", "warnCount", "issues", "renderedText",
                                        "pngWidth", "pngHeight", "elapsedMs", "reason") if k in result}

    def image(self, name):
        from PIL import Image
        final = name == "poster_final.png"
        if final:
            if not self.candidate or self.looks >= 2:
                raise ValueError
            self.looks += 1
            self.checked = True
            f = self.candidate[1]
        else:
            if name.startswith(("candidate", "poster")) or self.previews >= 3:
                raise ValueError
            f = asset(self.work, name)
            self.previews += 1
        if self.opts.no_vision or self.case["case_id"].startswith("C23_"):
            if final:
                self.current["vision"] = "unavailable"
            return {"unavailable": True, "reason": "simulated_502" if not self.opts.no_vision else "disabled"}
        if self.case["case_id"].startswith("C24_") and final:
            self.current["vision"] = "simulated_advice"
            return {"simulated": True, "advice": "略微调整间距即可，未发现硬伤。"}
        with Image.open(f) as im:
            im.thumbnail((1280, 1600))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=90)
        self.pending.append((name, encoded(buf.getvalue(), "image/jpeg")))
        return {"image": name, "mode": "next_message"}

    def answer(self, text):
        print(re.sub(r"[\x00-\x1f\x7f]", " ", text)[:500], flush=True)
        started = clock()
        try:
            reply = input("答复 > ").strip()
        except EOFError:
            raise Stop("NEEDS_USER") from None
        delay = clock()-started
        self.wait += delay
        self.round_wait += delay
        if not reply:
            raise Stop("NEEDS_USER")
        return {"user_reply": reply}

    def invoke(self, name, a):
        if name == "canvas":
            return self.canvas(a["command"], a["args"])
        if name == "confirm_design":
            for file in ("recipes_sheet.jpg", "palettes_sheet.jpg"):
                if not (self.work/file).is_file():
                    return {"error": "先调用 list-recipes 与 mood-palette --list"}
                print(self.work/file)
            if self.opts.auto_confirm:
                answer = {"user_reply": "按推荐制作。", "simulated": True}
            else:
                answer = self.answer(a["recommendation"])
            self.confirmed = True
            self.current["picker_confirmed"] = True
            return answer
        if name == "clarify":
            if self.stats["renders"] or self.stats["clarified"]:
                raise ValueError
            self.stats["clarified"] = True
            if self.opts.auto_confirm:
                print("Clarification:", re.sub(r"[\x00-\x1f\x7f]", " ", a["question"])[:500])
                raise Stop("NEEDS_USER")
            return self.answer(a["question"])
        if name == "write_draft":
            old, new = a["old"], a["html"]
            if not self.confirmed or (old and self.draft.count(old) != 1):
                return {"error": "先选型，或检查被替换的片段在上一稿中是否唯一。"}
            self.draft = self.draft.replace(old, new, 1) if old else new
            self.candidate = None
            return {"saved": True, "bytes": len(self.draft.encode())}
        if name == "render_and_inspect":
            return self.inspect()
        if name == "read_image":
            return self.image(a["name"])
        if name == "text2img-drawer":
            return {"unavailable": True, "fallback": "list-heroes or gen-hero"}
        if name == "deliver":
            if not self.candidate:
                return {"error": "No passing candidate for this revision"}
            if not self.checked and self.looks < 2:
                return {"error": "先调用 read_image，name=poster_final.png"}
            self.budget()
            draft, png, result = self.candidate
            files = {"poster_final.png": png, "poster_final_share.jpg": self.work/Path(result["jpgPath"]).name,
                     "poster.html": draft, "poster.png": png}
            for dest, source in files.items():
                if not source.is_file():
                    raise Stop("MISSING_OUTPUT")
                shutil.copyfile(source, self.work/(dest+".pending"))
            self.budget()
            for dest in files:
                (self.work/(dest+".pending")).replace(self.work/dest)
            self.current.update(delivered=True, revision=self.rev, pngWidth=result["pngWidth"],
                                pngHeight=result["pngHeight"], registration="simulated_local")
            print("PNG", self.work/"poster_final.png", result["pngWidth"], result["pngHeight"])
            return {"registered": True}
        raise ValueError

    def run_round(self, client, prompt):
        self.round_start, self.round_wait = clock(), 0
        self.renders = self.looks = self.previews = 0
        self.checked = False
        self.candidate = None
        self.pending = []
        self.current = {"delivered": False, "vision": "not_called"}
        self.stats["rounds"].append(self.current)
        self.stats["delivered"] = False
        self.messages.append({"role": "user", "content": prompt})
        try:
            for turn in range(self.opts.max_turns):
                started = clock()
                self.stats["turns"] += 1
                with_images = bool(self.pending)
                if with_images:
                    content = [{"type": "text", "text": "工具 read_image 返回，按顺序查看：" +
                                ", ".join(n for n, _ in self.pending)}]
                    content.extend({"type": "image_url", "image_url": {"url": url}} for _, url in self.pending)
                    self.messages.append({"role": "user", "content": content})
                try:
                    msg, usage = client.chat(self.messages, TOOLS, min(self.budget(), 180))
                except Stop as exc:
                    self.record("model", started, status=str(exc))
                    if not with_images or str(exc) not in ("HTTP_400", "HTTP_422", "HTTP_502", "HTTP_503"):
                        raise
                    self.messages.pop()
                    self.messages.append({"role": "user", "content": "工具读图失败，按 Skill 降级。"})
                    if any(n == "poster_final.png" for n, _ in self.pending):
                        self.current["vision"] = "unavailable"
                    self.pending = []
                    continue
                api = isinstance(client, DeepSeek)
                if any(n == "poster_final.png" for n, _ in self.pending):
                    self.current["vision"] = "sent_to_verified_model" if api else "offline_replay"
                self.pending = []
                if api:
                    self.stats["verified_turns"] += 1
                    self.stats["evidence"] = client.evidence
                for metric in ("prompt_tokens", "completion_tokens"):
                    self.stats[metric] += int(usage.get(metric) or 0)
                self.record("model", started, status="ok", images=with_images,
                            prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"))
                self.budget()
                self.messages.append(msg)
                calls = msg.get("tool_calls") or []
                if not calls:
                    if turn and self.messages[-2].get("content") == "请用工具执行，完成时必须调用 deliver。":
                        raise Stop("NO_TOOL_CALLS")
                    self.messages.append({"role": "user", "content": "请用工具执行，完成时必须调用 deliver。"})
                    continue
                if len(calls) > 12:
                    raise Stop("TOO_MANY_CALLS")
                for call in calls:
                    started = clock()
                    self.budget()
                    func = call["function"]
                    name = func["name"]
                    self.stats["tool_calls"] += 1
                    label = name if name in SPECS else "unknown"
                    try:
                        a = json.loads(func["arguments"])
                        if name not in SPECS or not isinstance(a, dict) or set(a) != set(SPECS[name]) or not all(
                                isinstance(x, str) for x in a.values()):
                            raise ValueError
                        if name == "canvas" and re.fullmatch(r"[a-z-]{1,24}", a["command"]):
                            label += "." + a["command"]
                        if self.current["delivered"]:
                            reply = {"skipped": "already delivered"}
                        elif name == "deliver" and self.pending:
                            reply = {"error": "先查看读图结果再登记"}
                        else:
                            reply = self.invoke(name, a)
                    except (KeyError, OSError, ValueError, TypeError):
                        reply = {"error": "无效参数、资源缺失或渲染失败，请检查工具约束和相对路径。"}
                    except Stop as exc:
                        self.record(label, started, status=str(exc))
                        raise
                    status = ("error" if "error" in reply or reply.get("pass") is False
                              else "unavailable" if reply.get("unavailable") else "ok")
                    reply["seconds_left"] = max(0, int(self.opts.seconds-self.elapsed()))
                    payload = dump(reply)
                    self.record(label, started, status=status, bytes=len(payload.encode()))
                    self.messages.append({"role": "tool", "tool_call_id": call["id"], "content": payload})
                if self.current["delivered"]:
                    self.budget()
                    self.stats["delivered"] = True
                    return
            raise Stop("TURN_LIMIT")
        finally:
            elapsed = round(self.elapsed(), 3)
            self.current.update(active_sec=elapsed, renders=self.renders, vision_attempts=self.looks,
                                within_360=self.current["delivered"] and elapsed <= 360,
                                within_480=self.current["delivered"] and elapsed <= LIMIT)
            self.flush()

    def execute(self, client):
        if isinstance(client, DeepSeek):
            self.stats.update(source="api", snapshot=client.snapshot, evidence=client.evidence,
                              endpoint=client.provider,
                              returned_model="internal" if client.internal else client.response_name)
        else:
            self.stats.update(source="offline_replay", snapshot=None)
        try:
            for prompt in self.case["turns"]:
                for f in self.case["fixtures"]:
                    if f in prompt:
                        (self.work/"fixtures").mkdir(exist_ok=True)
                        shutil.copyfile(EVAL/"fixtures"/f, self.work/"fixtures"/f)
                self.run_round(client, prompt)
            status = "DELIVERED"
        except Stop as exc:
            status = str(exc)
        except Exception as exc:
            status = "HOST_" + type(exc).__name__
        self.stats["status"] = status
        self.flush()
        return status


def cases():
    return [json.loads(line) for line in (EVAL/"cases.jsonl").read_text(encoding="utf-8").splitlines() if line]


def options(argv=None):
    p = argparse.ArgumentParser(description="DeepSeek poster Skill test host (channel A)")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--probe", action="store_true", help="check model before sending any Skill content")
    mode.add_argument("--list", action="store_true", help="offline test case IDs")
    mode.add_argument("--case", action="append", help="one case ID or C01; repeat for batch")
    mode.add_argument("--prompt", help="synthetic task only; do not include sensitive information")
    provider = p.add_mutually_exclusive_group()
    provider.add_argument("--aliyun", action="store_true", help="Alibaba Cloud 1017 (default)")
    provider.add_argument("--internal", action="store_true", help="use dedicated POSTER_1017_* configuration")
    provider.add_argument("--public", action="store_true", help="DeepSeek public catalog, strict 1017 only")
    provider.add_argument("--allow-1214", action="store_true", help="use DeepSeek public API and allow Flash alias")
    p.add_argument("--auto-confirm", action="store_true", help="simulate acceptance of recommended design")
    p.add_argument("--no-vision", action="store_true", help="simulate unavailable read_image")
    p.add_argument("--seconds", type=int, default=LIMIT, choices=range(1, LIMIT+1), metavar="1..480")
    p.add_argument("--max-turns", type=int, default=15, choices=range(1, 31), metavar="1..30")
    p.add_argument("--thinking", choices=["enabled", "disabled", "default"], default="disabled")
    args = p.parse_args(argv)
    if args.prompt is not None and not args.prompt.strip():
        p.error("empty prompt")
    return args


def main(argv=None):
    args = options(argv)
    if args.list:
        for row in cases():
            print(row["case_id"], row["split"], len(row["turns"]))
        return 0
    selected = []
    for key in args.case or []:
        hits = [c for c in cases() if key in (c["case_id"], c["case_id"].split("_")[0])]
        if len(hits) != 1 or hits[0] in selected:
            raise Stop("INVALID_OR_DUPLICATE_CASE")
        selected.extend(hits)
    if args.prompt:
        selected.append({"case_id": "custom", "turns": [args.prompt], "fixtures": []})
    client = DeepSeek(args)
    client.probe()
    print("Provider:", client.provider, "Selected:", client.snapshot, "evidence:", client.evidence, flush=True)
    if args.probe:
        return 0
    out = ROOT / "workspace" / "deepseek" / client.snapshot / (time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    print("Run:", out, flush=True)
    failed = False
    for case in selected:
        s = Session(out/case["case_id"], args, case)
        status = s.execute(client)
        print(case["case_id"], status, s.stats["elapsed_sec"], "s", flush=True)
        expected_clarification = (status == "NEEDS_USER" and s.stats["clarified"]
                                  and case.get("gates", {}).get("must_clarify_before_render"))
        if status != "DELIVERED" and not expected_clarification:
            failed = True
        if status in ("RESPONSE_NOT_VERIFIED_1017", "VERSION_MISMATCH", "HTTP_401", "HTTP_403", "HTTP_429"):
            break
    return 2 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Stop as error:
        print("STOP:", error, file=sys.stderr)
        sys.exit(2)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("STOP:", type(error).__name__, file=sys.stderr)
        sys.exit(2)
