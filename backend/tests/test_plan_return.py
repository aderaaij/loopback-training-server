"""Picking a plan up again after a setback: the arithmetic
(app/plan_return.py), and what the choice does to the plan and its sessions."""

import uuid
from datetime import date, datetime, timedelta, timezone

from app import local_day
from app.plan_return import shifted_metadata, shifts, suggested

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
    skipped = queue(client_a, plan, -11, "Week 3 long", "skipped")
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
