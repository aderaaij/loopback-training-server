"""get_workout_activities: the steps of a session, planned against run. The
backend call is stubbed; what the join does is tested in the backend."""

import json

import pytest
from fastmcp import Client

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.consent import TRAINING
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio

RUN = "aaaaaaaa-0000-0000-0000-000000000001"
REP = {
    "role": "work", "block": 1, "repeat": 3, "repeats": 6,
    "goal": {"type": "distance", "value": 800.0},
    "target": {"type": "speed", "min": 3.226, "max": 3.39, "zone": None, "pace_fast": 295.0, "pace_slow": 309.6},
    "state": "done", "distance": 803.0, "duration": 251.0, "pace": 312.6, "average_heart_rate": 168,
    "in_target": False, "off_target": "slower",
}
EASY = {**REP, "role": "recovery", "target": None, "pace": None, "in_target": None, "off_target": None}
ANSWER = {"workout_id": RUN, "matched": True, "reason": None, "session_id": RUN, "session_name": "6 x 800 m",
          "steps": [REP, EASY]}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def backend(monkeypatch):
    calls: list[tuple[str, str]] = []

    async def _fake(method, path, **kwargs):
        calls.append((method, path))
        return json.loads(json.dumps(ANSWER))

    async def _training_only():
        return frozenset({TRAINING})

    monkeypatch.setattr(client, "_request", _fake)
    monkeypatch.setattr(middleware_module, "shared_domains", _training_only)
    monkeypatch.setattr(consent_module, "shared_domains", _training_only)
    return calls


async def _call(tool: str, **args):
    async with Client(mcp) as session:
        result = await session.call_tool(tool, args)
        assert result.structured_content is None
        return json.loads(result.content[0].text)


async def test_paces_and_targets_come_back_written_out(backend):
    answer = await _call("get_workout_activities", workout_id=RUN)
    assert backend[-1] == ("GET", f"/api/workouts/{RUN}/steps")
    rep, easy = answer["steps"]
    assert (rep["pace_per_km"], rep["pace_per_mile"]) == ("5:13", "8:23")
    assert (rep["target"]["pace_per_km"], rep["target"]["pace_per_mile"]) == ("4:55-5:10", "7:55-8:18")
    assert (rep["in_target"], rep["off_target"], rep["pace"]) == (False, "slower", 312.6)
    assert easy == EASY
    assert answer["matched"] is True


async def test_the_description_says_how_far_to_trust_it(backend):
    async with Client(mcp) as session:
        tools = {t.name: t for t in await session.list_tools()}
    described = " ".join(tools["get_workout_activities"].description.split())
    for said in (
        "did I hit the reps?",
        "GPS and is noisy",
        "no verdict on the whole run",
        "Do not work out yourself which step was which",
        "session_changed",
        "cut short, not hit",
        "under 5 minutes",
    ):
        assert said in described
    # The watch's own numbering, once explained here the wrong way round.
    assert "KeyPath" not in described


async def test_a_backend_error_is_reported_not_raised(monkeypatch, backend):
    async def _down(method, path, **kwargs):
        raise ValueError("Training API returned 500: boom")

    monkeypatch.setattr(client, "_request", _down)
    assert "boom" in (await _call("get_workout_activities", workout_id=RUN))["error"]
