"""The workflow graph.

    load_context -> plan -> execute (one step per checkpoint) -> verify -> summarize
                              |  ^
                approval <----+  +---- failure
              (interrupt)           (interrupt)

Every node boundary is checkpointed, so a run survives a crash or redeploy and resumes at
the step it was on. Human decisions (approve, reject, retry, abandon) are LangGraph
interrupts. Tool writes carry an idempotency key, so replaying a step never repeats it.
"""

from __future__ import annotations

from typing import Any, Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .db import Database
from .hub import McpHub, ToolFailure
from .planner import PlanError, agent_plan, template_plan
from .policy import assess


class RunState(TypedDict, total=False):
    run_id: str
    kind: str
    event_id: str | None
    subject: str
    requested_by: str
    note: str
    details: dict
    context: dict
    plan: list[dict]
    cursor: int
    planner: str
    planner_notes: str
    status: str  # running | waiting_approval | failed | completed | cancelled | planning_failed
    verification: list[dict]
    summary: str


def build_graph(hub: McpHub, db: Database, use_llm: Callable[[], bool]) -> StateGraph:
    def audit(state: RunState, event: str, actor: str = "platform", **detail: Any) -> None:
        db.audit(actor, event, state["run_id"], **detail)

    def load_context(state: RunState) -> RunState:
        employee = hub.call("hris", "get_employee", {"employee_id": state["subject"]})
        found = hub.call("directory", "find_account", {"employee_id": state["subject"]})
        account = found if found.get("exists") else None
        audit(state, "context.loaded", employee=employee["name"], has_account=bool(account))
        return {"context": {"employee": employee, "account": account, "details": state.get("details", {})}}

    def plan(state: RunState) -> RunState:
        kind, ctx, note = state["kind"], state["context"], state.get("note", "")
        steps, planner, notes = None, "template", ""
        if use_llm() and (kind == "custom" or note):
            try:
                steps, notes = agent_plan(kind, ctx, note, hub.catalog())
                planner = "agent"
            except Exception as e:  # planner problems must never stop the business process
                audit(state, "planner.fallback", error=str(e)[:300])
        if steps is None:
            try:
                steps = template_plan(kind, ctx)
            except PlanError as e:
                audit(state, "plan.failed", error=str(e))
                return {"status": "planning_failed", "planner_notes": str(e), "plan": [], "cursor": 0}
        for i, s in enumerate(steps):
            a = assess(s, kind)
            s.update(id=i + 1, risk=a.risk, rule=a.rule, approver=a.approver,
                     status="blocked" if a.risk == "blocked" else "pending")
        audit(state, "plan.created", planner=planner,
              steps=[f"{s['tool']} {s['args']} [{s['risk']}]" for s in steps])
        for s in steps:
            if s["status"] == "blocked":
                audit(state, "step.blocked", step=s["id"], tool=s["tool"], rule=s["rule"])
        return {"plan": steps, "cursor": 0, "planner": planner, "planner_notes": notes, "status": "running"}

    def execute(state: RunState) -> RunState:
        steps = [dict(s) for s in state["plan"]]
        i = state["cursor"]
        s = steps[i]
        if s["status"] in ("blocked", "rejected", "done"):
            return {"plan": steps, "cursor": i + 1}
        if s["risk"] != "low" and not s.get("approved_by"):
            s["status"] = "awaiting_approval"
            audit(state, "approval.requested", step=s["id"], tool=s["tool"], risk=s["risk"], approver=s["approver"])
            return {"plan": steps, "status": "waiting_approval"}
        args = dict(s["args"])
        if "request_id" in hub.tools[s["server"]][s["tool"]]["input_schema"].get("properties", {}):
            args["request_id"] = f"{state['run_id']}:{s['id']}"
        audit(state, "tool.called", step=s["id"], tool=f"{s['server']}.{s['tool']}", args=s["args"])
        try:
            result = hub.call(s["server"], s["tool"], args)
        except ToolFailure as e:
            s.update(status="failed", error=str(e), attempts=s.get("attempts", 0) + 1)
            audit(state, "tool.failed", step=s["id"], tool=s["tool"], error=str(e))
            return {"plan": steps, "status": "failed"}
        s.update(status="done", result=result, error=None)
        audit(state, "tool.succeeded", step=s["id"], tool=s["tool"], result=result)
        return {"plan": steps, "cursor": i + 1, "status": "running"}

    def approval(state: RunState) -> RunState:
        steps = [dict(s) for s in state["plan"]]
        s = steps[state["cursor"]]
        decision = interrupt({"type": "approval", "step": s})  # the API checks who may answer
        if decision["approve"]:
            s.update(status="pending", approved_by=decision["by"], decision_note=decision.get("note", ""))
            audit(state, "step.approved", actor=decision["by"], step=s["id"], tool=s["tool"], note=decision.get("note", ""))
            return {"plan": steps, "status": "running"}
        s.update(status="rejected", rejected_by=decision["by"], decision_note=decision.get("note", ""))
        audit(state, "step.rejected", actor=decision["by"], step=s["id"], tool=s["tool"], note=decision.get("note", ""))
        return {"plan": steps, "cursor": state["cursor"] + 1, "status": "running"}

    def failure(state: RunState) -> RunState:
        steps = [dict(s) for s in state["plan"]]
        s = steps[state["cursor"]]
        decision = interrupt({"type": "failure", "step": s})
        if decision["action"] == "retry":
            s["status"] = "pending"
            audit(state, "step.retry", actor=decision["by"], step=s["id"], tool=s["tool"])
            return {"plan": steps, "status": "running"}
        audit(state, "run.abandoned", actor=decision["by"], step=s["id"], note=decision.get("note", ""))
        return {"status": "cancelled", "summary": f"Abandoned at step {s['id']} ({s['tool']}) by {decision['by']}."}

    def verify(state: RunState) -> RunState:
        """Read the systems back and check they now match what the run did."""
        emp = state["context"]["employee"]
        checks = []
        found = hub.call("directory", "find_account", {"employee_id": emp["id"]})
        done = [s for s in state["plan"] if s["status"] == "done"]
        for s in done:
            a = s["args"]
            if s["tool"] == "create_account":
                checks.append({"check": f"Account {a['email']} exists", "ok": found.get("exists", False)})
            elif s["tool"] == "add_to_group":
                checks.append({"check": f"In {a['group']}", "ok": a["group"] in found.get("groups", [])})
            elif s["tool"] == "remove_from_group":
                checks.append({"check": f"Not in {a['group']}", "ok": a["group"] not in found.get("groups", [])})
            elif s["tool"] == "assign_license":
                checks.append({"check": f"Has {a['product']}", "ok": a["product"] in found.get("licenses", [])})
            elif s["tool"] == "revoke_license":
                checks.append({"check": f"No {a['product']}", "ok": a["product"] not in found.get("licenses", [])})
            elif s["tool"] == "disable_account":
                checks.append({"check": "Account disabled", "ok": found.get("status") == "disabled"})
            elif s["tool"] == "revoke_sessions":
                checks.append({"check": "No active sessions", "ok": found.get("sessions") == 0})
        audit(state, "run.verified", passed=sum(c["ok"] for c in checks), total=len(checks))
        return {"verification": checks}

    def summarize(state: RunState) -> RunState:
        steps = state["plan"]
        n = {k: sum(s["status"] == k for s in steps) for k in ("done", "rejected", "blocked")}
        failed_checks = [c["check"] for c in state.get("verification", []) if not c["ok"]]
        name = state["context"]["employee"]["name"]
        parts = [f"{n['done']} of {len(steps)} actions completed for {name}."]
        if n["rejected"]:
            parts.append(f"{n['rejected']} rejected by an approver.")
        if n["blocked"]:
            parts.append(f"{n['blocked']} blocked by policy.")
        parts.append("All checks passed." if not failed_checks else "Failed checks: " + ", ".join(failed_checks) + ".")
        audit(state, "run.completed", summary=" ".join(parts))
        return {"status": "completed", "summary": " ".join(parts)}

    def route(state: RunState) -> str:
        status = state.get("status")
        if status in ("planning_failed", "cancelled"):
            return END
        if status == "failed":
            return "failure"
        if status == "waiting_approval":
            return "approval"
        if state["cursor"] >= len(state["plan"]):
            return "verify"
        return "execute"

    g = StateGraph(RunState)
    for name, fn in [("load_context", load_context), ("plan", plan), ("execute", execute), ("approval", approval),
                     ("failure", failure), ("verify", verify), ("summarize", summarize)]:
        g.add_node(name, fn)
    g.add_edge(START, "load_context")
    g.add_edge("load_context", "plan")
    targets = ["execute", "approval", "failure", "verify", END]
    for node in ("plan", "execute", "approval", "failure"):
        g.add_conditional_edges(node, route, targets)
    g.add_edge("verify", "summarize")
    g.add_edge("summarize", END)
    return g
