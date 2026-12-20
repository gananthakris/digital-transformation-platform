"""Command line: serve, demo, verify-audit."""

from __future__ import annotations

import argparse


def main() -> None:
    p = argparse.ArgumentParser(prog="opsflow")
    sub = p.add_subparsers(dest="cmd", required=True)
    srv = sub.add_parser("serve", help="Start the API, MCP servers and web app")
    srv.add_argument("--host", default="127.0.0.1")
    srv.add_argument("--port", type=int, default=8000)
    sub.add_parser("verify-audit", help="Check the audit log's hash chain")
    sub.add_parser("reset-systems", help="Reload the demo data in the simulated systems")
    sub.add_parser("tools", help="List every MCP tool the platform can call")
    args = p.parse_args()

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("opsflow.api:app_factory", factory=True, host=args.host, port=args.port)
    elif args.cmd == "verify-audit":
        from .db import Database

        print(Database().verify_audit())
    elif args.cmd == "reset-systems":
        from .systems.store import seed

        seed(reset=True)
        print("Systems reset")
    elif args.cmd == "tools":
        from .hub import McpHub
        from .systems.store import seed

        seed()
        hub = McpHub().start()
        for t in hub.catalog():
            print(f"{t['server']}.{t['tool']}: {t['description']}")
        hub.close()
