"""The schemas of the tools that take a whole workout."""

import json

import pytest
from fastmcp import Client

from training_mcp import middleware as middleware_module
from training_mcp.consent import ALL_DOMAINS
from training_mcp.main import mcp

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def test_no_schema_points_at_a_definition_it_does_not_have(monkeypatch):
    async def _everything():
        return ALL_DOMAINS

    monkeypatch.setattr(middleware_module, "shared_domains", _everything)
    async with Client(mcp) as session:
        for tool in await session.list_tools():
            if "$defs" not in tool.inputSchema:
                assert "#/$defs/" not in json.dumps(tool.inputSchema), tool.name
