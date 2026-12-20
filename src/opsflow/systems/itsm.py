"""Service desk: tickets and hardware. Run: python -m opsflow.systems.itsm"""

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .store import CATALOG, connect, idempotent, now, require_up, seed, tx

app = MCPServer("itsm", instructions="Kestrel Ridge Energy service desk: tickets and hardware assets.")


def _next_id(c, table: str, prefix: str) -> str:
    n = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return f"{prefix}{n + 4101}"


@app.tool()
def create_ticket(summary: str, details: str, requested_for: str, request_id: str = "") -> dict:
    """Open a service desk ticket for work people must do by hand (badge, desk, training)."""
    require_up("itsm")

    def run():
        with tx() as c:
            tid = _next_id(c, "tickets", "SD-")
            c.execute("INSERT INTO tickets VALUES (?, ?, ?, ?, 'open', ?)", (tid, summary, details, requested_for, now()))
        return {"ticket": tid}

    return idempotent(request_id, run)


@app.tool()
def order_hardware(employee_id: str, model: str, ship_to: str, request_id: str = "") -> dict:
    """Order a laptop or device from the approved hardware catalog for an employee."""
    require_up("itsm")
    if model not in CATALOG["hardware"]:
        raise ToolError(f"{model} is not in the hardware catalog")

    def run():
        with tx() as c:
            aid = _next_id(c, "assets", "KR-LT-")
            c.execute("INSERT INTO assets VALUES (?, ?, ?, 'ordered', ?)", (aid, employee_id, model, now()))
        return {"asset": aid, "model": model, "ship_to": ship_to, "cost_usd": CATALOG["hardware"][model]}

    return idempotent(request_id, run)


@app.tool()
def recover_hardware(employee_id: str, request_id: str = "") -> dict:
    """Start recovery of every device assigned to an employee (return label and collection)."""
    require_up("itsm")

    def run():
        with tx() as c:
            rows = c.execute("SELECT id FROM assets WHERE employee_id = ? AND status IN ('assigned', 'ordered')", (employee_id,)).fetchall()
            c.execute("UPDATE assets SET status = 'recovery_requested', updated_at = ? WHERE employee_id = ? AND status IN ('assigned', 'ordered')",
                      (now(), employee_id))
        return {"recovering": [r["id"] for r in rows]}

    return idempotent(request_id, run)


@app.tool()
def list_tickets() -> list[dict]:
    """List service desk tickets, newest first."""
    require_up("itsm")
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM tickets ORDER BY created_at DESC, id DESC")]


@app.tool()
def list_assets() -> list[dict]:
    """List hardware assets."""
    require_up("itsm")
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM assets ORDER BY id")]


if __name__ == "__main__":
    seed()
    app.run()
