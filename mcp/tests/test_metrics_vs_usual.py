"""The coach's tool for the last week against the usual: who is offered it,
what it asks for, and what its description says. The figures are the
backend's (backend/tests/test_metrics_usual.py); the wording is tested here
because how the coach talks about them is most of the feature."""

import json

import pytest
from fastmcp import Client

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.coaching import load_playbook
from training_mcp.consent import ACTIVITY, BODY, NUTRITION, RECOVERY, TRAINING
from training_mcp.instructions import build
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio

TOOL = "get_metrics_vs_usual"
ANSWER = {"timezone": "UTC", "recent": {}, "usual": {}, "metrics": {"steps": {"status": "not_enough_readings"}}}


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


async def test_it_is_offered_with_recovery_or_activity_only(shares):
    for domain in (RECOVERY, ACTIVITY):
        shares(TRAINING, domain)
        assert TOOL in await _tools()
    shares(TRAINING, BODY, NUTRITION)
    assert TOOL not in await _tools()


async def test_the_answer_comes_back_as_it_is(shares, monkeypatch):
    calls = []

    async def _fake(method, path, **kwargs):
        calls.append((method, path))
        return ANSWER

    monkeypatch.setattr(client, "_request", _fake)
    shares(TRAINING, RECOVERY)
    async with Client(mcp) as session:
        result = await session.call_tool(TOOL, {})
    assert json.loads(result.content[0].text) == ANSWER
    assert calls == [("GET", "/api/health/metrics/usual")]


async def test_the_description_keeps_it_a_description(shares):
    shares(TRAINING, RECOVERY)
    text = " ".join(((await _tools())[TOOL].description or "").split())
    assert "not a readiness score" in text
    assert "not medical information" in text
    assert "change within this one athlete over several days" in text
    assert "do not ask the athlete to record more" in text


def test_the_playbook_points_at_it_and_the_instructions_do_not():
    assert TOOL in load_playbook()["playbook"]
    # Read by every athlete's assistant, whatever is shared.
    assert TOOL not in build("2026-12-22")
