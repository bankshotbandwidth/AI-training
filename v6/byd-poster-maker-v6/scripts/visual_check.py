"""Reversible paint probes. Sampling never changes the saved screenshot."""

import io
import math

import numpy as np
from PIL import Image

from .common import Reject, require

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


LUM = np.linspace(0, 1, 256)
LUM = np.where(LUM <= 0.04045, LUM / 12.92, ((LUM + 0.055) / 1.055) ** 2.4)


def check_ink(page, snapshot, before, dom, *, measured=None):
    page.evaluate(HIDE_INK)
    after = rgb(snapshot())
    page.evaluate(RESTORE_INK)
    require(before.shape == after.shape, "UNSTABLE_LAYOUT")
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
        light = [LUM[im[region][mask]] @ [0.2126, 0.7152, 0.0722] for im in (before, after)]
        contrast = (np.maximum(*light) + 0.05) / (np.minimum(*light) + 0.05)
        score = float(np.median(contrast))
        minima[c["key"]] = min(minima.get(c["key"], 100), score)
        if score < 1.12:
            raise Reject("TEXT_INVISIBLE", c["key"], "glyph " + str(c["offset"]))
    if measured is not None:
        measured.update(minima)
    return [
        {"code": "CHECK_CONTRAST", "where": k, "estimate": round(x, 2)}
        for k, x in minima.items()
        if x < 3.0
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
                alpha = im.convert("RGBA").getchannel("A")
                if a["fit"] in ("contain", "scale-down"):
                    scale = min(
                        w / im.width, h / im.height, 1.0 if a["fit"] == "scale-down" else math.inf
                    )
                    dw, dh = max(1, round(im.width * scale)), max(1, round(im.height * scale))
                    box = Image.new("L", (w, h))
                    box.paste(alpha.resize((dw, dh)), ((w - dw) // 2, (h - dh) // 2))
                    alpha = box
                else:
                    alpha = alpha.resize((w, h))
                solid = np.array(alpha) > 220
            solid[[0, -1], :] = False
            solid[:, [0, -1]] = False
            if solid.any():
                require(float((diff[solid] > 178).mean()) >= 0.98, "ATTACHMENT_OBSCURED", a["slot"])
