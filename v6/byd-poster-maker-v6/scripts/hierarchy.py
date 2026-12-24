"""Persist author-supplied reading goals and describe their realized geometry, without scoring."""

from .common import require


def validate(plan, job):
    """Bind only registered IDs. A goal may share a field with another goal."""
    require(type(plan) is list and len(plan) <= 32, "READING_PLAN")
    allowed = {row["id"] for row in job["facts"]} | set(job["slots"])
    for goal in plan:
        require(type(goal) is dict and set(goal) == {"fields", "intent"}, "READING_GOAL")
        keys, note = goal["fields"], goal["intent"]
        require(
            type(keys) is list
            and 0 < len(keys) <= len(allowed)
            and all(type(k) is str and k in allowed for k in keys)
            and len(keys) == len(set(keys)),
            "READING_ID",
        )
        require(type(note) is str and note.strip() and len(note) <= 160, "READING_INTENT")
    require(sum(len(g["fields"]) for g in plan) <= 256, "READING_LIMIT")
    return plan


def scale_hint(width):
    return {
        "设计宽": width,
        "手机参考宽": 360,
        "换算": f"设计字号乘以 360/{width} 即按宽缩放后的手机等效字号。展示屏按实际媒介判断。",
    }


def _extent(boxes, h):
    """Union of vertical projections, never double-count overlapping rows."""
    cursor = occupied = 0
    for _, y, _, height in sorted(boxes, key=lambda b: b[1]):
        end = min(y + height, h)
        occupied += max(0, end - max(cursor, y))
        cursor = max(cursor, end)
    return round(occupied * 100 / h, 1)


def summarize(plan, measured, headline=None):
    if not plan or not measured:
        return {"available": False}
    width, height = measured["canvas"]
    words = {f["id"]: f for f in measured["fields"]}
    frames = {f["id"]: f["rect"] for f in measured.get("media", [])}
    baseline = max(words.get(headline, {}).get("fonts", []), default=0)
    lines = [r for f in words.values() for r in f["line_rects"]]
    bottom = max((b[1] + b[3] for b in lines + list(frames.values())), default=0)
    used = set()
    groups = []
    for goal in plan:
        rows, bounds = [], []
        for key in goal["fields"]:
            used.add(key)
            if key in frames:
                frame = frames[key]
                rows.append([key, "图框", round(frame[3] * 100 / height, 1)])
                bounds.append(frame)
                continue
            if key not in words:
                rows.append([key, None])
                continue
            f = words[key]
            boxes = f["line_rects"]
            bounds.extend(boxes)
            sizes = f["fonts"]
            rows.append(
                [
                    key,
                    [round(x * 360 / width, 1) for x in sizes],
                    f.get("weights", []),
                    [round(x * 100 / baseline, 1) for x in sizes] if baseline else None,
                    len(boxes),
                ]
            )
        groups.append([goal["intent"], rows, _extent(bounds, height)])
    return {
        "阅读组_目标_各项_纵向占比": groups,
        "列": "ID、按360宽字号、字重、相对标题最大字号%、行数；图框仅列高度%。占比按行框与图框纵向并集合计，非视觉权重。",
        "标题参照": headline if baseline else None,
        "未分组文字": [k for k in words if k not in used],
        "末行或图框以下占比%": round((height - bottom) * 100 / height, 1),
        "图框纵向占比%": _extent(list(frames.values()), height),
        "近似": [k for k, v in words.items() if v.get("approximate")],
    }
