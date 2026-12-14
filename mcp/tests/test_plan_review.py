"""Looking back on a plan: reading its summary, and saving the review.

The backend call is stubbed; what is under test is what the tools ask of the
backend, what they hand back, and that the guidance which makes an assistant
use them is where an assistant reads it.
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

PLAN = "dddddddd-0000-0000-0000-000000000001"
SUMMARY = "You built from 13 km to 20 km a week and held it.\n\n- **What worked:** three runs a week"
HEADLINE = "A steady build, one week lost to a cold"
SAVED = {
    "headline": HEADLINE,
    "summary": SUMMARY,
    "goal_outcomes": [{"position": 2, "outcome": "partly", "note": "Two of four Thursdays."}],
    "created_at": "2026-12-12T09:00:00Z",
    "updated_at": "2026-12-12T09:00:00Z",
}
FIGURES = {
    "plan_id": PLAN,
    "weeks": [{"week": 1, "distance": 13000.0}],
    "goals": [{"position": 1, "type": "weekly_volume", "measured": {"actual": 20.0, "met": True, "week": 2}}],
    "review": SAVED,
}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def backend(monkeypatch):
    """Stub the backend and record what was asked of it."""
    calls: list[tuple[str, str, dict]] = []

    async def _fake(method, path, **kwargs):
        calls.append((method, path, kwargs.get("params") or kwargs.get("json") or {}))
        return SAVED if method == "PUT" else FIGURES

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


async def test_both_are_offered_to_an_athlete_sharing_only_training(backend):
    """A plan and the coach's text about it are training data, which is
    always shared. What such an athlete withholds is left out of the
    summary by the backend, not by hiding the tool."""
    assert {"get_plan_summary", "save_plan_review"} <= set(await _tools())


async def test_the_summary_is_read_from_the_plan(backend):
    assert await _call("get_plan_summary", plan_id=PLAN) == FIGURES
    assert backend == [("GET", f"/api/plans/{PLAN}/summary", {})]


async def test_a_review_is_saved_on_the_plan(backend):
    result = await _call(
        "save_plan_review",
        plan_id=PLAN,
        summary=SUMMARY,
        headline=HEADLINE,
        goal_outcomes=[
            {"position": 2, "outcome": "partly", "note": " Two of four Thursdays. "},
            {"position": 3, "outcome": "met"},
        ],
    )
    assert backend == [
        (
            "PUT",
            f"/api/plans/{PLAN}/review",
            {
                "summary": SUMMARY,
                "headline": HEADLINE,
                "goal_outcomes": [
                    {"position": 2, "outcome": "partly", "note": "Two of four Thursdays."},
                    {"position": 3, "outcome": "met"},
                ],
            },
        )
    ]
    assert result == SAVED


async def test_what_is_left_out_is_not_sent(backend):
    await _call("save_plan_review", plan_id=PLAN, summary=SUMMARY)
    assert backend[-1] == ("PUT", f"/api/plans/{PLAN}/review", {"summary": SUMMARY})
    await _call("save_plan_review", plan_id=PLAN, summary=SUMMARY, goal_outcomes=[])
    assert backend[-1] == ("PUT", f"/api/plans/{PLAN}/review", {"summary": SUMMARY})


async def test_outcomes_sent_as_a_string_are_still_read(backend):
    """Some clients hand a list argument over as the JSON text of it."""
    await _call(
        "save_plan_review", plan_id=PLAN, summary=SUMMARY, goal_outcomes='[{"position": 1, "outcome": "missed"}]'
    )
    assert backend[-1][2]["goal_outcomes"] == [{"position": 1, "outcome": "missed"}]


async def test_what_cannot_be_saved_never_reaches_the_backend(backend):
    for args in (
        {"summary": "x" * 6001},
        {"summary": ""},
        {"summary": SUMMARY, "headline": "h" * 141},
        {"summary": SUMMARY, "goal_outcomes": [{"position": 1, "outcome": "smashed it"}]},
        {"summary": SUMMARY, "goal_outcomes": [{"position": 0, "outcome": "met"}]},
        {"summary": SUMMARY, "goal_outcomes": [{"position": 1, "outcome": "met", "note": "n" * 281}]},
    ):
        with pytest.raises(ToolError):
            await _call("save_plan_review", plan_id=PLAN, **args)
    assert backend == []


async def test_a_refusal_from_the_backend_comes_back_as_an_error(monkeypatch, backend):
    async def _refuse(method, path, **kwargs):
        raise ValueError(f"Resource not found: {path}")

    monkeypatch.setattr(client, "_request", _refuse)
    assert await _call("save_plan_review", plan_id=PLAN, summary=SUMMARY) == {
        "error": f"Resource not found: /api/plans/{PLAN}/review"
    }
    assert await _call("get_plan_summary", plan_id=PLAN) == {"error": f"Resource not found: /api/plans/{PLAN}/summary"}


async def test_the_guidance_is_where_an_assistant_reads_it(backend):
    """The descriptions are what make an assistant look back on a plan with
    the athlete, write the review for them, and keep to what the app shows."""
    tools = await _tools()

    # Line breaks in a description fall where the source wraps.
    save = " ".join((tools["save_plan_review"].description or "").split())
    for needed in (
        "WITH the athlete",
        "second person",
        "120 to 300 words",
        "REPLACES",
        '"- "',
        "No headings, tables, links or images",
        "Do NOT save one for a plan the athlete has not talked through with you",
        "not a pep talk",
        '"met", "partly" or "missed"',
        "leave a goal out rather than guess",
    ):
        assert needed in save, needed
    schema = tools["save_plan_review"].inputSchema
    assert schema["properties"]["summary"]["maxLength"] == 6000
    assert schema["required"] == ["plan_id", "summary"]

    read = " ".join((tools["get_plan_summary"].description or "").split())
    for needed in (
        "seven days that begin on start_date",
        "NOT Monday-to-Sunday weeks",
        "quote these figures",
        "not held to by_week",
        "ABSENT when the athlete does not share",
        "do not ask them to start tracking it",
    ):
        assert needed in read, needed

    assert "review_hint:" in (tools["get_plan_context"].description or "")
    assert "has_review:" in (tools["get_plan"].description or "")

    text = build("2026-12-12")
    assert "get_plan_summary" in text and "save_plan_review" in text and "review_hint" in text


async def test_the_instructions_name_no_figure_an_athlete_may_withhold():
    """Every athlete's assistant reads the instructions, whatever they share
    (see training_mcp/instructions.py), so what the summary holds beyond
    training is described on the tool and not there."""
    text = build("2026-12-12").lower()
    for word in ("vo2", "resting heart rate", "setback tool"):
        assert word not in text, word
