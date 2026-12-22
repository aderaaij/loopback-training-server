"""Writes to one plan that arrive together. An assistant sends its tool calls
in parallel, and a tap can be sent twice."""

import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models.plan import Plan
from app.plan_start import start_due_plans_for_everyone

TODAY = datetime.now(timezone.utc).date()


def day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


def make_plan(client, activity, start=0, end=60, **extra):
    r = client.post("/api/plans", json={
        "name": "Block", "activityType": activity, "startDate": day(start), "endDate": day(end), **extra,
    })
    assert r.status_code == 201, r.text
    return f"/api/plans/{r.json()['id']}"


def together(calls):
    """Send every call at the same moment; the status codes, in order."""
    gate = threading.Barrier(len(calls))
    codes = [0] * len(calls)

    def send(i, call):
        gate.wait()
        codes[i] = call().status_code

    threads = [threading.Thread(target=send, args=(i, call)) for i, call in enumerate(calls)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return codes


def test_sessions_added_together_are_all_kept(client_a):
    plan = make_plan(client_a, "strength")
    codes = together([
        lambda k=k: client_a.post(f"{plan}/schedule/sessions", json={"date": day(k), "title": f"Session {k}"})
        for k in range(1, 9)
    ])
    assert codes == [200] * 8
    kept = client_a.get(f"{plan}/schedule").json()["sessions"]
    assert [s["title"] for s in kept] == [f"Session {k}" for k in range(1, 9)]


def test_sessions_moved_and_removed_together(client_a):
    plan = make_plan(client_a, "strength")
    for k in range(1, 7):
        client_a.post(f"{plan}/schedule/sessions", json={"date": day(k), "title": f"Session {k}"})
    codes = together([
        *(lambda k=k: client_a.post(f"{plan}/schedule/sessions/{day(k)}/move", json={"to": day(k + 20)})
          for k in (1, 2, 3)),
        *(lambda k=k: client_a.delete(f"{plan}/schedule/sessions/{day(k)}") for k in (4, 5, 6)),
    ])
    assert codes == [200] * 6
    kept = client_a.get(f"{plan}/schedule").json()["sessions"]
    assert [s["date"] for s in kept] == [day(21), day(22), day(23)]


def test_a_plan_is_wrapped_up_once(client_a):
    plan = make_plan(client_a, "running", start=-30, end=-1)
    codes = together([
        lambda: client_a.post(f"{plan}/complete", json={"rating": 5, "feedback": "Good block"}) for _ in range(6)
    ])
    assert sorted(codes) == [200] + [400] * 5
    assert len(client_a.get("/api/plan-notes").json()) == 1


def test_the_hourly_pass_does_not_undo_a_change_being_made(client_a, session_factory):
    make_plan(client_a, "running", start=1, status="upcoming")
    with session_factory() as db:
        plan = db.scalars(select(Plan)).one()
        plan.start_date = TODAY  # its day has come, and nothing has started it yet
        db.commit()
        # The athlete drops the block; the pass runs before that is saved.
        plan.status = "abandoned"
        db.flush()
        hourly = threading.Thread(target=start_due_plans_for_everyone, args=(session_factory,))
        hourly.start()
        hourly.join(timeout=1)
        db.commit()
        hourly.join()
        db.refresh(plan)
        assert plan.status == "abandoned"
