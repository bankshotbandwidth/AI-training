"""Objective image-to-slot projection. Never chooses artwork, positions or typography."""

from __future__ import annotations

import json
import math
import sys

from .asset_search import MAX_REQUEST, require
from .progressive_search import ProgressiveSearch, wire

EPS = 1e-7


def vector(v, n, lo=-65536, hi=65536):
    require(
        type(v) in (tuple, list)
        and len(v) == n
        and all(type(a) in (float, int) and lo <= a <= hi and math.isfinite(a) for a in v),
        "bad coordinate",
    )
    return tuple(v)


def line_box(value):
    """Only normalize lossless descriptions of an estimated rectangle. Never guess positions."""
    if isinstance(value, dict):
        meta = {"text", "id"}
        keys = set(value) - meta
        if keys == {"rect"}:
            value = value["rect"]
        elif keys == {"x", "y", "w", "h"}:
            value = [value[t] for t in ("x", "y", "w", "h")]
        elif keys == {"x", "y", "width", "height"}:
            value = [value[t] for t in ("x", "y", "width", "height")]
        else:
            raise ValueError("ambiguous estimated line")
    return box(value)


def box(v):
    a, b, w, h = vector(v, 4)
    require(w >= 0.01 and h >= 0.01, "empty rectangle")
    return a, b, a + w, b + h


def bounds(v):
    a, b, c, d = vector(v, 4, 0, 1)
    require(a < c and b < d, "invalid source rectangle")
    return a, b, c, d


def area(v):
    if v is None:
        return 0
    return (v[2] - v[0]) * (v[3] - v[1])


def clip(a, b):
    if a is None or b is None:
        return None
    z = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return z if z[2] - z[0] > EPS and z[3] - z[1] > EPS else None


def union_area(rectangles):
    """Area of the union of axis-aligned line boxes, including overlapping lines once."""
    rects = [r for r in rectangles if r is not None]
    xs = sorted({x for r in rects for x in (r[0], r[2])})
    total = 0.0
    for left, right in zip(xs, xs[1:]):
        hi = -math.inf
        height = 0.0
        for y1, y2 in sorted((r[1], r[3]) for r in rects if r[0] < right and r[2] > left):
            height += max(0, y2 - max(y1, hi))
            hi = max(hi, y2)
        total += (right - left) * height
    return total


def xywh(v):
    if v is None:
        return None
    return [round(n, 4) for n in (v[0], v[1], v[2] - v[0], v[3] - v[1])]


def normalized(v):
    return [round(n, 8) for n in v]


def pct(val, den):
    if not den:
        return None
    return round(max(0, min(1, val / den)) * 100, 5)


def intervals(slot, rendered, core, zone=None, target=None):
    """Closed CSS position domain for full core and optional text containment."""
    ranges = []
    for axis in (0, 1):
        length = slot[axis + 2] - slot[axis]
        im = rendered[axis]
        delta = length - im
        # Image top/left offset relative to the slot. CSS % anchors span [0,delta].
        lo = max(min(0, delta), -core[axis] * im)
        hi = min(max(0, delta), length - core[axis + 2] * im)
        if target:
            lo = max(lo, target[axis + 2] - slot[axis] - zone[axis + 2] * im)
            hi = min(hi, target[axis] - slot[axis] - zone[axis] * im)
        if lo > hi + EPS:
            return None
        if abs(delta) <= EPS:
            ranges.append([0, 1])
        else:
            a, b = sorted((lo / delta, hi / delta))
            if a > b:
                a = b
            ranges.append([round(min(1, max(0, p)), 8) for p in (a, b)])
    return ranges


def measure(detail, placement, *, outline=False):
    """Boxes in canvas CSS pixels (x,y,w,h). Catalog bounds are normalized xyxy."""
    require(
        type(placement) is dict and set(placement) == {"slot", "fit", "position", "lines"},
        "explicit slot, fit, position and lines required",
    )
    slot = box(placement["slot"])
    fit = placement["fit"]
    require(fit in ("cover", "contain"), "unsupported fit")
    pos = vector(placement["position"], 2, 0, 1)
    sw, sh = vector(detail["size"], 2, 1, 65536)
    require(type(placement["lines"]) is list and len(placement["lines"]) <= 128, "invalid lines")
    lines = [line_box(r) for r in placement["lines"]]
    subject = bounds(detail["subject"])
    core = bounds(detail["core"])
    require(clip(core, subject) == core, "invalid core")
    zone = bounds(detail["text"]) if detail["text"] is not None else None
    x, y, r, b = slot
    scale = (max if fit == "cover" else min)((r - x) / sw, (b - y) / sh)
    w, h = sw * scale, sh * scale
    ox = x + pos[0] * (r - x - w)
    oy = y + pos[1] * (b - y - h)
    painted = (ox, oy, ox + w, oy + h)
    visible = clip(painted, slot)

    def project(t):
        if not t:
            return None
        return ox + t[0] * w, oy + t[1] * h, ox + t[2] * w, oy + t[3] * h

    pc, ps, pz = map(project, (core, subject, zone))
    vc, vs, vz = clip(pc, slot), clip(ps, slot), clip(pz, slot)
    slines = [clip(line, slot) for line in lines]
    occupied = [u for u in slines if u]
    actual = [clip(u, visible) for u in slines]
    overlaps = [clip(u, vc) for u in slines]
    on_core = union_area(overlaps)
    on_slot = union_area(occupied)
    on_img = union_area(actual)
    on_zone = union_area([clip(vz, t) for t in occupied]) if zone else None
    target = None
    if occupied:
        target = (
            min(a[0] for a in occupied),
            min(a[1] for a in occupied),
            max(a[2] for a in occupied),
            max(a[3] for a in occupied),
        )
    source = normalized(
        [(visible[0] - ox) / w, (visible[1] - oy) / h, (visible[2] - ox) / w, (visible[3] - oy) / h]
    )
    core_window = intervals(slot, (w, h), core)
    if not target:
        state = "no_lines_in_slot"
    elif zone is None:
        state = "no_text_annotation"
    else:
        state = "measured"
    joint_window = intervals(slot, (w, h), core, zone, target) if state == "measured" else None
    full_core = all(pc[i] >= slot[i] - EPS and pc[i + 2] <= slot[i + 2] + EPS for i in (0, 1))
    in_zone = (
        None
        if state != "measured"
        else all(target[i] >= pz[i] - EPS and target[i + 2] <= pz[i + 2] + EPS for i in (0, 1))
    )
    result = dict(
        source_xyxy=source,
        source_visible_pct=pct(area(visible), area(painted)),
        filled_pct=pct(area(visible), area(slot)),
        subject_pct=pct(area(vs), area(ps)),
        core_pct=pct(area(vc), area(pc)),
        core_full=full_core,
        line_count=len(occupied),
        core_lines=[i for i, t in enumerate(overlaps) if t],
        core_line_px2=round(on_core, 3),
        lines_on_image_pct=pct(on_img, on_slot),
        lines_in_zone_pct=pct(on_zone, on_slot) if zone else None,
        text_state=state,
        all_in_zone=in_zone,
        core_position=core_window,
        joint_position=joint_window,
    )
    if outline:
        result["boxes"] = {
            k: xywh(v)
            for k, v in dict(
                image=painted, visible=visible, subject=vs, core=vc, zone=vz, target=target
            ).items()
        }
        result["boxes"]["lines"] = [xywh(t) for t in slines]
        result["boxes"]["intersections"] = [xywh(t) for t in overlaps if t]
    return result


class CompositionSession(ProgressiveSearch):
    """A read-only operation on the existing shortlist. No scoring or state change to selection."""

    def assess(self, ids, placement, *, outline=False):
        details = self.details(ids)["details"]
        return {
            "measurements": [
                dict(
                    id=d["id"],
                    hint_only=d.get("hint_only", False),
                    **measure(d, placement, outline=outline),
                )
                for d in details
            ]
        }

    def dispatch(self, msg):
        if isinstance(msg, dict) and msg.get("op") == "measure":
            require(set(msg) == {"op", "ids", "placement"}, "invalid measurement request")
            return self.assess(msg["ids"], msg["placement"])
        return super().dispatch(msg)


def main():
    session = CompositionSession()
    while True:
        raw = sys.stdin.buffer.readline(MAX_REQUEST + 1)
        if not raw:
            break
        try:
            require(len(raw) <= MAX_REQUEST, "input too long")
            result = session.dispatch(json.loads(raw))
        except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
            print(wire({"status": "error", "error": "Invalid message or unavailable data"}), flush=True)
            return 2
        print(wire(result), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())


def audition(query, slot, *, named=False, lines=None):
    """Compare a proposed opening with each candidate. Do not reorder or select."""
    require(type(named) is bool, "invalid named flag")
    lines = [] if lines is None else lines
    require(type(lines) is list and len(lines) <= 128 and (named or not lines), "invalid lines")
    for line in lines:
        line_box(line)
    session = CompositionSession()
    results = session.search(query)
    _, _, width, height = vector(slot, 4)
    require(width >= 0 and height >= 0, "negative slot")
    if width == 0 or height == 0:
        return dict(
            status="no_area", candidates=[], hints=[], 图位=slot, 说明="试放面积为零，不绑定图片。"
        )
    x, y, r, b = box(slot)
    w, h = r - x, b - y
    for row in results["candidates"]:
        detail = session.details([row["id"]])["details"][0]
        sw, sh = detail["size"]
        scale = max(w / sw, h / sh)
        core = detail["core"]
        # Position that centers the annotated core, limited to CSS background-position 0..100%.
        pos = []
        for i, (size, frame) in enumerate([(sw * scale, w), (sh * scale, h)]):
            v = (
                (size * (core[i] + core[i + 2]) / 2 - frame / 2) / (size - frame)
                if size > frame + EPS
                else 0.5
            )
            pos.append(round(max(0, min(1, v)), 5))

        def sample(fit, point):
            m = measure(detail, dict(slot=slot, fit=fit, position=point, lines=lines), outline=True)
            if named:
                sample_info = dict(
                    fit=fit,
                    position=point,
                    core_pct=round(m["core_pct"], 1),
                    filled_pct=round(m["filled_pct"], 1),
                    core=m["boxes"]["core"],
                    zone=m["boxes"]["zone"],
                )
                if lines:
                    sample_info.update(
                        text_state=m["text_state"],
                        core_lines=m["core_lines"],
                        lines_in_zone_pct=m["lines_in_zone_pct"],
                        all_in_zone=m["all_in_zone"],
                    )
                return sample_info
            return [point, round(m["core_pct"], 1), m["boxes"]["core"], round(m["filled_pct"], 1)]

        if named:
            row["已标文字区"] = detail["text"] is not None
        row["试放"] = {
            "居中铺满": sample("cover", [0.5, 0.5]),
            "按核心居中铺满": sample("cover", pos),
            "完整放入": sample("contain", [0.5, 0.5]),
        }
    results["图位"] = slot
    results["列"] = (
        "core_pct 为核心框保留率，filled_pct 为填充率，core 和 zone 是画内核心与标注留白的 xywh 像素框。空框不表示安全。"
        if named
        else "位置比例、标注核心保留百分比、画内核心框xywh、图位填充百分比。保留量指裁切前后同一核心框的面积比，不是画面占比。"
    )
    return results
