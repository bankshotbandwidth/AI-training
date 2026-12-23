"""Bind text and asset bytes, never layout. A nonempty fact is always checked as authored."""

import re
from xml.etree.ElementTree import Element

from .common import ASSET, require


def bind_document(doc, job):
    texts = {item["id"]: item["text"] for item in job["facts"]}
    defaults = []
    for el in doc.iter():
        fact = el.get("data-fact")
        if fact:
            require(fact in texts, "FACT_EXTRA", fact)
            require(
                el.tag not in ("style", "title", "meta", "img", "head", "html", "body"),
                "FACT_NODE",
                fact,
            )
            if len(el) == 0 and not (el.text or "").strip():
                el.text = texts[fact]
        key = el.get("data-slot")
        if not key:
            continue
        rule = job["slots"].get(key)
        require(rule is not None, "SLOT_MISMATCH", key)
        loc = ASSET + rule["asset"]
        if rule["kind"] != "background":
            require(el.tag == "img", "WRONG_ASSET_KIND", key)
            if not el.get("src"):
                el.set("src", loc)
            continue
        require(el.tag != "img", "WRONG_ASSET_KIND", key)
        props = [f'background-image:url("{loc}")', "background-repeat:no-repeat"]
        # A CSS background otherwise defaults to rendering at intrinsic bitmap size.
        # Supply a zero-specificity natural-fit default, not an author layout override.
        if not ("size" in rule or "position" in rule):
            props.extend(("background-size:contain", "background-position:center"))
        for prop in ("position", "size"):
            if prop in rule:
                value = rule[prop]
                require(
                    isinstance(value, str)
                    and re.fullmatch(
                        r"(?:-?(?:\d*\.)?\d+(?:%|px)|0|top|bottom|left|right|center|cover|contain|auto)(?: (?:-?(?:\d*\.)?\d+(?:%|px)|0|top|bottom|left|right|center|auto))?",
                        value,
                    ),
                    "BAD_CROP",
                    key,
                )
                props.append("background-" + prop + ":" + value)
        if key == "artwork" and rule.get("asset") == "studioArt" and el.get("style"):
            # Preserve a bound image when CSS uses a solid background shorthand.
            # The browser still probes whether this image was actually painted.
            el.set("style", el.get("style") + ";" + props[0])
        defaults.append(':where([data-slot="' + key + '"]){' + ";".join(props) + "}")
    if defaults:
        sheet = Element("style")
        sheet.text = "".join(defaults)
        doc.find("head").insert(0, sheet)


def layer_media(page, job):
    """Compose registered backgrounds under author gradients. URLs never come from CSS here."""
    media = {
        k: ASSET + slot["asset"] for k, slot in job["slots"].items() if slot["kind"] == "background"
    }
    if not media:
        return []
    return page.evaluate(
        r"""async table=>{
       const merged=[];
       for (const el of document.querySelectorAll('[data-slot]')){
         const key=el.getAttribute('data-slot');
         if(!Object.hasOwn(table,key)) continue;
         const current=getComputedStyle(el).backgroundImage;
         if(!/^(?:repeating-)?(?:linear|radial|conic)-gradient\(/.test(current) || /url\(/i.test(current))continue;
         const im=new Image();
         im.src=table[key];
         await im.decode();
         el.style.setProperty('background-image',current+', url("'+table[key]+'")','important');
         merged.push(key);
       }
       return merged;
    }""",
        media,
    )
