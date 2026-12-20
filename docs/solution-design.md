# Solution design

**Client:** Kestrel Ridge Energy (fictional), a regional utility with about 1,200 staff across a head office, control centers and service yards.

## Problem
Joiners, movers and leavers are handled by hand across three systems. New starters wait days
for access. Leavers keep access after their last day, which matters a great deal when that
access includes grid control systems. Approvals happen in email and nobody can show an
auditor who approved what.

## Requirements
| Requirement | How it is met |
|---|---|
| Automate routine access changes | Role-based access catalog drives the plan; safe steps run without anyone waiting |
| Sensitive access needs a named approver | Policy engine sets a risk per step; approvals are LangGraph interrupts checked by role |
| Separation of duties | Nobody approves their own run; Security alone approves critical groups |
| Show an auditor every action | Hash-chained audit log in PostgreSQL, verifiable on demand |
| Survive outages and redeploys | Checkpoint per step, retry from the failed step, idempotency keys on every write |
| Add systems without rewriting workflows | Systems are MCP servers; tools are discovered at startup |
| Handle requests that don't fit a form | Claude plans from free text; the same policy applies to its steps |

## Key decisions
- **One tool call per graph step.** Slightly more checkpoint writes, but a failure never loses or repeats finished work.
- **Policy as code, not prompt.** The model never decides risk. Rules are short, readable and unit tested.
- **Idempotency in the systems, not just the platform.** Checkpoints alone can't prevent a duplicate call if a process dies between the call and the save. The request id makes the second call harmless.
- **Template first, model where it adds value.** HR events are structured, so the access catalog plans them deterministically and for free. Claude handles free-text requests and notes.
- **Verify by reading back.** A tool returning success is not proof. The run reads the directory again and checks each change.

## Production path
| Here | Production |
|---|---|
| Simulated systems as local MCP servers | MCP servers wrapping Workday, Entra ID / Okta, ServiceNow APIs, deployed as separate services over Streamable HTTP |
| Persona switcher | SSO; roles from directory groups |
| Single app instance | Workers pulling runs from a queue; LangGraph Postgres checkpointer already supports this |
| Process-level lock on the audit chain | `pg_advisory_xact_lock` around audit inserts, or a per-run chain |
| Polling UI | Server-sent events for run updates; Slack or Teams approval buttons |
