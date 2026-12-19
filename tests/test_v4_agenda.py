"""D01–D03. Run from the repository root. --audit also works on saved v3 outputs."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_and_inspect import DEFAULT_CHROME_ARGS, find_local_browser, render_poster
from layout_archetypes import ARCHETYPES, agenda_items, render_archetype_to_html
import multi_variant
import patch_poster


def agenda():
    brief = json.loads((ROOT / "references/brief-example.json").read_text(encoding="utf-8"))["archetype_example"]
    brief["items"].append({"time": "11:00", "title": "合影留念", "desc": "在起点集合拍摄集体照"})
    return brief


def audit(folder):
    """Check visible group membership without depending on runtime markers."""
    report = json.loads((folder / "variants_report.json").read_text(encoding="utf-8"))
    hits = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=find_local_browser(), args=DEFAULT_CHROME_ARGS)
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.route("http://**/*", lambda route: route.abort())
        page.route("https://**/*", lambda route: route.abort())
        for variant in report["variants"]:
            page.goto((folder / Path(variant["html_path"]).name).resolve().as_uri())
            page.evaluate("document.fonts.ready")
            hits.append(page.evaluate("""items => {
              const leaves = [...document.querySelectorAll('.poster-canvas *')].filter(el =>
                !el.children.length && el.checkVisibility({opacityProperty:true,visibilityProperty:true})
                && el.getBoundingClientRect().height > 0);
              return items.filter(item => {
                let group = leaves.find(el => el.innerText.trim() === item.title);
                while (group && !(group.innerText.includes(item.desc) && group.innerText.includes(item.time))) group = group.parentElement;
                if (!group || items.some(i => i !== item && group.innerText.includes(i.title))) return false;
                return leaves.some(el => group.contains(el) && el.innerText.includes(item.time));
              }).length;
            }""", agenda()["items"]))
        browser.close()
    print("all_pass:", report["all_pass"], "paired:", hits)
    return hits



class AgendaChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="V4 议程 ")
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)

    def inspect(self, html, brief):
        path = self.out / "check.html"
        path.write_text(html, encoding="utf-8")
        return render_poster(path, path.with_suffix(".png"), scale=1, agenda=agenda_items(brief))

    def test_d01_matrix(self):
        result = multi_variant.generate_three_variants(agenda(), self.out, hero_rows=2, scale=1)
        self.assertTrue(result["all_pass"], result)
        self.assertEqual(result["render_count"], 6)
        self.assertEqual(audit(self.out), [4] * 6)
        for v in result["variants"]:
            self.assertEqual(v["agenda"], {"required": 4, "matched": 4, "pass": True})
            saved = json.loads(Path(v["brief_path"]).read_text(encoding="utf-8"))
            self.assertEqual(saved["items"], agenda()["items"])
            self.assertEqual((saved["archetype"], saved["hero_path"]), (v["archetype"], v["hero_path"]))

    def test_all_six_archetypes(self):
        result = multi_variant.generate_three_variants(agenda(), self.out, count=6, scale=1)
        self.assertEqual({v["archetype"] for v in result["variants"]}, set(ARCHETYPES), result)
        self.assertEqual(audit(self.out), [4] * 6)

    def test_d01_swap_and_hidden(self):
        brief = agenda()
        html = render_archetype_to_html(brief)
        swapped = swap(html, "08:30", "09:00")
        hidden = html.replace('data-agenda-item', 'hidden data-agenda-item', 1)
        for markup, matched in [(swapped, 2), (hidden, 3)]:
            report = self.inspect(markup, brief)
            self.assertFalse(report["pass"])
            self.assertEqual(report["agenda"]["matched"], matched)
            self.assertIn("AGENDA_MISMATCH", {i["type"] for i in report["issues"]})

    def test_d02_shared_time_different_locations(self):
        brief = agenda()
        brief["items"] = [
            {"time": "14:00–15:00", "title": "技术分享", "location": "一号厅", "desc": "第一场"},
            {"time": "14:00–15:00", "title": "主题讨论", "location": "二号厅", "desc": "第二场"},
        ]
        html = render_archetype_to_html(brief).replace("14:00–15:00", "１４：００-１５：００")
        report = self.inspect(html, brief)
        self.assertTrue(report["pass"], report)
        self.assertEqual(report["warnCount"], 0, report["issues"])
        report = self.inspect(swap(html, "一号厅", "二号厅"), brief)
        self.assertFalse(report["pass"])
        self.assertEqual(report["agenda"]["matched"], 0)

    def test_d03_no_default_number_or_silent_truncation(self):
        brief = {"title": "周末读书会", "scenario_id": "05_training_promo",
                 "list_items": [{"title": "新书分享"}], "mega_stat": "   "}
        with self.assertRaisesRegex(ValueError, "MISSING_MEGA_STAT"):
            render_archetype_to_html(brief, "mega_number")
        self.assertIn(">0</div>", render_archetype_to_html(dict(brief, mega_stat=0), "mega_number"))
        result = multi_variant.generate_three_variants(brief, self.out, hero_rows=2, scale=1)
        self.assertEqual(result["selectable_count"], 6, result)
        for v in result["variants"]:
            self.assertNotEqual(v["archetype"], "mega_number")
            self.assertNotIn(">2026<", Path(v["html_path"]).read_text(encoding="utf-8"))
        brief["list_items"] *= 5
        with self.assertRaisesRegex(ValueError, "AGENDA_CAPACITY"):
            multi_variant.generate_three_variants(brief, self.out)

    def test_rejected_never_selected_or_published(self):
        brief = agenda()
        patch_poster.render_session(self.out, brief, scale=1)
        published = [self.out / name for name in ("poster.html", "poster_state.json", "poster_v1.png")]
        before = [p.read_bytes() for p in published]
        invalid = swap(render_archetype_to_html(brief), "08:30", "09:00")
        with patch.object(patch_poster, "render_archetype_to_html", return_value=invalid):
            result = patch_poster.patch_text(self.out, {"title": "新版"}, scale=1)
        self.assertFalse(result["report"]["pass"])
        self.assertIsNone(result["png"])
        self.assertFalse((self.out / "poster_v2.png").exists())
        self.assertFalse((self.out / "snapshots/state_v2.json").exists())
        self.assertEqual(before, [p.read_bytes() for p in published])
        with patch.object(multi_variant, "render_archetype_to_html", return_value=invalid):
            result = multi_variant.generate_three_variants(brief, self.out, ["full_bleed_overlay"], count=1, scale=1)
        self.assertFalse(result["all_pass"])
        self.assertIsNone(result["picker_path"])
        self.assertEqual(result["variants"], [])
        self.assertEqual(result["rejected"][0]["reason"], "AGENDA_MISMATCH")

    def test_partial_grid_and_replacement(self):
        def fail_kinetic(brief):
            html = render_archetype_to_html(brief)
            return swap(html, "08:30", "09:00") if brief["archetype"] == "diagonal_kinetic" else html

        with patch.object(multi_variant, "render_archetype_to_html", side_effect=fail_kinetic):
            replaced = multi_variant.generate_three_variants(agenda(), self.out / "retry", count=1, scale=1)
            self.assertEqual(replaced["render_count"], 2)
            self.assertEqual(replaced["selectable_count"], 1)
            self.assertEqual(replaced["variants"][0]["index"], 1)
            self.assertEqual(replaced["variants"][0]["attempt"], 2)
            result = multi_variant.generate_three_variants(agenda(), self.out, count=6,
                                                            diverse_heroes=False, scale=1)
        self.assertFalse(result["all_pass"])
        self.assertEqual(result["selectable_count"], 5, result)
        self.assertTrue(Path(result["fallback"]).is_file())
        self.assertEqual([v["index"] for v in result["variants"]], [1, 2, 3, 4, 5])
        self.assertEqual(result["rejected"][0]["reason"], "AGENDA_MISMATCH")
        self.assertNotIn("diagonal_kinetic", [v["archetype"] for v in result["variants"]])


def swap(html, a, b):
    return html.replace(a, "__swap__").replace(b, a).replace("__swap__", b)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--audit"]:
        sys.exit(0 if audit(Path(sys.argv[2])) == [4] * 6 else 1)
    unittest.main()
