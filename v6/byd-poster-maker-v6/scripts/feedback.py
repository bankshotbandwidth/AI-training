"""Non-authoritative diagnostics. Report multiple structural problems without quoting business copy."""

import re

import html5lib


def hints(raw, job):
    """Describe the unbound draft only. Never mutate it, approve it or render it a second time."""
    doc = html5lib.parse(raw.decode(), namespaceHTMLElements=False)
    facts = {f["id"]: f for f in job["facts"]}
    slots = job["slots"]
    problems = []
    for node in doc.iter("style"):
        for selector, decl in re.findall(r"([^{}]+)\{([^{}]*)\}", node.text or ""):
            label = re.sub(r"[^a-zA-Z0-9_:#, .-]", "", selector.strip())[-75:]
            if re.search(r"""(?:^|;)\s*content\s*:\s*(?:"[^"]+"|'[^']+')""", decl, re.I):
                problems.append(label + ": content 只能用空串，去掉所有编号和文字。")
            for slot in slots:
                if re.search(r"#" + re.escape(slot) + r"(?![\w-])", selector) and re.search(
                    r"(?:^|;)\s*(?:width|height|opacity)\s*:\s*0(?:px|%)?\s*(?:;|$)", decl
                ):
                    problems.append(slot + ": 图片宽高、透明度不能为零，必须可见。")
    if re.search(rb"url\s*\(|\bsrc\s*=", raw, re.I):
        problems.append("使用空素材标签，不要写任何 url() 或 src，图片和裁区由宿主注入。")
    seen = set()
    if doc.find("body") is None:
        return []
    stack = [(doc.find("body"), "", False)]
    while stack and len(problems) < 32:
        el, group, bound = stack.pop()
        if not isinstance(el.tag, str) or el.tag == "style":
            continue
        group = el.get("data-group", group)
        label = re.sub(r"[^a-zA-Z0-9_-]", "", el.get("class", "").split(" ")[0])[:32]
        place = el.tag.split("}")[-1][:20] + ("." + label if label else "")
        fact, slot = el.get("data-fact"), el.get("data-slot")
        for kind, key, values in [("fact", fact, facts), ("slot", slot, slots)]:
            if not key:
                continue
            if key not in values or (kind, key) in seen:
                problems.append(f"{place}: unknown/duplicate data-{kind}")
                continue
            seen.add((kind, key))
            need = values[key].get("group", "")
            if group != need:
                problems.append(f"{key}: group={need or '(none)'}")
            if kind == "slot":
                required = "div" if values[key]["kind"] == "background" else "img"
                if (required == "img") != (el.tag == "img"):
                    problems.append(f"{key}: use {required}")
            elif len(el) or (el.text or "").strip():
                if "".join(el.itertext()).strip() != values[key]["text"]:
                    problems.append(f"{key}: clear content for host to fill")
        if not (bound or fact) and ((el.text or "").strip() or any((c.tail or "").strip() for c in el)):
            problems.append(place + ": remove literal text, numbers included")
        stack.extend((child, group, bound or bool(fact)) for child in el)
    for kind, values in [("fact", facts), ("slot", slots)]:
        missing = [key for key in values if (kind, key) not in seen]
        if missing:
            problems.append("missing data-" + kind + " " + ",".join(missing[:15]))
    order = [e.get("data-fact") for e in doc.iter() if e.get("data-fact")]
    if job.get("preserve_order") and order != list(facts):
        problems.append("文字顺序须为 " + ",".join(list(facts)[:35]))
    return list(dict.fromkeys(problems))[:18]
