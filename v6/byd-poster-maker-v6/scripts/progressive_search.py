"""Read-only scene routing, compact candidates, and scoped detail reads.

One ProgressiveSearch instance belongs to one job. The JSON-lines adapter keeps
the last result in process, so a detail request contains only selected IDs.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import defaultdict
from hashlib import sha256

from .asset_search import ASSETS, MAX_REQUEST, AssetIndex, compact, contains, make_request, require

BASE = ASSETS / "progressive"
CAVEATS = {
    "cross_scene": "跨场景",
    "occasion_review": "节庆复核",
    "description_review": "描述待核",
    "subject_unverified": "物件待核",
}


def wire(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def checked_file(path, expected=None):
    require(path.resolve() == path and path.is_file(), "unsafe or missing file")
    data = path.read_bytes()
    if expected is not None:
        require(sha256(data).hexdigest() == expected, "digest mismatch")
    return data


def term_keys(term):
    return {term[i : i + 2] for i in range(len(term) - 1)} if len(term) > 1 else {term}


class ProgressiveSearch:
    def __init__(self, root=BASE, *, pin=None):
        self.root = root
        head = checked_file(root / "index.json", pin)
        self.index = json.loads(head)
        require(self.index["version"] == "P4.2.5", "unsupported index")
        self.vocab = self.index["vocab"]
        self.routes = None
        self.allowed = {}
        self.load_log = dict(index_bytes=len(head), route_bytes=0)
        self.stats = {}
        self.aliases = {
            event: {compact(t) for t in [event, *aliases]}
            for event, aliases in self.vocab["occasion_aliases"].items()
        }

    def directory(self):
        return {"列": ["场景", "名称", "含跨类张数", "示例物件"], "目录": self.index["directory"]}

    def _load(self):
        if self.routes is not None:
            return
        raw = checked_file(self.root / "routes.json", self.index["routes"])
        routes = json.loads(raw)
        n = self.index["count"]
        require(n == len(routes["locations"]), "bad count")
        self.weights = {w: math.log((n + 1) / (len(ids) + 1)) + 1 for w, ids in routes["terms"].items()}
        self.load_log["route_bytes"] = len(raw)
        self.routes = routes

    def _supplement(self, q):
        """Use a superset of positive evidence, including soft clues for unconfirmed hits."""
        rt = self.routes
        if q["subjects"]:
            matches = None
            for alternatives in q["subjects"]:
                union = set()
                for word in alternatives:
                    parts = [set(rt["fragments"].get(k, [])) for k in term_keys(word)]
                    if parts:
                        union.update(set.intersection(*parts))
                matches = union if matches is None else matches & union
                if not matches:
                    break
            return matches or set()
        text = compact(q["context"])
        picks = set()
        for word, ids in rt["terms"].items():
            if contains(word, text):
                picks.update(ids)
        for key in q["mood"]:
            picks.update(rt["moods"].get(key, []))
        for event, aliases in self.aliases.items():
            if q.get("occasion") == event or (
                not q.get("occasion") and any(contains(t, text) for t in aliases)
            ):
                picks.update(rt["events"].get(event, []))
        return picks

    def _records(self, indices):
        group = defaultdict(list)
        for i in sorted(indices):
            scene, start, n, signature = self.routes["locations"][i]
            require(
                scene in self.vocab["scenes"] and re.fullmatch("[a-z0-9_]+", scene), "unknown shard"
            )
            group[scene].append((start, n, signature))
        result = []
        for key, spans in group.items():
            file = self.root / "catalogs" / (key + ".jsonl")
            require(file == file.resolve() and file.is_file(), "unsafe shard")
            with file.open("rb") as fp:
                self.stats["shards"].add(key)
                for start, n, signature in spans:
                    fp.seek(start)
                    payload = fp.read(n)
                    require(sha256(payload).hexdigest() == signature, "damaged record")
                    self.stats["record_bytes"] += len(payload)
                    x = json.loads(payload)
                    require(
                        x["usage"]["primary"] == key and re.fullmatch("[a-z0-9_-]+", x["id"]),
                        "invalid record",
                    )
                    # P4.2 only ranks with placement. Accurate boxes live in the details.
                    x["geometry"] = dict(placement=x["placement"], subject=None, core=None, text=None)
                    result.append(x)
        return result

    def _card(self, row):
        v = self.vocab
        w, h = row["size"]
        direction = "横" if w > h else "竖" if w < h else "方"
        pos = v["placements"][row["placement"]]
        if row["placement"] != "separate":
            pos += "留白"
        d = {
            "id": row["id"],
            "画面": row["name"] + " · " + "、".join(row["objects"]),
            "构图": " · ".join(
                (direction + "图", v["tones"][row["tone"]], v["media"][row["medium"]], pos)
            ),
        }
        notes = [CAVEATS[k] for k in row["review"]]
        if row["level"] == "context":
            notes.append("仅场景或氛围")
        if notes:
            d["提示"] = "、".join(notes)
        return d

    def search(self, request):
        self.allowed = {}
        self.stats = dict(
            local=0, supplement=0, shards=set(), record_bytes=0, details=0, detail_bytes=0, images=0
        )
        q = make_request(request, self.vocab)
        if q.get("mode") in ("skip", "original"):
            return dict(
                status="skip" if q["mode"] == "skip" else "original_required", candidates=[], hints=[]
            )
        if not (q["scene"] or q["subjects"] or compact(q["context"]) or q.get("occasion") or q["mood"]):
            return dict(status="underspecified", candidates=[], hints=[])
        self._load()
        local = {i for scene in q["scenes"] for i in self.routes["membership"].get(scene, [])}
        rows = self._records(local)
        more = self._supplement(q) - local
        rows.extend(self._records(more))
        self.stats.update(local=len(local), supplement=len(more))
        scoped = AssetIndex({"assets": rows, "vocabulary": self.vocab}, self.index["source"])
        # Preserve the global word frequencies. Narrowing the candidate set must not
        # change the scale of rarity or the tie-breaking rule.
        scoped.weights = self.weights
        answer = scoped.search(request)
        candidates = answer["candidates"]
        hints = answer["hints"]
        byid = {r["id"]: r for r in rows}
        self.stats.update(
            pool=answer["pool"],
            scores=[r["score"] for r in candidates],
            hint_scores=[r["score"] for r in hints],
        )
        self.allowed = {r["id"]: (byid[r["id"]]["detail_hash"], r["level"]) for r in candidates + hints}
        return dict(
            status=answer["status"],
            candidates=[self._card(r) for r in candidates],
            hints=[self._card(r) for r in hints],
        )

    def _read_detail(self, uid):
        require(
            isinstance(uid, str) and uid in self.allowed and re.fullmatch("[a-z0-9_-]+", uid),
            "not in current response",
        )
        buf = checked_file(self.root / "details" / (uid + ".json"), self.allowed[uid][0])
        self.stats["details"] += 1
        self.stats["detail_bytes"] += len(buf)
        row = json.loads(buf)
        require(row["id"] == uid, "wrong detail")
        return row

    def details(self, ids):
        require(
            type(ids) is list
            and 1 <= len(ids) <= 2
            and all(type(i) is str and i in self.allowed for i in ids)
            and len(ids) == len(set(ids)),
            "choose one or two current IDs",
        )
        rows = []
        for uid in ids:
            x = self._read_detail(uid)
            row = {
                "id": uid,
                "size": x["size"],
                **{k: x["geometry"][k] for k in ("subject", "core", "text")},
                "palette": x["colors"],
                "contrast": x["contrast"],
            }
            if x["note"]:
                row["review"] = x["note"]
            if self.allowed[uid][1] == "hint":
                row["hint_only"] = True
                row["description"] = x["description"]
            rows.append(row)
        return {"details": rows}

    def verified_image(self, uid):
        """Host-only access to selected original bytes. Does not approve use or export."""
        require(
            isinstance(uid, str) and uid in self.allowed and self.allowed[uid][1] != "hint",
            "not a formal candidate",
        )
        x = self._read_detail(uid)
        raw = checked_file(self.root.parent / "backgrounds" / (uid + ".jpg"), x["sha256"])
        self.stats["images"] += 1
        return raw

    def dispatch(self, msg):
        require(type(msg) is dict, "invalid message")
        if msg == {"op": "catalog"}:
            return self.directory()
        if msg.get("op") == "details":
            require(set(msg) == {"op", "ids"}, "invalid details request")
            return self.details(msg["ids"])
        return self.search(msg)


def main():
    session = ProgressiveSearch()
    while True:
        raw = sys.stdin.buffer.readline(MAX_REQUEST + 1)
        if not raw:
            break
        try:
            require(len(raw) <= MAX_REQUEST, "input too long")
            reply = session.dispatch(json.loads(raw))
        except (OSError, TypeError, ValueError, KeyError, RecursionError):
            session.allowed = {}
            print(wire({"status": "error", "error": "Invalid message or damaged index"}), flush=True)
            return 2
        print(wire(reply), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
