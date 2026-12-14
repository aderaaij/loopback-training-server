"""The coach's best-efforts tool: what it asks of the backend, and what it
hands the model.

The backend call is stubbed. Under test: the tool is offered whatever the
athlete shares (workouts always are), its arguments reach the backend as
they were given, and the times and paces come back written out so the model
quotes them instead of converting seconds itself.
"""

import json

import pytest
from fastmcp import Client

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.consent import TRAINING
from training_mcp.instructions import build
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio

RUN = {"id": "aaaaaaaa-0000-0000-0000-000000000001", "start_date": "2026-10-02T06:40:12Z", "title": None,
       "total_distance": 8013.3}
FIVE = {"time": 1600.4, "pace": 320.1, "start_distance": 1000.0, "started_at": "2026-10-02T06:46:02Z", "runs": 7,
        "workout": RUN}
ANSWER = {
    "activity_type": "running",
    "window": {"start_after": "2026-09-11T00:00:00Z", "start_before": None},
    "runs": 40,
    "runs_with_splits": 38,
    "recent_runs": 12,
    "recent_runs_with_splits": 12,
    "efforts": [
        {"distance": "5k", "distance_m": 5000.0, "all_time": dict(FIVE), "recent": dict(FIVE), "new_best": True,
         "improved_by": 12.0},
        {"distance": "half_marathon", "distance_m": 21097.5, "all_time": {**FIVE, "time": 6329.3, "pace": 300.0},
         "recent": None, "new_best": False, "improved_by": None},
        {"distance": "marathon", "distance_m": 42195.0, "all_time": None, "recent": None, "new_best": False,
         "improved_by": None},
    ],
}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def backend(monkeypatch):
    """Stub the backend and record what was asked of it."""
    calls: list[tuple[str, str, dict]] = []

    async def _fake(method, path, **kwargs):
        calls.append((method, path, kwargs.get("params") or {}))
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
        return json.loads(result.content[0].text)


async def test_it_is_offered_to_an_athlete_sharing_only_training(backend):
    async with Client(mcp) as session:
        tools = {t.name: t for t in await session.list_tools()}
    assert "get_best_efforts" in tools
    # The limits the coach has to know are on the tool itself.
    described = tools["get_best_efforts"].description
    for said in ("not a prediction", "kilometre splits", "units", "new_best"):
        assert said in described
    assert "get_best_efforts" in build("2026-12-10")


async def test_the_default_is_running_over_ninety_days(backend):
    await _call("get_best_efforts")
    assert backend[-1] == ("GET", "/api/workouts/best-efforts", {"activity_type": "running", "days": 90})


async def test_the_window_is_passed_on_as_given(backend):
    await _call("get_best_efforts", days=30, start_before="2026-06-30T23:59:59", activity_type="walking")
    assert backend[-1] == (
        "GET",
        "/api/workouts/best-efforts",
        {"activity_type": "walking", "days": 30, "start_before": "2026-06-30T23:59:59"},
    )
    await _call("get_best_efforts", start_after="2026-01-01T00:00:00")
    assert backend[-1][2]["start_after"] == "2026-01-01T00:00:00"


async def test_times_and_paces_come_back_written_out(backend):
    answer = await _call("get_best_efforts")
    five, half, marathon = answer["efforts"]
    assert five["recent"]["time_text"] == "26:40"
    assert five["recent"]["pace_per_km"] == "5:20"
    assert five["recent"]["pace_per_mile"] == "8:35"
    assert half["all_time"]["time_text"] == "1:45:29"
    assert half["all_time"]["pace_per_km"] == "5:00"
    # The figures themselves are untouched, and so is everything else.
    assert five["recent"]["time"] == 1600.4 and five["recent"]["workout"] == RUN
    assert (five["new_best"], five["improved_by"]) == (True, 12.0)
    assert half["recent"] is None and marathon["all_time"] is None
    assert answer["runs_with_splits"] == 38


async def test_a_backend_error_is_reported_not_raised(monkeypatch, backend):
    async def _down(method, path, **kwargs):
        raise ValueError("Training API returned 500 for GET /api/workouts/best-efforts: boom")

    monkeypatch.setattr(client, "_request", _down)
    assert "boom" in (await _call("get_best_efforts"))["error"]
