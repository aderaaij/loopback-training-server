"""How the coach is told to number a plan's weeks.

Plan metadata is free-form JSON that the coach writes and the app and the
dashboard read. The server checks none of it, so the only place the numbering
is settled is the text the coach reads: the plan tools' descriptions, the
playbook and the instructions. These tests hold that text to one convention
(weeks count from 1, week 1 begins on the plan's start date) and hold the
examples to it.
"""

import json

import pytest
from fastmcp import Client

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.coaching import available_goals, load_playbook
from training_mcp.consent import ALL_DOMAINS
from training_mcp.instructions import build
from training_mcp.main import mcp

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def descriptions(monkeypatch):
    """Every tool's description, as an athlete who shares everything gets them."""

    async def _everything():
        return frozenset(ALL_DOMAINS)

    monkeypatch.setattr(middleware_module, "shared_domains", _everything)
    monkeypatch.setattr(consent_module, "shared_domains", _everything)

    async def _load():
        async with Client(mcp) as session:
            return {t.name: " ".join((t.description or "").split()) for t in await session.list_tools()}

    return _load


def _example(description: str) -> dict:
    """The JSON object a description gives as its example."""
    start = description.index("{", description.index("Example"))
    obj, _ = json.JSONDecoder().raw_decode(description[start:])
    return obj


async def test_create_plan_states_the_numbering(descriptions):
    text = (await descriptions())["create_plan"]
    assert "Week numbers are 1-based" in text
    assert "week 1 is the plan's first week" in text
    assert "begin on start_date" in text
    assert "There is no week 0" in text
    # Both places a week number is written.
    assert "`weeks`" in text and "`by_week`" in text


async def test_create_plan_example_follows_the_numbering(descriptions):
    metadata = _example((await descriptions())["create_plan"])
    weeks = [week for phase in metadata["phases"] for week in phase["weeks"]]
    # From week 1 to the last without a gap or a week named twice.
    assert weeks == list(range(1, len(weeks) + 1))
    by_week = [goal["by_week"] for goal in metadata["goals"] if "by_week" in goal]
    assert by_week and all(1 <= week <= weeks[-1] for week in by_week)


async def test_update_plan_says_to_leave_a_plan_that_counts_from_zero(descriptions):
    text = (await descriptions())["update_plan"]
    assert "1-based" in text
    assert "week 0" in text
    assert "keep the numbering the plan already has" in text
    assert "never mix the two in one plan" in text


async def test_get_plan_says_how_to_read_both_numberings(descriptions):
    text = (await descriptions())["get_plan"]
    assert "1-based" in text
    assert "week 0 in its phases" in text
    assert "one lower" in text


async def test_validate_plan_separates_calendar_weeks_from_plan_weeks(descriptions):
    text = (await descriptions())["validate_plan"]
    assert "Monday (YYYY-MM-DD) of a calendar week" in text
    assert "not the plan's week numbers" in text


async def test_no_tool_gives_an_example_that_starts_at_week_zero(descriptions):
    for name, text in (await descriptions()).items():
        assert '"weeks": [0' not in text, name
        assert '"by_week": 0' not in text, name


def test_playbook_numbers_plan_weeks_from_one():
    text = " ".join(load_playbook()["playbook"].split())
    assert "Plan weeks are numbered from 1" in text
    assert "there is no week 0" in text


@pytest.mark.parametrize("goal", available_goals())
def test_no_goal_module_speaks_of_a_week_zero(goal):
    text = load_playbook(goal=goal)["playbook"].lower()
    assert "week 0" not in text.replace("no week 0", "")


def test_instructions_number_plan_weeks_from_one():
    text = " ".join(build("2026-12-10").split())
    assert "Week numbers in the metadata are 1-based" in text
    assert "week 1 is the plan's first week" in text
