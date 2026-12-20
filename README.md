# OpsFlow: governed IT automation with LangGraph and MCP

A workflow platform that automates joiner, mover and leaver work across HR, identity and
service desk systems. Every system is reached through an MCP server. Risky actions wait
for the right person to approve them. Every step is recorded in a tamper-evident audit log
in PostgreSQL, and a run that fails or crashes resumes from the step it was on. Built as a
production-style reference implementation; **Kestrel Ridge Energy and its systems are
fictional.**

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/gananthakris/digital-transformation-platform)

![A new-hire run: the critical group was approved by Security, the service desk is down, and the run waits to retry from step 7](docs/media/failure.png)

**Stack:** Python 3.12 · LangGraph · MCP (official Python SDK, stdio) · Claude (tool use) · FastAPI · PostgreSQL · React + TypeScript · Docker Compose · Render

## What it does

A new hire appears in the HR system. OpsFlow plans the work: create the account, add the
groups and licenses for the role, order a laptop and open a ticket for the badge and desk.
It runs the safe steps straight away. It pauses for approval when a step touches
something sensitive, such as SCADA operator consoles or a license over the spending limit.
It reads the systems back to confirm the result, and records every action.

| Request | Example | What needs approval |
|---|---|---|
| New hire | Control room operator | SCADA group (Security), $1,450 license (IT manager) |
| Leaver | Senior engineer resigning | Nothing: termination is confirmed by HR |
| Transfer | Customer service to billing | Only sensitive new groups |
| Access request | Refund rights while a colleague is on leave | Depends on the group |
| Free text (with AI) | "Owen is covering refunds and reporting through January" | Whatever policy says about the steps Claude proposes |

## How it works

```mermaid
flowchart LR
    HR([HR event or request]) --> C[Load context<br/>HRIS + directory via MCP]
    C --> P{Planner}
    P -- structured request --> T[Access catalog<br/>role-based rules]
    P -- free text --> A[Claude proposes tool calls<br/>validated against MCP schemas]
    T --> G[Policy engine<br/>risk per step]
    A --> G
    G --> E[Execute next step<br/>one checkpoint per step]
    E -- high or critical --> AP[[Pause for approver]]
    AP --> E
    E -- system error --> F[[Pause: retry or abandon]]
    F --> E
    E -- all done --> V[Verify by reading<br/>the systems back] --> S([Summary + audit trail])
```

- **MCP is the only way in.** HRIS, directory and service desk are separate MCP server processes. The platform discovers their tools at startup and calls nothing else. Adding a system means adding a server, not changing the workflow.
- **The model proposes; policy decides.** Claude plans free-text requests using only the listed tools, and every step is checked against the tool's JSON schema. Invalid plans go back to Claude once with the errors. Risk is then decided by plain, tested code (`policy.py`), never by the model. If planning fails, the run falls back to the access catalog.
- **Approvals by role, never your own.** Security approves critical steps; the IT manager or Security approves high-risk ones. Nobody can approve a run they started. Denied attempts are logged.
- **Durable runs.** LangGraph checkpoints after every step to PostgreSQL. Approvals and failures are interrupts, so a run can wait days for a decision or survive a redeploy and pick up where it stopped.
- **Safe to resume.** Every write carries an idempotency key (`run:step`). If a process dies after a system accepted a call but before the checkpoint was saved, the resumed call returns the first result instead of ordering a second laptop. There is a test for exactly that.
- **Tamper-evident audit.** Each audit entry stores the hash of the one before it. `GET /api/audit/verify` walks the chain; editing any row breaks it from that point on.
- **Checked results.** After the last step, the run reads the directory back and confirms each change actually happened.

| Approvals queue | Audit log | Systems and demo controls |
|---|---|---|
| ![Approvals](docs/media/approvals.png) | ![Audit](docs/media/audit.png) | ![Systems](docs/media/systems.png) |

## Run it

```bash
docker compose up --build        # http://localhost:8000, with PostgreSQL
```

Or for development (SQLite, no Docker):

```bash
uv sync
npm --prefix frontend ci && npm --prefix frontend run build
uv run opsflow serve             # http://127.0.0.1:8000
uv run opsflow tools             # list every MCP tool
uv run pytest                    # 26 tests
TEST_DATABASE_URL=postgresql://... uv run pytest   # same tests on PostgreSQL
```

Try it: start Priya Shah's onboarding as Riley (HR), switch to Ash (Security) to approve
the SCADA group, take the service desk down on the Systems page, approve the license as
Morgan, and watch the run fail at the laptop order. Bring the service desk back and retry:
only the remaining steps run.

No API key is needed. Set `ANTHROPIC_API_KEY` (or `ant auth login`) to enable free-text
requests planned by Claude (`claude-opus-5-5`).

Docs: [Solution design](docs/solution-design.md) · [Runbook](docs/runbook.md) · [Security model](docs/security.md)

## Repository layout

```
src/opsflow/
  systems/          three MCP servers (hris, directory, itsm) and their simulated data
  data/catalog.json access catalog: groups and sensitivity, licenses, hardware, role rules
  hub.py            MCP client: one session per server, tool discovery, calls
  planner.py        access-catalog planner and Claude planner with schema validation
  policy.py         risk rules and who may start, approve and retry
  workflow.py       the LangGraph graph
  service.py        runs, approvals, retries on behalf of people
  db.py             PostgreSQL / SQLite: runs, hash-chained audit log, checkpointer
  api.py            REST API and web app
frontend/           React app: Inbox, Runs, Approvals, Audit log, Systems
tests/              policy, workflow, crash recovery, planner, API
```
