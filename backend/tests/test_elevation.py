"""Climbing: per split from the route without the jitter of its altitudes, and
the watch's own figure read from its metadata (app/elevation.py)."""

import copy
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.elevation import watch_climb
from app.workout_summary import strip_samples

START = datetime(2026, 7, 5, 6, 0, tzinfo=timezone.utc)


def at(second: float) -> str:
    return (START + timedelta(seconds=second)).isoformat().replace("+00:00", "Z")


def run(altitudes: list, per_split: int = 100, every: int = 3) -> dict:
    """A run's data as the phone sends it: a route with a point every few
    seconds, splits cut at route points, and in each split the sum of every
    change in altitude, which is what the phone puts there."""
    route = [
        {"latitude": 38.7, "longitude": -9.1, "altitude": a, "timestamp": at(i * every)}
        for i, a in enumerate(altitudes)
    ]
    splits = []
    for index, first in enumerate(range(0, len(altitudes) - 1, per_split), start=1):
        last = min(first + per_split, len(altitudes) - 1)
        moves = [b - a for a, b in zip(altitudes[first:last], altitudes[first + 1 : last + 1])]
        splits.append(
            {
                "index": index,
                "distance": 1000.0,
                "duration": 300.0,
                "startDate": at(first * every),
                "endDate": at(last * every),
                "elevationGain": sum(m for m in moves if m > 0),
                "elevationLoss": -sum(m for m in moves if m < 0),
            }
        )
    return {"route": route, "splits": splits}


def climbs(splits: list) -> list:
    return [(s.get("elevationGain"), s.get("elevationLoss")) for s in splits]


JITTER = [10.0 + 0.4 * (i % 2) for i in range(301)]


def test_a_flat_run_has_no_climb_in_its_splits():
    data = run(JITTER)
    assert data["splits"][0]["elevationGain"] == pytest.approx(20)  # as sent
    assert climbs(strip_samples(data)["splits"]) == [(0.0, 0.0)] * 3


def test_the_splits_add_up_to_the_route():
    # Up 30 m through the first two splits and down 15 m in the third.
    hill = [i * 0.15 for i in range(201)] + [30 - i * 0.15 for i in range(1, 101)]
    out = strip_samples(run([a + j - 10 for a, j in zip(hill, JITTER)]))
    route = out["samplesSummary"]["route"]
    gains, losses = zip(*climbs(out["splits"]))
    assert sum(gains) == pytest.approx(route["elevationGainM"], abs=0.2)
    assert sum(losses) == pytest.approx(route["elevationLossM"], abs=0.2)
    assert gains[0] == pytest.approx(15, abs=2.5)
    assert gains[1] == pytest.approx(15, abs=2.5)
    assert losses[2] == pytest.approx(15, abs=2.5)


def test_a_slow_climb_is_not_lost_at_the_split_borders():
    # 1.5 m per split: under the threshold in every split, 9 m over the run.
    out = strip_samples(run([i * 0.015 for i in range(601)]))
    assert sum(gain for gain, _ in climbs(out["splits"])) == pytest.approx(8, abs=1.1)


def test_a_split_the_route_does_not_cover_has_no_figure():
    data = run(JITTER)
    data["route"] = [p for i, p in enumerate(data["route"]) if not 100 < i <= 200]
    out = strip_samples(data)
    assert climbs(out["splits"]) == [(0.0, 0.0), (None, None), (0.0, 0.0)]


@pytest.mark.parametrize("broken", [None, "yesterday", 12])
def test_a_route_without_readable_times_gives_no_figures(broken):
    data = run(JITTER)
    for point in data["route"]:
        point["timestamp"] = broken
    assert climbs(strip_samples(data)["splits"]) == [(None, None)] * 3


def test_splits_without_dates_and_entries_that_are_not_splits_do_not_fail():
    data = run(JITTER)
    del data["splits"][0]["startDate"]
    data["splits"][1]["endDate"] = "?"
    data["splits"].append("junk")
    out = strip_samples(data)["splits"]
    assert climbs(out[:3]) == [(None, None), (None, None), (0.0, 0.0)]
    assert out[3] == "junk"


def test_without_a_route_the_splits_stay_as_sent():
    # Nothing to work them out from, and not known to be a sum of jitter.
    splits = run(JITTER)["splits"]
    assert strip_samples({"splits": splits})["splits"][0]["elevationGain"] == 20.0


@pytest.mark.parametrize(
    ("stored", "metres"),
    [
        ("12460 cm", 124.6),
        ("124.6 m", 124.6),
        ("100 ft", 30.48),
        ("0 cm", 0.0),
        ("1.5e+06 cm", 15000.0),
        ("124.6", None),
        ("124,6 m", None),
        ("-5 m", None),
        ("nan m", None),
        ("1e999 m", None),
        ("5 degF", None),
        ("", None),
        (1246, None),
        (None, None),
    ],
)
def test_the_watchs_climb_is_read_with_its_unit(stored, metres):
    assert watch_climb({"HKElevationAscended": stored}) == (None if metres is None else pytest.approx(metres))


def test_the_watchs_climb_stands_beside_the_route():
    out = strip_samples(run(JITTER) | {"metadata": {"HKElevationAscended": "1234 cm"}})
    assert out["watchElevationGainM"] == 12.3
    assert out["samplesSummary"]["route"]["elevationGainM"] == 0.0
    assert out["metadata"] == {"HKElevationAscended": "1234 cm"}
    for metadata in ({}, {"HKElevationAscended": "?"}, None, "text"):
        assert "watchElevationGainM" not in strip_samples({"metadata": metadata})


def test_the_routes_answer_with_it_and_the_stored_workout_is_untouched(client_a):
    data = run(JITTER)
    sent = copy.deepcopy(data)
    workout_id = str(uuid.uuid4())
    body = {
        "id": workout_id,
        "activityType": "running",
        "startDate": at(0),
        "endDate": at(900),
        "duration": 900,
        "totalDistance": 3000,
        **data,
    }
    assert client_a.post("/api/workouts", json=body).status_code == 201
    assert climbs(client_a.get(f"/api/workouts/{workout_id}/splits").json()) == [(0.0, 0.0)] * 3
    short = client_a.get(f"/api/workouts/{workout_id}?include_samples=false").json()
    assert climbs(short["data"]["splits"]) == [(0.0, 0.0)] * 3
    assert client_a.get(f"/api/workouts/{workout_id}").json()["data"] == sent


def test_events_answered_in_place_of_splits_get_no_climb(client_a):
    data = run(JITTER)
    workout_id = str(uuid.uuid4())
    events = [{"type": "pause", "startDate": at(30), "endDate": at(60)}]
    body = {
        "id": workout_id,
        "activityType": "running",
        "startDate": at(0),
        "endDate": at(900),
        "duration": 900,
        "route": data["route"],
        "events": events,
    }
    assert client_a.post("/api/workouts", json=body).status_code == 201
    assert client_a.get(f"/api/workouts/{workout_id}/splits").json() == events
