"""A block built "upcoming" starts on its start date (app/plan_start.py).

The hourly pass is called directly; the writes that start a due block at once
(create, update, complete) go through the API.
"""

from datetime import UTC, date, datetime, timedelta

import pytest

import app.local_day as local_day
import app.plan_start as plan_start
from app.models.plan import Plan
from app.models.user import User
from app.plan_start import start_due_plans_for_everyone

# Evening in UTC: already the next day on the Line Islands, still the
# morning of this one on Samoa's American side.
CLOCK = datetime(2026, 12, 17, 20, 0, tzinfo=UTC)
TODAY = CLOCK.date()


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    monkeypatch.setattr(local_day, "now", lambda: CLOCK)
    monkeypatch.setattr(plan_start, "now", lambda: CLOCK)


def add_plan(session_factory, user_id, status, start, end=None, activity="running", name="Block"):
    with session_factory() as db:
        plan = Plan(user_id=user_id, name=name, activity_type=activity, status=status,
                    start_date=start, end_date=end, metadata_={})
        db.add(plan)
        db.commit()
        return plan.id


def status_of(session_factory, plan_id):
    with session_factory() as db:
        return db.get(Plan, plan_id).status


def set_zone(session_factory, user_id, zone):
    with session_factory() as db:
        db.get(User, user_id).timezone = zone
        db.commit()


# ── the hourly pass ──


def test_a_block_starts_on_its_start_date(session_factory, user_a):
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY, TODAY + timedelta(weeks=5))
    assert start_due_plans_for_everyone(session_factory) == 1
    assert status_of(session_factory, pid) == "active"


def test_a_block_whose_date_passed_unnoticed_starts_too(session_factory, user_a):
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY - timedelta(days=3), TODAY + timedelta(weeks=5))
    start_due_plans_for_everyone(session_factory)
    assert status_of(session_factory, pid) == "active"


def test_a_block_waits_for_its_start_date(session_factory, user_a):
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY + timedelta(days=1))
    assert start_due_plans_for_everyone(session_factory) == 0
    assert status_of(session_factory, pid) == "upcoming"


def test_a_running_block_of_the_same_activity_holds_it_back(session_factory, user_a):
    running = add_plan(session_factory, user_a[0], "active", TODAY - timedelta(weeks=4), TODAY + timedelta(days=2))
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY)
    start_due_plans_for_everyone(session_factory)
    assert status_of(session_factory, pid) == "upcoming"
    assert status_of(session_factory, running) == "active"


def test_an_open_ended_running_block_holds_it_back(session_factory, user_a):
    add_plan(session_factory, user_a[0], "active", TODAY - timedelta(weeks=4))
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY)
    start_due_plans_for_everyone(session_factory)
    assert status_of(session_factory, pid) == "upcoming"


def test_a_block_past_its_end_date_does_not_hold_it_back(session_factory, user_a):
    """The one that ended is left for the athlete to wrap up (finishable)."""
    ended = add_plan(session_factory, user_a[0], "active", TODAY - timedelta(weeks=6), TODAY - timedelta(days=1))
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY)
    start_due_plans_for_everyone(session_factory)
    assert status_of(session_factory, pid) == "active"
    assert status_of(session_factory, ended) == "active"


def test_a_plan_of_another_activity_does_not_hold_it_back(session_factory, user_a):
    add_plan(session_factory, user_a[0], "active", TODAY - timedelta(weeks=2), activity="strength")
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY)
    start_due_plans_for_everyone(session_factory)
    assert status_of(session_factory, pid) == "active"


def test_of_two_due_blocks_only_the_earlier_starts(session_factory, user_a):
    earlier = add_plan(session_factory, user_a[0], "upcoming", TODAY - timedelta(days=7), TODAY + timedelta(days=7))
    later = add_plan(session_factory, user_a[0], "upcoming", TODAY)
    start_due_plans_for_everyone(session_factory)
    assert status_of(session_factory, earlier) == "active"
    assert status_of(session_factory, later) == "upcoming"


def test_a_running_and_a_strength_block_both_start(session_factory, user_a):
    run = add_plan(session_factory, user_a[0], "upcoming", TODAY)
    gym = add_plan(session_factory, user_a[0], "upcoming", TODAY, activity="strength")
    assert start_due_plans_for_everyone(session_factory) == 2
    assert status_of(session_factory, run) == "active"
    assert status_of(session_factory, gym) == "active"


def test_a_block_whose_whole_window_has_passed_stays_upcoming(session_factory, user_a):
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY - timedelta(weeks=5), TODAY - timedelta(days=1))
    start_due_plans_for_everyone(session_factory)
    assert status_of(session_factory, pid) == "upcoming"


def test_other_statuses_are_left_alone(session_factory, user_a):
    ids = [add_plan(session_factory, user_a[0], s, TODAY) for s in ("completed", "archived", "abandoned")]
    start_due_plans_for_everyone(session_factory)
    assert [status_of(session_factory, i) for i in ids] == ["completed", "archived", "abandoned"]


def test_the_athletes_own_day_decides(session_factory, user_a, user_b):
    tomorrow = TODAY + timedelta(days=1)
    set_zone(session_factory, user_a[0], "Pacific/Kiritimati")  # UTC+14: already tomorrow
    set_zone(session_factory, user_b[0], "Pacific/Pago_Pago")   # UTC-11: still today
    ahead = add_plan(session_factory, user_a[0], "upcoming", tomorrow)
    behind = add_plan(session_factory, user_b[0], "upcoming", tomorrow)
    start_due_plans_for_everyone(session_factory)
    assert status_of(session_factory, ahead) == "active"
    assert status_of(session_factory, behind) == "upcoming"


# ── writes start a due block at once ──


def make_plan(client, start, end=None, status=None, activity="running", name="Block"):
    body = {"name": name, "activityType": activity, "startDate": start.isoformat()}
    if end is not None:
        body["endDate"] = end.isoformat()
    if status is not None:
        body["status"] = status
    r = client.post("/api/plans", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_completing_a_block_starts_the_next_one_at_once(client_a):
    """What the athlete saw: the next block called "Already underway" while it
    was still upcoming."""
    current = make_plan(client_a, TODAY - timedelta(weeks=5), TODAY + timedelta(days=1))
    nxt = make_plan(client_a, TODAY, TODAY + timedelta(weeks=5), status="upcoming")
    assert nxt["status"] == "upcoming"  # held back by the block still running

    r = client_a.post(f"/api/plans/{current['id']}/complete", json={"rating": 5})
    assert r.status_code == 200, r.text
    assert r.json()["next_plan"]["id"] == nxt["id"]
    assert r.json()["next_plan"]["status"] == "active"
    assert client_a.get(f"/api/plans/{nxt['id']}").json()["status"] == "active"


def test_completing_a_block_leaves_a_later_one_upcoming(client_a):
    current = make_plan(client_a, TODAY - timedelta(weeks=5), TODAY + timedelta(days=1))
    nxt = make_plan(client_a, TODAY + timedelta(days=4), status="upcoming")
    r = client_a.post(f"/api/plans/{current['id']}/complete", json={})
    assert r.json()["next_plan"]["status"] == "upcoming"
    assert client_a.get(f"/api/plans/{nxt['id']}").json()["status"] == "upcoming"


def test_completing_by_status_starts_the_next_one_too(client_a):
    current = make_plan(client_a, TODAY - timedelta(weeks=5), TODAY + timedelta(days=1))
    nxt = make_plan(client_a, TODAY, status="upcoming")
    r = client_a.patch(f"/api/plans/{current['id']}", json={"status": "completed"})
    assert r.status_code == 200, r.text
    assert client_a.get(f"/api/plans/{nxt['id']}").json()["status"] == "active"


def test_a_due_block_created_with_nothing_running_starts(client_a):
    plan = make_plan(client_a, TODAY, TODAY + timedelta(weeks=5), status="upcoming")
    assert plan["status"] == "active"


def test_moving_a_start_date_to_today_starts_it(client_a):
    plan = make_plan(client_a, TODAY + timedelta(days=7), status="upcoming")
    r = client_a.patch(f"/api/plans/{plan['id']}", json={"startDate": TODAY.isoformat()})
    assert r.json()["status"] == "active"


def test_moving_a_start_date_ahead_holds_a_block_back(client_a):
    plan = make_plan(client_a, TODAY + timedelta(days=7), status="upcoming")
    r = client_a.patch(f"/api/plans/{plan['id']}", json={"startDate": (TODAY + timedelta(days=14)).isoformat()})
    assert r.json()["status"] == "upcoming"


def test_a_write_starts_only_the_writers_blocks(session_factory, client_a, user_b):
    theirs = add_plan(session_factory, user_b[0], "upcoming", TODAY)
    make_plan(client_a, TODAY + timedelta(days=7), status="upcoming")
    assert status_of(session_factory, theirs) == "upcoming"


def test_reading_plans_starts_nothing(session_factory, client_a, user_a):
    """A GET that wrote would let a read-only account write (app/read_only.py)."""
    pid = add_plan(session_factory, user_a[0], "upcoming", TODAY)
    assert client_a.get("/api/plans").status_code == 200
    assert client_a.get(f"/api/plans/{pid}").status_code == 200
    assert client_a.get("/api/plans", params={"status": "active"}).json() == []
    assert status_of(session_factory, pid) == "upcoming"
