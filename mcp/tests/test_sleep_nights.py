"""The coach's sleep-times tool: who is offered it, what it asks for, and what
its description says. The figures are the backend's
(backend/tests/test_sleep_timing.py)."""

import json

import pytest
from fastmcp import Client

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.consent import ACTIVITY, BODY, NUTRITION, RECOVERY, TRAINING
from training_mcp.instructions import build
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio

TOOL = "get_sleep_nights"
ANSWER = {"timezone": "Europe/Lisbon", "typical": {"status": "not_enough_nights"}, "nights": []}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def shares(monkeypatch):
    def _set(*domains):
        async def _fake():
            return frozenset(domains)

        monkeypatch.setattr(middleware_module, "shared_domains", _fake)
        monkeypatch.setattr(consent_module, "shared_domains", _fake)

    return _set


async def _tools():
    async with Client(mcp) as session:
        return {t.name: t for t in await session.list_tools()}


async def test_it_is_offered_with_recovery_only(shares):
    shares(TRAINING, RECOVERY)
    assert TOOL in await _tools()
    shares(TRAINING, ACTIVITY, BODY, NUTRITION)
    assert TOOL not in await _tools()


async def test_the_window_is_passed_on_and_the_answer_comes_back(shares, monkeypatch):
    calls = []

    async def _fake(method, path, **kwargs):
        calls.append((method, path, kwargs.get("params")))
        return ANSWER

    monkeypatch.setattr(client, "_request", _fake)
    shares(TRAINING, RECOVERY)
    window = {"start_date": "2026-11-01", "end_date": "2026-11-30"}
    async with Client(mcp) as session:
        result = await session.call_tool(TOOL, {})
        await session.call_tool(TOOL, window)
    assert json.loads(result.content[0].text) == ANSWER
    assert calls == [("GET", "/api/health/sleep/nights", {}), ("GET", "/api/health/sleep/nights", window)]


async def test_the_description_says_what_the_times_are(shares):
    shares(TRAINING, RECOVERY)
    text = " ".join(((await _tools())[TOOL].description or "").split())
    assert "no sleep score" in text
    assert "Not when they went to bed" in text
    # The limit: samples carry no zone, so a trip shows home time.
    assert "Check for travel" in text
    assert "the times are UTC" in text


def test_the_instructions_do_not_name_it():
    assert TOOL not in build("2026-12-22")
