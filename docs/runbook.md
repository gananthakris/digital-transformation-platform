# Runbook

| | |
|---|---|
| Health | `GET /healthz` (lists connected MCP servers) |
| API docs | `/api/docs` |
| Audit check | `GET /api/audit/verify` or `opsflow verify-audit` |

## Configuration
| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///data/platform.db` | Runs, audit log and LangGraph checkpoints. Use PostgreSQL in production. |
| `SYSTEMS_DB` | `data/systems.db` | Storage for the simulated systems |
| `ANTHROPIC_API_KEY` | unset | Turns on the Claude planner for free-text requests |
| `OPSFLOW_MODE` | `auto` | `auto`, `llm` or `offline` |
| `OPSFLOW_MODEL` | `claude-opus-5-5` | Planner model |

## Common situations
| Situation | What to do |
|---|---|
| Run shows **Failed** with a system error | Fix or wait for the system, then an IT manager or Security presses **Retry from step N**. Finished steps don't run again. |
| Run failed but the system will never accept it | **Abandon run**. It is recorded with who abandoned it. |
| Run shows **Failed** after a crash or redeploy | Press Retry. The run resumes from its last checkpoint. |
| Approval stuck | Check the Approvals page as the right role. The requester can't approve their own run. |
| Audit check reports a broken chain | Treat as a security incident: the entry number shows where the log was changed. Restore from backup and investigate database access. |
| A new role needs birthright access | Add it to `roles` in `data/catalog.json` with its groups, licenses and hardware. |
| A new group | Add it to `groups` with a sensitivity of low, high or critical. Unknown groups are blocked. |

## Render
The blueprint creates a demo web service on SQLite, which resets to the demo data when the
instance restarts. For production, create a Render PostgreSQL database and set `DATABASE_URL`
to its connection string; runs then survive restarts and redeploys.
