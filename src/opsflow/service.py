"""Runs workflows on behalf of people, enforcing who may start, approve and retry."""

from __future__ import annotations

import threading
import uuid

from langgraph.types import Command

from .db import Database
from .hub import McpHub
from .llm import llm_available
from .policy import PERSONAS, can_approve, can_retry, can_start
from .workflow import build_graph


class Forbidden(Exception):
    pass


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


class Platform:
    def __init__(self, db: Database, hub: McpHub, use_llm=llm_available):
        self.db, self.hub = db, hub
        self.graph = build_graph(hub, db, use_llm).compile(checkpointer=db.checkpointer())
        self.lock = threading.RLock()

    @staticmethod
    def config(run_id: str) -> dict:
        return {"configurable": {"thread_id": run_id}}

    # --- reading ----------------------------------------------------------------
    def snapshot(self, run_id: str):
        snap = self.graph.get_state(self.config(run_id))
        if not snap.values:
            raise NotFound(run_id)
        return snap

    def pending(self, run_id: str) -> dict | None:
        snap = self.snapshot(run_id)
        for task in snap.tasks:
            for intr in task.interrupts:
                return intr.value
        return None

    def view(self, run_id: str, persona: dict | None = None) -> dict:
        row = self.db.run(run_id)
        if not row:
            raise NotFound(run_id)
        snap = self.snapshot(run_id)
        pending = self.pending(run_id)
        out = {**row, "state": snap.values, "pending": pending, "audit": self.db.audit_events(run_id)}
        if persona and pending:
            if pending["type"] == "approval":
                ok, why = can_approve(persona, pending["step"]["risk"], row["requested_by"])
                out["can_act"], out["why_not"] = ok, why
            else:
                ok = can_retry(persona)
                out["can_act"], out["why_not"] = ok, "" if ok else "Only the IT manager or Security can retry or abandon a failed run."
        return out

    def approvals_for(self, persona: dict) -> list[dict]:
        out = []
        for row in self.db.runs():
            if row["status"] != "waiting_approval":
                continue
            p = self.pending(row["run_id"])
            if p and p["type"] == "approval" and can_approve(persona, p["step"]["risk"], row["requested_by"])[0]:
                out.append({**row, "step": p["step"]})
        return out

    # --- acting -----------------------------------------------------------------
    def _advance(self, run_id: str, payload) -> dict:
        with self.lock:
            try:
                self.graph.invoke(payload, self.config(run_id))
                error = None
            except Exception as e:  # a crash mid-step: the checkpoint is intact, retry resumes it
                error = str(e)
                self.db.audit("platform", "run.crashed", run_id, error=error[:300])
            self._sync(run_id, error)
        return self.db.run(run_id)

    def _sync(self, run_id: str, error: str | None = None) -> None:
        snap = self.snapshot(run_id)
        v, row = snap.values, self.db.run(run_id)
        pending = self.pending(run_id)
        status = v.get("status", "running")
        waiting = None
        if pending and pending["type"] == "approval":
            status, waiting = "waiting_approval", pending["step"]["approver"]
        elif pending and pending["type"] == "failure":
            status, waiting = "failed", "IT manager or Security"
        elif error:
            status, waiting = "failed", "IT manager or Security"
        self.db.upsert_run({**row, "status": status, "waiting_on": waiting, "planner": v.get("planner"),
                            "subject_name": v.get("context", {}).get("employee", {}).get("name", row.get("subject_name"))})

    def start(self, persona: dict, kind: str, employee_id: str, event_id: str | None = None,
              details: dict | None = None, note: str = "") -> dict:
        if not can_start(persona, kind):
            raise Forbidden(f"{persona['title']} can't start {kind} requests.")
        if event_id and any(r["event_id"] == event_id and r["status"] not in ("cancelled", "planning_failed") for r in self.db.runs()):
            raise Conflict(f"{event_id} already has a run.")
        run_id = uuid.uuid4().hex[:10]
        self.db.upsert_run({"run_id": run_id, "kind": kind, "event_id": event_id, "subject": employee_id, "subject_name": None,
                            "requested_by": persona["id"], "status": "running", "waiting_on": None, "planner": None})
        self.db.audit(persona["id"], "run.started", run_id, kind=kind, employee_id=employee_id, event_id=event_id, note=note)
        state = {"run_id": run_id, "kind": kind, "event_id": event_id, "subject": employee_id,
                 "requested_by": persona["id"], "note": note, "details": details or {}}
        return self._advance(run_id, state)

    def decide(self, run_id: str, persona: dict, approve: bool, note: str = "") -> dict:
        row = self.db.run(run_id) or {}
        pending = self.pending(run_id)
        if not pending or pending["type"] != "approval":
            raise Conflict("This run is not waiting for an approval.")
        ok, why = can_approve(persona, pending["step"]["risk"], row["requested_by"])
        if not ok:
            self.db.audit(persona["id"], "approval.denied", run_id, step=pending["step"]["id"], reason=why)
            raise Forbidden(why)
        return self._advance(run_id, Command(resume={"approve": approve, "by": persona["id"], "note": note}))

    def retry(self, run_id: str, persona: dict) -> dict:
        if not can_retry(persona):
            raise Forbidden("Only the IT manager or Security can retry a failed run.")
        pending = self.pending(run_id)
        if pending and pending["type"] == "failure":
            return self._advance(run_id, Command(resume={"action": "retry", "by": persona["id"]}))
        if self.snapshot(run_id).next:  # crashed between checkpoints: resume where it stopped
            self.db.audit(persona["id"], "run.resumed", run_id)
            return self._advance(run_id, None)
        raise Conflict("This run has nothing to retry.")

    def abandon(self, run_id: str, persona: dict, note: str = "") -> dict:
        if not can_retry(persona):
            raise Forbidden("Only the IT manager or Security can abandon a run.")
        pending = self.pending(run_id)
        if not pending or pending["type"] != "failure":
            raise Conflict("Only a failed run can be abandoned.")
        return self._advance(run_id, Command(resume={"action": "abandon", "by": persona["id"], "note": note}))


def persona(pid: str) -> dict:
    if pid not in PERSONAS:
        raise Forbidden(f"Unknown user {pid}")
    return PERSONAS[pid]
