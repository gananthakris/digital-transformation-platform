"""Who may do what, and which actions need a human to approve them first.

The planner (model or template) proposes steps; this module decides. It is plain code
so it can be reviewed and tested, and the model cannot talk its way past it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

CATALOG = json.loads((Path(__file__).parent / "data" / "catalog.json").read_text())

PERSONAS = {
    "riley": {"id": "riley", "name": "Riley Chen", "title": "HR coordinator", "role": "hr"},
    "morgan": {"id": "morgan", "name": "Morgan Diaz", "title": "IT manager", "role": "it_manager"},
    "ash": {"id": "ash", "name": "Ash Patel", "title": "Security lead", "role": "security"},
}

START = {
    "onboarding": {"hr", "it_manager"},
    "offboarding": {"hr", "it_manager", "security"},
    "transfer": {"hr", "it_manager"},
    "access": {"hr", "it_manager", "security"},
    "custom": {"it_manager", "security"},
}
APPROVE = {"high": {"it_manager", "security"}, "critical": {"security"}}
RETRY = {"it_manager", "security"}
DEMO_ADMIN = {"it_manager", "security"}

READ_ONLY = {"get_employee", "list_employees", "list_events", "get_account", "find_account", "list_accounts", "list_tickets", "list_assets"}
APPROVER_LABEL = {"high": "IT manager or Security", "critical": "Security"}


@dataclass
class Assessment:
    risk: str  # low | high | critical | blocked
    rule: str

    @property
    def approver(self) -> str | None:
        return APPROVER_LABEL.get(self.risk)


def assess(step: dict, kind: str) -> Assessment:
    tool, args = step["tool"], step.get("args", {})
    t = CATALOG["thresholds"]
    if tool in READ_ONLY:
        return Assessment("low", "Read-only")
    if tool == "add_to_group":
        g = CATALOG["groups"].get(args.get("group"))
        if not g:
            return Assessment("blocked", f"Group {args.get('group')} is not in the access catalog")
        return Assessment(g["sensitivity"], f"Group sensitivity is {g['sensitivity']}")
    if tool == "assign_license":
        cost = CATALOG["licenses"].get(args.get("product"))
        if cost is None:
            return Assessment("blocked", f"{args.get('product')} is not an approved product")
        if cost > t["license_annual_usd"]:
            return Assessment("high", f"${cost:,} a year is over the ${t['license_annual_usd']:,} license limit")
        return Assessment("low", f"${cost:,} a year, within limit")
    if tool == "order_hardware":
        cost = CATALOG["hardware"].get(args.get("model"))
        if cost is None:
            return Assessment("blocked", f"{args.get('model')} is not in the hardware catalog")
        if cost > t["hardware_usd"]:
            return Assessment("high", f"${cost:,} is over the ${t['hardware_usd']:,} hardware limit")
        return Assessment("low", f"${cost:,}, within limit")
    if tool in ("disable_account", "revoke_sessions"):
        if kind == "offboarding":
            return Assessment("low", "Termination confirmed by HRIS")
        return Assessment("high", "Disabling access without an HRIS termination")
    if tool == "create_account":
        if kind == "onboarding":
            return Assessment("low", "New hire confirmed by HRIS")
        return Assessment("high", "Account creation without an HRIS new hire")
    if tool in ("remove_from_group", "revoke_license", "recover_hardware", "create_ticket"):
        return Assessment("low", "Removes access or records work")
    return Assessment("blocked", f"{tool} is not on the allowed action list")


def can_start(persona: dict, kind: str) -> bool:
    return persona["role"] in START.get(kind, set())


def can_approve(persona: dict, risk: str, requested_by: str) -> tuple[bool, str]:
    if persona["id"] == requested_by:
        return False, "You started this run. Someone else has to approve it."
    if persona["role"] not in APPROVE.get(risk, set()):
        return False, f"{risk.capitalize()}-risk steps need {APPROVER_LABEL[risk]}."
    return True, ""


def can_retry(persona: dict) -> bool:
    return persona["role"] in RETRY
