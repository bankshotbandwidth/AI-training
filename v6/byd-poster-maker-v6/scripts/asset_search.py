"""Read-only lexical candidate retrieval. Input is one JSON object via stdin.

Asset identifiers, never user-provided filenames, cross the host boundary.
The usual response is bounded. Search diagnostics are available to the local
evaluator through trace=True without retaining any submitted text.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
MAX_REQUEST = 32768
MAX_K = 12
ALLOWED = {
    "mode",
    "scene",
    "context",
    "subjects",
    "exclude",
    "occasion",
    "kind",
    "transparent",
    "orientation",
    "tone",
    "medium",
    "placement",
    "mood",
    "top_k",
}
ALNUM = re.compile("[a-z0-9]")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def norm(s):
    return unicodedata.normalize("NFKC", s).casefold().strip()


def spans(s):
    return re.findall(r"[^\W_]+", norm(s), flags=re.UNICODE)


def pieces(words):
    return {term[j : j + 2] for term in words for j in range(len(term) - 1)}


def contains(word, text):
    """Chinese phrases can be embedded. Keep identifiers like AI and AI2 distinct."""
    if not word or word not in text:
        return False
    if not (ALNUM.match(word[0]) or ALNUM.match(word[-1])):
        return True
    pattern = (
        (r"(?<![a-z0-9])" if ALNUM.match(word[0]) else "")
        + re.escape(word)
        + (r"(?![a-z0-9])" if ALNUM.match(word[-1]) else "")
    )
    return bool(re.search(pattern, text))


def object_match(term, motif):
    # In a compound, a term at the beginning may be a modifier instead of the object.
    return term == motif or (len(term) >= 2 and motif.endswith(term) and contains(term, motif))


def phrases(values):
    require(isinstance(values, list) and len(values) <= 12, "expected a short list")
    require(all(isinstance(t, str) and 0 < len(t.strip()) <= 48 for t in values), "invalid term")
    out = list(dict.fromkeys("".join(spans(t)) for t in values))
    require(all(out), "empty term")
    return out


def make_request(q, vocab):
    require(type(q) is dict and q.keys() <= ALLOWED, "unsupported search field")
    req = dict(q)
    for k, options in [
        ("mode", ["find", "skip", "original"]),
        ("kind", ["background", "texture", "subject", "icon"]),
        ("orientation", vocab["orientations"]),
        ("tone", vocab["tones"]),
        ("medium", vocab["media"]),
        ("placement", vocab["placements"]),
        ("occasion", vocab["occasion_aliases"]),
    ]:
        if k in req:
            require(isinstance(req[k], str) and req[k] in options, "invalid " + k)
    require(type(req.get("transparent", False)) is bool, "invalid transparent")
    limit = req.setdefault("top_k", 5)
    require(type(limit) is int and 1 <= limit <= MAX_K, "invalid top_k")
    context = req.setdefault("context", "")
    require(isinstance(context, str) and len(context) <= 4096, "invalid context")
    code = req.get("scene", "")
    if isinstance(code, str):
        codes = re.split(r"[,、，/]", code) if code else []
    else:
        require(type(code) is list and 1 <= len(code) <= 3, "invalid scene")
        codes = code
    require(len(codes) <= 3, "too many scenes")
    selected = []
    for token in codes:
        require(type(token) is str and token.strip(), "invalid scene")
        matches = [
            scene
            for scene, label in vocab["scenes"].items()
            if token.strip() in {scene, scene.split("_")[0], label}
        ]
        require(len(matches) == 1, "unknown scene")
        if matches[0] not in selected:
            selected.append(matches[0])
    req["scene"] = selected[0] if selected else ""
    req["scenes"] = selected
    raw = req.get("subjects", [])
    require(isinstance(raw, list) and len(raw) <= 8, "invalid subjects")
    groups = []
    for item in raw:
        group = phrases([item] if isinstance(item, str) else item)
        require(group, "empty subject group")
        if group not in groups:
            groups.append(group)
    req["subjects"] = groups
    for field in ("exclude", "mood"):
        req[field] = phrases(req.get(field, []))
    return req


def read_catalog():
    root = ASSETS.resolve()
    require(ASSETS == root and not (root / "catalog.json").is_symlink(), "unexpected catalog path")
    raw = (root / "catalog.json").read_bytes()
    doc = json.loads(raw)
    require(
        doc.get("schema_version") == "1.0.0" and doc["source"]["indexed"] == len(doc["assets"]),
        "catalog mismatch",
    )
    for asset in doc["assets"]:
        uid = asset["id"]
        require(re.fullmatch("[a-z0-9_-]+", uid), "invalid catalog id")
        local = "backgrounds/" + uid + ".jpg"
        file = root / local
        require(
            asset["media"]["path"] == local and file == file.resolve() and file.is_file(),
            "invalid local media",
        )
        require(
            hashlib.sha256(file.read_bytes()).hexdigest() == asset["media"]["sha256"],
            "asset content changed",
        )
    return doc, hashlib.sha256(raw).hexdigest()


def compact(raw):
    return "".join(spans(raw))


def longest_independent(entries):
    keys = sorted(set(entries), key=lambda t: (-len(t), t))
    picked = []
    for word in keys:
        if not any(word in longer for longer in picked):
            picked.append(word)
    return picked


def prepare(x):
    v, u, legacy = x["visual"], x["usage"], x["legacy"]
    mot = [compact(t) for t in v["motifs"]]
    tags = [compact(t) for t in legacy["keywords"]]
    desc = compact(legacy["description"])
    allwords = [*mot, *tags, compact(x["name"]), desc]
    return dict(
        asset=x,
        motifs=mot,
        tags=tags,
        desc=desc,
        # Descriptions marked for review do not constitute subject evidence.
        tokens=set(mot + tags + [compact(x["name"])]),
        pairs=pieces(allwords),
        negative=[compact(t) for t in u["forbidden_contexts"] if compact(t)],
        moods=set(compact(m) for m in v["mood"]),
    )


class AssetIndex:
    def __init__(self, catalog, revision="memory"):
        self.vocab = catalog["vocabulary"]
        self.revision = revision
        self.docs = [prepare(x) for x in catalog["assets"]]
        require(len({u["asset"]["id"] for u in self.docs}) == len(self.docs), "duplicate id")
        df = Counter(w for d in self.docs for w in d["tokens"] if len(w) > 1)
        self.weights = {w: math.log((len(self.docs) + 1) / (n + 1)) + 1 for w, n in df.items()}
        self.aliases = {
            k: {compact(a) for a in [k, *values]}
            for k, values in self.vocab["occasion_aliases"].items()
        }

    @classmethod
    def load(cls):
        return cls(*read_catalog())

    def search(self, request, *, trace=False):
        q = make_request(request, self.vocab)
        result = dict(
            revision=self.revision, status="no_match", candidates=[], hints=[], counts={}, pool=0
        )
        if trace:
            result["audit"] = {}
        if q.get("mode") in ("skip", "original"):
            result["status"] = "skip" if q["mode"] == "skip" else "original_required"
            return result
        scene, groups = q["scene"], q["subjects"]
        simple = compact(q["context"])
        context = " ".join(
            [
                simple,
                *(self.vocab["scenes"][s] for s in q["scenes"]),
                q.get("occasion", ""),
                *(" ".join(group) for group in groups),
            ]
        )
        words = {w for w in self.weights if contains(w, simple)}
        pairs = pieces(spans(q["context"]))
        holiday = q.get("occasion")
        topics = (
            {holiday}
            if holiday
            else {k for k, ts in self.aliases.items() if any(contains(a, simple) for a in ts)}
        )
        candidates, hints, counts = [], [], Counter()
        for doc in self.docs:
            x = doc["asset"]
            u, v, g, m = x["usage"], x["visual"], x["geometry"], x["media"]
            same = bool(set(q["scenes"]).intersection(u["scenes"]))
            seasonal = u["occasion"]
            matched_event = bool(seasonal and seasonal in topics)
            if not scene and not groups and not simple and not holiday and not q["mood"]:
                counts["underspecified"] += 1
                if trace:
                    result["audit"][x["id"]] = {"outcome": "underspecified"}
                continue
            blocked = []
            if set(q["scenes"]).intersection(u["excluded_scenes"]):
                blocked.append("excluded_scene")
            if any(contains(t, context) for t in doc["negative"]):
                blocked.append("forbidden_context")
            if q.get("kind", x["kind"]) != x["kind"]:
                blocked.append("other_kind")
            if q.get("transparent") and not m["alpha"]:
                blocked.append("opaque")
            if holiday and seasonal and not matched_event:
                blocked.append("other_occasion")
            if any(
                contains(t, phrase)
                for t in q["exclude"]
                for phrase in [*doc["motifs"], *doc["tags"], doc["desc"]]
            ):
                blocked.append("excluded_term")
            # Evidence groups use only visible-object annotations, never usage tags.
            subject_hits = []
            missing = []
            clue_count = 0
            for index, alternatives in enumerate(groups):
                hits = {
                    motif
                    for term in alternatives
                    for motif in doc["motifs"]
                    if object_match(term, motif)
                }
                if hits:
                    subject_hits.extend(sorted(hits))
                else:
                    missing.append(index)
                    if any(
                        contains(term, phrase)
                        for term in alternatives
                        for phrase in [*doc["motifs"], *doc["tags"], doc["desc"]]
                    ):
                        clue_count += 1
            exact = longest_independent(words & doc["tokens"])
            overlap = len(pairs & doc["pairs"])
            # Rarity is learned from the corpus, independent of order and topic.
            text_score = sum(sorted((self.weights[w] for w in exact), reverse=True)[:3])
            matched_mood = sorted(set(q["mood"]) & doc["moods"])
            prefs = [
                k
                for k, value in (
                    ("orientation", m["orientation"]),
                    ("tone", v["tone"]),
                    ("medium", v["medium"]),
                    ("placement", g["placement"]),
                )
                if k in q and q[k] == value
            ]
            reason = "candidate"
            if blocked:
                reason = blocked[0]
            elif missing:
                reason = "unconfirmed" if clue_count == len(missing) else "missing_subject"
            elif (
                not groups
                and seasonal
                and not matched_event
                and not (same and u["primary"] in q["scenes"])
            ):
                reason = "unrequested_occasion"
            elif not groups and not (exact or same or matched_event or matched_mood):
                reason = "weak_evidence"
            elif not groups and holiday and not matched_event:
                reason = "unconfirmed_occasion"
            counts[reason] += 1
            if trace:
                result["audit"][x["id"]] = dict(
                    outcome=reason, blocked=blocked, unmet=missing, visual=subject_hits, exact=exact[:5]
                )
            if reason not in ("candidate", "unconfirmed"):
                continue
            # Only a ranking of evidence. Never infer eligibility from aesthetic preferences.
            score = (
                text_score
                + math.log1p(overlap)
                + 3 * int(same)
                + 4 * int(matched_event)
                + len(prefs)
                + len(matched_mood)
            )
            weight = round(score, 6)
            evidence = dict(
                motifs=sorted(set(subject_hits)),
                phrases=exact[:4],
                scene=bool(same),
                occasion=matched_event,
                preferences=prefs,
                mood=matched_mood,
                bigram_overlap=overlap,
            )
            caveats = []
            if scene and not same:
                caveats.append("cross_scene")
            if seasonal and not matched_event:
                caveats.append("occasion_review")
            if v.get("note"):
                caveats.append("description_review")
            if missing:
                caveats.append("subject_unverified")
            row = dict(
                id=x["id"],
                name=x["name"],
                level="hint"
                if missing
                else "motifs"
                if groups
                else "topic"
                if exact or matched_event
                else "context",
                evidence=evidence,
                review=caveats,
                score=weight,
                kind=x["kind"],
                size=[m["width"], m["height"]],
                tone=v["tone"],
                medium=v["medium"],
                placement=g["placement"],
                objects=v["motifs"],
                subject=g["subject"],
                core=g["core"],
                text=g["text"],
            )
            (hints if missing else candidates).append(row)

        def rank(row):
            return -row["score"], row["id"]

        k = q["top_k"]
        result.update(
            pool=len(candidates),
            counts=dict(sorted(counts.items())),
            candidates=sorted(candidates, key=rank)[:k],
            hints=sorted(hints, key=rank)[: min(3, k)],
        )
        if candidates:
            result["status"] = "found"
        elif counts["underspecified"]:
            result["status"] = "underspecified"
        elif hints:
            result["status"] = "unconfirmed"
        if trace:
            for rankno, r in enumerate(sorted(candidates, key=rank), 1):
                result["audit"][r["id"]]["rank"] = rankno
        return result


def main():
    try:
        payload = sys.stdin.buffer.read(MAX_REQUEST + 1)
        require(len(payload) <= MAX_REQUEST, "input too long")
        query = json.loads(payload)
        index = AssetIndex.load()
        print(json.dumps(index.search(query), ensure_ascii=False))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        print(json.dumps({"status": "error", "error": "Invalid request or unavailable catalog"}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
