"""Identity directory: accounts, groups, sessions, licenses. Run: python -m opsflow.systems.directory"""

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .store import CATALOG, connect, idempotent, now, require_up, seed, tx

app = MCPServer("directory", instructions="Kestrel Ridge Energy identity directory and license management.")


def _account(c, email: str):
    row = c.execute("SELECT * FROM accounts WHERE email = ?", (email,)).fetchone()
    if not row:
        raise ToolError(f"No account {email}")
    return row


def _view(c, email: str) -> dict:
    a = dict(_account(c, email))
    a["groups"] = [r["grp"] for r in c.execute("SELECT grp FROM memberships WHERE email = ? ORDER BY grp", (email,))]
    a["licenses"] = [r["product"] for r in c.execute("SELECT product FROM licenses WHERE email = ? ORDER BY product", (email,))]
    return a


@app.tool()
def get_account(email: str) -> dict:
    """Get an account with its status, groups and licenses. Fails if the account does not exist."""
    require_up("directory")
    with connect() as c:
        return _view(c, email)


@app.tool()
def find_account(employee_id: str) -> dict:
    """Find the account for an employee id. Returns {"exists": false} if there is none."""
    require_up("directory")
    with connect() as c:
        row = c.execute("SELECT email FROM accounts WHERE employee_id = ?", (employee_id,)).fetchone()
        return {"exists": True, **_view(c, row["email"])} if row else {"exists": False}


@app.tool()
def list_accounts() -> list[dict]:
    """List every account."""
    require_up("directory")
    with connect() as c:
        return [_view(c, r["email"]) for r in c.execute("SELECT email FROM accounts ORDER BY name")]


@app.tool()
def create_account(employee_id: str, email: str, display_name: str, department: str, request_id: str = "") -> dict:
    """Create a directory account for a new employee."""
    require_up("directory")

    def run():
        with tx() as c:
            if c.execute("SELECT 1 FROM accounts WHERE email = ?", (email,)).fetchone():
                raise ToolError(f"Account {email} already exists")
            c.execute("INSERT INTO accounts (email, employee_id, name, department, status, created_at, sessions) VALUES (?, ?, ?, ?, 'active', ?, 0)",
                      (email, employee_id, display_name, department, now()))
        return {"created": email}

    return idempotent(request_id, run)


@app.tool()
def add_to_group(email: str, group: str, request_id: str = "") -> dict:
    """Add an account to a security group."""
    require_up("directory")
    if group not in CATALOG["groups"]:
        raise ToolError(f"Unknown group {group}")

    def run():
        with tx() as c:
            _account(c, email)
            c.execute("INSERT OR IGNORE INTO memberships VALUES (?, ?)", (email, group))
        return {"added": group, "to": email}

    return idempotent(request_id, run)


@app.tool()
def remove_from_group(email: str, group: str, request_id: str = "") -> dict:
    """Remove an account from a security group."""
    require_up("directory")

    def run():
        with tx() as c:
            _account(c, email)
            c.execute("DELETE FROM memberships WHERE email = ? AND grp = ?", (email, group))
        return {"removed": group, "from": email}

    return idempotent(request_id, run)


@app.tool()
def revoke_sessions(email: str, request_id: str = "") -> dict:
    """Sign the account out everywhere by revoking all active sessions and tokens."""
    require_up("directory")

    def run():
        with tx() as c:
            n = _account(c, email)["sessions"]
            c.execute("UPDATE accounts SET sessions = 0 WHERE email = ?", (email,))
        return {"revoked_sessions": n}

    return idempotent(request_id, run)


@app.tool()
def disable_account(email: str, reason: str, request_id: str = "") -> dict:
    """Disable an account so it can no longer sign in. Data is kept."""
    require_up("directory")

    def run():
        with tx() as c:
            _account(c, email)
            c.execute("UPDATE accounts SET status = 'disabled', disabled_at = ? WHERE email = ?", (now(), email))
        return {"disabled": email, "reason": reason}

    return idempotent(request_id, run)


@app.tool()
def assign_license(email: str, product: str, request_id: str = "") -> dict:
    """Assign a software license to an account."""
    require_up("directory")
    if product not in CATALOG["licenses"]:
        raise ToolError(f"Unknown product {product}")

    def run():
        with tx() as c:
            _account(c, email)
            c.execute("INSERT OR IGNORE INTO licenses VALUES (?, ?)", (email, product))
        return {"assigned": product, "to": email}

    return idempotent(request_id, run)


@app.tool()
def revoke_license(email: str, product: str, request_id: str = "") -> dict:
    """Remove a software license from an account."""
    require_up("directory")

    def run():
        with tx() as c:
            _account(c, email)
            c.execute("DELETE FROM licenses WHERE email = ? AND product = ?", (email, product))
        return {"revoked": product, "from": email}

    return idempotent(request_id, run)


if __name__ == "__main__":
    seed()
    app.run()
