"""Neutral projection of the host content. No coordinates, styles or template selection for content."""

from .common import ident, require


def inventory(job):
    slots = {}
    for key, slot in job["slots"].items():
        sk = ident(key)
        elt = (
            f'<div id="{sk}" data-slot="{sk}"></div>'
            if slot["kind"] == "background"
            else f'<img id="{sk}" data-slot="{sk}">'
        )
        slots.setdefault(slot.get("group"), []).append(elt)
    items = slots.pop(None, [])
    previous = None
    for fact in job["facts"]:
        key, g = ident(fact["id"]), fact.get("group")
        if g != previous:
            if previous:
                items.extend(slots.pop(previous, []))
                items.append("</section>")
            if g:
                items.append(f'<section id="{ident(g)}" data-group="{g}">')
            previous = g
        items.append(f'<div id="{key}" data-fact="{key}"></div>')
    if previous:
        items.extend(slots.pop(previous, []))
        items.append("</section>")
    for g, content in slots.items():
        items.extend([f'<section id="{ident(g)}" data-group="{g}">', *content, "</section>"])
    return "\n".join(items)


def surface(job, css, body=None):
    """A payload for the regular P1 validator, never an HTML serving path."""
    c = job["canvas"]
    width = c["width"]
    height = c.get("height")
    fixed = f"height:{height}px;" if height else ""
    require(isinstance(css, str) and 0 < len(css) <= 120000 and "<" not in css, "BAD_CSS")
    if body is None:
        body = inventory(job)
    require(isinstance(body, str) and len(body) <= 180000, "HTML_LIMIT")
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>'
        "*{box-sizing:border-box;margin:0;padding:0}body{margin:0}"
        f"#canvas{{width:{width}px;{fixed}position:relative;overflow:hidden}}"
        "\n"
        + css
        + '\n</style></head><body><main id="canvas" data-canvas>\n'
        + body
        + "\n</main></body></html>"
    )


def planned_body(job, plan, art):
    """Execute only the author's explicit segmentation. Original characters come from the host."""
    import html

    require(
        type(plan) is dict and set(plan) <= {"headline", "lines", "flow_from", "focus", "why", "gap"},
        "BAD_INTENT",
    )
    fields = {f["id"]: f for f in job["facts"]}
    groups = {f.get("group") for f in fields.values() if f.get("group")}
    headline = plan.get("headline", "")
    lines = plan.get("lines", [])
    start = plan.get("flow_from", "")
    require(
        all(isinstance(s, str) for s in (headline, start, plan.get("why", "")))
        and len(plan.get("why", "")) <= 500,
        "BAD_INTENT",
    )
    require(not headline or headline in fields, "UNKNOWN_HEADLINE")
    require(plan.get("focus", "") in ("", "whole", "detail", "ambient", "none"), "BAD_FOCUS")
    require(type(lines) is list and len(lines) <= 12, "BAD_LINES")
    body = inventory(job)
    if lines:
        require(
            headline in fields and all(isinstance(s, str) and s.strip() for s in lines), "BAD_LINES"
        )
        source = fields[headline]["text"]
        # Ignore whitespace only for locating line boundaries. Copy all original spaces verbatim.
        pieces = ["".join(s.split()) for s in lines]
        # Some hosts mirror the entire field list as one line per field. Accept only
        # the lossless case in approved order. Never borrow text from another field.
        if pieces == ["".join(f["text"].split()) for f in job["facts"]]:
            pieces = ["".join(source.split())]
        indices = [i for i, ch in enumerate(source) if not ch.isspace()]
        require("".join(pieces) == "".join(source.split()), "LINE_SOURCE_MISMATCH", headline)
        ends = [0]
        at = 0
        for part in pieces[:-1]:
            at += len(part)
            ends.append(indices[at])
        ends.append(len(source))
        marked = "<br>".join(html.escape(source[a:b], quote=False) for a, b in zip(ends, ends[1:]))
        tag = f'data-fact="{headline}">'
        require(body.count(tag) == 1, "BAD_HEADLINE")
        body = body.replace(tag, tag + marked, 1)
    gap = plan.get("gap", 0)
    require(type(gap) in (int, float) and 0 <= gap <= 16000, "BAD_FLOW_GAP")
    if art:
        pose = art["placement"]
        # Geometry and the registered image are host-bound. Leave all visual overlays to the author.
        x, y, w, h = pose["slot"]
        px, py = pose["position"]
        require(
            all(type(k) in (int, float) for k in (x, y, w, h, px, py))
            and pose["fit"] in ("cover", "contain"),
            "BAD_PLACEMENT",
        )
        pos = f"position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;background-size:{pose['fit']};background-position:{px * 100}% {py * 100}%;background-repeat:no-repeat"
        body = body.replace('data-slot="artwork">', f'data-slot="artwork" style="{pos}">', 1)
    if start:
        require(art and start in (groups | set(fields)), "BAD_FLOW_START")
        # Do not split an atomic fact group. The supplied first flow item can be a group or a field.
        start = fields.get(start, {}).get("group", start)
        token = (
            f'<section id="{start}" data-group=' if start in groups else f'<div id="{start}" data-fact='
        )
        require(body.count(token) == 1, "BAD_FLOW_START")
        a, b = body.split(token, 1)
        slot = art["placement"]["slot"]
        bottom = slot[1] + slot[3] + gap
        require(0 < bottom <= 16000, "BAD_FLOW_BAND")
        body = (
            f'<header class="opening" style="min-height:{bottom}px;display:flow-root;isolation:isolate">{a}</header>\n'
            + token
            + b
        )
    return body
