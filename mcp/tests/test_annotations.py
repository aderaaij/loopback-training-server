"""Every tool says what it is: a title, and hints on what calling it can do.

A client decides from the hints what it may run without asking the athlete,
and the protocol's default for a tool that says nothing is "may destroy
things". The lists below are the review: a new tool fails here until it is in
one of them, and a tool that changes kind does until it is moved.
"""

import pytest
from fastmcp import Client

from training_mcp import annotations
from training_mcp import middleware as middleware_module
from training_mcp.consent import ALL_DOMAINS
from training_mcp.main import mcp

pytestmark = pytest.mark.anyio

# Changes nothing.
READS = {
    "calculate_pace",
    "get_best_efforts",
    "get_coaching_playbook",
    "get_device_workouts",
    "get_fuel_history",
    "get_fuel_plan",
    "get_fuel_products",
    "get_health_metrics",
    "get_metrics_vs_usual",
    "get_missed_workouts",
    "get_nutrition",
    "get_nutrition_summary",
    "get_pending_actions",
    "get_pending_workouts",
    "get_plan",
    "get_plan_context",
    "get_plan_return_options",
    "get_plan_schedule",
    "get_plan_summary",
    "get_plan_workouts",
    "get_recent_runs",
    "get_setbacks",
    "get_shoes",
    "get_sleep_nights",
    "get_training_calendar",
    "get_training_load",
    "get_training_summary",
    "get_workout_activities",
    "get_workout_context",
    "get_workout_detail",
    "get_workout_feedback",
    "get_workout_fuel",
    "get_workout_heartrate",
    "get_workout_splits",
    "list_plan_notes",
    "list_plans",
    "list_queued_workouts",
    "validate_plan",
}

# Only ever adds something new.
ADDS = {
    "add_fuel_product",
    "add_shoe",
    "append_plan_note",
    "batch_create_workouts",
    "create_plan",
    "create_workout",
    "log_setback",
}

# Changes a value that can be set back.
SETS = {
    "add_strength_session",
    "assign_shoe",
    "move_strength_session",
    "plan_shoe",
    "update_workout_status",
}

# Can remove or overwrite; the same call again changes nothing further.
REPLACES = {
    "clear_plan_schedule",
    "delete_plan_note",
    "delete_workout",
    "log_setback_status",
    "remove_strength_session",
    "return_to_plan",
    "save_plan_review",
    "save_workout_analysis",
    "set_fuel_plan",
    "set_strength_schedule",
    "update_plan",
    "update_plan_note",
    "update_queued_workout",
    "update_setback",
    "update_shoe",
}

# Can remove or overwrite, and the same call again does it again.
REPLACES_EACH_TIME = {
    "batch_actions",
    "delete_scheduled_workout",
    "edit_scheduled_workout",
    "log_workout_fuel",
}

EXPECTED = {
    **{name: annotations.reads for name in READS},
    **{name: annotations.adds for name in ADDS},
    **{name: annotations.sets for name in SETS},
    **{name: lambda title: annotations.replaces(title, repeatable=True) for name in REPLACES},
    **{name: annotations.replaces for name in REPLACES_EACH_TIME},
}

HOW_TO = """{name} {problem}.
A tool needs two lines for this:
  1. in its file under training_mcp/tools/, a title and the kind of tool it is:
         from training_mcp.annotations import reads
         @some_router.tool(**reads("Title in plain words"))
         @text_result
     with one of reads, adds, sets or replaces; training_mcp/annotations.py says which is which.
  2. its name in the matching list in tests/test_annotations.py:
     READS, ADDS, SETS, REPLACES (repeatable=True) or REPLACES_EACH_TIME."""


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def everything_shared(monkeypatch):
    async def _everything():
        return ALL_DOMAINS

    monkeypatch.setattr(middleware_module, "shared_domains", _everything)


async def _tools():
    async with Client(mcp) as session:
        return {tool.name: tool for tool in await session.list_tools()}


async def test_every_tool_says_what_it_is():
    problems = []
    for name, tool in (await _tools()).items():
        hints = tool.annotations
        if hints is None or not hints.title:
            problems.append(HOW_TO.format(name=name, problem="has no title and hints"))
        elif name not in EXPECTED:
            problems.append(HOW_TO.format(name=name, problem="is in none of the lists of this test"))
        elif hints != EXPECTED[name](hints.title)["annotations"]:
            problems.append(HOW_TO.format(name=name, problem="does not match the list it is in"))
    assert not problems, "\n\n".join(problems)


async def test_the_lists_name_no_tool_that_is_gone():
    assert set(EXPECTED) - set(await _tools()) == set()


async def test_a_title_is_short_and_belongs_to_one_tool():
    tools = await _tools()
    titles = [tool.title for tool in tools.values()]
    assert len(set(titles)) == len(titles)
    for tool in tools.values():
        assert tool.title == tool.annotations.title
        assert 0 < len(tool.title) <= 40, tool.name
        assert tool.title != tool.name


async def test_what_a_read_says():
    hints = (await _tools())["get_recent_runs"].annotations
    assert (hints.readOnlyHint, hints.destructiveHint, hints.openWorldHint) == (True, False, False)


async def test_what_a_delete_says():
    hints = (await _tools())["delete_workout"].annotations
    assert (hints.readOnlyHint, hints.destructiveHint, hints.openWorldHint) == (False, True, False)
