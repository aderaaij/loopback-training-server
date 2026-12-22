"""How the coach is told to write a plan's races.

Plan metadata is free-form JSON. The server reads a race from it
(backend/app/plan_races.py) wherever coaches have written one, but the place
it asks for is a goal of the `goals` list with a `priority`: the text the
coach reads is the only thing that settles that. Until December 2026 the
playbook asked for `goals.race_date`, which turns `goals` into an object and
hides every goal from the app, the dashboard and the plan summary.
"""

import json

import pytest
from fastmcp import Client

from training_mcp import consent as consent_module
from training_mcp import middleware as middleware_module
from training_mcp.coaching import available_goals, load_playbook
from training_mcp.consent import ALL_DOMAINS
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


async def test_create_plan_gives_a_race_goal(descriptions):
    text = (await descriptions())["create_plan"]
    start = text.index("{", text.index("A race is a goal of the list too"))
    goal, _ = json.JSONDecoder().raw_decode(text[start:])
    assert goal["type"] == "race"
    assert goal["priority"] == "A"
    assert len(goal["race_date"]) == 10 and goal["race_date"][4] == "-"
    assert goal["name"]
    assert '"B" is a race on the way' in text
    assert "Keep `goals` a list" in text


async def test_get_plan_describes_the_races(descriptions):
    text = (await descriptions())["get_plan"]
    assert "races: every race the plan names" in text
    assert "{name, date, priority, distance, target_time, target_pace}" in text


async def test_create_plan_says_how_to_write_what_a_race_aims_for(descriptions):
    text = (await descriptions())["create_plan"]
    start = text.index("{", text.index("A race is a goal of the list too"))
    goal, _ = json.JSONDecoder().raw_decode(text[start:])
    assert goal["distance"] == "half_marathon"
    assert goal["target_time"].count(":") == 2
    assert "target_time as H:MM:SS" in text
    assert "target_pace as M:SS per km" in text


async def test_update_plan_says_to_send_the_races_back(descriptions):
    assert "Send the plan's race goals back too" in (await descriptions())["update_plan"]


async def test_no_tool_asks_for_goals_as_an_object(descriptions):
    for name, text in (await descriptions()).items():
        assert "goals.race_date" not in text, name


def test_playbook_writes_a_race_as_a_goal_of_the_list():
    text = " ".join(load_playbook()["playbook"].split())
    assert '{"type": "race", "name": …, "race_date": "YYYY-MM-DD", "priority": "A"}' in text
    assert "Keep `goals` a list" in text
    assert "goals.race_date" not in text


@pytest.mark.parametrize("goal", available_goals())
def test_no_goal_module_asks_for_goals_as_an_object(goal):
    assert "goals.race_date" not in load_playbook(goal=goal)["playbook"]
