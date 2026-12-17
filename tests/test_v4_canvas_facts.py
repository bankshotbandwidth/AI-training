"""Channel A, real Chromium and offline model replay. No external calls."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

import run_deepseek_1017 as host
from test_deepseek_1017_host import Replay, call, canvas
from canvas_facts import bind_assets, check_facts, from_prompt, read_facts, validate
from render_and_inspect import find_local_browser, DEFAULT_CHROME_ARGS
sys.path.insert(0, str(host.EVAL))
from grade_eval import grade_single_case


def poster(body):
    return ('<meta charset="utf-8"><style>*{margin:0}.poster-canvas{width:1080px;height:1440px;'
            'background:white;color:black;font-size:32px}h1{font-size:80px}</style>'
            '<div class="poster-canvas">' + body + '</div>')


def agenda():
    return ('<h1>智能制造技术沙龙</h1><p>12月18日 14:00–17:00 深圳坪山六角大楼 3F 报告厅</p>'
            '<section><p>14:00 开场致辞</p><p>14:30 产线视觉质检实践</p>'
            '<p>15:30 具身智能搬运分享</p><p>16:30 现场答疑交流</p></section>')


def swapped(text):
    return text.replace("14:00 开场", "14:30 开场").replace("14:30 产线", "14:00 产线")


class SourceChecks(unittest.TestCase):
    def test_speaker_credit_with_optional_attachment(self):
        for prompt, want in [
            ("主讲嘉宾陈星（交互设计师，photo.jpg）",["陈星","交互设计师"]),
            ("讲师：叶杉（IT 负责人）",["叶杉","IT 负责人"]),
            ("主讲人 林晓（半身照，a.jpg）",[]),
            ("主讲人 程南（架构师），不要展示职务",[]),
            ("主讲人 夏风（头像.jpg）",[])]:
            self.assertEqual(from_prompt(prompt)["required_text"],want)

    def test_short_venue_after_time(self):
        self.assertIn("滨江剧场",from_prompt("戏剧分享，5月6日 18:30，滨江剧场。")["required_text"])
        for tail in ("请提前进入剧场","无需到会场","原定东区礼堂","名额有限"):
            self.assertNotIn(tail,from_prompt("5月6日 18:30，"+tail+"。")["required_text"])

    def test_source_lifecycle(self):
        original = from_prompt("12月21日 00:00-02:00 维护，降幅-0.05%，费用20万元")
        changed = from_prompt("改成12月21日 01:00-03:00，其他不变", original)
        self.assertEqual(original["required_text"], ["12月21日", "00:00-02:00", "-0.05%", "20万元"])
        self.assertNotIn("00:00-02:00", changed["required_text"])
        self.assertIn("01:00-03:00", changed["required_text"])
        with self.assertRaisesRegex(ValueError, "FACT_CONFLICT"):
            from_prompt("改为13:30", from_prompt("10:00 和11:00"))
        self.assertFalse(from_prompt("长文12月2日"*300)["required_text"])
        jobs = from_prompt(host.cases()[9]["turns"][0])["required_text"]
        self.assertEqual(len(jobs), 7)
        self.assertIn("自动化测试开发工程师", jobs)
        self.assertFalse(from_prompt("仅供参考的讲师照片 a.jpg", attachments=["a.jpg"])["required_assets"])
        with self.assertRaises(ValueError):
            validate({"required_groups": [{"id": "s1", "keep": []}]})
        with self.assertRaises(ValueError):
            bind_assets({"required_assets": ["../other.png"]}, Path.cwd())

    def test_product_list_before_display_instruction(self):
        files = ["bag.jpg", "book.jpg", "style.jpg"]
        prompt = ("材料包内含手册（book.jpg）、手袋（bag.jpg）。请同时展示两张实拍。"
                  "参考图 style.jpg 仅供参考。")
        self.assertEqual(from_prompt(prompt, attachments=files)["required_assets"], files[:2])
        self.assertEqual(from_prompt("材料包仅供参考 bag.jpg", attachments=files)["required_assets"], [])

    def test_raw_brief_attachment_roles(self):
        brief = self.out.with_suffix(".txt")
        brief.write_text("讲师照片 fixtures/photo.jpg。照片 look.jpg 仅供参考。", encoding="utf-8")
        self.assertEqual(read_facts(brief)["required_assets"], ["fixtures/photo.jpg"])

    def test_conflicting_edit_asks_once(self):
        session = host.Session(self.out, host.options(["--case","C03","--auto-confirm"]), host.cases()[2])
        session.freeze("议程：14:00 开场；14:30 讨论")
        with self.assertRaisesRegex(host.Stop, "NEEDS_USER"):
            session.run_round(Replay([]), "改为15:30")
        self.assertTrue(session.current["fact_conflict"])
        self.assertEqual(session.renders, 0)

    def test_source_is_independent(self):
        session = host.Session(self.out, host.options(["--case","C03","--auto-confirm"]), host.cases()[2])
        session.freeze("12月21日 00:00-02:00")
        session.freeze("时间改为01:00-03:00")
        session.freeze("改回第一版")
        self.assertEqual(session.facts["required_text"], ["12月21日", "00:00-02:00"])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "画布 (1)"


class VisibleChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        browser = playwright.chromium.launch(executable_path=find_local_browser(), args=DEFAULT_CHROME_ARGS)
        cls.addClassCleanup(browser.close)
        cls.page = browser.new_page(viewport={"width": 1080, "height": 1440})
        cls.page.route("https://**/*", lambda r: r.abort())
        cls.page.route("http://**/*", lambda r: r.abort())

    def check(self, body, facts, root=host.EVAL):
        self.page.set_content(poster(body))
        return check_facts(self.page, validate(facts), bind_assets(facts, root))

    def test_source_roles_and_unsourced_requirements(self):
        facts = from_prompt("社招，急招视觉设计师、文案专员 2 个岗位，请投递简历。")
        roles = "<div>急招</div><div>视觉设计师</div><div>文案专员</div>"
        self.assertEqual(self.check(roles, facts)[0]["matched"], 3)
        self.assertTrue(self.check(roles.replace("急招",""),facts)[1])
        self.assertEqual(self.check(roles.replace("文案专员",""),facts)[1][0]["type"],"FACT_MISSING")
        for rule, code in (("邮件标题请注明职位","UNSOURCED_MAIL_RULE"),("岗位职责","UNSOURCED_JOB_RULE"),
                           ("创意团队招聘","UNSOURCED_TEAM")):
            body = roles+"<p>"+rule+"</p>"
            self.assertIn(code,[e["type"] for e in self.check(body,facts)[1]])
            self.assertFalse(self.check(body,from_prompt("补充"+rule,facts))[1])

    def test_heading_can_span_visible_lines_only(self):
        facts = {"required_text":["行业交流会"]}
        self.assertFalse(self.check('<h1>行业<small style="display:block">交流会</small></h1>',facts)[1])
        for body in ('<h1>行业</h1><h2>交流会</h2>', '<h1>行业<small hidden>交流会</small></h1>',
                     '<h1>行业<small style="display:block">年度交流会</small></h1>'):
            self.assertTrue(self.check(body,facts)[1])
        self.assertTrue(self.check('<h1>1<span style="display:block">2%</span></h1>',
                                   {"required_text":["12%"]})[1])

    def test_multiple_sessions_do_not_imply_an_exclusive_choice(self):
        facts = from_prompt("场次：6月1日 09:00 甲馆、6月2日 09:00 乙馆。")
        body = "<p>6月1日 09:00 甲馆</p><p>6月2日 09:00 乙馆</p>"
        self.assertFalse(self.check(body,facts)[1])
        for claim in ("任选其一","每人限报1场"):
            page = body + "<p>"+claim+"</p>"
            self.assertIn("UNSOURCED_SESSION_CHOICE", [e["type"] for e in self.check(page,facts)[1]])
            self.assertFalse(self.check(page,from_prompt(claim,facts))[1])

    def test_capacity_needs_source(self):
        facts = from_prompt("扫码报名参加讲座。")
        markup = "<p>扫码报名 · <b>名额</b>有限</p>"
        self.assertEqual(self.check(markup,facts)[1][0]["type"],"UNSOURCED_CAPACITY")
        self.assertFalse(self.check("<p>扫码报名</p>",facts)[1])
        self.assertFalse(self.check(markup,from_prompt("补充名额有限",facts))[1])

    def test_material_list_does_not_authorize_pickup(self):
        facts = from_prompt("材料包包括铅笔和画册，扫码报名。")
        for body in ("材料包领取", "扫码领取材料包"):
            page = f"<p>{body}</p>"
            self.assertIn("UNSOURCED_PRIZE_RULE", [i["type"] for i in self.check(page,facts)[1]])
            self.assertFalse(self.check(page,from_prompt("补充扫码领取材料包",facts))[1])
        self.assertFalse(self.check("<p>材料包包括铅笔和画册</p>",facts)[1])

    def test_prize_photo_does_not_imply_collection_rules(self):
        facts = from_prompt("12月9日活动，奖品为相册。")
        body = "<p>12月9日 现场领奖</p>"
        self.assertEqual(self.check(body,facts)[1][0]["type"],"UNSOURCED_PRIZE_RULE")
        self.assertFalse(self.check(body,from_prompt("可现场领奖",facts))[1])

    def test_photos_overlap_advisory(self):
        from render_and_inspect import DOM_INSPECTOR_JS
        src = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'/%3E"
        for offset, expected in ((75,True),(180,False)):
            body = "".join(f'<img style="position:absolute;left:{x}px;top:100px" src="{src}">' for x in (0,offset))
            self.page.set_content(poster(body))
            warnings=self.page.evaluate(DOM_INSPECTOR_JS)["designWarnings"]
            self.assertEqual(any(w["type"]=="PHOTO_OVERLAP" for w in warnings),expected)

    def test_repeated_legend_is_advisory(self):
        from render_and_inspect import DOM_INSPECTOR_JS
        from procedural_graphics import render_chart_svg
        labels = ("返修率", "通过率", "覆盖率")
        chart = render_chart_svg("kpi",[dict(label=name,value=50) for name in labels])
        for count in (1,3):
            self.page.set_content(poster("".join(f"<span>{name}</span>" for name in labels[:count])+chart))
            report = self.page.evaluate(DOM_INSPECTOR_JS)
            self.assertTrue(report["pass"])
            self.assertEqual("REPEATED_CHART_LABELS" in [w["type"] for w in report["designWarnings"]],count==3)

    def test_chart_heading_dedup_uses_visible_copy(self):
        from render_and_inspect import DOM_INSPECTOR_JS
        from procedural_graphics import render_chart_svg
        svg = render_chart_svg("bar",[dict(label="申请",value=10)],title="报名进度")
        for body,expected in [("<h2>报名进度</h2>",True),("<h2>申请</h2>",False),
                              ("<h2 style='display:none'>报名进度</h2>",False)]:
            self.page.set_content(poster(body+svg))
            report = self.page.evaluate(DOM_INSPECTOR_JS)
            self.assertEqual("DUPLICATE_CHART_TITLE" in [w["type"] for w in report["designWarnings"]],expected)
            self.assertEqual("embed" in host.design_review(report),expected)
        for gap, expected in [(300,False),(700,True)]:
            hint = host.design_review(dict(largestGap=gap,canvasHeight=1920,
                                      designWarnings=[{"type":"INTERNAL_WHITESPACE"}]))
            self.assertEqual(bool(hint), expected)

    def test_orphan_warning_is_nonblocking(self):
        from render_and_inspect import DOM_INSPECTOR_JS
        self.page.set_content(poster('<p style="width:4.2em">会议报告厅</p>'))
        report = self.page.evaluate(DOM_INSPECTOR_JS)
        self.assertTrue(report["pass"])
        self.assertIn("BODY_ORPHAN_WRAP",[w["type"] for w in report["designWarnings"]])

    def test_link_qr_must_be_visible_and_match(self):
        from make_qrcode import generate_qr_svg
        url = "https://example.com/registration"
        facts = from_prompt("报名链接 "+url+" 请放二维码")
        wrapper = '<div data-qr style="width:186px;height:186px"></div>'
        code = host.embed_qr(wrapper,generate_qr_svg(url))
        self.assertEqual(self.check(code,facts)[0]["status"],"passed")
        for bad in (wrapper,host.embed_qr(wrapper,generate_qr_svg(url+"2")),
                    code.replace("186px","12px"),code.replace("width:186","display:none;width:186")):
            self.assertIn("QR_MISSING_OR_MISMATCH",[i["type"] for i in self.check(bad,facts)[1]])
        with self.assertRaises(host.ToolInput):
            host.embed_qr("<div></div>",generate_qr_svg(url))
        self.assertNotIn("required_qr",from_prompt("取消二维码",facts))
        self.assertNotIn("required_qr",from_prompt(url+" 不需要二维码"))
        self.assertEqual(host.source_urls(f"[{url}]({url})"),[url])

    def test_c03_swaps_omissions_unapproved_details(self):
        facts = from_prompt(host.cases()[2]["turns"][0])
        self.assertEqual(len(facts["required_groups"]), 4)
        with self.assertRaisesRegex(ValueError, "FACT_CONFLICT"):
            from_prompt("修改为15:00", facts)
        edited = from_prompt("把14:30改为15:00", facts)
        self.assertFalse(self.check(agenda().replace("14:30", "15:00"), edited)[1])
        self.assertEqual(self.check(agenda(), facts)[0]["status"], "passed")
        for bad in (swapped(agenda()), agenda().replace("16:30", ""),
                    agenda().replace("开场致辞", "开场致辞 智造方向展望"),
                    agenda().replace("开场致辞", '<span style="opacity:0">开场致辞</span>')):
            self.assertIn("FACT_GROUP_MISMATCH", [e["type"] for e in self.check(bad,facts)[1]])
        self.assertEqual(self.check(agenda(), {})[0]["status"], "uncovered")

    def test_unsourced_weekday_attribution_and_kpi(self):
        from procedural_graphics import render_chart_svg
        facts = from_prompt("活动时间 6月1日")
        self.assertFalse(self.check("<p>6月1日</p>",facts)[1])
        self.assertEqual(self.check("<p>6月1日 周五</p>",facts)[1][0]["type"],"UNSOURCED_WEEKDAY")
        self.assertFalse(self.check("<p>6月1日 周五</p>",from_prompt("6月1日 周五"))[1])
        facts = from_prompt("使用进度环。录入率 0%、通过率 89.90%。")
        self.assertEqual(facts["progress_values"], {"录入率":"0%", "通过率":"89.90%"})
        rows = [dict(label="录入率",value=0), dict(label="通过率",value="89.90")]
        svg = render_chart_svg("kpi", rows)
        self.assertFalse(self.check(svg, facts)[1])
        self.assertIn("UNSOURCED_ATTRIBUTION", [i["type"] for i in
                      self.check(svg+"<p>数据以各部门上报口径为准</p>",facts)[1]])
        title = "<p>OVERVIEW</p>"
        self.assertIn("UNSOURCED_ENGLISH_KICKER",[i["type"] for i in self.check(title+svg, facts)[1]])
        self.assertFalse(self.check(title+svg,from_prompt("新增英文短标 OVERVIEW",facts))[1])
        for wrong in [render_chart_svg("bar",rows), svg.replace(">录入率<",">通过率<")]:
            self.assertIn("PROGRESS_MISMATCH",[i["type"] for i in self.check(wrong,facts)[1]])

    def test_declared_chart_must_be_visible(self):
        facts = {"required_charts": {"chart_1": 1}}
        body = ('<div data-chart="chart_1"><svg width="300" height="100">'
                '<g data-item-id="m1"><text x="20" y="40">例 87%</text></g></svg></div>')
        self.assertFalse(self.check(body, facts)[1])
        for bad in ("<p>87%</p>", "<!--"+body+"-->", body+body,
                    body.replace("<svg ", '<svg style="display:none" '),
                    body.replace("<text ", '<text opacity="0" ')):
            self.assertEqual(self.check(bad, facts)[1][0]["type"], "CHART_NOT_VISIBLE")
        tiny = body.replace('<svg width="300"', '<svg viewBox="0 0 900 300" width="300"')
        self.assertEqual(self.check(tiny,facts)[1][0]["type"], "CHART_TEXT_TOO_SMALL")
        with self.assertRaises(ValueError):
            validate({"required_charts": {"chart_1": 0}})

    def test_card_number_does_not_merge_with_date(self):
        facts = from_prompt("场次：6月3日 18:00-19:30 甲馆；6月4日 18:00-19:30 乙馆。")
        body = "".join(f'<article data-fact-group="s{i}"><div>0{i}</div><div>6月{i+2}日</div>'
                       f'<div>18:00-19:30</div><div>{site}</div></article>'
                       for i,site in enumerate(("甲馆","乙馆"),1))
        self.assertFalse(self.check(body, facts)[1])
        for bad in (body.replace("甲馆", "乙馆"), body.replace("6月3日", "16月3日"),
                    body.replace("6月3日", "1<span>6月3日</span>")):
            self.assertTrue(self.check(bad, facts)[1])
        signed = {"required_groups": [{"id":"s1","keep":["5%"]}]}
        self.assertTrue(self.check('<p data-fact-group="s1">-<span>5%</span></p>', signed)[1])

    def test_exact_agenda_ordinal_is_not_extra_copy(self):
        facts = from_prompt("议程：09:00 介绍；10:00 交流。")
        body = ('<div style="display:flex" data-fact-group="s1"><span>01</span><span>09:00 介绍</span></div>'
                '<div style="display:flex" data-fact-group="s2"><span>02</span><span>10:00 交流</span></div>')
        self.assertFalse(self.check(body, facts)[1])
        for bad in (body.replace("02", "03"), body.replace("交流", "交流与颁奖"),
                    body.replace("09:00", "19:00"), body.replace("01</span><span>", "01")):
            self.assertTrue(self.check(bad, facts)[1])

    def test_event_header_cannot_supply_or_replace_row_times(self):
        facts = from_prompt("时间 6月5日 09:00-11:00，议程：09:00 介绍；10:00 交流。")
        body = ('<div data-fact-shared="s1 s2"><span>时间</span><span>6月5日 09:00-11:00</span></div>'
                '<div data-fact-group="s1">09:00 介绍</div><div data-fact-group="s2">10:00 交流</div>')
        self.assertFalse(self.check(body, facts)[1])
        facts["required_text"].extend(["09:00", "10:00"])
        self.assertFalse(self.check(body, facts)[1])
        for bad in (body.replace("09:00 介绍","介绍"),body.replace("09:00 介绍","10:00 介绍").replace("10:00 交流","09:00 交流"),
                    body.replace("11:00","11:00 赠礼")):
            self.assertTrue(self.check(bad, facts)[1])

    def test_only_quoted_words(self):
        facts=from_prompt("做海报，只写「山川」「展览」「5月6日」，纸张质感。")
        body="<h1>山川</h1><p>5月6日 · 展览</p>"
        self.assertFalse(self.check(body, facts)[1])
        self.assertTrue(self.check(body+"<span>展</span>", facts)[1])
        self.assertNotIn("only_text",from_prompt("主标题只写「山川」，其他信息照旧。"))

    def test_list_is_not_a_chart(self):
        from procedural_graphics import render_chart_svg
        facts = from_prompt("玩法：拼图、跳绳。")
        self.assertFalse(self.check("<p>拼图 · 跳绳</p>", facts)[1])
        chart = render_chart_svg("donut", [dict(label=k,value=1) for k in ("拼图","跳绳")], mode="count",unit="人")
        _, issues = self.check(chart, facts)
        self.assertIn("UNSOURCED_CHART_DATA", {i["type"] for i in issues})
        self.assertNotIn("text_only_labels", from_prompt("补充人数，拼图1人、跳绳1人",facts))
        self.assertNotIn("text_only_labels", from_prompt("玩法：拼图、跳绳。人数分别为2人、3人。"))

    def test_shared_and_distinct(self):
        case = host.cases()[8]
        facts = from_prompt(case["turns"][0], attachments=["fixtures/"+f for f in case["fixtures"]])
        self.assertEqual(len(facts.pop("required_assets")), 4)
        self.assertEqual(len(facts.pop("asset_labels")), 4)
        html = ('<h1>冬日活力 · 趣味文体派对</h1><p>深圳园区工会 园区全体在职员工 无需提前预约</p><p data-fact-shared="s1 s2">１８：００—１９：３０</p>'
                '<p data-fact-group="s1">12月8日 <b>一号食堂篮球场</b></p>'
                '<p data-fact-group="s2">12月9日 二期高管公寓球场</p><p>0元</p><p>投壶、丢沙包、趣味套圈</p>')
        self.assertFalse(self.check(html, facts)[1])
        for bad in (html.replace("s1 s2", "s1"), html.replace("8日","x").replace("9日","8日").replace("x","9日")):
            self.assertTrue(self.check(bad, facts)[1])
        repeated = {"required_groups": [{"id": k, "keep":["09:00","会议"]} for k in ("a","b")]}
        self.assertEqual(self.check('<div data-allow-dup="true"><p>09:00 会议</p></div>', repeated)[0]["matched"], 1)
        self.assertEqual(self.check('<p>09:00 会议</p>'*2, repeated)[0]["matched"], 2)

    def test_numbers_hidden_and_clipped(self):
        facts = {"required_text":["5%", "10万元", "12月8日", "14:00-17:00"]}
        valid = '<p>５％ 10 万元 12月8日 14:00 至 17:00</p>'
        self.assertFalse(self.check(valid, facts)[1])
        for old, new in (("５％","-5%"),("５％","0.5%"),("５％","15%"),("10 万元","10元"),
                         ("12月8日","112月8日"), ("17:00","16:00")):
            self.assertTrue(self.check(valid.replace(old,new), facts)[1], new)
        for style in ["opacity:0", "visibility:hidden", "color:transparent",
                      "height:0;overflow:hidden","position:absolute;left:-3000px"]:
            self.assertTrue(self.check(f'<div style="{style}">{valid}</div>', facts)[1],style)

    def test_inline_sign_units_and_replaced_time(self):
        facts = {"required_text": ["5%", "8万元"]}
        self.assertFalse(self.check("<p>5<span>%</span></p><p>8<span>万元</span></p>", facts)[1])
        self.assertTrue(self.check("<p>-<span>5%</span></p><p>8万元</p>", facts)[1])
        changed = from_prompt("改为 01:00-03:00", from_prompt("00:00-02:00"))
        self.assertFalse(self.check("<p>01:00-03:00</p>",changed)[1])
        self.assertEqual(self.check("<p>00:00-02:00 和 01:00-03:00</p>",changed)[1][0]["type"],
                         "FACT_SUPERSEDED")

    def test_local_asset_special_path(self):
        with tempfile.TemporaryDirectory(prefix="会话 (1)") as directory:
            root = Path(directory)
            name = "奖品 (1).jpg"
            shutil.copyfile(host.EVAL/"fixtures/prize_tumbler.jpg", root/name)
            draft = root/"draft.html"
            draft.write_text(poster(f'<img src="{name}" width="180">'), encoding="utf-8")
            self.page.goto(draft.as_uri())
            facts = {"required_assets": [name]}
            self.assertFalse(check_facts(self.page, facts, bind_assets(facts, root))[1])
            self.page.goto("about:blank")

    def test_image_identity_and_visibility(self):
        name="fixtures/lecturer_square_office.jpg"
        facts={"required_assets":[name]}
        src=host.encoded((host.EVAL/name).read_bytes(),"image/jpeg")
        img=f'<img src="{src}" style="width:200px;height:200px">'
        self.assertFalse(self.check(img,facts)[1])
        wrong=host.encoded((host.EVAL/"fixtures/prize_tumbler.jpg").read_bytes(),"image/jpeg")
        for body in [f'<!-- {name} -->', img.replace(src,wrong), img.replace("200px","1px"),
                     f'<div style="display:none">{img}</div>', f'<div style="opacity:0">{img}</div>',
                     img + '<div style="position:absolute;inset:0;background:white"></div>']:
            self.assertEqual(self.check(body,facts)[1][0]["type"], "REQUIRED_ASSET_NOT_VISIBLE")


class EndToEnd(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="画布 (1)")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root/"session"

    def test_host_reject_repair_and_grade(self):
        case = host.cases()[2]
        s = host.Session(self.work, host.options(["--case","C03","--auto-confirm"]), case)
        replay = Replay([
            [canvas("list-recipes"), canvas("mood-palette","--list")],
            [call("confirm_design",recommendation="01")],
            [call("write_draft",old="",html=poster(swapped(agenda()))),call("render_and_inspect")],
            [call("deliver",note="rejected")],
            [call("write_draft",old="",html=poster(agenda())),call("render_and_inspect")],
            [call("read_image",name="poster_final.png")],[call("deliver",note="ok")],
        ])
        self.assertEqual(s.execute(replay), "DELIVERED", s.stats)
        self.assertFalse((self.work/"candidate_1.png").exists())
        self.assertEqual(s.stats["rounds"][0]["revision"], 2)
        self.assertEqual(s.stats["rounds"][0]["facts"]["status"],"passed")
        self.assertNotIn("开场致辞",(self.work/"telemetry.json").read_text(encoding="utf-8"))
        self.assertEqual((self.work/"facts_v1.json").read_bytes(),(self.work/"facts_v2.json").read_bytes())
        report=grade_single_case(case,self.work,self.root/"verified")
        self.assertTrue(report["hard_pass"],report)
        (self.work/"poster.html").write_text(poster(swapped(agenda())),encoding="utf-8")
        (self.work/"facts_v2.json").write_text("{}",encoding="utf-8")
        self.assertFalse(grade_single_case(case,self.work,self.root/"verified")["hard_pass"])

    def test_real_cutout_and_comment(self):
        case=host.cases()[6]
        s=host.Session(self.work,host.options(["--case","C07","--auto-confirm"]),case)
        name="fixtures/"+case["fixtures"][0]
        (self.work/"fixtures").mkdir()
        shutil.copyfile(host.EVAL/name,self.work/name)
        s.canvas("portrait-cutout",host.dump([name,"portrait.png"]))
        s.freeze(case["turns"][0])
        s.current={}
        s.renders=0
        s.confirmed=True
        body='<h1>企业级 AI 智能体实战训练营</h1><p>工程技术培训中心 张明远 首席架构师 12月20日 14:00-17:00</p>'
        s.draft=poster(body+'<img src="portrait.png" style="width:300px;object-fit:contain">')
        result=s.inspect()
        self.assertTrue(result["pass"], result)
        # HTML alone must no longer pass a delivery gate.
        shutil.copyfile(s.candidate[0],self.work/"poster.html")
        self.assertFalse(grade_single_case(case,self.work,self.root/"verified")["hard_pass"])
        s.looks=0
        s.opts.no_vision=True
        s.image("poster_final.png")
        self.assertTrue(s.invoke("deliver",{"note":"ok"})["registered"])
        report=grade_single_case(case,self.work,self.root/"verified")
        self.assertTrue(report["hard_pass"],report)
        (self.work/"poster.html").write_text(poster(body+f"<!-- {name} -->"),encoding="utf-8")
        self.assertFalse(grade_single_case(case,self.work,self.root/"verified")["hard_pass"])

    def test_failed_cli_preserves_previous_delivery(self):
        self.work.mkdir()
        host.save(self.work/"facts.json",{"required_groups":[{"id":"a","keep":["时间","18:30"]}]})
        def run(body):
            (self.work/"draft.html").write_text(poster(body),encoding="utf-8")
            return json.loads(host.run_cli(self.work,"render_and_inspect.py",
                ["draft.html","poster_final.png","--jpg","--scale","1","--facts","facts.json"],30))
        self.assertTrue(run("<p>时间 18:30</p>")["pass"])
        files=[self.work/"poster_final.png",self.work/"poster_final_share.jpg"]
        saved=[p.read_bytes() for p in files]
        self.assertFalse(run("<p>时间 18:00</p>")["pass"])
        self.assertEqual(saved,[p.read_bytes() for p in files])


if __name__ == "__main__":
    unittest.main(verbosity=2)
