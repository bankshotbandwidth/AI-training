"""Offline cross-scene contract tests. No LLM calls or previously rendered images."""
import json
import shutil
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import poster_layout as layout
from canvas_facts import from_prompt
from canvas_tools import CURATED_DIR, hero_candidates
from render_and_inspect import promote, file_digest, export_names

CASES = [
    ("07","9:16","纸飞机",dict(title="春季实习招聘",items=["交互设计师","产品助理"],details=["杭州","投递 join@example.org"])),
    ("07","9:16","园区建筑",dict(title="研发中心社会招聘",tag="深圳 · 急招3个岗位",items=["测试工程师","算法工程师","产品工程师"],details=["投递 talent@example.org"])),
    ("02","3:4","",dict(title="如何读懂一本书",tag="读书分享会",person="何平",role="编辑",details=["4月13日 14:00","二楼报告厅"])),
    ("02","3:4","",dict(title="把想法变成原型",tag="讲座",person="李文",role="设计总监",items=["访谈","草图","验证"],details=["6月12日 15:00","创意工坊"],qr="https://example.org/work",qr_label="报名")),
    ("03","3:4","",dict(title="纸上春天",tag="手作体验",details=["4月9日 13:00","工坊"])),
    ("03","9:16","",dict(title="春日篮球赛",tag="职工协会",details=["4月12日 14:00","东区球场","面向全体员工　免费参加"])),
    ("08","3:4","图书馆",dict(title="图书室闭馆通知",items=["4月15日 09:00 暂停借阅","4月18日 10:00 恢复开放"],details=["咨询分机 7120"])),
    ("05","9:16","报告厅",dict(title="协作设计论坛",details=["5月20日","东区报告厅"])),
    ("04","3:4","",dict(title="月度目标达成")),
    ("04","3:4","",dict(title="体验反馈")),
    ("01","3:4","折纸",dict(title="风的形状",tag="纸艺展",details=["6月16日","东区展厅"])),
    ("06","16:9","骑行",dict(title="一起出发",tag="骑行日",details=["5月9日 08:30","西门广场"])),
]


def setup(folder, n):
    folder.mkdir()
    data = json.loads((ROOT/"tests/eval_v2/visual_pairs.json").read_text(encoding="utf-8"))
    _,prompt,*files = data[n-1]
    recipe,aspect,subject,fields = CASES[n-1]
    for file in files:
        (folder/"fixtures").mkdir(exist_ok=True)
        shutil.copyfile(ROOT/"tests/eval_v2/fixtures"/file,folder/"fixtures"/file)
    brief = dict(fields,recipe=recipe,aspect=aspect,mood=["02","05","11","02","06","08","02","02","02","02","11","09"][n-1])
    if subject:
        hero = hero_candidates("03_event_agenda",aspect,subject=subject)[0]
        brief["hero"] = hero["id"]+Path(hero["file"]).suffix
        shutil.copyfile(CURATED_DIR/hero["file"],folder/brief["hero"])
    facts = from_prompt(prompt,attachments=["fixtures/"+file for file in files])
    for name,obj in (("facts",facts),("brief",brief)):
        (folder/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False),encoding="utf-8")
    return brief,facts


class PlanTest(unittest.TestCase):
    def test_matrix(self):
        with tempfile.TemporaryDirectory() as d:
            for i in range(1,13):
                with self.subTest(i=i):
                    folder = Path(d)/str(i)
                    b,_ = setup(folder,i)
                    r = layout.run(folder,1,0)
                    self.assertTrue(r["pass"],(r.get("reason"),r.get("issues",[])[:3]))
                    self.assertEqual(r["layout"]["route"],"fixed" if i in (1,2,8) else "modules")
                    record = folder/r["record"]
                    self.assertFalse((folder/"delivery.json").exists())
                    receipt = promote(record)
                    self.assertEqual(receipt,promote(record))
                    self.assertEqual(len(receipt["exports"]),2)
                    for e in receipt["exports"]:
                        self.assertIn(b["title"],e["path"])
                        self.assertEqual(file_digest(folder/e["path"]),receipt["sha256"][e["source"]])
                    self.assertEqual(json.loads(record.read_text())["layout"],r["layout"])
                    with self.assertRaisesRegex(layout.LayoutError,"STALE_REVISION"):
                        layout.run(folder,2,0)
                    (folder/receipt["exports"][1]["path"]).write_bytes(b"changed")
                    with self.assertRaisesRegex(ValueError,"RECEIPT_MISMATCH"):
                        promote(record)

    def test_long_titles_and_wide_screens(self):
        with tempfile.TemporaryDirectory() as d:
            for i,aspect in enumerate(("1:1","2.35:1","3:4")):
                with self.subTest(aspect=aspect):
                    folder = Path(d)/str(i)
                    b,facts = setup(folder,3)
                    title = "跨部门协作与复杂项目管理实践分享会"
                    facts["required_text"].remove(b["title"])
                    facts["required_text"].append(title)
                    b.update(title=title,aspect=aspect)
                    (folder/"brief.json").write_text(json.dumps(b))
                    (folder/"facts.json").write_text(json.dumps(facts))
                    r = layout.run(folder,1,0)
                    self.assertTrue(r["pass"],r.get("issues",[])[:3])
                    self.assertEqual(r["layout"]["photo_mode"],"original")
                    self.assertIn(title,r["exportTitle"])

    def test_block_unsafe_or_lossy(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for invalid in ({"title":" "},{"title":"图","items":["项"]*13},{"title":"图","html":"xx"},
                            {"title":"图","hero":"../../a.png"},{"title":"图","role":"编辑"},
                            {"title":"图","qr_label":"报名"},{"title":"超长标题"*24}):
                with self.assertRaises(layout.LayoutError):
                    layout.compose(root,invalid,{},recipe="01",aspect="3:4")
            with self.assertRaisesRegex(layout.LayoutError,"LOCKED"):
                layout.compose(root,dict(title="图"),{},recipe="05",aspect="3:4",lock=True)
            for aspect in layout.ASPECT_PRESETS:
                markup,_=layout.compose(root,dict(title="<b>安全</b>"),{},recipe="01",aspect=aspect)
                self.assertIn("&lt;b&gt;",markup)
                self.assertNotIn("<b>",markup)
            a=export_names("../夏季/招募:"+"中"*100,"id",1)
            self.assertNotEqual(a,export_names("../夏季/招募:"+"中"*100,"id",2))
            for item in a.values():
                self.assertLess(len(item.encode()),200)
                self.assertNotIn("/",item)


if __name__=="__main__":
    unittest.main()
