"""Read-only tools on a tenant-scoped MCP subprocess."""

import json
import os

from mcp.server.fastmcp import FastMCP

from forecast import project, risk
from telemetry import dataset, history

server = FastMCP("Capacity Lab", log_level="ERROR")


def scoped(tenant):
    if tenant != os.getenv("CAPACITY_SCOPE") or tenant == "fleet":
        raise PermissionError("Out of scope")
    return history(tenant)[:120]


@server.tool()
def usage(tenant: str) -> str:
    """Read the last 30 daily samples visible at the cutoff."""
    return json.dumps({"rows": scoped(tenant)[-30:], "tenant": tenant})


@server.tool()
def forecast(tenant: str) -> str:
    """Baseline using median observed growth."""
    return json.dumps(project(scoped(tenant)))


@server.tool()
def simulate(tenant: str, factor: float) -> str:
    """Scenario using an explicit multiplier."""
    return json.dumps(project(scoped(tenant), factor))


@server.tool()
def fleet_risk() -> str:
    """Return only the fixed-horizon fictional risk list for the operator role."""
    if os.getenv("CAPACITY_SCOPE") != "fleet":
        raise PermissionError("Fleet scope required")
    return json.dumps({"rows": risk(dataset())[:50]})


if __name__ == "__main__":
    server.run(transport="stdio")
