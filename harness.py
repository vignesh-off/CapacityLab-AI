"""Start an isolated stdio session and enforce a small read-only tool budget."""

import asyncio
import json
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools


@asynccontextmanager
async def session(env, allowed):
    client = MultiServerMCPClient(
        {
            "local": dict(
                transport="stdio",
                command=sys.executable,
                args=[str(Path(__file__).with_name("server.py").resolve())],
                env={"PYTHONUTF8": "1", **env},
            )
        }
    )
    async with client.session("local") as connection:
        tools = await load_mcp_tools(connection)
        yield Harness({t.name: t for t in tools}, allowed)


class Harness:
    def __init__(self, tools, allowed, timeout=10, budget=5):
        self.tools = tools
        self.allowed = frozenset(allowed)
        self.timeout = timeout
        self.remaining = budget
        self.deadline = time.monotonic() + 30
        self.trace = []

    async def call(self, name, **args):
        if name not in self.allowed:
            raise PermissionError("Tool outside scope")
        for attempt in (1, 2):
            if self.remaining <= 0:
                raise RuntimeError("Call budget exhausted")
            start = time.monotonic()
            if start >= self.deadline:
                raise TimeoutError("Time budget exhausted")
            self.remaining -= 1
            event = {"tool": name, "attempt": attempt, "status": "failed"}
            try:
                raw = await asyncio.wait_for(
                    self.tools[name].ainvoke(args),
                    min(self.deadline - start, self.timeout),
                )
                if isinstance(raw, list):
                    raw = raw[0]["text"]
                obj = json.loads(raw) if isinstance(raw, str) else raw
                if not isinstance(obj, dict):
                    raise ValueError("Invalid tool response")
                event["status"] = "ok"
                return obj
            except (ConnectionError, TimeoutError):
                if attempt == 2:
                    raise
            finally:
                self.trace.append(
                    {**event, "ms": round(1000 * (time.monotonic() - start))}
                )
