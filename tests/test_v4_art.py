"""Local tests of the free-canvas image palette and the model's choice."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageColor
import run_deepseek_1017 as host
from render_and_inspect import image_size
from color_extractor import sample_art, paired_colors, _contrast_ratio


class Art(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root/"session"
        self.s = host.Session(self.work, host.options(["--case","C01","--auto-confirm","--no-vision"]),
                              dict(case_id="offline",turns=["主题"],fixtures=[]))
        self.s.confirmed = True
        self.photo = self.work/"photo.png"
        Image.new("RGB",(96,72),"#b57346").save(self.photo)

    def test_sample_and_contrast(self):
        for dark in (True,False):
            art = sample_art(self.photo,dark)
            self.assertEqual(art["anchor"],"#B57346")
            pal = art["palette"]
            for key in ("ink","detail","accent-text","muted-text"):
                for base in ("bg","surface"):
                    colors = {**pal, **paired_colors(pal)}
                    self.assertGreaterEqual(_contrast_ratio(ImageColor.getrgb(colors[key]),
                                                            ImageColor.getrgb(colors[base])),4.5)

    def test_quiet_band_and_transparency(self):
        img = Image.new("RGBA",(72,72),(255,0,0,0))
        img.paste("#777777",(31,0,72,72))
        img.paste("#444444",(48,10,68,64))
        img.save(self.photo)
        art = sample_art(self.photo)
        self.assertEqual(art["quiet"],"left")
        self.assertEqual(len(set(ImageColor.getrgb(art["palette"]["accent"]))),1)
        Image.new("RGBA",(72,72)).save(self.photo)
        with self.assertRaises(ValueError):
            sample_art(self.photo)

    def test_image_read_boundaries(self):
        self.assertEqual(image_size(self.photo, "PNG", root=self.work), (96, 72))
        outside = self.root/"outside.png"
        outside.write_bytes(self.photo.read_bytes())
        wrong = self.work/"not_an_image.txt"
        wrong.write_bytes(self.photo.read_bytes())
        for file in (outside, wrong, self.work/"folder.png"):
            if file.name == "folder.png":
                file.mkdir()
            with self.subTest(file=file.name), patch.object(Path, "open", side_effect=AssertionError):
                with self.assertRaises(ValueError):
                    sample_art(file, root=self.work)
                with self.assertRaises(ValueError):
                    image_size(file, "PNG", root=self.work)
        disguised = self.work/"wrong.jpg"
        disguised.write_bytes(self.photo.read_bytes())
        with self.assertRaisesRegex(ValueError, "INVALID_FORMAT"):
            sample_art(disguised, root=self.work)
        with self.assertRaisesRegex(ValueError, "INVALID_FORMAT"):
            image_size(disguised, "JPEG", root=self.work)
        with self.assertRaisesRegex(ValueError, "INVALID_FORMAT"):
            image_size(self.photo, "JPEG", root=self.work)

    def test_sample_links(self):
        link = self.work/"link.png"
        try:
            link.symlink_to(self.photo)
        except (OSError, NotImplementedError):
            self.skipTest("filesystem does not support symlinks")
        with self.assertRaisesRegex(ValueError, "INVALID_IMAGE_FILE"):
            sample_art(link, root=self.work)
        alias = self.work/"copy.png"
        alias.hardlink_to(self.photo)
        with self.assertRaisesRegex(ValueError, "INVALID_IMAGE_FILE"):
            image_size(alias, "PNG", root=self.work)

    def test_outside_and_cache(self):
        outside = self.root/"other.png"
        outside.write_bytes(self.photo.read_bytes())
        args = ["prepare","assets","--session",".","--mood","09","--sample","../other.png",
                "--sample","photo.png","--sample","photo.png"]
        def prepare():
            return json.loads(host.run_cli(self.work,"canvas_tools.py",args,10))
        first = prepare()
        self.assertEqual(len(first["tones"]),1)
        self.assertEqual(first["unsampled"],[1])
        self.assertEqual(prepare()["steps"]["palette.css"]["status"],"cached")
        Image.new("RGB",(96,72),"#406a7d").save(self.photo)
        self.assertNotEqual(first["tones"],prepare()["tones"])
        css = (self.work/"palette.css").read_text()
        self.assertIn(":root",css)
        self.assertIn('.poster-canvas[data-tone="t2"]',css)
        self.assertNotIn(first["tones"][0]["accent"],css)

    def test_event_without_data_does_not_create_a_chart_slot(self):
        self.s.freeze("活动海报 16:9，5月28日 10:30，东区广场。")
        result = self.s.canvas("chart",["--type","kpi","--data",'[{"label":"占位","value":"1"}]'])
        self.assertEqual(result["error"],"UNSOURCED_CHART_DATA")
        self.assertFalse(self.s.chart_series)
        self.s.freeze("补充完成率 98%")
        result = self.s.canvas("chart",["--type","kpi","--data",'[{"label":"完成率","value":"98"}]'])
        self.assertIn("embed",result)

    def test_invalid_edit_preserves_draft(self):
        self.s.pending = []
        self.s.renders = self.s.looks = 0
        self.s.draft = '<div class="poster-canvas"></div>'
        with self.assertRaises(host.ToolInput):
            self.s.submit("revise_draft", {"edits":[{"old":"<div", "new":'<div data-tone="t8"'}]})
        self.assertEqual(self.s.draft,'<div class="poster-canvas"></div>')
        self.assertEqual(self.s.renders,0)

    def test_composition_warnings(self):
        from render_and_inspect import browser_batch, DOM_INSPECTOR_JS
        with browser_batch() as browser:
            page = browser.new_page()
            for opacity,caption,expected in [(.3,"微信扫码报名",{"FAINT_HERO","REPEATED_SCAN_COPY"}),
                                             (1,"活动通知",set())]:
                page.set_content(f"""<meta charset=utf-8>
                  <main class="poster-canvas" data-tone="t1" style="width:1080px;height:1440px">
                  <img style="width:1080px;height:550px;object-fit:cover;opacity:{opacity}"
                    src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='140'/%3E">
                  <div>扫码报名</div><div>{caption}</div></main>""")
                report = page.evaluate(DOM_INSPECTOR_JS)
                codes = {w["type"] for w in report["designWarnings"]}
                self.assertEqual(codes & {"FAINT_HERO","REPEATED_SCAN_COPY"},expected)
                self.assertEqual("扫码" in host.design_review(report),bool(expected))

            for fit,warning in (("cover",True),("contain",False)):
                page.set_content(f"""<main class="poster-canvas" style="width:1080px;height:1440px">
                  <img style="width:230px;height:640px;object-fit:{fit}"
                    src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='200'/%3E">
                  </main>""")
                result = page.evaluate(DOM_INSPECTOR_JS)
                self.assertEqual("PHOTO_CROP" in {w["type"] for w in result["designWarnings"]},warning)

    def test_chart_roundtrip(self):
        (self.work/"qr.png").write_bytes(self.photo.read_bytes())
        self.s.facts = {"required_assets":["photo.png","qr.png"]}
        data = self.s.canvas("prepare",["assets","--mood","09"])
        self.assertEqual(len(data["tones"]),1)
        self.s.canvas("chart",["--type","kpi","--data",'[{"label":"进度","value":"7.50"}]'])
        def meta():
            return host.chart_metadata(self.s.charts["chart_1"])
        first = meta()
        template = '<div class="poster-canvas" style="--accent:#aaaaaa" data-tone="t1"><img src="photo.png"></div>'
        with self.assertRaises(host.ToolInput):
            self.s.resolve_tone(template)
        self.assertIsNone(self.s.resolve_tone(template.replace('data-tone="t1"', '')))
        self.s.draft = '<div data-tone="t1" class="poster-canvas x"><img src="photo.png"></div>'
        self.s.apply_tone()
        self.assertEqual(first["source"],meta()["source"])
        self.assertEqual(meta()["palette"]["accent"],data["tones"][0]["accent"])
        self.s.draft = '<div class="poster-canvas" data-tone="t1"></div>'
        with self.assertRaises(host.ToolInput):
            self.s.apply_tone()
        self.s.draft = '<div class="poster-canvas"></div>'
        self.s.apply_tone()
        self.assertEqual(first["palette"],meta()["palette"])


if __name__=="__main__":
    unittest.main(verbosity=2)
