"""Best efforts: the fastest stretch of each standard distance, read from the
kilometre splits of the runs the server holds.

The first half is the arithmetic on hand-built splits whose answer can be
worked out on paper; the second half is the endpoint: which runs count,
all-time against the recent window, whose runs they are, and the coach.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import app.routes.workouts as workouts_routes
from app.best_efforts import RunEfforts, RunEffortsMemo, _fastest, run_efforts
from app.main import app

URL = "/api/workouts/best-efforts"
NOW = datetime.now(timezone.utc)


def iso(when: datetime) -> str:
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_splits(seconds, metres=None, start="2026-10-02T06:00:00Z", dated=True, paused=None):
    """One split per entry of `seconds` (time on the clock), a kilometre each
    unless `metres` says otherwise. `paused` takes seconds off a split's
    `duration`, as the phone does for a pause inside it."""
    metres = metres or [1000.0] * len(seconds)
    at = datetime.fromisoformat(start)
    out = []
    for i, (s, m) in enumerate(zip(seconds, metres)):
        moving = s - (paused or {}).get(i, 0)
        split = {"index": i + 1, "distance": m, "duration": moving, "pace": moving / m * 1000}
        if dated:
            split["startDate"] = iso(at)
            split["endDate"] = iso(at + timedelta(seconds=s))
        at += timedelta(seconds=s)
        out.append(split)
    return out


# ── the arithmetic ──


def test_the_fastest_run_of_whole_kilometres():
    efforts = run_efforts(make_splits([330, 300, 290, 280, 285, 295, 340]))
    # 300 + 290 + 280 + 285 + 295, the five kilometres from the second on.
    assert efforts["5k"].time == 1450
    assert efforts["5k"].start_distance == 1000
    assert efforts["5k"].started_at == datetime(2026, 10, 2, 6, 5, 30, tzinfo=timezone.utc)
    # The fastest single kilometre is the fourth.
    assert efforts["1k"].time == 280
    assert efforts["1k"].start_distance == 3000
    assert set(efforts) == {"1k", "5k"}


def test_a_run_shorter_than_the_distance_holds_none_of_it():
    efforts = run_efforts(make_splits([300, 300, 300, 300], metres=[1000, 1000, 1000, 900]))
    assert set(efforts) == {"1k"}
    assert run_efforts(make_splits([200], metres=[600])) == {}


def test_a_shorter_last_split_is_part_of_the_run():
    # Five kilometres in 5:00 each, then 400 m in 1:40 (4:10 per km). The last
    # 5 km are 600 m of the first kilometre, four whole ones and the 400 m.
    efforts = run_efforts(make_splits([300, 300, 300, 300, 300, 100], metres=[1000] * 5 + [400]))
    assert efforts["5k"].time == pytest.approx(0.6 * 300 + 4 * 300 + 100)
    assert efforts["5k"].start_distance == pytest.approx(400)
    # And the fastest kilometre is the last one of the run: 600 m at 5:00, 400 m at 4:10.
    assert efforts["1k"].time == pytest.approx(0.6 * 300 + 100)
    assert efforts["1k"].start_distance == pytest.approx(4400)


def test_part_of_a_kilometre_is_taken_at_that_kilometres_pace():
    # Kilometres of 400 s, 200 s and 400 s: the fastest 1500 m is the middle
    # one with half of a slow one, 400 s, and not 500 s from the start. The
    # first of the stretches that take 400 s starts 500 m in, 200 s on the clock.
    assert _fastest([0, 1000, 2000, 3000], [0, 400, 600, 1000], 1500) == pytest.approx((400, 500, 200))
    assert _fastest([0, 1000, 2000, 3000], [0, 400, 600, 1000], 3000) == pytest.approx((1000, 0, 0))
    assert _fastest([0, 1000, 2000, 3000], [0, 400, 600, 1000], 3001) is None
    # A half marathon is 21 kilometres and 97.5 m of the next, here a slow one.
    half = run_efforts(make_splits([300] * 21 + [400]))["half_marathon"]
    assert half.time == pytest.approx(21 * 300 + 0.0975 * 400)
    even = run_efforts(make_splits([300] * 43))
    assert even["half_marathon"].time == pytest.approx(21.0975 * 300)
    assert even["marathon"].time == pytest.approx(42.195 * 300)


def test_time_is_the_clock_and_not_the_moving_time():
    # The second kilometre took 15 and a half minutes on the clock with a pause
    # in it, and its `duration` says 3:50. It is not the fastest kilometre.
    splits = make_splits([330, 930, 325, 320], paused={1: 700})
    assert splits[1]["duration"] == 230
    efforts = run_efforts(splits)
    assert efforts["1k"].time == 320
    assert efforts["1k"].start_distance == 3000


def test_splits_without_dates_fall_back_on_their_duration():
    efforts = run_efforts(make_splits([330, 300, 290, 280, 285, 295, 340], dated=False))
    assert efforts["5k"].time == 1450
    assert efforts["5k"].started_at is None


def test_one_split_without_a_clock_time_leaves_the_rest_on_the_clock():
    # Five kilometres with ten minutes paused in the third, then a last
    # sliver of a split that starts and ends in the same instant.
    splits = make_splits([300, 300, 900, 300, 300], paused={2: 600})
    end = splits[-1]["endDate"]
    splits.append({"index": 6, "distance": 20.0, "duration": 5.0, "startDate": end, "endDate": end})
    efforts = run_efforts(splits)
    # 35:00 on the clock, pause included: not the 25:00 the moving times add
    # up to.
    assert efforts["5k"].time == 2100
    assert efforts["1k"].time == 300


def test_a_split_without_dates_ends_the_stretch_in_a_run_that_has_them():
    splits = make_splits([330, 300, 290, 280, 285, 295, 340])
    for key in ("startDate", "endDate"):
        del splits[3][key]
    efforts = run_efforts(splits)
    # Three kilometres on either side of it: no five in one piece.
    assert "5k" not in efforts
    # The fastest kilometre left is the fifth, and it starts when its split
    # says it does, with nothing lost for the split that has no time.
    assert efforts["1k"].time == 285
    assert efforts["1k"].start_distance == 4000
    assert efforts["1k"].started_at == datetime(2026, 10, 2, 6, 20, 0, tzinfo=timezone.utc)


def test_splits_are_brought_in_line_with_the_recorded_distance():
    # The route adds up to 9.95 km where the watch recorded 10.05 km.
    splits = make_splits([300] * 9 + [285], metres=[1000] * 9 + [950])
    assert "10k" not in run_efforts(splits)
    efforts = run_efforts(splits, total_distance=10_050.0)
    # Even pace throughout, so 10 km of the 10.05 took that share of the clock.
    assert efforts["10k"].time == pytest.approx(2985 * 10_000 / 10_050)
    # A whole-run effort has the run's own average pace, never a slower one.
    assert efforts["10k"].time / 10 == pytest.approx(2985 / 10.05)


def test_a_route_longer_than_the_recorded_distance_only_slows_the_run():
    splits = make_splits([300] * 10, metres=[1030] * 10)
    assert run_efforts(splits)["10k"].time == pytest.approx(3000 * 10_000 / 10_300)
    assert run_efforts(splits, total_distance=10_000.0)["10k"].time == pytest.approx(3000)


def test_splits_are_not_stretched_far_to_reach_the_recorded_distance():
    # A route that lost the signal: 8 km of splits for a recorded 10 km.
    splits = make_splits([300] * 8)
    efforts = run_efforts(splits, total_distance=10_000.0)
    assert "10k" not in efforts
    # Two percent at most, so a kilometre is 1020 m and no more.
    assert efforts["1k"].time == pytest.approx(300 / 1.02)


def test_a_split_nobody_could_have_run_ends_the_stretch():
    # A kilometre in one minute: a GPS jump, or the watch left on in a car.
    efforts = run_efforts(make_splits([300, 60, 310, 300, 300, 300]))
    assert efforts["1k"].time == 300
    assert efforts["1k"].start_distance == 0
    assert "5k" not in efforts
    # The same split is an ordinary one on a bike.
    assert run_efforts(make_splits([300, 60, 310, 300, 300, 300]), activity_type="cycling")["1k"].time == 60


def test_a_jump_with_a_pause_in_it_still_ends_the_stretch():
    # The fourth kilometre took a minute of moving and two and a half paused:
    # 3:30 on the clock, which no floor would catch, and a jump all the same.
    splits = make_splits([330, 330, 330, 210, 330, 330], paused={3: 150})
    assert splits[3]["duration"] == 60
    efforts = run_efforts(splits)
    assert efforts["1k"].time == 330
    assert "5k" not in efforts
    # A pause alone does not: the same kilometre with four minutes of moving.
    paused_only = run_efforts(make_splits([330, 330, 330, 390, 330, 330], paused={3: 150}))
    assert "5k" in paused_only


def test_what_is_not_a_list_of_splits_gives_nothing():
    assert run_efforts(None) == {}
    assert run_efforts([]) == {}
    assert run_efforts({"splits": []}) == {}
    # /splits falls back on a workout's events; they are not splits.
    assert run_efforts([{"type": "pause", "startDate": "2026-10-02T06:00:00Z"}, "x", 3]) == {}
    # A split without a distance breaks the run in two.
    splits = make_splits([300] * 6)
    del splits[2]["distance"]
    assert set(run_efforts(splits)) == {"1k"}


def test_the_memo_forgets_a_run_that_changed_and_stays_bounded():
    memo = RunEffortsMemo(max_runs=2)
    first, second, third = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    run = RunEfforts(has_splits=True, efforts={})
    stamp = datetime(2026, 10, 2, tzinfo=timezone.utc)
    memo.put(first, stamp, run)
    assert memo.get(first, stamp) is run
    assert memo.get(first, stamp + timedelta(seconds=1)) is None
    memo.put(second, stamp, run)
    memo.put(third, stamp, run)
    assert memo.get(first, stamp) is None
    assert memo.get(second, stamp) is run and memo.get(third, stamp) is run


# ── the endpoint ──


def post_run(client, seconds, *, days_ago=1, activity="running", metres=None, plan_workout_id=None, workout_id=None):
    """Upload a run made of these splits, started `days_ago` days ago."""
    start = (NOW - timedelta(days=days_ago)).replace(microsecond=0)
    splits = make_splits(seconds, metres=metres, start=iso(start))
    payload = {
        "id": workout_id or str(uuid.uuid4()),
        "activityType": activity,
        "startDate": iso(start),
        "endDate": iso(start + timedelta(seconds=sum(seconds))),
        "duration": float(sum(seconds)),
        "totalDistance": float(sum(s["distance"] for s in splits)),
        "splits": splits,
        # What must stay in the database when the splits are read.
        "route": [{"latitude": 38.7, "longitude": -9.17, "timestamp": iso(start)}],
    }
    if plan_workout_id:
        payload["planWorkoutId"] = plan_workout_id
    r = client.post("/api/workouts", json=payload)
    assert r.status_code == 201, r.text
    return payload["id"]


def by_distance(client, **params) -> dict:
    r = client.get(URL, params=params)
    assert r.status_code == 200, r.text
    return {e["distance"]: e for e in r.json()["efforts"]}


def test_an_account_without_runs_gets_every_distance_empty(client_a):
    body = client_a.get(URL).json()
    assert [e["distance"] for e in body["efforts"]] == ["1k", "5k", "10k", "half_marathon", "marathon"]
    assert all(e["all_time"] is None and e["recent"] is None and e["new_best"] is False for e in body["efforts"])
    assert (body["runs"], body["runs_with_splits"]) == (0, 0)
    assert body["activity_type"] == "running"


def test_the_best_effort_names_its_time_pace_run_and_place(client_a):
    run = post_run(client_a, [330, 300, 290, 280, 285, 295, 340])
    efforts = by_distance(client_a)
    five = efforts["5k"]["all_time"]
    assert five["time"] == 1450.0
    assert five["pace"] == 290.0
    assert five["start_distance"] == 1000.0
    assert five["runs"] == 1
    assert five["workout"]["id"] == run
    assert five["workout"]["title"] is None
    assert five["workout"]["total_distance"] == 7000.0
    assert efforts["5k"]["recent"] == five
    assert efforts["1k"]["all_time"]["time"] == 280.0
    assert efforts["10k"]["all_time"] is None


def test_the_run_is_named_after_the_session_it_counts_for(client_a):
    session = client_a.post("/api/queue", json={"activityType": "running", "title": "Tempo 5k @ threshold"})
    assert session.status_code == 201, session.text
    post_run(client_a, [300] * 5, plan_workout_id=session.json()["id"])
    assert by_distance(client_a)["5k"]["all_time"]["workout"]["title"] == "Tempo 5k @ threshold"


def test_the_fastest_of_several_runs_wins_and_the_runs_are_counted(client_a):
    post_run(client_a, [300] * 5, days_ago=30)
    fastest = post_run(client_a, [290] * 6, days_ago=20)
    post_run(client_a, [310] * 5, days_ago=10)
    post_run(client_a, [280] * 2, days_ago=5)  # too short for 5 km, fastest over 1 km
    efforts = by_distance(client_a)
    assert efforts["5k"]["all_time"]["time"] == 1450.0
    assert efforts["5k"]["all_time"]["workout"]["id"] == fastest
    assert efforts["5k"]["all_time"]["runs"] == 3
    assert efforts["1k"]["all_time"]["time"] == 280.0
    assert efforts["1k"]["all_time"]["runs"] == 4


def test_other_activities_are_left_out_unless_asked_for(client_a):
    post_run(client_a, [300] * 5)
    ride = post_run(client_a, [150] * 5, activity="cycling")
    assert by_distance(client_a)["5k"]["all_time"]["time"] == 1500.0
    cycling = by_distance(client_a, activity_type="cycling")
    assert cycling["5k"]["all_time"]["workout"]["id"] == ride
    assert cycling["5k"]["all_time"]["time"] == 750.0


def test_a_run_without_splits_is_counted_and_holds_nothing(client_a):
    post_run(client_a, [300] * 5)
    treadmill = {
        "id": str(uuid.uuid4()),
        "activityType": "running",
        "startDate": iso(NOW - timedelta(days=2)),
        "endDate": iso(NOW - timedelta(days=2) + timedelta(seconds=1200)),
        "duration": 1200.0,
        "totalDistance": 5000.0,  # 4:00 per km, by the treadmill's own count
    }
    assert client_a.post("/api/workouts", json=treadmill).status_code == 201
    body = client_a.get(URL).json()
    assert (body["runs"], body["runs_with_splits"]) == (2, 1)
    assert (body["recent_runs"], body["recent_runs_with_splits"]) == (2, 1)
    assert next(e for e in body["efforts"] if e["distance"] == "5k")["all_time"]["time"] == 1500.0


def test_an_old_peak_and_a_current_reference_are_told_apart(client_a):
    peak = post_run(client_a, [270] * 5, days_ago=400)
    current = post_run(client_a, [300] * 5, days_ago=10)
    five = by_distance(client_a)["5k"]
    assert five["all_time"]["workout"]["id"] == peak
    assert five["recent"]["workout"]["id"] == current
    assert five["recent"]["time"] == 1500.0
    assert (five["new_best"], five["improved_by"]) == (False, None)


def test_a_recent_best_that_beats_everything_before_it_is_marked(client_a):
    post_run(client_a, [300] * 5, days_ago=200)
    post_run(client_a, [296] * 5, days_ago=30)
    best = post_run(client_a, [290] * 5, days_ago=10)
    five = by_distance(client_a)["5k"]
    assert five["all_time"]["workout"]["id"] == five["recent"]["workout"]["id"] == best
    assert (five["new_best"], five["improved_by"]) == (True, 50.0)
    # Nothing came before the window when it is wide enough, so nothing was beaten.
    wide = by_distance(client_a, days=365)["5k"]
    assert (wide["new_best"], wide["improved_by"]) == (False, None)


def test_the_window_can_be_given_in_days_or_as_dates(client_a):
    old = post_run(client_a, [280] * 5, days_ago=60)
    new = post_run(client_a, [300] * 5, days_ago=5)
    assert by_distance(client_a, days=30)["5k"]["recent"]["workout"]["id"] == new
    assert by_distance(client_a, days=90)["5k"]["recent"]["workout"]["id"] == old
    between = by_distance(
        client_a, start_after=iso(NOW - timedelta(days=70)), start_before=iso(NOW - timedelta(days=50))
    )["5k"]
    assert between["recent"]["workout"]["id"] == old
    # `start_before` alone ends the window there, `days` long.
    ended = client_a.get(URL, params={"start_before": iso(NOW - timedelta(days=50)), "days": 30}).json()
    assert ended["recent_runs"] == 1
    assert client_a.get(URL, params={"days": 0}).status_code == 422


def test_a_dateless_window_is_read_as_utc(client_a):
    post_run(client_a, [300] * 5, days_ago=5)
    naive = (NOW - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%S")
    assert by_distance(client_a, start_after=naive)["5k"]["recent"]["time"] == 1500.0


def test_efforts_are_the_athletes_own(client_a, client_b):
    post_run(client_a, [300] * 5)
    body = client_b.get(URL).json()
    assert body["runs"] == 0
    assert all(e["all_time"] is None for e in body["efforts"])


def test_the_path_is_not_read_as_a_workout_id(client_a):
    assert client_a.get(URL).status_code == 200
    assert client_a.get("/api/workouts/not-a-workout").status_code == 422


def test_the_coach_may_read_them(client_a):
    post_run(client_a, [300] * 5)
    minted = client_a.post("/api/auth/tokens", json={"name": "Coach · Claude", "scope": "coach"}).json()
    coach = TestClient(app)
    coach.headers["Authorization"] = f"Bearer {minted['token']}"
    r = coach.get(URL)
    assert r.status_code == 200, r.text
    assert next(e for e in r.json()["efforts"] if e["distance"] == "5k")["all_time"]["time"] == 1500.0
    # Workouts are always shared, whatever else the athlete keeps back.
    client_a.put("/api/me/data-consent", json={"domains": []})
    assert coach.get(URL).status_code == 200


def test_a_runs_splits_are_read_once_and_again_when_it_changes(client_a, monkeypatch):
    read = []
    real = workouts_routes.run_efforts

    def counting(splits, *args):
        read.append(len(splits or []))
        return real(splits, *args)

    monkeypatch.setattr(workouts_routes, "run_efforts", counting)
    run = post_run(client_a, [300] * 5)
    post_run(client_a, [310] * 5, days_ago=3)

    assert by_distance(client_a)["5k"]["all_time"]["time"] == 1500.0
    assert len(read) == 2
    assert by_distance(client_a)["5k"]["all_time"]["time"] == 1500.0
    assert len(read) == 2

    # The phone uploads a run again; this time it is faster.
    post_run(client_a, [290] * 5, workout_id=run)
    assert by_distance(client_a)["5k"]["all_time"]["time"] == 1450.0
    assert len(read) == 3


def test_a_window_no_calendar_reaches_answers_400(client_a):
    r = client_a.get(URL, params={"start_before": "0001-01-02T00:00:00Z"})
    assert r.status_code == 400, r.text
    # With its own start the same end is a window like any other.
    r = client_a.get(URL, params={"start_before": "0001-01-02T00:00:00Z", "start_after": "0001-01-01T00:00:00Z"})
    assert r.status_code == 200, r.text


def test_a_run_deleted_while_the_efforts_are_read_is_left_out(client_a, monkeypatch):
    gone = post_run(client_a, [280] * 5)
    post_run(client_a, [310] * 5, days_ago=3)
    real = workouts_routes._held_by_each_run

    def without_the_deleted_run(db, rows):
        held = real(db, rows)
        held.pop(uuid.UUID(gone))
        return held

    monkeypatch.setattr(workouts_routes, "_held_by_each_run", without_the_deleted_run)
    r = client_a.get(URL)
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["runs"], body["runs_with_splits"]) == (1, 1)
    assert {e["distance"]: e for e in body["efforts"]}["5k"]["all_time"]["time"] == 1550.0
