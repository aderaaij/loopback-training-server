"""Training load: effort times minutes per workout, per day and per week,
and the last seven days against the usual week.

The first half checks the arithmetic in app/training_load.py on workouts
built by hand, where every answer can be worked out on paper. The second
half goes through `GET /api/workouts/load`: what it reads from the upload,
the edges of its window, whose workouts it counts, and what a coach token
gets.
"""

import uuid
from datetime import date, datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.main import app
from app.training_load import (
    LoadWorkout,
    compare,
    default_start,
    earliest_day_needed,
    minutes_of,
    pick_effort,
    summarize,
    week_start,
)

LOAD = "/api/workouts/load"
WORKOUTS = "/api/workouts"
CONSENT = "/api/me/data-consent"

# 2026-10-12 is a Monday. The story below ends on Sunday the 18th, so its
# last seven days are that week and its baseline the four weeks before.
MONDAYS = [date(2026, 9, 14), date(2026, 9, 21), date(2026, 9, 28), date(2026, 10, 5)]
LAST_MONDAY = date(2026, 10, 12)
LAST_SUNDAY = date(2026, 10, 18)
LONG_AGO = date(2025, 1, 1)
# Any day well after the story, so none of its weeks is "this week".
LATER = date(2026, 11, 20)


def run(day, minutes, effort, rated=False):
    return LoadWorkout(day=day, activity_type="running", minutes=minutes, effort=effort, rated=rated)


def usual_week(monday):
    """600 of load in 140 scored minutes, and a gym session without a score."""
    return [
        run(monday + timedelta(days=1), 40, 5),  # 200
        run(monday + timedelta(days=3), 50, 6),  # 300
        LoadWorkout(monday + timedelta(days=4), "traditionalStrength", 45),
        LoadWorkout(monday + timedelta(days=5), "walking", 50, 2),  # 100
    ]


def harder_week(monday):
    """840 of load: the usual week with a harder Thursday and a Sunday run."""
    return [
        run(monday + timedelta(days=1), 40, 5),  # 200
        run(monday + timedelta(days=3), 60, 8, rated=True),  # 480
        LoadWorkout(monday + timedelta(days=4), "traditionalStrength", 45),
        LoadWorkout(monday + timedelta(days=5), "walking", 50, 2),  # 100
        run(monday + timedelta(days=6), 20, 3),  # 60
    ]


def story():
    return [w for monday in MONDAYS for w in usual_week(monday)] + harder_week(LAST_MONDAY)


def answer(workouts, start=MONDAYS[0], end=LAST_SUNDAY, today=LATER, first_day=LONG_AGO, **kwargs):
    return summarize(workouts, start, end, today, first_day, **kwargs)


# ── the arithmetic ──


def test_a_days_load_is_effort_times_minutes_of_each_workout():
    day = date(2026, 10, 13)
    result = answer([run(day, 50, 6), LoadWorkout(day, "walking", 30, 3)], start=day, end=day)
    row = result["daily"][0]
    assert row["load"] == 390.0  # 50 × 6 + 30 × 3
    assert row["minutes"] == 80.0
    assert row["workouts"] == 2
    assert row["load_by_activity"] == {"running": 300.0, "walking": 90.0}


def test_the_athletes_own_rating_is_used_before_the_watchs_estimate():
    assert pick_effort(7, 5) == (7.0, True)
    assert pick_effort(None, 5.5) == (5.5, False)
    assert pick_effort(None, None) == (None, False)


def test_a_workout_without_a_score_is_counted_and_left_out_of_the_load():
    day = date(2026, 10, 13)
    result = answer([run(day, 50, 6), LoadWorkout(day, "traditionalStrength", 45)], start=day, end=day)
    row = result["daily"][0]
    assert row["load"] == 300.0
    assert row["minutes"] == 95.0
    assert (row["workouts"], row["unscored_workouts"]) == (2, 1)
    # Done, and not scored: there, with nothing for a load.
    assert row["load_by_activity"] == {"running": 300.0, "traditionalStrength": None}
    totals = result["totals"]
    assert (totals["scored_workouts"], totals["unscored_workouts"], totals["unscored_minutes"]) == (1, 1, 45.0)
    strength = next(a for a in totals["by_activity"] if a["activity_type"] == "traditionalStrength")
    assert strength == {
        "activity_type": "traditionalStrength",
        "load": 0.0,
        "minutes": 45.0,
        "workouts": 1,
        "unscored_workouts": 1,
        "unscored_minutes": 45.0,
    }


def test_minutes_are_the_recorded_duration_or_else_the_time_on_the_clock():
    start = datetime(2026, 10, 13, 7, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=60)
    assert minutes_of(2880.0, start, end) == 48.0  # paused for twelve minutes
    assert minutes_of(None, start, end) == 60.0
    assert minutes_of(None, end, start) == 0.0


def test_weeks_run_monday_to_sunday():
    assert week_start(date(2026, 10, 18)) == date(2026, 10, 12)
    assert week_start(date(2026, 10, 12)) == date(2026, 10, 12)
    sunday, monday = date(2026, 10, 11), date(2026, 10, 12)
    result = answer([run(sunday, 30, 4), run(monday, 30, 6)], start=date(2026, 10, 5), end=LAST_SUNDAY)
    assert [(w["week_start"], w["load"]) for w in result["weekly"]] == [
        (date(2026, 10, 12), 180.0),
        (date(2026, 10, 5), 120.0),
    ]


def test_each_week_adds_up_its_days_and_splits_them_by_activity():
    result = answer(story())
    assert [w["load"] for w in result["weekly"]] == [840.0, 600.0, 600.0, 600.0, 600.0]
    last = result["weekly"][0]
    assert (last["week_start"], last["week_end"], last["days"], last["complete"]) == (
        LAST_MONDAY,
        LAST_SUNDAY,
        7,
        True,
    )
    assert (last["workouts"], last["unscored_workouts"]) == (5, 1)
    assert (last["minutes"], last["unscored_minutes"]) == (215.0, 45.0)
    assert last["days_without_workout"] == 2  # Monday and Wednesday
    assert [(a["activity_type"], a["load"], a["minutes"]) for a in last["by_activity"]] == [
        ("running", 740.0, 120.0),
        ("walking", 100.0, 50.0),
        ("traditionalStrength", 0.0, 45.0),
    ]
    # The week is the sum of its days.
    days = [d for d in result["daily"] if LAST_MONDAY <= d["date"] <= LAST_SUNDAY]
    assert sum(d["load"] for d in days) == last["load"]


def test_the_totals_say_how_the_workouts_were_scored():
    totals = answer(story())["totals"]
    assert totals["load"] == 3240.0  # 4 × 600 + 840
    assert totals["workouts"] == 21
    assert totals["unscored_workouts"] == 5
    assert totals["scored_workouts"] == 16
    assert (totals["rated_workouts"], totals["estimated_workouts"]) == (1, 15)


def test_the_week_today_falls_in_is_not_complete():
    wednesday = LAST_MONDAY + timedelta(days=2)
    result = answer(story(), end=wednesday, today=wednesday)
    this_week, week_before = result["weekly"][0], result["weekly"][1]
    assert (this_week["week_start"], this_week["week_end"], this_week["days"]) == (LAST_MONDAY, wednesday, 3)
    assert this_week["complete"] is False
    assert this_week["load"] == 200.0  # Tuesday's run; the rest has not happened
    assert week_before["complete"] is True


def test_a_week_that_ended_yesterday_is_complete():
    monday = LAST_SUNDAY + timedelta(days=1)
    result = answer(story(), end=monday, today=monday)
    assert [w["complete"] for w in result["weekly"][:2]] == [False, True]


def test_a_week_the_window_cuts_short_is_not_complete():
    thursday = LAST_MONDAY + timedelta(days=3)
    result = answer(story(), end=thursday)
    assert result["weekly"][0]["days"] == 4
    assert result["weekly"][0]["complete"] is False


def test_both_series_are_newest_first_and_cover_every_day():
    result = answer(story())
    dates = [d["date"] for d in result["daily"]]
    assert dates[0] == LAST_SUNDAY and dates[-1] == MONDAYS[0]
    assert len(dates) == 35
    empty = next(d for d in result["daily"] if d["date"] == LAST_MONDAY)
    assert empty == {
        "date": LAST_MONDAY,
        "load": 0.0,
        "minutes": 0.0,
        "workouts": 0,
        "unscored_workouts": 0,
        "load_by_activity": {},
    }


def test_the_daily_series_can_be_left_out():
    result = answer(story(), daily=False)
    assert result["daily"] is None
    assert len(result["weekly"]) == 5


def test_workouts_outside_the_window_are_not_in_its_series():
    before, after = MONDAYS[0] - timedelta(days=1), LAST_SUNDAY + timedelta(days=1)
    result = answer([run(before, 60, 9), run(MONDAYS[0], 30, 4), run(LAST_SUNDAY, 30, 6), run(after, 60, 9)])
    assert result["totals"]["load"] == 300.0  # the first and the last day are in
    assert result["totals"]["workouts"] == 2


# ── the last seven days against the usual week ──


def test_the_last_seven_days_are_held_against_the_average_week_before_them():
    comparison = answer(story())["comparison"]
    assert comparison["status"] == "ok"
    recent, baseline = comparison["recent"], comparison["baseline"]
    assert (recent["start_date"], recent["end_date"], recent["days"]) == (LAST_MONDAY, LAST_SUNDAY, 7)
    assert (baseline["start_date"], baseline["end_date"], baseline["days"]) == (
        MONDAYS[0],
        LAST_MONDAY - timedelta(days=1),
        28,
    )
    assert recent["load"] == 840.0
    assert baseline["load"] == 2400.0
    assert baseline["load_per_week"] == 600.0
    assert comparison["ratio"] == 1.4
    assert comparison["change_percent"] == 40
    assert recent["days_without_workout"] == 2
    assert baseline["days_without_workout"] == 12
    assert (recent["unscored_workouts"], baseline["unscored_workouts"]) == (1, 4)
    assert (recent["minutes"], baseline["minutes_per_week"]) == (215.0, 185.0)


def test_the_recent_week_is_not_part_of_its_own_baseline():
    """With the last week counted into a 28-day baseline, the same story
    reads 840 against 660 (ratio 1.27) instead of 840 against 600."""
    comparison = answer(story())["comparison"]
    assert comparison["baseline"]["end_date"] < comparison["recent"]["start_date"]
    # A workout on the first recent day changes the recent load only.
    extra = answer(story() + [run(LAST_MONDAY, 30, 4)])["comparison"]
    assert extra["recent"]["load"] == 960.0
    assert extra["baseline"]["load"] == 2400.0


def test_today_is_not_in_the_last_seven_days():
    today = LAST_SUNDAY + timedelta(days=1)
    workouts = story() + [run(today, 90, 9)]
    result = answer(workouts, end=today, today=today)
    comparison = result["comparison"]
    assert comparison["recent"]["end_date"] == LAST_SUNDAY
    assert comparison["recent"]["load"] == 840.0
    assert comparison["ratio"] == 1.4
    # It is in today's row and in this week's.
    assert result["daily"][0] == {
        "date": today,
        "load": 810.0,
        "minutes": 90.0,
        "workouts": 1,
        "unscored_workouts": 0,
        "load_by_activity": {"running": 810.0},
    }
    assert result["weekly"][0]["load"] == 810.0


def test_a_window_that_ends_in_the_past_compares_up_to_its_last_day():
    thursday = LAST_MONDAY + timedelta(days=3)
    comparison = answer(story(), end=thursday)["comparison"]
    assert comparison["recent"]["end_date"] == thursday
    assert comparison["recent"]["start_date"] == thursday - timedelta(days=6)


def test_each_activity_is_compared_on_its_own():
    rows = {r["activity_type"]: r for r in answer(story())["comparison"]["by_activity"]}
    assert rows["running"] == {
        "activity_type": "running",
        "recent_load": 740.0,
        "baseline_load_per_week": 500.0,
        "ratio": 1.48,
        "recent_minutes": 120.0,
        "baseline_minutes_per_week": 90.0,
    }
    assert rows["walking"]["ratio"] == 1.0
    # Never scored: no load to compare, but the time is there.
    strength = rows["traditionalStrength"]
    assert (strength["recent_load"], strength["baseline_load_per_week"], strength["ratio"]) == (0.0, 0.0, None)
    assert (strength["recent_minutes"], strength["baseline_minutes_per_week"]) == (45.0, 45.0)


def test_under_four_weeks_of_history_there_is_no_comparison():
    first = LAST_SUNDAY - timedelta(days=26)  # 27 days of history
    workouts = [w for w in story() if w.day >= first]
    comparison = answer(workouts, first_day=first)["comparison"]
    assert comparison["status"] == "not_enough_history"
    assert comparison["history_days"] == 27
    assert comparison["baseline"] is None
    assert comparison["ratio"] is None and comparison["change_percent"] is None
    # What was done in the last seven days is still said.
    assert comparison["recent"]["load"] == 840.0


def test_with_exactly_four_weeks_the_baseline_is_the_three_weeks_there_are():
    first = LAST_SUNDAY - timedelta(days=27)  # Monday 21 September
    assert first == MONDAYS[1]
    workouts = [w for w in story() if w.day >= first]
    comparison = answer(workouts, first_day=first)["comparison"]
    assert comparison["status"] == "ok"
    assert comparison["history_days"] == 28
    baseline = comparison["baseline"]
    assert (baseline["start_date"], baseline["days"]) == (first, 21)
    assert baseline["load"] == 1800.0
    assert baseline["load_per_week"] == 600.0  # 1800 over three weeks
    assert comparison["ratio"] == 1.4


def test_a_baseline_never_reaches_past_28_days():
    comparison = answer(story() + [run(MONDAYS[0] - timedelta(days=1), 600, 10)])["comparison"]
    assert comparison["baseline"]["load"] == 2400.0


def test_an_athlete_with_no_workouts_has_no_comparison():
    comparison = answer([], first_day=None)["comparison"]
    assert comparison["status"] == "not_enough_history"
    assert comparison["history_days"] == 0
    assert comparison["recent"]["load"] == 0.0
    assert comparison["recent"]["days_without_workout"] == 7


def test_a_month_off_leaves_no_usual_week_to_compare_with():
    comparison = answer(harder_week(LAST_MONDAY))["comparison"]
    assert comparison["status"] == "no_baseline"
    assert comparison["ratio"] is None and comparison["change_percent"] is None
    assert comparison["baseline"]["workouts"] == 0
    assert comparison["baseline"]["days_without_workout"] == 28
    assert comparison["recent"]["load"] == 840.0


def test_a_baseline_of_unscored_workouts_is_no_baseline_either():
    gym = [LoadWorkout(monday + timedelta(days=2), "traditionalStrength", 60) for monday in MONDAYS]
    comparison = answer(gym + harder_week(LAST_MONDAY))["comparison"]
    assert comparison["status"] == "no_baseline"
    assert (comparison["baseline"]["workouts"], comparison["baseline"]["unscored_workouts"]) == (4, 4)
    assert comparison["baseline"]["minutes_per_week"] == 60.0


def test_a_quiet_week_reads_as_less_than_usual():
    workouts = [w for monday in MONDAYS for w in usual_week(monday)] + [run(LAST_MONDAY + timedelta(days=1), 30, 4)]
    comparison = answer(workouts)["comparison"]
    assert comparison["ratio"] == 0.2
    assert comparison["change_percent"] == -80


def test_the_comparison_can_be_asked_on_its_own():
    by_day = {}
    for w in story():
        by_day.setdefault(w.day, []).append(w)
    assert compare(by_day, LAST_SUNDAY, LONG_AGO)["ratio"] == 1.4


def test_the_default_window_is_whole_weeks_ending_with_this_one():
    thursday = date(2026, 10, 15)
    assert default_start(thursday) == date(2026, 7, 27)  # 12 Mondays, this week's included
    assert default_start(thursday, weeks=1) == date(2026, 10, 12)


def test_workouts_are_needed_back_to_the_start_of_the_baseline():
    today = date(2026, 10, 19)
    # A short window: the comparison reaches back further than the series.
    assert earliest_day_needed(date(2026, 10, 12), today, today) == date(2026, 9, 14)
    # A long one: the series does.
    assert earliest_day_needed(date(2026, 6, 1), today, today) == date(2026, 6, 1)


# ── through the API ──


def upload(client, day, hhmm="07:00", minutes=50, activity="running", **extra):
    start = datetime.fromisoformat(f"{day.isoformat()}T{hhmm}:00+00:00")
    payload = {
        "id": str(uuid.uuid4()),
        "activityType": activity,
        "startDate": start.isoformat(),
        "endDate": (start + timedelta(minutes=minutes)).isoformat(),
        "duration": minutes * 60,
        # What a real upload carries and this must never read.
        "heartRate": [{"timestamp": start.isoformat(), "value": 140}],
        **extra,
    }
    r = client.post(WORKOUTS, json=payload)
    assert r.status_code == 201, r.text
    return payload["id"]


def upload_story(client, long_history=True):
    """The same five weeks as `story()`, as the phone would send them, by
    someone who has been recording for more than a year."""
    if long_history:
        upload(client, LONG_AGO, estimatedEffortScore=5)
    for monday in [*MONDAYS, LAST_MONDAY]:
        last = monday == LAST_MONDAY
        upload(client, monday + timedelta(days=1), minutes=40, estimatedEffortScore=5)
        if last:
            upload(client, monday + timedelta(days=3), minutes=60, effortScore=8, estimatedEffortScore=6)
            upload(client, monday + timedelta(days=6), minutes=20, estimatedEffortScore=3)
        else:
            upload(client, monday + timedelta(days=3), minutes=50, estimatedEffortScore=6)
        upload(client, monday + timedelta(days=4), "17:30", minutes=45, activity="traditionalStrength")
        upload(client, monday + timedelta(days=5), "15:00", minutes=50, activity="walking", estimatedEffortScore=2)


def load(client, **params):
    r = client.get(LOAD, params=params)
    assert r.status_code == 200, r.text
    return r.json()


STORY_WINDOW = {"start_date": MONDAYS[0].isoformat(), "end_date": LAST_SUNDAY.isoformat()}


def test_the_story_comes_out_of_the_api_as_it_does_on_paper(client_a):
    upload_story(client_a)
    body = load(client_a, **STORY_WINDOW)

    assert (body["start_date"], body["end_date"], body["timezone"]) == ("2026-09-14", "2026-10-18", "UTC")
    assert [w["load"] for w in body["weekly"]] == [840.0, 600.0, 600.0, 600.0, 600.0]
    assert body["totals"]["load"] == 3240.0
    assert (body["totals"]["scored_workouts"], body["totals"]["unscored_workouts"]) == (16, 5)
    assert (body["totals"]["rated_workouts"], body["totals"]["estimated_workouts"]) == (1, 15)

    thursday = next(d for d in body["daily"] if d["date"] == "2026-10-15")
    assert thursday["load"] == 480.0  # the rating of 8, not the estimate of 6
    friday = next(d for d in body["daily"] if d["date"] == "2026-10-16")
    assert friday == {
        "date": "2026-10-16",
        "load": 0.0,
        "minutes": 45.0,
        "workouts": 1,
        "unscored_workouts": 1,
        "load_by_activity": {"traditionalStrength": None},
    }

    comparison = body["comparison"]
    assert comparison["status"] == "ok"
    assert comparison["recent"]["load"] == 840.0
    assert comparison["baseline"]["load_per_week"] == 600.0
    assert (comparison["ratio"], comparison["change_percent"]) == (1.4, 40)
    running = next(a for a in comparison["by_activity"] if a["activity_type"] == "running")
    assert (running["recent_load"], running["baseline_load_per_week"], running["ratio"]) == (740.0, 500.0, 1.48)


def test_load_is_not_mistaken_for_a_workout_id(client_a):
    """`/load` sits next to `/{workout_id}`; registered after it, it would be
    read as an id that is not a UUID."""
    assert client_a.get(LOAD).status_code == 200


def test_an_empty_account_gets_an_empty_answer(client_a):
    body = load(client_a)
    assert body["totals"]["workouts"] == 0
    assert len(body["weekly"]) == 12
    assert all(w["load"] == 0.0 for w in body["weekly"])
    assert body["comparison"]["status"] == "not_enough_history"
    assert body["comparison"]["history_days"] == 0


def test_the_window_defaults_to_twelve_weeks_ending_today(client_a):
    today = datetime.now(timezone.utc).date()
    body = load(client_a)
    assert body["end_date"] == today.isoformat()
    assert body["start_date"] == (week_start(today) - timedelta(weeks=11)).isoformat()
    assert body["weekly"][0]["complete"] is False
    assert all(w["complete"] for w in body["weekly"][1:])
    assert load(client_a, weeks=4)["start_date"] == (week_start(today) - timedelta(weeks=3)).isoformat()


def test_a_start_date_is_moved_back_to_its_monday(client_a):
    upload(client_a, date(2026, 10, 12), estimatedEffortScore=6)  # the Monday
    body = load(client_a, start_date="2026-10-14", end_date="2026-10-18")
    assert body["start_date"] == "2026-10-12"
    assert body["weekly"][0]["days"] == 7
    assert body["weekly"][0]["load"] == 300.0


def test_the_first_and_last_day_of_the_window_count_and_their_neighbours_do_not(client_a):
    upload(client_a, date(2026, 10, 4), "23:59", minutes=30, estimatedEffortScore=9)  # Sunday, the day before
    upload(client_a, date(2026, 10, 5), "00:00", minutes=30, estimatedEffortScore=4)  # 120
    upload(client_a, date(2026, 10, 18), "23:59", minutes=30, estimatedEffortScore=6)  # 180
    upload(client_a, date(2026, 10, 19), "00:00", minutes=30, estimatedEffortScore=9)  # the day after
    body = load(client_a, start_date="2026-10-05", end_date="2026-10-18")
    assert body["totals"]["load"] == 300.0
    assert [w["load"] for w in body["weekly"]] == [180.0, 120.0]
    assert body["daily"][0]["load"] == 180.0 and body["daily"][-1]["load"] == 120.0


def test_the_baseline_reaches_back_before_a_short_window(client_a):
    upload_story(client_a)
    body = load(client_a, start_date=LAST_MONDAY.isoformat(), end_date=LAST_SUNDAY.isoformat())
    assert len(body["weekly"]) == 1
    assert body["totals"]["load"] == 840.0
    assert body["comparison"]["baseline"]["load"] == 2400.0
    assert body["comparison"]["ratio"] == 1.4


def test_the_baseline_starts_at_the_athletes_first_workout(client_a):
    """Without the old workout the story is all there is: it starts on
    Tuesday 15 September, 34 days before the window ends, so the baseline is
    the 27 days from then and not 28 with a day from before they recorded."""
    upload_story(client_a, long_history=False)
    comparison = load(client_a, **STORY_WINDOW)["comparison"]
    assert comparison["history_days"] == 34
    baseline = comparison["baseline"]
    assert (baseline["start_date"], baseline["days"]) == ("2026-09-15", 27)
    assert baseline["load"] == 2400.0
    assert baseline["load_per_week"] == 622.2  # 2400 / 27 × 7
    assert comparison["ratio"] == 1.35


def test_the_timezone_decides_which_day_and_week_a_workout_is_in(client_a):
    # Sunday 22:30 in UTC is Monday 00:30 in Amsterdam (summer time).
    upload(client_a, date(2026, 10, 11), "22:30", minutes=30, estimatedEffortScore=4)
    window = {"start_date": "2026-10-05", "end_date": "2026-10-18"}
    utc = load(client_a, **window)
    assert [w["load"] for w in utc["weekly"]] == [0.0, 120.0]
    local = load(client_a, timezone="Europe/Amsterdam", **window)
    assert local["timezone"] == "Europe/Amsterdam"
    assert [w["load"] for w in local["weekly"]] == [120.0, 0.0]
    assert next(d for d in local["daily"] if d["load"])["date"] == "2026-10-12"


def test_days_are_counted_as_on_the_calendar(client_a):
    """The same rule as everywhere else (app/local_day.py): a workout in the
    zone it was recorded in, one that names none in the athlete's zone."""
    window = {"start_date": "2026-10-05", "end_date": "2026-10-18"}
    # Sunday 22:30 UTC, recorded in New York: Sunday evening there.
    upload(client_a, date(2026, 10, 11), "22:30", minutes=30, estimatedEffortScore=4, timeZone="America/New_York")
    # The same moment from an app that names no zone.
    upload(client_a, date(2026, 10, 11), "22:30", minutes=10, estimatedEffortScore=3)

    # No zone on the account, none asked for: the zone-less one is on UTC's
    # Sunday, and so is the New York one, on its own Sunday.
    assert [w["load"] for w in load(client_a, **window)["weekly"]] == [0.0, 150.0]

    # The athlete lives in Amsterdam, where that moment is Monday 00:30. The
    # zone-less workout moves to Monday; the one recorded in New York stays.
    r = client_a.put("/api/me/timezone", json={"timezone": "Europe/Amsterdam"})
    assert r.status_code == 200, r.text
    home = load(client_a, **window)
    assert home["timezone"] == "Europe/Amsterdam"
    assert [w["load"] for w in home["weekly"]] == [30.0, 120.0]

    # A zone asked for stands in for the athlete's, and never for the
    # workout's own.
    asked = load(client_a, timezone="UTC", **window)
    assert asked["timezone"] == "UTC"
    assert [w["load"] for w in asked["weekly"]] == [0.0, 150.0]


@pytest.mark.parametrize(
    "params",
    [
        {"end_date": "0001-01-05"},
        {"end_date": "0001-03-01"},
        {"start_date": "0001-01-01", "end_date": "0001-01-03"},
        {"end_date": "0001-01-01", "weeks": 1},
    ],
)
def test_a_date_too_far_back_for_its_window_answers_400(client_a, params):
    r = client_a.get(LOAD, params=params)
    assert r.status_code == 400, r.text


def test_the_earliest_window_that_fits_is_answered(client_a):
    # Year 2 has room behind it for the weeks and for the baseline.
    body = load(client_a, end_date="0002-06-30", weeks=4)
    assert body["totals"]["workouts"] == 0


def test_a_workout_without_a_duration_is_timed_by_the_clock(client_a):
    start = datetime(2026, 10, 13, 7, 0, tzinfo=timezone.utc)
    r = client_a.post(
        WORKOUTS,
        json={
            "id": str(uuid.uuid4()),
            "activityType": "running",
            "startDate": start.isoformat(),
            "endDate": (start + timedelta(minutes=40)).isoformat(),
            "effortScore": 5,
        },
    )
    assert r.status_code == 201, r.text
    assert load(client_a, **STORY_WINDOW)["totals"]["load"] == 200.0


def test_today_counts_for_this_week_and_not_for_the_last_seven_days(client_a):
    today = datetime.now(timezone.utc).date()
    upload(client_a, today, "00:00", minutes=30, estimatedEffortScore=6)
    body = load(client_a)
    assert body["daily"][0] == {
        "date": today.isoformat(),
        "load": 180.0,
        "minutes": 30.0,
        "workouts": 1,
        "unscored_workouts": 0,
        "load_by_activity": {"running": 180.0},
    }
    assert body["weekly"][0]["load"] == 180.0
    assert body["weekly"][0]["complete"] is False
    recent = body["comparison"]["recent"]
    assert recent["end_date"] == (today - timedelta(days=1)).isoformat()
    assert recent["load"] == 0.0


def test_an_end_date_in_the_future_is_today(client_a):
    today = datetime.now(timezone.utc).date()
    body = load(client_a, end_date=(today + timedelta(days=30)).isoformat())
    assert body["end_date"] == today.isoformat()


def test_the_daily_series_is_left_out_on_request(client_a):
    upload_story(client_a)
    body = load(client_a, daily="false", **STORY_WINDOW)
    assert body["daily"] is None
    assert body["weekly"][0]["load"] == 840.0


@pytest.mark.parametrize(
    ("params", "status"),
    [
        ({"timezone": "Mars/Olympus"}, 400),
        ({"start_date": "2026-10-19", "end_date": "2026-10-18"}, 400),
        # After the end although its Monday is not.
        ({"start_date": "2026-10-16", "end_date": "2026-10-14"}, 400),
        ({"start_date": "2025-01-06", "end_date": "2026-10-18"}, 400),  # more than 53 weeks
        ({"weeks": 0}, 422),
        ({"weeks": 54}, 422),
        ({"start_date": "last week"}, 422),
    ],
)
def test_a_window_that_cannot_be_answered_is_refused(client_a, params, status):
    assert client_a.get(LOAD, params=params).status_code == status


def test_a_year_of_weeks_is_the_most_that_is_answered(client_a):
    body = load(client_a, weeks=53, daily="false")
    assert len(body["weekly"]) == 53


def test_the_answer_is_worked_out_without_reading_any_workouts_data(client_a, engine):
    """A workout's `data` holds its route and samples, hundreds of kB each.
    The load is made from columns, so no query may ask for it."""
    upload_story(client_a)
    statements = []

    def note(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    try:
        body = load(client_a, **STORY_WINDOW)
    finally:
        event.remove(engine, "before_cursor_execute", note)

    assert body["totals"]["workouts"] == 21
    about_workouts = [s for s in statements if "FROM workout" in s]
    assert len(about_workouts) == 2  # the window, and the first workout's date
    for statement in about_workouts:
        assert "workout.data" not in statement
        assert "plan_deviation" not in statement


# ── whose workouts, and who may ask ──


def test_another_athletes_workouts_do_not_count(client_a, client_b):
    upload_story(client_b)
    mine = load(client_a, **STORY_WINDOW)
    assert mine["totals"]["workouts"] == 0
    assert mine["comparison"]["status"] == "not_enough_history"
    assert mine["comparison"]["history_days"] == 0
    assert load(client_b, **STORY_WINDOW)["totals"]["load"] == 3240.0


def test_it_needs_a_token():
    assert TestClient(app).get(LOAD).status_code in (401, 403)


def _coach_client(client) -> TestClient:
    minted = client.post("/api/auth/tokens", json={"name": "Coach · test", "scope": "coach"})
    assert minted.status_code == 201, minted.text
    coach = TestClient(app)
    coach.headers["Authorization"] = f"Bearer {minted.json()['token']}"
    return coach


def test_a_coach_token_gets_the_same_answer(client_a):
    upload_story(client_a)
    coach = _coach_client(client_a)
    assert load(coach, **STORY_WINDOW) == load(client_a, **STORY_WINDOW)


def test_effort_is_training_data_so_it_stays_when_nothing_else_is_shared(client_a):
    """Workouts and their effort are the `training` domain, which cannot be
    withheld. An athlete who shares nothing else still has a load."""
    upload_story(client_a)
    full = load(client_a, **STORY_WINDOW)
    assert client_a.put(CONSENT, json={"domains": ["training"]}).status_code == 200

    coach = _coach_client(client_a)
    assert load(coach, **STORY_WINDOW) == full
    # And for a full token that asks on the coach's behalf.
    scoped = client_a.get(LOAD, params=STORY_WINDOW, headers={"X-Consent-Scope": "coach"})
    assert scoped.status_code == 200
    assert scoped.json() == full


def test_the_answer_holds_nothing_from_another_domain(client_a):
    """VO2 max rides on a workout and is a `body` figure. Nothing of the kind
    may come out here, where a coach's read is not filtered."""
    upload(client_a, date(2026, 10, 13), estimatedEffortScore=6, vo2Max=52.3, endHeartRate=171)
    text = client_a.get(LOAD, params=STORY_WINDOW).text
    assert "52.3" not in text and "171" not in text
    assert "vo2" not in text and "heart" not in text
