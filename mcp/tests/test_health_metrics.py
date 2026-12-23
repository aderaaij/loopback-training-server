"""get_health_metrics: what a long period costs, and what is left out of it."""

import json

import pytest
from fastmcp import Client

from training_mcp import middleware as middleware_module
from training_mcp.consent import ALL_DOMAINS
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def backend(monkeypatch):
    rows = [
        {"date": f"day {n}", "resting_heart_rate": 50, "weight": None, "created_at": "x", "updated_at": "y"}
        for n in range(400)
    ]

    async def _fake(method, path, **kwargs):
        return rows

    async def _everything():
        return ALL_DOMAINS

    monkeypatch.setattr(client, "_request", _fake)
    monkeypatch.setattr(middleware_module, "shared_domains", _everything)


async def test_the_coach_is_told_what_sleep_without_stages_is():
    async with Client(mcp) as session:
        tools = {tool.name: tool for tool in await session.list_tools()}
    text = " ".join(tools["get_health_metrics"].description.split())
    assert "`unspecified` is sleep of which no stage was recorded" in text
    assert "a night with only that is not a night without deep sleep" in text


async def _call(**args):
    async with Client(mcp) as session:
        result = await session.call_tool("get_health_metrics", args)
        return json.loads(result.content[0].text)


async def test_a_row_keeps_everything_about_the_athlete():
    # An empty value stays: null is "not tracked", an absent key "not shared".
    assert (await _call(start_date="2026-01-01", limit=400))[0] == {"date": "day 0", "resting_heart_rate": 50, "weight": None}


async def test_a_long_period_is_bounded_and_can_be_asked_for_in_full():
    rows = (await _call(start_date="2026-01-01"))["items"]
    assert (len(rows), rows[0]["date"]) == (120, "day 0")
    assert len(await _call(start_date="2026-01-01", limit=400)) == 400
