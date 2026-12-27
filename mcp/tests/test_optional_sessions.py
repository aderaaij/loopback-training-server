"""A session the athlete may leave out: what the coach's tools send for it and
what they tell the coach. The backend calls are stubbed; what the flag does
is tested in the backend."""

import json

import pytest
from fastmcp import Client

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.consent import TRAINING
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio

ITEM = "aaaaaaaa-0000-0000-0000-000000000001"
BLOCKS = [{"iterations": 1, "steps": [{"purpose": "work", "goal": {"type": "distance", "value": 5000, "unit": "meters"}}]}]
RUN = {
    "activity_type": "running", "display_name": "Easy 5K", "location": "outdoor",
    "scheduled_date": "2027-01-10T09:00:00+00:00", "blocks": BLOCKS,
}
COMPOSITION = {
    "displayName": "Easy 5K", "activityType": "running", "location": "outdoor",
    "scheduledDate": "2027-01-10T09:00:00+00:00", "blocks": BLOCKS,
}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def backend(monkeypatch):
    """Records every request; a queue list holds the one session."""
    calls: list[tuple[str, str, dict | list | None]] = []

    async def _fake(method, path, **kwargs):
        calls.append((method, path, kwargs.get("json")))
        if method == "GET":
            return [{"id": ITEM, "status": "synced", "workout_data": dict(COMPOSITION)}]
        return {"id": ITEM, "status": "synced", "optional": True}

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


async def test_a_workout_is_optional_only_when_the_coach_says_so(backend):
    await _call("create_workout", **RUN)
    await _call("create_workout", **RUN, optional=True)
    (_, _, plain), (_, _, extra) = backend
    assert "optional" not in plain
    assert extra["optional"] is True


async def test_a_batch_marks_each_session_by_itself(backend):
    await _call("batch_create_workouts", workouts=[
        {"activityType": "running", "title": "Long", "workoutData": COMPOSITION},
        {"activityType": "running", "title": "Bonus", "optional": True, "workoutData": COMPOSITION},
    ])
    (method, path, sent), = backend
    assert (method, path) == ("POST", "/api/queue/batch")
    assert [(s["title"], s.get("optional")) for s in sent] == [("Long", None), ("Bonus", True)]


async def test_it_is_changed_without_touching_the_steps(backend):
    """On a session the watch already has, too: the flag is not on the watch,
    so there is no composition to send and no note about the watch."""
    answer = await _call("update_queued_workout", item_id=ITEM, optional=True)
    assert backend[-1] == ("PATCH", f"/api/queue/{ITEM}", {"optional": True})
    assert "watch_note" not in answer

    await _call("update_queued_workout", item_id=ITEM, optional=False)
    assert backend[-1] == ("PATCH", f"/api/queue/{ITEM}", {"optional": False})


async def test_another_change_says_nothing_of_it(backend):
    await _call("update_queued_workout", item_id=ITEM, description="Keep it easy")
    assert backend[-1] == ("PATCH", f"/api/queue/{ITEM}", {"description": "Keep it easy"})


async def test_the_coach_is_told_what_optional_means(backend):
    async with Client(mcp) as session:
        tools = {t.name: t for t in await session.list_tools()}
    described = " ".join(tools["create_workout"].description.split())
    for said in ("may leave out", "not a missed session", "works without it"):
        assert said in described
    for tool in ("update_queued_workout", "batch_create_workouts", "get_missed_workouts", "get_plan_workouts",
                 "get_training_calendar", "get_device_workouts", "list_queued_workouts"):
        assert "optional" in tools[tool].description, tool
    assert "optional" in tools["create_workout"].inputSchema["properties"]
    assert "optional" in tools["update_queued_workout"].inputSchema["properties"]
