"""Input that made later reads fail, or was a 500, is refused with a 422.

A date near either end of the calendar was the worst of it: it was stored,
and every list that held it failed from then on.
"""

import json
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import local_day
from app.best_efforts import run_efforts
from app.main import app
from app.models.queue import WorkoutQueue

NAN, INF = float("nan"), float("inf")
# Valid ISO 8601. The first and last cannot be written in UTC, the other two
# not in a zone west or east of it.
OFF_THE_CALENDAR = [
    "0001-01-01T00:00:00+14:00",
    "0001-01-01T00:00:00Z",
    "9999-12-31T23:00:00Z",
    "9999-12-31T23:00:00-12:00",
]
LISTS = [
    "/api/workouts",
    "/api/workouts/summary",
    "/api/workouts/load",
    "/api/workouts/best-efforts",
    "/api/workouts/queue",
    "/api/workouts/queue/scheduled?from=2020-01-01T00:00:00Z",
    "/api/workouts/actions",
    "/api/workouts/feedback",
    "/api/workouts/inventory",
    "/api/queue",
    "/api/queue/pending",
    "/api/shoes",
    "/api/fuel/history",
    "/api/schedule/calendar",
]


@pytest.fixture()
def client(client_a):
    own = TestClient(app, raise_server_exceptions=False)
    own.headers["Authorization"] = client_a.headers["Authorization"]
    return own


def send(client, method, url, body):
    """As text, because the test client itself refuses to write NaN."""
    return client.request(method, url, content=json.dumps(body), headers={"Content-Type": "application/json"})


def refused(client, method, url, body):
    r = send(client, method, url, body)
    assert r.status_code == 422, (r.status_code, r.text[:300])
    for path in LISTS:
        assert client.get(path).status_code == 200, path


def workout(**over):
    return {
        "id": str(uuid.uuid4()),
        "activityType": "running",
        "startDate": "2026-06-01T07:00:00Z",
        "endDate": "2026-06-01T08:00:00Z",
        "duration": 3600,
        "totalDistance": 10000,
        **over,
    }


def session(**over):
    return {"activityType": "running", "title": "Easy run", **over}


def check_in(**over):
    return {
        "id": str(uuid.uuid4()),
        "workoutId": str(uuid.uuid4()),
        "workoutName": "Easy run",
        "scheduledDate": "2026-06-01T07:00:00Z",
        "detectedAt": "2026-06-01T07:00:00Z",
        "reason": "busy",
        "action": "skip",
        "dismissed": False,
        **over,
    }


@pytest.mark.parametrize(
    "over",
    [
        *({"startDate": when} for when in OFF_THE_CALENDAR),
        *({"endDate": when} for when in OFF_THE_CALENDAR),
    ],
    ids=str,
)
def test_workout(client, over):
    refused(client, "POST", "/api/workouts", workout(**over))


@pytest.mark.parametrize("bad", [NAN, INF, -INF, "NaN"], ids=str)
def test_a_figure_that_is_no_number_is_left_out_of_the_workout(client, bad):
    """The workout is kept: the phone would send a refused one again for ever.
    Stored, the figure turned every total it was part of into nothing."""
    figures = ["duration", "totalDistance", "totalEnergyBurned", "effortScore", "endHeartRate", "vo2Max"]
    when = local_day.now().replace(microsecond=0)
    over = {"startDate": when.isoformat(), "endDate": (when + timedelta(minutes=30)).isoformat()}
    assert send(client, "POST", "/api/workouts", workout(**over)).status_code == 201
    r = send(client, "POST", "/api/workouts", workout(**over, **dict.fromkeys(figures, bad)))
    assert r.status_code == 201, r.text
    stored = r.json()
    assert [stored[k] for k in ("duration", "total_distance", "total_energy_burned", "effort_score")] == [None] * 4

    [week] = client.get("/api/workouts/summary", params={"period": "week"}).json()
    assert (week["count"], week["total_distance"], week["total_duration"]) == (2, 10000, 3600)
    # Without a duration the load goes by the clock.
    assert client.get("/api/workouts/load").json()["weekly"][0]["minutes"] == 90


FIGURES = {
    "duration": 3600.0,
    "totalDistance": 10000.0,
    "totalEnergyBurned": 600.0,
    "effortScore": 7.0,
    "estimatedEffortScore": 6.0,
    "endHeartRate": 160.0,
    "heartRateAfter1Min": 130.0,
    "heartRateAfter2Min": 110.0,
    "vo2Max": 50.0,
}


def _figures_after(client, second_upload):
    run = workout(**FIGURES)
    first = send(client, "POST", "/api/workouts", run).json()
    names = [k for k in first if k.replace("_", "").lower() in {f.lower() for f in FIGURES}]
    assert sorted(first[k] for k in names) == sorted(FIGURES.values())
    for figure in FIGURES:
        run.pop(figure)
    r = send(client, "POST", "/api/workouts", {**run, **second_upload})
    assert r.status_code == 201, r.text
    return sorted((r.json()[k] for k in names), key=str), first, r.json()


@pytest.mark.parametrize("bad", [NAN, INF, "NaN"], ids=str)
def test_a_figure_that_is_no_number_does_not_erase_the_stored_one(client, bad):
    _, first, again = _figures_after(client, dict.fromkeys(FIGURES, bad))
    assert {**again, "updated_at": None} == {**first, "updated_at": None}


@pytest.mark.parametrize("second", [{}, dict.fromkeys(FIGURES)], ids=["left out", "null"])
def test_a_figure_that_is_not_there_any_more_still_goes(client, second):
    assert _figures_after(client, second)[0] == [None] * len(FIGURES)


def test_only_the_figure_that_is_no_number_stays(client):
    _, _, again = _figures_after(client, {"duration": NAN, "totalDistance": 9000, "vo2Max": None})
    assert (again["duration"], again["total_distance"], again["vo2_max"]) == (3600, 9000, None)


EFFORTS = {"effortScore": "effort_score", "estimatedEffortScore": "estimated_effort_score"}
# An effort is 1 to 10. Apple Health holds a 0 for some workouts.
OFF_THE_SCALE = [0, 0.9, 10.1, 11, -4, 250, "0"]


@pytest.mark.parametrize("off", OFF_THE_SCALE, ids=repr)
@pytest.mark.parametrize("effort", EFFORTS)
def test_an_effort_off_the_scale_is_left_out_of_the_workout(client, effort, off):
    """The workout was refused whole for it, so it never arrived: the phone
    app up to 1.0 sends the effort as Health holds it."""
    [other] = set(EFFORTS) - {effort}
    r = send(client, "POST", "/api/workouts", workout(**{effort: off, other: 6}))
    assert r.status_code == 201, r.text
    stored = client.get(f"/api/workouts/{r.json()['id']}").json()
    assert (stored[EFFORTS[effort]], stored[EFFORTS[other]]) == (None, 6)
    assert (stored["duration"], stored["total_distance"]) == (3600, 10000)


@pytest.mark.parametrize("on", [1, 1.0, 5.5, 10, "7"], ids=repr)
def test_an_effort_on_the_scale_is_kept(client, on):
    stored = send(client, "POST", "/api/workouts", workout(**dict.fromkeys(EFFORTS, on))).json()
    assert [stored[name] for name in EFFORTS.values()] == [float(on)] * 2


@pytest.mark.parametrize("effort", EFFORTS)
def test_an_effort_that_is_not_a_figure_is_still_refused(client, effort):
    refused(client, "POST", "/api/workouts", workout(**{effort: "hard"}))


def test_an_own_effort_off_the_scale_does_not_hide_the_watchs(client):
    """Stored, a 0 would be the athlete's own rating, and the load of the
    workout nothing."""
    when = local_day.now().replace(microsecond=0)
    over = {"startDate": when.isoformat(), "endDate": (when + timedelta(minutes=30)).isoformat(), "duration": 1800}
    r = send(client, "POST", "/api/workouts", workout(**over, effortScore=0, estimatedEffortScore=6))
    assert r.status_code == 201, r.text
    week = client.get("/api/workouts/load").json()["weekly"][0]
    assert (week["load"], week["unscored_workouts"]) == (180, 0)


WITHOUT_AN_EFFORT = {
    "left out": {},
    "null": dict.fromkeys(EFFORTS),
    **{f"off the scale: {off!r}": dict.fromkeys(EFFORTS, off) for off in OFF_THE_SCALE},
}


@pytest.mark.parametrize("efforts", WITHOUT_AN_EFFORT.values(), ids=WITHOUT_AN_EFFORT)
def test_a_later_upload_without_an_effort_takes_the_stored_one_away(client, efforts):
    """The server puts an upload in place of what it has, and an effort off
    the scale is an upload without one, however it says so: the phone app
    leaves such a figure out itself from 1.0.1, and an older one that sends
    it has to come to the same workout."""
    rest = {figure: value for figure, value in FIGURES.items() if figure not in EFFORTS}
    _, first, again = _figures_after(client, {**rest, **efforts})
    assert {**again, "updated_at": None} == {**first, **dict.fromkeys(EFFORTS.values()), "updated_at": None}


def test_only_the_effort_that_is_off_the_scale_goes(client):
    _, _, again = _figures_after(client, {"effortScore": 0, "estimatedEffortScore": 4, "duration": 3000})
    assert (again["effort_score"], again["estimated_effort_score"], again["duration"]) == (None, 4, 3000)


@pytest.mark.parametrize("body", [[], [1], "run", 5])
def test_a_body_that_is_not_a_workout(client, body):
    refused(client, "POST", "/api/workouts", body)


def test_what_fits_is_still_taken(client):
    body = workout(startDate="1900-01-01T00:00:00Z", splits=[{"distance": 1000.5}], data=None)
    r = send(client, "POST", "/api/workouts", body)
    assert r.status_code == 201, r.text
    assert r.json()["data"] == {"splits": [{"distance": 1000.5}]}


@pytest.mark.parametrize("when", OFF_THE_CALENDAR)
def test_session(client, when):
    over = {"scheduledDate": when}
    refused(client, "POST", "/api/queue", session(**over))
    refused(client, "POST", "/api/queue/batch", [session(), session(**over)])
    made = send(client, "POST", "/api/queue", session()).json()["id"]
    refused(client, "PATCH", f"/api/queue/{made}", over)


@pytest.mark.parametrize("when", OFF_THE_CALENDAR)
def test_the_date_inside_a_composition(client, when):
    over = {"workoutData": {"scheduledDate": when}}
    refused(client, "POST", "/api/queue", session(**over))
    refused(client, "POST", "/api/queue/batch", [session(), session(**over)])
    made = send(client, "POST", "/api/queue", session()).json()["id"]
    refused(client, "PATCH", f"/api/queue/{made}", over)
    edit = {"workoutId": made, "action": "edit", "composition": {"scheduledDate": when}}
    refused(client, "POST", "/api/workouts/actions", edit)
    refused(client, "POST", "/api/workouts/actions/batch", [edit])


@pytest.mark.parametrize("when", OFF_THE_CALENDAR)
def test_a_composition_stored_with_such_a_date_is_an_undated_one(client, session_factory, when):
    """From before it was refused. The phone is not handed the session, as it
    cannot read one without a date, and still gets the others."""
    made = send(client, "POST", "/api/queue", session()).json()["id"]
    with session_factory() as db:
        db.get(WorkoutQueue, uuid.UUID(made)).workout_data = {"scheduledDate": when}
        db.commit()
    for path in LISTS:
        assert client.get(path).status_code == 200, path
    assert [i["scheduled_date"] for i in client.get("/api/queue").json()] == [None]
    good = send(client, "POST", "/api/queue", session(workoutData={"scheduledDate": "2026-06-01T07:00:00Z"})).json()
    assert [c["id"] for c in client.get("/api/workouts/queue").json()] == [good["id"]]


@pytest.mark.parametrize("field", ["scheduledDate", "detectedAt", "acknowledgedAt", "newDate"])
@pytest.mark.parametrize("when", OFF_THE_CALENDAR)
def test_check_in(client, field, when):
    refused(client, "POST", "/api/workouts/feedback", check_in(action="move", **{field: when}))


@pytest.mark.parametrize("over", [{"startDistance": INF}, {"targetDistance": INF}, {"startDistance": NAN}], ids=str)
def test_shoe(client, over):
    refused(client, "POST", "/api/shoes", {"name": "Trainer", **over})


@pytest.mark.parametrize("query", ["limit=-1", "offset=-1", "offset=99999999999999999999"])
def test_page(client, query):
    assert client.get(f"/api/workouts?{query}").status_code == 422


def test_workouts_that_started_together_are_each_on_one_page(client):
    runs = [workout() for _ in range(30)]
    for run in runs:
        send(client, "POST", "/api/workouts", run)
    pages = []
    for offset in range(0, 30, 5):
        pages += [w["id"] for w in client.get("/api/workouts", params={"limit": 5, "offset": offset}).json()]
    assert sorted(pages) == sorted(r["id"] for r in runs)


def test_splits_whose_sum_overflows_hold_no_effort():
    """They made the best efforts fail for every run of the account."""
    assert run_efforts([{"distance": 1e308, "duration": 100}] * 2, 10_000) == {}
