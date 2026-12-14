"""GET /api/plans/{id}/summary: how a plan went, worked out from the workouts
and daily metrics of its days. The arithmetic is app/plan_summary.py; the
first half of this file tests it on its own, the second through the route."""

import uuid
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, update

from app import local_day, plan_summary
from app.main import app
from app.models.plan import Plan
from app.plan_summary import Run, Window

# ── the arithmetic ──────────────────────────────────────────────────────────

START = date(2026, 3, 5)  # a Thursday, on purpose


def d(day: str) -> date:
    return date.fromisoformat(day)


def run(day: str, km: float | None, minutes: float = 30, planned: bool = False) -> Run:
    return Run(
        id=uuid.uuid4(),
        day=d(day),
        distance=None if km is None else km * 1000,
        duration=minutes * 60,
        planned=planned,
    )


def weeks_for(first: str, last: str, runs: list[Run]):
    weeks = plan_summary.weeks_of(Window(d(first), d(last), False))
    plan_summary.tally(weeks, runs)
    return weeks


def test_the_days_counted_end_where_the_plan_did():
    today = d("2026-05-01")
    # Over, and never wrapped up: its own dates.
    assert plan_summary.window(START, d("2026-04-08"), None, today) == Window(START, d("2026-04-08"), False)
    # Wrapped up before the end date: stops that day.
    assert plan_summary.window(START, d("2026-04-08"), d("2026-03-30"), today).last == d("2026-03-30")
    # Wrapped up after it (the athlete got round to it late): still the end date.
    assert plan_summary.window(START, d("2026-04-08"), d("2026-04-20"), today).last == d("2026-04-08")
    # Still running, or without an end: up to today, and it says so.
    assert plan_summary.window(START, d("2026-06-01"), None, today) == Window(START, today, True)
    assert plan_summary.window(START, None, None, today) == Window(START, today, True)
    # No end date, wrapped up: that day.
    assert plan_summary.window(START, None, d("2026-04-02"), today) == Window(START, d("2026-04-02"), False)


def test_a_plan_stopped_when_it_was_wrapped_up_or_else_when_it_was_last_changed():
    changed = d("2026-04-12")
    # Wrapped up: that day, whatever was changed afterwards.
    assert plan_summary.stopped_on("completed", d("2026-04-02"), changed) == d("2026-04-02")
    assert plan_summary.stopped_on("active", d("2026-04-02"), changed) == d("2026-04-02")
    # Closed by its status alone: over by its last change.
    for status in ("completed", "archived", "abandoned", "Archived"):
        assert plan_summary.stopped_on(status, None, changed) == changed
    # Not closed: nothing is known, and its dates decide.
    for status in ("active", "upcoming", "paused", "", None):
        assert plan_summary.stopped_on(status, None, changed) is None
    assert plan_summary.stopped_on("archived", None, None) is None


def test_a_plan_that_has_not_started_has_no_days():
    span = plan_summary.window(d("2026-06-01"), d("2026-07-01"), None, d("2026-05-01"))
    assert span.days == 0
    assert plan_summary.weeks_of(span) == []


def test_a_week_is_seven_days_from_the_start_date():
    weeks = plan_summary.weeks_of(Window(START, d("2026-04-12"), False))  # 39 days
    assert [(w.week, w.start_date.isoformat(), w.end_date.isoformat(), w.days, w.complete) for w in weeks] == [
        (1, "2026-03-05", "2026-03-11", 7, True),
        (2, "2026-03-12", "2026-03-18", 7, True),
        (3, "2026-03-19", "2026-03-25", 7, True),
        (4, "2026-03-26", "2026-04-01", 7, True),
        (5, "2026-04-02", "2026-04-08", 7, True),
        (6, "2026-04-09", "2026-04-12", 4, False),
    ]


def test_runs_are_added_up_in_their_week_and_outside_ones_left_out():
    weeks = weeks_for(
        "2026-03-05",
        "2026-03-18",
        [
            run("2026-03-04", 9),  # the day before
            run("2026-03-05", 5, minutes=30),
            run("2026-03-11", 8, minutes=50),
            run("2026-03-12", None, minutes=40),  # a treadmill run that recorded no distance
            run("2026-03-19", 9),  # the day after
        ],
    )
    first, second = weeks
    assert (first.workouts, first.distance, first.duration, first.longest_distance) == (2, 13000, 4800, 8000)
    assert (second.workouts, second.distance, second.duration, second.longest_distance) == (1, 0, 2400, None)


def test_first_best_and_last_week():
    weeks = weeks_for(
        "2026-03-05",
        "2026-04-12",
        [
            # Week 1 is idle: the plan opened with a few days off.
            run("2026-03-13", 12),
            run("2026-03-20", 20),
            run("2026-03-27", 20),  # as much as week 3: the earlier one is "best"
            run("2026-04-03", 15),
            run("2026-04-10", 18),  # the last, four-day week
        ],
    )
    change = plan_summary.change(weeks, lambda w: w.distance)
    assert change == {
        "first": {"week": 2, "value": 12000},
        "best": {"week": 3, "value": 20000},
        "last": {"week": 5, "value": 15000},
    }


def test_a_plan_that_petered_out_ends_low_and_one_without_runs_has_no_change():
    weeks = weeks_for("2026-03-05", "2026-03-25", [run("2026-03-06", 10)])
    assert plan_summary.change(weeks, lambda w: w.distance)["last"] == {"week": 3, "value": 0}
    assert plan_summary.change(weeks_for("2026-03-05", "2026-03-25", []), lambda w: w.distance) is None


def test_an_incomplete_week_can_be_the_best_and_is_the_last_only_when_alone():
    weeks = weeks_for("2026-03-05", "2026-03-15", [run("2026-03-06", 5), run("2026-03-13", 9)])
    change = plan_summary.change(weeks, lambda w: w.distance)
    assert change["best"] == {"week": 2, "value": 9000}
    assert change["last"] == {"week": 1, "value": 5000}

    short = weeks_for("2026-03-05", "2026-03-08", [run("2026-03-06", 5)])
    assert plan_summary.change(short, lambda w: w.distance)["last"] == {"week": 1, "value": 5000}


def test_readings_first_last_and_highest():
    got = plan_summary.readings(
        [(d("2026-03-20"), 43.4), (d("2026-03-06"), 41.2), (d("2026-03-10"), None), (d("2026-04-05"), 43.1)]
    )
    assert got["first"] == {"date": d("2026-03-06"), "value": 41.2}
    assert got["last"] == {"date": d("2026-04-05"), "value": 43.1}
    assert got["highest"] == {"date": d("2026-03-20"), "value": 43.4}
    assert got["readings"] == 3
    assert [p["date"].isoformat() for p in got["series"]] == ["2026-03-06", "2026-03-20", "2026-04-05"]
    assert plan_summary.readings([(d("2026-03-06"), None)]) is None


def test_resting_heart_rate_compares_the_two_ends():
    span = Window(START, d("2026-04-08"), False)
    points = [
        (d("2026-03-05"), 52.0), (d("2026-03-06"), 51.0), (d("2026-03-07"), 53.0),
        (d("2026-03-20"), 60.0),  # the middle is in neither average
        (d("2026-04-02"), 48.0), (d("2026-04-04"), 49.0), (d("2026-04-06"), 47.0), (d("2026-04-08"), 48.0),
    ]
    assert plan_summary.ends_compared(points, span) == {
        "first": {"value": 52.0, "days": 3},
        "last": {"value": 48.0, "days": 4},
    }
    # Two readings at one end is not an average worth showing.
    assert plan_summary.ends_compared(points[1:], span) is None
    # A plan shorter than the two weeks compared has no two ends.
    assert plan_summary.ends_compared(points, Window(START, d("2026-03-17"), False)) is None


GOALS = {
    "goals": [
        {"type": "weekly_volume", "unit": "km", "target": 20, "by_week": 1},
        {"type": "long_run", "unit": "km", "target": 13, "by_week": 4},
        {"type": "frequency", "unit": "runs/week", "target": 4},
        {"type": "quality_effort", "detail": "Thursday sessions land at effort 7-8"},
        "not an object",
        {"type": "weekly_volume", "unit": "mi", "target": 12.5},
        {"type": "weekly_volume", "target": 20},  # no unit: not guessed
        {"type": "long_run", "unit": "km", "target": "as far as feels right"},
        {"type": "event", "name": "Spring 10K", "date": "2026-03-28"},
    ]
}


def measured_goals():
    weeks = weeks_for(
        "2026-03-05",
        "2026-04-08",
        [
            run("2026-03-06", 5), run("2026-03-08", 8),
            run("2026-03-13", 6), run("2026-03-15", 10), run("2026-03-17", 4),
            run("2026-03-27", 7), run("2026-03-29", 12.96),
            run("2026-04-04", 12), run("2026-04-07", 6),
        ],
    )
    return plan_summary.goals(GOALS, weeks)


def test_goals_the_workouts_can_answer_are_measured():
    goals = measured_goals()
    by_position = {g["position"]: g for g in goals}

    # Reached in week 2. The plan asked for it by week 1 and is not held to that.
    assert by_position[1]["measured"] == {"actual": 20.0, "met": True, "week": 2}
    assert by_position[1]["by_week"] == 1
    # 12.96 km shows as 13.0 and counts.
    assert by_position[2]["measured"] == {"actual": 13.0, "met": True, "week": 4}
    # Three runs in the best week, four asked.
    assert by_position[3]["measured"] == {"actual": 3.0, "met": False, "week": 2}
    # 20 km is 12.4 miles: short of 12.5.
    assert by_position[6]["measured"] == {"actual": 12.4, "met": False, "week": 2}


def test_goals_they_cannot_answer_are_returned_as_written():
    by_position = {g["position"]: g for g in measured_goals()}
    # The entry that is not an object keeps its number and is left out.
    assert sorted(by_position) == [1, 2, 3, 4, 6, 7, 8, 9]

    assert by_position[4] == {
        "position": 4,
        "type": "quality_effort",
        "target": None,
        "unit": None,
        "by_week": None,
        "description": "Thursday sessions land at effort 7-8",
        "measured": None,
        "outcome": None,
    }
    assert by_position[7]["measured"] is None
    assert by_position[8]["measured"] is None and by_position[8]["target"] == "as far as feels right"
    assert by_position[9]["description"] == "Spring 10K"


def test_goals_that_are_not_a_list_are_no_goals():
    assert plan_summary.goals({"goals": {"race_date": "2026-10-11"}}, []) == []
    assert plan_summary.goals({}, []) == []
    assert plan_summary.goals(None, []) == []


def test_the_coachs_outcome_is_put_beside_its_goal():
    weeks = weeks_for("2026-03-05", "2026-03-11", [run("2026-03-06", 5)])
    goals = plan_summary.goals(GOALS, weeks, {4: {"outcome": "partly", "note": "Two of four."}})
    assert next(g for g in goals if g["position"] == 4)["outcome"] == {"outcome": "partly", "note": "Two of four."}
    assert next(g for g in goals if g["position"] == 1)["outcome"] is None


def test_the_wrap_up_stamp_is_read_with_care():
    read = plan_summary.completion
    assert read({"completion": {"completed_on": "2026-04-02", "rating": 4, "feedback": " Good block. "}}) == {
        "completed_on": d("2026-04-02"),
        "rating": 4,
        "feedback": "Good block.",
    }
    assert read({"completion": {"completed_on": "soon", "rating": 9, "feedback": ""}}) is None
    assert read({"completion": {"rating": True}}) is None
    assert read({"completion": "done"}) is None
    assert read({}) is None


def test_a_setbacks_days_inside_the_plan():
    span = Window(START, d("2026-04-08"), False)
    today = d("2026-05-01")
    assert plan_summary.days_inside(d("2026-03-19"), d("2026-03-24"), span, today) == 6
    assert plan_summary.days_inside(d("2026-03-01"), d("2026-03-06"), span, today) == 2
    # Still going on: runs to the plan's last day.
    assert plan_summary.days_inside(d("2026-04-07"), None, span, today) == 2


# ── through the route ───────────────────────────────────────────────────────

TODAY = "2026-05-01T09:00:00+00:00"


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    instant = datetime.fromisoformat(TODAY)
    monkeypatch.setattr(local_day, "now", lambda: instant)


def make_plan(client, start="2026-03-05", end="2026-04-08", activity="running", metadata=None, **more):
    body = {"name": "Spring base", "activityType": activity, "startDate": start, "metadata": metadata or {}, **more}
    if end:
        body["endDate"] = end
    r = client.post("/api/plans", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def session(client, plan_id, day):
    r = client.post(
        "/api/queue",
        json={"activityType": "running", "title": "Run", "planId": plan_id, "scheduledDate": f"{day}T08:00:00+00:00"},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload(client, day, km, minutes=40, activity="running", session_id=None, at="08:00:00+00:00", zone=None):
    started = datetime.fromisoformat(f"{day}T{at}")
    body = {
        "id": str(uuid.uuid4()),
        "activityType": activity,
        "startDate": started.isoformat(),
        "endDate": (started + timedelta(minutes=minutes)).isoformat(),
        "duration": minutes * 60,
        "totalDistance": km * 1000,
    }
    if session_id:
        body["planWorkoutId"] = session_id
    if zone:
        body["timeZone"] = zone
    r = client.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text
    return body["id"]


def metrics(client, rows):
    r = client.post("/api/health/metrics", json={"metrics": rows})
    assert r.status_code == 200, r.text


def summary(client, plan_id):
    r = client.get(f"/api/plans/{plan_id}/summary")
    assert r.status_code == 200, r.text
    return r.json()


def a_block(client):
    """A five-week plan with nine runs, five of them its own sessions."""
    plan_id = make_plan(client, metadata=GOALS)
    planned = [("2026-03-06", 5), ("2026-03-08", 8), ("2026-03-13", 6), ("2026-03-15", 10), ("2026-03-29", 12.96)]
    for day, km in planned:
        upload(client, day, km, session_id=session(client, plan_id, day))
    session(client, plan_id, "2026-03-22")  # never run
    for day, km in [("2026-03-17", 4), ("2026-03-27", 7), ("2026-04-04", 12), ("2026-04-07", 6)]:
        upload(client, day, km)
    # Not this plan's: the days either side, and a ride inside it.
    upload(client, "2026-03-04", 9)
    upload(client, "2026-04-09", 9)
    upload(client, "2026-03-10", 30, activity="cycling")
    return plan_id


def test_a_finished_plan_in_figures(client_a):
    plan_id = a_block(client_a)
    got = summary(client_a, plan_id)

    assert (got["start_date"], got["end_date"], got["days"], got["in_progress"]) == (
        "2026-03-05", "2026-04-08", 35, False,
    )
    assert (got["name"], got["activity_type"], got["status"], got["timezone"]) == (
        "Spring base", "running", "active", "UTC",
    )
    assert got["sessions"] == client_a.get(f"/api/plans/{plan_id}").json()["progress"]

    totals = got["totals"]
    assert (totals["workouts"], totals["planned_workouts"], totals["extra_workouts"]) == (9, 5, 4)
    assert totals["distance"] == pytest.approx(70960)
    assert totals["duration"] == 9 * 40 * 60
    assert totals["longest"]["date"] == "2026-03-29" and totals["longest"]["distance"] == pytest.approx(12960)

    assert [(w["week"], w["workouts"], round(w["distance"])) for w in got["weeks"]] == [
        (1, 2, 13000), (2, 3, 20000), (3, 0, 0), (4, 2, 19960), (5, 2, 18000),
    ]
    assert got["weeks"][2]["longest_distance"] is None

    assert got["weekly_distance"] == {
        "first": {"week": 1, "value": 13000},
        "best": {"week": 2, "value": 20000},
        "last": {"week": 5, "value": 18000},
    }
    assert got["longest_run"]["first"] == {"week": 1, "value": 8000}
    assert got["longest_run"]["best"]["week"] == 4
    assert got["longest_run"]["last"] == {"week": 5, "value": 12000}

    goals = {g["position"]: g for g in got["goals"]}
    assert goals[1]["measured"] == {"actual": 20.0, "met": True, "week": 2}
    assert goals[2]["measured"] == {"actual": 13.0, "met": True, "week": 4}
    assert goals[3]["measured"] == {"actual": 3.0, "met": False, "week": 2}
    assert goals[4]["measured"] is None

    assert got["completion"] is None and got["review"] is None


def test_vo2_max_resting_heart_rate_and_setbacks_of_its_days(client_a):
    plan_id = a_block(client_a)
    metrics(
        client_a,
        [
            {"date": "2026-03-01", "vo2Max": 40.0, "restingHeartRate": 55},  # before the plan
            {"date": "2026-03-05", "restingHeartRate": 52},
            {"date": "2026-03-06", "vo2Max": 41.2, "restingHeartRate": 51},
            {"date": "2026-03-07", "restingHeartRate": 53},
            {"date": "2026-03-20", "vo2Max": 43.4},
            {"date": "2026-04-02", "restingHeartRate": 48},
            {"date": "2026-04-04", "restingHeartRate": 49},
            {"date": "2026-04-05", "vo2Max": 43.1, "restingHeartRate": 47},
            {"date": "2026-04-08", "restingHeartRate": 48},
            {"date": "2026-04-10", "vo2Max": 45.0},  # after it
        ],
    )
    for body in (
        {"kind": "illness", "startDate": "2026-02-10", "endDate": "2026-02-14"},  # before the plan
        {"kind": "illness", "startDate": "2026-03-19", "endDate": "2026-03-24", "severity": "mild"},
        {"kind": "injury", "startDate": "2026-04-07", "bodyPart": "left calf"},  # still going on
    ):
        assert client_a.post("/api/setbacks", json=body).status_code == 201

    got = summary(client_a, plan_id)

    vo2 = got["vo2_max"]
    assert vo2["first"] == {"date": "2026-03-06", "value": 41.2}
    assert vo2["last"] == {"date": "2026-04-05", "value": 43.1}
    assert vo2["highest"] == {"date": "2026-03-20", "value": 43.4}
    assert vo2["readings"] == 3 and len(vo2["series"]) == 3

    assert got["resting_heart_rate"] == {"first": {"value": 52.0, "days": 3}, "last": {"value": 48.0, "days": 4}}

    assert got["setbacks"] == [
        {"kind": "illness", "severity": "mild", "start_date": "2026-03-19", "end_date": "2026-03-24",
         "body_part": None, "days": 6},
        {"kind": "injury", "severity": "moderate", "start_date": "2026-04-07", "end_date": None,
         "body_part": "left calf", "days": 2},
    ]


def test_without_readings_the_figures_are_null_not_missing(client_a):
    got = summary(client_a, a_block(client_a))
    assert got["vo2_max"] is None and got["resting_heart_rate"] is None and got["setbacks"] == []


def test_a_workout_counts_on_its_own_day(client_a):
    """The plan ends on 8 April. A run that starts at 23:30 UTC that day was
    done on the 9th where it was recorded (Lisbon, an hour ahead in April),
    and on the 8th when the recording names no zone."""
    plan_id = make_plan(client_a)
    upload(client_a, "2026-04-08", 5, at="23:30:00+00:00", zone="Europe/Lisbon")
    assert summary(client_a, plan_id)["totals"]["workouts"] == 0
    upload(client_a, "2026-04-08", 6, at="23:30:00+00:00")
    assert summary(client_a, plan_id)["totals"]["distance"] == 6000


def test_a_plan_wrapped_up_early_stops_that_day(client_a):
    plan_id = make_plan(client_a, start="2026-04-01", end="2026-05-20")
    upload(client_a, "2026-04-03", 5)
    r = client_a.post(f"/api/plans/{plan_id}/complete", json={"rating": 4, "feedback": "Cut short, and fine."})
    assert r.status_code == 200, r.text

    got = summary(client_a, plan_id)
    assert (got["end_date"], got["in_progress"], got["status"]) == ("2026-05-01", False, "completed")
    assert got["completion"] == {"completed_on": "2026-05-01", "rating": 4, "feedback": "Cut short, and fine."}


def test_a_plan_closed_without_a_wrap_up_stops_when_it_was_last_changed(client_a, session_factory):
    """The coach archived it mid-block and left its end date weeks ahead.
    The runs after that belong to what came next."""
    plan_id = make_plan(client_a, start="2026-04-01", end="2026-06-30")
    upload(client_a, "2026-04-03", 5)
    upload(client_a, "2026-04-20", 8)
    assert client_a.patch(f"/api/plans/{plan_id}", json={"status": "archived"}).status_code == 200
    # The moment of that change, which the database stamped with its own clock.
    with session_factory() as db:
        db.execute(
            update(Plan).where(Plan.id == uuid.UUID(plan_id)).values(updated_at=datetime.fromisoformat("2026-04-12T10:00:00+00:00"))
        )
        db.commit()

    got = summary(client_a, plan_id)
    assert (got["end_date"], got["in_progress"], got["completion"]) == ("2026-04-12", False, None)
    assert got["totals"]["workouts"] == 1
    assert [(w["week"], w["days"], w["complete"]) for w in got["weeks"]] == [(1, 7, True), (2, 5, False)]

    # Changed again after its end date: the end date stands.
    with session_factory() as db:
        db.execute(
            update(Plan)
            .where(Plan.id == uuid.UUID(plan_id))
            .values(end_date=date(2026, 4, 10), updated_at=datetime.fromisoformat("2026-04-25T10:00:00+00:00"))
        )
        db.commit()
    assert summary(client_a, plan_id)["end_date"] == "2026-04-10"


def test_a_running_plan_is_counted_up_to_today(client_a):
    plan_id = make_plan(client_a, start="2026-04-20", end="2026-06-01")
    upload(client_a, "2026-04-21", 5)
    got = summary(client_a, plan_id)
    assert (got["end_date"], got["in_progress"]) == ("2026-05-01", True)
    assert [(w["week"], w["days"], w["complete"]) for w in got["weeks"]] == [(1, 7, True), (2, 5, False)]


def test_a_plan_that_has_not_started_has_nothing_yet(client_a):
    got = summary(client_a, make_plan(client_a, start="2026-06-01", end="2026-07-01", status="upcoming", metadata=GOALS))
    assert got["weeks"] == [] and got["days"] == 0
    assert got["totals"]["workouts"] == 0 and got["totals"]["longest"] is None
    assert got["weekly_distance"] is None and got["longest_run"] is None and got["vo2_max"] is None
    assert [g["measured"] for g in got["goals"]] == [None] * 8


def test_a_strength_plan_counts_its_gym_workouts(client_a):
    plan_id = make_plan(client_a, activity="strength")
    upload(client_a, "2026-03-09", 0, activity="traditionalStrength")
    upload(client_a, "2026-03-10", 5)  # a run is not part of a strength plan
    assert summary(client_a, plan_id)["totals"]["workouts"] == 1


def test_another_athletes_plan_is_not_found(client_a, client_b):
    plan_id = a_block(client_a)
    assert client_b.get(f"/api/plans/{plan_id}/summary").status_code == 404
    assert client_a.get(f"/api/plans/{uuid.uuid4()}/summary").status_code == 404


def test_only_the_athletes_own_workouts_are_counted(client_a, client_b):
    plan_id = make_plan(client_a)
    upload(client_b, "2026-03-10", 12)
    metrics(client_b, [{"date": "2026-03-10", "vo2Max": 50.0}])
    got = summary(client_a, plan_id)
    assert got["totals"]["workouts"] == 0 and got["vo2_max"] is None


# ── what the coach is given ─────────────────────────────────────────────────


def coach_of(client) -> TestClient:
    r = client.post("/api/auth/tokens", json={"name": "Coach · Claude", "scope": "coach"})
    assert r.status_code == 201, r.text
    c = TestClient(app)
    c.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return c


def with_metrics(client):
    plan_id = a_block(client)
    metrics(
        client,
        [{"date": f"2026-03-{day:02d}", "vo2Max": 41.0 + day / 10, "restingHeartRate": 50} for day in (5, 6, 7)]
        + [{"date": f"2026-04-{day:02d}", "restingHeartRate": 48} for day in (2, 4, 6)],
    )
    assert client.post("/api/setbacks", json={"kind": "illness", "startDate": "2026-03-19"}).status_code == 201
    return plan_id


def test_the_coach_reads_the_whole_summary_when_everything_is_shared(client_a):
    plan_id = with_metrics(client_a)
    got = summary(coach_of(client_a), plan_id)
    assert got == summary(client_a, plan_id)
    assert got["vo2_max"]["readings"] == 3 and got["resting_heart_rate"] and got["setbacks"]


@pytest.mark.parametrize(
    "shared, absent",
    [
        (["training", "recovery"], {"vo2_max"}),
        (["training", "body"], {"resting_heart_rate", "setbacks"}),
        (["training"], {"vo2_max", "resting_heart_rate", "setbacks"}),
    ],
)
def test_what_the_athlete_does_not_share_is_absent_for_the_coach(client_a, shared, absent):
    plan_id = with_metrics(client_a)
    assert client_a.put("/api/me/data-consent", json={"domains": shared}).status_code == 200

    got = summary(coach_of(client_a), plan_id)
    gated = {"vo2_max", "resting_heart_rate", "setbacks"}
    assert gated - set(got) == absent
    # Everything else is as the athlete sees it.
    own = summary(client_a, plan_id)
    assert gated <= set(own)
    assert {k: v for k, v in got.items() if k not in gated} == {k: v for k, v in own.items() if k not in gated}

    # A full token that says it asks for the coach is held to the same.
    scoped = client_a.get(f"/api/plans/{plan_id}/summary", headers={"X-Consent-Scope": "coach"}).json()
    assert gated - set(scoped) == absent


# ── cost ────────────────────────────────────────────────────────────────────


def test_it_never_reads_a_workouts_samples(client_a, engine):
    plan_id = a_block(client_a)
    seen: list[str] = []

    def note(conn, cursor, statement, parameters, context, executemany):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    try:
        summary(client_a, plan_id)
    finally:
        event.remove(engine, "before_cursor_execute", note)
    assert seen and not [s for s in seen if "workout.data" in s]
