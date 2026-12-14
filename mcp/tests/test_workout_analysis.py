"""The coach's analysis of a run: saving it on the run, and reading it back.

The backend call is stubbed; what is under test is what the tool asks of the
backend, what it hands back, and that the guidance which makes an assistant
use it is where an assistant reads it.
"""

import json

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.consent import TRAINING
from training_mcp.instructions import build
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio

WORKOUT = "cccccccc-0000-0000-0000-000000000001"
SUMMARY = "You held all three tempo blocks within a few seconds of each other.\n\n- **Pacing:** even"
SAVED = {
    "headline": "Even tempo, strong finish",
    "summary": SUMMARY,
    "created_at": "2026-12-10T09:00:00Z",
    "updated_at": "2026-12-10T09:00:00Z",
}
CONTEXT = {
    "workout_id": WORKOUT,
    "plan_workout_id": None,
    "plan_link_manual": False,
    "queue_item": None,
    "plan": None,
    "feedback": None,
    "plan_deviation": None,
    "analysis": SAVED,
}
RUNS = [{"id": WORKOUT, "activity_type": "running", "has_analysis": True}]


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def backend(monkeypatch):
    """Stub the backend and record what was asked of it."""
    calls: list[tuple[str, str, dict]] = []

    async def _fake(method, path, **kwargs):
        calls.append((method, path, kwargs.get("params") or kwargs.get("json") or {}))
        if method == "PUT":
            return SAVED
        return RUNS if path == "/api/workouts" else CONTEXT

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


async def _tools():
    async with Client(mcp) as session:
        return {t.name: t for t in await session.list_tools()}


async def test_it_is_offered_to_an_athlete_sharing_only_training(backend):
    """It is the coach's text about a workout, and workouts are always shared."""
    assert "save_workout_analysis" in await _tools()


async def test_an_analysis_is_saved_on_the_workout(backend):
    result = await _call(
        "save_workout_analysis", workout_id=WORKOUT, summary=SUMMARY, headline="Even tempo, strong finish"
    )
    assert backend == [
        ("PUT", f"/api/workouts/{WORKOUT}/analysis", {"summary": SUMMARY, "headline": "Even tempo, strong finish"})
    ]
    assert result == SAVED


async def test_a_headline_left_out_is_not_sent(backend):
    await _call("save_workout_analysis", workout_id=WORKOUT, summary=SUMMARY)
    assert backend[-1] == ("PUT", f"/api/workouts/{WORKOUT}/analysis", {"summary": SUMMARY})


async def test_text_past_the_limits_never_reaches_the_backend(backend):
    for args in (
        {"summary": "x" * 6001},
        {"summary": ""},
        {"summary": SUMMARY, "headline": "h" * 141},
    ):
        with pytest.raises(ToolError):
            await _call("save_workout_analysis", workout_id=WORKOUT, **args)
    assert backend == []


async def test_a_refusal_from_the_backend_comes_back_as_an_error(monkeypatch, backend):
    async def _refuse(method, path, **kwargs):
        raise ValueError(f"Resource not found: {path}")

    monkeypatch.setattr(client, "_request", _refuse)
    result = await _call("save_workout_analysis", workout_id=WORKOUT, summary=SUMMARY)
    assert result == {"error": f"Resource not found: /api/workouts/{WORKOUT}/analysis"}


async def test_a_later_conversation_reads_it_back(backend):
    context = await _call("get_workout_context", workout_id=WORKOUT)
    assert backend[-1] == ("GET", f"/api/workouts/{WORKOUT}/context", {})
    assert context["analysis"] == SAVED


async def test_the_list_of_runs_says_which_have_one(backend):
    assert (await _call("get_recent_runs"))[0]["has_analysis"] is True


async def test_the_guidance_is_where_an_assistant_reads_it(backend):
    """The description is what makes an assistant save one without being
    asked, write it for the athlete, and keep to what the app can show."""
    tools = await _tools()

    # Line breaks in the description fall where the source wraps.
    save = " ".join((tools["save_workout_analysis"].description or "").split())
    for needed in (
        "WITHOUT BEING ASKED",
        "second person",
        "60 to 200 words",
        "one thing to take into the next session",
        "REPLACES",
        '"- "',
        "No headings, tables, links or images",
        "Do NOT save for a quick look",
        "has_analysis",
    ):
        assert needed in save, needed
    schema = tools["save_workout_analysis"].inputSchema["properties"]
    assert schema["summary"]["maxLength"] == 6000
    assert tools["save_workout_analysis"].inputSchema["required"] == ["workout_id", "summary"]

    assert "analysis:" in (tools["get_workout_context"].description or "")
    assert "has_analysis:" in (tools["get_recent_runs"].description or "")

    text = build("2026-12-10")
    assert "save_workout_analysis" in text
    assert "get_workout_context" in text
