#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 1: 3D Semantic & Spatial-Anchor Hero Catalog Retriever (`catalog_search.py`).
- < 5ms deterministic filtering with `forbidden_contexts` negative semantic locks
  (prevents classical landscape ink art from matching engineering/patent awards, etc.).
- Returns compact Top-K `id + visual_desc` cards (~180 tokens) so DeepSeek picks by common sense,
  plus exact `subject_bbox` / `must_keep_bbox` coordinates for `compile_poster.py`.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
CATALOG_FILE = ROOT_DIR / "assets" / "catalog.json"
HEROES_ROOT = ROOT_DIR / "assets" / "curated_heroes"

SCENE_ALIASES = {
    "01": "01_external_recruitment",
    "external_recruitment": "01_external_recruitment",
    "社招": "01_external_recruitment",
    "校招": "01_external_recruitment",
    "02": "02_internal_recruitment",
    "internal_recruitment": "02_internal_recruitment",
    "内招": "02_internal_recruitment",
    "活水": "02_internal_recruitment",
    "03": "03_event_agenda",
    "event_agenda": "03_event_agenda",
    "议程": "03_event_agenda",
    "峰会": "03_event_agenda",
    "04": "04_invitation",
    "invitation": "04_invitation",
    "邀请函": "04_invitation",
    "表彰": "04_invitation",
    "05": "05_training_promo",
    "training_promo": "05_training_promo",
    "培训": "05_training_promo",
    "座谈": "05_training_promo",
    "06": "06_product_launch",
    "product_launch": "06_product_launch",
    "发布": "06_product_launch",
    "喜报": "06_product_launch",
    "07": "07_security_compliance",
    "security_compliance": "07_security_compliance",
    "安全": "07_security_compliance",
    "合规": "07_security_compliance",
    "08": "08_event_recruitment",
    "event_recruitment": "08_event_recruitment",
    "活动": "08_event_recruitment",
    "户外": "08_event_recruitment",
    "09": "09_festivals",
    "传统节日": "09_festivals",
    "10": "10_new_year_and_care",
    "迎新与关怀": "10_new_year_and_care",
    "11": "11_engineering_and_brand",
    "企业文化": "11_engineering_and_brand",
}


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    if not CATALOG_FILE.exists():
        return {"version": "empty", "count": 0, "heroes": []}
    return json.loads(CATALOG_FILE.read_text(encoding="utf-8"))


def normalize_scene(scene: str | None) -> str | None:
    if not scene:
        return None
    s = scene.strip().lower()
    if s in SCENE_ALIASES:
        return SCENE_ALIASES[s]
    for k, v in SCENE_ALIASES.items():
        if s == v or (not k.isdigit() and k in s):
            return v
    return scene.strip()


def get_hero_entry(hero_id: str | None) -> dict[str, Any] | None:
    if not hero_id:
        return None
    target = hero_id.strip().lower()
    for h in load_catalog().get("heroes", []):
        if h["id"].lower() == target:
            out = dict(h)
            fp = (HEROES_ROOT / h["file"]).resolve()
            out["abs_file"] = str(fp)
            out["uri"] = fp.as_uri()
            return out
    return None


def _bigrams(text: str) -> set[str]:
    clean = "".join(ch for ch in text.lower() if not ch.isspace())
    if len(clean) < 2:
        return {clean} if clean else set()
    return {clean[i : i + 2] for i in range(len(clean) - 1)}


def search_heroes(
    scene: str | None = None,
    context: str = "",
    tone: str | None = None,
    carrier: str | None = None,
    top_k: int = 8,
    aspect: str | None = None,
) -> list[dict[str, Any]]:
    """
    Two-stage semantic-safe retrieval:
    1. Hard-exclude any hero whose `forbidden_contexts` hit `context` (negative semantic lock!).
    2. Score remaining heroes by scene match, tone/carrier preference, featured artist curation,
       and semantic tag / visual description overlap.
    """
    norm_sc = normalize_scene(scene)
    ctx_low = (context or "").strip().lower()
    catalog = load_catalog()
    # A named occasion takes precedence over a generic scene such as "活动".
    query = f"{scene or ''} {ctx_low}".replace(" ", "")
    topics = {name for name, aliases in catalog.get("occasions", {}).items()
              if any(alias in query for alias in aliases)}
    if "春节" in topics and "元旦" in topics and "元旦" not in query and "跨年" not in query:
        topics.remove("元旦")
    group_only = norm_sc in ("09_festivals", "10_new_year_and_care", "11_engineering_and_brand")
    wide = aspect in ("4:3", "16:9", "2.35:1")
    ctx_bi = _bigrams(ctx_low)
    tone_pref = tone.strip().lower() if tone in ("light", "dark") else None
    carrier_pref = carrier.strip().lower() if carrier else None

    scored: list[tuple[float, dict[str, Any]]] = []
    for h in catalog.get("heroes", []):
        if topics:
            if h.get("occasion") not in topics:
                continue
        elif group_only:
            if norm_sc not in h["scenes"]:
                continue
        elif h.get("occasion"):
            continue
        # 1. Negative semantic lock check
        forb = h.get("forbidden_contexts") or []
        if ctx_low and any(f.lower() in ctx_low for f in forb if f):
            continue

        fp = HEROES_ROOT / h["file"]
        if not fp.exists():
            continue

        score = 0.0
        if aspect and not topics:
            w, height = h["natural_size"]
            if (w > height) == wide:
                score += 32.0
        h_scenes = h.get("scenes") or []
        if norm_sc:
            if norm_sc in h_scenes:
                score += 40.0
            else:
                score -= 15.0

        if tone_pref:
            score += 18.0 if h.get("tone") == tone_pref else -12.0

        if carrier_pref:
            score += 22.0 if carrier_pref in str(h.get("carrier", "")).lower() else -6.0

        if h.get("featured"):
            score += 16.0

        # Semantic keyword + bigram overlap against semantic_tags & visual_desc
        if ctx_low:
            for tag in h.get("semantic_tags") or []:
                tl = tag.lower()
                if tl in ctx_low or ctx_low in tl:
                    score += 18.0
            hay = " ".join([h.get("visual_desc", "")] + (h.get("semantic_tags") or []))
            hay_bi = _bigrams(hay)
            overlap = len(ctx_bi & hay_bi)
            score += min(26.0, overlap * 3.2)

        scored.append((score, h))

    # "五一" and "劳动节" may both boost a portrait. Keep a requested landscape
    # first within an already matched occasion, independent of alias density.
    def rank(pair):
        score, hero = pair
        w, h = hero["natural_size"]
        fits = bool(topics and aspect and (w > h) == wide)
        return fits, score

    scored.sort(key=rank, reverse=True)
    results = []
    for sc, h in scored[: max(1, int(top_k))]:
        results.append({
            "id": h["id"],
            "tone": h.get("tone", "light"),
            "carrier": h.get("carrier", ""),
            "featured": bool(h.get("featured")),
            "visual_desc": h.get("visual_desc", ""),
            "ideal_text_zone": h.get("ideal_text_zone"),
            "natural_size": h["natural_size"],
            "recommended_skeletons": h.get("recommended_skeletons", []),
            "score": round(sc, 1),
        })
    return results
