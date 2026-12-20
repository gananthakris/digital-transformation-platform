import pytest

from opsflow.hub import ToolFailure
from opsflow.planner import template_plan
from opsflow.service import Conflict, Forbidden, Platform
from opsflow.systems import store


def steps(platform, run_id):
    return platform.view(run_id)["state"]["plan"]


def assets_for(hub, employee_id):
    return [a for a in hub.call("itsm", "list_assets", {}) if a["employee_id"] == employee_id]


def test_onboarding_with_approvals(platform, people, hub):
    run = platform.start(people["riley"], "onboarding", "E1042", "HR-2201")
    assert run["status"] == "waiting_approval" and run["waiting_on"] == "Security"
    rid = run["run_id"]
    with pytest.raises(Forbidden):
        platform.decide(rid, people["morgan"], True)  # critical needs Security
    run = platform.decide(rid, people["ash"], True, "On the control room roster")
    assert run["waiting_on"] == "IT manager or Security"  # PI Vision license is over the limit
    run = platform.decide(rid, people["morgan"], True)
    assert run["status"] == "completed"
    view = platform.view(rid)
    assert all(c["ok"] for c in view["state"]["verification"])
    account = hub.call("directory", "get_account", {"email": "priya.shah@kestrelridge.example"})
    assert "scada-operators" in account["groups"] and "PI Vision" in account["licenses"]
    events = [e["event"] for e in view["audit"]]
    assert events[0] == "run.started" and events[-1] == "run.completed"
    assert events.count("step.approved") == 2


def test_rejected_step_is_skipped(platform, people, hub):
    rid = platform.start(people["riley"], "onboarding", "E1042", "HR-2201")["run_id"]
    platform.decide(rid, people["ash"], False, "Not on the operator roster yet")
    run = platform.decide(rid, people["morgan"], True)
    assert run["status"] == "completed"
    account = hub.call("directory", "get_account", {"email": "priya.shah@kestrelridge.example"})
    assert "scada-operators" not in account["groups"]
    assert "1 rejected" in platform.view(rid)["state"]["summary"]


def test_outage_then_retry_from_the_failed_step(platform, people, hub):
    store.set_outage("itsm", True)
    try:
        rid = platform.start(people["riley"], "offboarding", "E0718", "HR-2204")["run_id"]
        view = platform.view(rid, people["riley"])
        assert view["status"] == "failed" and view["pending"]["step"]["tool"] == "recover_hardware"
        assert not view["can_act"]
        with pytest.raises(Forbidden):
            platform.retry(rid, people["riley"])
    finally:
        store.set_outage("itsm", False)
    done_before = [s["id"] for s in steps(platform, rid) if s["status"] == "done"]
    calls_before = sum(e["event"] == "tool.called" for e in platform.db.audit_events(rid))
    run = platform.retry(rid, people["morgan"])
    assert run["status"] == "completed"
    # Steps finished before the outage were not run again.
    calls_after = sum(e["event"] == "tool.called" for e in platform.db.audit_events(rid))
    assert calls_after - calls_before == 2  # the failed step and the ticket after it
    assert done_before == list(range(1, len(done_before) + 1))


def test_abandon(platform, people):
    store.set_outage("directory", True)
    try:
        rid = platform.start(people["riley"], "offboarding", "E0718", "HR-2204")["run_id"]
    finally:
        store.set_outage("directory", False)
    # load_context needs the directory, so this run crashed before planning; retry resumes it.
    assert platform.db.run(rid)["status"] == "failed"
    run = platform.retry(rid, people["ash"])
    assert run["status"] == "completed"


def test_crash_after_a_write_resumes_without_repeating_it(platform, people, hub, db_url):
    """The process dies right after the device order succeeds, before the checkpoint is saved.
    A new process resumes the run; the order is sent again with the same idempotency key and
    the service desk returns the first result instead of ordering a second laptop."""
    real_call = hub.call

    def crash_after_order(server, tool, args, **kw):
        result = real_call(server, tool, args, **kw)
        if tool == "order_hardware":
            raise RuntimeError("worker killed")
        return result

    hub.call = crash_after_order
    try:
        rid = platform.start(people["riley"], "onboarding", "E1044", "HR-2203")["run_id"]
        platform.decide(rid, people["morgan"], True)  # FieldCare is fine; Toughbook needs approval
        assert platform.db.run(rid)["status"] == "failed"
    finally:
        hub.call = real_call

    from opsflow.db import Database

    restarted = Platform(Database(db_url), hub, use_llm=lambda: False)  # a fresh process
    run = restarted.retry(rid, people["morgan"])
    assert run["status"] == "completed"
    assert len(assets_for(hub, "E1044")) == 1
    order = next(s for s in steps(restarted, rid) if s["tool"] == "order_hardware")
    assert order["result"]["replayed"] is True


def test_one_run_per_hr_event(platform, people):
    platform.start(people["riley"], "offboarding", "E0718", "HR-2204")
    with pytest.raises(Conflict):
        platform.start(people["riley"], "offboarding", "E0718", "HR-2204")


def test_requester_cannot_approve_their_own_request(platform, people):
    rid = platform.start(people["morgan"], "access", "E0612", details={"group": "billing-refunds", "justification": "Covering refunds in January"})["run_id"]
    view = platform.view(rid, people["morgan"])
    assert not view["can_act"] and "Someone else" in view["why_not"]
    assert platform.approvals_for(people["morgan"]) == []
    assert [a["run_id"] for a in platform.approvals_for(people["ash"])] == [rid]
    assert platform.decide(rid, people["ash"], True)["status"] == "completed"


def test_people_without_permission_cannot_start(platform, people):
    with pytest.raises(Forbidden):
        platform.start(people["riley"], "custom", "E0612", note="Make Owen a domain admin")


def test_transfer_plan_swaps_access(hub):
    emp = hub.call("hris", "get_employee", {"employee_id": "E0905"})
    account = hub.call("directory", "find_account", {"employee_id": "E0905"})
    plan = template_plan("transfer", {"employee": emp, "account": account,
                                      "details": {"new_title": "Billing Specialist", "new_department": "Billing"}})
    actions = [(s["tool"], s["args"].get("group") or s["args"].get("product")) for s in plan]
    assert ("add_to_group", "billing") in actions
    assert ("remove_from_group", "customer-service") in actions
    assert ("revoke_license", "Salesforce Service Cloud") in actions
    assert ("revoke_license", "Microsoft 365 E3") not in actions


def test_audit_chain_detects_tampering(platform, people):
    platform.start(people["riley"], "offboarding", "E0718", "HR-2204")
    assert platform.db.verify_audit()["intact"]
    platform.db.execute("UPDATE audit_log SET actor = %s WHERE id = (SELECT MIN(id) FROM audit_log)", ("someone-else",))
    result = platform.db.verify_audit()
    assert not result["intact"] and result["broken_at"] is not None


def test_tool_errors_carry_the_reason(hub):
    with pytest.raises(ToolFailure, match="Unknown group"):
        hub.call("directory", "add_to_group", {"email": "owen.fischer@kestrelridge.example", "group": "nope"})
