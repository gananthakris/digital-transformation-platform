# Security model

## Roles
| Role | Start | Approve | Retry or abandon |
|---|---|---|---|
| HR coordinator | New hire, leaver, transfer, access request | Nothing | No |
| IT manager | All structured requests and free-text requests | High risk | Yes |
| Security | Leavers, access and free-text requests | High and critical risk | Yes |

Nobody may approve a run they started.

## Risk rules (`src/opsflow/policy.py`)
| Action | Low | High | Critical | Blocked |
|---|---|---|---|---|
| Add to group | Group sensitivity low | Sensitivity high | Sensitivity critical | Group not in catalog |
| Assign license | Up to $1,000 a year | Over $1,000 | | Not an approved product |
| Order hardware | Up to $2,500 | Over $2,500 | | Not in catalog |
| Create account | HR new hire | Any other request | | |
| Disable account, revoke sessions | HR termination | Any other request | | |
| Remove access, recover hardware, tickets | Always | | | |
| Anything else | | | | Always |

## Model safety
- Claude sees tool names and schemas, the access catalog and the request. It never sees credentials or other employees' data.
- Its plan is validated against each tool's schema and then assessed by policy. It cannot mark a step as safe, skip approval or call a tool outside the list.
- Planner errors, refusals and invalid plans fall back to the access catalog and are logged.

## Known limits of the demo
- Identity is a persona switcher with a header. Production uses SSO.
- The audit chain uses a process lock, which is enough for one instance. Use a database lock with several instances.
