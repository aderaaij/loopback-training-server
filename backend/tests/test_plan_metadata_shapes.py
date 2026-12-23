"""Plan metadata and compositions are free-form JSON written by a language
model. Whatever shape one key has, it costs that key and nothing else: one
plan with an odd schedule used to take the plan list, the calendar and the
coach's plan check down with it."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.plan_validation import extract_guardrails, session_from_composition
from app.schedule_utils import readable_schedule, resolve_sessions

TODAY = datetime.now(timezone.utc).date()


def day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


WEEKLY = {"startDate": day(0), "weeks": 4, "days": {"mon": {"title": "Full body", "routineId": "r1"}}}

ODD_SCHEDULES = {
    "a sentence": "Mon/Wed/Fri",
    "a list": [{"day": "mon", "title": "Full body"}],
    "a number": 3,
    "days as a list": {**WEEKLY, "days": ["mon", "wed"]},
    "a day as text": {**WEEKLY, "days": {"mon": "Full body", "wed": 4, "fri": None}},
    "numbers for text": {**WEEKLY, "days": {"mon": {"title": 5, "routineId": 7}}, "time": 7, "timezone": 1},
    "unknown weekday": {**WEEKLY, "days": {"monday": {"title": "Full body"}}},
    "no start": {"weeks": 4, "days": {"mon": {"title": "Full body"}}},
    "a start that does not exist": {**WEEKLY, "startDate": "2026-02-30"},
    "endless": {**WEEKLY, "weeks": 1_000_000},
    "skips as a number": {**WEEKLY, "skipDates": 4},
    "skips with nonsense": {**WEEKLY, "skipDates": [None, 5, "soon"]},
    "sessions as a number": {"sessions": 4},
    "sessions of all kinds": {"sessions": [{"date": day(2)}, "x", None, {"date": "2026-02-30"}, {"title": "no day"}]},
    "the end of time": {"sessions": [{"date": "9999-12-31", "title": "Never"}]},
    "the start of time": {"sessions": [{"date": "0001-01-01", "title": "Long ago"}]},
}

ODD_METADATA = {
    "goals as an object": {"goals": {"race_date": "2026-02-30", "weekly_volume": 30}},
    "goals of all kinds": {"goals": [None, 1, "x", {"type": None, "target": "30", "by_week": "4"}, {"type": 5}]},
    "null phases": {"phases": None},
    "phases of all kinds": {"phases": [None, {"name": None, "weeks": None}, {"weeks": {"start": 1}}, 7]},
    "guardrails as a list": {"guardrails": ["no back to back"]},
    "completion of all kinds": {"completion": {"completed_on": 5, "rating": "5", "feedback": 3}},
}


@pytest.mark.parametrize("activity", ["strength", "running"])
@pytest.mark.parametrize(
    "metadata",
    [*({"schedule": s} for s in ODD_SCHEDULES.values()), *ODD_METADATA.values()],
    ids=[*ODD_SCHEDULES, *ODD_METADATA],
)
def test_no_shape_of_metadata_fails_a_request(client_a, metadata, activity):
    r = client_a.post("/api/plans", json={
        "name": "Odd", "activityType": activity, "startDate": day(-14), "endDate": day(14), "metadata": metadata,
    })
    assert r.status_code == 201, r.text
    plan = f"/api/plans/{r.json()['id']}"
    assert r.json()["metadata"] == metadata  # kept as written

    for url in ("/api/plans", plan, f"{plan}/summary", f"{plan}/schedule", "/api/schedule/calendar",
                "/api/plan-notes/context"):
        assert client_a.get(url).status_code == 200, url
    assert client_a.post(f"{plan}/validate").status_code == 200

    if activity == "strength":
        r = client_a.post(f"{plan}/schedule/sessions", json={"date": day(3), "title": "Legs"})
        assert r.status_code == 200, r.text
        assert (day(3), "Legs") in [(s["date"], s["title"]) for s in r.json()["sessions"]]
        assert client_a.post(f"{plan}/schedule/sessions/{day(3)}/move", json={"to": day(4)}).status_code == 200
        assert client_a.delete(f"{plan}/schedule/sessions/{day(4)}").status_code == 200

    setback = client_a.post("/api/setbacks", json={
        "kind": "illness", "startDate": day(-9), "endDate": day(-1),
    }).json()
    assert client_a.get(f"/api/setbacks/{setback['id']}/plan-return").status_code == 200
    assert client_a.post(f"{plan}/complete", json={"rating": 4}).status_code == 200


def test_what_can_be_read_of_a_schedule_still_counts():
    monday = date(2026, 6, 1)
    found = resolve_sessions({
        "startDate": monday.isoformat(), "weeks": "2", "days": {"mon": "Full body", "someday": {"title": "x"}},
        "sessions": ["x", {"date": "2026-06-04", "title": "Extra"}],
    })
    assert [(s["date"].isoformat(), s["title"]) for s in found] == [
        ("2026-06-01", "Full body"), ("2026-06-04", "Extra"), ("2026-06-08", "Full body"),
    ]


def test_a_sound_schedule_is_read_as_it_is():
    schedule = {**WEEKLY, "sessions": [{"date": day(2), "title": "Extra"}], "skipDates": [day(7)], "time": "18:00"}
    assert readable_schedule(schedule) == schedule


ODD_COMPOSITIONS = {
    "blocks as text": {"blocks": "4 x 400"},
    "blocks of text": {"blocks": ["4 x 400"]},
    "blocks as a number": {"blocks": 3},
    "steps of text": {"blocks": [{"steps": ["run"]}]},
    "steps as a number": {"blocks": [{"steps": 4}]},
    "a goal as text": {"warmup": {"goal": "10 min"}, "blocks": [{"steps": [{"goal": "10 min"}]}]},
    "an alert as text": {"blocks": [{"steps": [{"goal": {"type": "time", "value": 10}, "alert": "zone 2"}]}]},
    "a purpose as a list": {"blocks": [{"steps": [{"purpose": ["work"]}]}]},
    "endless iterations": {"blocks": [{"iterations": "many", "steps": [{"purpose": "work"}]}]},
}


@pytest.mark.parametrize("composition", ODD_COMPOSITIONS.values(), ids=ODD_COMPOSITIONS)
def test_a_session_that_was_saved_is_never_answered_with_an_error(client_a, composition):
    r = client_a.post("/api/queue", json={
        "activity_type": "running", "title": "Odd",
        "workout_data": {"scheduledDate": f"{day(1)}T07:00:00Z", **composition},
    })
    assert r.status_code == 201, r.text
    assert len(client_a.get("/api/queue").json()) == 1


def test_iterations_written_as_text_count():
    session = session_from_composition({"blocks": [{"iterations": "4", "steps": [
        {"purpose": "work", "goal": {"type": "distance", "value": 400, "unit": "meters"}},
        {"purpose": "recovery", "goal": {"type": "distance", "value": 200, "unit": "meters"}},
    ]}]}, TODAY, "4 x 400", 3.0)
    assert (session.distance_m, session.hard) == (2400, True)


def test_guardrails_written_as_text_are_held_to():
    assert extract_guardrails({"guardrails": {"max_weekly_km": "30 km", "maxSessionsPerWeek": "4"}}) == {
        "max_weekly_km": 30, "max_sessions_per_week": 4,
    }
    for odd in ("thirty", "30 mi", True, None, [30], 0):
        assert extract_guardrails({"guardrails": {"max_weekly_km": odd}}) == {}


@pytest.mark.parametrize(("window", "answer"), [
    # Both ends of the calendar.
    ({"from": "0001-01-01", "to": "0001-02-01"}, 200),
    ({"from": "9999-12-01", "to": "9999-12-31"}, 200),
    # Two years, a leap day included, and a day more.
    ({"from": "2027-03-01", "to": "2029-02-28"}, 200),
    ({"from": "2027-03-01", "to": "2029-03-02"}, 422),
    ({"from": "2026-01-01", "to": "9999-12-31"}, 422),
    # The end that is left out is worked out from today.
    ({"from": "0001-01-01"}, 422),
    # What the phone app asks for on every launch.
    ({"from": day(-14), "to": day(56)}, 200),
    # Backwards is an empty calendar, as it was.
    ({"from": "2026-02-01", "to": "2026-01-01"}, 200),
])
def test_the_calendar_takes_any_two_years(client_a, window, answer):
    r = client_a.get("/api/schedule/calendar", params=window)
    assert r.status_code == answer, r.text
    if answer == 422:
        assert "two years" in r.json()["detail"]


@pytest.mark.parametrize("composition", ODD_COMPOSITIONS.values(), ids=ODD_COMPOSITIONS)
def test_the_plan_check_reads_past_a_session_it_cannot_make_out(client_a, composition):
    plan = client_a.post("/api/plans", json={
        "name": "Base", "activityType": "running", "startDate": day(0), "endDate": day(27),
    }).json()
    for offset, data in ((1, composition), (2, {"blocks": [{"steps": [
        {"purpose": "work", "goal": {"type": "distance", "value": 5, "unit": "km"}},
    ]}]})):
        client_a.post("/api/queue", json={
            "activity_type": "running", "title": "Run", "plan_id": plan["id"],
            "workout_data": {"scheduledDate": f"{day(offset)}T07:00:00Z", **data},
        })
    r = client_a.post(f"/api/plans/{plan['id']}/validate")
    assert r.status_code == 200, r.text
    assert sum(w["planned_km"] for w in r.json()["weeks"]) >= 5


def test_limits_the_database_cannot_take_are_refused_in_words(client_a):
    for url in ("/api/plan-notes?limit=-1", "/api/plan-notes?since_days=99999999999"):
        assert client_a.get(url).status_code == 422
    plan = {"name": "x", "activityType": "running", "startDate": day(0)}
    for wrong in ({"activityType": "r" * 101}, {"status": "s" * 51}):
        assert client_a.post("/api/plans", json={**plan, **wrong}).status_code == 422
