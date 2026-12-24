"""An athlete's Garmin watch, as the coach hears of it.

The tools speak of an Apple Watch, which is right for most. For an athlete
with a Garmin watch the plan context says how to read them (`watch`,
`watch_hint`), so no tool tells every coach about a watch most do not have.
"""

import pytest
from fastmcp import Client

from training_mcp.instructions import build
from training_mcp.main import mcp

pytestmark = pytest.mark.anyio

# Where Garmin is a value a field can take, or a fact about a workout.
_MAY_NAME_GARMIN = {
    # Its HRV is another measure.
    "get_health_metrics",
    "get_metrics_vs_usual",
    "get_plan_context", "edit_scheduled_workout", "delete_scheduled_workout", "get_recent_runs",
}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def everything_shared(monkeypatch):
    from training_mcp import consent, middleware

    async def _everything():
        return consent.ALL_DOMAINS

    monkeypatch.setattr(middleware, "shared_domains", _everything)


async def _descriptions():
    async with Client(mcp) as c:
        return {t.name: t.description or "" for t in await c.list_tools()}


async def test_the_plan_context_explains_its_two_fields():
    text = (await _descriptions())["get_plan_context"]
    assert "watch_hint" in text and '"garmin"' in text


async def test_the_change_tools_say_what_applied_means():
    texts = await _descriptions()
    for tool in ("edit_scheduled_workout", "delete_scheduled_workout", "batch_actions"):
        assert "`applied` true means" in texts[tool], tool


async def test_no_other_text_speaks_of_garmin():
    texts = await _descriptions()
    assert {name for name, text in texts.items() if "garmin" in text.lower()} <= _MAY_NAME_GARMIN
    assert "garmin" not in build("2026-12-24").lower()
