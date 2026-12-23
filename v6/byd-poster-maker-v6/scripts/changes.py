"""Checked local style changes and proof-to-proof measurements. No layout selection."""

import io
import math
import re
from itertools import chain

import numpy as np
from PIL import Image

from .common import ident, read_regular, require
from .security import sanitize_css

# Structural HTML, copied text, generated content, global selectors, filters and URLs
# are not part of the local patch surface.
OPTIONS = set(
    """color background-color font-size font-weight letter-spacing line-height
word-spacing word-break overflow-wrap white-space text-align text-wrap text-indent
padding padding-top padding-bottom padding-left padding-right
margin margin-top margin-bottom margin-left margin-right gap row-gap column-gap
top bottom left right width height min-width max-width min-height max-height
border-color border-width border-radius border-top-left-radius border-top-right-radius
border-bottom-left-radius border-bottom-right-radius align-items justify-content
align-self justify-self""".split()
)
DECL = re.compile(r"[-0-9A-Za-z.(),#% +/]+\Z")


def local_rules(job, edits):
    require(isinstance(edits, list) and 0 < len(edits) <= 48, "BAD_EDITS")
    keys = {f["id"] for f in job["facts"]}
    groups = {f["group"] for f in job["facts"] if f.get("group")}
    require(not keys.intersection(groups), "NONUNIQUE_TARGET")
    targeted = set()
    rules = []
    for row in edits:
        require(type(row) is dict and set(row) == {"id", "style"}, "BAD_EDIT")
        i = ident(row["id"])
        require(i in keys | groups and i not in targeted, "OUT_OF_SCOPE", i)
        declarations = row["style"]
        require(type(declarations) is dict and 0 < len(declarations) <= 30, "BAD_EDIT")
        bits = []
        for prop, value in declarations.items():
            require(
                prop in OPTIONS
                and type(value) is str
                and 0 < len(value) <= 150
                and DECL.fullmatch(value)
                and "/*" not in value
                and not re.search(r"(?i)\b(?:url|var|attr|expression)\s*\(", value),
                "EDIT_PROPERTY",
                i,
            )
            bits.append(prop + ":" + value + "!important")
        attribute = "data-fact" if i in keys else "data-group"
        selector = "#canvas [" + attribute + '="' + i + '"]'
        rules.append(selector + "{" + ";".join(bits) + "}")
        targeted.add(i)
    text = "\n" + "\n".join(rules)
    sanitize_css(text, {})
    return text, sorted(targeted)


def scope(job, targets):
    return {f["id"] for f in job["facts"] if f["id"] in targets or f.get("group") in targets}


def plain(report):
    m = report["measurements"]
    return {f["id"]: f for f in m["fields"]}


def warnset(report):
    return {(x["code"], x.get("where", "")) for x in report.get("warnings", [])}


def differences(before, after, areas, scale, protected):
    """Count exactly differing RGB pixels, in strips. No images are modified."""

    def proof(f):
        return Image.open(io.BytesIO(read_regular(f, 192_000_000)), formats=["PNG"])

    with proof(before) as a, proof(after) as b:
        require(a.size == b.size, "RESIZED")
        w, h = a.size
        changed = outside = fixed = 0
        for y in range(0, h, 256):
            d = min(y + 256, h)
            crop = (0, y, w, d)
            mask = np.any(
                np.asarray(a.crop(crop).convert("RGB")) != np.asarray(b.crop(crop).convert("RGB")),
                axis=2,
            )
            if not mask.any():
                continue
            changed += int(mask.sum())

            def inside(box, pad):
                x0, y0, ww, hh = box
                xa = max(0, math.floor(x0 * scale) - pad)
                xb = min(w, math.ceil((x0 + ww) * scale) + pad)
                first = max(0, math.floor(y0 * scale) - pad - y)
                end = min(d - y, math.ceil((y0 + hh) * scale) + pad - y)
                if xa < xb and first < end:
                    return mask[first:end, xa:xb]
                return None

            for q in protected:
                part = inside(q, 0)
                if part is not None:
                    fixed += int(part.sum())
            # Chromium rounds text ranges to CSS pixels. Outward rounding includes antialiasing.
            for q in areas:
                part = inside(q, math.ceil(scale))
                if part is not None:
                    part[:] = False
            outside += int(mask.sum())
    return dict(changed=changed, canvas=w * h, outside=outside, protected=fixed)


def compare(job, old, new, targets, first, second):
    require(
        old["ok"] and new["ok"] and "measurements" in old and "measurements" in new, "NO_MEASUREMENTS"
    )
    require(old["canvas"] == new["canvas"], "RESIZED")
    old_m, new_m = old["measurements"], new["measurements"]
    require(
        old_m["media"] == new_m["media"] and old["assets"] == new["assets"] and old["qr"] == new["qr"],
        "RESOURCE_CHANGED",
    )
    a, b = plain(old), plain(new)
    require(a.keys() == b.keys(), "FACT_SET_CHANGED")
    keys = scope(job, targets)
    require(keys and set(keys) <= set(a), "MISSING_TARGET")
    drift = sorted(k for k in a if k not in keys and a[k] != b[k])
    regions = []
    for m in (old_m, new_m):
        for f in chain(m["fields"], m["groups"]):
            if f["id"] in targets or f["id"] in keys:
                regions.extend([f["rect"], *f.get("line_rects", [])])
    protected = [q["rect"] for q in old_m["media"] if job["slots"][q["id"]]["kind"] != "background"]
    delta = differences(first, second, regions, old["canvas"]["scale"], protected)
    added = sorted(warnset(new) - warnset(old))
    problems = []
    if not delta["changed"]:
        problems.append("NO_CHANGE")
    if delta["outside"] or drift:
        problems.append("OUTSIDE_SCOPE")
    if delta["protected"]:
        problems.append("ATTACHMENT_PIXELS")
    if added:
        problems.append("NEW_WARNINGS")
    return dict(pixels=delta, drift=drift, new_warnings=added, targets=sorted(keys), problems=problems)
