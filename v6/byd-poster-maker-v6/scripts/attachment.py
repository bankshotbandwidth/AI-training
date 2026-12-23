"""Check actual placements against host-pinned resources, not a list inside HTML."""

from .common import require


def check_bindings(job, result, resources):
    expected = job["slots"]
    found = {slot["slot"]: slot for slot in result["slots"]}
    require(len(found) == len(result["slots"]), "DUPLICATE_SLOT")
    require(
        set(found) == set(expected), "SLOT_MISMATCH", ",".join(sorted(set(found) ^ set(expected)))[:200]
    )
    regions = []
    for key, exp in expected.items():
        a = found[key]
        require(a["asset"] == exp["asset"], "WRONG_ASSET", key)
        require(a["group"] == exp.get("group", ""), "ASSET_GROUP", key)
        require(a["image"] == (exp["kind"] != "background"), "WRONG_ASSET_KIND", key)
        item = resources[a["asset"]]
        for prop in ("position", "size"):
            if prop in exp:
                require(a[prop] == exp[prop], "WRONG_REGION", key, prop)
        if a["image"]:
            require(a["h"] > 0 and a["w"] > 0, "IMAGE_SIZE", key)
            ratio = (a["w"] / a["h"]) / (item.width / item.height)
            if a["fit"] not in ("contain", "scale-down"):
                require(abs(1 - ratio) < 0.017 and a["fit"] != "none", "IMAGE_DISTORTED", key)
            rect_ratio = (a["b"][2] / max(1, a["b"][3])) / (a["w"] / a["h"])
            require(abs(1 - rect_ratio) < 0.025, "IMAGE_TRANSFORM", key)
        if exp["kind"] == "qr":
            require(exp["caption"] in a["nearby"], "QR_CAPTION", key)
            regions.append((key, a["b"], item.payload))
    return regions
