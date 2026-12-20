"""Connects to every MCP server over stdio and exposes a small synchronous API.

The MCP client is async; the workflow is sync. One background event loop owns all
sessions for the life of the process.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVERS = {
    "hris": "opsflow.systems.hris",
    "directory": "opsflow.systems.directory",
    "itsm": "opsflow.systems.itsm",
}


class ToolFailure(Exception):
    """A tool ran and reported an error (bad input, system outage)."""


class McpHub:
    def __init__(self, servers: dict[str, str] = SERVERS):
        self.servers = servers
        self.sessions: dict[str, ClientSession] = {}
        self.tools: dict[str, dict[str, dict]] = {}  # server -> tool -> {description, input_schema}
        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._stop: asyncio.Event | None = None
        self._error: BaseException | None = None
        self._thread = threading.Thread(target=self._loop.run_forever, name="mcp-hub", daemon=True)

    def start(self) -> "McpHub":
        self._thread.start()
        asyncio.run_coroutine_threadsafe(self._hold(), self._loop)
        if not self._ready.wait(60):
            raise RuntimeError("MCP servers did not start in time")
        if self._error:
            raise RuntimeError(f"MCP servers failed to start: {self._error}") from self._error
        return self

    async def _hold(self) -> None:
        # Sessions are opened and closed in this one task, as the MCP client requires.
        self._stop = asyncio.Event()
        try:
            async with AsyncExitStack() as stack:
                for name, module in self.servers.items():
                    params = StdioServerParameters(command=sys.executable, args=["-m", module], env=dict(os.environ))
                    read, write = await stack.enter_async_context(stdio_client(params, errlog=sys.stderr))
                    session = await stack.enter_async_context(ClientSession(read, write))
                    await session.initialize()
                    listed = await session.list_tools()
                    self.sessions[name] = session
                    self.tools[name] = {
                        t.name: {"description": t.description or "", "input_schema": t.input_schema} for t in listed.tools
                    }
                self._ready.set()
                await self._stop.wait()
        except BaseException as e:  # surface startup failures to start()
            self._error = e
            self._ready.set()

    def call(self, server: str, tool: str, args: dict, timeout: float = 30) -> dict | list:
        if server not in self.sessions or tool not in self.tools.get(server, {}):
            raise ToolFailure(f"No tool {server}.{tool}")
        fut = asyncio.run_coroutine_threadsafe(self.sessions[server].call_tool(tool, args), self._loop)
        result = fut.result(timeout)
        text = "".join(getattr(c, "text", "") for c in result.content)
        if result.is_error:
            raise ToolFailure(text.removeprefix(f"Error executing tool {tool}: "))
        if result.structured_content is not None:
            sc = result.structured_content
            return sc["result"] if set(sc) == {"result"} else sc
        return json.loads(text) if text else {}

    def catalog(self) -> list[dict]:
        """Every tool, for the planner. request_id is filled in by the executor, so it is hidden."""
        out = []
        for server, tools in self.tools.items():
            for name, t in tools.items():
                schema = json.loads(json.dumps(t["input_schema"]))
                schema.get("properties", {}).pop("request_id", None)
                if "required" in schema:
                    schema["required"] = [r for r in schema["required"] if r != "request_id"]
                out.append({"server": server, "tool": name, "description": t["description"], "input_schema": schema})
        return out

    def close(self) -> None:
        if self._stop is not None:
            self._loop.call_soon_threadsafe(self._stop.set)
        self._loop.call_later(2, self._loop.stop) if self._loop.is_running() else None
