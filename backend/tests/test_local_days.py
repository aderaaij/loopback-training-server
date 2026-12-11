"""Days are the athlete's, not UTC's (app/local_day.py).

The two cases the UTC dates got wrong, each a session planned for the local
day it was done on:

- New York, Sunday 14 June 2026 at 20:30 (EDT, UTC-4), which is Monday 00:30
  UTC: it landed on Monday and in the week after.
- Sydney, Monday 15 June 2026 at 06:30 (AEST, UTC+10), which is Sunday 20:30
  UTC: it landed on Sunday and in the week before.

An Apple Watch workout says where it was recorded (`HKTimeZone` in the
metadata the app uploads) and is right with nothing set. A gym workout from
another app says nothing, and a planned session is an instant: those follow
the athlete's zone, and stay on UTC, as before, until one is set.
"""

import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from app import local_day
from app.local_day import UTC, instants_around, period_start, workout_day, zone

TIMEZONE = "/api/me/timezone"

NEW_YORK = {
    "zone": "America/New_York",
    "local_day": "2026-06-14",  # a Sunday
    "start": "2026-06-15T00:30:00Z",
    "end": "2026-06-15T01:30:00Z",
    "scheduled": "2026-06-14T20:30:00-04:00",
    "week": "2026-06-08",
    "utc_day": "2026-06-15",
    "utc_week": "2026-06-15",
}
SYDNEY = {
    "zone": "Australia/Sydney",
    "local_day": "2026-06-15",  # a Monday
    "start": "2026-06-14T20:30:00Z",
    "end": "2026-06-14T21:30:00Z",
    "scheduled": "2026-06-15T06:30:00+10:00",
    "week": "2026-06-15",
    "utc_day": "2026-06-14",
    "utc_week": "2026-06-08",
}
PLACES = pytest.mark.parametrize("place", [NEW_YORK, SYDNEY], ids=["new-york-evening", "sydney-morning"])


def set_zone(client, name):
    r = client.put(TIMEZONE, json={"timezone": name})
    assert r.status_code == 200, r.text
    return r.json()


def strength_plan(client, day):
    plan = client.post("/api/plans", json={"name": "Lifting", "activityType": "strength", "startDate": "2026-06-01"})
    assert plan.status_code == 201, plan.text
    r = client.post(f"/api/plans/{plan.json()['id']}/schedule/sessions", json={"date": day, "title": "Upper A"})
    assert r.status_code == 200, r.text
    return plan.json()["id"]


def upload(client, place, activity="running", recorded_in=None, workout_id=None, **extra):
    body = {
        "id": workout_id or str(uuid.uuid4()),
        "activityType": activity,
        "startDate": place["start"],
        "endDate": place["end"],
        "duration": 3600,
        "totalDistance": 8000 if activity == "running" else None,
        **extra,
    }
    if recorded_in:
        # What the app sends for an Apple Watch workout: HealthKit's metadata.
        body["metadata"] = {"HKTimeZone": recorded_in, "HKIndoorWorkout": "0"}
    r = client.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def calendar(client, first="2026-06-13", last="2026-06-16"):
    r = client.get("/api/schedule/calendar", params={"from": first, "to": last})
    assert r.status_code == 200, r.text
    return {e["kind"]: e for e in r.json()["entries"]}


def weeks(client, **params):
    r = client.get("/api/workouts/summary", params={"period": "week", **params})
    assert r.status_code == 200, r.text
    return {(row["period"][:10], row["activity_type"]): row["count"] for row in r.json()}


@pytest.fixture()
def clock(monkeypatch):
    """Set the instant the server takes for "now"."""

    def _set(iso: str):
        instant = datetime.fromisoformat(iso)
        monkeypatch.setattr(local_day, "now", lambda: instant)

    return _set


# ── the rule itself ─────────────────────────────────────────────────────────


def test_only_real_zone_names_are_zones():
    assert zone("America/New_York") is not None
    for junk in (None, "", "Mars/Olympus", "GMT-0500", "America", "../etc/passwd", "x" * 65, 5, {"a": 1}):
        assert zone(junk) is None


def test_the_older_names_a_browser_still_reports_are_zones():
    # Chrome reports India as Asia/Calcutta and Ukraine as Europe/Kiev, and a
    # workout recorded years ago carries the name of its day. Debian keeps
    # these spellings out of its zone database (they are in tzdata-legacy), so
    # in the image they are only known through the `tzdata` dependency. On a
    # Mac the system knows them anyway, so this only fails where it matters.
    for name in ("Asia/Calcutta", "Europe/Kiev", "Asia/Saigon", "Asia/Katmandu",
                 "America/Buenos_Aires", "America/Godthab", "Asia/Rangoon", "US/Pacific"):
        assert zone(name) is not None, name


def test_a_workout_is_read_where_it_was_recorded_and_else_where_the_athlete_lives():
    start = datetime(2026, 6, 15, 0, 30, tzinfo=timezone.utc)
    assert workout_day(start, "America/New_York", UTC) == date(2026, 6, 14)
    assert workout_day(start, None, zone("America/New_York")) == date(2026, 6, 14)
    assert workout_day(start, "not a zone", zone("Australia/Sydney")) == date(2026, 6, 15)
    assert workout_day(start, None, UTC) == date(2026, 6, 15)


def test_the_query_window_holds_a_day_in_every_zone():
    lo, hi = instants_around(date(2026, 6, 14), date(2026, 6, 14))
    # The 14th starts earliest in UTC+14 and ends latest in UTC-12.
    first = datetime(2026, 6, 14, 0, 0, tzinfo=zone("Pacific/Kiritimati"))
    last = datetime(2026, 6, 14, 23, 59, tzinfo=zone("Etc/GMT+12"))
    assert lo <= first and last < hi


def test_period_starts():
    assert period_start(date(2026, 6, 14), "week") == date(2026, 6, 8)  # Sunday → its Monday
    assert period_start(date(2026, 6, 15), "week") == date(2026, 6, 15)
    assert period_start(date(2026, 6, 14), "month") == date(2026, 6, 1)
    assert period_start(date(2026, 6, 14), "year") == date(2026, 1, 1)


def test_today_is_the_athletes(clock):
    clock("2026-06-15T01:00:00+00:00")
    assert local_day.today_for(SimpleNamespace(timezone=None)) == date(2026, 6, 15)
    assert local_day.today_for(SimpleNamespace(timezone="America/New_York")) == date(2026, 6, 14)
    assert local_day.today_for(SimpleNamespace(timezone="Australia/Sydney")) == date(2026, 6, 15)
    # A name that stopped being a zone counts as none, it does not fail.
    assert local_day.today_for(SimpleNamespace(timezone="Mars/Olympus")) == date(2026, 6, 15)


# ── the setting ─────────────────────────────────────────────────────────────


def test_unset_until_chosen_and_today_is_then_utc(client_a, clock):
    clock("2026-06-15T01:00:00+00:00")
    assert client_a.get(TIMEZONE).json() == {"timezone": None, "updatedAt": None, "today": "2026-06-15"}


def test_put_then_get_and_today_follows(client_a, clock):
    clock("2026-06-15T01:00:00+00:00")
    out = set_zone(client_a, "America/New_York")
    assert out["timezone"] == "America/New_York"
    assert out["updatedAt"] is not None
    assert out["today"] == "2026-06-14"
    assert client_a.get(TIMEZONE).json()["timezone"] == "America/New_York"


def test_null_clears_it(client_a):
    set_zone(client_a, "Australia/Sydney")
    assert set_zone(client_a, None)["timezone"] is None
    assert client_a.get(TIMEZONE).json()["timezone"] is None


def test_resending_the_same_zone_does_not_move_updated_at(client_a):
    first = set_zone(client_a, "Europe/Lisbon")
    assert set_zone(client_a, "Europe/Lisbon")["updatedAt"] == first["updatedAt"]
    assert set_zone(client_a, "Europe/Madrid")["updatedAt"] > first["updatedAt"]


def test_an_unknown_zone_is_refused_and_nothing_changes(client_a):
    set_zone(client_a, "Europe/Lisbon")
    for body in ({"timezone": "Mars/Olympus"}, {"timezone": "EST5"}, {"timezone": ""}, {"timezone": 5}, {}):
        assert client_a.put(TIMEZONE, json=body).status_code == 422, body
    assert client_a.get(TIMEZONE).json()["timezone"] == "Europe/Lisbon"


def test_a_trailing_slash_still_works(client_a):
    assert client_a.put(f"{TIMEZONE}/", json={"timezone": "Asia/Tokyo"}).status_code == 200
    assert client_a.get(f"{TIMEZONE}/").json()["timezone"] == "Asia/Tokyo"


def test_the_zone_is_per_user(client_a, client_b):
    set_zone(client_a, "Asia/Tokyo")
    assert client_b.get(TIMEZONE).json()["timezone"] is None


def test_needs_a_token():
    from fastapi.testclient import TestClient

    from app.main import app

    assert TestClient(app).get(TIMEZONE).status_code in (401, 403)


# ── what an upload says about where it was recorded ─────────────────────────


@PLACES
def test_an_apple_watch_workout_brings_its_zone_and_is_on_its_own_day(client_a, place):
    """With nothing set on the account: the app in the field already sends this."""
    out = upload(client_a, place, recorded_in=place["zone"])
    assert out["time_zone"] == place["zone"]
    assert out["local_date"] == place["local_day"]
    assert out["start_date"] == place["start"]  # the instant is not touched
    assert out["data"]["metadata"]["HKTimeZone"] == place["zone"]

    listed = client_a.get("/api/workouts").json()[0]
    assert (listed["time_zone"], listed["local_date"]) == (place["zone"], place["local_day"])
    assert client_a.get(f"/api/workouts/{out['id']}").json()["local_date"] == place["local_day"]


def test_the_upload_can_name_the_zone_itself_and_that_wins(client_a):
    out = upload(client_a, NEW_YORK, recorded_in="Australia/Sydney", timeZone="America/New_York")
    assert out["time_zone"] == "America/New_York"
    assert "timeZone" not in out["data"]


def test_a_zone_that_is_not_one_never_fails_the_upload(client_a):
    for junk in ("GMT-0500", "", 5, None, ["x"]):
        out = upload(client_a, NEW_YORK, timeZone=junk, metadata={"HKTimeZone": "Mars/Olympus"})
        assert out["time_zone"] is None
        assert out["local_date"] == NEW_YORK["utc_day"]


def test_a_reupload_without_a_zone_keeps_the_one_known(client_a):
    first = upload(client_a, NEW_YORK, recorded_in="America/New_York")
    again = upload(client_a, NEW_YORK, workout_id=first["id"])
    assert again["time_zone"] == "America/New_York"
    moved = upload(client_a, NEW_YORK, workout_id=first["id"], recorded_in="America/Chicago")
    assert moved["time_zone"] == "America/Chicago"


@PLACES
def test_a_workout_that_names_no_zone_follows_the_athletes(client_a, place):
    out = upload(client_a, place, activity="traditionalStrength")
    assert out["time_zone"] is None
    assert out["local_date"] == place["utc_day"]  # as it always was

    set_zone(client_a, place["zone"])
    assert client_a.get(f"/api/workouts/{out['id']}").json()["local_date"] == place["local_day"]


# ── calendar, plan progress, weekly summary ─────────────────────────────────


@PLACES
def test_with_no_zone_set_zoneless_days_stay_on_utc(client_a, place):
    """An install where nobody sets a zone: the gym session and the planned
    run are where they were before. Only the workout that says where it was
    recorded moves, to the week it was run in."""
    plan_id = strength_plan(client_a, place["local_day"])
    upload(client_a, place, activity="traditionalStrength")
    item = client_a.post(
        "/api/queue", json={"activityType": "running", "title": "Easy 8K", "scheduledDate": place["scheduled"]}
    ).json()["id"]
    upload(client_a, place, recorded_in=place["zone"], planWorkoutId=item)

    entries = calendar(client_a)
    assert entries["run"]["date"] == place["utc_day"]
    assert entries["strength"]["completed"] is False
    assert client_a.get(f"/api/plans/{plan_id}").json()["progress"]["runs_skipped"] == 1
    assert weeks(client_a) == {
        (place["utc_week"], "traditionalStrength"): 1,
        (place["week"], "running"): 1,
    }


@PLACES
def test_with_the_zone_set_everything_is_on_the_athletes_day(client_a, place):
    set_zone(client_a, place["zone"])
    plan_id = strength_plan(client_a, place["local_day"])
    gym = upload(client_a, place, activity="traditionalStrength")
    item = client_a.post(
        "/api/queue", json={"activityType": "running", "title": "Easy 8K", "scheduledDate": place["scheduled"]}
    ).json()["id"]
    run = upload(client_a, place, recorded_in=place["zone"], planWorkoutId=item)

    entries = calendar(client_a)
    assert entries["run"]["date"] == place["local_day"]
    assert entries["run"]["workoutId"] == run["id"]
    assert entries["strength"]["date"] == place["local_day"]
    assert entries["strength"]["completed"] is True
    assert entries["strength"]["workoutId"] == gym["id"]
    # A run and a gym session on one day is the conflict it always was.
    assert entries["run"]["conflict"] is True and entries["strength"]["conflict"] is True

    # Asked for that one day, both are there; asked for the UTC day, neither.
    assert set(calendar(client_a, place["local_day"], place["local_day"])) == {"run", "strength"}
    assert calendar(client_a, place["utc_day"], place["utc_day"]) == {}

    progress = client_a.get(f"/api/plans/{plan_id}").json()["progress"]
    assert (progress["runs_completed"], progress["runs_skipped"]) == (1, 0)

    schedule = client_a.get(f"/api/plans/{plan_id}/schedule").json()
    assert schedule["sessions"][0]["conflict"] is True
    assert schedule["sessions"][0]["conflictsWith"] == ["Easy 8K"]

    assert weeks(client_a) == {
        (place["week"], "traditionalStrength"): 1,
        (place["week"], "running"): 1,
    }


def test_summary_rows_keep_their_shape_and_order(client_a):
    """The app and the dashboard read `period` as text: its first ten
    characters as a date, the whole of it to find the newest."""
    upload(client_a, NEW_YORK, recorded_in="America/New_York")
    upload(client_a, NEW_YORK, activity="traditionalStrength", recorded_in="America/New_York")
    upload(client_a, {**NEW_YORK, "start": "2026-05-02T12:00:00Z", "end": "2026-05-02T13:00:00Z"})

    rows = client_a.get("/api/workouts/summary", params={"period": "month"}).json()
    assert [(r["period"], r["activity_type"]) for r in rows] == [
        ("2026-06-01 00:00:00+00:00", "running"),
        ("2026-06-01 00:00:00+00:00", "traditionalStrength"),
        ("2026-05-01 00:00:00+00:00", "running"),
    ]
    assert rows[0] == {
        "period": "2026-06-01 00:00:00+00:00",
        "activity_type": "running",
        "count": 1,
        "total_distance": 8000.0,
        "total_duration": 3600.0,
        "avg_distance": 8000.0,
        "avg_duration": 3600.0,
        "total_energy_burned": None,
    }
    assert rows[1]["total_distance"] is None and rows[1]["avg_distance"] is None

    newest = client_a.get("/api/workouts/summary", params={"period": "month", "limit": 1}).json()
    assert [r["activity_type"] for r in newest] == ["running"]
    years = client_a.get("/api/workouts/summary", params={"period": "year", "activity_type": "running"}).json()
    assert [(r["period"][:10], r["count"]) for r in years] == [("2026-01-01", 2)]


# ── travel and daylight saving ──────────────────────────────────────────────


def test_a_race_abroad_stays_on_its_day_whatever_the_account_says(client_a):
    """Tokyo, Sunday 1 March 2026 at 09:10, run by someone who lives in New
    York, where it is still Saturday evening."""
    race = {"start": "2026-03-01T00:10:00Z", "end": "2026-03-01T04:10:00Z"}
    set_zone(client_a, "America/New_York")
    out = upload(client_a, race, recorded_in="Asia/Tokyo")
    assert out["local_date"] == "2026-03-01"
    assert weeks(client_a) == {("2026-02-23", "running"): 1}

    for home in ("Europe/Lisbon", "Australia/Sydney", None):
        set_zone(client_a, home)
        assert client_a.get(f"/api/workouts/{out['id']}").json()["local_date"] == "2026-03-01"
        assert weeks(client_a) == {("2026-02-23", "running"): 1}


def test_the_clocks_changing_does_not_move_a_past_day(client_a):
    """A zone name carries its own daylight saving history: 23:30 in New
    York is 04:30 UTC in winter and 03:30 UTC in summer, the same evening."""
    set_zone(client_a, "America/New_York")
    winter = upload(
        client_a, {"start": "2026-01-11T04:30:00Z", "end": "2026-01-11T05:00:00Z"}, activity="traditionalStrength"
    )
    summer = upload(
        client_a, {"start": "2026-07-12T03:30:00Z", "end": "2026-07-12T04:00:00Z"}, activity="traditionalStrength"
    )
    assert winter["local_date"] == "2026-01-10"
    assert summer["local_date"] == "2026-07-11"


# ── today ───────────────────────────────────────────────────────────────────


def test_a_session_is_not_missed_while_it_is_still_that_day_for_the_athlete(client_a, clock):
    """Sunday 21:00 in New York is already Monday in UTC. The gym session
    planned for Sunday has not been skipped yet."""
    clock("2026-06-15T01:00:00+00:00")
    plan_id = strength_plan(client_a, "2026-06-14")

    assert client_a.get(f"/api/plans/{plan_id}").json()["progress"]["runs_skipped"] == 1  # UTC, as before

    set_zone(client_a, "America/New_York")
    progress = client_a.get(f"/api/plans/{plan_id}").json()["progress"]
    assert (progress["runs_skipped"], progress["runs_remaining"]) == (0, 1)
    # And the calendar asked without dates starts on the athlete's today.
    assert client_a.get("/api/schedule/calendar").json()["from"] == "2026-06-14"


def test_a_setback_counts_its_days_to_the_athletes_today(client_a, clock):
    clock("2026-06-14T20:30:00+00:00")  # already Monday the 15th in Sydney
    r = client_a.post("/api/setbacks", json={"kind": "illness", "startDate": "2026-06-13"})
    assert r.status_code == 201, r.text
    assert r.json()["days"] == 2
    set_zone(client_a, "Australia/Sydney")
    assert client_a.get(f"/api/setbacks/{r.json()['id']}").json()["days"] == 3


# ── plan validation, nutrition summary, plan context ────────────────────────


def test_the_schedule_check_counts_a_planned_run_in_the_athletes_week(client_a):
    """Sunday evening in New York, planned a year ahead."""
    plan = client_a.post("/api/plans", json={"name": "10K", "activityType": "running", "startDate": "2026-06-01"})
    client_a.post(
        "/api/queue",
        json={
            "activityType": "running",
            "title": "Easy 8K",
            "planId": plan.json()["id"],
            "scheduledDate": "2027-06-13T20:30:00-04:00",
            "workoutData": {
                "scheduledDate": "2027-06-13T20:30:00-04:00",
                "blocks": [{"iterations": 1, "steps": [{"purpose": "work", "goal": {"type": "distance", "value": 8, "unit": "kilometers"}}]}],
            },
        },
    )

    def planned_weeks():
        r = client_a.post(f"/api/plans/{plan.json()['id']}/validate")
        assert r.status_code == 200, r.text
        return [w["week_start"] for w in r.json()["weeks"]]

    assert planned_weeks() == ["2027-06-14"]
    set_zone(client_a, "America/New_York")
    assert planned_weeks() == ["2027-06-07"]


def test_the_nutrition_summary_uses_the_athletes_zone_when_none_is_passed(client_a):
    upload(client_a, NEW_YORK, activity="traditionalStrength")
    url = "/api/nutrition/summary?start_date=2026-06-08&end_date=2026-06-21"

    def by_week(extra=""):
        periods = client_a.get(url + extra).json()["periods"]
        return {p["period_start"]: p["training"]["workouts"] for p in periods}

    assert by_week() == {"2026-06-08": 0, "2026-06-15": 1}
    set_zone(client_a, "America/New_York")
    assert by_week() == {"2026-06-08": 1, "2026-06-15": 0}
    # A zone passed with the request still decides for a workout without one,
    assert by_week("&timezone=UTC") == {"2026-06-08": 0, "2026-06-15": 1}
    # and a workout with its own is read there whatever is passed.
    upload(client_a, SYDNEY, recorded_in="Australia/Sydney")
    assert by_week("&timezone=UTC") == {"2026-06-08": 0, "2026-06-15": 2}


def test_plan_context_tells_the_coach_where_and_when_the_athlete_is(client_a, clock):
    clock("2026-06-15T01:00:00+00:00")
    context = client_a.get("/api/plan-notes/context").json()
    assert (context["timezone"], context["today"]) == (None, "2026-06-15")
    assert "No time zone is set" in context["timezone_hint"]

    set_zone(client_a, "America/New_York")
    context = client_a.get("/api/plan-notes/context").json()
    assert (context["timezone"], context["today"]) == ("America/New_York", "2026-06-14")
    assert "America/New_York (UTC-04:00 now)" in context["timezone_hint"]
    assert "T07:00:00-04:00" in context["timezone_hint"]
