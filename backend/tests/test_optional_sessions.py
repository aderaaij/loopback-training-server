"""A session the athlete may leave out.

The coach marks it `optional`. It is on the watch and counts like any other
when it is done; when its day passes without it, it was left out and not
missed. The flag is a column of its own, so nothing that rewrites the
session's composition can lose it, and the status stays what it was: every
list a missed run is read from carries the flag beside it.
"""

import uuid
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone.utc)
TODAY = NOW.date()


def at(offset: int) -> str:
    """Noon UTC, `offset` days from today: the same day wherever the test runs."""
    return f"{(TODAY + timedelta(days=offset)).isoformat()}T12:00:00Z"


def composition(when: str, name="Easy run") -> dict:
    return {"id": str(uuid.uuid4()), "displayName": name, "activityType": "running", "scheduledDate": when, "blocks": []}


def session(client, offset=1, title="Easy run", **over) -> dict:
    body = {"activityType": "running", "title": title, "workoutData": composition(at(offset), title), **over}
    r = client.post("/api/queue", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def stored(client, item_id) -> dict:
    return next(i for i in client.get("/api/queue", params={"limit": 200}).json() if i["id"] == item_id)


def make_plan(client, **over) -> str:
    body = {"name": "Base", "activityType": "running", "startDate": (TODAY - timedelta(days=28)).isoformat(), **over}
    r = client.post("/api/plans", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def set_status(client, item, status):
    assert client.patch(f"/api/queue/{item['id']}/status", json={"status": status}).status_code == 200


def progress(client, plan_id) -> dict:
    return client.get(f"/api/plans/{plan_id}").json()["progress"]


# --- the flag ----------------------------------------------------------------


def test_a_session_is_not_optional_unless_it_says_so(client_a):
    plain = session(client_a)
    extra = session(client_a, optional=True)
    assert (plain["optional"], extra["optional"]) == (False, True)
    assert (stored(client_a, plain["id"])["optional"], stored(client_a, extra["id"])["optional"]) == (False, True)


def test_a_batch_carries_it_per_session(client_a):
    r = client_a.post("/api/queue/batch", json=[
        {"activityType": "running", "title": "Long", "workoutData": composition(at(2), "Long")},
        {"activityType": "running", "title": "Bonus", "workoutData": composition(at(3), "Bonus"), "optional": True},
    ])
    assert r.status_code == 201, r.text
    assert {i["title"]: i["optional"] for i in r.json()["items"]} == {"Long": False, "Bonus": True}


def test_it_can_be_set_and_taken_back(client_a):
    item = session(client_a)
    assert client_a.patch(f"/api/queue/{item['id']}", json={"optional": True}).json()["optional"] is True
    # A change that says nothing of it leaves it.
    assert client_a.patch(f"/api/queue/{item['id']}", json={"title": "Easy 6K"}).json()["optional"] is True
    assert client_a.patch(f"/api/queue/{item['id']}", json={"optional": False}).json()["optional"] is False


def test_it_can_be_set_on_a_session_the_watch_already_has(client_a):
    """Nothing of it is on the watch, so there is no edit to send there."""
    item = session(client_a)
    assert client_a.patch(f"/api/workouts/queue/{item['id']}").status_code == 204
    assert stored(client_a, item["id"])["status"] == "synced"
    assert client_a.patch(f"/api/queue/{item['id']}", json={"optional": True}).json()["optional"] is True
    assert client_a.get("/api/workouts/actions").json() == []


def test_new_steps_do_not_lose_it(client_a):
    item = session(client_a, optional=True)
    r = client_a.patch(f"/api/queue/{item['id']}", json={"workoutData": composition(at(4), "Easy 8K")})
    assert r.status_code == 200, r.text
    assert (r.json()["optional"], r.json()["scheduled_date"][:10]) == (True, at(4)[:10])


def test_an_edit_on_the_watch_does_not_lose_it(client_a):
    item = session(client_a, optional=True)
    assert client_a.patch(f"/api/workouts/queue/{item['id']}").status_code == 204
    edit = client_a.post("/api/workouts/actions", json={
        "workoutId": item["id"], "action": "edit", "composition": {**composition(at(5), "Easy 8K"), "id": item["id"]},
    })
    assert edit.status_code == 201, edit.text
    after = stored(client_a, item["id"])
    assert after["optional"] is True


def test_another_athlete_cannot_set_it(client_a, client_b):
    item = session(client_a)
    assert client_b.patch(f"/api/queue/{item['id']}", json={"optional": True}).status_code == 404
    assert stored(client_a, item["id"])["optional"] is False


# --- where a missed run is read from ------------------------------------------


def test_the_calendar_says_which_runs_are_optional(client_a):
    plan = client_a.post("/api/plans", json={
        "name": "Strength", "activityType": "strength", "startDate": (TODAY - timedelta(days=7)).isoformat(),
    }).json()
    gym = client_a.post(
        f"/api/plans/{plan['id']}/schedule/sessions",
        json={"date": (TODAY - timedelta(days=1)).isoformat(), "title": "Upper A"},
    )
    assert gym.status_code in (200, 201), gym.text
    session(client_a, -2, "Tempo")
    session(client_a, -2, "Bonus", optional=True)
    cal = client_a.get("/api/schedule/calendar", params={
        "from": (TODAY - timedelta(days=3)).isoformat(), "to": TODAY.isoformat(),
    }).json()
    assert {e["title"]: e["optional"] for e in cal["entries"]} == {"Tempo": False, "Bonus": True, "Upper A": False}
    # Its status is the queue's, as for any run: the reader puts the two together.
    assert {e["title"]: e["status"] for e in cal["entries"] if e["kind"] == "run"} == {"Tempo": "pending", "Bonus": "pending"}


def test_the_watch_list_says_which_sessions_are_optional(client_a):
    """The coach finds missed runs in what the phone reports of the watch."""
    plain, extra, unknown = session(client_a, -1, "Tempo"), session(client_a, -1, "Bonus", optional=True), str(uuid.uuid4())
    day = TODAY - timedelta(days=1)
    when = {"year": day.year, "month": day.month, "day": day.day, "hour": 12, "minute": 0}
    r = client_a.put("/api/workouts/inventory", json=[
        {"id": plain["id"], "displayName": "Tempo", "date": when, "complete": False},
        {"id": extra["id"], "displayName": "Bonus", "date": when, "complete": False},
        {"id": unknown, "displayName": "From elsewhere", "date": when, "complete": False},
    ])
    assert r.status_code == 200, r.text
    listed = {i["display_name"]: i for i in client_a.get("/api/workouts/inventory").json()}
    assert {name: i["optional"] for name, i in listed.items()} == {"Tempo": False, "Bonus": True, "From elsewhere": False}
    # Done on the queue item still shows as done here.
    set_status(client_a, extra, "completed")
    listed = {i["display_name"]: i for i in client_a.get("/api/workouts/inventory").json()}
    assert (listed["Bonus"]["complete"], listed["Tempo"]["complete"]) == (True, False)


def test_an_optional_flag_is_the_athletes_own_in_the_watch_list(client_a, client_b):
    """Two athletes can report the same id; one's flag is not the other's."""
    extra = session(client_a, -1, "Bonus", optional=True)
    when = {"year": TODAY.year, "month": TODAY.month, "day": TODAY.day, "hour": 12, "minute": 0}
    item = {"id": extra["id"], "displayName": "Same id", "date": when, "complete": False}
    assert client_b.put("/api/workouts/inventory", json=[item]).status_code == 200
    assert [i["optional"] for i in client_b.get("/api/workouts/inventory").json()] == [False]


# --- the plan's progress -------------------------------------------------------


def test_left_out_it_counts_as_let_go_and_not_as_still_to_do(client_a):
    plan = make_plan(client_a)
    session(client_a, -3, "Bonus, left out", planId=plan, optional=True)
    done = session(client_a, -2, "Bonus, done", planId=plan, optional=True)
    set_status(client_a, done, "completed")
    skipped = session(client_a, -2, "Bonus, skipped", planId=plan, optional=True)
    set_status(client_a, skipped, "skipped")
    session(client_a, 3, "Bonus, ahead", planId=plan, optional=True)
    session(client_a, -3, "Tempo, missed", planId=plan)
    assert progress(client_a, plan) == {
        "runs_total": 5,
        "runs_completed": 1,
        # Left out, and skipped by the athlete.
        "runs_skipped": 2,
        # The one ahead, and the ordinary run that was missed.
        "runs_remaining": 2,
    }


def test_todays_optional_run_is_still_to_do(client_a):
    plan = make_plan(client_a)
    session(client_a, 0, "Bonus", planId=plan, optional=True)
    assert progress(client_a, plan)["runs_remaining"] == 1


def test_its_day_is_the_athletes(client_a):
    """Planned for 23:30 last night in New York, which is today in UTC."""
    assert client_a.put("/api/me/timezone", json={"timezone": "America/New_York"}).status_code == 200
    plan = make_plan(client_a)
    there = client_a.get("/api/me/timezone").json()["today"]
    late = datetime.fromisoformat(f"{there}T04:30:00+00:00")  # 23:30 the evening before, in winter and in summer
    session(client_a, planId=plan, optional=True, scheduledDate=late.isoformat())
    assert progress(client_a, plan) == {"runs_total": 1, "runs_completed": 0, "runs_skipped": 1, "runs_remaining": 0}


def test_a_plan_is_not_kept_open_by_an_optional_run_nobody_ran(client_a):
    plan = make_plan(client_a)
    done = session(client_a, -4, "Long", planId=plan)
    set_status(client_a, done, "completed")
    session(client_a, -1, "Bonus", planId=plan, optional=True)
    assert client_a.get(f"/api/plans/{plan}").json()["finishable"] is True
    # An ordinary run left open does keep it open.
    other = make_plan(client_a, name="Other")
    done = session(client_a, -4, "Long", planId=other)
    set_status(client_a, done, "completed")
    session(client_a, -1, "Tempo", planId=other)
    assert client_a.get(f"/api/plans/{other}").json()["finishable"] is False


def test_a_plans_sessions_say_which_are_optional(client_a):
    plan = make_plan(client_a)
    session(client_a, 1, "Long", planId=plan)
    session(client_a, 2, "Bonus", planId=plan, optional=True)
    listed = client_a.get(f"/api/plans/{plan}/workouts").json()
    assert {i["title"]: i["optional"] for i in listed} == {"Long": False, "Bonus": True}
