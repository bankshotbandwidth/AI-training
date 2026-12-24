"""Pinned local typefaces. No semantic routing, style ranking or automatic substitution."""

import json
import os
from pathlib import Path

from .common import ORIGIN, Reject, digest, read_regular, require

ROOT = Path(__file__).resolve().parents[1] / "assets" / "fonts"
CATALOG = "563a994f17107162f7af3351c18e9da10a2253be71541ebeeb4979ad73904c68"
PREFIX = ORIGIN + "type/"


def catalog():
    file = ROOT / "catalog.json"
    require(file.resolve() == file, "FONT_CATALOG_PATH")
    raw = read_regular(file, 100000)
    require(digest(raw) == CATALOG, "FONT_CATALOG_HASH")
    return {f["alias"]: f for f in json.loads(raw)["fonts"]}


def menu():
    return dict(
        preview="assets/fonts/font-preview.webp",
        faces=[
            {key: face[key] for key in ("alias", "label", "weight", "style")}
            for face in catalog().values()
        ],
    )


def data(face):
    f = ROOT / face["file"]
    require(f.parent == ROOT and f.resolve() == f, "FONT_PATH")
    raw = read_regular(f, 16_000_000)
    require(digest(raw) == face["sha256"], "FONT_HASH", face["alias"])
    return raw


class LocalFaces:
    """Only the aliases in a pinned manifest have routes. Fonts load on first use."""

    def __init__(self):
        self.faces = catalog()
        self.failed = []
        self.served = set()

    def declarations(self):
        lines = []
        for key, face in self.faces.items():
            kind = "woff2" if face["file"].endswith(".woff2") else "truetype"
            weights = " ".join(map(str, face["weight"]))
            lines.append(
                f'@font-face{{font-family:"{key}";src:url("{PREFIX}{key}") format("{kind}");font-weight:{weights};font-display:block}}'
            )
        return "".join(lines)

    def route(self, route):
        req = route.request
        key = req.url[len(PREFIX) :]
        if req.method != "GET" or req.resource_type != "font" or key not in self.faces:
            self.failed.append("unregistered")
            return route.abort()
        face = self.faces[key]
        try:
            raw = data(face)
        except (Reject, OSError):
            self.failed.append(key)
            return route.abort()
        self.served.add(key)
        return route.fulfill(
            status=200, body=raw, content_type="font/" + face["file"].rsplit(".", 1)[1]
        )

    def ready(self, page):
        page.evaluate(
            "async()=>{document.documentElement.getBoundingClientRect();await document.fonts.ready}"
        )
        require(not self.failed, "FONT_LOAD", self.failed[0] if self.failed else "")
        require(page.evaluate("Array.from(document.fonts).every(f=>f.status!=='error')"), "FONT_LOAD")

    def inspect(self, page):
        """Report actual platform runs, not merely the requested CSS list or fonts.ready."""
        requested = page.evaluate("""()=>Array.from(document.querySelectorAll('[data-fact]'),e=>{
        const s=getComputedStyle(e);return [e.dataset.fact,s.fontFamily,s.fontWeight]})""")
        session = page.context.new_cdp_session(page)
        fields = []
        try:
            session.send("DOM.enable")
            session.send("CSS.enable")
            doc = session.send("DOM.getDocument")["root"]["nodeId"]
            nodes = session.send("DOM.querySelectorAll", dict(nodeId=doc, selector="[data-fact]"))[
                "nodeIds"
            ]
            require(len(nodes) == len(requested) and len(nodes) <= 300, "FONT_NODE_COUNT")
            for node, (key, stack, weight) in zip(nodes, requested):
                runs = session.send("CSS.getPlatformFontsForNode", dict(nodeId=node))["fonts"]
                first = stack.split(",")[0].strip().strip('"').strip("'")
                alias = next((a for a in self.faces if a.casefold() == first.casefold()), None)
                face = self.faces.get(alias)
                actual = [
                    dict(
                        family=r["familyName"],
                        postscript=r.get("postScriptName", ""),
                        glyphs=r["glyphCount"],
                        web=r["isCustomFont"],
                    )
                    for r in runs
                    if r["glyphCount"]
                ]
                state = "untracked" if not face else "unknown"
                if face and actual:
                    matches = [
                        r["web"]
                        and alias in self.served
                        and (
                            r["family"] in face["nativeNames"]
                            or r["postscript"] == face["postscript"]
                            or (
                                len(face["weight"]) == 2
                                and r["postscript"].startswith(face["postscript"] + "_")
                            )
                        )
                        for r in actual
                    ]
                    state = "matched" if all(matches) else ("mixed" if any(matches) else "fallback")
                fields.append(
                    dict(
                        id=key,
                        requested=first[:96],
                        weight=weight,
                        available=face["weight"] if face else None,
                        actual=actual,
                        state=state,
                    )
                )
        finally:
            session.detach()
        return dict(loaded=sorted(self.served), fields=fields)


def summary(report):
    info = report.get("typography", {})
    return dict(
        loaded=info.get("loaded", []),
        review=[
            dict(
                id=x["id"],
                requested=x["requested"],
                state=x["state"],
                actual=[r["family"] for r in x["actual"]],
                weight=x["weight"],
                available=x["available"],
            )
            for x in info.get("fields", [])
            if x["state"] in ("mixed", "fallback", "unknown")
            or (x["available"] and not x["available"][0] <= float(x["weight"]) <= x["available"][-1])
        ],
    )


def browser_options():
    opts = dict(
        chromium_sandbox=True,
        headless=True,
        args=[
            "--disable-dev-shm-usage",
            "--disable-background-networking",
            "--disable-extensions",
            "--disable-sync",
            "--disable-component-update",
            "--disable-breakpad",
            "--host-resolver-rules=MAP * ~NOTFOUND",
        ],
    )
    if os.environ.get("PLAYWRIGHT_CHROMIUM_PATH"):
        opts["executable_path"] = os.environ["PLAYWRIGHT_CHROMIUM_PATH"]
    return opts


def trial(job, request):
    from playwright.sync_api import Error, TimeoutError, sync_playwright

    """Measure an approved single field at author-supplied sizes. Never save a proposal."""
    require(set(request) == {"id", "width", "options"}, "BAD_FONT_TRIAL")
    word = next((r["text"] for r in job["facts"] if r["id"] == request["id"]), None)
    require(word and len(word) <= 400 and "\n" not in word and "\r" not in word, "TRIAL_FIELD")
    width = request["width"]
    require(type(width) in (float, int) and 0 < width <= job["canvas"]["width"], "TRIAL_WIDTH")
    local = LocalFaces()
    options = request["options"]
    require(type(options) is list and 1 <= len(options) <= 6, "TRIAL_OPTIONS")
    for x in options:
        require(type(x) is dict and set(x) == {"family", "weight", "size", "tracking"}, "TRIAL_STYLE")
        require(type(x["family"]) is str and x["family"] in local.faces, "TRIAL_FAMILY")
        require(
            type(x["weight"]) is int
            and 1 <= x["weight"] <= 1000
            and type(x["size"]) in (int, float)
            and 1 <= x["size"] <= 1000
            and type(x["tracking"]) in (int, float)
            and -100 <= x["tracking"] <= 100,
            "TRIAL_VALUES",
        )
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**browser_options(), timeout=9000)
            try:
                page = browser.new_page(
                    offline=True,
                    java_script_enabled=False,
                    service_workers="block",
                    accept_downloads=False,
                )
                page.set_default_timeout(7000)

                def route(r):
                    if r.request.url == ORIGIN and r.request.resource_type == "document":
                        return r.fulfill(
                            status=200,
                            content_type="text/html;charset=utf-8",
                            headers={
                                "Content-Security-Policy": "default-src 'none';style-src 'unsafe-inline';font-src 'self'"
                            },
                            body='<!doctype html><html lang="zh-CN"><style>'
                            + local.declarations()
                            + "</style><body></body></html>",
                        )
                    if r.request.url.startswith(PREFIX):
                        return local.route(r)
                    return r.abort()

                page.route("**/*", route)
                page.goto(ORIGIN)
                page.evaluate(
                    """([word,opts])=>opts.forEach((o,i)=>{
                  const s=document.createElement('span');s.dataset.fact='sample'+i;
                  s.textContent=word;Object.assign(s.style,{display:'block',width:'max-content',whiteSpace:'pre',fontFamily:o.family+',sans-serif',fontWeight:o.weight,fontSize:o.size+'px',letterSpacing:o.tracking+'px',fontSynthesis:'none'});
                  document.body.append(s)
                })""",
                    [word, options],
                )
                local.ready(page)
                readings = page.evaluate(
                    "()=>Array.from(document.querySelectorAll('span'),s=>s.getBoundingClientRect().width)"
                )
                audit = local.inspect(page)
                return dict(
                    id=request["id"],
                    width=width,
                    unit="CSS px",
                    trials=[
                        dict(
                            **o,
                            measured=round(n, 2),
                            remaining=round(width - n, 2),
                            state=t["state"],
                            actual=t["actual"],
                            available=t["available"],
                        )
                        for o, n, t in zip(options, readings, audit["fields"])
                    ],
                )
            finally:
                browser.close()
    except (TimeoutError, Error) as exc:
        raise Reject("FONT_TRIAL_BROWSER") from exc
