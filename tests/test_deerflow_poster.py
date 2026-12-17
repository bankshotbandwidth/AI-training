"""Optional offline lead-graph exercise. No model keys or network needed."""
import logging
from pathlib import Path
import tempfile
import unittest

import run_deerflow as driver
import run_deepseek_1017 as base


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
