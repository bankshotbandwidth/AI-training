"""Optional offline lead-graph exercise. No model keys or network needed."""
import logging
import json
from pathlib import Path
import tempfile
import unittest

import run_deerflow as driver
import run_deepseek_1017 as base
from test_v4_layout import CASES


class LayoutProbe:
    """Scripted field extraction only. The graph, assets, inspection and publish are real."""
    model = base.ALIYUN_MODEL

    def __init__(self, n):
        recipe, aspect, subject, fields = CASES[n-1]
        data = dict(fields)
        assets = dict(recipe=recipe, aspect=aspect, mood="09" if n==12 else "02",
                      scenario="01_external_recruitment" if recipe=="07" else "03_event_agenda")
        if subject:
            assets.update(subject=subject)
        if "qr" in data:
            assets.update(qr=data.pop("qr"))
        self.actions = [("read_file",dict(path=driver.ENTRY)), ("prepare_picker",{}),
                        ("confirm_design",dict(recommendation=recipe)), ("prepare_assets",assets)]
        if n==10:
            self.actions.extend([("chart",dict(type=kind,unit=unit,
                items=[dict(label=k,value=v) for k,v in items])) for kind,unit,items in [
                    ("bar","条",[("甲组","36"),("乙组","29"),("丙组","18")]),
                    ("kpi","%",[("处理率","83.5"),("满意率","95.0")])]])
        self.actions.extend([("submit_layout",data),("deliver",dict(note="离线回放"))])

    def chat(self, messages, tools, timeout):
        if not self.actions:
            return dict(role="assistant",content="回放结束"), {}
        name,params = self.actions.pop(0)
        offered = {t["function"]["name"] for t in tools}
        assert name in offered, (name,offered,str(messages[-1]["content"])[:380])
        if name=="submit_layout":
            assert not {"submit_draft","revise_draft"} & offered
        return dict(role="assistant",content="",tool_calls=[dict(type="function",
            id=f"step{len(self.actions)}",function=dict(name=name,arguments=base.dump(params)))]), {}


def replay(folder,n):
    source = base.ROOT/"tests/eval_v2/visual_pairs.json"
    _,prompt,*files = json.loads(source.read_text(encoding="utf-8"))[n-1]
    case = dict(case_id=f"V{n:02}",split="dev",turns=[prompt],fixtures=files)
    session = driver.GraphSession(folder,base.options(["--case","C01","--auto-confirm"]),case)
    status = session.execute(LayoutProbe(n))
    assert status=="DELIVERED",status
    assert session.stats["source"]=="offline_replay"
    assert session.stats["route"]==("fixed" if n in (1,2,8) else "modules")
    receipt = json.loads((folder/"delivery.json").read_text())
    assert len(receipt["exports"])==2
    for f in receipt["exports"]:
        assert CASES[n-1][3]["title"] in f["path"]
        assert base.file_digest(folder/f["path"])==f["sha256"]
    return session.stats


class Probe:
    model = base.ALIYUN_MODEL

    def __init__(self):
        self.calls = []

    def chat(self, messages, tools, timeout):
        self.calls.append([t["function"]["name"] for t in tools])
        if len(self.calls) == 1:
            assert driver.SKILL in str(messages[0]["content"])
            assert "license: Proprietary" not in str(messages[0]["content"])
            name, params = "read_file", {"path":driver.ENTRY}
        elif len(self.calls) == 2:
            assert any("license: Proprietary" in str(m.get("content")) for m in messages)
            name, params = "prepare_assets", {}
        else:
            assert any("当前阶段不可用" in str(m.get("content")) for m in messages)
            raise base.Stop("PROBE_COMPLETE")
        return dict(role="assistant", content="", tool_calls=[
            dict(type="function", id=f"call{len(self.calls)}",
                 function=dict(name=name, arguments=base.dump(params)))]), {}


class NativeHost(unittest.TestCase):
    def test_business_fields_to_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            for n in (2,3,4,6,8,10,12):
                with self.subTest(n=n):
                    replay(Path(tmp)/f"V{n:02}",n)

    def test_graph_discovery_and_rejected_tool(self):
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                client = Probe()
                session = driver.GraphSession(Path(tmp)/"demo",base.options(
                    ["--case","C01","--max-turns","65","--auto-confirm"]),base.cases()[0])
                self.assertEqual(session.execute(client),"PROBE_COMPLETE")
                self.assertEqual(client.calls[0],["read_file"])
                self.assertTrue(session.stats["skill_read"])
                self.assertEqual(session.stats["bound_tools"],driver.ALLOWED)
                self.assertEqual(session.stats["source"],"offline_replay")
                self.assertFalse(session.confirmed)
                self.assertFalse(session.draft)
                self.assertFalse((session.work/"fonts.css").exists())


if __name__=="__main__":
    logging.disable(logging.CRITICAL)
    unittest.main()
