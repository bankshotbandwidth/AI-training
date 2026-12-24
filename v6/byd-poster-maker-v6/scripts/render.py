"""Headless rendering. No local file or arbitrary network routes in the browser."""

import math
import time
from pathlib import Path

from playwright.sync_api import Error, TimeoutError, sync_playwright

from .attachment import check_bindings
from .binding import layer_media
from .common import ASSET, MAX_PIXELS, MAX_SIDE, ORIGIN, Reject, digest, require
from .export import export
from .facts import check_copy
from .measurements import measure
from .resources import load
from .security import CSP, sanitize
from .typography import PREFIX, LocalFaces, browser_options
from .visual_check import check_foreground, check_ink, check_paint, rgb

DOM_JS = Path(__file__).with_name("dom_check.js").read_text(encoding="utf-8")
MEASURE = """() => {
 const el=document.querySelector('[data-canvas]');
 if(!el) return null;
 const r=el.getBoundingClientRect();
 return [r.x,r.y,r.width,r.height,document.documentElement.scrollWidth,document.documentElement.scrollHeight];
}"""


def geometry(c, dims):
    require(dims is not None, "CANVAS_MISSING")
    x, y, w, h, sw, sh = dims
    require(x == 0 and y == 0 and w == c["width"] and h >= 1, "CANVAS_GEOMETRY", detail=str(dims[:4]))
    h = math.ceil(h)  # Chromium clips fractional CSS edges outward
    require("height" not in c or h == c["height"], "HEIGHT_MISMATCH", detail=str(h))
    if "ratio" in c:
        a, b = c["ratio"]
        require(abs(w * b - h * a) <= a / 2, "CANVAS_RATIO", detail=str([w, h]))
    require(sw <= w + 1 and sh <= max(h, c.get("viewport", 720)) + 1, "PAGE_OVERFLOW")
    s = c["scale"]
    size = (round(w * s), round(h * s))
    require(w * s == size[0] and h * s == size[1], "FRACTIONAL_PIXEL")
    require(
        max(size) <= MAX_SIDE and size[0] * size[1] <= MAX_PIXELS and w * h <= 12_000_000,
        "CANVAS_LIMIT",
    )
    return size


def render(job, input_dir, draft, stage, *, observed=None):
    started = time.monotonic()
    report = {"mode": job["mode"], "draft_sha256": digest(draft), "visual_review": "not_performed"}
    resources = load(input_dir / "assets", job["assets"])
    fonts = LocalFaces()
    try:
        doc = sanitize(draft.decode("utf-8"), resources, job, local_faces=fonts)
    except (UnicodeError, RecursionError) as exc:
        raise Reject("HTML_PARSE") from exc
    seen = set()
    blocked = []

    def serve(route):
        req = route.request
        headers = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=300"}
        if req.url == ORIGIN and req.resource_type == "document" and req.method == "GET":
            headers["Content-Security-Policy"] = CSP
            return route.fulfill(
                status=200, body=doc, content_type="text/html; charset=utf-8", headers=headers
            )
        if req.url.startswith(PREFIX):
            return fonts.route(route)
        if req.url.startswith(ASSET) and req.method == "GET":
            key = req.url[len(ASSET) :]
            if key in resources:
                res = resources[key]
                if req.resource_type == res.mime.split("/")[0]:
                    seen.add(key)
                    return route.fulfill(
                        status=200, body=res.body, content_type=res.mime, headers=headers
                    )
        blocked.append(req.resource_type)
        route.abort()

    c = job["canvas"]
    abort = []
    try:
        with sync_playwright() as pw:
            options = browser_options()
            b = pw.chromium.launch(**options, timeout=9000)
            try:
                report["chromium"] = b.version
                ctx = b.new_context(
                    java_script_enabled=False,
                    service_workers="block",
                    accept_downloads=False,
                    device_scale_factor=c["scale"],
                    viewport={"width": c["width"], "height": c.get("viewport", 720)},
                )
                ctx.route("**/*", serve)
                page = ctx.new_page()
                page.on(
                    "console",
                    lambda m: abort.append("CSP") if "Content Security Policy" in m.text else None,
                )
                page.on("crash", lambda _: abort.append("CRASH"))
                page.set_default_timeout(5000)
                page.goto(ORIGIN, wait_until="load", timeout=8000)
                fonts.ready(page)
                require(not (blocked or abort), "BLOCKED_LOAD")
                report["gradient_slots"] = layer_media(page, job)
                dims = page.evaluate(MEASURE)
                size = geometry(c, dims)
                report["canvas"] = {"width": dims[2], "height": math.ceil(dims[3]), "scale": c["scale"]}
                dom = page.evaluate(DOM_JS, {"origin": ASSET})
                require(not (blocked or abort), "BLOCKED_LOAD")
                report["facts"] = check_copy(job, dom)
                # Never save raw computed CSS (font names can be author-provided).
                for item in dom["flow"]:
                    item["style"] = digest(repr(item["style"]).encode())
                report["flow"] = dom["flow"]
                # No extra page or screenshots. Measurements cannot choose or modify a layout.
                try:
                    geometry_report = measure(page, report["canvas"])
                except (Error, ValueError, TypeError, KeyError, ArithmeticError):
                    geometry_report = None
                if geometry_report:
                    report["measurements"] = geometry_report
                    if observed is not None:
                        observed.update(geometry_report)
                if dom["issues"]:
                    if observed is not None:
                        observed["issues"] = dom["issues"]
                    i = dom["issues"][0]
                    raise Reject(i["code"], i["where"], i["detail"])
                regions = check_bindings(job, dom, resources)
                require({s["asset"] for s in dom["slots"]} <= seen, "ASSET_NOT_LOADED")
                require(
                    page.evaluate("Array.from(document.fonts).every(f=>f.status!=='error')"),
                    "FONT_LOAD",
                )
                report.update(
                    assets=sorted(seen),
                    slots=len(dom["slots"]),
                    inline_svg=dom["svgs"],
                    lines=len(dom["lines"]),
                    glyphs=len(dom["chars"]),
                )
                report["typography"] = fonts.inspect(page)
                canvas = page.locator("[data-canvas]")
                # Keep a single immutable production capture. Probes only affect temporary paints.
                png = canvas.screenshot(type="png")

                def snapshot():
                    return canvas.screenshot(scale="css", type="png")

                base = rgb(snapshot() if c["scale"] != 1 else png)
                minima = {}
                try:
                    report["warnings"] = check_ink(
                        page, snapshot, base, dom, measured=minima, layout=geometry_report
                    )
                finally:
                    if observed is not None and geometry_report and "ink" in geometry_report:
                        observed["ink"] = geometry_report["ink"]
                if geometry_report:
                    for item in geometry_report["fields"]:
                        if item["id"] in minima:
                            item["contrast_estimate"] = round(minima[item["id"]], 2)
                report["paint_delta"] = check_paint(page, snapshot, base, dom)
                check_foreground(page, snapshot, dom, resources)
                # A locator capture may scroll a tall bordered element to its padding edge.
                # Compare the original coordinates only after restoring the same viewport origin.
                page.evaluate("window.scrollTo({left:0,top:0,behavior:'instant'})")
                require(page.evaluate(MEASURE) == dims, "UNSTABLE_LAYOUT")
                if geometry_report:
                    after = measure(page, report["canvas"])
                    initial = [q["line_rects"] for q in geometry_report["fields"]]
                    require(
                        initial == [q["line_rects"] for q in after["fields"]]
                        and after["media"] == geometry_report["media"],
                        "UNSTABLE_LAYOUT",
                    )
                require(not (blocked or abort), "BLOCKED_LOAD")
                report["network"] = {"blocked": len(blocked), "external_allowed": False}
            finally:
                b.close()
    except TimeoutError as exc:
        raise Reject("BROWSER_TIMEOUT") from exc
    except Error as exc:
        raise Reject(
            "BROWSER_UNAVAILABLE" if "chromium" not in report else "BROWSER_ERROR",
            detail="Check Chromium installation, sandbox and host permissions",
        ) from exc
    export(stage, png, size, job, regions, report)
    report["elapsed_s"] = round(time.monotonic() - started, 3)
    return report
