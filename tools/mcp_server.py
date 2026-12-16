"""Optional, read-only stdio adapter. No network transport, sessions or secrets."""

from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from agent.executor import execute
from agent.planner import DOC, SCREEN
from guard.policy import authorize
from tools.registry import Condition, Router, build

server = FastMCP("finresearch")
registry = build(Router())


def dispatch(name: str, inputs: dict) -> dict:
    args = authorize(name, inputs, set(registry), registry)
    result, row = execute(registry[name], dict(name=name, args=args), registry[name].timeout)
    if row["status"] != "ok":
        raise RuntimeError(row["error"])
    return result


def adapter(name: str):
    def stock(symbol: Literal["AAPL", "MSFT", "AMZN"]) -> dict:
        return dispatch(name, dict(symbol=symbol))

    def screen(conditions: list[Condition]) -> dict:
        return dispatch(name, dict(conditions=conditions))

    def documents(query: str) -> dict:
        return dispatch(name, dict(query=query))

    return {SCREEN: screen, DOC: documents}.get(name, stock)


for key, spec in registry.items():
    server.add_tool(
        adapter(key),
        name=key,
        description=spec.tool.description,
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    )
if __name__ == "__main__":
    server.run(transport="stdio")
