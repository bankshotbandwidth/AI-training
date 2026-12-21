"""Validate the production pool, occasion routing and offline rendering after extraction."""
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
from catalog_search import HEROES_ROOT, load_catalog, search_heroes
from compile_poster import ASPECT_DIMS, _focal_frame

TOPICS = ["春节", "元宵节", "五一劳动节", "端午节", "中秋节", "国庆节", "元旦",
          "三八国际妇女节", "1024程序员节", "中国品牌日", "工程师文化节"]


def test_pool():
    cat = load_catalog()
    mf = json.loads((HEROES_ROOT / "manifest.json").read_text(encoding="utf-8"))
    assert cat["count"] == mf["currently_available"] == len(cat["heroes"]) == len(mf["heroes"]) == 268
    index = {h["id"]: h for h in mf["heroes"]}
    assert len(index) == 268
    assert collections.Counter(h["scenario"] for h in index.values()) == mf["scenario_counts"]
    assert collections.Counter(h["occasion"] for h in index.values() if h.get("occasion")) == dict.fromkeys(TOPICS, 5)
    assert sum(h.startswith("rebuild_") for h in index) == 80
    hashes = set()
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
        if "text_bbox" not in hero:
            continue
        assert hero["contrast_p02"] >= 4.5, hero["id"]
        for w, h in ASPECT_DIMS.values():
            (x, y, rw, rh), (tx, ty, tw, th) = _focal_frame(hero, w, h, 0, 0)
            l, t, r, b = hero["must_keep_bbox"]
            a, c, d, e = x+l*rw, y+t*rh, x+r*rw, y+b*rh
            assert -.01 <= a < d <= w+.01 and -.01 <= c < e <= h+.01, hero["id"]
            assert -.01 <= tx < tx+tw <= w+.01 and -.01 <= ty < ty+th <= h+.01, hero["id"]
            assert tx+tw <= a+.01 or ty+th <= c+.01 or tx >= d-.01 or ty >= e-.01
    assert len(hashes) == 268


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
        assert not search_heroes(context=topic+"事故通报")
    assert len(search_heroes(context="中秋国庆双节", top_k=20)) == 10
    assert len(search_heroes(context="春节新年贺词")) == 5
    for scene in range(1, 12):
        hits = search_heroes(f"{scene:02}", top_k=5)
        assert len(hits) == 5
        assert all(h["id"].startswith("fest_") == (scene >= 9) for h in hits)
    assert not any(h["id"].startswith("fest_") for h in search_heroes("04", "工程师专利表彰"))


def test_installed():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(ROOT / "dist/byd-poster-maker-v5.0.zip") as archive:
            archive.extractall(tmp)
        install = tmp / "byd-poster-maker-v5"
        cli = install / "scripts/poster_cli.py"
        def execute(*args):
            return json.loads(subprocess.check_output([sys.executable, "-I", "-X", "utf8", str(cli), *args],
                              cwd=tmp, env={**os.environ, "PYTHONUTF8":"1"}))
        for i, topic in enumerate(TOPICS):
            aspect = list(ASPECT_DIMS)[i % 6]
            results = execute("search-heroes", "--context", topic, "--aspect", aspect)
            assert results["count"] == 5
            choice = results["candidates"][0]["id"]
            assert choice.startswith(f"fest_f{i+1:02}")
            spec = {"canvas":{"aspect":aspect}, "backdrop":{"hero_id":choice},
                    "first_eye":{"headline":[topic]}}
            (tmp/"spec.json").write_text(json.dumps(spec), encoding="utf-8")
            out = execute("build", "spec.json", "poster.png", "--jpg")
            report = out["render"]
            assert report["pass"] and not report["warnCount"] and not report["errorCount"], report
            assert Path(report["shareJpg"]).is_file()
            with Image.open(tmp/"poster.png") as im:
                assert im.size == tuple(2*n for n in ASPECT_DIMS[aspect])


if __name__ == "__main__":
    test_pool()
    test_routing()
    test_installed()
    print("[PASS] 268 images, 11 occasions, 6 aspects, extracted CLI")
