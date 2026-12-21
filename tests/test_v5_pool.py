"""Validate the v5.3 264-unique-image production pool, perceptual deduplication, occasion/safety routing and realistic enterprise rendering."""
import collections
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from catalog_search import HEROES_ROOT, get_hero_entry, load_catalog, search_heroes
from compile_poster import ASPECT_DIMS, _focal_frame

TOPICS = [
    "春节", "元宵节", "五一劳动节", "端午节", "中秋节", "国庆节", "元旦",
    "三八国际妇女节", "1024程序员节", "中国品牌日", "工程师文化节",
]


def _dhash(im: Image.Image) -> int:
    g = im.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = g.load()
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (1 if px[x, y] > px[x + 1, y] else 0)
    return bits


def test_pool():
    cat = load_catalog()
    mf = json.loads((HEROES_ROOT / "manifest.json").read_text(encoding="utf-8"))
    assert cat["count"] == mf["currently_available"] == len(cat["heroes"]) == len(mf["heroes"]) == 264
    index = {h["id"]: h for h in mf["heroes"]}
    assert len(index) == 264
    assert collections.Counter(h["scenario"] for h in index.values()) == mf["scenario_counts"]
    assert collections.Counter(h["occasion"] for h in index.values() if h.get("occasion")) == dict.fromkeys(TOPICS, 5)
    assert sum(h.startswith("rebuild_") for h in index) == 80

    # Legacy removed duplicate IDs must still resolve transparently to canonical artworks
    for legacy_id, canon_id in (
        ("sc01_11", "v4_lineart_arch_pavilion"),
        ("sc02_13", "v4_lineart_software_kernel"),
        ("sc04_11", "v4_oriental_crystal_patent"),
        ("sc07_08", "v4_lineart_governance_colonnade"),
    ):
        resolved = get_hero_entry(legacy_id)
        assert resolved and resolved["id"] == canon_id, (legacy_id, resolved)

    hashes = set()
    dhashes = []
    for hero in cat["heroes"]:
        record = index[hero["id"]]
        file = HEROES_ROOT / hero["file"]
        assert file.parent.name == record["scenario"] and record["scenario"] in hero["scenes"]
        for key in ("file", "tone", "natural_size", "subject_bbox", "must_keep_bbox", "semantic_tags"):
            assert record.get(key) == hero.get(key), (hero["id"], key)
        hashes.add(hashlib.sha256(file.read_bytes()).digest())
        with Image.open(file) as im:
            im.load()
            assert list(im.size) == hero["natural_size"]
            dhashes.append((hero["id"], _dhash(im)))
        if "text_bbox" not in hero:
            continue
        assert hero["contrast_p02"] >= 4.5, hero["id"]
        for w, h in ASPECT_DIMS.values():
            (x, y, rw, rh), (tx, ty, tw, th) = _focal_frame(hero, w, h, 0, 0)
            l, t, r, b = hero["must_keep_bbox"]
            a, c, d, e = x + l * rw, y + t * rh, x + r * rw, y + b * rh
            assert -0.01 <= a < d <= w + 0.01 and -0.01 <= c < e <= h + 0.01, hero["id"]
            assert -0.01 <= tx < tx + tw <= w + 0.01 and -0.01 <= ty < ty + th <= h + 0.01, hero["id"]
            assert tx + tw <= a + 0.01 or ty + th <= c + 0.01 or tx >= d - 0.01 or ty >= e - 0.01
    assert len(hashes) == 264
    # Enforce zero dHash==0 exact visual duplicates across all 264 images
    for i in range(len(dhashes)):
        for j in range(i + 1, len(dhashes)):
            assert dhashes[i][1] != dhashes[j][1], f"Exact perceptual duplicate: {dhashes[i][0]} vs {dhashes[j][0]}"


def test_routing():
    for i, topic in enumerate(TOPICS, 1):
        expected = {f"fest_f{i:02}{k}" for k in "abcde"}
        for alias in load_catalog()["occasions"][topic]:
            assert {h["id"] for h in search_heroes(scene=alias)} == expected, alias
        for aspect in ("3:4", "16:9"):
            hits = search_heroes("活动", topic + "活动", aspect=aspect)
            assert {h["id"] for h in hits} == expected
            w, h = hits[0]["natural_size"]
            assert (w > h) == (aspect == "16:9"), topic
        # Pre-holiday safety / incident / compliance alerts must NEVER return festive images AND must fall back to sober 07 safety pool (non-empty!)
        safety_hits = search_heroes(context=topic + "事故通报")
        assert len(safety_hits) >= 3 and not any(h["id"].startswith("fest_") for h in safety_hits), (topic, safety_hits)
    assert len(search_heroes(context="中秋国庆双节", top_k=20)) == 10
    assert len(search_heroes(context="春节新年贺词")) == 5
    for scene in range(1, 12):
        hits = search_heroes(f"{scene:02}", top_k=5)
        assert len(hits) == 5
        assert all(h["id"].startswith("fest_") == (scene >= 9) for h in hits)
    assert not any(h["id"].startswith("fest_") for h in search_heroes("04", "工程师专利表彰"))
    # Unlisted traditional solar terms must route to warm oriental/social art, never software/governance line-art
    chongyang_ids = {h["id"] for h in search_heroes(context="重阳节敬老茶话活动", top_k=5)}
    assert "v4_lineart_software_kernel" not in chongyang_ids and "v4_lineart_governance_colonnade" not in chongyang_ids


def test_installed():
    zip_file = ROOT / "dist/byd-poster-maker-v5.3.zip"
    sha_file = ROOT / "dist/byd-poster-maker-v5.3.zip.sha256"
    assert zip_file.is_file() and sha_file.is_file()
    actual_sha = hashlib.sha256(zip_file.read_bytes()).hexdigest()
    assert actual_sha in sha_file.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(zip_file) as archive:
            archive.extractall(tmp)
        install = tmp / "byd-poster-maker-v5"
        cli = install / "scripts/poster_cli.py"

        def execute(*args):
            return json.loads(
                subprocess.check_output(
                    [sys.executable, "-I", "-X", "utf8", str(cli), *args],
                    cwd=tmp,
                    env={**os.environ, "PYTHONUTF8": "1"},
                )
            )

        for i, topic in enumerate(TOPICS):
            aspect = list(ASPECT_DIMS)[i % 6]
            results = execute("search-heroes", "--context", topic, "--aspect", aspect)
            assert results["count"] == 5
            choice = results["candidates"][0]["id"]
            assert choice.startswith(f"fest_f{i + 1:02}")
            # Realistic enterprise poster with org_name, kicker, pill, 2-line headline, subtitle & footer (omitting mood!)
            spec = {
                "canvas": {"aspect": aspect},
                "backdrop": {"hero_id": choice},
                "first_eye": {
                    "pill": f"2026 {topic}温情关怀",
                    "headline": [f"同心共迎{topic}", "笃行致远启新程"],
                },
                "second_eye": {
                    "org_name": "集团工会委员会 · 行政服务中心",
                    "kicker": "ENTERPRISE CULTURE // 2026",
                    "subtitle": "感谢每一位奋斗者的坚守与付出，祝愿阖家幸福万事顺意",
                },
                "third_eye": {
                    "block_type": "none",
                    "items": [],
                    "footer": {
                        "primary": "温馨提示：请各部门妥善做好节前巡检与值班衔接",
                        "secondary": "总值班室：内线 8000-1234",
                        "qr_source": None,
                    },
                },
            }
            (tmp / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            out = execute("build", "spec.json", "poster.png", "--jpg")
            comp = out["compiled"]
            report = out["render"]
            assert report["pass"] and not report["warnCount"] and not report["errorCount"], (topic, aspect, report)
            if topic in ("春节", "元宵节", "端午节", "中秋节", "国庆节", "中国品牌日"):
                assert comp["mood_used"] != "02_glacier_blue", (topic, comp["mood_used"])
            draft_txt = (tmp / "draft_v1.html").read_text(encoding="utf-8")
            assert "filter:blur(40px)" not in draft_txt
            assert Path(report["shareJpg"]).is_file()
            with Image.open(tmp / "poster.png") as im:
                assert im.size == tuple(2 * n for n in ASPECT_DIMS[aspect])


if __name__ == "__main__":
    test_pool()
    test_routing()
    test_installed()
    print("[PASS] 264 unique images, 11 occasions, 6 aspects, realistic enterprise metadata & extracted CLI")
