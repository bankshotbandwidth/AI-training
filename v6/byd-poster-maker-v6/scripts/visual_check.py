"""Reversible paint probes. Sampling never changes the saved screenshot."""

import io
import math
import re

import numpy as np
from PIL import Image

from .common import Reject, require
from .readability import CONTRAST_REFERENCE, measure_ink, ratios

HIDE_INK = """() => {
 const style=document.createElement('style');
 style.textContent='[data-fact], [data-fact] *{ -webkit-text-fill-color:transparent!important;'+
   '-webkit-text-stroke-color:transparent!important;text-shadow:none!important;text-decoration-color:transparent!important}'+
   'svg [data-fact],svg [data-fact] *,[data-fact] text{fill:transparent!important;stroke:transparent!important}';
 for(const el of document.querySelectorAll('[data-fact], [data-fact] *')){
    if(getComputedStyle(el).backgroundClip.includes('text')){
      el.setAttribute('data-probe-gradient','');
    }
 }
 style.textContent+='[data-probe-gradient]{background-image:none!important}';
 style.id='probe--text';document.head.append(style);
}"""
RESTORE_INK = """()=>{document.head.lastElementChild.remove();
 for(const el of document.querySelectorAll('[data-probe-gradient]'))el.removeAttribute('data-probe-gradient');}"""


def rgb(blob):
    with Image.open(io.BytesIO(blob)) as im:
        return np.array(im.convert("RGB"), dtype=np.uint8)


def crop(box, shape):
    x, y, w, h = box
    return (
        slice(max(0, math.floor(y)), min(shape[0], max(0, math.ceil(y + h)))),
        slice(max(0, math.floor(x)), min(shape[1], max(0, math.ceil(x + w)))),
    )


def delta(a, b):
    return np.maximum(a, b) - np.minimum(a, b)


def probe_coverage(page, snapshot, shape):
    """Measure where glyphs are painted regardless of their normal colour or the backdrop."""
    frames = []
    for fill in ("black", "white"):
        page.evaluate(
            """fill=>{
          const sheet=document.createElement('style');
          sheet.textContent='[data-fact], [data-fact] *{-webkit-text-fill-color:'+fill+'!important;'+
            '-webkit-text-stroke-color:transparent!important;text-decoration-color:transparent!important;text-shadow:none!important}'+
            'svg [data-fact],svg [data-fact] *,[data-fact] text{fill:'+fill+'!important;stroke:none!important}';
          document.head.append(sheet);
        }""",
            fill,
        )
        try:
            raster = rgb(snapshot())
            require(raster.shape == shape, "UNSTABLE_LAYOUT")
            frames.append(raster)
        finally:
            page.evaluate("()=>document.head.lastElementChild.remove()")
    return delta(*frames).min(axis=2)


def check_ink(page, snapshot, before, dom, *, measured=None, layout=None):
    page.evaluate(HIDE_INK)
    try:
        after = rgb(snapshot())
    finally:
        page.evaluate(RESTORE_INK)
    require(before.shape == after.shape, "UNSTABLE_LAYOUT")
    if layout is not None:
        mask = probe_coverage(page, snapshot, before.shape)
        layout["ink"] = measure_ink(before, after, mask, layout)
        del mask
    changed = delta(before, after).max(axis=2)
    minima = {}
    for c in dom["chars"]:
        region = crop(c["b"], changed.shape)
        pixels = changed[region]
        if not pixels.size or pixels.max() < 4:
            raise Reject("TEXT_NOT_PAINTED", c["key"], "glyph " + str(c["offset"]))
        if not c["important"]:
            continue
        mask = pixels > max(3, float(pixels.max()) * 0.65)
        contrast = ratios(before[region][mask], after[region][mask])
        score = float(np.median(contrast))
        minima[c["key"]] = min(minima.get(c["key"], 100), score)
        if score < 1.12:
            raise Reject("TEXT_INVISIBLE", c["key"], "glyph " + str(c["offset"]))
    if measured is not None:
        measured.update(minima)
    return [
        {"code": "CHECK_CONTRAST", "where": k, "estimate": round(x, 2)}
        for k, x in minima.items()
        if x < CONTRAST_REFERENCE
    ]


def groups(slots):
    """Group disjoint placements to avoid a full screenshot for each small icon."""
    batches = []

    def intersects(a, b):
        x, y, w, h = a["b"]
        x2, y2, w2, h2 = b["b"]
        return min(x + w, x2 + w2) > max(x, x2) and min(y + h, y2 + h2) > max(y, y2)

    for slot in slots:
        for batch in batches:
            if not any(intersects(slot, b) for b in batch):
                batch.append(slot)
                break
        else:
            batches.append([slot])
    return batches


def check_paint(page, snapshot, before, dom):
    probes = {}
    for batch in groups(dom["slots"]):
        # Hold gradients, background colours and every other layer constant. Only mute the
        # actual bound bitmap, so an opaque overlay cannot pass as evidence of image paint.
        saved = page.evaluate(
            r"""batch => batch.map(a=>{
            const el=[...document.querySelectorAll('[data-slot]')].find(z=>z.dataset.slot===a.slot);
            const old=el.getAttribute('style');
            if(a.image) el.style.setProperty('opacity','0','important');
            else {
                const css=getComputedStyle(el).backgroundImage;
                el.style.setProperty('background-image',css.replace(/url\("[^"]+"\)/g,'none'),'important');
            }
            return [a.slot,old];
        })""",
            batch,
        )
        try:
            muted = rgb(snapshot())
        finally:
            page.evaluate(
                """saved=>{for(const [key,old] of saved){
                const el=[...document.querySelectorAll('[data-slot]')].find(z=>z.dataset.slot===key);
                if(old===null)el.removeAttribute('style');else el.setAttribute('style',old);
            }}""",
                saved,
            )
        require(muted.shape == before.shape, "UNSTABLE_LAYOUT")
        for a in batch:
            key = a["slot"]
            region = crop(a["b"], before.shape)
            changed = delta(before[region], muted[region]).max(axis=2) > 3
            ratio = float(changed.mean()) if changed.size else 0
            require(ratio > 0.0005, "ASSET_NOT_PAINTED", key)
            probes[key] = round(ratio, 5)
    return probes


def _offset(token, space, slot):
    # Computed keywords become percentages. Edge offsets can become calc(100% - Npx).
    number = r"([+-]?(?:\d+\.?\d*|\.\d+))"
    pair = re.fullmatch(number + r"(%|px)", token)
    if pair:
        return float(pair[1]) * (space / 100 if pair[2] == "%" else 1)
    expr = re.fullmatch(r"calc\(" + number + r"% ([+-]) " + number + r"px\)", token)
    require(expr is not None, "IMAGE_POSITION", slot)
    return space * float(expr[1]) / 100 + (1 if expr[2] == "+" else -1) * float(expr[3])


def _solid_image(a, im, region):
    """Project source alpha into the CSS capture, excluding padding and letterboxing."""
    slot = a["slot"]
    require(a["contentBox"] is not None, "IMAGE_TRANSFORM", slot)
    left, top, w, h = a["contentBox"]
    require(min(w, h) > 0, "IMAGE_SIZE", slot)
    fit = a["fit"]
    require(fit in ("fill", "contain", "cover", "scale-down"), "IMAGE_FIT", slot)
    if fit == "fill":
        dw, dh = w, h
    else:
        factor = (max if fit == "cover" else min)(w / im.width, h / im.height)
        if fit == "scale-down":
            factor = min(1.0, factor)
        dw, dh = im.width * factor, im.height * factor
    parts = re.findall(r"calc\([^()]*\)|\S+", a["objectPosition"])
    require(len(parts) == 2, "IMAGE_POSITION", slot)
    dx, dy = (_offset(parts[0], w - dw, slot), _offset(parts[1], h - dh, slot))
    require(min(dx, dy, w - dw - dx, h - dh - dy) >= -1, "ATTACHMENT_CROPPED", slot)
    rows, cols = region
    x = round(left + dx) - cols.start
    y = round(top + dy) - rows.start
    size = (max(1, round(dw)), max(1, round(dh)))
    require(min(size) >= 4, "ATTACHMENT_TINY", slot)
    alpha = im.convert("RGBA").getchannel("A").resize(size)
    box = Image.new("L", (cols.stop - cols.start, rows.stop - rows.start))
    box.paste(alpha, (x, y))
    return np.array(box) > 220


def check_foreground(page, snapshot, dom, resources):
    """Measure effective transmittance for protected <img> placements, including overlays
    that are transparent to pointer events. Probe black/white through original alpha."""
    for batch in groups([s for s in dom["slots"] if s["image"] and not resources[s["asset"]].payload]):
        states = []
        for filt in ("brightness(0)", "brightness(0) invert(1)"):
            rule = "\n".join(
                '[data-slot="' + a["slot"] + '"]{filter:' + filt + "!important}" for a in batch
            )
            page.evaluate(
                "s=>{let n=document.createElement('style');n.textContent=s;document.head.append(n)}",
                rule,
            )
            states.append(rgb(snapshot()))
            page.evaluate("()=>document.head.lastElementChild.remove()")
        for a in batch:
            region = crop(a["b"], states[0].shape)
            diff = delta(states[0][region], states[1][region]).max(axis=2)
            h, w = diff.shape
            require(h >= 4 and w >= 4, "ATTACHMENT_TINY", a["slot"])
            with Image.open(io.BytesIO(resources[a["asset"]].body)) as im:
                solid = _solid_image(a, im, region)
            solid[[0, -1], :] = False
            solid[:, [0, -1]] = False
            if solid.any():
                require(float((diff[solid] > 178).mean()) >= 0.98, "ATTACHMENT_OBSCURED", a["slot"])
