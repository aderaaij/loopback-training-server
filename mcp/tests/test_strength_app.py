"""The athlete's strength app, as the coach hears of it.

Which app an athlete logs strength in (if any) is theirs to say, and the
coach is told in get_plan_context (`strength_app`, `strength_hint`). So no
tool tells every coach that strength means one app, and the tools that need
the app's specifics point at the hint. The backend call is stubbed; what is
under test is the text an assistant reads and that the new fields reach it.
"""

import json

import pytest
from fastmcp import Client

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.coaching import load_playbook
from training_mcp.consent import ALL_DOMAINS
from training_mcp.instructions import build
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio

WORKOUT = "cccccccc-0000-0000-0000-000000000002"
PLAN = "bbbbbbbb-0000-0000-0000-000000000002"
CONTEXT = {
    "workout_id": WORKOUT,
    "plan_workout_id": None,
    "plan_link_manual": False,
    "queue_item": None,
    "plan": None,
    "feedback": None,
    "plan_deviation": None,
    "analysis": None,
    "strength_app_workout": {
        "app": "hevy",
        "workout_id": "0A1B2C3D-0000-4000-8000-000000000001",
        "title": "Lower body",
    },
    "strength_sessions": [
        {"plan_id": PLAN, "plan_name": "Gym block", "date": "2026-07-21", "title": "Lower", "routine_id": "routine-a"}
    ],
}
PLAN_CONTEXT = {
    "plan": None,
    "notes": [],
    "strength_app": "hevy",
    "strength_hint": "This athlete logs strength in Hevy.",
}

# Where naming Hevy is a fact, not a claim about this athlete: what a source
# id means, and a value strength_app can take.
_MAY_NAME_HEVY = {"get_recent_runs", "get_training_load", "get_plan_context"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def backend(monkeypatch):
    """Stub the backend, with every domain shared so every tool is listed."""
    calls: list[tuple[str, str]] = []

    async def _fake(method, path, **kwargs):
        calls.append((method, path))
        return PLAN_CONTEXT if path == "/api/plan-notes/context" else CONTEXT

    async def _everything():
        return ALL_DOMAINS

    monkeypatch.setattr(client, "_request", _fake)
    monkeypatch.setattr(middleware_module, "shared_domains", _everything)
    monkeypatch.setattr(consent_module, "shared_domains", _everything)
    return calls


async def _tools():
    async with Client(mcp) as session:
        return {t.name: t for t in await session.list_tools()}


async def _call(tool: str, **args):
    async with Client(mcp) as session:
        result = await session.call_tool(tool, args)
        return json.loads(result.content[0].text)


def _text(tool) -> str:
    """What an assistant reads of a tool: its description and its input
    schema, with the line breaks of the source taken out."""
    return " ".join(((tool.description or "") + " " + json.dumps(tool.inputSchema)).split())


async def test_no_tool_tells_every_coach_that_strength_means_hevy(backend):
    tools = await _tools()
    assert len(tools) > 50
    for name, tool in tools.items():
        text = _text(tool)
        assert "hevy-mcp" not in text.lower(), name
        if name not in _MAY_NAME_HEVY:
            assert "hevy" not in text.lower(), name

    for goal in (None, "5k", "marathon"):
        assert "hevy" not in load_playbook(goal)["playbook"].lower(), goal
    assert "hevy" not in build("2026-12-17").lower()


async def test_the_strength_tools_point_at_the_hint(backend):
    tools = await _tools()
    for name in ("set_strength_schedule", "add_strength_session"):
        text = _text(tools[name])
        assert "strength_hint" in text, name
        assert "athlete's strength app" in text, name
    assert "athlete's strength app" in _text(tools["get_plan"])

    context = _text(tools["get_plan_context"])
    assert "strength_app:" in context
    assert "strength_hint:" in context


async def test_get_workout_context_explains_a_strength_workout(backend):
    text = _text((await _tools())["get_workout_context"])
    for needed in (
        "strength_app_workout:",
        "strength_sessions:",
        "the first strength workout of that day",
        "A strength workout never fulfils a queued session",
        "start and end are this workout's",
    ):
        assert needed in text, needed
    # A strength workout with no queued session is not "an unplanned run".
    assert "means an unplanned run" not in text


async def test_save_workout_analysis_says_what_a_strength_analysis_is_about(backend):
    text = _text((await _tools())["save_workout_analysis"])
    assert "A strength workout gets one the same way" in text
    assert "Never write sets or weights you did not read or hear" in text
    assert "one thing to take into the next session" in text


async def test_the_new_fields_reach_the_coach(backend):
    assert await _call("get_workout_context", workout_id=WORKOUT) == CONTEXT
    assert backend[-1] == ("GET", f"/api/workouts/{WORKOUT}/context")

    context = await _call("get_plan_context")
    assert (context["strength_app"], context["strength_hint"]) == ("hevy", "This athlete logs strength in Hevy.")
