"""The coach reads the whole of a tool's docstring (training_mcp/router.py)."""

import asyncio
import inspect
import sys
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


async def test_every_tool_of_the_coach_is_described_in_whole():
    """Also one registered on the main server, or on a plain FastMCP."""
    ours = [m for name, m in sys.modules.items() if name.startswith("training_mcp")]
    tools = await mcp.list_tools()
    assert tools
    for tool in tools:
        fn = next(getattr(m, tool.name) for m in ours if hasattr(m, tool.name))
        assert tool.description == inspect.getdoc(fn), tool.name


def test_one_decorator_used_twice_describes_each_function():
    router = Router("t")
    register = router.tool()

    def one() -> int:
        """One."""

    def two() -> int:
        """Two."""

    register(one)
    register(two)
    assert (one.__doc__, two.__doc__) == ("One.", "Two.")
    assert {t.name: t.description for t in asyncio.run(router.list_tools())} == {"one": "One.", "two": "Two."}


def test_every_tool_file_uses_it():
    for path in TOOLS.glob("*.py"):
        assert "FastMCP(" not in path.read_text(), path.name
