"""The coach's training load tool: what it asks of the backend, what it
hands back, and what its description tells the coach.

The backend call is stubbed. The figures themselves are the backend's
(backend/tests/test_training_load.py); here it is the request, the answer
passed through untouched, and the wording, because how the coach talks about
the number is part of the feature.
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

ANSWER = {
    "start_date": "2026-10-19",
    "end_date": "2026-12-10",
    "timezone": "UTC",
    "totals": {
        "load": 6480.0,
        "minutes": 1510.0,
        "workouts": 37,
        "unscored_workouts": 9,
        "unscored_minutes": 410.0,
        "scored_workouts": 28,
        "rated_workouts": 3,
        "estimated_workouts": 25,
        "by_activity": [],
    },
    "comparison": {
        "status": "ok",
        "history_days": 420,
        "recent": {"start_date": "2026-12-03", "end_date": "2026-12-09", "days": 7, "load": 840.0},
        "baseline": {"start_date": "2026-11-05", "end_date": "2026-12-02", "days": 28, "load_per_week": 600.0},
        "ratio": 1.4,
        "change_percent": 40,
        "by_activity": [],
    },
    "weekly": [],
    "daily": [],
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
        return ANSWER

    async def _training_only():
        return frozenset({TRAINING})

    monkeypatch.setattr(client, "_request", _fake)
    monkeypatch.setattr(middleware_module, "shared_domains", _training_only)
    monkeypatch.setattr(consent_module, "shared_domains", _training_only)
    return calls


async def _call(**args):
    async with Client(mcp) as session:
        result = await session.call_tool("get_training_load", args)
        return json.loads(result.content[0].text)


async def _description() -> str:
    async with Client(mcp) as session:
        tools = {t.name: t for t in await session.list_tools()}
    return tools["get_training_load"].description or ""


async def test_it_is_offered_to_an_athlete_sharing_only_training(backend):
    """Workouts and their effort are training data, which is always shared."""
    async with Client(mcp) as session:
        tools = {t.name for t in await session.list_tools()}
    assert "get_training_load" in tools


async def test_it_asks_for_eight_weeks_by_default(backend):
    await _call()
    assert backend == [("GET", "/api/workouts/load", {"weeks": 8})]


async def test_the_window_the_timezone_and_the_daily_series_are_passed_on(backend):
    await _call(weeks=26, end_date="2026-11-30", timezone="Europe/Lisbon", include_daily=False)
    assert backend[-1] == (
        "GET",
        "/api/workouts/load",
        {"weeks": 26, "end_date": "2026-11-30", "timezone": "Europe/Lisbon", "daily": "false"},
    )


async def test_the_backends_answer_comes_back_as_it_is(backend):
    assert await _call() == ANSWER


async def test_a_refusal_from_the_backend_is_reported_not_raised(monkeypatch, backend):
    async def _refuse(method, path, **kwargs):
        raise ValueError("Training API returned 400 for GET /api/workouts/load: unknown IANA timezone: 'Mars'")

    monkeypatch.setattr(client, "_request", _refuse)
    result = await _call(timezone="Mars")
    assert "unknown IANA timezone" in result["error"]


async def test_the_description_says_how_the_figure_is_made(backend):
    text = await _description()
    assert "effort (1-10) times its minutes" in text
    # Which score, and what happens without one.
    assert "own rating" in text and "watch's estimate" in text
    assert "NOT in the load" in text
    assert "unscored_workouts" in text
    # The last week is not inside its own baseline, and today is left out.
    assert "not part of" in text
    assert "today is left out" in text


async def test_the_description_says_when_to_look(backend):
    text = " ".join((await _description()).split())
    for moment in ("before adding volume or intensity", "after a break", "illness", "missed week", "tired"):
        assert moment in text, moment


async def test_the_description_keeps_the_coach_from_calling_it_a_risk_score(backend):
    text = " ".join((await _description()).split())
    assert "NOT a risk score" in text
    assert "contested" in text
    assert "do not predict injury" in text
    assert "not_enough_history" in text and "do not make one up" in text
    # Nothing that reads as a zone to stay inside: no band of ratios.
    for band in ("0.8", "1.3", "1.5", "sweet spot", "danger zone"):
        assert band not in text, band
    # The app's own surfaces decide what the athlete is asked to track.
    assert "Never ask the athlete to start rating" in text


async def test_the_instructions_name_the_tool_for_every_athlete():
    """It is a training tool, so unlike the health tools it belongs in the
    instructions every client reads."""
    text = build("2026-12-10")
    assert "get_training_load" in text
    assert "not a risk score" in text
