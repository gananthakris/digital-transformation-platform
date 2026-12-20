"""Turn a request into concrete tool calls.

Two planners share one output format:
- template: the access catalog's birthright rules, deterministic, no AI.
- agent: Claude reads the request (including free text) and the MCP tool list, and proposes
  steps. Every step is validated against the tool's schema; policy decides what needs approval.
"""

from __future__ import annotations

import json

import jsonschema

from .llm import FALLBACK_BETA, MODEL, client
from .policy import CATALOG


class PlanError(Exception):
    pass


def step(server: str, tool: str, why: str, **args) -> dict:
    return {"server": server, "tool": tool, "args": args, "reason": why}


def role_access(title: str) -> dict:
    return CATALOG["roles"].get(title, {"groups": [], "licenses": ["Microsoft 365 E3"], "hardware": "Dell Latitude 7450"})


def template_plan(kind: str, ctx: dict) -> list[dict]:
    emp, account, details = ctx["employee"], ctx.get("account") or {}, ctx.get("details", {})
    email, first = emp["email"], emp["name"].split()[0]
    if kind == "onboarding":
        access = role_access(emp["title"])
        steps = [step("directory", "create_account", "New hire in HRIS", employee_id=emp["id"], email=email,
                      display_name=emp["name"], department=emp["department"])]
        for g in CATALOG["baseline"]["groups"] + access["groups"]:
            steps.append(step("directory", "add_to_group", f"{'Everyone' if g in CATALOG['baseline']['groups'] else emp['title']} access", email=email, group=g))
        for p in access["licenses"]:
            steps.append(step("directory", "assign_license", f"Standard for {emp['title']}", email=email, product=p))
        steps.append(step("itsm", "order_hardware", f"Standard device for {emp['title']}", employee_id=emp["id"],
                          model=access["hardware"], ship_to=emp["location"]))
        steps.append(step("itsm", "create_ticket", "Physical setup is done by people", summary=f"Day-one setup for {emp['name']}",
                          details=f"Badge, desk and safety induction at {emp['location']} before {emp.get('start_date')}. Manager: {emp['manager']}.",
                          requested_for=email))
        return steps
    if kind == "offboarding":
        steps = [
            step("directory", "revoke_sessions", "Sign out everywhere first", email=email),
            step("directory", "disable_account", "Block sign-in", email=email, reason=details.get("reason", "Leaving")),
        ]
        for g in account.get("groups", []):
            steps.append(step("directory", "remove_from_group", "Remove all group access", email=email, group=g))
        for p in account.get("licenses", []):
            steps.append(step("directory", "revoke_license", "Free the license", email=email, product=p))
        steps.append(step("itsm", "recover_hardware", "Recover company devices", employee_id=emp["id"]))
        steps.append(step("itsm", "create_ticket", "Exit tasks done by people", summary=f"Exit checklist for {emp['name']}",
                          details=f"Collect badge and keys. Transfer {first}'s files to {emp['manager']}. Last day {emp.get('end_date')}.",
                          requested_for=email))
        return steps
    if kind == "transfer":
        old, new = role_access(emp["title"]), role_access(details["new_title"])
        steps = []
        for g in new["groups"]:
            if g not in account.get("groups", []):
                steps.append(step("directory", "add_to_group", f"Needed as {details['new_title']}", email=email, group=g))
        for p in new["licenses"]:
            if p not in account.get("licenses", []):
                steps.append(step("directory", "assign_license", f"Needed as {details['new_title']}", email=email, product=p))
        for g in old["groups"]:
            if g not in new["groups"] and g in account.get("groups", []):
                steps.append(step("directory", "remove_from_group", f"Not needed as {details['new_title']}", email=email, group=g))
        for p in old["licenses"]:
            if p not in new["licenses"] and p in account.get("licenses", []):
                steps.append(step("directory", "revoke_license", f"Not needed as {details['new_title']}", email=email, product=p))
        steps.append(step("itsm", "create_ticket", "Move and training", summary=f"Transfer: {emp['name']} to {details['new_department']}",
                          details=f"New role {details['new_title']}. Arrange desk move and system training.", requested_for=email))
        return steps
    if kind == "access":
        return [step("directory", "add_to_group", details.get("justification") or "Access request", email=email, group=details["group"])]
    raise PlanError(f"No template for {kind} requests. Free-text requests need the AI planner.")


SYSTEM = """You are the planning step of Kestrel Ridge Energy's IT automation platform.
Turn the request into the smallest correct list of tool calls. Rules:
- Use only the tools listed. Arguments must match each tool's schema exactly.
- Follow the access catalog: role-based access for the employee's title, plus anything the request or note asks for.
- Do not add access nobody asked for. Removing access a person no longer needs is fine when the request implies it.
- Policy and human approvers review every step after you, so plan what is needed even if it is sensitive, and say why in each step's reason.
- If the request cannot be done with these tools, submit an empty plan and explain in notes.
Call submit_plan once."""

SUBMIT = {
    "name": "submit_plan",
    "description": "Submit the plan. Each step is one tool call.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["steps", "notes"],
        "properties": {
            "notes": {"type": "string", "description": "One or two sentences for the human reviewer."},
            "steps": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["server", "tool", "arguments_json", "reason"],
                    "properties": {
                        "server": {"type": "string"},
                        "tool": {"type": "string"},
                        "arguments_json": {"type": "string", "description": "The tool arguments as a JSON object string."},
                        "reason": {"type": "string"},
                    },
                },
            },
        },
    },
}


def validate(raw_steps: list[dict], tools: list[dict]) -> tuple[list[dict], list[str]]:
    by_name = {(t["server"], t["tool"]): t for t in tools}
    steps, errors = [], []
    for i, s in enumerate(raw_steps, 1):
        spec = by_name.get((s["server"], s["tool"]))
        if not spec:
            errors.append(f"Step {i}: there is no tool {s['server']}.{s['tool']}")
            continue
        try:
            args = json.loads(s["arguments_json"])
            jsonschema.validate(args, {**spec["input_schema"], "additionalProperties": False})
        except (json.JSONDecodeError, jsonschema.ValidationError) as e:
            errors.append(f"Step {i} ({s['tool']}): {getattr(e, 'message', str(e))}")
            continue
        steps.append({"server": s["server"], "tool": s["tool"], "args": args, "reason": s["reason"]})
    return steps, errors


def agent_plan(kind: str, ctx: dict, note: str, tools: list[dict], max_attempts: int = 2) -> tuple[list[dict], str]:
    """Ask Claude for a plan. Invalid plans go back once with the errors so it can fix them."""
    request = {
        "kind": kind,
        "employee": ctx["employee"],
        "current_account": ctx.get("account"),
        "event_details": ctx.get("details"),
        "requester_note": note or None,
    }
    catalog = {k: CATALOG[k] for k in ("groups", "licenses", "hardware", "baseline", "roles")}
    messages = [{
        "role": "user",
        "content": f"<access_catalog>{json.dumps(catalog)}</access_catalog>\n"
                   f"<tools>{json.dumps(tools)}</tools>\n<request>{json.dumps(request)}</request>",
    }]
    for _ in range(max_attempts):
        resp = client().beta.messages.create(
            model=MODEL, max_tokens=8000, betas=[FALLBACK_BETA], fallbacks="default",
            output_config={"effort": "medium"}, system=SYSTEM, tools=[SUBMIT], messages=messages,
        )
        if resp.stop_reason in ("refusal", "max_tokens"):
            raise PlanError(f"Planner stopped: {resp.stop_reason}")
        call = next((b for b in resp.content if b.type == "tool_use" and b.name == "submit_plan"), None)
        if call is None:
            raise PlanError("Planner did not submit a plan")
        steps, errors = validate(call.input["steps"], tools)
        if not errors:
            if not steps:
                raise PlanError(call.input["notes"] or "Planner returned an empty plan")
            return steps, call.input["notes"]
        messages += [
            {"role": "assistant", "content": resp.content},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call.id, "is_error": True,
                                          "content": "Fix these and submit the whole plan again:\n" + "\n".join(errors)}]},
        ]
    raise PlanError("Planner could not produce a valid plan: " + "; ".join(errors))
