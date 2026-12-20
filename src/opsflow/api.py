"""HTTP API and web app."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .db import Database
from .hub import McpHub, ToolFailure
from .llm import MODEL, llm_available
from .policy import CATALOG, DEMO_ADMIN, PERSONAS, START
from .service import Conflict, Forbidden, NotFound, Platform, persona
from .systems import store

WEB_DIR = Path(os.environ.get("WEB_DIR", Path(__file__).parent / "web"))
SYSTEMS = ("hris", "directory", "itsm")


class StartRun(BaseModel):
    kind: str
    employee_id: str | None = None
    event_id: str | None = None
    group: str | None = None
    justification: str = Field("", max_length=500)
    note: str = Field("", max_length=1000)


class Decision(BaseModel):
    approve: bool
    note: str = Field("", max_length=500)


class Outage(BaseModel):
    down: bool


def create_app(platform: Platform | None = None) -> FastAPI:
    state: dict = {"platform": platform}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        hub = None
        if state["platform"] is None:
            store.seed()
            hub = McpHub().start()
            state["platform"] = Platform(Database(), hub)
        yield
        if hub:
            hub.close()

    app = FastAPI(title="Kestrel Ridge OpsFlow", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")

    def p() -> Platform:
        return state["platform"]

    def who(x_persona: str = Header("riley")) -> dict:
        try:
            return persona(x_persona)
        except Forbidden as e:
            raise HTTPException(401, str(e))

    def guard(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Forbidden as e:
            raise HTTPException(403, str(e))
        except NotFound:
            raise HTTPException(404, "Run not found")
        except Conflict as e:
            raise HTTPException(409, str(e))
        except ToolFailure as e:
            raise HTTPException(503, str(e))

    @app.get("/healthz")
    def health():
        return {"status": "ok", "systems": sorted(p().hub.sessions)}

    @app.get("/api/config")
    def config():
        return {
            "company": CATALOG["company"],
            "ai_enabled": llm_available(),
            "model": MODEL if llm_available() else None,
            "personas": list(PERSONAS.values()),
            "can_start": {k: sorted(v) for k, v in START.items()},
            "groups": CATALOG["groups"],
            "database": "PostgreSQL" if p().db.postgres else "SQLite",
            "tools": [f"{t['server']}.{t['tool']}" for t in p().hub.catalog()],
        }

    @app.get("/api/employees")
    def employees():
        return guard(p().hub.call, "hris", "list_employees", {})

    @app.get("/api/events")
    def events():
        evs = guard(p().hub.call, "hris", "list_events", {})
        people = {e["id"]: e for e in guard(p().hub.call, "hris", "list_employees", {})}
        runs = [r for r in p().db.runs() if r["event_id"] and r["status"] not in ("cancelled", "planning_failed")]
        for ev in evs:
            ev["employee"] = people.get(ev["employee_id"])
            run = next((r for r in runs if r["event_id"] == ev["id"]), None)
            ev["run"] = {"run_id": run["run_id"], "status": run["status"]} if run else None
        return evs

    @app.post("/api/runs")
    def start(body: StartRun, me: dict = Depends(who)):
        details, employee_id, kind = {}, body.employee_id, body.kind
        if body.event_id:
            ev = next((e for e in guard(p().hub.call, "hris", "list_events", {}) if e["id"] == body.event_id), None)
            if not ev:
                raise HTTPException(404, "No such HR event")
            kind, employee_id, details = ev["kind"], ev["employee_id"], ev["details"]
        elif kind == "access":
            if body.group not in CATALOG["groups"] or not body.justification.strip():
                raise HTTPException(422, "Choose a group and give a reason.")
            details = {"group": body.group, "justification": body.justification.strip()}
        elif kind == "custom":
            if not llm_available():
                raise HTTPException(409, "Free-text requests need the AI planner, which is off here.")
            if len(body.note.strip()) < 10:
                raise HTTPException(422, "Describe what you need.")
        else:
            raise HTTPException(422, "Start onboarding, offboarding and transfers from an HR event.")
        if not employee_id:
            raise HTTPException(422, "Choose an employee.")
        return guard(p().start, me, kind, employee_id, body.event_id, details, body.note.strip())

    @app.get("/api/runs")
    def runs():
        return p().db.runs()

    @app.get("/api/runs/{run_id}")
    def run(run_id: str, me: dict = Depends(who)):
        return guard(p().view, run_id, me)

    @app.post("/api/runs/{run_id}/decision")
    def decide(run_id: str, body: Decision, me: dict = Depends(who)):
        return guard(p().decide, run_id, me, body.approve, body.note)

    @app.post("/api/runs/{run_id}/retry")
    def retry(run_id: str, me: dict = Depends(who)):
        return guard(p().retry, run_id, me)

    @app.post("/api/runs/{run_id}/abandon")
    def abandon(run_id: str, me: dict = Depends(who)):
        return guard(p().abandon, run_id, me)

    @app.get("/api/approvals")
    def approvals(me: dict = Depends(who)):
        return p().approvals_for(me)

    @app.get("/api/audit")
    def audit(run_id: str | None = None):
        return p().db.audit_events(run_id)

    @app.get("/api/audit/verify")
    def verify():
        return p().db.verify_audit()

    @app.get("/api/systems")
    def systems():
        out, down = {}, store.outages()
        for name, tool in (("directory", "list_accounts"), ("itsm", "list_tickets"), ("assets", "list_assets")):
            server = "itsm" if name == "assets" else name
            try:
                out[name] = p().hub.call(server, tool, {})
            except ToolFailure as e:
                out[name] = {"error": str(e)}
        out["outages"] = {s: down.get(s, False) for s in SYSTEMS}
        return out

    @app.post("/api/systems/{system}/outage")
    def outage(system: str, body: Outage, me: dict = Depends(who)):
        if system not in SYSTEMS:
            raise HTTPException(404, "Unknown system")
        if me["role"] not in DEMO_ADMIN:
            raise HTTPException(403, "Only the IT manager or Security can use demo controls.")
        store.set_outage(system, body.down)
        p().db.audit(me["id"], "demo.outage", None, system=system, down=body.down)
        return {"system": system, "down": body.down}

    @app.post("/api/demo/reset")
    def reset(me: dict = Depends(who)):
        if me["role"] not in DEMO_ADMIN:
            raise HTTPException(403, "Only the IT manager or Security can reset the demo.")
        store.seed(reset=True)
        for r in p().db.runs():
            if r["status"] not in ("completed", "cancelled", "planning_failed"):
                p().db.upsert_run({**r, "status": "cancelled", "waiting_on": None})
        p().db.execute("UPDATE runs SET event_id = NULL")  # HR events can be run again
        p().db.audit(me["id"], "demo.reset", None)
        return {"reset": True}

    if WEB_DIR.exists():
        app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            file = WEB_DIR / path
            if path and file.is_file() and WEB_DIR in file.resolve().parents:
                return FileResponse(file)
            return FileResponse(WEB_DIR / "index.html")

    return app


def app_factory() -> FastAPI:
    return create_app()
