import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp()
os.environ["SYSTEMS_DB"] = os.path.join(_tmp, "systems.db")  # before any MCP server starts
os.environ["OPSFLOW_MODE"] = "offline"

from opsflow.db import Database  # noqa: E402
from opsflow.hub import McpHub  # noqa: E402
from opsflow.service import Platform, persona  # noqa: E402
from opsflow.systems import store  # noqa: E402


@pytest.fixture(scope="session")
def hub():
    store.seed(reset=True)
    h = McpHub().start()
    yield h
    h.close()


@pytest.fixture
def db_url(tmp_path):
    return os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path}/platform.db"


@pytest.fixture
def platform(hub, db_url):
    store.seed(reset=True)
    db = Database(db_url)
    if db.postgres:  # start each test from an empty platform database
        db.execute("TRUNCATE runs, audit_log")
        for t in ("checkpoints", "checkpoint_writes", "checkpoint_blobs"):
            db.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
        db.execute("DROP TABLE IF EXISTS checkpoint_migrations")
    return Platform(db, hub, use_llm=lambda: False)


@pytest.fixture
def people():
    return {k: persona(k) for k in ("riley", "morgan", "ash")}
