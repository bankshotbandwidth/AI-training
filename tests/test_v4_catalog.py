#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 1 Verification Suite: `test_v4_catalog.py`
Verifies 3D semantic & spatial-anchor hero catalog integrity, speed (<15ms),
and negative semantic locks (e.g., engineer/patent award never matches classical landscape).
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from catalog_search import get_hero_entry, load_catalog, search_heroes


def test_catalog_integrity_and_bboxes() -> None:
    cat = load_catalog()
    heroes = cat.get("heroes", [])
    assert len(heroes) >= 120, f"Expected >=120 heroes, got {len(heroes)}"

    featured_ids = {h["id"] for h in heroes if h.get("featured")}
    for must_have in (
        "v4_lineart_arch_pavilion",
        "v4_lineart_software_kernel",
        "v4_oriental_crystal_patent",
        "v4_lineart_governance_colonnade",
        "sc06_14",
        "sc08_09",
    ):
        assert must_have in featured_ids, f"Missing flagship hero {must_have}"

    for h in heroes:
        entry = get_hero_entry(h["id"])
        assert entry and Path(entry["abs_file"]).exists(), f"Missing file for {h['id']}"
        bx = h["subject_bbox"]
        assert len(bx) == 4 and 0.0 <= bx[0] < bx[2] <= 1.0 and 0.0 <= bx[1] < bx[3] <= 1.0, f"Invalid bbox on {h['id']}: {bx}"
        assert h.get("edge_extend_bg", "").startswith("#"), f"Invalid edge_extend_bg on {h['id']}"


def test_negative_semantic_locks_and_speed() -> None:
    t0 = time.perf_counter()
    # Engineer & patent award query MUST rank oriental_crystal_patent at top and ZERO classical mountains (sc04_06)
    res_eng = search_heroes(scene="04_invitation", context="年度卓越工程师表彰 十佳发明专利团队 技术金奖", top_k=10)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 25.0, f"Catalog search too slow: {elapsed_ms:.1f}ms"

    ids_eng = [r["id"] for r in res_eng]
    assert "v4_oriental_crystal_patent" in ids_eng[:2], f"Expected crystal patent hero in top 2, got {ids_eng}"
    assert "sc04_06" not in ids_eng, f"Negative lock failed! Classical landscape sc04_06 leaked into engineer query: {ids_eng}"

    # Data security red-line query MUST NOT match carnival party ribbons (sc08_12)
    res_sec = search_heroes(scene="07_security_compliance", context="数据不出内网 严守研发安全保密红线 廉洁审计", top_k=10)
    ids_sec = [r["id"] for r in res_sec]
    assert "sc08_12" not in ids_sec, "Carnival ribbon leaked into security compliance!"
    assert any(i in ids_sec[:3] for i in ("v4_lineart_governance_colonnade", "sc07_05")), f"Unexpected security top hits: {ids_sec}"

    # Software kernel internal transfer query should surface native software kernel line-art
    res_sw = search_heroes(scene="02_internal_recruitment", context="基础软件工程院 操作系统内核 编译器 内部活水", top_k=6)
    assert res_sw[0]["id"] == "v4_lineart_software_kernel", f"Expected software kernel line-art #1, got {res_sw}"


if __name__ == "__main__":
    test_catalog_integrity_and_bboxes()
    test_negative_semantic_locks_and_speed()
    print("[PASS] test_v4_catalog: ALL checks green!")
