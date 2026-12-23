"""Calls that are slightly wrong, or that go wrong on the way.

What a model gets back has to let it put the call right, and must never read
as success when it was not. The backend is a stand-in at the HTTP level, so
the client's own reading of an answer is part of what is tested.
"""

import json

import httpx
import pytest
from fastmcp import Client

from training_mcp import middleware as middleware_module
from training_mcp.consent import ALL_DOMAINS
from training_mcp.main import mcp
from training_mcp.schemas import _validate_iso_datetime
from training_mcp.services import api_client

pytestmark = pytest.mark.anyio

WORKOUT = "11111111-1111-1111-1111-111111111111"
BLOCKS = [
    {"iterations": 1, "steps": [{"purpose": "work", "goal": {"type": "distance", "value": 5, "unit": "kilometers"}}]}
]
SESSION = {"display_name": "Easy", "activity_type": "running", "location": "outdoor", "blocks": BLOCKS}


@pytest.fixture
def anyio_backend():
    return "asyncio"


class Backend:
    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.answer = lambda request: httpx.Response(200, json=[])

    def __call__(self, request):
        self.requests.append(request)
        return self.answer(request)


@pytest.fixture
def backend(monkeypatch):
    stand_in = Backend()
    real = httpx.AsyncClient

    async def _everything():
        return ALL_DOMAINS

    monkeypatch.setattr(
        api_client.httpx, "AsyncClient", lambda **kwargs: real(transport=httpx.MockTransport(stand_in), **kwargs)
    )
    monkeypatch.setattr(api_client.client, "resolve_auth", lambda: "Bearer tapi_test")
    monkeypatch.setattr(middleware_module, "shared_domains", _everything)
    return stand_in


async def _call(tool, **args):
    async with Client(mcp) as session:
        result = await session.call_tool(tool, args, raise_on_error=False)
        text = result.content[0].text
        return text if result.is_error else json.loads(text)


# ── a session's date and time ──


@pytest.mark.parametrize("good", ["2026-12-29T07:00:00Z", "2026-12-29T07:00:00+01:00", "2026-12-29T07:00:00-08:00"])
def test_a_time_the_phone_reads_is_stored_as_written(good):
    assert _validate_iso_datetime(good) == good


@pytest.mark.parametrize(
    ("written", "stored"),
    [
        ("2026-12-29T07:00+01:00", "2026-12-29T07:00:00+01:00"),
        ("2026-12-29 07:00:00+01:00", "2026-12-29T07:00:00+01:00"),
        ("2026-12-29T07:00:00.000Z", "2026-12-29T07:00:00+00:00"),
        ("20261229T070000Z", "2026-12-29T07:00:00+00:00"),
    ],
)
def test_the_same_moment_spelled_differently_is_respelled(written, stored):
    assert _validate_iso_datetime(written) == stored


# The phone decodes its queue as one list: one of these in it and no session
# reaches the watch any more.
@pytest.mark.parametrize("bad", ["2026-12-29T07:00:00", "2026-12-29", "next tuesday"])
@pytest.mark.parametrize("tool", ["create_workout", "edit_scheduled_workout"])
async def test_a_time_the_phone_cannot_read_is_refused(backend, tool, bad):
    ids = {"workout_id": WORKOUT} if tool == "edit_scheduled_workout" else {}
    error = await _call(tool, scheduled_date=bad, **ids, **SESSION)
    assert "2026-03-18T07:00:00+01:00" in error
    assert backend.requests == []


# ── answers and the lack of one ──


async def test_a_404_says_what_was_not_found(backend):
    backend.answer = lambda r: httpx.Response(404, json={"detail": "Nothing is scheduled on 2026-12-24"})
    result = await _call("move_strength_session", plan_id=WORKOUT, date="2026-12-24", to_date="2026-12-26")
    assert "Nothing is scheduled on 2026-12-24" in result["error"]


def _raise(error):
    def answer(request):
        raise error

    return answer


async def test_a_timeout_is_not_an_empty_error(backend):
    backend.answer = _raise(httpx.ReadTimeout(""))
    assert "did not answer" in (await _call("get_shoes"))["error"]


@pytest.mark.parametrize("error", [httpx.ReadTimeout(""), httpx.ReadError("")])
async def test_a_change_without_an_answer_may_have_happened(backend, error):
    backend.answer = _raise(error)
    result = await _call("add_shoe", name="Pegasus")
    assert "may or may not have been saved" in result["error"]


async def test_a_server_that_is_not_there_changed_nothing(backend):
    backend.answer = _raise(httpx.ConnectError("refused"))
    assert "nothing was read or changed" in (await _call("add_shoe", name="Pegasus"))["error"]


@pytest.mark.parametrize("bent", ["", "../plans", "../queue?x=", f"{WORKOUT}/", f" {WORKOUT}"])
@pytest.mark.parametrize("tool", ["get_workout_detail", "delete_workout"])
async def test_an_id_does_not_lead_to_another_address(backend, tool, bent):
    result = await _call(tool, workout_id=bent)
    assert "No request was made" in result["error"]
    assert backend.requests == []


# ── half done ──


async def test_fuel_that_was_partly_logged_says_how_far_it_got(backend):
    def answer(request):
        if json.loads(request.content).get("kind") is None:
            return httpx.Response(422, json={"detail": "An entry needs a productId, or a name and a kind"})
        return httpx.Response(201, json={"entries": []})

    backend.answer = answer
    entries = [{"name": "Gel", "kind": "gel"}, {"name": "Bar"}, {"name": "Water", "kind": "drink"}]
    result = await _call("log_workout_fuel", workout_id=WORKOUT, entries=entries)
    assert result["logged"] == 1
    assert "Entry 2 of 3" in result["error"] and "a name and a kind" in result["error"]
    assert "from entry 2 on" in result["next"]
    assert len(backend.requests) == 2


@pytest.mark.parametrize(("status", "noted"), [("pending", False), ("fetched", True), ("synced", True)])
async def test_changing_a_session_the_phone_has_says_the_watch_does_not_follow(backend, status, noted):
    item = {"id": WORKOUT, "status": status, "workout_data": {"displayName": "Easy"}}
    backend.answer = lambda r: httpx.Response(200, json=[item] if r.method == "GET" else item)
    result = await _call("update_queued_workout", item_id=WORKOUT.upper(), display_name="Easier")
    assert ("watch_note" in result) is noted


# ── a value that means something else ──


@pytest.mark.parametrize(
    ("written", "asked"),
    [
        ("Running", "running"),
        ("run", "running"),
        ("strength", "traditionalStrength"),
        ("traditional_strength", "traditionalStrength"),
        ("Hiit", "hiit"),
        ("padel", "padel"),
    ],
)
async def test_an_activity_is_asked_for_by_the_name_workouts_carry(backend, written, asked):
    await _call("get_recent_runs", activity_type=written)
    assert backend.requests[0].url.params["activity_type"] == asked


@pytest.mark.parametrize("args", [{"race": "half_marathon", "time": "1:45"}, {"distance_m": 5000, "time": 25}])
async def test_a_time_without_its_hours_or_minutes_is_not_a_pace(args):
    assert "1:45:00" in (await _call("calculate_pace", **args))["error"]
