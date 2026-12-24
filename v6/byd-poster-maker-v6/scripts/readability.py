"""Pixel observations for review. No text, asset bytes, scoring or layout mutations."""

from __future__ import annotations

import math

import numpy as np

# These bounds limit diagnostic work on tall or unusually fragmented documents.
MAX_LINES = 1000
MAX_CROSSINGS = 256
MAX_REGION = 2_000_000
MAX_WORK = 24_000_000
INK_COVERAGE = 230  # 90% response to a change of fill. Exclude antialiased fringes.
CONTRAST_REFERENCE = 3.0  # Same reference as the existing CHECK_CONTRAST note.

LUM = np.linspace(0, 1, 256)
LUM = np.where(LUM <= 0.04045, LUM / 12.92, ((LUM + 0.055) / 1.055) ** 2.4)


def luminance(pixels):
    return sum(LUM[pixels[..., i]] * weight for i, weight in enumerate((0.2126, 0.7152, 0.0722)))


def ratios(first, second):
    a, b = luminance(first), luminance(second)
    return (np.maximum(a, b) + 0.05) / (np.minimum(a, b) + 0.05)


def stats(values):
    if not values.size:
        return None
    p10, median = np.percentile(values, [10, 50])
    return [
        int(values.size),
        round(float(p10), 2),
        round(float(median), 2),
        int(np.count_nonzero(values < CONTRAST_REFERENCE)),
    ]


def sides(line, frame):
    """Crossings of finite edges, excluding mere tangency and extended lines."""
    x, y, w, h = line
    a, b, u, v = frame
    if min(x + w, a + u) <= max(x, a) or min(y + h, b + v) <= max(y, b):
        return []
    return [
        (name, cut)
        for name, cut, lo, hi in (
            ("top", b, y, y + h),
            ("bottom", b + v, y, y + h),
            ("left", a, x, x + w),
            ("right", a + u, x, x + w),
        )
        if lo < cut < hi
    ]


def nearest(boxes, frame):
    """Nearest actual ink fully outside each edge with overlap along the edge."""
    a, b, w, h = frame
    result = {}

    def record(edge, gap):
        if gap >= 0 and (edge not in result or gap < result[edge][0]):
            result[edge] = [round(gap, 2), field, n]

    for field, n, bounds, _ in boxes:
        if not bounds:
            continue
        x, y, r, d = bounds
        if min(r, a + w) > max(x, a):
            record("top", b - d)
            record("bottom", y - b - h)
        if min(d, b + h) > max(y, b):
            record("left", a - r)
            record("right", x - a - w)
    return result


def measure_ink(image, backdrop, coverage, layout):
    """Estimate contrast across a line and inside/outside each media edge separately.

    All coordinates are in canvas CSS pixels. Raw glyph strings never enter this record.
    Empty sample groups are null. Line rectangles are approximate for transformed text.
    """
    height, width = coverage.shape
    lines, edges = [], []
    partial = False
    budget = MAX_WORK
    frames = layout.get("media", [])
    for field in layout["fields"]:
        for n, line in enumerate(field["line_rects"], 1):
            if len(lines) >= MAX_LINES or budget <= 0:
                partial = True
                break
            x, y, w, h = line
            key = field["id"]
            x0, y0 = max(0, math.floor(x)), max(0, math.floor(y))
            x1, y1 = min(width, math.ceil(x + w)), min(height, math.ceil(y + h))
            size = max(0, x1 - x0) * max(0, y1 - y0)
            if size > MAX_REGION or size > budget:
                partial = True
                continue
            budget -= size
            if size:
                iy, ix = np.nonzero(coverage[y0:y1, x0:x1] >= INK_COVERAGE)
                ix += x0
                iy += y0
            else:
                iy = ix = np.empty(0, dtype=np.int64)
            bounds = (
                [int(ix.min()), int(iy.min()), int(ix.max() + 1), int(iy.max() + 1)]
                if ix.size
                else None
            )
            values = ratios(image[iy, ix], backdrop[iy, ix])
            lines.append([key, n, bounds, stats(values)])
            for media in frames:
                frame = media["rect"]
                crossings = sides(line, frame)
                if not crossings:
                    continue
                if len(edges) + len(crossings) > MAX_CROSSINGS or values.size > budget:
                    partial = True
                    continue
                budget -= values.size
                a, b, u, v = frame
                xx, yy = ix + 0.5, iy + 0.5
                across = (xx >= a) & (xx < a + u)
                along = (yy >= b) & (yy < b + v)
                inner = stats(values[across & along])
                outer = {
                    "top": across & (yy < b),
                    "bottom": across & (yy >= b + v),
                    "left": along & (xx < a),
                    "right": along & (xx >= a + u),
                }
                for side, cut in crossings:
                    edges.append(
                        [key, n, media["id"], side, round(cut, 2), inner, stats(values[outer[side]])]
                    )
    return dict(
        lines=lines,
        crossings=edges,
        nearest={f["id"]: nearest(lines, f["rect"]) for f in frames},
        partial=partial,
    )


def summary(measurements, headline=None):
    """Compact presentation for the agent, leaving all nontruncated data in report.json."""
    if not measurements:
        return {"available": False}
    m = measurements
    ink = m.get("ink", {})
    lines = ink.get("lines", [])
    crossing = ink.get("crossings", [])
    # Retain all sides of each crossing; prioritise the author-declared title in long reports.
    ordered = sorted(crossing, key=lambda item: (item[0] != headline, not (item[5] and item[6])))
    low = [x for x in lines if x[3] and x[3][3]]
    low.sort(key=lambda x: (x[0] != headline, -x[3][3] / x[3][0]))
    media = m.get("media", [])
    heights = [r[1] + r[3] for f in m["fields"] for r in f["line_rects"]]
    heights.extend(f["rect"][1] + f["rect"][3] for f in media)
    height = m["canvas"][1]
    phone = {f["id"]: f.get("at360", []) for f in m["fields"]}
    return {
        "实测笔画": bool(ink),
        "手机等效字号_按360宽": phone,
        "末行或媒体框至画布底部px": round(height - max(heights, default=0), 1),
        "说明": "设计px。图边按媒体矩形。统计=[实色像素数,反差P10,反差中位数,低于3的像素数]。null为没有足够实色样本。计数仅供审稿。",
        "图框及四边外侧最近墨迹_间距字段行号": [
            [f["id"], f["rect"], ink.get("nearest", {}).get(f["id"], {})] for f in media[:12]
        ],
        "跨边_字段行号图边位置_图内统计_图外该侧统计": ordered[:12],
        "局部反差低于3_字段行号墨迹xyxy统计": low[:10],
        "无实色样本行数": sum(x[3] is None for x in lines),
        "近似字段": [f["id"] for f in m["fields"] if f.get("approximate")],
        "摘要截断": bool(ink.get("partial") or len(ordered) > 12 or len(low) > 10 or len(media) > 12),
    }
