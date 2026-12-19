"""T00: Alibaba Cloud DeepSeek 1017 by default. Test host only, never ship in dist."""
from __future__ import annotations

import argparse
import binascii
from decimal import Decimal
import getpass
import hashlib
from html.parser import HTMLParser
import io
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "tests" / "eval_v2"
sys.path.insert(0, str(ROOT / "scripts"))
from canvas_facts import from_prompt, validate, ASPECT_PRESETS, compact, source_urls
from render_and_inspect import publish_revision, file_digest
from eval_v2.runtime import optional_fits, policy, union_ms
from procedural_graphics import chart_metadata
import poster_layout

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


def timing_report(tasks):
    """Whole task timings. A task with revisions is not a single-poster latency sample."""
    rows, samples = [], []
    for t in tasks:
        events = t["events"]
        row = {key: t.get(key) for key in (
            "case_id", "source", "status", "active_ms", "wall_ms", "await_user_ms",
            "first_candidate_ms", "first_valid_ms", "turns", "max_turns", "renders", "vision_status",
            "tool_roundtrips", "prompt_tokens", "completion_tokens", "vision_attempts", "registration_ms")}
        row["rounds"] = len(t["rounds"])
        row["model_ms"] = sum(e["active_ms"] for e in events if e["action"] == "model")
        row["render_and_inspect_ms"] = sum(e["active_ms"] for e in events if e["action"] == "render_and_inspect")
        row["task_to_delivery_ms"] = t["active_ms"] if t["status"] == "DELIVERED" and t["delivered"] else None
        rows.append(row)
        if row["task_to_delivery_ms"] is not None and row["rounds"] == 1 and row["source"] == "api":
            samples.append(row["active_ms"])
    return dict(tasks=rows, delivered_single_request=dict(
        count=len(samples), median_ms=statistics.median(samples) if samples else None,
        mean_ms=round(statistics.mean(samples), 1) if samples else None,
        min_ms=min(samples, default=None), max_ms=max(samples, default=None)))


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
              "properties": {key: (hint if isinstance(hint, dict) else {"type": "string", "description": hint}) for key, hint in fields.items()}}
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": schema}}


def chart_tool():
    # Native structured data avoids escaping JSON inside a JSON-encoded argument array.
    item = {"type": "object", "required": ["label", "value"], "additionalProperties": False,
            "properties": {k: {"type": "string"} for k in ("label", "value", "max", "sub", "id", "color")}}
    item["properties"]["value"]["description"] = "原始十进制字符串，保留末尾零，不含单位"
    item["properties"]["sub"]["description"] = "仅原文另有副注时填写，勿重复数值"
    fields = {"type": {"type": "string", "enum": ["bar", "kpi", "donut", "radar"],
                       "description": "独立进度环用 kpi，一次传全组。donut 仅用于同一总体的构成。"},
              "items": {"type": "array", "minItems": 1, "maxItems": 32, "items": item},
              "mode": {"type": "string", "enum": ["share", "count"], "description": "仅 donut，原始占比或计数"},
              **{k: {"type": "string"} for k in ("unit", "title", "center_value", "mood")}}
    fields["title"]["description"] = "会印在图内。使用外层卡片标题时省略此字段。"
    return {"type": "function", "function": {"name": "chart",
            "description": "每张图单独调用。submit_layout 自动放图，自由画布才需要把 embed 放入 HTML。",
            "parameters": {"type": "object", "properties": fields, "required": ["type", "items"],
                           "additionalProperties": False}}}


def prepare_assets_tool():
    # Mirror the existing CLI without asking the model to construct an argv list.
    ids = [f"{n:02d}" for n in range(1,13)]
    scenarios = sorted(p.name for p in (ROOT/"assets/curated_heroes").glob("0[1-8]_*") if p.is_dir())
    spec = tool("prepare_assets", "确认后一次准备范本、色板、字体、匹配底图，可同时生成网址二维码。必传 recipe、mood、scenario、aspect。附件自动取色，不传 sample、session、文件列表。",
                recipe={"type":"string","enum":ids}, mood={"type":"string","enum":ids},
                scenario={"type":"string","enum":scenarios},
                aspect={"type":"string","enum":list(ASPECT_PRESETS)},
                color_mode={"type":"string","enum":["hybrid","locked","photo"]},
                subject="可选，原文明确指定的主画面物象核心词，如建筑、山水、纸张，优先跨场景匹配",
                zone={"type":"string","enum":["left","right","top","bottom"]},
                hero="仅用户指定的会话相对路径或已选图库 ID",
                qr="仅用户提供的原始网址，图片二维码直接用 img")
    spec["function"]["parameters"]["required"]=["recipe","mood","scenario","aspect"]
    return spec


PREPARE_TOOL = prepare_assets_tool()
CHART_TOOL = chart_tool()
LAYOUT_TOOL = tool("submit_layout", "提交业务字段。程序选固定或模块版并自动渲染、读图。修改时重新传完整字段。",
                   title="原题，不含画幅", tag="原有活动类型或副题", person="姓名", role="职务",
                   items=dict(type="array",items=dict(type="string"),description="逐条岗位、规则或正文，已冻结议程省略"),
                   details=dict(type="array",items=dict(type="string"),description="日期地点、对象、费用、机构、联系方式等，逐条原文"),
                   qr_label="仅网址码用途", hero="可选，已备图库相对路径，附件和图表自动放置",
                   compact=dict(type="boolean",description="溢出才用紧凑结构"))
LAYOUT_TOOL["function"]["parameters"]["required"] = ["title"]
TOOLS = [
    LAYOUT_TOOL,
    tool("prepare_picker", "首次准备范本墙和色板墙，返回可选编号。"),
    PREPARE_TOOL,
    CHART_TOOL,
    tool("canvas", "执行 canvas_tools.py 的单个离线命令。工作目录为会话目录。"
         "list-recipes、mood-palette --list、list-heroes 自动复制速览图。"
         "图表优先用独立 chart 工具。gen-hero 首参数为新文件名 bg.png。portrait-cutout 只传原图和新 PNG 文件名两个参数。", command="仅子命令名",
         args={"type": "array", "items": {"type": "string"},
               "description": '参数数组，例如 ["--get","05"]，无参数传 []。'}),
    tool("confirm_design", "展示两张已复制的选型墙并等待用户选择。", recommendation="推荐编号与简要理由"),
    tool("clarify", "信息太模糊时一次性追问，不能猜事实。", question="所需的关键信息"),
    tool("submit_draft", "传静态 style 加 main 片段，不要 meta、link 或脚本。自动渲染、硬检。通过后自动调用 read_image，下一轮看图。", html="以 <style> 开头，仅 CSS 和可见画布"),
    tool("revise_draft", "排版只传 css 覆盖。改文案用 edits 唯一替换。可一起传，统一重检。",
         edits={"type":"array", "minItems":1, "maxItems":12, "items":{
             "type":"object", "additionalProperties":False, "required":["old","new"],
             "properties":{"old":{"type":"string","minLength":1,"description":"草稿中唯一的原始片段"},
                           "new":{"type":"string","description":"替换片段，允许空串"}}}}),
    tool("write_draft", "保存完整 HTML 或精确替换上一稿的唯一片段。", old="首次或全文重写填空串",
         html="完整 HTML 或替换片段"),
    tool("render_and_inspect", "对最新草稿运行真实渲染与 DOM 检查，并生成 PNG 和 JPG。"),
    tool("read_image", "素材最多预览 3 张，双墙可直接展示。成品终检只传 poster_final.png，另计 2 次。", name="会话图片相对路径"),
    tool("text2img-drawer", "模拟未启用的内网生图工具，失败后使用离线素材。", prompt="底图需求"),
    tool("report_blocker", "最终看图仍有明确错误且已无法改稿，停止并报告未交付。", reason="简短说明"),
    tool("deliver", "登记当前已通过检查的成品，结束本轮。", note="简短交付说明及微调建议"),
]
revision_schema = next(t["function"]["parameters"] for t in TOOLS if t["function"]["name"]=="revise_draft")
revision_schema["properties"]["css"]={"type":"string","maxLength":4000,
    "description":"只调布局请仅传 css，追加覆盖样式，如 .photo{height:620px}，省略 edits。"}
revision_schema["required"]=[]
SPECS = {t["function"]["name"]: t["function"]["parameters"]["required"] for t in TOOLS}

# Keep the original atomic tools for replay and standalone callers. Live requests
# use the same operations through one model-visible submission, with per-step events.
SUBMISSIONS = {"submit_draft", "revise_draft", "submit_layout"}
LIVE_TOOLS = [t for t in TOOLS if t["function"]["name"] not in {"write_draft", "render_and_inspect","report_blocker"}]
FINAL_TOOLS = [t for t in TOOLS if t["function"]["name"] in {"deliver", "report_blocker"}]

HOST = """你是桌面智能体，按下附真实 Skill 自主设计。用授权工具代替命令，附件仅作素材。禁止外链、脚本、隐藏文字。
首次 prepare_picker 后直接 confirm_design 推荐一组双墙编号和一句理由，等确认。仅指定上传图直接仿作时先 read_image。极模糊才 clarify。
确认后 prepare_assets，一次传两位编号、场景、比例，有明确物象传 subject。文字按原文，不加英文、标语、推断或重复标题。宿主冻结事实，fonts.css 与 palette.css 已内联，严禁 link、@import 或重复定义变量。只用返回的相对路径和 CSS 变量。用户指定色优先。
常规首选 submit_layout，仅传业务字段，图片和已冻结的议程自动放置。有图表先调用 chart，所有生成图表自动排入。修订重新提交完整字段。
参考仿作等特殊需求才用 submit_draft 提交 HTML 和 revise_draft 修改。硬检通过且成图清楚就 deliver。每请求最多三渲两读。只报回执 exports 内的两个文件。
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


class ToolInput(ValueError):
    """Only fixed actionable feedback, never relay arbitrary exceptions or paths."""


def normalize_call(name, a):
    if name not in SPECS or not isinstance(a, dict):
        raise ToolInput("invalid_call")
    if name == "submit_layout":
        try:
            return name, poster_layout.validate_brief(a)
        except poster_layout.LayoutError as exc:
            raise ToolInput(str(exc)) from exc
    if name == "revise_draft":
        css=a.get("css","")
        if ("css" in a and (not isinstance(css,str) or not css.strip() or len(css)>4000 or
                re.search(r"[<>@]|(?:url|image-set|expression)\s*\(|(?:^|[;{])\s*content\s*:",css,re.I))):
            raise ToolInput("css 只传局部样式覆盖，禁止标签、导入、伪元素文案或外部素材。")
        edits = a.get("edits",[])
        if (set(a)-{"edits","css"} or not isinstance(edits,list) or len(edits)>12 or not (css or edits) or
                any(not isinstance(e,dict) or set(e) != {"old","new"} or
                    not all(isinstance(v,str) for v in e.values()) or not e["old"] for e in edits)):
            raise ToolInput("edits 需含 1–12 个 old 和 new 字符串对，old 不为空。")
        return name, a
    if name == "prepare_picker" and not a:
        return "canvas", {"command":"prepare","args":["picker"]}
    if name == "prepare_assets":
        fields = PREPARE_TOOL["function"]["parameters"]["properties"]
        missing = [k for k in SPECS[name] if k not in a]
        if missing or set(a)-set(fields):
            reason = "请补齐 "+", ".join(missing) if missing else "请去掉额外参数"
            raise ToolInput(reason+"。必传 recipe、mood、scenario、aspect，可选 subject、zone、hero、qr。附件自动取色，不传 sample 或 session。")
        args = ["assets"]
        for key, spec in fields.items():
            value = a.get(key)
            if key in ("mood","recipe") and re.fullmatch(r"[1-9]",str(value)):
                value = "0"+str(value)
            if not value and key not in SPECS[name]:
                continue
            if not isinstance(value,str) or not value or value.startswith("-") or (
                    "enum" in spec and value not in spec["enum"]):
                raise ToolInput(f"请按 prepare_assets 字段定义修正 {key}。")
            args.extend(["--"+key.replace("_","-"),value])
        return "canvas", {"command":"prepare","args":args}
    if name == "chart":
        schema = CHART_TOOL["function"]["parameters"]
        if not set(SPECS[name]) <= set(a) <= set(schema["properties"]) or not isinstance(a["items"], list):
            raise ToolInput("chart 需要 type 和 items 数组，每项含 label、value")
        args = ["--type", a["type"], "--data", dump(a["items"])]
        for key in ("unit", "mode", "title", "center_value", "mood"):
            if key in a:
                args.extend(["--" + key.replace("_", "-"), a[key]])
        return "canvas", {"command": "chart", "args": args}
    if set(a) != set(SPECS[name]) or not all(isinstance(v, str) or (
            name == "canvas" and k == "args" and isinstance(v, list)) for k,v in a.items()):
        raise ToolInput("请按工具定义填写参数。canvas 的 command 为子命令名，args 为字符串数组。")
    return name, a


def embed_qr(html, svg):
    """Insert only the generated code, retaining the model's layout wrapper."""
    slot = re.compile(r"""(<div\b[^>]*?\sdata-qr(?=\s|=|>)[^>]*>)\s*(</div\s*>)""",re.I)
    if not svg or len(slot.findall(html))!=1:
        raise ToolInput('使用 prepare_assets 的 qr 字段或 qrcode 生成一次，再插入 <div data-qr></div>。')
    return slot.sub(lambda m: m[1]+svg+m[2],html)


def design_brief(data,tones,facts):
    """Keep geometry and real filenames together. Full materials stay on disk."""
    brief={k:v for k,v in data.items() if k in {
        "canvas","colors","color_mode","mood","embed","verbatim","labels","usage","fallback",
        "subject_matches","preview_ids","unsampled","fallback_color","error"}}
    keyed={r["path"]:r for r in data["heroes"]}
    ideas={v["id"]:v["idea"] for v in data.get("directions",[])}
    brief["tones"]=[]
    for tone in tones.values():
        path=tone["path"]
        hero=keyed.get(path)
        item={k:tone[k] for k in ("id","path","ratio","accent")}
        if hero:
            item.update({k:hero[k] for k in ("style","match","size") if k in hero})
            if "position" in hero:
                item["object-position"]=" ".join(f"{v:.0%}" for v in hero["position"])
        if tone["id"] in ideas and (not hero or not brief.get("subject_matches") or hero.get("match")=="direct"):
            item["idea"]=ideas[tone["id"]]
        brief["tones"].append(item)
    if not tones:
        brief["heroes"]=data["heroes"]
    if len(data.get("subject_matches",[]))==1:
        brief["tones"]=[t for t in brief["tones"] if t["path"] in data["subject_matches"] or t["path"] in facts.get("required_assets",[])]
    # Return only the parts that must stay paired. The model chooses the
    # arrangement, order, scales and style, without retyping filenames or IDs.
    groups=facts.get("required_groups",[])
    if groups and len(groups)<=12 and all(g.get("exact") for g in groups):
        from html import escape
        brief["rows"]=['<div data-fact-group="'+escape(g["id"])+'">'+
            ''.join('<span>'+escape(v)+'</span>' for v in g["keep"])+'</div>' for g in groups]
        brief["usage"]+="按顺序复用rows，时间和内容放在同一个父元素内，属性仅标父元素。"
    if brief.get("labels"):
        from html import escape
        brief["figures"]=[f'<figure data-asset-group="{escape(link["id"])}">'
            f'<img src="{escape(path)}" style="object-fit:contain">'
            f'<figcaption>{escape(link["label"])}</figcaption></figure>'
            for path,link in brief.pop("labels").items()]
    brief["start"]='<style>/* 自由排版 */</style><main class="poster-canvas"><h1>原题</h1>…</main>'
    if facts.get("organizer"):
        brief["usage"]+="主办方按原文仅一次。"
    if facts.get("progress_values"):
        brief["progress_values"]=facts["progress_values"]
    if facts.get("bar_values"):
        brief["bar_values"]=facts["bar_values"]
    return brief


def design_review(report):
    """Keep editorial suggestions separate from hard failures and optional on a tight budget."""
    feedback = []
    warnings = {w["type"] for name in ("designWarnings","issues") for w in report.get(name, [])}
    if ("INTERNAL_WHITESPACE" in warnings and report.get("largestGap",0) > .30*report.get("canvasHeight",1920)
            or "LAYOUT_IMBALANCE" in warnings):
        feedback.append("核实大面积空洞，若无主体请将空白均分到标题下与底部，放大主体，避免把所有内容挤到顶端，不得补写内容")
    if "ISOLATED_FOOTER" in warnings:
        feedback.append("检查末栏是否孤立。若确有问题，先放大照片或调整各组间距维持整体占高，不要把中间空白移到底部")
    if "TITLE_ORPHAN" in warnings:
        feedback.append("标题末行只剩一个字，若非刻意竖排请按完整词组重新断行")
    if "REPEATED_SHORT_COPY" in warnings:
        feedback.append("若眉题和标题重复，删除重复短标，保留标题与必要场次信息")
    if "FLAT_TYPE_SCALE" in warnings:
        feedback.append("若标题层级太弱，拉开标题与内文字号或字重，勿缩小正文")
    if "FAINT_HERO" in warnings:
        feedback.append("若取色图几乎看不见，请保留图像清晰的一侧，只在字后局部遮罩，避免整张平铺叠白")
    if "REPEATED_SCAN_COPY" in warnings:
        feedback.insert(0,"同一码只写一次扫码用途，删除重复说明")
    if "PHOTO_CROP" in warnings:
        feedback.append("照片裁去过半，若主体残缺，把容器调为接近原图比例，实物用 contain")
    if "PHOTO_OVERLAP" in warnings:
        feedback.append("核对实物主体与说明是否被人物遮挡，改为独立行或两列网格，不要绝对定位叠放")
    if "REPEATED_CHART_LABELS" in warnings:
        feedback.append("去除与图例相同的一组标签，保留图表和标题，压缩图表上下内边距")
    if "DUPLICATE_CHART_TITLE" in warnings:
        feedback.append("删除与内嵌图表标题相同的外层文案，保留 embed")
    if "SIDE_VOID" in warnings:
        feedback.append("检查空侧是否刻意，拥挤时移动标题或照片")
    if "LOW_FRAME_FILL" in warnings:
        feedback.append("实物空边较宽，图框靠近原图比例并保持 contain")
    hint=report.get("composition",{}).get("balanceHint")
    if hint:
        feedback=[hint]+[v for v in feedback if "空洞" not in v and "末栏" not in v]
    return "。".join(feedback[:2])


def partial_share_conflict(info, prompts):
    """Do not confuse a named subset of a whole with independent progress targets."""
    if info["actual_type"] == "bar" or info["unit"] not in ("%", "％"):
        return False
    for prompt in reversed(prompts):
        for clause in re.split(r"[。;；!?！？\n]", compact(prompt)):
            if not re.search(r"部分.{0,20}(?:占比|份额)|(?:占比|份额).{0,10}不完整", clause):
                continue
            if re.search(r"进度环|完成率|达成率", clause):
                continue
            if any(re.search(re.escape(compact(row["label"])) + r"[:为]?\d+(?:\.\d+)?%", clause)
                   for row in info["source"]):
                return True
    return False


def chart_unit_conflict(info, prompts):
    """Only block a directly contradicted source unit. Counts may have derived shares."""
    if info["unit"] not in ("%", "％"):
        return False
    source=compact(" ".join(prompts))
    if info["actual_type"]=="kpi" and "%" not in source and re.search(r"\d+元",source):
        if not re.search(r"进度|完成率|百分比|占比|目标",source):
            return True
    for row in info["source"]:
        label=compact(row["label"])
        if not label:
            continue
        matches=re.findall(re.escape(label)+r"[:为]?([+-]?\d+(?:\.\d+)?)(人|元|件|次|个|条|票|台|份|辆|万元|%)",source)
        units={u for v,u in matches if Decimal(v)==Decimal(row["value"])}
        if units and "%" not in units:
            return True
    return False


MEDIA_REFERENCE = re.compile(r"""(?P<prefix>\bsrc\s*=\s*|\burl\(\s*)(?P<q>["']?)(?P<value>[^"')<>]+?)(?P=q)(?=[\s)>/]|$)""", re.I)


def drop_injected_refs(markup, names):
    """Only discard redundant references to styles already injected by the host.
    No paths are read, no external URLs or custom imports are resolved."""
    for name in names:
        href=r"(?:\./)?"+re.escape(name)
        quoted=rf"""(?:"{href}"|'{href}')"""
        attribute=rf"href\s*=\s*{quoted}"
        rel=r"""rel\s*=\s*(?:"stylesheet"|'stylesheet')"""
        markup=re.sub(rf"<link\s+(?:{attribute}\s+{rel}|{rel}\s+{attribute})\s*/?>","",markup)
        rule=rf"@import\s+(?:url\(\s*(?:{quoted}|{href})\s*\)|{quoted})\s*;"
        markup=re.sub(r"(<style\b[^>]*>)(.*?)(</style\s*>)",
                      lambda m:m[1]+re.sub(rule,"",m[2])+m[3],markup,flags=re.S)
    return markup


def assemble(work, html, fonts, charts=None, selected=None):
    if not re.search(r"\bposter-canvas\b", html) or len(html) > 180_000:
        raise ToolInput("根元素必须含 class=poster-canvas，完整稿不超过 180000 字符。")
    if re.search(r"<\s*(?:script|iframe|frame|object|embed|base|link|form|video|audio)\b"
                 r"|http-equiv|@import|(?:file|javascript):|\b(?:srcset|on\w+)\s*=", html, re.I):
        raise ToolInput("禁止脚本、事件、http-equiv、外链。用 revise_draft 删除对应标签或属性，不要再重写。")
    # A frequent model typo is a lone .h1 rule paired with a bare <h1>.
    # Only connect an otherwise orphaned class. Keep authored selectors intact.
    if (html.lower().count("<h1")==1 and re.search(r"(?i)<h1\s*>",html)
            and re.search(r"\.h1\s*\{[^}]*font-size\s*:",html)
            and not re.search(r"(?<![.\w-])h1\s*\{|class\s*=\s*[\"'][^\"']*\bh1\b",html,re.I)):
        html = re.sub(r"<h1\s*>",'<h1 class="h1">',html,count=1,flags=re.I)
    if fonts and "@font-face" not in html:
        html = "<style>" + fonts + "</style>" + html
    # Resolve only trusted, session-local SVGs. Never read a path from a chart tag.
    inserted = set()
    if charts and re.search(r"<circle\b[^>]*stroke-dasharray|conic-gradient\s*\(", html, re.I):
        raise ToolInput("禁止重画进度或扇区，删除手写图形，原样使用 chart 返回的 embed。")

    def chart_slot(match):
        key = match[1]
        if not charts or key not in charts or key in inserted:
            raise ToolInput("图表引用不存在或重复，请使用本会话各自的 embed。")
        inserted.add(key)
        # A flex item with an auto-width SVG otherwise shrinks to 300 CSS px.
        return f'<div data-chart="{key}" style="width:100%;min-width:0">{charts[key]}</div>'

    html = re.sub(r"""<div\s+data-chart=["'](chart_[0-9]+)["']\s*>\s*</div>""", chart_slot, html)
    if len(re.findall(r"\bdata-chart\s*=", html)) != len(inserted):
        raise ToolInput("请原样插入返回的 embed，样式写在外层容器。")
    if selected is not None:
        selected.update(inserted)
    used = set()
    cache = {}

    def inline(match):
        url = match["value"]
        if url.startswith(("#", "data:")):
            return match[0]
        name = url.removeprefix("./")
        if name not in cache:
            try:
                p = asset(work, name)
            except ValueError as exc:
                raise ToolInput("图片地址无效。仅使用 heroes.path、附件原路径或已生成文件名，删除范本占位符和外链。") from exc
            used.add(name)
            cache[name] = encoded(p.read_bytes(), MEDIA[p.suffix.lower()])
        return match["prefix"] + '"' + cache[name] + '"'

    html = MEDIA_REFERENCE.sub(inline, html)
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
    if result.returncode == 2 and script == "canvas_tools.py" and argv[:1] == ["chart"]:
        error = result.stderr.decode("utf-8").strip().splitlines()
        if error and error[-1].startswith('{"error": "INVALID_CHART_DATA"'):
            return error[-1]
    if result.returncode and script != "render_and_inspect.py":
        raise ValueError("invalid tool arguments")
    return result.stdout.decode("utf-8").strip()


def restore_percent_precision(items, required):
    """Only restore unambiguous trailing zeros. Never change the number or its sign."""
    by_value = {}
    for token in required:
        if re.fullmatch(r"[+-]?\d+(?:\.\d+)?%", token):
            by_value.setdefault(Decimal(token[:-1]), set()).add(token[:-1])
    restored = 0
    for row in items:
        if not isinstance(row, dict):
            continue
        value = str(row.get("value", ""))
        if not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", value):
            continue
        matches = by_value.get(Decimal(value), set())
        if len(matches) == 1 and value not in matches:
            source = next(iter(matches))
            if source.split(".")[0] == value.split(".")[0]:
                row["value"] = source
                restored += 1
    return restored


def canvas_trace(a):
    """Keep argument structure, never private values, in local traces."""
    if not isinstance(a, dict):
        return {"args_kind": "invalid_call"}
    args = a.get("args")
    kind = type(args).__name__
    if isinstance(args, str):
        try:
            args = json.loads(args)
            kind += "_" + type(args).__name__
        except ValueError:
            return {"args_kind": "invalid_json"}
    info = {"args_kind": kind}
    if isinstance(args, list):
        if a.get("command")=="prepare":
            info["phase"]=args[0] if args and args[0] in ("picker","assets") else "missing"
            flags={"--mood","--recipe","--hero","--scenario","--aspect","--zone","--subject","--color-mode","--qr","--session"}
            info["flags"]=[v for v in args if isinstance(v,str) and v in flags]
        info["argc"] = len(args)
        info["non_strings"] = [i for i,x in enumerate(args) if not isinstance(x, str)]
        if "--data" in args and args.index("--data")+1 < len(args):
            raw = args[args.index("--data")+1]
            try:
                parsed = json.loads(raw) if isinstance(raw, str) else raw
                info["data_kind"] = type(parsed).__name__
                if isinstance(parsed, list):
                    info["data_count"] = len(parsed)
            except ValueError:
                info["data_kind"] = "invalid_json"
    return info


def register(work, deadline=None):
    """Retry only previously checked bytes. No model, CLI or rendering here."""
    plan = json.loads((work/"registration.json").read_text(encoding="utf-8"))
    rev = plan["revision"]
    files = [work/f"draft_v{rev}.html",work/f"candidate_{rev}.png",work/f"candidate_{rev}_share.jpg"]
    if not plan["hard_pass"] or [file_digest(f) for f in files]!=plan["digests"]:
        raise ValueError("REGISTRATION_INPUT_CHANGED")
    state = work/f"state_v{rev}.json"
    return publish_revision(work,plan["task"],rev,plan["base_revision"],*files,
                            extra={work/"poster.png":files[1], work/"poster_state.json":state},
                            title=plan.get("title",""), deadline=deadline)


class CanvasTone(HTMLParser):
    key = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "poster-canvas" in (attrs.get("class") or "").split():
            self.key = attrs.get("data-tone")
            self.style = attrs.get("style") or ""


class Session:
    def __init__(self, work, opts, case):
        self.start = self.round_start = clock()
        self.work, self.opts, self.case = work, opts, case
        work.mkdir(parents=True)
        self.skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.messages = [{"role": "system", "content": HOST + self.skill}]
        self.wait = self.round_wait = 0
        self.waits = []
        self.failed = set()
        self.allowed_urls=set()
        self.source_prompts=[]
        self.confirmation=""
        self.base = 0
        self.task = uuid.uuid4().hex
        self.current = {}
        self.selection = {}
        self.layout_heroes = []
        self.tones = {}
        self.previewed = set()
        self.generated = {}
        self.palette = None
        self.qr = ""
        self.original = None
        self.references = set()
        self.rollback = False
        self.draft = self.fonts = ""
        self.charts = {}
        self.palette_css = ""
        self.chart_series = {}
        self.facts = {}
        self.first_facts = None
        self.derivatives = {}
        self.candidate = None
        self.confirmed = False
        self.rev = 0
        complex_case = bool(case.get("fixtures") or re.search("图表|进度环|多场|参考图|占比|雷达图",case["turns"][0])
                            or case.get("quadrant","").startswith("Q2"))
        self.stats = dict(task_id=self.task, runtime=sys.platform, cold=None, resource_tier=None, queue_ms=None,
                          first_byte_ms=None, preview_count=0, generation_count=0, tool_roundtrips=0,
                          cohort="complex" if complex_case else "standard", case_id=case["case_id"], turns=0, renders=0, tool_calls=0,
                          verified_turns=0, max_turns=opts.max_turns, delivered=False, clarified=False,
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

    def timeout(self, cap, reserve=25):
        remaining = self.budget()-reserve
        if remaining<=0:
            raise Stop("INSUFFICIENT_BUDGET")
        return min(cap,remaining)

    def record(self, action, start, **info):
        offset = round((start-self.start)*1000)
        end = round((clock()-self.start)*1000)
        events = self.stats["events"]
        status = info.get("status","ok")
        waited=union_ms([(max(a,offset),min(b,end)) for a,b in self.waits if min(b,end)>max(a,offset)])
        event = dict(action=action, task_id=self.task, duration_ms=end-offset, offset_ms=offset,
                     active_ms=end-offset-waited,
                     end_ms=end, attempt=1+sum(e["action"]==action for e in events),
                     error_code=None if status=="ok" else info.get("code",status), **info)
        events.append(event)
        self.flush()

    def flush(self):
        wall = round((clock()-self.start)*1000)
        waited = union_ms(self.waits)
        current = (self.stats["rounds"] or [{}])[-1]
        self.stats.update(elapsed_sec=round((wall-waited)/1000,3), wall_ms=wall,
                          await_user_ms=waited, active_ms=wall-waited, render_count=self.stats["renders"],
                          vision_status=current.get("vision"), registration=current.get("registration"),
                          vision_attempts=sum(r.get("vision_attempts",0) for r in self.stats["rounds"]),
                          hard_pass=current.get("hard_pass",False), revision=current.get("revision"),
                          registration_ms=current.get("registration_ms"))
        save(self.work / "telemetry.json", self.stats)

    def set_palette(self, mood, css):
        if self.palette==mood and self.palette_css==css:
            return
        refreshed = {}
        for name,(cmd,argv) in self.generated.items():
            args = list(argv)
            if "--mood" in args:
                args[args.index("--mood")+1]=mood
            else:
                args += ["--mood",mood]
            if cmd=="gen-hero":
                args[0]="skin_"+uuid.uuid4().hex+".png"
            value = run_cli(self.work,"canvas_tools.py",[cmd,*args],self.timeout(20))
            if cmd=="chart" and chart_metadata(value)["source"]!=chart_metadata(self.charts[name])["source"]:
                raise ToolInput("RECOLOR_CHANGED_DATA")
            refreshed[name]=(cmd,args,value)
        for name,(cmd,args,value) in refreshed.items():
            if cmd=="chart":
                self.charts[name]=value
                (self.work/(name+".svg")).write_text(value,encoding="utf-8")
            else:
                (self.work/args[0]).replace(self.work/name)
                args[0]=name
            self.generated[name]=(cmd,args)
        self.palette,self.palette_css=mood,css
        self.candidate=None

    def load_fonts(self, raw):
        (self.work/"fonts").mkdir(exist_ok=True)
        for f in (ROOT/"assets/fonts").iterdir():
            if f.is_file() and f.as_uri() in raw and f.suffix in MEDIA:
                shutil.copyfile(f, self.work/"fonts"/f.name)
                raw = raw.replace(f.as_uri(), "fonts/" + f.name)
        self.fonts = raw
        return {"auto_inject": True, "variables": raw[raw.rfind(":root"):]}

    def canvas(self, cmd, raw_args):
        args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        if isinstance(args, list):
            args = args.copy()
        if not isinstance(args, list) or len(args) > 32 or any(
                not isinstance(a, str) or len(a) > 16000 or "\0" in a for a in args):
            raise ToolInput("args 必须是字符串数组，图表请直接调用 chart，传入 type 和 items。")
        # Compatibility with an omitted subcommand, never accept a model-supplied session path.
        if cmd=="prepare" and args and args[0] in ("--recipe","--scenario","--mood"):
            args.insert(0,"assets")
        # Exact options; no argparse abbreviations, paths in --data or free-form output flags.
        pos, values, switches = {
            "prepare": (1, ["--recipe","--scenario","--aspect","--zone","--subject","--color-mode","--mood","--hero","--qr"], []),
            "list-recipes": (0, ["--get"], []),
            "list-heroes": (0, ["--scenario"], []),
            "mood-palette": (int("--list" not in args), [], ["--list"]),
            "font-css": (0, [], []), "brand": (1, [], ["--dark"]),
            "qrcode": (1, [], []), "palette": (1, ["--mode"], []),
            "portrait-cutout": (2, [], []), "clean-image": (2, [], ["--white-bg"]),
            "gen-hero": (1, ["--style", "--aspect", "--mood", "--safe-zone", "--seed"], []),
            "chart": (0, ["--type", "--mode", "--data", "--title", "--unit", "--center-value", "--mood", "--uid"], []),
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
            if flag == "--color-mode" and val not in ("locked","photo","hybrid"):
                raise ToolInput("color_mode 只用 locked、photo 或 hybrid。")
            if flag == "--subject" and not re.fullmatch(r"[一-龥A-Za-z0-9]{1,16}",val):
                raise ToolInput("subject 只传一个简短物象名词，不需要时省略。")
            if flag == "--scenario" and not re.fullmatch(r"0[1-8]_[a-z_]+", val):
                raise ValueError
            if flag == "--aspect" and val not in ("9:16", "3:4", "16:9", "1:1", "2.35:1"):
                raise ValueError
            if flag == "--data":
                items = json.loads(val)
                if isinstance(items, dict):
                    items = items.get("items")
                if not isinstance(items, list) or not 1 <= len(items) <= 32:
                    raise ToolInput("图表请用 chart，items 为 1–32 项数组，每项含 label 和 value。")
            if flag == "--uid" and not re.fullmatch(r"\w+", val):
                raise ValueError
        if cmd=="list-heroes" and self.selection.get("candidates") and not self.draft:
            direct=[r["id"] for r in self.selection["candidates"] if r.get("match")=="direct"]
            if direct:
                return {"matched":direct,"usage":"优先使用已备素材。具体需换图可按新主题重新 prepare_assets。"}
        if cmd == "list-heroes" and "--scenario" not in args:
            return {"scenarios": sorted(p.name for p in (ROOT/"assets/curated_heroes").glob("0[1-8]_*") if p.is_dir())}
        restored = 0
        if cmd == "chart" and args.count("--data") == 1 and args.count("--unit") <= 1:
            unit = args[args.index("--unit")+1] if "--unit" in args else ("" if "count" in args else "%")
            if unit in ("%", "％"):
                index = args.index("--data")+1
                data = json.loads(args[index], parse_float=str)
                rows = data["items"] if isinstance(data, dict) else data
                restored = restore_percent_precision(rows, self.facts.get("required_text", []))
                if restored:
                    args[index] = dump(rows)
        if cmd in ("list-recipes", "list-heroes") or "--list" in args:
            args += ["--copy-sheet", "."]
        if cmd in ("portrait-cutout", "clean-image", "palette"):
            asset(self.work, args[0])
        if cmd in ("portrait-cutout", "clean-image", "gen-hero"):
            asset(self.work, args[pos-1], output=True)
        if (cmd=="qrcode" and args[0] not in self.allowed_urls) or (
                cmd=="prepare" and any(args[idx+1] not in self.allowed_urls
                                       for idx,flag in enumerate(args) if flag=="--qr")):
            raise ToolInput("二维码只允许用户提供的实际网址。上传原码直接用 img，勿重新生成。")
        if cmd=="prepare":
            if args[0]=="assets" and not self.confirmed:
                raise ToolInput("CONFIRM_FIRST")
            if args[0]=="picker" and len(args)!=1:
                raise ValueError
            if "--hero" in args:
                hero=args[args.index("--hero")+1]
                if not re.fullmatch(r"sc0[1-8]_\d{2}",hero):
                    asset(self.work,hero)
            if args[0]=="assets":
                if self.facts.get("aspect"):
                    if "--aspect" in args:
                        args[args.index("--aspect")+1]=self.facts["aspect"]
                    else:
                        args+=["--aspect",self.facts["aspect"]]
                brief = "。".join(self.source_prompts+[self.confirmation])
                picked = re.findall(r"(?:色板|配色|调色板)\s*(?:选|用|改为|为|编号|[:：])?\s*(0?[1-9]|1[0-2])(?!\d)",brief)
                if picked and "--mood" in args:
                    args[args.index("--mood")+1] = picked[-1].zfill(2)
                if "--color-mode" in args:
                    pos = args.index("--color-mode")
                    mode = args[pos+1]
                    del args[pos:pos+2]
                else:
                    mode = self.selection.get("color_mode","hybrid")
                if not self.draft and mode=="locked":
                    mode="hybrid"
                if picked or self.explicit_color() or re.search("品牌VI|品牌标准色",brief,re.I):
                    mode = "locked"
                elif re.search(r"随图|从.{0,8}取色|按.{0,8}(图片|照片|参考图)配色",brief):
                    mode = "photo"
                args += ["--color-mode",mode,"--lines",str(max(3,len(self.facts.get("required_groups",[]))*2+
                        len(self.facts.get("required_text",[]))))]
                if self.explicit_color():
                    args += ["--custom-color"]
                if "--hero" not in args:
                    nouns = ("园区建筑|图书室|图书馆|书籍|书本|书架|篮球赛|篮球场|篮球|骑行|纸飞机|"
                             "报告厅|教室|建筑|山水|水墨|折纸|纸张|丝绸|玻璃|山峰|海面|草地|竹林|汽车|人物|奖杯")
                    explicit = re.search(r"(?:主图|主画面|底图|背景|主视觉)[^，。；\n]{0,14}?("+nouns+")",brief)
                    excluded = re.findall(r"(?:不要|不含|不用|别用|禁止)(?:使用)?("+nouns+")",brief)
                    for noun in excluded:
                        args += ["--exclude",noun]
                    # Prefer an explicit visual brief to a topic inferred by the model.
                    request = re.search(r"(?:请用|使用|主图|主画面|主视觉|底图|背景|以)(?:要有|为|用|是|一张|要)?(图书馆|骑行|报告厅|折纸|纸飞机|篮球场|园区建筑)(照片|实拍|摄影|插画|为主视觉)?",brief)
                    if request and request[1] not in excluded:
                        value=request[1]+(request[2] if request[2] and request[2]!="为主视觉" else "")
                        if "--subject" in args:
                            args[args.index("--subject")+1]=value
                        else:
                            args+=["--subject",value]
                    if "--subject" not in args:
                        topic = re.search("图书室|篮球赛|骑行日",brief)
                        if explicit and explicit[1] not in excluded:
                            args += ["--subject",explicit[1]]
                        elif topic and topic[0] not in excluded:
                            args += ["--subject",topic[0].removesuffix("日")]
                    if "--subject" in args:
                        n = args.index("--subject")+1
                        local = re.search(r"(?:我司|本公司|[一-龥]{2,6}园区)(?:真实)?(?:实拍|实景)",brief)
                        if local:
                            args[n]=local[0]
                        elif re.search(r"(?:主图|主画面|底图|背景|主视觉)[^，。；]{0,16}(?:实拍|摄影|照片)",brief):
                            args[n]+="摄影"
                        elif args[n] in ("篮球","篮球场") and re.search(r"篮球场(?:集合|签到|举办)",brief):
                            del args[n-1:n+1]
                for name in self.facts.get("required_assets", []):
                    if name in self.references or self.facts.get("asset_labels",{}).get(name,{}).get("kind")=="qr" or re.search("qr|二维码|条形码",name,re.I):
                        continue
                    if (self.work/name).is_file() and asset(self.work,name).suffix.lower() in (".png",".jpg",".jpeg",".webp"):
                        args += ["--sample",name]
            args += ["--session","."]
        if cmd in ("chart","gen-hero") and self.palette and "--mood" not in args:
            args += ["--mood",self.palette]
        if cmd=="chart" and self.facts.get("color_locks",{}).get("accent"):
            args += ["--accent",self.facts["color_locks"]["accent"]]
        if cmd=="chart" and self.facts.get("bar_values") and "--data" in args and "--type" in args:
            bars=self.facts["bar_values"]
            rows=json.loads(args[args.index("--data")+1])
            if isinstance(rows,dict):
                rows=rows["items"]
            if args[args.index("--type")+1]=="bar" and rows and all(
                    isinstance(r,dict) and isinstance(r.get("label"),str) and r["label"] in bars for r in rows):
                units={re.sub(r"^[0-9.]+","",bars[r["label"]]) for r in rows}
                if len(units)==1:
                    unit=next(iter(units))
                    if "--unit" not in args:
                        args+=["--unit",unit]
                    elif args[args.index("--unit")+1]!=unit:
                        return {"error":"CHART_UNIT_MISMATCH","expected":bars}
        raw = run_cli(self.work, "canvas_tools.py", [cmd, *args], self.timeout(20))
        if cmd=="prepare":
            data=json.loads(raw)
            if (args[0]=="picker" and self.facts.get("progress_values") and not self.facts.get("aspect")
                    and not re.search("条形图|柱状图|雷达图|圆环图"," ".join(self.source_prompts))):
                data["layout_hint"] = "仅少量进度环推荐 3:4。优先选紧凑范本，图表直出，不加指标导航或重复页脚。"
            if (args[0]=="picker" and not self.facts.get("aspect")
                    and len(self.facts.get("required_assets", [])) >= 3):
                data["layout_hint"] = "多附件建议 9:16，配图与时间并排，先从可用高度扣除页边距、文字、原码，再分配图高。"
            if data.get("error") or args[0]=="picker":
                return data
            self.load_fonts((self.work/"fonts.css").read_text(encoding="utf-8"))
            if data["mood"]:
                self.set_palette(data["mood"],(self.work/"palette.css").read_text(encoding="utf-8"))
            self.tones = {t["id"]:t for t in data.get("tones",[])}
            self.layout_heroes = data.get("heroes",[])
            self.current["tones"] = [{k:v for k,v in t.items() if k!="path"} for t in self.tones.values()]
            if "recipe.html" in data["steps"] and self.stats.get("source")!="api":
                data["recipe"] = (self.work/"recipe.html").read_text(encoding="utf-8")
            if "qr.svg" in data["steps"]:
                self.qr=(self.work/"qr.svg").read_text(encoding="utf-8")
                data["embed"]='<div data-qr style="width:192px;height:192px;flex:none"></div>'
            aspect = self.facts.get("aspect", data["aspect"])
            width, height = ASPECT_PRESETS[aspect]
            data["canvas"] = dict(aspect=aspect, width=width, height=height,
                                  allow_long=self.facts.get("allow_long", False))
            data["verbatim"] = self.facts.get("required_text", [])
            data["usage"] = ("已注入画幅、relative、border-box、正文34px、h1 106px、--bg/--ink。只写差异CSS。正文用自然流，不要大量绝对定位。"
                             "短稿放大主图或题字，色彩取变量，选图后根写data-tone。优先用疏密和字重分组，避免卡片和底栏。无眉题、口号、英文和重复落款。")
            if re.search("读书|手作|纸艺|水墨|诗|展览|装帧",brief):
                data["usage"] += "用 --font-art-serif 疏朗题字。"
            elif re.search("图书|讲座|论坛|沙龙|议程",brief):
                data["usage"] += "试 --font-serif，时间和内容分列。"
            elif re.search("研发|技术|数据|目标|反馈",brief):
                data["usage"] += "理性标题用粗 --font-sans。"
            else:
                data["usage"] += "动感标题试 --font-display。"
            if re.search(r"招聘|社招|校招|急招|诚聘",brief):
                data["usage"] += "仅排原题、岗位、地点、投递及用户其他原文。图像与题名共享一条边，岗位与邮箱同列或同排，紧贴不散落。"
            if self.facts.get("no_added_supply"):
                data["usage"] += "只写材料名称，不推测提供、领取或自备方式。"
            if self.facts.get("no_added_period"):
                data["usage"] += "原文无报告期间，禁止自补年月。"
            if self.explicit_color():
                data["usage"] += "按指定角色写色值，可省略 data-tone。"
            if data.get("subject_matches"):
                data["usage"] += "从 subject_matches 选主图，勿冒充指定地点实拍。"
            if self.facts.get("required_qr"):
                data["usage"] += "网址码使用返回的embed，独占一个正方形，只标原用途。"
            if re.search("讲师|主讲|嘉宾",brief):
                data["usage"] += "方照建议宽约六成，姓名贴图；把主图设为弹性区，避免空的1fr行或两端分散。题名靠图，底部时间地点占宽栏，码靠另一侧。"
            labels = self.facts.get("asset_labels",{})
            if labels:
                data["labels"] = labels
                data["usage"] += ('直接使用figures配对片段，自定样式。'
                                  '实物同排contain，图框等比，图签贴图。码只标一次原用途，费用与对象在别处各写一次。')
            if self.facts.get("progress_values"):
                data["usage"] += ("多图分别调用chart，进度环一次传完整progress_values。每个embed只用一次。"
                                  "仅标题和图表上下排，宽九成，余白均分。不加脚注、底图、重复图例或data-tone。")
            if len(self.facts.get("required_assets", [])) >= 3:
                data["usage"] += f"先扣文字、边距、码，照片连图签合计高约{int(.44*height)}px以内，禁止重叠。"
            if self.stats.get("source")=="api" and not self.opts.no_vision and not self.draft:
                self.preview_art(data)
            if self.facts.get("only_text"):
                data["usage"] += "封闭文案，逐条仅出现一次。短标题单行或按词对开，禁孤字。保留原图材质。"
            self.current.setdefault("retrieval",[]).append(dict(
                heroes=[dict(id=h.get("id"),match=h.get("match")) for h in data["heroes"]],
                shown=[t["id"] for t in self.tones.values() if t["id"] in data.get("preview_ids",[])],
                requested=mode,effective=data.get("color_mode"),fallback=data.get("fallback_color")))
            self.current["candidates"]=[{k:h.get(k) for k in ("id","match","family","frame","slot_keep_pct")}
                                        for h in data["heroes"]]
            self.selection=dict(aspect=data["aspect"],mood=data["mood"],color_mode=data["color_mode"],
                                fallback=data.get("fallback_color"),candidates=self.current["candidates"],
                                recipe=args[args.index("--recipe")+1] if "--recipe" in args else None)
            if self.stats.get("source")=="api":
                data=design_brief(data,self.tones,self.facts)
                if self.controlled():
                    for key in ("start","embed","figures","rows"):
                        data.pop(key,None)
                    data["usage"]=("submit_layout 传原题、类型和业务文字。时间地点等放 details，岗位放 items。"
                                   "不要复述下列自动排入的议程、附件图签或已生成的图表。仅网址码传 qr_label。")
                    data["automatic"]={k:self.facts.get(k) for k in ("required_groups","required_assets","asset_labels")}
            return data
        if cmd == "font-css":
            return self.load_fonts(raw)
        if cmd == "chart":
            if raw.startswith("{"):
                return json.loads(raw)
            info = chart_metadata(raw)
            labels = set(self.facts.get("text_only_labels", []))
            # Dimensions, event dates and times are not quantitative series.
            source = compact(" ".join(self.source_prompts))
            content = re.sub(r"\d+(?:\.\d+)?[:：]\d+|\d+[年月日号]", "", source)
            if self.source_prompts and not re.search(r"\d",content) and not any(
                    compact(row["label"]) in source for row in info["source"]):
                return {"error":"UNSOURCED_CHART_DATA", "detail":"原文无对应量化数据，请跳过图表，勿使用测试或占位数据。"}
            if any(compact(row["label"]) in labels for row in info["source"]):
                return {"error":"UNSOURCED_CHART_DATA", "detail":"列表无定量数据，直接排原文，不使用图表。"}
            if partial_share_conflict(info, self.source_prompts):
                return {"error":"PARTIAL_SHARE_NEEDS_BAR", "detail":"部分占比请用 bar，保留原百分比，勿补足或画成独立进度环。"}
            if chart_unit_conflict(info,self.source_prompts):
                return {"error":"CHART_UNIT_MISMATCH",
                        "detail":"原文是绝对量，unit 必须传原单位，不可改成百分比。金额保留原文即可，人数构成用 donut、mode=count、unit=人。"}
            progress = self.facts.get("progress_values")
            if progress and any(row["label"] in progress for row in info["source"]):
                values = {row["label"]: row["value"] + info["unit"] for row in info["source"]}
                if info["actual_type"] != "kpi" or values != progress or len(values) != info["input_count"]:
                    return {"error": "PROGRESS_MISMATCH", "detail": "进度环请用 type=kpi、unit=% 一次传全部原值，勿按占比归一。",
                            "expected": progress}
            key = f"chart_{len(self.charts)+1}"
            self.charts[key] = raw
            self.generated[key]=("chart",args)
            # Allow retries and restyling. Only a distinct series from this request
            # needs its own slot, not every successful attempt.
            series = (info["unit"], tuple(row["label"] for row in info["source"]))
            self.chart_series.setdefault(series, []).append(key)
            (self.work / (key + ".svg")).write_text(raw, encoding="utf-8")
            result = {"embed": f'<div data-chart="{key}"></div>', "title": info["title"],
                    "precision_restored": restored,
                    "usage": ("图内已印标题，外层禁止重复。" if info["title"] else "") +
                             "原样插入 embed，含全部标签与数值，杜绝第二组图例、数字或指标清单。独占一行，自然高度。若底部留白，整体居中或放大主图，不能再加文字填空。",
                    **{k: info[k] for k in (
                "requested_type", "actual_type", "fallback_reason", "input_count", "rendered_count",
                "unit", "mode", "source")}}
            if self.controlled():
                result["usage"]="图表已绑定，接着提交其余图表或 submit_layout。无需重写指标或图例。"
            return result
        if cmd=="qrcode":
            self.qr=raw
            return {"embed":'<div data-qr></div>'}
        if cmd=="gen-hero":
            self.generated[args[0]]=(cmd,args)
        if "--get" in args:
            return {"content": raw}
        data = json.loads(raw)
        if cmd == "mood-palette" and data.get("css_vars"):
            # Re-reading the active preset must not discard its scoped photo variants.
            if data["id"] != self.palette:
                self.set_palette(data["id"],data["css_vars"])
                self.tones = {}
                self.selection.update(color_mode="locked",tone=None)
            self.selection["mood"]=data["id"]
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
        if cmd == "portrait-cutout":
            original = hashlib.sha256(asset(self.work, args[0]).read_bytes()).hexdigest()
            derived = hashlib.sha256(asset(self.work, args[1]).read_bytes()).hexdigest()
            self.derivatives.setdefault(original, []).append(derived)
        if cmd in ("portrait-cutout", "clean-image", "gen-hero"):
            data["asset"] = args[pos-1]
        return data

    def explicit_color(self):
        return any(re.search(r"#[A-Fa-f0-9]{6}|(?:指定|请用|要求|搭配|采用|使用|配色|文字)[^。；，\n]{0,12}(?:蓝|青|红|金|黄|紫|灰|黑|白|绿|橙|粉|棕|#[A-Fa-f0-9]{6})", p)
                   for p in self.source_prompts)

    def resolve_tone(self, markup):
        """Validate a proposed edit before replacing the previous draft."""
        canvas = CanvasTone()
        canvas.feed(markup)
        choice = self.tones.get(canvas.key)
        if canvas.key and not choice:
            raise ToolInput("data-tone 请用当前 tones 的 id 或移除以保留原色。")
        if choice:
            for key,value in re.findall(r"(?:^|;)\s*--(ink|bg|accent)\s*:\s*([^;]+)", canvas.style):
                if value.strip().upper() != choice[key].upper():
                    raise ToolInput("行内色值与所选素材冲突。取色时删除根元素上的颜色变量覆盖，自定义色则去掉 data-tone。")
            used = {m["value"].removeprefix("./") for m in MEDIA_REFERENCE.finditer(markup)}
            if choice["path"] not in used:
                # Only a referenced, approved cutout may stand in for its original photo.
                derivatives = self.derivatives.get(file_digest(self.work/choice["path"]), [])
                if not derivatives or not any(file_digest(asset(self.work,n)) in derivatives
                                              for n in used if n.lower().endswith(".png")):
                    raise ToolInput("色源没有入画。若换图需同步修改或移除 data-tone，本次修改未应用。")
        return choice

    def apply_tone(self):
        """Keep original chart arguments for revisions."""
        choice = self.resolve_tone(self.draft)
        previous = self.selection.get("tone")
        locked_accent = self.facts.get("color_locks",{}).get("accent")
        if choice or previous or locked_accent:
            refreshed = {}
            for name,(cmd,args) in self.generated.items():
                if cmd != "chart":
                    continue
                if "--accent" in args:
                    args=list(args)
                    idx=args.index("--accent")
                    del args[idx:idx+2]
                before = chart_metadata(self.charts[name])
                accent=locked_accent or (choice or {}).get("accent")
                if accent and before["palette"]["accent"] == accent:
                    continue
                extra = ["--accent",accent] if accent else []
                value = run_cli(self.work,"canvas_tools.py",[cmd,*args,*extra],self.timeout(20))
                if chart_metadata(value)["source"] != before["source"]:
                    raise ToolInput("RECOLOR_CHANGED_DATA")
                refreshed[name] = value
            for name,value in refreshed.items():
                self.charts[name] = value
                (self.work/(name+".svg")).write_text(value,encoding="utf-8")
        self.selection = dict(self.selection, tone=choice, color_locks=self.facts.get("color_locks",{}))
        self.current["tone"] = choice["id"] if choice else None

    def inspect(self):
        if not self.confirmed or not self.draft or self.renders >= 3:
            raise ValueError("need confirmed design, draft or remaining renders")
        if not self.fonts:
            self.canvas("font-css", [])
        selected = set()
        injected=[k for k,v in (("fonts.css",self.fonts),("palette.css",self.palette_css)) if v]
        draft_html = ("<style>" + self.palette_css + "</style>" if self.palette_css else "") + drop_injected_refs(self.draft,injected)
        if any(name in draft_html for name in self.references):
            raise ToolInput("参考图仅供观察，不得作为海报素材。")
        if self.facts.get("required_qr") or re.search(r"\sdata-qr(?=\s|=|>)",draft_html):
            if not self.qr and not self.allowed_urls:
                raise ToolInput("没有原始网址。移除 data-qr，上传原码请用 img 引用原附件，不要生成新码。")
            draft_html=embed_qr(draft_html,self.qr)
        if not self.rollback:
            self.apply_tone()
        html = assemble(self.work, draft_html, self.fonts, self.charts, selected)
        if self.rollback:
            html = (self.work/f"draft_v{self.original['rev']}.html").read_text(encoding="utf-8")
            selected=set(self.original["selected"])
        missing = [keys[-1] for keys in self.chart_series.values() if selected.isdisjoint(keys)]
        if missing:
            return {"error": "CHART_NOT_EMBEDDED", "detail": "按原样插入缺少的图表，勿手绘。",
                    "embed": [f'<div data-chart="{key}"></div>' for key in missing]}
        self.rev += 1
        self.renders += 1
        self.stats["renders"] += 1
        self.candidate = None
        self.checked = False
        draft = self.work/f"draft_v{self.rev}.html"
        png = self.work/f"candidate_{self.rev}.png"
        draft.write_text(html, encoding="utf-8")
        (self.work/f"source_v{self.rev}.html").write_text(self.draft,encoding="utf-8")
        source = self.work / f"facts_v{self.rev}.json"
        checks = dict(self.facts, approved_derivatives=self.derivatives)
        if selected:
            checks["required_charts"] = {key: chart_metadata(self.charts[key])["rendered_count"]
                                         for key in sorted(selected)}
        if "aspect" not in checks:
            checks["aspect"] = self.selection.get("aspect","3:4" if re.search(r"height:\s*1440px",html) else "9:16")
        checks.setdefault("allow_long",False)
        save(source, checks)
        state = dict(task=self.task, revision=self.rev, base_revision=self.base, route=self.stats["route"],
                     draft=draft.name, last_good_revision=self.base or None, selection=self.selection,
                     aspect=checks["aspect"], allow_long=checks["allow_long"], publish_state="draft",
                     assets={f.name:file_digest(f) for f in self.work.iterdir() if f.is_file() and
                             (f.suffix==".svg" or (f.suffix in MEDIA and f.name in self.draft))})
        save(self.work/"draft_state.json",state)
        result = json.loads(run_cli(self.work, "render_and_inspect.py",
                                   [draft.name, png.name, "--scale", "2", "--jpg", "--facts", source.name],
                                   self.timeout(55)))
        self.budget()
        save(self.work/f"dom_{self.rev}.json", result)
        state.update(hard_pass=result["pass"],issues=[i["type"] for i in result.get("issues",[])])
        save(self.work/"draft_state.json",state)
        if result.get("pass"):
            save(self.work/f"state_v{self.rev}.json",dict(state,publish_state="complete"))
        self.stats.setdefault("first_pass",result["pass"])
        self.current.setdefault("first_pass",result["pass"])
        self.current.setdefault("first_candidate_ms",round(self.elapsed()*1000))
        self.stats.setdefault("first_candidate_ms",self.current["first_candidate_ms"])
        self.current["hard_pass"]=result["pass"]
        self.current.setdefault("render_stages",[]).append(result.get("stageMs",{}))
        self.current["facts"] = result.get("facts", {"status": "uncovered"})
        hints = {"ORGANIZER_REPEATED":"主办方只保留一次。","UNSOURCED_ENGLISH_KICKER":"删除原文未提供的英文短标，保留原题和原样图表。",
                 "CHART_TEXT_TOO_SMALL": "图表实际文字小于 13px，请加宽图表容器或让每张图单独占一行。",
                 "FACT_GROUP_MISMATCH": "核对每行时间与文字配对，删除额外说明。仅相同场次时间可共享，全场时间不标 data-fact-shared。",
                 "UNSOURCED_PRIZE_RULE": "删除原文未提到的领取规则，材料或奖品只展示名称与照片。",
                 "UNSOURCED_SESSION_CHOICE": "原文未约定必须选择场次或只能参加一场，删除自行增补的选择规则。",
                 "UNSOURCED_CAPACITY": "删除用户未提供的名额限制或稀缺性描述。",
                 "UNSOURCED_TEAM": "使用原文机构和招聘类别，别根据岗位推测团队名称。",
                 "UNSOURCED_MAIL_RULE": "删除原文没有的邮件命名和投递规定。",
                 "UNSOURCED_JOB_RULE": "删除原文没有的岗位职责、资格或要求。",
                 "QR_MISSING_OR_MISMATCH": "核对原始网址，使用工具返回的二维码并留出足够宽高。",
                 "UNSOURCED_WEEKDAY": "删除原文没有的星期。",
                 "UNSOURCED_ATTRIBUTION": "删除自行补写的数据来源或统计口径。",
                 "PROGRESS_MISMATCH": "必须用 chart type=kpi 生成全部原始进度环并插入 embed。"}
        if not self.explicit_color():
            hints["TONE_OVERRIDE"] = ("选中素材的强调色被覆盖。保留 data-tone，把 outside 列出的颜色替换成 "
                                      "var(--accent) 或 var(--detail)，正文用 var(--ink)，底色用 var(--bg)。")
        for issue in result.get("issues", []):
            if issue["type"] in hints:
                issue["detail"] = hints[issue["type"]]
        if result.get("pass") and png.exists() and result.get("jpgPath") and not result.get("externalUrlsBlocked"):
            self.candidate = (draft, png, result)
            self.current.setdefault("first_valid_ms", round(self.elapsed()*1000))
            self.stats.setdefault("first_valid_ms",self.current["first_valid_ms"])
            self.valid_selected=selected
        reply = {k:result[k] for k in ("pass","errorCount","warnCount","pngWidth","pngHeight",
                                        "elapsedMs","reason","facts","failedStage") if k in result}
        grouped = {}
        advice = result.get("designWarnings",[])
        if any(w["type"]=="ISOLATED_FOOTER" for w in advice):
            advice = [w for w in advice if w["type"]!="INTERNAL_WHITESPACE"]
        # Full diagnostics remain in the report. The visual reader already gets
        # up to two targeted suggestions when a passing render is reviewed.
        if result.get("pass") and not self.opts.no_vision:
            advice=[w for w in advice if w["type"] in {"CONTRAST_RISK","TITLE_ORPHAN","PHOTO_OVERLAP","FLAT_TYPE_SCALE","REPEATED_SHORT_COPY"}]
        for issue in result.get("issues",[])+advice[:2]:
            if issue["type"]=="FACT_MISSING":
                index=int(re.fullmatch(r"text\[(\d+)\]",issue["target"])[1])
                issue=dict(issue,detail="按原文恢复必保字段及标点",required=checks["required_text"][index])
            if issue["type"] == "CONTRAST_RISK":
                issue = dict(issue, detail="照片上小字若不清楚，添加不透明 --surface 背景并用 --ink，勿仅换强调色。",
                             risks=result.get("contrast",{}).get("risks",[])[:3])
            row=grouped.setdefault(issue["type"],dict(issue,count=0))
            if issue.get("required"):
                row.setdefault("missing",[]).append(issue["required"])
            row["count"]+=issue.get("count",1)
        return dict(reply,issues=list(grouped.values()),report=f"dom_{self.rev}.json")

    def preview_art(self, data):
        """Bundle a small first look with preparation, within the shared asset budget."""
        bound = self.facts.get("required_assets", [])
        direct = data.get("subject_matches",[])
        tones = sorted(self.tones.values(), key=lambda t: (t["path"] not in bound,t["path"] not in direct))
        if self.facts.get("progress_values") and not direct and not bound:
            return
        # Keep the remaining budget for deliberate changes. Don't preview
        # irrelevant backgrounds beside a clear subject or an uploaded portrait.
        if direct or any(t["path"] in bound for t in tones):
            tones = [t for t in tones if t["path"] in bound or t["path"] in direct]
        previews = []
        for t in tones:
            if self.previews>=2:
                break
            name = t["path"]
            if name in self.previewed or name in self.references:
                continue
            try:
                result = self.image(name, size=(384,384))
            except (OSError, ValueError):
                continue
            if result.get("image"):
                previews.append(t["id"])
                self.previewed.add(name)
        if previews:
            data["preview_ids"] = previews
            self.current["art_previews"] = previews
            data["preview_budget"] = f"已给 {previews}，勿重复请求，另可预览 {3-self.previews} 张素材。"


    def controlled(self):
        return bool(self.selection.get("recipe") and not self.references and not self.rollback
                    and not self.facts.get("allow_long")
                    and not re.search(r"自由画布|仿作|自由排版|自定义布局|品牌\s*VI|多位讲师|多位嘉宾|自带底图",
                                      " ".join([*self.source_prompts,self.confirmation]), re.I))

    def tool_menu(self):
        """Keep the normal canvas open after confirmation, including direct-reference edits."""
        if self.final_review():
            return FINAL_TOOLS
        if not self.confirmed:
            walls = all((self.work/f).is_file() for f in ("recipes_sheet.jpg","palettes_sheet.jpg"))
            return [t for t in LIVE_TOOLS if t["function"]["name"] in
                    ("clarify", "confirm_design" if walls else "prepare_picker")]
        hidden = {"prepare_picker","confirm_design"}
        if self.controlled():
            hidden.update(("submit_draft","revise_draft"))
        elif not self.controlled():
            hidden.add("submit_layout")
        if not self.draft:
            hidden.add("revise_draft")
        if not self.candidate:
            hidden.add("deliver")
        return [t for t in LIVE_TOOLS if t["function"]["name"] not in hidden]

    def final_review(self):
        return bool(self.candidate and self.checked and (self.looks>=2 or self.renders>=3))

    def image(self, name, size=(1280,1600)):
        from PIL import Image
        final = name == "poster_final.png"
        if final:
            if not self.candidate or self.looks >= 2:
                raise ValueError
            self.looks += 1
            self.checked = True
            f = self.candidate[1]
        else:
            if name.startswith(("candidate", "poster")):
                raise ToolInput("终检只传 poster_final.png，先确保 render_and_inspect 通过。")
            if self.previews >= 3:
                raise ToolInput("素材预览已用完，请直接起草。硬检通过后仍可看 poster_final.png。")
            f = asset(self.work, name)
            self.previewed.add(name)
            self.previews += 1
        if self.opts.no_vision or self.case["case_id"].startswith("C23_"):
            if final:
                self.current["vision"] = "unavailable"
            return {"unavailable": True, "reason": "simulated_502" if not self.opts.no_vision else "disabled"}
        if self.case["case_id"].startswith("C24_") and final:
            self.current["vision"] = "simulated_advice"
            return {"simulated": True, "advice": "略微调整间距即可，未发现硬伤。"}
        with Image.open(f) as im:
            im.thumbnail(size)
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
            self.waits.append((round((started-self.start)*1000),round((clock()-self.start)*1000)))
            self.wait+=clock()-started
            self.round_wait+=clock()-started
            self.record("await_user",started,status="pending")
            raise Stop("NEEDS_USER") from None
        delay = clock()-started
        self.waits.append((round((started-self.start)*1000),round((started+delay-self.start)*1000)))
        self.record("await_user",started,status="ok")
        self.wait += delay
        self.round_wait += delay
        if not reply:
            raise Stop("NEEDS_USER")
        return {"user_reply": reply}

    def submit(self, name, args):
        """Submit exactly one revision. Resolve every replacement before mutating the draft."""
        if any(n == "poster_final.png" for n, _ in self.pending):
            raise ToolInput("先查看本次终检结果。")
        if self.renders >= 3 or self.looks >= 2:
            raise ToolInput("成稿或终检次数已用完。当前稿正确则 deliver，有严重问题则报告阻塞。")
        if self.controlled() and name!="submit_layout":
            raise ToolInput("普通稿仅允许 submit_layout，改用自由画布须用户明确确认。")
        if name == "submit_layout":
            if not self.controlled():
                raise ToolInput("需要先选型、确认并完成 prepare_assets。")
            chart_keys=[keys[-1] for keys in self.chart_series.values()]
            if not chart_keys and self.base and self.facts.get("required_charts") is None:
                chart_keys=self.selection.get("chart_keys",[])
            try:
                markup,plan = poster_layout.compose(self.work,args,self.facts,recipe=self.selection["recipe"],
                    aspect=self.selection["aspect"],heroes=self.layout_heroes,tones=self.tones.values(),
                    charts=chart_keys,qr=bool(self.qr),
                    lock=bool(re.search("严格套版|严格按范本|锁定版式|锁版|禁止换版",
                                        " ".join([*self.source_prompts,self.confirmation]))))
            except poster_layout.LayoutError as exc:
                raise ToolInput(str(exc)) from exc
        elif name == "revise_draft":
            markup = self.draft
            for i, edit in enumerate(args.get("edits",[]), 1):
                if markup.count(edit["old"]) != 1:
                    raise ToolInput(f"第 {i} 处原文出现 {markup.count(edit['old'])} 次，全部未应用。无硬伤可直接交付原候选，需修正则扩大唯一上下文或 submit_draft 提交完整稿。")
                markup = markup.replace(edit["old"], edit["new"], 1)
                if len(markup) > 180_000:
                    raise ToolInput("草稿过长。")
            if args.get("css"):
                # Preserve the exact source and run the same full validation.
                pos=markup.rfind("</style>")
                if pos>=0:
                    markup=markup[:pos]+"\n"+args["css"]+markup[pos:]
                else:
                    markup+="<style>"+args["css"]+"</style>"
        else:
            markup = args["html"]
        if not markup.strip() or len(markup) > 180_000:
            raise ToolInput("请传入非空完整稿，长度不超过 180000 字符。")
        if self.candidate and markup == self.draft:
            raise ToolInput("稿件未改变，无需重渲。")
        def step(action, data):
            started = clock()
            details = dict(turn=self.stats["turns"], group=name, status="error")
            try:
                result = self.invoke(action, data)
                if action == "render_and_inspect":
                    details["issues"] = [i["type"] for i in result.get("issues", [])]
                if "error" not in result and result.get("pass") is not False:
                    details["status"] = "unavailable" if result.get("unavailable") else "ok"
                return result
            except (ValueError, KeyError, OSError, TypeError) as exc:
                details["code"] = type(exc).__name__
                raise
            finally:
                self.record(action, started, **details)

        if not self.rollback:
            self.resolve_tone(markup)
            if name=="submit_layout":
                self.stats["route"]=plan["route"]
                self.current["layout"]=plan
                self.selection.update(layout=plan,brief=args,chart_keys=chart_keys)
            else:
                self.stats["route"]="canvas"
                for key in ("layout","brief","chart_keys"):
                    self.selection.pop(key,None)
        saved = step("write_draft", {"old":"", "html":markup})
        if not saved.get("saved"):
            return saved
        report = step("render_and_inspect", {})
        if self.candidate and report.get("pass"):
            report["review"] = step("read_image", {"name":"poster_final.png"})
        if name=="submit_layout":
            report["layout"]=plan
        return report

    def invoke(self, name, a):
        action = policy(self.elapsed(),bool(self.candidate),bool(self.draft),self.opts.seconds)
        if name in ("text2img-drawer","canvas") and (name=="text2img-drawer" or a.get("command")=="gen-hero"):
            if action!="continue" or not optional_fits(self.elapsed(),110,45,self.opts.seconds):
                return {"error":"SKIP_OPTIONAL","fallback":"离线素材"}
            if name=="text2img-drawer":
                self.stats["generation_count"]+=1
        if name in ("canvas","write_draft","text2img-drawer") and action in ("publish","check_or_publish"):
            return {"error":"FINAL_CHECK_ONLY"}
        if name=="write_draft" and action=="essential_fix_only" and not optional_fits(self.elapsed(),55,10,self.opts.seconds):
            return {"error":"INSUFFICIENT_RECHECK_TIME"}
        if name == "report_blocker" and self.final_review():
            raise Stop("VISUAL_REJECTED")
        if name == "canvas":
            return self.canvas(a["command"], a["args"])
        if name == "confirm_design":
            for file in ("recipes_sheet.jpg", "palettes_sheet.jpg"):
                if not (self.work/file).is_file():
                    return {"error": "先调用 prepare_picker"}
                print(self.work/file)
            if self.opts.auto_confirm:
                answer = {"user_reply": "按推荐制作。", "simulated": True}
            else:
                answer = self.answer(a["recommendation"])
            self.confirmed = True
            self.confirmation = answer["user_reply"]
            self.current["picker_confirmed"] = True
            # Only keep palette/recipe number references. Never log the free-form reply.
            self.current["recommended_ids"] = re.findall(
                r"(?<![0-9])(?:0[1-9]|1[0-2])(?![0-9])", str(a.get("recommendation", "")))[:6]
            answer["source_facts"] = self.facts
            return answer
        if name == "clarify":
            if self.stats["renders"] or self.stats["clarified"]:
                raise ValueError
            self.stats["clarified"] = True
            self.stats["clarified_before_render"]=self.stats["renders"]==0
            self.stats["fabrication_check"]=not any(x.lower() in a["question"].lower()
                for x in self.case.get("gates",{}).get("must_not_fabricate",[]))
            if self.opts.auto_confirm:
                print("Clarification:", re.sub(r"[\x00-\x1f\x7f]", " ", a["question"])[:500])
                raise Stop("NEEDS_USER")
            reply = self.answer(a["question"])
            self.freeze(reply["user_reply"])
            self.first_facts = self.facts
            return reply
        if name == "write_draft":
            if self.rollback:
                return {"saved":True,"restored":True}
            old, new = a["old"], a["html"]
            if not self.confirmed or (old and self.draft.count(old) != 1):
                return {"error": "先选型，或检查被替换的片段在上一稿中是否唯一。"}
            self.draft = self.draft.replace(old, new, 1) if old else new
            self.candidate = None
            self.checked = False
            self.current["vision"] = "not_called"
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
            started=clock()
            jpg = self.work/Path(result["jpgPath"]).name
            self.current["registration"]="failed"
            self.current["registration_start_ms"]=round((started-self.start)*1000)
            save(self.work/"registration.json",dict(task=self.task, revision=self.rev,base_revision=self.base,
                 title=result.get("exportTitle",""),hard_pass=result["pass"],digests=[file_digest(f) for f in (draft,png,jpg)]))
            try:
                receipt=register(self.work,clock()+self.budget())
            except (ValueError,OSError) as exc:
                raise Stop("REGISTRATION_FAILED") from exc
            self.base=self.rev
            self.current["registration_ms"]=round((clock()-started)*1000)
            self.current["delivered_ms"]=round(self.elapsed()*1000)
            self.stats.setdefault("delivered_ms",self.current["delivered_ms"])
            if not self.original:
                self.original=dict(rev=self.rev,selected=list(self.valid_selected),draft=self.draft,
                    css=self.palette_css,palette=self.palette,charts=self.charts.copy(),generated=self.generated.copy(),
                    qr=self.qr,tones=self.tones,selection=self.selection.copy(),images={n:(self.work/n).read_bytes()
                    for n,(cmd,_) in self.generated.items() if cmd=="gen-hero"})
            if self.stats.get("missing_asset"):
                self.stats["missing_asset_reported"]=bool(re.search("缺失|不存在|未找到|无法.*图|找不到",a["note"]))
            self.current.update(delivered=True, revision=self.rev, pngWidth=result["pngWidth"],
                                pngHeight=result["pngHeight"], registration="simulated_local")
            print("PNG", self.work/"poster_final.png", result["pngWidth"], result["pngHeight"])
            return {"registered": True, "exports":[e["path"] for e in receipt["exports"]]}
        raise ValueError

    def freeze(self, prompt):
        self.source_prompts.append(prompt)
        try:
            if self.first_facts and re.search("改回第一版|恢复第一版|回滚到第一版", prompt):
                self.facts = self.first_facts
            else:
                files = ["fixtures/" + f for f in self.case["fixtures"]]
                self.facts = validate(from_prompt(prompt, self.facts, files))
            if self.first_facts is None:
                self.first_facts = self.facts
        except ValueError as exc:
            raise Stop("FACT_CONFLICT") from exc

    def request_model(self, client, turn):
        started = clock()
        if not self.current["delivered"] and self.candidate and self.checked and self.budget()<=25 and not self.pending:
            if self.current["vision"] in ("unavailable","timeout"):
                self.invoke("deliver",{"note":"看图不可用，按硬检交付"})
                self.stats["delivered"]=True
                return None
        self.stats["turns"] += 1
        terminal = self.final_review() and not self.current["delivered"]
        if terminal:
            self.current["final_decisions"] = self.current.get("final_decisions",0)+1
            if self.current["final_decisions"]>2:
                raise Stop("NO_FINAL_DECISION")
        with_images = bool(self.pending)
        if with_images:
            content = [{"type": "text", "text": "工具 read_image 返回，按顺序查看：" +
                        ", ".join(n for n, _ in self.pending)}]
            if any(n == "poster_final.png" for n, _ in self.pending):
                left = self.opts.max_turns - turn
                content[0]["text"] += (
                    f"。当前版本已通过硬检。含本轮剩 {left} 轮，已看成品 {self.looks}/2 次。"
                    "核对文字对比、漏项、裁切。")
                content[0]["text"] += ("确需修改时用 submit_layout 重交完整字段。"
                    if self.controlled() else "确需调布局时只传 revise_draft 的 css 属性。")
                focus = design_review(self.candidate[2]) if self.candidate else ""
                if focus and self.looks < 2 and self.renders < 3 and left >= 4 and self.budget() > 60:
                    content[0]["text"] += focus + "。仅当明显影响辨认、主体或事实才合并修一次。"
                content[0]["text"] += "无明显问题立即调用 deliver。轻微间距与装饰建议只写入 note。"
                if self.looks == 2 or self.renders == 3 or left <= 2:
                    content[0]["text"] += (
                        "已到最终复核。核对合格本轮直接 deliver。确有严重错误且无法修改时用 report_blocker 停止，禁止交付错稿。")
            content.extend({"type": "image_url", "image_url": {"url": url}} for _, url in self.pending)
            self.messages.append({"role": "user", "content": content})
        try:
            msg, usage = client.chat(self.messages, self.tool_menu(), self.timeout(30 if with_images else 180))
        except Stop as exc:
            self.record("model", started, status=str(exc))
            if not with_images or str(exc) not in ("HTTP_400", "HTTP_422", "HTTP_502", "HTTP_503", "NETWORK_OR_INVALID_RESPONSE","INSUFFICIENT_BUDGET"):
                raise
            self.messages.pop()
            self.messages.append({"role": "user", "content": "工具读图失败，按 Skill 降级。"})
            if any(n == "poster_final.png" for n, _ in self.pending):
                self.current["vision"] = "unavailable"
                if self.candidate and self.checked:
                    self.pending=[]
                    self.invoke("deliver",{"note":"看图不可用，按硬检结果交付"})
                    self.stats["delivered"]=True
                    return None
            self.pending = []
            return None
        api = isinstance(client, DeepSeek)
        if any(n == "poster_final.png" for n, _ in self.pending):
            self.current["vision"] = "sent_to_verified_model" if api else "offline_replay"
        self.pending = []
        if api:
            self.stats["verified_turns"] += 1
            self.stats["evidence"] = client.evidence
        for metric in ("prompt_tokens", "completion_tokens"):
            self.stats[metric] += int(usage.get(metric) or 0)
        self.record("model", started, status="ok", bytes=len(dump(msg).encode()), images=with_images,
                    prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"))
        self.budget()
        self.messages.append(msg)
        return msg

    def dispatch(self, call, turn, terminal):
        started = clock()
        self.budget()
        func = call["function"]
        name = func["name"]
        self.stats["tool_calls"] += 1
        label = name if name in SPECS else "unknown"
        a = fingerprint = None
        try:
            a = json.loads(func["arguments"], parse_float=str) if name == "chart" else json.loads(func["arguments"])
            if terminal and name not in ("deliver","report_blocker"):
                raise ToolInput("终检已完成，合格请 deliver，仍有严重错误请 report_blocker。")
            name, a = normalize_call(name, a)
            label = name
            if name == "canvas" and re.fullmatch(r"[a-z-]{1,24}", a["command"]):
                label += "." + a["command"]
            if self.current["delivered"]:
                reply = {"skipped": "already delivered"}
            elif name == "read_image" and a["name"] == "poster_final.png" and any(
                    n == "poster_final.png" for n, _ in self.pending):
                reply = {"mode":"already_queued"}
            elif name == "deliver" and self.pending:
                reply = {"error": "先查看读图结果再登记"}
            else:
                fingerprint=hashlib.sha256(dump([name,a,self.draft,self.palette,self.facts,
                    len(self.charts),self.confirmed,self.rev if name!="render_and_inspect" else None]).encode()).digest()
                if fingerprint in self.failed:
                    reply={"error":"UNCHANGED_FAILURE"}
                else:
                    if name in SUBMISSIONS:
                        try:
                            reply = self.submit(name, a)
                        finally:
                            # The atomic stages have their own non-overlapping timestamps.
                            started = clock()
                    else:
                        reply = self.invoke(name, a)
                self.budget()
        except ToolInput as exc:
            reply = {"error": str(exc)}
        except (KeyError, OSError, ValueError, TypeError):
            hint = {"canvas.prepare": "请改用 prepare_picker 或 prepare_assets，按定义传结构化字段，不传 --session。",
                    "canvas.portrait-cutout": "args 只传两个路径字符串，原图和新的 PNG 文件名。",
                    "canvas.qrcode": "args 只传一个原始网址字符串。",
                    "canvas.chart": "使用 chart 工具，items 传对象数组，value 不带单位。",
                    "canvas.mood-palette": "请使用 --list 返回的完整色板 ID。",
                    "canvas.list-heroes": "已有候选直接采用。若画面确实不符，改用 prepare_assets，subject 仅传物象，不要拼参数。",
                    "canvas.gen-hero": '示例 ["bg.png","--style","ink_wash","--aspect","3:4"]'}
            reply = {"error": hint.get(label, "无效参数、资源缺失或渲染失败，请检查工具约束和相对路径。")}
        except Stop as exc:
            self.record(label, started, status=str(exc))
            raise
        status = ("error" if "error" in reply or reply.get("pass") is False
                  else "unavailable" if reply.get("unavailable") else "ok")
        if status=="error" and fingerprint and name not in ("deliver","read_image"):
            self.failed.add(fingerprint)
        reply["next_action"]=policy(self.elapsed(),bool(self.candidate),bool(self.draft),self.opts.seconds)
        reply["seconds_left"] = max(0, int(self.opts.seconds-self.elapsed()))
        if name in SUBMISSIONS or name in ("read_image","render_and_inspect"):
            reply["previews_left"] = 3-self.previews
            reply["final_looks_left"] = 2-self.looks
        reply["turns_left"] = self.opts.max_turns - turn - 1
        if reply["turns_left"] <= 5 and not self.current.get("delivered"):
            if self.candidate:
                reply["finish"] = ("当前稿硬检通过，请立即 read_image(name=poster_final.png)，"
                                   "下一轮核对无误后 deliver。不要继续调间距。"
                                   if not self.checked and self.looks < 2 else
                                   "如无事实或遮挡问题，请立即 deliver。")
            elif self.draft and self.renders < 3:
                reply["finish"] = "请用一次 revise_draft 合并修正，留一轮看图并 deliver。"
        # Per-file cache timings stay in telemetry. The model only needs failures.
        if label=="canvas.prepare" and status=="ok":
            steps=reply.pop("steps",{})
        else:
            steps=reply.get("steps",{})
        payload = dump(reply)
        # No prompts, paths, free-form arguments or HTML in telemetry.
        details = {"turn": self.stats["turns"]}
        if label=="canvas.prepare" and reply.get("subject_matches"):
            details["subject_matches"] = len(reply["subject_matches"])
        if label=="canvas.prepare" and reply.get("preview_ids"):
            details["bundled_previews"]=len(reply["preview_ids"])
        if name == "canvas":
            details.update(canvas_trace(a))
        if label=="prepare_assets" and status=="error":
            details["code"]="INVALID_ASSET_FIELDS"
            if isinstance(a,dict):
                details["missing"]=[k for k in SPECS[label] if k not in a]
                details["extra_count"]=len(set(a)-set(PREPARE_TOOL["function"]["parameters"]["properties"]))
        if label=="canvas.prepare" and status=="error":
            code=reply.get("error")
            details["code"]=code if code in ("UNCHANGED_FAILURE","PREPARE_INCOMPLETE",
                "MISSING_USER_ASSET","NO_MATCHING_HERO","CONFIRM_FIRST") else "INVALID_PREPARE_ARGS"
        if label == "canvas.chart" and "actual_type" in reply:
            details.update({k: reply[k] for k in ("precision_restored", "requested_type", "actual_type",
                           "fallback_reason", "input_count", "rendered_count")})
        if reply.get("error") in ("UNSOURCED_CHART_DATA", "INVALID_CHART_DATA", "CHART_NOT_EMBEDDED", "PROGRESS_MISMATCH","CHART_UNIT_MISMATCH"):
            details["code"] = reply["error"]
        if label=="canvas.prepare" and steps:
            details["steps"]=[dict(status=v["status"],ms=v["ms"]) for v in steps.values()]
        if label == "render_and_inspect":
            details["issues"] = [i.get("type") for i in reply.get("issues", [])]
        self.record(label, started, status=status, bytes=len(payload.encode()), **details)
        self.messages.append({"role": "tool", "tool_call_id": call["id"], "content": payload})
        return payload

    def run_loop(self, client, prompt):
        for turn in range(self.opts.max_turns):
            terminal = self.final_review()
            msg = self.request_model(client, turn)
            if msg is None:
                if self.current["delivered"]:
                    return
                continue
            calls = msg.get("tool_calls") or []
            if not calls:
                if turn and self.messages[-2].get("content") == "请用工具执行，完成时必须调用 deliver。":
                    raise Stop("NO_TOOL_CALLS")
                self.messages.append({"role": "user", "content": "请用工具执行，完成时必须调用 deliver。"})
                continue
            if len(calls) > 12:
                raise Stop("TOO_MANY_CALLS")
            self.stats["tool_roundtrips"]+=1
            for call in calls:
                self.dispatch(call, turn, terminal)
            if self.renders >= 3 and not self.candidate and not self.current["delivered"]:
                raise Stop("RENDER_LIMIT")
            if self.current["delivered"]:
                self.budget()
                self.stats["delivered"] = True
                return
        raise Stop("TURN_LIMIT")

    def run_round(self, client, prompt):
        self.round_start, self.round_wait = clock(), 0
        self.renders = self.looks = self.previews = 0
        self.previewed.clear()
        self.chart_series.clear()
        self.allowed_urls.update(source_urls(prompt))
        self.failed.clear()
        self.rollback=bool(self.original and re.search("改回第一版|恢复第一版|回滚到第一版",prompt))
        if self.rollback:
            orig=self.original
            self.draft,self.palette_css,self.palette=orig["draft"],orig["css"],orig["palette"]
            self.charts,self.generated,self.qr=orig["charts"].copy(),orig["generated"].copy(),orig["qr"]
            self.selection=orig["selection"].copy()
            self.stats["route"]=self.selection.get("layout",{}).get("route","canvas")
            self.tones=orig["tones"]
            for key,value in orig["images"].items():
                (self.work/key).write_bytes(value)
            for key,value in self.charts.items():
                (self.work/(key+".svg")).write_text(value,encoding="utf-8")
        if self.case.get("fixtures") and re.search("参考图|参考海报|仿作|自带底图",prompt):
            if re.search("参考图|参考海报|仿作",prompt):
                self.references.update("fixtures/"+name for name in self.case["fixtures"] if name in prompt)
            if re.search("直接|仿作",prompt):
                self.confirmed=True
        if any(not (self.work/name).is_file() for name in re.findall(r"fixtures/[\w.-]+",prompt)):
            self.stats["missing_asset"]=True
            self.messages.append({"role":"user","content":"附件检查发现缺图，请在交付说明中明确告知并按原要求处理。"})

        self.checked = False
        self.candidate = None
        self.pending = []
        self.current = {"delivered": False, "vision": "not_called", "start_ms":round((self.round_start-self.start)*1000)}
        before_calls={k:self.stats[k] for k in ("turns","tool_roundtrips","generation_count","prompt_tokens","completion_tokens")}
        self.current["kind"]="initial" if not self.base else "rollback" if self.rollback else (
            "color" if "色" in prompt else "asset" if "图" in prompt else "text")
        self.stats["rounds"].append(self.current)
        self.stats["delivered"] = False
        self.messages.append({"role": "user", "content": prompt})
        try:
            try:
                self.freeze(prompt)
            except Stop as exc:
                if str(exc) != "FACT_CONFLICT":
                    raise
                self.current["fact_conflict"] = True
                self.stats["clarified"] = True
                question = "有多项事实可能对应这次修改，请明确原值和新值，如把 14:00 改为 15:00。"
                if self.opts.auto_confirm:
                    print("Clarification:", question)
                    raise Stop("NEEDS_USER") from exc
                reply = self.answer(question)["user_reply"]
                self.freeze(reply)
                self.messages.append({"role": "user", "content": reply})
            self.run_loop(client, prompt)
        finally:
            elapsed = round(self.elapsed(), 3)
            self.current.update({k:self.stats[k]-v for k,v in before_calls.items()})
            self.current.update(active_ms=round(elapsed*1000),wall_ms=round((clock()-self.round_start)*1000),
                                active_sec=elapsed, renders=self.renders, render_count=self.renders, vision_attempts=self.looks,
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
        self.stats["failure_code"]=None if status in ("DELIVERED","NEEDS_USER") else status
        self.stats["status"] = status
        self.flush()
        return status


def cases():
    return [json.loads(line) for line in (EVAL/"cases.jsonl").read_text(encoding="utf-8").splitlines() if line]


def skill_trials():
    return [json.loads(line) for line in (EVAL/"skill_trials.jsonl").read_text(encoding="utf-8").splitlines() if line]


def options(argv=None):
    p = argparse.ArgumentParser(description="DeepSeek poster Skill test host (channel A)")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recover-registration",type=Path)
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
    p.add_argument("--max-turns", type=int, default=45, choices=range(1, 66), metavar="1..65")
    p.add_argument("--thinking", choices=["enabled", "disabled", "default"], default="disabled")
    args = p.parse_args(argv)
    if args.prompt is not None and not args.prompt.strip():
        p.error("empty prompt")
    return args


def main(argv=None, *, session_type=Session):
    args = options(argv)
    if args.recover_registration:
        folder=args.recover_registration.resolve()
        receipt=register(folder)
        log=folder/"telemetry.json"
        if log.exists():
            tel=json.loads(log.read_text(encoding="utf-8"))
            if tel.get("task_id")==receipt["task"] and tel.get("registration")=="failed":
                # Preserve original deadline/registration failure in the SLA denominator.
                tel["recovery"]=dict(revision=receipt["revision"],registration="simulated_local")
                save(log,tel)
        print("Local receipt",receipt["revision"])
        return 0
    if args.list:
        for row in cases() + skill_trials():
            print(row["case_id"], row["split"], len(row["turns"]))
        return 0
    selected = []
    for key in args.case or []:
        hits = [c for c in cases() + skill_trials() if key in (c["case_id"], c["case_id"].split("_")[0])]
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
    batch = []
    for case in selected:
        s = session_type(out/case["case_id"], args, case)
        status = s.execute(client)
        batch.append(s.stats)
        timing = timing_report(batch)
        save(out / "timing.json", timing)
        row = timing["tasks"][-1]
        print(case["case_id"], status, s.stats["elapsed_sec"], "s",
              "model", row["model_ms"]/1000, "s", "render+inspect", row["render_and_inspect_ms"]/1000, "s",
              flush=True)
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
