"""HRIS (read-only): employees and people events. Run: python -m opsflow.systems.hris"""

import json

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .store import connect, require_up, seed

app = MCPServer("hris", instructions="Kestrel Ridge Energy HR system of record. Read-only.")


@app.tool()
def get_employee(employee_id: str) -> dict:
    """Get an employee's HR record: name, work email, title, department, manager, location, start and end dates."""
    require_up("hris")
    with connect() as c:
        row = c.execute("SELECT data FROM employees WHERE id = ?", (employee_id,)).fetchone()
    if not row:
        raise ToolError(f"No employee {employee_id}")
    return json.loads(row["data"])


@app.tool()
def list_employees() -> list[dict]:
    """List all employees."""
    require_up("hris")
    with connect() as c:
        return [json.loads(r["data"]) for r in c.execute("SELECT data FROM employees ORDER BY id")]


@app.tool()
def list_events() -> list[dict]:
    """List people events (new hires, leavers, transfers) that need IT action."""
    require_up("hris")
    with connect() as c:
        return [json.loads(r["data"]) for r in c.execute("SELECT data FROM events ORDER BY id")]


if __name__ == "__main__":
    seed()
    app.run()
