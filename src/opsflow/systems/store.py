"""Storage for the simulated enterprise systems (HRIS, directory, service desk).

These stand in for the client's real SaaS systems. Each MCP server process opens the
same SQLite file; the platform never reads it directly, only through MCP tools.
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

DATA = Path(__file__).resolve().parents[1] / "data"
CATALOG = json.loads((DATA / "catalog.json").read_text())

SCHEMA = """
CREATE TABLE IF NOT EXISTS employees (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS accounts (email TEXT PRIMARY KEY, employee_id TEXT, name TEXT, department TEXT,
    status TEXT NOT NULL, created_at TEXT, disabled_at TEXT, sessions INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS memberships (email TEXT, grp TEXT, PRIMARY KEY (email, grp));
CREATE TABLE IF NOT EXISTS licenses (email TEXT, product TEXT, PRIMARY KEY (email, product));
CREATE TABLE IF NOT EXISTS tickets (id TEXT PRIMARY KEY, summary TEXT, details TEXT, requested_for TEXT, status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS assets (id TEXT PRIMARY KEY, employee_id TEXT, model TEXT, status TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS idempotency (key TEXT PRIMARY KEY, result TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS outages (system TEXT PRIMARY KEY, down INTEGER NOT NULL);
"""


def db_path() -> str:
    return os.environ.get("SYSTEMS_DB", str(Path.cwd() / "data" / "systems.db"))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    Path(db_path()).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path(), timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn


@contextmanager
def tx():
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def seed(reset: bool = False) -> None:
    """Load the demo data. With reset, wipe everything first."""
    data = json.loads((DATA / "seed.json").read_text())
    with tx() as c:
        if not reset and c.execute("SELECT 1 FROM employees LIMIT 1").fetchone():
            return
        for table in ("employees", "events", "accounts", "memberships", "licenses", "tickets", "assets", "idempotency", "outages"):
            c.execute(f"DELETE FROM {table}")
        for e in data["employees"]:
            c.execute("INSERT INTO employees VALUES (?, ?)", (e["id"], json.dumps(e)))
        for e in data["events"]:
            c.execute("INSERT INTO events VALUES (?, ?)", (e["id"], json.dumps(e)))
        for a in data["accounts"]:
            c.execute("INSERT INTO accounts (email, employee_id, name, department, status, created_at) VALUES (?, ?, ?, ?, 'active', ?)",
                      (a["email"], a["employee_id"], a["name"], a["department"], "2024-01-01T00:00:00+00:00"))
            c.executemany("INSERT INTO memberships VALUES (?, ?)", [(a["email"], g) for g in a["groups"]])
            c.executemany("INSERT INTO licenses VALUES (?, ?)", [(a["email"], p) for p in a["licenses"]])
        for a in data["assets"]:
            c.execute("INSERT INTO assets VALUES (?, ?, ?, ?, ?)", (a["id"], a["employee_id"], a["model"], a["status"], now()))


def require_up(system: str) -> None:
    with connect() as c:
        row = c.execute("SELECT down FROM outages WHERE system = ?", (system,)).fetchone()
    if row and row["down"]:
        name = {"hris": "HR system", "directory": "Directory", "itsm": "Service desk"}.get(system, system)
        raise ToolError(f"{name} is unavailable (HTTP 503 from the vendor API). Try again later.")


def set_outage(system: str, down: bool) -> None:
    with tx() as c:
        c.execute("INSERT INTO outages VALUES (?, ?) ON CONFLICT(system) DO UPDATE SET down = excluded.down", (system, int(down)))


def outages() -> dict[str, bool]:
    with connect() as c:
        return {r["system"]: bool(r["down"]) for r in c.execute("SELECT * FROM outages")}


def idempotent(request_id: str | None, fn):
    """Run a write once per request_id; a repeat returns the first result, marked as a replay.

    This is what makes resuming a half-finished workflow safe.
    """
    if request_id:
        with connect() as c:
            row = c.execute("SELECT result FROM idempotency WHERE key = ?", (request_id,)).fetchone()
        if row:
            return {**json.loads(row["result"]), "replayed": True}
    result = fn()
    if request_id:
        with tx() as c:
            c.execute("INSERT OR IGNORE INTO idempotency VALUES (?, ?)", (request_id, json.dumps(result)))
    return result
