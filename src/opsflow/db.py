"""Platform state: runs and the audit log, in PostgreSQL (or SQLite for local use and tests)."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def database_url() -> str:
    return os.environ.get("DATABASE_URL", f"sqlite:///{Path.cwd() / 'data' / 'platform.db'}")


class Database:
    def __init__(self, url: str | None = None):
        self.url = url or database_url()
        self.postgres = self.url.startswith(("postgres://", "postgresql://"))
        self.lock = threading.RLock()
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row

            self.conn = psycopg.Connection.connect(self.url, autocommit=True, row_factory=dict_row)
            serial = "BIGSERIAL PRIMARY KEY"
        else:
            path = self.url.removeprefix("sqlite:///")
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
            self.conn.row_factory = sqlite3.Row
            serial = "INTEGER PRIMARY KEY AUTOINCREMENT"
        self.execute(
            """CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY, kind TEXT NOT NULL, event_id TEXT, subject TEXT NOT NULL,
                subject_name TEXT, requested_by TEXT NOT NULL, status TEXT NOT NULL, waiting_on TEXT,
                planner TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"""
        )
        self.execute(
            f"""CREATE TABLE IF NOT EXISTS audit_log (
                id {serial}, ts TEXT NOT NULL, run_id TEXT, actor TEXT NOT NULL, event TEXT NOT NULL,
                detail TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL)"""
        )

    def _sql(self, sql: str) -> str:
        return sql if self.postgres else sql.replace("%s", "?")

    def execute(self, sql: str, params: tuple = ()) -> None:
        with self.lock:
            self.conn.execute(self._sql(sql), params)

    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(self._sql(sql), params).fetchall()]

    # --- runs -----------------------------------------------------------------
    def upsert_run(self, run: dict) -> None:
        cols = ["run_id", "kind", "event_id", "subject", "subject_name", "requested_by", "status", "waiting_on", "planner", "created_at", "updated_at"]
        row = {**run, "updated_at": now()}
        row.setdefault("created_at", row["updated_at"])
        updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c not in ("run_id", "created_at"))
        self.execute(
            f"INSERT INTO runs ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
            f"ON CONFLICT (run_id) DO UPDATE SET {updates}",
            tuple(row.get(c) for c in cols),
        )

    def runs(self) -> list[dict]:
        return self.query("SELECT * FROM runs ORDER BY created_at DESC")

    def run(self, run_id: str) -> dict | None:
        rows = self.query("SELECT * FROM runs WHERE run_id = %s", (run_id,))
        return rows[0] if rows else None

    # --- audit ------------------------------------------------------------------
    @staticmethod
    def _digest(prev: str, ts: str, run_id, actor: str, event: str, detail: str) -> str:
        body = json.dumps([prev, ts, run_id, actor, event, detail], separators=(",", ":"))
        return hashlib.sha256(body.encode()).hexdigest()

    def audit(self, actor: str, event: str, run_id: str | None = None, **detail) -> None:
        """Append one event. Each row stores the hash of the row before it, so editing or
        deleting any row breaks the chain from that point on."""
        payload = json.dumps(detail, sort_keys=True, default=str)
        with self.lock:
            last = self.query("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1")
            prev = last[0]["hash"] if last else GENESIS
            ts = now()
            digest = self._digest(prev, ts, run_id, actor, event, payload)
            self.execute(
                "INSERT INTO audit_log (ts, run_id, actor, event, detail, prev_hash, hash) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (ts, run_id, actor, event, payload, prev, digest),
            )

    def audit_events(self, run_id: str | None = None, limit: int = 500) -> list[dict]:
        if run_id:
            rows = self.query("SELECT * FROM audit_log WHERE run_id = %s ORDER BY id", (run_id,))
        else:
            rows = self.query("SELECT * FROM audit_log ORDER BY id DESC LIMIT %s", (limit,))
        for r in rows:
            r["detail"] = json.loads(r["detail"])
        return rows

    def verify_audit(self) -> dict:
        prev = GENESIS
        rows = self.query("SELECT * FROM audit_log ORDER BY id")
        for r in rows:
            expected = self._digest(prev, r["ts"], r["run_id"], r["actor"], r["event"], r["detail"])
            if r["prev_hash"] != prev or r["hash"] != expected:
                return {"intact": False, "events": len(rows), "broken_at": r["id"]}
            prev = r["hash"]
        return {"intact": True, "events": len(rows), "broken_at": None}

    # --- LangGraph checkpointer on the same database ---------------------------
    def checkpointer(self):
        if self.postgres:
            import psycopg
            from langgraph.checkpoint.postgres import PostgresSaver
            from psycopg.rows import dict_row

            conn = psycopg.Connection.connect(self.url, autocommit=True, prepare_threshold=0, row_factory=dict_row)
            saver = PostgresSaver(conn)
        else:
            from langgraph.checkpoint.sqlite import SqliteSaver

            saver = SqliteSaver(self.conn)
        saver.setup()
        return saver
