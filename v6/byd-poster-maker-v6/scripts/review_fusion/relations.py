"""P6.2.5 B. Rectangular relations from observed line boxes, never a layout rule."""

import math
import re
import unicodedata
from itertools import combinations

from scripts.measurements import split_lines

NOTE = """先用证据核对观察，再决定是否干预。引用文字以登记原文为准。对位置争议，先核对对应行框、可见边界和媒体框的相对距离。区分容器和字行。框分离时不能把这两项描述成互相覆盖；框相交也不证明字被挡，要结合画面与层次。看实际断行处能否自然连读，避免把语义拆散与普通换行混为一谈。保留用户明确指定的关系，不凭单个数值断言不可读。不把推测或读图误差当作海报事实。在 check 说明冲突与取舍。"""


def edges(box):
    if len(box) != 4 or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in box):
        raise ValueError("non-finite box")
    x, y, w, h = box
    if w < 0 or h < 0:
        raise ValueError("negative extent")
    return x, y, x + w, y + h


def relation(a, b):
    x, y, r, d = edges(a)
    u, v, s, t = edges(b)
    overlap_x = min(r, s) - max(x, u)
    overlap_y = min(d, t) - max(y, v)
    dx = max(0, -overlap_x)
    dy = max(0, -overlap_y)
    area = max(0, overlap_x) * max(0, overlap_y)
    label = "相交" if area else ("分离" if dx or dy else "相接或零面积")
    return label, dx, dy, area


def normalized(s):
    return "".join(c for c in unicodedata.normalize("NFKC", s) if c.isalnum()).lower()


def unmatched(vision, words):
    """Only literal quotation mismatches. A paraphrase is not proof of an OCR error."""
    ledger = [normalized(t) for t in words.values()]
    found = []
    for text in re.findall(r'“([^”\n]{1,80})”|「([^」\n]{1,80})」|"([^"\n]{1,80})"', vision):
        s = next(v for v in text if v)
        value = normalized(s)
        if value and not any(value in raw for raw in ledger):
            found.append(s)
    return list(dict.fromkeys(found))


def proof(data, words, preview, vision):
    w, h = data["canvas"]
    if min(w, h, *preview) <= 0 or abs(preview[0] / w * h - preview[1]) > 1:
        raise ValueError("preview mismatch")
    ratio = preview[0] / w

    def px(n):
        return round(n * ratio, 1)

    def flat(box):
        return [px(v) for v in box]

    def gap(label, dx, dy, area):
        return [label, px(dx), px(dy), round(area * ratio * ratio, 2)]

    tags = {}
    wraps = []
    boxes = []
    for f in data["fields"]:
        key = f["id"]
        if key not in words or key in tags:
            raise ValueError("unregistered or duplicate field")
        bounds = f.get("line_rects") or []
        tags[key] = [flat(b) for b in bounds]
        for i, b in enumerate(bounds):
            edges(b)
            boxes.append((key, i + 1, b))
        parts = split_lines(f, words)
        if parts and len(parts) > 1:
            wraps.append(
                [
                    key,
                    [len(s.strip()) for s in parts],
                    [[a[-3:], b[:3]] for a, b in zip(parts, parts[1:])],
                ]
            )
    if set(tags) != set(words):
        raise ValueError("missing field")
    media = []
    for m in data.get("media", []):
        rows = []
        for key, n, b in boxes:
            rel = relation(b, m["rect"])
            container = next(f["rect"] for f in data["fields"] if f["id"] == key)
            rows.append((rel[1] ** 2 + rel[2] ** 2, key, n, rel, relation(container, m["rect"])[3] > 0))
        # All intersections, container/line disagreements, and the nearest line to each media box.
        near = min((r[0] for r in rows), default=None)
        for distance, key, n, rel, touches in rows:
            if rel[3] or touches or distance == near:
                media.append([key, n, m["id"], *gap(*rel)])
    pairs = []
    for (k, n, b), (a, i, c) in combinations(boxes, 2):
        rel = relation(b, c)
        if k != a and rel[3] > 0:
            pairs.append([k, n, a, i, *gap(*rel)])
    return {
        "行框xy宽高_校样px": tags,
        "断行_各行字数和换行两侧": wraps,
        "关系列": "字段与行号、对象、关系、横向间距、纵向间距、相交面积。单位为校样像素与平方像素。含近邻和容器相交项，未列出不能推断。行框含字体留白，不等于墨迹。",
        "行与媒体": media,
        "异字段行框交集": pairs,
        "工具引语未在单条原文连续命中_或为概括": unmatched(vision, words),
    }
