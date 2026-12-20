import pytest
from fastapi.testclient import TestClient

from opsflow.api import create_app


@pytest.fixture
def client(platform):
    with TestClient(create_app(platform)) as c:
        yield c


def as_(who):
    return {"X-Persona": who}


def test_config_and_events(client):
    cfg = client.get("/api/config").json()
    assert len(cfg["personas"]) == 3 and "directory.add_to_group" in cfg["tools"]
    events = client.get("/api/events").json()
    assert {e["id"] for e in events} >= {"HR-2201", "HR-2204"} and events[0]["employee"]["name"]


def test_run_lifecycle(client):
    run = client.post("/api/runs", json={"kind": "onboarding", "event_id": "HR-2202"}, headers=as_("riley")).json()
    assert run["status"] == "waiting_approval"
    rid = run["run_id"]
    assert client.post(f"/api/runs/{rid}/decision", json={"approve": True}, headers=as_("riley")).status_code == 403
    assert [a["run_id"] for a in client.get("/api/approvals", headers=as_("morgan")).json()] == [rid]
    assert client.post(f"/api/runs/{rid}/decision", json={"approve": True}, headers=as_("morgan")).json()["status"] == "completed"
    detail = client.get(f"/api/runs/{rid}", headers=as_("riley")).json()
    assert detail["state"]["summary"].startswith("8 of 8")
    assert client.get("/api/events").json()[1]["run"]["status"] == "completed"
    assert client.get("/api/audit/verify").json()["intact"]


def test_validation_and_permissions(client):
    assert client.post("/api/runs", json={"kind": "access", "employee_id": "E0612", "group": "billing-refunds"}, headers=as_("riley")).status_code == 422
    assert client.post("/api/runs", json={"kind": "custom", "employee_id": "E0612", "note": "Make Owen an admin please"}, headers=as_("morgan")).status_code == 409
    assert client.post("/api/systems/itsm/outage", json={"down": True}, headers=as_("riley")).status_code == 403
    assert client.get("/api/runs/nope", headers=as_("riley")).status_code == 404
    assert client.get("/api/approvals", headers=as_("mallory")).status_code == 401


def test_systems_view_and_outage(client):
    assert client.post("/api/systems/itsm/outage", json={"down": True}, headers=as_("morgan")).status_code == 200
    systems = client.get("/api/systems").json()
    assert "error" in systems["itsm"] and systems["outages"]["itsm"]
    client.post("/api/systems/itsm/outage", json={"down": False}, headers=as_("morgan"))
    assert any(a["email"].startswith("owen") for a in client.get("/api/systems").json()["directory"])
