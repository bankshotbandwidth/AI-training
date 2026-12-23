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
