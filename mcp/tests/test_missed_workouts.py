"""get_missed_workouts: which past-due runs still need a check-in.

The backend calls are stubbed; the logic under test is the cross-reference of
the device inventory against feedback, in particular for moved runs.
"""

from datetime import date, timedelta

import pytest

from training_mcp.services.api_client import client

WORKOUT_ID = "11111111-1111-1111-1111-111111111111"


def _day(offset: int) -> date:
    return date.today() + timedelta(days=offset)


def _inventory_item(day: date) -> dict:
    return {
        "id": WORKOUT_ID,
        "display_name": "Long Run 9k",
        "year": day.year,
        "month": day.month,
        "day": day.day,
        "complete": False,
    }


def _feedback(action: str, scheduled: date, new_date: date | None = None, dismissed: bool = False) -> dict:
    return {
        "workoutId": WORKOUT_ID,
        "scheduledDate": f"{scheduled.isoformat()}T07:00:00Z",
        "action": action,
        "newDate": f"{new_date.isoformat()}T07:00:00Z" if new_date else None,
        "dismissed": dismissed,
    }


@pytest.fixture
def backend(monkeypatch):
    """Serve this inventory and feedback from the stubbed backend."""

    def _set(inventory: list[dict], feedback: list[dict]):
        async def _fake(method, path, **kwargs):
            return inventory if path.endswith("/inventory") else feedback

        monkeypatch.setattr(client, "_request", _fake)

    return _set


async def test_run_without_feedback_is_missed(backend):
    backend([_inventory_item(_day(-1))], [])
    missed = await client.get_missed_workouts()
    assert [m["workoutId"] for m in missed] == [WORKOUT_ID]
    assert missed[0]["daysMissed"] == 1


async def test_a_run_the_athlete_may_leave_out_is_not_missed(backend):
    backend([{**_inventory_item(_day(-1)), "optional": True}], [])
    assert await client.get_missed_workouts() == []


async def test_a_server_that_names_no_optional_runs_reads_as_before(backend):
    # An inventory row without the key, as a backend before the flag sent it.
    backend([_inventory_item(_day(-3))], [])
    assert [m["daysMissed"] for m in await client.get_missed_workouts()] == [3]


async def test_skipped_run_is_settled(backend):
    backend([_inventory_item(_day(-2))], [_feedback("skip", _day(-2))])
    assert await client.get_missed_workouts() == []


async def test_dismissed_move_still_settles(backend):
    backend([_inventory_item(_day(-2))], [_feedback("move", _day(-3), new_date=_day(-2), dismissed=True)])
    assert await client.get_missed_workouts() == []


async def test_moved_run_missed_on_its_new_day_is_missed_again(backend):
    backend([_inventory_item(_day(-1))], [_feedback("move", _day(-3), new_date=_day(-1))])
    missed = await client.get_missed_workouts()
    assert [m["workoutId"] for m in missed] == [WORKOUT_ID]


async def test_moved_run_on_stale_inventory_day_is_settled(backend):
    # The move went through but the device inventory still shows the old day.
    backend([_inventory_item(_day(-1))], [_feedback("move", _day(-1), new_date=_day(1))])
    assert await client.get_missed_workouts() == []


async def test_run_moved_ahead_of_time_is_not_due_yet(backend):
    backend([_inventory_item(_day(1))], [_feedback("move", _day(0), new_date=_day(1))])
    assert await client.get_missed_workouts() == []


async def test_today_is_the_athletes_not_this_process_clock(monkeypatch):
    """The server says what day it is where the athlete lives. A run on the
    watch for that day is not missed, although this process, on UTC, may
    already be a day ahead."""
    athlete_today = _day(-1)

    async def _fake(method, path, **kwargs):
        if path == "/api/me/timezone":
            return {"timezone": "America/New_York", "updatedAt": None, "today": athlete_today.isoformat()}
        return [_inventory_item(athlete_today)] if path.endswith("/inventory") else []

    monkeypatch.setattr(client, "_request", _fake)
    assert await client.athlete_today() == athlete_today
    assert await client.get_missed_workouts() == []


async def test_an_account_without_a_zone_keeps_the_local_clock(monkeypatch):
    """With no zone set the server's `today` is UTC's. The coach counted by
    this process's own date before the setting existed (a container with `TZ`
    set), and goes on doing so until the athlete sets a zone."""

    async def _fake(method, path, **kwargs):
        if path == "/api/me/timezone":
            return {"timezone": None, "updatedAt": None, "today": _day(1).isoformat()}
        return [_inventory_item(_day(0))] if path.endswith("/inventory") else []

    monkeypatch.setattr(client, "_request", _fake)
    assert await client.athlete_today() == date.today()
    # Planned for today by this process's clock: not missed, although the
    # server's `today` is a day further on.
    assert await client.get_missed_workouts() == []


async def test_a_server_without_the_setting_falls_back_to_the_local_clock(monkeypatch):
    async def _refused(method, path, **kwargs):
        raise RuntimeError("Training API returned 405 for GET /api/me/timezone")

    monkeypatch.setattr(client, "_request", _refused)
    assert await client.athlete_today() == date.today()
