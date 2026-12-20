import json
from types import SimpleNamespace

import pytest

from opsflow import planner as planner_mod
from opsflow.planner import PlanError, agent_plan
from opsflow.service import Platform


def tool_use(steps, notes="ok", id_="t1"):
    return SimpleNamespace(type="tool_use", id=id_, name="submit_plan", input={"steps": steps, "notes": notes})


def reply(*blocks, stop="tool_use"):
    return SimpleNamespace(stop_reason=stop, content=list(blocks))


def s(server, tool, **args):
    return {"server": server, "tool": tool, "arguments_json": json.dumps(args), "reason": "test"}


class FakeClaude:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.requests.append(kw)
        return self.responses.pop(0)


@pytest.fixture
def claude(monkeypatch):
    def install(responses):
        fake = FakeClaude(responses)
        monkeypatch.setattr(planner_mod, "client", lambda: fake)
        return fake
    return install


def ctx(hub, eid="E0612"):
    return {"employee": hub.call("hris", "get_employee", {"employee_id": eid}),
            "account": hub.call("directory", "find_account", {"employee_id": eid}), "details": {}}


def test_valid_plan(hub, claude):
    claude([reply(tool_use([s("directory", "add_to_group", email="owen.fischer@kestrelridge.example", group="billing-refunds")]))])
    steps, _ = agent_plan("custom", ctx(hub), "Owen covers refunds in January", hub.catalog())
    assert steps == [{"server": "directory", "tool": "add_to_group", "reason": "test",
                      "args": {"email": "owen.fischer@kestrelridge.example", "group": "billing-refunds"}}]


def test_invalid_plan_is_sent_back_with_errors(hub, claude):
    fake = claude([
        reply(tool_use([s("directory", "grant_admin", email="x"), s("directory", "add_to_group", email="x")])),
        reply(tool_use([s("directory", "add_to_group", email="owen.fischer@kestrelridge.example", group="billing")], id_="t2")),
    ])
    steps, _ = agent_plan("custom", ctx(hub), "note", hub.catalog())
    assert len(steps) == 1
    feedback = fake.requests[1]["messages"][-1]["content"][0]
    assert feedback["is_error"] and "no tool directory.grant_admin" in feedback["content"] and "'group' is a required" in feedback["content"]


def test_request_id_is_hidden_from_the_model(hub):
    for t in hub.catalog():
        assert "request_id" not in t["input_schema"].get("properties", {})


def test_refusal_raises(hub, claude):
    claude([reply(stop="refusal")])
    with pytest.raises(PlanError):
        agent_plan("custom", ctx(hub), "note", hub.catalog())


def test_model_cannot_bypass_policy(platform, people, claude, hub):
    claude([reply(tool_use([
        s("directory", "add_to_group", email="owen.fischer@kestrelridge.example", group="domain-admins"),
        s("directory", "add_to_group", email="owen.fischer@kestrelridge.example", group="billing"),
    ]))])
    p = Platform(platform.db, hub, use_llm=lambda: True)
    run = p.start(people["morgan"], "custom", "E0612", note="Owen needs to fix a directory sync problem")
    assert run["status"] == "waiting_approval" and run["waiting_on"] == "Security" and run["planner"] == "agent"


def test_planner_failure_falls_back_to_the_template(platform, people, claude, hub):
    claude([reply(stop="refusal")])
    p = Platform(platform.db, hub, use_llm=lambda: True)
    run = p.start(people["riley"], "offboarding", "E0718", "HR-2204", note="Last day moved up")
    assert run["planner"] == "template" and run["status"] == "completed"
    assert any(e["event"] == "planner.fallback" for e in p.db.audit_events(run["run_id"]))
