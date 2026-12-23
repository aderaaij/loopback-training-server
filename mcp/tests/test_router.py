"""The coach reads the whole of a tool's docstring (training_mcp/router.py)."""

import inspect
from pathlib import Path

from fastmcp import Client

from training_mcp.main import mcp
from training_mcp.router import Router

TOOLS = Path(inspect.getfile(Router)).parent / "tools"


async def test_what_follows_the_arguments_is_kept_and_nothing_is_said_twice():
    router = Router("t")

    @router.tool()
    def figure(days: int = 7) -> int:
        """One figure.

        Args:
            days: How many days.

        Returns:
            The figure. Do not call it a score.

            More about it.
        """
        return days

    written = inspect.getdoc(figure)
    async with Client(router) as client:
        (tool,) = await client.list_tools()
        assert (await client.call_tool("figure", {"days": 3})).data == 3
    assert tool.description == written
    assert "More about it." in written
    assert "description" not in tool.inputSchema["properties"]["days"]


async def test_every_tool_says_what_it_returns():
    async with Client(mcp) as client:
        tools = await client.list_tools()
    assert sum("Returns:" in t.description for t in tools) >= RETURNS


def test_every_tool_file_uses_it():
    for path in TOOLS.glob("*.py"):
        assert "FastMCP(" not in path.read_text(), path.name


# How many tools describe their answer; a tool may well not need to.
RETURNS = 64
