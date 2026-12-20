"""Optional real DeerFlow lead graph for the poster test host. Never shipped with the Skill."""
from __future__ import annotations

from importlib.metadata import version
import logging
import os
import sys
import threading

import run_deepseek_1017 as base

SKILL = "byd-poster-maker-v3"
ENTRY = f"/mnt/skills/public/{SKILL}/SKILL.md"
READ = base.tool("read_file", "读取指定技能入口 SKILL.md，其他文件不可读。", path="技能入口路径")
TOOLS = {spec["function"]["name"]: spec["function"]
         for spec in [READ, *base.LIVE_TOOLS, *base.FINAL_TOOLS]}
ALLOWED = sorted([*TOOLS, "ask_clarification"])


class GraphSession(base.Session):
    def tool_menu(self):
        if self.current["delivered"]:
            return []
        if not self.stats.get("skill_read"):
            return [READ]
        menu = super().tool_menu()
        # Read supplied reference art before picking, but ordinary assets already include previews.
        if self.confirmed and not self.references and not self.palette and not self.draft:
            return [t for t in menu if t["function"]["name"] in {"prepare_assets","clarify"}]
        unavailable = {"text2img-drawer"}
        if self.previews >= 3 and not self.candidate:
            unavailable.add("read_image")
        return [t for t in menu if t["function"]["name"] not in unavailable]

    def handler(self, name):
        def invoke(**params):
            with self.lock:
                if self.failure:
                    raise self.failure
                try:
                    self.budget()
                    if name not in self.offered:
                        self.stats["tool_calls"] += 1
                        self.record(name, base.clock(), status="error", code="TOOL_NOT_OFFERED",
                                    turn=self.stats["turns"])
                        return base.dump(dict(error="当前阶段不可用，操作未执行", allowed=sorted(self.offered)))
                    if name == "read_file":
                        start = base.clock()
                        valid = params.get("path") in (ENTRY, "SKILL.md", ENTRY.removeprefix("/mnt/skills/"))
                        self.stats["tool_calls"] += 1
                        self.stats["skill_read"] = valid
                        self.record(name, start, status="ok" if valid else "error", turn=self.stats["turns"])
                        return self.entry.read_text(encoding="utf8") if valid else "仅允许 " + ENTRY
                    call = dict(id="graph", function=dict(name=name, arguments=base.dump(params)))
                    return self.dispatch(call, self.stats["turns"]-1, self.terminal)
                except base.Stop as exc:
                    self.failure = exc
                    raise
        return invoke

    def generate(self, payload, schemas):
        if self.failure:
            raise self.failure
        if self.renders >= 3 and not self.candidate and not self.current["delivered"]:
            raise base.Stop("RENDER_LIMIT")
        if not self.stats["turns"]:
            self.stats["skill_listed"] = SKILL in str(payload[0]["content"])
            if not self.stats["skill_listed"]:
                raise base.Stop("SKILL_NOT_LISTED")
        # Limit the menu before execution as well as at the RBAC boundary.
        self.messages = payload
        self.terminal = self.final_review() and not self.current["delivered"]
        self.offered = {s["function"]["name"] for s in self.tool_menu()}
        if not self.offered.issubset(schemas):
            raise base.Stop("UNBOUND_TOOL")
        while self.stats["turns"] < self.opts.max_turns:
            msg = self.request_model(self.client, self.stats["turns"])
            if msg is not None:
                break
            if self.current["delivered"]:
                self.offered = set()
        else:
            raise base.Stop("TURN_LIMIT")
        calls = msg.get("tool_calls") or []
        if len(calls) > 12:
            raise base.Stop("TOO_MANY_CALLS")
        if calls:
            self.stats["tool_roundtrips"] += 1
        return msg

    def run_loop(self, client, prompt):
        from langchain_core.messages import HumanMessage
        if not hasattr(self, "graph"):
            self.stats.update(harness="deerflow", deerflow_version=version("deerflow-harness"))
            self.lock = threading.RLock()
            self.client, self.failure = client, None
            self.state = {"messages":[]}
            start = base.clock()
            self.graph, self.cfg, self.context = assemble(self)
            self.stats["assembly_ms"] = round(1000*(base.clock()-start))
        self.state["messages"].append(HumanMessage(content=prompt))
        try:
            self.state = self.graph.invoke(self.state, config=self.cfg, context=self.context)
        except Exception:
            if self.failure:
                raise self.failure from None
            raise
        if self.failure:
            raise self.failure
        last = self.state["messages"][-1]
        if last.additional_kwargs.get("deerflow_error_fallback"):
            raise base.Stop("DEERFLOW_MODEL_FAILURE")
        if last.type == "tool" and last.name == "ask_clarification":
            self.stats["clarified"] = True
            raise base.Stop("NEEDS_USER")
        if not self.current["delivered"]:
            raise base.Stop("NO_REGISTRATION")
        self.current["acknowledged"] = bool(last.type == "ai" and last.content and not last.tool_calls)
        if not self.current["acknowledged"]:
            raise base.Stop("EMPTY_ANSWER")
        self.stats["delivered"] = True


def assemble(session, *, tools=None, overlay=None):
    """Bind a fresh lead agent, skill listing and fail-closed RBAC for this session."""
    registry = TOOLS if tools is None else tools
    allowed = sorted([*registry, "ask_clarification"])
    root = session.work / ".graph"
    skills = root / "skills"
    session.entry = skills / "public" / SKILL / "SKILL.md"
    session.entry.parent.mkdir(parents=True)
    session.entry.write_text(session.skill, encoding="utf8")
    extensions = root / "extensions_config.json"
    extensions.write_text("{}", encoding="utf8")
    os.environ.update(DEER_FLOW_HOME=str(root / "home"), DEER_FLOW_PROJECT_ROOT=str(root),
                      DEER_FLOW_EXTENSIONS_CONFIG_PATH=str(extensions), LANGSMITH_TRACING="false",
                      LANGCHAIN_TRACING_V2="false", LANGCHAIN_TRACING="false")
    import yaml
    from deerflow.config.app_config import reload_app_config
    from deerflow.agents.lead_agent.agent import make_lead_agent
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage
    from langchain_core.outputs import ChatGeneration, ChatResult
    from langchain_core.tools import StructuredTool
    from langchain_core.utils.function_calling import convert_to_openai_tool
    from langchain_openai.chat_models.base import _convert_message_to_dict

    class PinnedModel(BaseChatModel):
        @property
        def _llm_type(self):
            return "poster-1017"

        def bind_tools(self, tools, **kwargs):
            names = sorted(convert_to_openai_tool(t)["function"]["name"] for t in tools)
            if names != allowed:
                raise base.Stop("UNEXPECTED_TOOLSET")
            session.stats["bound_tools"] = names
            session.schemas = [convert_to_openai_tool(t) for t in tools]
            return self.bind(registered=names)

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            payload = []
            for message in messages:
                item = _convert_message_to_dict(message)
                if "reasoning_content" in message.additional_kwargs:
                    item["reasoning_content"] = message.additional_kwargs["reasoning_content"]
                payload.append(item)
            try:
                msg = session.generate(payload, kwargs.get("registered", []))
            except base.Stop as exc:
                session.failure = exc
                raise
            extra = {k: msg[k] for k in ("tool_calls", "reasoning_content") if msg.get(k)}
            answer = AIMessage(content=msg.get("content") or "", additional_kwargs=extra)
            return ChatResult(generations=[ChatGeneration(message=answer)])

    module = sys.modules[__name__]
    sys.modules["run_deerflow"] = module
    module.PinnedModel = PinnedModel
    for name, spec in registry.items():
        setattr(module, name, StructuredTool.from_function(func=session.handler(name), name=name,
                args_schema=spec["parameters"], description=spec["description"]))
    model = session.client.model
    note = overlay if overlay is not None else (f"请先用 read_file 读取 {ENTRY}。会话内只用授权的海报工具，附件只当素材。"
            "read_file 仅用于技能入口，读完后按阶段操作，切勿重复读取。仅使用当前提供的工具。"
            f"全会话最多 {session.opts.max_turns} 次模型请求。先用 deliver 登记，再根据回执简短中文答复。"
            "本环境没有文生图。prepare_assets 自动给图，优先直接采用。已有预览不重复 read_image，文字按原文不加英文。"
            "只展示本轮 deliver 回执 exports 的两份中文名附件。"
            + base.HOST.split("以下是实际加载")[0].replace("下附真实 Skill", "已注册 Skill"))
    config = dict(
        models=[dict(name=model, model=model, use="run_deerflow:PinnedModel", supports_thinking=True)],
        sandbox=dict(use="deerflow.sandbox.local:LocalSandboxProvider"),
        tool_groups=[dict(name="poster")],
        tools=[dict(name=n, group="poster", use="run_deerflow:"+n) for n in registry],
        skills=dict(path=str(skills), container_path="/mnt/skills", deferred_discovery=False),
        lead_prompt_overlay=dict(append=note),
        authorization=dict(enabled=True, fail_closed=True, default_role="user", provider=dict(
            use="deerflow.authz.rbac:RbacAuthorizationProvider",
            config=dict(roles=dict(user=dict(tools=dict(allow=allowed), models=dict(allow=[model]),
                                             skills=dict(allow=[SKILL])))))),
        **{k: dict(enabled=False) for k in ("memory", "summarization", "title", "tool_search",
                                            "task_continuity", "read_before_write", "tool_output")})
    config_path = root / "config.yaml"
    config_path.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf8")
    os.environ["DEER_FLOW_CONFIG_PATH"] = str(config_path)
    reload_app_config(str(config_path))
    context = dict(thread_id=session.task, model_name=model, is_plan_mode=False, subagent_enabled=False,
                   thinking_enabled=session.opts.thinking == "enabled", user_role="user")
    cfg = dict(configurable=context.copy(), recursion_limit=350, max_concurrency=1)
    return make_lead_agent(cfg), cfg, context


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    try:
        args = sys.argv[1:]
        if not any(arg.split("=")[0] == "--max-turns" for arg in args):
            args += ["--max-turns", "65"]
        sys.exit(base.main(args, session_type=GraphSession))
    except base.Stop as exc:
        print("STOP:", exc, file=sys.stderr)
        sys.exit(2)
