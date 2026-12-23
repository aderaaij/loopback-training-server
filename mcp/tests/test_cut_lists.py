"""A list that was cut short says so, and one that was not looks as it always did.

The backend is a stand-in that keeps to `limit` and refuses one above its own
maximum, as the real one does.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastmcp import Client

from training_mcp import coaching
from training_mcp import middleware as middleware_module
from training_mcp.consent import ALL_DOMAINS
from training_mcp.main import mcp
from training_mcp.services.api_client import client

pytestmark = pytest.mark.anyio

SINCE = {"start_date": "2026-01-01"}
# tool, arguments, its default limit, the most one call can ask for
LISTS = [
    ("get_recent_runs", {}, 10, 200),
    ("get_training_summary", {}, 52, 500),
    ("list_queued_workouts", {}, 50, 200),
    ("get_workout_feedback", {}, 20, 100),
    ("list_plan_notes", {}, 50, 200),
    ("get_nutrition", SINCE, 60, 1000),
    ("get_fuel_history", {}, 10, 50),
]
METRICS = ("get_health_metrics", SINCE, 120, 1000)


@pytest.fixture
def anyio_backend():
    return "asyncio"


class Backend:
    stored = 0
    most = 1000
    asked: int | None = None

    async def __call__(self, method, path, **kwargs):
        self.asked = (kwargs.get("params") or {}).get("limit")
        assert self.asked is None or self.asked <= self.most, "the API answers this with a 422"
        rows = [{"n": n} for n in range(self.stored)]
        return rows[: self.asked]


@pytest.fixture
def backend(monkeypatch):
    stand_in = Backend()

    async def _everything():
        return ALL_DOMAINS

    monkeypatch.setattr(client, "_request", stand_in)
    monkeypatch.setattr(middleware_module, "shared_domains", _everything)
    return stand_in


async def _call(tool, **args):
    async with Client(mcp) as session:
        result = await session.call_tool(tool, args)
        return json.loads(result.content[0].text)


@pytest.mark.parametrize(("tool", "args", "default", "most"), [*LISTS, METRICS])
async def test_a_list_that_was_cut_says_so_before_its_items(backend, tool, args, default, most):
    backend.stored, backend.most = default + 1, most
    answer = await _call(tool, **args)
    assert list(answer) == ["truncated", "items"]
    assert [row["n"] for row in answer["items"]] == list(range(default))
    assert f"{default} " in answer["truncated"] and f"at most {most}" in answer["truncated"]


@pytest.mark.parametrize(("tool", "args", "default", "most"), [*LISTS, METRICS])
async def test_exactly_as_many_as_the_limit_is_the_whole_list(backend, tool, args, default, most):
    backend.stored, backend.most = default, most
    assert await _call(tool, **args) == [{"n": n} for n in range(default)]


@pytest.mark.parametrize(("tool", "args", "default", "most"), LISTS)
async def test_a_full_answer_at_the_maximum_says_there_may_be_more(backend, tool, args, default, most):
    # One more cannot be asked for there, so it cannot be known.
    backend.stored, backend.most = most, most
    answer = await _call(tool, limit=most, **args)
    assert len(answer["items"]) == most
    assert "there may be more" in answer["truncated"]
    assert "Raise" not in answer["truncated"]

    backend.stored = most - 1
    assert len(await _call(tool, limit=most, **args)) == most - 1


@pytest.mark.parametrize(("tool", "args", "default", "most"), [*LISTS, METRICS])
async def test_the_description_says_what_a_cut_list_looks_like(tool, args, default, most):
    async with Client(mcp) as session:
        described = {t.name: t.description for t in await session.list_tools()}[tool]
    assert "`truncated`" in described and "`items`" in described


async def test_metrics_know_their_whole_period_also_at_the_maximum(backend):
    backend.stored = 1000
    assert len(await _call("get_health_metrics", limit=1000, **SINCE)) == 1000
    backend.stored = 1001
    answer = await _call("get_health_metrics", limit=1000, **SINCE)
    assert len(answer["items"]) == 1000 and "there are more" in answer["truncated"]


async def test_nutrition_without_a_limit_is_everything(backend):
    backend.stored = 400
    assert len(await _call("get_nutrition", limit=None, **SINCE)) == 400


# ── the notes in get_plan_context ──


def _context(recent, older=0):
    now = datetime.now(timezone.utc)

    def note(name, days):
        return {"id": name, "created_at": (now - timedelta(days=days)).isoformat()}

    async def _fake(method, path, **kwargs):
        limit = kwargs["params"]["limit"]
        assert limit <= 200
        # An older note with a high importance stands ahead of the recent ones.
        notes = [note(f"old {n}", 100) for n in range(older)] + [note(f"new {n}", 1) for n in range(recent)][:limit]
        return {"plan": None, "notes": notes}

    return _fake


async def test_notes_that_did_not_fit_are_mentioned(backend, monkeypatch):
    monkeypatch.setattr(client, "_request", _context(recent=6, older=2))
    answer = await _call("get_plan_context", limit=5)
    assert [n["id"] for n in answer["notes"]] == ["old 0", "old 1", *(f"new {n}" for n in range(5))]
    assert "list_plan_notes" in answer["notes_truncated"]


async def test_older_notes_do_not_count_for_the_limit(backend, monkeypatch):
    monkeypatch.setattr(client, "_request", _context(recent=5, older=2))
    answer = await _call("get_plan_context", limit=5)
    assert len(answer["notes"]) == 7
    assert "notes_truncated" not in answer


async def test_notes_at_the_maximum(backend, monkeypatch):
    monkeypatch.setattr(client, "_request", _context(recent=200))
    assert "there may be more" in (await _call("get_plan_context", limit=200))["notes_truncated"]


# ── where the coach is told to look back over weeks ──


def test_the_playbook_asks_for_a_limit_with_its_weeks():
    line = " ".join((Path(coaching.__file__).parent / "core.md").read_text().split()).split("(weekly volume trend)")[0]
    assert "8+ weeks" in line and "`limit`" in line
