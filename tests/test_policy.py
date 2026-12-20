from opsflow.policy import PERSONAS, assess, can_approve, can_start


def a(tool, kind="onboarding", **args):
    return assess({"tool": tool, "args": args}, kind)


def test_group_sensitivity_sets_risk():
    assert a("add_to_group", group="all-staff").risk == "low"
    assert a("add_to_group", group="finance-approvers").risk == "high"
    assert a("add_to_group", group="domain-admins").risk == "critical"
    assert a("add_to_group", group="made-up").risk == "blocked"


def test_cost_limits():
    assert a("assign_license", product="Power BI Pro").risk == "low"
    assert a("assign_license", product="PI Vision").risk == "high"
    assert a("order_hardware", model="Dell Latitude 7450").risk == "low"
    assert a("order_hardware", model="Panasonic Toughbook 40").risk == "high"
    assert a("order_hardware", model="Gaming PC").risk == "blocked"


def test_disabling_needs_an_hris_termination():
    assert a("disable_account", kind="offboarding").risk == "low"
    assert a("disable_account", kind="custom").risk == "high"
    assert a("create_account", kind="access").risk == "high"


def test_unknown_actions_are_blocked():
    assert a("delete_mailbox").risk == "blocked"


def test_approval_rules():
    riley, morgan, ash = (PERSONAS[k] for k in ("riley", "morgan", "ash"))
    assert not can_approve(riley, "high", "morgan")[0]
    assert can_approve(morgan, "high", "riley")[0]
    assert not can_approve(morgan, "critical", "riley")[0]
    assert can_approve(ash, "critical", "riley")[0]
    ok, why = can_approve(morgan, "high", "morgan")
    assert not ok and "Someone else" in why
    assert can_start(riley, "onboarding") and not can_start(riley, "custom")
