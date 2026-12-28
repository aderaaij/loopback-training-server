"""Picking a plan up again after a setback: the arithmetic
(app/plan_return.py), and what the choice does to the plan and its sessions."""

import random
import uuid
from collections import Counter
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app import local_day
from app.models.action import WorkoutAction
from app.models.feedback import WorkoutFeedback
from app.models.plan import Plan
from app.models.queue import WorkoutQueue
from app.models.setback import Setback
from app.models.user import User
from app.plan_return import shifted_metadata, shifts, suggested
from app.plan_return_service import apply_choice, options_for
from app.step_results import HISTORY_KEY

SETBACKS = "/api/setbacks"
CONTEXT = "/api/plan-notes/context"
TODAY = datetime.now(timezone.utc).date()
START = date(2026, 3, 2)


def day(offset: int) -> date:
    return TODAY + timedelta(days=offset)


def by_choice(found):
    return {s.choice: s for s in found}


# --- Arithmetic ---


def test_two_weeks_ill_from_a_week_boundary():
    # Ill the whole of weeks 5 and 6 (from 0: 4 and 5), back on the first day of week 7.
    ill, over = START + timedelta(days=28), START + timedelta(days=41)
    found = by_choice(shifts(START, ill, over, over + timedelta(days=1)))
    # Two weeks lost and two easy ones: week 5 comes again as week 9.
    assert (found["continue"].pivot, found["continue"].weeks, found["continue"].easy_weeks) == (4, 4, 2)
    assert (found["step_back"].pivot, found["step_back"].weeks) == (3, 5)
    assert found["keep"].weeks == 0


def test_a_few_days_in_one_week():
    ill, over = START + timedelta(days=8), START + timedelta(days=10)
    found = by_choice(shifts(START, ill, over, over + timedelta(days=1)))
    assert (found["continue"].pivot, found["continue"].weeks, found["continue"].easy_weeks) == (1, 1, 0)


def test_ill_in_the_first_week_or_before_the_plan_has_no_step_back():
    for offset in (-3, 2):
        ill = START + timedelta(days=offset)
        found = by_choice(shifts(START, ill, ill + timedelta(days=7), ill + timedelta(days=8)))
        assert "step_back" not in found
        assert found["continue"].pivot == 0


def test_weeks_already_back_come_off_the_easy_ones():
    ill, over = START + timedelta(days=28), START + timedelta(days=41)
    late = by_choice(shifts(START, ill, over, over + timedelta(days=8)))["continue"]
    assert late.easy_weeks == 1


def test_only_a_week_or_more_suggests_moving():
    assert [suggested(n) for n in (1, 6, 7, 14)] == ["keep", "keep", "continue", "continue"]


def test_phases_and_goals_move_from_the_pivot_on():
    plan = {
        "phases": [
            {"name": "Base", "weeks": [1, 2, 3], "volume_target_km": 18},
            {"name": "Build", "weeks": "4-6"},
            {"name": "Peak", "weeks": 7},
            {"name": "Odd", "weeks": "later"},
        ],
        "goals": [{"type": "weekly_volume", "by_week": 3}, {"type": "long_run", "by_week": 7}, "prose"],
        "guardrails": ["x"],
    }
    out = shifted_metadata(plan, pivot=4, weeks=2)
    assert [p["weeks"] for p in out["phases"]] == [[1, 2, 3], [4, 5, 6, 7, 8], [9], "later"]
    assert [g["by_week"] for g in out["goals"][:2]] == [3, 9]
    assert out["goals"][2] == "prose" and out["guardrails"] == ["x"]
    assert plan["phases"][2]["weeks"] == 7  # the original is not touched


def test_the_weeks_put_in_leave_no_gap_when_a_phase_starts_at_the_pivot():
    plan = {"phases": [{"name": "Base", "weeks": [1, 2]}, {"name": "Build", "weeks": [3, 4]}]}
    out = shifted_metadata(plan, pivot=2, weeks=2)
    assert [p["weeks"] for p in out["phases"]] == [[1, 2], [3, 4, 5, 6]]


def test_a_plan_that_counts_from_zero():
    plan = {"phases": [{"name": "Base", "weeks": [0, 1]}, {"name": "Build", "weeks": [2, 3]}]}
    out = shifted_metadata(plan, pivot=1, weeks=1)
    assert [p["weeks"] for p in out["phases"]] == [[0, 1, 2], [3, 4]]


def test_metadata_in_other_shapes_survives():
    assert shifted_metadata(None, 1, 1) == {}
    odd = {"phases": "three blocks", "goals": {"race": "x"}}
    assert shifted_metadata(odd, 1, 1) == odd


# --- The route ---


def make_plan(client, start=-28, end=27, **extra):
    r = client.post("/api/plans", json={
        "name": "Spring Base", "activityType": "running",
        "startDate": day(start).isoformat(), "endDate": day(end).isoformat(),
        "metadata": {"phases": [{"name": "Base", "weeks": [1, 2, 3, 4]}, {"name": "Build", "weeks": [5, 6, 7, 8]}]},
        **extra,
    })
    assert r.status_code == 201, r.text
    return r.json()


def queue(client, plan, offset, title, status=None):
    when = f"{day(offset).isoformat()}T07:00:00Z"
    r = client.post("/api/queue", json={
        "activity_type": "running", "title": title, "plan_id": plan["id"],
        "workout_data": {"id": str(uuid.uuid4()), "displayName": title, "activityType": "running",
                         "scheduledDate": when, "blocks": []},
    })
    assert r.status_code == 201, r.text
    item = r.json()
    if status:
        assert client.patch(f"/api/queue/{item['id']}/status", json={"status": status}).status_code == 200
    return item


def skip(client, item):
    """The athlete skips the session, on the app's missed-run sheet."""
    when = item["scheduled_date"]
    r = client.post("/api/workouts/feedback", json={
        "id": str(uuid.uuid4()), "workoutId": item["id"], "workoutName": item["title"], "scheduledDate": when,
        "detectedAt": when, "reason": "sick", "action": "skip", "dismissed": False,
    })
    assert r.status_code == 201, r.text


def ill(client, start=-14, end=-1):
    body = {"kind": "illness", "startDate": day(start).isoformat()}
    if end is not None:
        body["endDate"] = day(end).isoformat()
    r = client.post(SETBACKS, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def choose(client, setback, choice):
    return client.post(f"{SETBACKS}/{setback['id']}/plan-return", json={"choice": choice})


def options(client, setback):
    r = client.get(f"{SETBACKS}/{setback['id']}/plan-return")
    assert r.status_code == 200, r.text
    return r.json()


def sessions(client):
    return {i["id"]: i for i in client.get("/api/queue", params={"limit": 200}).json()}


def test_the_options_say_what_each_choice_does_and_change_nothing(client_a):
    # Weeks 1 and 2 run, ill in weeks 3 and 4, back on the first day of week 5.
    plan = make_plan(client_a)
    found = options(client_a, ill(client_a))
    assert found["planId"] == plan["id"] and found["suggested"] == "continue" and found["race"] is None
    go_on, back, keep = found["options"]
    assert go_on == {
        "choice": "continue", "fromWeek": 3, "resumesOn": day(14).isoformat(), "easyWeeks": 2,
        "weeksMoved": 4, "endDate": day(27 + 28).isoformat(),
    }
    assert (back["fromWeek"], back["resumesOn"], back["weeksMoved"]) == (2, day(14).isoformat(), 5)
    assert (keep["weeksMoved"], keep["fromWeek"], keep["endDate"]) == (0, None, day(27).isoformat())
    assert client_a.get(f"/api/plans/{plan['id']}").json()["end_date"] == day(27).isoformat()


def test_continuing_moves_the_plan_and_its_sessions(client_a):
    plan = make_plan(client_a)
    done = queue(client_a, plan, -20, "Week 2 easy", "completed")
    lost = queue(client_a, plan, -13, "Week 3 tempo", "synced")
    skipped = queue(client_a, plan, -11, "Week 3 long", "synced")
    skip(client_a, skipped)
    on_watch = queue(client_a, plan, 1, "Week 5 easy", "synced")
    waiting = queue(client_a, plan, 3, "Week 5 long")
    dropped = queue(client_a, plan, 4, "Dropped", "skipped")
    other = client_a.post("/api/queue", json={
        "activity_type": "running", "title": "No plan",
        "workout_data": {"scheduledDate": f"{day(2).isoformat()}T07:00:00Z"},
    }).json()
    r = choose(client_a, ill(client_a), "continue")
    assert r.status_code == 200, r.text
    made = r.json()["planReturn"]
    assert (made["weeksMoved"], made["sessionsMoved"], made["sessionsRepeated"]) == (4, 2, 2)
    assert made["previousEndDate"] == day(27).isoformat()

    after = client_a.get(f"/api/plans/{plan['id']}").json()
    assert after["start_date"] == plan["start_date"]
    assert after["end_date"] == day(55).isoformat()
    assert [p["weeks"] for p in after["metadata"]["phases"]] == [list(range(1, 9)), [9, 10, 11, 12]]

    now = sessions(client_a)
    assert now[done["id"]]["status"] == "completed"
    assert now[done["id"]]["scheduled_date"][:10] == day(-20).isoformat()
    assert now[lost["id"]]["status"] == "skipped"
    assert now[dropped["id"]]["scheduled_date"][:10] == day(4).isoformat()
    assert now[other["id"]]["scheduled_date"][:10] == day(2).isoformat()
    assert now[on_watch["id"]]["scheduled_date"][:10] == day(29).isoformat()
    assert now[on_watch["id"]]["status"] == "synced"
    assert now[waiting["id"]]["workout_data"]["scheduledDate"] == f"{day(31).isoformat()}T07:00:00Z"

    known = {i["id"] for i in (done, lost, skipped, on_watch, waiting, dropped, other)}
    again = {i["title"]: i for i in now.values() if i["id"] not in known}
    assert set(again) == {"Week 3 tempo", "Week 3 long"}
    assert again["Week 3 tempo"]["status"] == "pending"
    assert again["Week 3 tempo"]["scheduled_date"][:10] == day(15).isoformat()
    assert again["Week 3 tempo"]["workout_data"]["id"] == again["Week 3 tempo"]["id"]

    # Only the one on the watch needs the phone to move it.
    actions = client_a.get("/api/workouts/actions").json()
    assert [(a["workoutId"], a["action"]) for a in actions] == [(on_watch["id"], "edit")]
    assert actions[0]["composition"]["scheduledDate"] == f"{day(29).isoformat()}T07:00:00Z"


def test_a_session_planned_again_is_still_one_the_athlete_may_leave_out(client_a):
    plan = make_plan(client_a)
    queue(client_a, plan, -20, "Week 2 easy", "completed")
    lost = queue(client_a, plan, -13, "Week 3 bonus", "synced")
    assert client_a.patch(f"/api/queue/{lost['id']}", json={"optional": True}).status_code == 200
    tempo = queue(client_a, plan, -12, "Week 3 tempo", "synced")
    assert choose(client_a, ill(client_a), "continue").status_code == 200
    again = {i["title"]: i for i in sessions(client_a).values() if i["id"] not in (lost["id"], tempo["id"])}
    assert (again["Week 3 bonus"]["optional"], again["Week 3 tempo"]["optional"]) == (True, False)


def test_stepping_back_repeats_the_week_that_was_run(client_a):
    plan = make_plan(client_a)
    done = queue(client_a, plan, -20, "Week 2 easy", "completed")
    made = choose(client_a, ill(client_a), "step_back").json()["planReturn"]
    assert (made["fromWeek"], made["sessionsRepeated"]) == (2, 1)
    now = sessions(client_a)
    assert now.pop(done["id"])["status"] == "completed"
    (copy,) = now.values()
    assert copy["scheduled_date"][:10] == day(15).isoformat()


def test_an_edit_the_phone_has_not_seen_is_kept_and_a_delete_is_left(client_a):
    plan = make_plan(client_a)
    edited = queue(client_a, plan, 1, "Old name", "synced")
    deleted = queue(client_a, plan, 2, "Gone", "synced")
    new = {**edited["workout_data"], "displayName": "New name"}
    client_a.post("/api/workouts/actions", json={"workoutId": edited["id"], "action": "edit", "composition": new})
    client_a.post("/api/workouts/actions", json={"workoutId": deleted["id"], "action": "delete"})
    choose(client_a, ill(client_a), "continue")
    last = client_a.get("/api/workouts/actions").json()[-1]
    assert last["workoutId"] == edited["id"]
    assert last["composition"]["displayName"] == "New name"
    assert sessions(client_a)[deleted["id"]]["scheduled_date"][:10] == day(2).isoformat()


def test_new_steps_the_phone_has_not_seen_are_not_taken_for_the_ones_on_the_watch(client_a, session_factory):
    """The move stores a waiting edit at once, the watch gets it later; and a
    session planned again starts without the history of the one it repeats."""
    plan = make_plan(client_a)
    ahead = queue(client_a, plan, 1, "Reps", "synced")
    lost = queue(client_a, plan, -10, "Lost", "synced")
    steps = [{"iterations": 1, "steps": [{"goal": {"type": "time", "value": 600}}]}]
    client_a.patch(f"/api/queue/{lost['id']}", json={"workoutData": {**lost["workout_data"], "blocks": steps}})
    new = {**ahead["workout_data"], "blocks": steps}
    client_a.post("/api/workouts/actions", json={"workoutId": ahead["id"], "action": "edit", "composition": new})
    choose(client_a, ill(client_a), "continue")

    def stored():
        with session_factory() as db:
            return {str(i.id): (i.title, i.workout_data) for i in db.query(WorkoutQueue)}

    assert stored()[ahead["id"]][1]["blocks"] == steps
    assert stored()[ahead["id"]][1][HISTORY_KEY][0]["until"] is None
    (again,) = [data for i, (title, data) in stored().items() if title == "Lost" and i != lost["id"]]
    assert HISTORY_KEY in stored()[lost["id"]][1] and HISTORY_KEY not in again

    for action in client_a.get("/api/workouts/actions").json():
        assert HISTORY_KEY not in action["composition"]
        assert client_a.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    assert stored()[ahead["id"]][1][HISTORY_KEY][0]["until"] is not None


def test_a_run_keeps_its_time_of_day_when_the_clocks_change():
    from zoneinfo import ZoneInfo

    from app.plan_return_service import _later

    before = datetime(2026, 3, 22, 7, 0, tzinfo=timezone.utc)  # 08:00 in Amsterdam
    assert _later(before, 1, ZoneInfo("Europe/Amsterdam")) == datetime(2026, 3, 29, 6, 0, tzinfo=timezone.utc)


def test_a_race_ahead_keeps_the_plan_where_it_is(client_a):
    plan = make_plan(client_a, metadata={
        "goals": [{"type": "race", "name": "Harbour Half", "race_date": day(27).isoformat(), "priority": "A"}],
        "phases": [{"name": "All", "weeks": "1-8"}],
    })
    run = queue(client_a, plan, 1, "Easy", "synced")
    s = ill(client_a)
    found = options(client_a, s)
    assert found["race"] == {"name": "Harbour Half", "date": day(27).isoformat()}
    assert {o["weeksMoved"] for o in found["options"]} == {0}

    made = choose(client_a, s, "continue").json()["planReturn"]
    assert (made["fromWeek"], made["weeksMoved"], made["resumesOn"]) == (3, 0, None)
    assert client_a.get(f"/api/plans/{plan['id']}").json()["metadata"] == plan["metadata"]
    assert sessions(client_a)[run["id"]]["scheduled_date"][:10] == day(1).isoformat()
    hint = client_a.get(CONTEXT).json()["setback_hint"]
    assert "can't move" in hint and "NOT changed" in hint


def test_a_plan_moves_once_but_keeping_the_dates_can_be_changed(client_a):
    plan = make_plan(client_a)
    s = ill(client_a)
    assert choose(client_a, s, "keep").status_code == 200
    assert choose(client_a, s, "continue").status_code == 200
    assert options(client_a, s)["options"] == []
    assert choose(client_a, s, "continue").status_code == 409
    assert client_a.get(f"/api/plans/{plan['id']}").json()["end_date"] == day(55).isoformat()


def test_nothing_to_choose(client_a, client_b):
    s = ill(client_a)
    assert options(client_a, s)["options"] == []  # no plan
    assert choose(client_a, s, "continue").status_code == 409

    make_plan(client_a)
    client_a.patch(f"{SETBACKS}/{s['id']}", json={"endDate": None})
    assert options(client_a, s)["options"] == []  # still ill
    assert choose(client_a, s, "continue").status_code == 409

    long_ago = ill(client_a, start=-27, end=-23)
    assert options(client_a, long_ago)["options"] == []
    assert client_b.get(f"{SETBACKS}/{s['id']}/plan-return").status_code == 404
    assert choose(client_b, s, "continue").status_code == 404
    assert choose(client_a, s, "sideways").status_code == 422


def test_a_strength_plan_is_never_the_one(client_a):
    make_plan(client_a, activityType="strength")
    assert options(client_a, ill(client_a))["planId"] is None


def test_the_coach_hears_what_was_chosen_and_what_is_left(client_a):
    make_plan(client_a)
    make_plan(client_a, start=30, end=80, name="Next Block", status="upcoming")
    s = ill(client_a)
    assert "return_to_plan" in client_a.get(CONTEXT).json()["setback_hint"]
    made = choose(client_a, s, "continue").json()["planReturn"]
    assert made["overlapsPlan"] == "Next Block"
    hint = client_a.get(CONTEXT).json()["setback_hint"]
    assert "Do not move it again" in hint and "Next Block" in hint and day(14).isoformat() in hint


def test_an_injury_alongside_the_illness_does_not_move_the_plan_again(client_a):
    plan = make_plan(client_a)
    injury = client_a.post(SETBACKS, json={
        "kind": "injury", "bodyPart": "Left calf",
        "startDate": day(-9).isoformat(), "endDate": day(-2).isoformat(),
    }).json()
    assert choose(client_a, ill(client_a), "continue").status_code == 200
    assert options(client_a, injury)["options"] == []
    assert choose(client_a, injury, "continue").status_code == 409
    assert client_a.get(f"/api/plans/{plan['id']}").json()["end_date"] == day(55).isoformat()


# --- What the first version got wrong ---


def at(monkeypatch, offset):
    """The athlete's today, this many days from the real one."""
    monkeypatch.setattr(local_day, "now", lambda: datetime.now(timezone.utc) + timedelta(days=offset))


def test_an_edit_the_phone_has_not_seen_brings_its_name_along(client_a):
    plan = make_plan(client_a)
    ahead = queue(client_a, plan, 1, "Old name", "synced")
    lost = queue(client_a, plan, -13, "Old tempo", "synced")
    for item, name in ((ahead, "New name"), (lost, "New tempo")):
        client_a.post("/api/workouts/actions", json={
            "workoutId": item["id"], "action": "edit",
            "composition": {**item["workout_data"], "displayName": name},
        })
    choose(client_a, ill(client_a), "continue")
    # The phone applies what is waiting, in order.
    for action in client_a.get("/api/workouts/actions").json():
        assert client_a.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    now = sessions(client_a)
    assert now[ahead["id"]]["title"] == "New name"
    assert now[ahead["id"]]["scheduled_date"][:10] == day(29).isoformat()
    (again,) = [i for i in now.values() if i["id"] not in (ahead["id"], lost["id"])]
    assert (again["title"], again["workout_data"]["displayName"]) == ("New tempo", "New tempo")


def test_a_label_of_its_own_survives_the_move(client_a):
    plan = make_plan(client_a)
    item = queue(client_a, plan, 1, "Easy", "synced")
    client_a.patch(f"/api/queue/{item['id']}", json={"title": "Easy (optional)"})
    client_a.post("/api/workouts/actions", json={
        "workoutId": item["id"], "action": "edit",
        "composition": {**item["workout_data"], "displayName": "Easy 30"},
    })
    choose(client_a, ill(client_a), "continue")
    assert sessions(client_a)[item["id"]]["title"] == "Easy (optional)"


def test_a_session_an_edit_is_bringing_into_the_lost_weeks_moves_too(client_a):
    # Planned in week 1, moved to week 5, and the phone has not picked that up.
    plan = make_plan(client_a)
    item = queue(client_a, plan, -27, "Long run", "synced")
    client_a.post("/api/workouts/actions", json={
        "workoutId": item["id"], "action": "edit",
        "composition": {**item["workout_data"], "scheduledDate": f"{day(1).isoformat()}T07:00:00Z"},
    })
    made = choose(client_a, ill(client_a), "continue").json()["planReturn"]
    assert made["sessionsMoved"] == 1
    assert sessions(client_a)[item["id"]]["scheduled_date"][:10] == day(29).isoformat()
    last = client_a.get("/api/workouts/actions").json()[-1]
    assert last["composition"]["scheduledDate"][:10] == day(29).isoformat()


def test_a_session_planned_again_keeps_its_fuelling_plan(client_a):
    plan = make_plan(client_a)
    lost = queue(client_a, plan, -13, "Long run", "synced")
    entries = [
        {"name": "Gel", "kind": "gel", "carbsG": 25, "atDistance": 8000},
        {"name": "Drink", "kind": "drink", "volumeMl": 500, "carbsG": 30},
    ]
    r = client_a.put(f"/api/workouts/queue/{lost['id']}/fuel", json={"entries": entries})
    assert r.status_code == 200, r.text
    choose(client_a, ill(client_a), "continue")
    (again,) = [i for i in sessions(client_a) if i != lost["id"]]

    def planned(session_id):
        found = client_a.get(f"/api/workouts/queue/{session_id}/fuel").json()
        return [{k: v for k, v in e.items() if k != "id"} for e in found["entries"]]

    assert planned(again) == planned(lost["id"])
    assert len(planned(again)) == 2


def test_a_run_done_this_morning_is_planned_again_with_the_rest(client_a):
    # Back today, in the week they fell ill in: the whole week comes again.
    plan = make_plan(client_a, start=-10, end=31)
    done = queue(client_a, plan, 0, "Easy", "completed")
    ahead = queue(client_a, plan, 1, "Long", "synced")
    made = choose(client_a, ill(client_a, start=-3, end=-1), "continue").json()["planReturn"]
    assert (made["weeksMoved"], made["sessionsMoved"], made["sessionsRepeated"]) == (1, 1, 1)
    now = sessions(client_a)
    assert now.pop(done["id"])["status"] == "completed"
    assert now.pop(ahead["id"])["scheduled_date"][:10] == day(8).isoformat()
    (again,) = now.values()
    assert (again["title"], again["scheduled_date"][:10]) == ("Easy", day(7).isoformat())


def test_a_relapse_does_not_plan_the_same_week_twice(client_a, monkeypatch):
    # Ill on the first two days of week 3; the plan goes on in week 4. Ill
    # again for the rest of week 3: week 4 is still where the plan goes on.
    plan = make_plan(client_a, start=-21, end=34)
    monday = queue(client_a, plan, -7, "Intervals", "synced")
    saturday = queue(client_a, plan, -2, "Long", "synced")
    at(monkeypatch, -5)
    assert choose(client_a, ill(client_a, start=-7, end=-6), "continue").json()["planReturn"]["weeksMoved"] == 1
    at(monkeypatch, 0)
    relapse = ill(client_a, start=-5, end=-1)
    assert options(client_a, relapse)["options"] == []
    assert choose(client_a, relapse, "continue").status_code == 409
    now = sessions(client_a)
    due = sorted((i["scheduled_date"][:10], i["title"]) for i in now.values() if i["status"] != "skipped")
    assert due == [(day(0).isoformat(), "Intervals"), (day(5).isoformat(), "Long")]
    assert now[monday["id"]]["status"] == "skipped" and now[saturday["id"]]["status"] == "synced"


def test_a_relapse_that_outlasts_the_easy_week_moves_on_from_where_the_plan_was(client_a, monkeypatch):
    # Ill in week 3 (plan goes on in week 5), and again until the middle of week 5.
    plan = make_plan(client_a, start=-31, end=24)
    queue(client_a, plan, -16, "Intervals", "synced")
    at(monkeypatch, -10)
    first = choose(client_a, ill(client_a, start=-17, end=-11), "continue").json()["planReturn"]
    assert (first["resumesOn"], first["weeksMoved"]) == (day(-3).isoformat(), 2)
    at(monkeypatch, 0)
    relapse = ill(client_a, start=-6, end=-1)
    found = options(client_a, relapse)
    # Not back into the weeks that were already planned again.
    assert [(o["choice"], o["fromWeek"], o["weeksMoved"]) for o in found["options"]] == [
        ("continue", 5, 1), ("keep", None, 0),
    ]
    assert choose(client_a, relapse, "continue").status_code == 200
    due = [i["scheduled_date"][:10] for i in sessions(client_a).values() if i["status"] != "skipped"]
    assert due == [day(5).isoformat()]


def test_a_next_block_that_has_started_meanwhile_is_named(client_a):
    # The plan ended while they were ill, and the next block began on its day.
    make_plan(client_a, start=-28, end=-4)
    make_plan(client_a, start=-3, end=40, name="Next Block", status="upcoming")
    made = choose(client_a, ill(client_a), "continue").json()["planReturn"]
    assert made["planName"] == "Spring Base"
    assert made["overlapsPlan"] == "Next Block"


def test_the_coach_is_not_sent_to_a_plan_that_is_not_there(client_a):
    ill(client_a)
    hint = client_a.get(CONTEXT).json()["setback_hint"]
    assert "Recovered from" in hint
    assert "return_to_plan" not in hint


def test_weeks_in_other_spellings_move():
    out = shifted_metadata({
        "phases": [
            {"name": "Base", "weeks": ["1", "2", "3"]},
            {"name": "Build", "weeks": "Weeks 4-5"},
            {"name": "Peak", "weeks": "week 6, 7"},
            {"name": "Taper", "weeks": [8.0]},
        ],
        "goals": [{"type": "long_run", "by_week": "7"}, {"type": "long_run", "by_week": 7.0}, {"by_week": "spring"}],
    }, pivot=3, weeks=2)
    assert [p["weeks"] for p in out["phases"]] == [["1", "2", "3"], [4, 5, 6, 7], [8, 9], [10]]
    assert [g["by_week"] for g in out["goals"]] == [9, 9, "spring"]


# --- What the plan was moved for, and what was taken out of it ---


def test_deleting_a_setback_and_logging_it_again_does_not_move_the_plan_again(client_a):
    plan = make_plan(client_a)
    queue(client_a, plan, -13, "Tempo", "synced")
    first = client_a.post(SETBACKS, json={
        "kind": "illness", "startDate": day(-14).isoformat(), "endDate": day(-1).isoformat(), "note": "Flu",
    }).json()
    client_a.put(f"{SETBACKS}/{first['id']}/checkins/{day(-3)}", json={"status": "worse", "note": "Fever"})
    assert choose(client_a, first, "continue").status_code == 200
    assert client_a.delete(f"{SETBACKS}/{first['id']}").status_code == 204

    # Gone for everyone who reads setbacks.
    assert client_a.get(SETBACKS).json() == []
    assert client_a.get(CONTEXT).json()["setbacks"] == []
    assert client_a.get(f"/api/plans/{plan['id']}/summary").json()["setbacks"] == []
    url = f"{SETBACKS}/{first['id']}"
    assert client_a.get(url).status_code == client_a.delete(url).status_code == 404
    assert client_a.get(f"{url}/plan-return").status_code == 404
    assert client_a.patch(url, json={"note": "x"}).status_code == 404

    again = ill(client_a)
    assert options(client_a, again)["options"] == []
    assert choose(client_a, again, "continue").status_code == 409
    assert client_a.get(f"/api/plans/{plan['id']}").json()["end_date"] == day(55).isoformat()
    live = [i for i in sessions(client_a).values() if i["status"] != "skipped"]
    assert [i["scheduled_date"][:10] for i in live] == [day(15).isoformat()]


def test_sending_a_deleted_setback_again_brings_it_back_with_its_move(client_a):
    make_plan(client_a)
    body = {"id": str(uuid.uuid4()), "kind": "illness", "startDate": day(-14).isoformat(), "endDate": day(-1).isoformat()}
    client_a.post(SETBACKS, json=body)
    choose(client_a, body, "continue")
    client_a.delete(f"{SETBACKS}/{body['id']}")
    again = client_a.post(SETBACKS, json=body).json()
    assert again["kind"] == "illness" and again["planReturn"]["weeksMoved"] == 4
    assert choose(client_a, again, "continue").status_code == 409


def test_what_is_kept_of_a_deleted_setback_says_nothing_about_health(client_a, session_factory):
    plan = make_plan(client_a)
    s = client_a.post(SETBACKS, json={
        "kind": "injury", "severity": "severe", "bodyPart": "Left calf", "note": "Tear",
        "startDate": day(-14).isoformat(), "endDate": day(-1).isoformat(),
    }).json()
    client_a.put(f"{SETBACKS}/{s['id']}/checkins/{day(-3)}", json={"status": "worse", "note": "Sore"})
    choose(client_a, s, "continue")
    client_a.delete(f"{SETBACKS}/{s['id']}")
    with session_factory() as db:
        (kept,) = db.scalars(select(Setback)).all()
        assert (kept.kind, kept.severity, kept.body_part, kept.note, kept.checkins) == (
            "removed", "moderate", None, None, [],
        )
        assert kept.start_date == kept.end_date == TODAY
    # Nothing left to remember once the plan is gone, nor when none was moved.
    client_a.delete(f"/api/plans/{plan['id']}")
    client_a.delete(f"{SETBACKS}/{ill(client_a)['id']}")
    with session_factory() as db:
        assert db.scalars(select(Setback)).all() == []


def test_a_session_the_coach_took_out_stays_out(client_a):
    plan = make_plan(client_a)
    deleted = queue(client_a, plan, -13, "Deleted", "synced")
    retired = queue(client_a, plan, -12, "Retired", "skipped")
    skipped = queue(client_a, plan, -11, "Skipped", "synced")
    skip(client_a, skipped)
    missed = queue(client_a, plan, -10, "Missed", "synced")
    action = client_a.post("/api/workouts/actions", json={"workoutId": deleted["id"], "action": "delete"}).json()
    assert client_a.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    made = choose(client_a, ill(client_a), "continue").json()["planReturn"]
    assert made["sessionsRepeated"] == 2
    known = {i["id"] for i in (deleted, retired, skipped, missed)}
    again = [i["title"] for i in sessions(client_a).values() if i["id"] not in known]
    assert sorted(again) == ["Missed", "Skipped"]


def test_sessions_pulled_forward_after_a_move_are_not_lost_in_a_relapse(client_a, monkeypatch):
    # Ill in week 3, going on in week 5. The coach brings it forward to week 4,
    # and the athlete is ill again there.
    plan = make_plan(client_a, start=-28, end=27)
    queue(client_a, plan, -13, "Intervals", "synced")
    at(monkeypatch, -7)
    first = choose(client_a, ill(client_a, start=-14, end=-8), "continue").json()["planReturn"]
    assert first["resumesOn"] == day(0).isoformat()
    (again,) = [i for i in sessions(client_a).values() if i["status"] != "skipped"]
    client_a.patch(f"/api/queue/{again['id']}", json={
        "workout_data": {**again["workout_data"], "scheduledDate": f"{day(-6).isoformat()}T07:00:00Z"},
    })
    at(monkeypatch, 0)
    relapse = ill(client_a, start=-7, end=-1)
    assert options(client_a, relapse)["options"][0]["fromWeek"] == 4
    assert choose(client_a, relapse, "continue").json()["planReturn"]["sessionsRepeated"] == 1
    live = [i for i in sessions(client_a).values() if i["status"] != "skipped"]
    assert [(i["title"], i["scheduled_date"][:10]) for i in live] == [("Intervals", day(8).isoformat())]


def test_a_session_pulled_forward_and_then_skipped_is_not_lost_either(client_a, monkeypatch):
    plan = make_plan(client_a, start=-28, end=27)
    queue(client_a, plan, -13, "Intervals", "synced")
    at(monkeypatch, -7)
    choose(client_a, ill(client_a, start=-14, end=-8), "continue")
    (again,) = [i for i in sessions(client_a).values() if i["status"] != "skipped"]
    earlier = f"{day(-6).isoformat()}T07:00:00Z"
    client_a.patch(f"/api/queue/{again['id']}", json={"workout_data": {**again["workout_data"], "scheduledDate": earlier}})
    at(monkeypatch, 0)
    skip(client_a, {**again, "scheduled_date": earlier})
    assert choose(client_a, ill(client_a, start=-7, end=-1), "continue").json()["planReturn"]["sessionsRepeated"] == 1


def test_easy_runs_planned_in_the_empty_weeks_do_not_hold_the_plan_up(client_a, monkeypatch):
    plan = make_plan(client_a, start=-28, end=27)
    queue(client_a, plan, -13, "Intervals", "synced")
    at(monkeypatch, -7)
    choose(client_a, ill(client_a, start=-14, end=-8), "continue")
    queue(client_a, plan, -3, "Easy", "synced")
    at(monkeypatch, 0)
    assert options(client_a, ill(client_a, start=-3, end=-1))["options"] == []


def test_a_date_off_the_calendar_does_not_stop_the_plan(client_a, session_factory):
    plan = make_plan(client_a)
    lost = queue(client_a, plan, -13, "Tempo", "synced")
    never = queue(client_a, plan, 3, "Never", "synced")
    with session_factory() as db:
        # In an edit the phone never picked up, and in a row from before such a date was refused.
        item = db.get(WorkoutQueue, uuid.UUID(never["id"]))
        db.add(WorkoutAction(
            user_id=item.user_id, workout_id=item.id, action="edit",
            composition={**item.workout_data, "scheduledDate": "9999-12-31T23:59:59Z"},
        ))
        db.add(WorkoutQueue(
            user_id=item.user_id, plan_id=item.plan_id, activity_type="running", title="Someday", status="pending",
            scheduled_date=datetime(9999, 12, 31, tzinfo=timezone.utc),
        ))
        db.commit()
    made = choose(client_a, ill(client_a), "continue")
    assert made.status_code == 200, made.text
    assert made.json()["planReturn"]["sessionsRepeated"] == 1
    assert client_a.get("/api/queue/pending").json()[-1]["title"] == lost["title"]


@pytest.mark.parametrize("seed", range(100))
def test_in_any_history_a_session_is_ahead_once_and_never_lost(session_factory, user_a, seed):
    """An athlete who does every session unless they are ill, falls ill two or
    three times and picks the plan up again each time, with a coach who
    edits, deletes and pulls forward in between."""
    rng = random.Random(seed)
    start = date(2026, 1, 5) + timedelta(days=rng.randrange(7))
    base = rng.choice([0, 1])
    weeks = 8
    with session_factory() as db:
        user = db.get(User, user_a[0])
        plan = Plan(
            user_id=user.id, name="Block", activity_type="running", status="active", start_date=start,
            end_date=start + timedelta(days=weeks * 7 - 1),
            metadata_={"phases": [
                {"name": "One", "weeks": [base, base + 1, base + 2]},
                {"name": "Two", "weeks": [base + w for w in range(3, weeks)]},
            ]},
        )
        db.add(plan)
        db.flush()

        def add(title, on):
            when = datetime(on.year, on.month, on.day, 7, tzinfo=timezone.utc)
            db.add(WorkoutQueue(
                user_id=user.id, plan_id=plan.id, activity_type="running", title=title,
                status=rng.choice(["pending", "synced"]), scheduled_date=when,
                workout_data={"displayName": title, "scheduledDate": when.strftime("%Y-%m-%dT%H:%M:%SZ")},
            ))

        titles = [f"{w}-{d}" for w in range(weeks) for d in sorted(rng.sample(range(7), 3))]
        for title in titles:
            week, weekday = map(int, title.split("-"))
            add(title, start + timedelta(days=week * 7 + weekday))
        db.commit()

        taken_out, done = set(), set()

        def live():
            q = select(WorkoutQueue).where(WorkoutQueue.status.not_in(["completed", "skipped"]))
            return db.scalars(q.order_by(WorkoutQueue.scheduled_date)).all()

        def live_until(before, sick=()):
            """Days pass: what falls on a good day is done."""
            for item in live():
                on = item.scheduled_date.date()
                if on < before and not any(a <= on <= b for a, b in sick):
                    item.status = "completed"
                    done.add(item.title)
                elif on < before and rng.random() < 0.3:
                    item.status = "skipped"
                    db.add(WorkoutFeedback(
                        id=uuid.uuid4(), user_id=user.id, workout_id=item.id, workout_name=item.title,
                        scheduled_date=item.scheduled_date, detected_at=item.scheduled_date,
                        reason="sick", action="skip", dismissed=False,
                    ))
            db.commit()

        def phone_syncs():
            for action in db.scalars(select(WorkoutAction).order_by(WorkoutAction.created_at)).all():
                item = db.get(WorkoutQueue, action.workout_id)
                if action.action == "delete":
                    item.status = "skipped" if item.status != "completed" else item.status
                else:
                    item.workout_data = action.composition
                    item.scheduled_date = datetime.fromisoformat(action.composition["scheduledDate"])
                db.delete(action)
            db.commit()

        def check(where):
            waiting = {a.workout_id for a in db.scalars(select(WorkoutAction).where(WorkoutAction.action == "delete"))}
            ahead = Counter(i.title for i in live() if i.title != "Easy" and i.id not in waiting)
            assert not [t for t, n in ahead.items() if n > 1], where
            assert not set(ahead) & taken_out, where
            assert set(titles) - taken_out - done <= set(ahead), where
            numbers = [w for p in plan.metadata_["phases"] for w in p["weeks"]]
            assert numbers == list(range(base, base + len(numbers))), where
            assert len(numbers) * 7 == (plan.end_date - start).days + 1, where

        today = start
        sick = []
        for n in range(rng.choice([2, 3])):
            first = today + timedelta(days=rng.randrange(0, 12))
            last = first + timedelta(days=rng.randrange(0, 18))
            today = last + timedelta(days=rng.randrange(0, 9))
            sick.append((first, last))
            live_until(max(today, last + timedelta(days=1)), sick)
            setback = Setback(user_id=user.id, kind="illness", severity="moderate", start_date=first, end_date=last)
            db.add(setback)
            db.commit()
            options = options_for(db, user, setback, today).options
            # Always one that brings the lost sessions back.
            choices = [o.choice for o in options if o.choice != "keep"]
            if choices:
                assert apply_choice(db, user, setback, rng.choice(choices), today) is not None
                db.commit()
            check(f"setback {n}")

            if rng.random() < 0.3:
                # Logged anew, the same days move nothing.
                same = Setback(user_id=user.id, kind="injury", severity="mild", start_date=first, end_date=last)
                db.add(same)
                db.commit()
                if choices:
                    assert options_for(db, user, same, today).options == []
                db.delete(same)
                db.commit()
            if rng.random() < 0.5:
                phone_syncs()
            ahead = [
                i for i in live()
                if i.title != "Easy" and i.title not in taken_out and i.scheduled_date.date() > today
            ]
            if ahead and rng.random() < 0.4:
                # The coach takes one out, through the watch or by its status.
                item = rng.choice(ahead)
                taken_out.add(item.title)
                if item.status == "synced":
                    db.add(WorkoutAction(user_id=user.id, workout_id=item.id, action="delete"))
                else:
                    item.status = "skipped"
                db.commit()
                ahead = [i for i in ahead if i is not item]
            if ahead and rng.random() < 0.4:
                # The coach pulls the rest forward by whole weeks, as far as tomorrow.
                by = timedelta(days=((ahead[0].scheduled_date.date() - today).days - 1) // 7 * 7)
                for item in ahead:
                    when = item.scheduled_date - by
                    data = {**item.workout_data, "scheduledDate": when.strftime("%Y-%m-%dT%H:%M:%SZ")}
                    if item.status == "synced":
                        db.add(WorkoutAction(
                            user_id=user.id, workout_id=item.id, action="edit",
                            composition={**data, "id": str(item.id)},
                        ))
                        # Now or later, but the athlete runs it on the new day.
                        if rng.random() < 0.5:
                            continue
                    item.workout_data, item.scheduled_date = data, when
                db.commit()
            if rng.random() < 0.4:
                add("Easy", today + timedelta(days=rng.randrange(1, 7)))
                db.commit()
