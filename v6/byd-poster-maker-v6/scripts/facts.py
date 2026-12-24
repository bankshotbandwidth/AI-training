"""External job validation and visible copy checks. No layout choices."""

import json
import re

from .common import Reject, ident, require, unique_keys


def parse_job(data):
    try:
        j = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise Reject("BAD_JOB") from exc
    require(
        isinstance(j, dict)
        and set(j) - {"preserve_order"}
        == {"id", "revision", "mode", "canvas", "facts", "assets", "slots"},
        "BAD_JOB",
    )
    require(isinstance(j.get("preserve_order", False), bool), "BAD_JOB")
    ident(j["id"])
    require(
        type(j["revision"]) is int
        and 1 <= j["revision"] <= 1000000
        and j["mode"] in ("demo", "release"),
        "BAD_JOB",
    )
    c = j["canvas"]
    require(
        isinstance(c, dict) and set(c) <= {"width", "height", "ratio", "scale", "viewport"},
        "BAD_CANVAS",
    )
    for k, a, b in [("width", 240, 3000), ("viewport", 240, 3600), ("height", 100, 12000)]:
        if k in c or k == "width":
            require(type(c.get(k)) is int and a <= c[k] <= b, "BAD_CANVAS", k)
    require(type(c.get("scale")) in (int, float) and c["scale"] in (1, 1.5, 2, 3), "BAD_SCALE")
    if "ratio" in c:
        r = c["ratio"]
        require(
            isinstance(r, list) and len(r) == 2 and all(type(x) is int and 1 <= x <= 10000 for x in r),
            "BAD_RATIO",
        )
    facts = j["facts"]
    require(isinstance(facts, list) and 1 <= len(facts) <= 300, "BAD_FACTS")
    keys = {}
    for f in facts:
        require(isinstance(f, dict) and set(f) <= {"id", "text", "group"}, "BAD_FACT")
        key = ident(f.get("id"))
        require(
            key not in keys and isinstance(f.get("text"), str) and f["text"].strip(), "BAD_FACT", key
        )
        if "group" in f:
            ident(f["group"])
        keys[key] = f
    slots, assets = j["slots"], j["assets"]
    require(isinstance(slots, dict) and len(slots) <= 48 and isinstance(assets, dict), "BAD_ASSET_LIST")
    used = set()
    for k, v in slots.items():
        ident(k)
        require(
            isinstance(v, dict) and set(v) <= {"asset", "kind", "group", "caption", "position", "size"},
            "BAD_SLOT",
            k,
        )
        a = ident(v.get("asset"))
        require(
            a in assets
            and isinstance(assets[a], dict)
            and v.get("kind") in ("qr", "image", "background"),
            "BAD_SLOT",
            k,
        )
        used.add(a)
        if "group" in v:
            ident(v["group"])
        if v["kind"] == "qr":
            require(
                "payload" in assets[a]
                and "group" in v
                and ident(v.get("caption")) in keys
                and keys[v["caption"]].get("group") == v["group"],
                "QR_CAPTION",
                k,
            )
            if j["mode"] == "release":
                value = assets[a]["payload"]
                require(
                    isinstance(value, str)
                    and not re.search(r"(?i)example\.(com|org|net)|\bDEMO\b|仅供演示", value),
                    "DEMO_IN_RELEASE",
                    k,
                )
        else:
            require("payload" not in assets[a], "QR_UNDECLARED", k)
    require(
        used == {k for k, a in assets.items() if not isinstance(a, dict) or a.get("font") is not True},
        "UNBOUND_RESOURCE",
    )
    return j


def check_copy(job, result):
    expected = {f["id"]: f for f in job["facts"]}
    actual = {f["id"]: f for f in result["facts"]}
    require(not result["unbound"], "UNBOUND_TEXT")
    require(len(actual) == len(result["facts"]), "FACT_DUPLICATE")
    for key, f in expected.items():
        require(key in actual, "FACT_MISSING", key)
        a = actual[key]
        require(a["text"].strip() == f["text"].strip(), "FACT_CHANGED", key)
        require(a["group"] == f.get("group", ""), "FACT_GROUP", key)
    require(set(actual) == set(expected), "FACT_EXTRA")
    if job.get("preserve_order", False):
        require(list(actual) == list(expected), "FACT_ORDER")
    return len(actual)
