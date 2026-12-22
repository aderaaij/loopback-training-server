"""What the coach reads first about the plan, and dates that can't be right."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app import local_day
from app.models.plan import Plan

CONTEXT = "/api/plan-notes/context"
TODAY = datetime.now(timezone.utc).date()


def day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


def make_plan(client, start=-28, end=-1, **extra):
    return client.post("/api/plans", json={
        "name": "Block", "activityType": "running", "startDate": day(start), "endDate": day(end), **extra,
    })


# --- The plan in the context ---


def test_the_context_holds_the_plan_as_the_plan_route_does(client_a):
    plan = make_plan(client_a, metadata={
        "goals": [{"type": "race", "name": "Harbour Half", "race_date": day(-1), "priority": "A"}],
    }).json()
    client_a.post("/api/queue", json={"activity_type": "running", "title": "Easy", "plan_id": plan["id"]})

    expected = client_a.get(f"/api/plans/{plan['id']}").json()
    assert expected["progress"]["runs_total"] == 1 and expected["finishable"] is True
    assert [r["name"] for r in expected["races"]] == ["Harbour Half"]
    assert client_a.get(CONTEXT).json()["plan"] == expected
    assert client_a.get(CONTEXT, params={"plan_id": plan["id"]}).json()["plan"] == expected


def test_the_context_without_a_plan(client_a):
    assert client_a.get(CONTEXT).json()["plan"] is None


# --- A plan's end is not before its start ---


def test_a_plan_cannot_end_before_it_starts(client_a):
    assert make_plan(client_a, start=5, end=4).status_code == 422
    assert client_a.get("/api/plans").json() == []
    assert make_plan(client_a, start=5, end=5).status_code == 201


@pytest.mark.parametrize("change", [
    {"endDate": day(-29)}, {"startDate": day(1)}, {"startDate": day(9), "endDate": day(8)},
])
def test_nor_be_changed_to(client_a, change):
    plan = make_plan(client_a).json()
    url = f"/api/plans/{plan['id']}"
    r = client_a.patch(url, json={**change, "name": "Changed"})
    assert r.status_code == 422
    assert "end" in r.json()["detail"]
    after = client_a.get(url).json()
    assert (after["name"], after["start_date"], after["end_date"]) == ("Block", day(-28), day(-1))
    # Both dates together, as the message says.
    assert client_a.patch(url, json={"startDate": day(1), "endDate": day(30)}).status_code == 200


def test_a_plan_stored_that_way_can_be_read_and_repaired(client_a, session_factory):
    plan = make_plan(client_a).json()
    url = f"/api/plans/{plan['id']}"
    with session_factory() as db:
        db.get(Plan, plan["id"]).end_date = date.fromisoformat(day(-40))
        db.commit()
    for path in (url, "/api/plans", f"{url}/summary", CONTEXT):
        assert client_a.get(path).status_code == 200
    # A change to something else, also when it sends the dates along as they are.
    assert client_a.patch(url, json={"name": "New name"}).status_code == 200
    same = {"description": "x", "startDate": day(-28), "endDate": day(-40)}
    assert client_a.patch(url, json=same).status_code == 200
    assert client_a.patch(url, json={"endDate": day(10)}).status_code == 200
    assert client_a.get(url).json()["end_date"] == day(10)


# --- A setback has begun ---


def setback(client, start, **extra):
    return client.post("/api/setbacks", json={"kind": "illness", "startDate": start, **extra})


def test_a_setback_cannot_start_in_the_future(client_a):
    assert setback(client_a, day(2)).status_code == 422
    assert client_a.get("/api/setbacks").json() == []
    # The phone can be a day ahead of the zone on the account.
    r = setback(client_a, day(1))
    assert r.status_code == 201
    url = f"/api/setbacks/{r.json()['id']}"
    assert client_a.patch(url, json={"startDate": day(2)}).status_code == 422
    assert client_a.patch(url, json={"startDate": day(-3)}).status_code == 200


def test_the_future_is_the_athletes_own(client_a, monkeypatch):
    # 03:00 UTC on 10 June is still 9 June in New York.
    monkeypatch.setattr(local_day, "now", lambda: datetime(2026, 6, 10, 3, tzinfo=timezone.utc))
    client_a.put("/api/me/timezone", json={"timezone": "America/New_York"})
    assert setback(client_a, "2026-06-11").status_code == 422
    assert setback(client_a, "2026-06-10").status_code == 201


def test_a_setback_stored_with_a_later_start_can_still_be_changed(client_a, monkeypatch):
    sent = {"id": "7c0f2f0e-0f3c-4c55-9d9e-3f0f4a1b2c3d", "note": "Cold"}
    with monkeypatch.context() as m:
        m.setattr(local_day, "now", lambda: datetime.now(timezone.utc) + timedelta(days=9))
        assert setback(client_a, day(9), **sent).status_code == 201
    # The phone sending it again, and a change that leaves the day alone.
    assert setback(client_a, day(9), **sent).status_code == 200
    assert client_a.patch(f"/api/setbacks/{sent['id']}", json={"note": "Flu", "startDate": day(9)}).status_code == 200
