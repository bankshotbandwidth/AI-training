"""T02 D04–D07. Inspect actual SVG geometry, CLI results and browser layout offline."""
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from font_loader import get_local_font_css
from procedural_graphics import chart_metadata, render_chart_svg
from render_and_inspect import DEFAULT_CHROME_ARGS, find_local_browser
import run_deepseek_1017 as host


def series(*values):
    return [{"id": f"m{i}", "label": f"指标{i}", "value": value} for i, value in enumerate(values)]


def marks(svg):
    return ET.fromstring(svg).findall(".//*[@data-item-id]")


def rings(svg):
    return ET.fromstring(svg).findall(".//{*}circle[@stroke-dasharray]")


def ratio(ring):
    return float(ring.get("stroke-dasharray").split()[0]) / (math.tau * float(ring.get("r")))


def bars(svg):
    return [rect for rect in ET.fromstring(svg).findall(".//{*}rect") if rect.get("fill", "").startswith("url(")]


def cli(kind, raw, *extra):
    return subprocess.run([sys.executable, str(ROOT/"scripts/canvas_tools.py"), "chart",
                           "--type", kind, "--data", str(raw), *extra], capture_output=True,
                          encoding="utf-8", timeout=20)


class ChartTests(unittest.TestCase):
    def test_five_kpi_roundtrip(self):
        data = series(0, "0.01", "99.99", 100, "87.340")
        svg = render_chart_svg("kpi", data)
        info = chart_metadata(svg)
        self.assertEqual((info["actual_type"], info["input_count"], info["rendered_count"]), ("kpi", 5, 5))
        groups = marks(svg)
        self.assertEqual([g.get("data-item-id") for g in groups], [it["id"] for it in data])
        self.assertEqual(len({g.find("{*}circle").get("cy") for g in groups}), 2)
        for g, it in zip(groups, data):
            self.assertIn(f'{it["value"]}%', list(g.itertext()))
            self.assertIn(it["label"], list(g.itertext()))
        again = render_chart_svg("kpi", info["source"], dark=True)
        self.assertEqual(chart_metadata(again)["source"], info["source"])

    def test_kpi_redundant_caption_only(self):
        data = [dict(label="甲", value="3.00", sub="3.00%"),dict(label="乙",value="4",sub="含分支")]
        svg = render_chart_svg("kpi",data)
        a,b = marks(svg)
        self.assertEqual(list(a.itertext()).count("3.00%"),1)
        self.assertIn("含分支",list(b.itertext()))
        self.assertEqual(data[0]["sub"],"3.00%")
        counted = render_chart_svg("donut",series(2,3),unit="人")
        self.assertFalse(any(t.endswith("%") for t in ET.fromstring(counted).itertext()))

    def test_kpi_zero_and_thresholds(self):
        svg = render_chart_svg("kpi", series(0, "0.01", "99.99", 100))
        self.assertEqual(len(marks(svg)[0].findall("{*}circle")), 1)
        self.assertEqual(len(rings(svg)), 3)
        for circle, expected in zip(rings(svg), [.0001, .9999, 1]):
            self.assertEqual(circle.get("stroke-linecap"), "butt")
            self.assertAlmostEqual(ratio(circle), expected, places=11)
        self.assertAlmostEqual(ratio(rings(render_chart_svg(
            "kpi", [dict(value=1, max=8)], unit="件"))[0]), .125)

    def test_zero_and_fraction_bars(self):
        svg = render_chart_svg("bar", series(0, "0.01", "99.99"))
        self.assertEqual(len(bars(svg)), 2)
        for rect, expected in zip(bars(svg), [.0888, 887.9112]):
            self.assertAlmostEqual(float(rect.get("width")), expected, places=8)
        self.assertFalse(bars(render_chart_svg("bar", series(0, 0), unit="件")))

    def test_radar_per_axis_geometry(self):
        data = series(0, Decimal("0.01"), Decimal("99.99"), 1)
        data[-1]["max"] = 4
        svg = render_chart_svg("radar", data)
        points = ET.fromstring(svg).findall(".//{*}polygon")[-1].get("points").split()
        self.assertEqual(len(points), 4)
        for pair, expected in zip(points, (0, .0001, .9999, .25)):
            x, y = map(float, pair.split(","))
            self.assertAlmostEqual(math.hypot(x-460, y-235) / 148, expected, places=10)

    def test_rejections_are_indexed(self):
        for kind in ("kpi", "radar", "bar", "donut"):
            for invalid in ({}, {"value": None}, {"value": True}, {"value": "NaN"}, {"value": float("inf")},
                            {"value": "-Infinity"}, {"value": "x"}, {"value": 20, "max": 0},
                            {"value": 20, "max": -5}, {"value": 20, "max": None}):
                with self.subTest(kind=kind, item=invalid), self.assertRaisesRegex(ValueError, r"items\[1\]"):
                    render_chart_svg(kind, [{"value": 1}, invalid, {"value": 2}])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            render_chart_svg("kpi", [dict(value=5, id="a"), dict(value=20, id="a")])

    def test_outside_scale_uses_signed_bars(self):
        for kind in ("kpi", "radar", "bar"):
            svg = render_chart_svg(kind, series(-12, 0, 125))
            self.assertEqual(chart_metadata(svg)["actual_type"], "bar")
            neg, pos = bars(svg)
            self.assertAlmostEqual(float(neg.get("x"))+float(neg.get("width")), float(pos.get("x")))
            self.assertAlmostEqual(float(pos.get("width"))/float(neg.get("width")), 125/12)
            self.assertIn("-12%", list(marks(svg)[0].itertext()))
            self.assertIn("125%", list(marks(svg)[2].itertext()))
        self.assertEqual(chart_metadata(render_chart_svg("kpi", [dict(value=51,max=50)], unit="次"))["actual_type"], "bar")

    def test_donut_shares_do_not_invent_a_total(self):
        for data in [series(30,20), series("33.33","33.33","33.33"), series(0,0)]:
            svg = render_chart_svg("donut", data)
            self.assertEqual(chart_metadata(svg)["fallback_reason"], "INCOMPLETE_SHARE")
            self.assertFalse(rings(svg))
            self.assertEqual(len(marks(svg)), len(data))
            for rect, it in zip(bars(svg), data):
                self.assertAlmostEqual(float(rect.get("width"))/888, float(it["value"])/100)
        for bad in [series(-1,101), series(50,"50.01")]:
            with self.assertRaisesRegex(ValueError, "items"):
                render_chart_svg("donut", bad)

    def test_donut_arc_lengths_and_starts(self):
        for data, mode, expected in [
                (series(0, "0.01", "99.99"), "share", [.0001,.9999]),
                (series(0,100), "share", [1.0]), (series(30,20), "count", [.6,.4])]:
            svg = render_chart_svg("donut", data, mode=mode)
            arcs = rings(svg)
            self.assertEqual(len(arcs), len(expected))
            start = -90
            for arc, value in zip(arcs, expected):
                self.assertAlmostEqual(float(arc.get("transform").split()[0][7:]), start)
                self.assertAlmostEqual(ratio(arc), value, places=11)
                start += value * 360
            self.assertAlmostEqual(start, 270)
        with self.assertRaisesRegex(ValueError, "positive"):
            render_chart_svg("donut", series(0,0), mode="count")
        self.assertEqual(chart_metadata(render_chart_svg("donut",series(3,2),unit="件"))["mode"],"count")

    def test_count_preserves_raw_values_and_summary(self):
        data = series(99999, 1)
        svg = render_chart_svg("donut", data, unit="人")
        self.assertNotIn("100%", list(ET.fromstring(svg).itertext()))
        self.assertIn("99999人", list(marks(svg)[0].itertext()))
        svg = render_chart_svg("donut", data, unit="人", width=500, title="已登记", center_value="100000人")
        self.assertEqual(chart_metadata(svg)["fallback_reason"], "LEGEND_SPACE")
        self.assertIn("已登记 100000人", list(ET.fromstring(svg).itertext()))

    def test_long_title_preserves_donut(self):
        for center in ("", "50人"):
            title = "各片区报名人数构成"
            svg = render_chart_svg("donut", series(30,20), title=title, unit="人", center_value=center)
            self.assertEqual(chart_metadata(svg)["actual_type"], "donut")
            labels = [e.text for e in ET.fromstring(svg).findall(".//{*}text")]
            self.assertEqual(labels.count(title), 1)
            if center:
                self.assertIn(center, labels)
            self.assertEqual(len(rings(svg)), 2)
            self.assertAlmostEqual(ratio(rings(svg)[0]), .6)

    def test_chart_keeps_its_readable_surface(self):
        from color_extractor import _contrast_ratio, list_mood_palettes
        from procedural_graphics import _hex_to_rgb
        for mood in list_mood_palettes():
            for kind in ("kpi", "bar", "donut", "radar"):
                svg = render_chart_svg(kind, series(10,30,60), mood=mood["id"])
                bg = chart_metadata(svg)["palette"]["surface"]
                self.assertIn("background-color:"+bg, ET.fromstring(svg).get("style"))
                for group in marks(svg):
                    for node in group.iter():
                        if node.tag.split("}")[-1] in ("text", "tspan"):
                            ratio = _contrast_ratio(_hex_to_rgb(node.get("fill")), _hex_to_rgb(bg))
                            self.assertGreaterEqual(ratio, 4.5, (mood["id"],kind,node.text))

    def test_measure_and_category_colors(self):
        from color_extractor import list_mood_palettes, _contrast_ratio
        from procedural_graphics import _hex_to_rgb
        for mood in list_mood_palettes():
            for kind in ("kpi", "bar", "donut"):
                svg = render_chart_svg(kind, series(10,20,30,40), mood=mood["id"])
                pal = chart_metadata(svg)["palette"]
                keys = pal["series"]
                self.assertEqual(len(set(keys)), 4 if kind=="donut" else 1)
                if kind != "donut":
                    gradients = ET.fromstring(svg).findall(".//{*}linearGradient")
                    self.assertEqual(len(gradients), 4)
                    self.assertTrue(all(keys[0] in [v.get("stop-color") for v in g] for g in gradients))
                for key in keys:
                    self.assertGreaterEqual(_contrast_ratio(_hex_to_rgb(key), _hex_to_rgb(pal["surface"])), 3)
        items = series(10,20)
        items[1]["color"] = "#112233"
        self.assertEqual(chart_metadata(render_chart_svg("kpi", items, accent="#512340"))["palette"]["series"],
                         ["#512340","#112233"])
        fallback = chart_metadata(render_chart_svg("donut", series(12,44)))
        self.assertEqual(fallback["actual_type"], "bar")
        self.assertEqual(len(set(fallback["palette"]["series"])),1)

    def test_uid_and_recolor(self):
        for kind in ("kpi", "radar", "donut", "bar"):
            svgs = [render_chart_svg(kind, series(10,30,60), uid_prefix="same", dark=dark)
                    for dark in (False,True)]
            used = set()
            for svg in svgs:
                ids = [v.get("id") for v in ET.fromstring(svg).iter() if "id" in v.attrib]
                self.assertTrue(ids)
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(used.isdisjoint(ids))
                used.update(ids)
                self.assertTrue(set(re.findall(r"url\(#([\w-]+)\)", svg)).issubset(ids))
            self.assertEqual(chart_metadata(svgs[0])["source"], chart_metadata(svgs[1])["source"])
            self.assertNotEqual(chart_metadata(svgs[0])["palette"], chart_metadata(svgs[1])["palette"])

    def test_cli_json_and_invalid_output(self):
        raw = '[{"label":"精度","value":0.0100},{"label":"临界","value":99.9900}]'
        inline = cli("donut", raw)
        self.assertEqual(inline.returncode, 0, inline.stderr)
        self.assertTrue(inline.stdout.startswith("<svg"))
        self.assertIn("0.0100%", list(marks(inline.stdout)[0].itertext()))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"测试 图表.svg"
            saved = cli("donut", json.dumps(series(30,20)), "-o", str(path))
            meta = json.loads(saved.stdout)
            self.assertEqual((meta["type"],meta["items"],meta["rendered_count"]), ("bar",2,2))
            before = path.read_bytes()
            self.assertEqual(chart_metadata(before)["source"], meta["source"])
            bad = cli("bar",'[{"label":"未提供"}]',"-o",str(path))
            self.assertEqual(bad.returncode,2)
            self.assertIn("items[0].value",json.loads(bad.stderr)["detail"])
            self.assertEqual(before,path.read_bytes())

    def test_offline_host_feedback(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = host.Session(Path(tmp)/"session",host.options(["--case","C03","--auto-confirm"]),host.cases()[2])
            def draw(data, mode):
                return s.canvas("chart",json.dumps(["--type","donut","--mode",mode,"--data",json.dumps(data)]))
            self.assertEqual(draw(series(30,20),"count")["actual_type"],"donut")
            self.assertEqual(draw(series(30,20),"share")["fallback_reason"],"INCOMPLETE_SHARE")
            self.assertIn("items[0].value",draw([{}],"share")["detail"])

    def test_short_series_labels_at_mobile_card_width(self):
        for kind, unit in [("bar","%"), ("donut","人")]:
            svg = render_chart_svg(kind,[dict(label="甲类",value=20),dict(label="乙类",value=30)],unit=unit)
            for mark in marks(svg):
                for text in mark.findall("{*}text"):
                    self.assertGreaterEqual(int(text.get("font-size"))*820/920, 24)

    def test_actual_label_bounds(self):
        data = series(0, 0.01, 99.99, 100, 92)
        for i, item in enumerate(data):
            item["label"] = "跨区域智能制造流程自动化验收指标" + str(i+1)
            item["sub"] = "季度实测"
        first = render_chart_svg("kpi", data)
        self.assertEqual(chart_metadata(first)["actual_type"], "kpi")
        data[0]["label"] *= 4
        second = render_chart_svg("kpi", data)
        self.assertEqual(chart_metadata(second)["fallback_reason"], "KPI_SPACE")
        roomy = render_chart_svg("bar",series(0,75,100)) + render_chart_svg("donut",series(2,3),unit="人")
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            html = Path(tmp)/"charts.html"
            html.write_text('<meta charset="utf-8"><style>'+get_local_font_css()+
                            'body{width:920px;margin:0}</style>'+first+second+roomy, encoding="utf-8")
            browser = pw.chromium.launch(executable_path=find_local_browser(), args=DEFAULT_CHROME_ARGS)
            page = browser.new_page()
            page.goto(html.as_uri())
            page.evaluate("document.fonts.ready")
            errors = page.evaluate("""() => [...document.querySelectorAll('svg')].flatMap(svg => {
              const bounds=svg.getBoundingClientRect();
              const labels=[...svg.querySelectorAll('text')].map(el=>el.getBoundingClientRect());
              return labels.filter((r,i)=>r.x<bounds.x-1 || r.right>bounds.right+1 || r.y<bounds.y-1 ||
                r.bottom>bounds.bottom+1 || labels.slice(i+1).some(b =>
                Math.min(r.right,b.right)-Math.max(r.x,b.x)>1 &&
                Math.min(r.bottom,b.bottom)-Math.max(r.y,b.y)>1)).map(r=>[r.x,r.y,r.width,r.height]);
            })""")
            browser.close()
        self.assertFalse(errors, errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)
