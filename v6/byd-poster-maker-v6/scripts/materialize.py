"""Immutable materialization of a job. Assets remain bound to their approved bytes."""

from __future__ import annotations

import copy
import json
import re

from .common import JOB_LIMIT, digest, read_regular, require
from .facts import parse_job

SLOT = "artwork"
BIND = "studioArt"


def validate_source(source, sha):
    blob = read_regular(source, JOB_LIMIT)
    require(digest(blob) == sha, "SOURCE_CHANGED")
    return parse_job(blob)


def materialize(base, original, folder, binding):
    """Original slots/facts stay byte-for-byte equivalent in every candidate."""
    job = copy.deepcopy(base)
    assets = folder / "assets"
    assets.mkdir()
    for obj in base["assets"].values():
        if "file" not in obj:
            continue
        name = obj["file"]
        require(
            type(name) is str
            and re.fullmatch(r"[\w-][\w .-]{0,150}", name)
            and name not in (".", ".."),
            "BAD_ASSET_PATH",
        )
        fp = original / "assets" / name
        require(fp.resolve() == fp, "UNSAFE_FILE")
        blob = read_regular(fp, 16_000_000)
        require(digest(blob) == obj.get("sha256"), "ASSET_HASH")
        if not (assets / name).exists():
            (assets / name).write_bytes(blob)
    if binding:
        reserved = (
            {f["id"] for f in job["facts"]}
            | {f.get("group") for f in job["facts"]}
            | set(job["slots"])
            | set(job["assets"])
        )
        require(not {SLOT, BIND} & reserved, "RESERVED_NAME")
        blob = binding["bytes"]
        require(digest(blob) == binding["sha"], "ASSET_HASH")
        name = "p44-" + binding["sha"] + ".jpg"
        require(not (assets / name).exists(), "RESERVED_NAME")
        (assets / name).write_bytes(blob)
        job["assets"][BIND] = {"file": name, "sha256": binding["sha"]}
        job["slots"] = {SLOT: dict(asset=BIND, kind="background"), **job["slots"]}
    payload = json.dumps(job, ensure_ascii=False, sort_keys=False).encode()
    require(len(payload) <= JOB_LIMIT, "BAD_JOB")
    parse_job(payload)
    path = folder / "job.json"
    path.write_bytes(payload)
    return job, path, digest(payload)


def placement_css(binding):
    """Encode only geometry supplied by the author. Explicit author CSS may override it."""
    if not binding:
        return ""
    p = binding["placement"]
    x, y, w, h = p["slot"]
    offx, offy = p["position"]
    return (
        f":where([data-slot={SLOT}]){{position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;"
        f"background-size:{p['fit']};background-position:{offx * 100}% {offy * 100}%;}}"
    )
