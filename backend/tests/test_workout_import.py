"""Workouts from .fit and .gpx files (app/workout_files.py, app/workout_import.py)."""

import gzip
import io
import uuid
import zipfile
from datetime import datetime, timedelta, timezone

import pytest
from fit_writer import fit

from app import workout_files
from app.recording import UnreadableFile, as_upload
from app.workout_files import read_file

START = datetime(2026, 6, 1, 6, 0, tzinfo=timezone.utc)
RUN, RIDE, SWIM, TRANSITION = 1, 2, 5, 3
TIMER, GO, STOP = 0, 0, 4
METRE = 1 / 111_194  # degrees of latitude, near enough


def at(seconds: float) -> datetime:
    return START + timedelta(seconds=seconds)


def when(value: str) -> datetime:
    return datetime.fromisoformat(value)


def run_fit(start=START, seconds=1500, speed=3.0, sport=RUN, session=None, gps=True, pause=None, every=5) -> bytes:
    """A steady run at `speed` m/s, with a point each `every` seconds. `pause`
    is (from, for how long) and comes on top of the time."""
    messages = [("file_id", {"type": 4, "manufacturer": 1})]
    late = 0
    for s in range(0, seconds + 1, every):
        if pause and s == pause[0]:
            messages.append(("event", {"timestamp": start + timedelta(seconds=s), "event": TIMER, "event_type": STOP}))
            late = pause[1]
            messages.append(("event", {"timestamp": start + timedelta(seconds=s + late), "event": TIMER, "event_type": GO}))
        record = {"timestamp": start + timedelta(seconds=s + late), "heart_rate": 150, "cadence": 85, "distance": s * speed, "speed": speed, "altitude": 20}
        if gps:
            record |= {"position_lat": 38.7 + s * speed * METRE, "position_long": -9.1}
        messages.append(("record", record))
    said = {
        "timestamp": start + timedelta(seconds=seconds + late),
        "start_time": start,
        "sport": sport,
        "total_elapsed_time": seconds + late,
        "total_timer_time": seconds,
        "total_distance": seconds * speed,
        "total_calories": 320,
        "total_ascent": 12,
    }
    messages.append(("session", {**said, **(session or {})}))
    return fit(*messages)


def run_gpx(kind="<type>running</type>", segments=((0, 900),), speed=3.0, start=START, extra="", head="") -> bytes:
    body = ""
    for first, last in segments:
        body += "<trkseg>"
        for s in range(first, last + 1, 5):
            t = (start + timedelta(seconds=s)).strftime("%Y-%m-%dT%H:%M:%SZ")
            body += f'<trkpt lat="{38.7 + s * speed * METRE:.7f}" lon="-9.1"><ele>20</ele><time>{t}</time>{extra}</trkpt>'
        body += "</trkseg>"
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>{head}<gpx version="1.1" creator="Test Watch" '
        'xmlns="http://www.topografix.com/GPX/1/1" xmlns:x="http://www.garmin.com/xmlschemas/TrackPointExtension/v1">'
        f"<trk><name>Morning</name>{kind}{body}</trk></gpx>"
    ).encode()


HEART = "<extensions><x:TrackPointExtension><x:hr>151</x:hr><x:cad>84</x:cad></x:TrackPointExtension></extensions>"


def uploaded(content: bytes, activity="running") -> dict:
    [recording] = read_file(content)
    return as_upload(recording, recording.activity or activity, uuid.uuid4())


# --- reading a file -------------------------------------------------------


def test_a_fit_run_becomes_what_the_phone_sends():
    sent = uploaded(run_fit(session={"workout_rpe": 70}))
    assert sent["activityType"] == "running"
    assert (sent["startDate"], sent["endDate"]) == (START, at(1500))
    assert (sent["duration"], sent["totalDistance"], sent["totalEnergyBurned"]) == (1500, 4500, 320)
    assert sent["effortScore"] == 7
    data = sent["data"]
    assert data["sourceName"] == "garmin"
    assert data["metadata"] == {"HKElevationAscended": "12 m"}
    assert data["route"][0]["timestamp"] == "2026-06-01T06:00:00Z"
    assert data["route"][0]["latitude"] == pytest.approx(38.7, abs=1e-6)
    assert data["route"][0]["altitude"] == pytest.approx(20)
    assert data["heartRate"][0] == {"timestamp": "2026-06-01T06:00:00Z", "value": 150}
    # A FIT file counts one leg on foot, the phone counts steps.
    assert data["cadence"][0]["value"] == 170


@pytest.mark.parametrize("rpe, effort", [(10, 1), (100, 10), (0, None), (5, None), (110, None)])
def test_an_effort_in_a_fit_file_is_on_the_scale_or_none(rpe, effort):
    """1 to 10 as for a workout from the phone, which a FIT file writes in
    tens."""
    assert uploaded(run_fit(session={"workout_rpe": rpe}))["effortScore"] == effort


def test_splits_end_at_the_first_point_past_the_kilometre():
    splits = uploaded(run_fit())["data"]["splits"]
    assert [round(s["distance"]) for s in splits] == [1005, 1005, 1005, 1005, 480]
    assert [s["index"] for s in splits] == [1, 2, 3, 4, 5]
    assert splits[0]["duration"] == 335
    assert splits[0]["pace"] == pytest.approx(1000 / 3)
    assert splits[0]["averageHeartRate"] == 150
    assert splits[0]["averageCadence"] == 170
    assert splits[1]["startDate"] == splits[0]["endDate"]
    assert len(uploaded(run_fit())["data"]["mileSplits"]) == 3


def test_a_pause_is_not_in_the_duration():
    sent = uploaded(run_fit(pause=(600, 120)))
    assert sent["duration"] == 1500
    assert sent["endDate"] == at(1620)
    second = sent["data"]["splits"][1]
    assert second["duration"] == 335
    assert when(second["endDate"]) - when(second["startDate"]) == timedelta(seconds=455)
    assert [e["type"] for e in sent["data"]["events"]] == ["pause", "resume"]


def test_a_run_without_gps_has_splits_and_no_route():
    data = uploaded(run_fit(gps=False, session={"sub_sport": 1}))["data"]
    assert "route" not in data
    assert len(data["splits"]) == 5


def test_a_long_run_is_thinned_like_the_phones():
    data = uploaded(run_fit(seconds=6000, every=1))["data"]
    assert (len(data["route"]), len(data["heartRate"])) == (2000, 1800)
    assert sum(s["distance"] for s in data["splits"]) == pytest.approx(18_000)


def test_a_triathlon_is_a_workout_per_sport():
    legs = [(SWIM, 0, 600), (TRANSITION, 600, 700), (RIDE, 700, 1700), (RUN, 1700, 2300)]
    records = [("record", {"timestamp": at(s), "distance": s * 3.0, "heart_rate": 140}) for s in range(0, 2301, 10)]
    sessions = [
        ("session", {"timestamp": at(b), "start_time": at(a), "sport": sport, "total_elapsed_time": b - a, "total_distance": (b - a) * 3})
        for sport, a, b in legs
    ]
    found = read_file(fit(("file_id", {"type": 4, "manufacturer": 1}), *records, *sessions))
    assert [r.activity for r in found] == ["swimming", "cycling", "running"]
    assert [(r.start, r.end) for r in found] == [(at(0), at(600)), (at(700), at(1700)), (at(1700), at(2300))]
    assert len({r.key for r in found}) == 3
    assert all(r.start <= p.at <= r.end for r in found for p in r.points)


def test_a_recording_without_its_summary_is_still_read():
    records = [("record", {"timestamp": at(s), "distance": s * 3.0}) for s in range(0, 601, 5)]
    [found] = read_file(fit(("file_id", {"type": 4, "manufacturer": 1}), *records))
    assert (found.start, found.end, found.distance, found.activity) == (at(0), at(600), 1800, None)


def test_a_gpx_run():
    sent = uploaded(run_gpx(extra=HEART))
    assert sent["activityType"] == "running"
    assert sent["duration"] == 900
    assert sent["totalDistance"] == pytest.approx(2700, rel=0.005)
    data = sent["data"]
    assert data["sourceName"] == "Test Watch"
    assert data["heartRate"][0]["value"] == 151
    assert data["cadence"][0]["value"] == 168
    assert len(data["splits"]) == 3


def test_a_gap_between_segments_is_a_pause():
    sent = uploaded(run_gpx(segments=((0, 300), (600, 900))))
    assert sent["duration"] == 600
    # Nobody knows what happened in the gap, so it is no distance either.
    assert sent["totalDistance"] == pytest.approx(1800, rel=0.005)


def test_steps_that_are_steps_already_are_not_doubled():
    data = uploaded(run_gpx(extra=HEART.replace(">84<", ">168<")))["data"]
    assert data["cadence"][0]["value"] == 168


@pytest.mark.parametrize("kind", ["", "<type>something new</type>"])
def test_a_gpx_that_does_not_say_what_it_is(kind):
    assert read_file(run_gpx(kind))[0].activity is None


def zipped(**files: bytes) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name.replace("_", "."), content)
    return out.getvalue()


def test_packed_files_are_the_same_workout():
    plain = read_file(run_fit())[0].key
    assert read_file(gzip.compress(run_fit()))[0].key == plain
    assert read_file(zipped(a_fit=run_fit()))[0].key == plain
    assert len(read_file(zipped(a_fit=run_fit(), b_gpx=run_gpx(), notes_txt=b"hello"))) == 2


BOMB = b'<!DOCTYPE gpx [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'.decode()


@pytest.mark.parametrize(
    ("content", "why"),
    [
        (b"", "not a FIT or GPX"),
        (b"hello", "not a FIT or GPX"),
        (b"<?xml version='1.0'?><TrainingCenterDatabase/>", "TCX"),
        (run_fit()[:900], "damaged"),
        (run_gpx()[:900], "damaged"),
        (gzip.compress(run_fit())[:300], "damaged"),
        (b"PK\x03\x04nonsense", "damaged"),
        (zipped(notes_txt=b"hello"), "no FIT or GPX"),
        (run_gpx(head=BOMB), "not a GPX file"),
        (run_gpx().replace(b"time>", b"when>"), "without times"),
        (b"<gpx></gpx>", "no recorded workout"),
        (fit(("file_id", {"type": 5, "manufacturer": 1})), "not a recorded workout"),
        (fit(("file_id", {"type": 4, "manufacturer": 1})), "no recorded workout"),
        (run_gpx(start=datetime(1999, 1, 1, tzinfo=timezone.utc)), "clock"),
        (run_fit(start=datetime(2090, 1, 1, tzinfo=timezone.utc)), "future"),
    ],
)
def test_what_cannot_be_read_says_why(content, why):
    with pytest.raises(UnreadableFile, match=why):
        read_file(content)


def test_a_small_file_that_unpacks_to_a_huge_one_is_refused(monkeypatch):
    monkeypatch.setattr(workout_files, "MAX_UNPACKED", 100_000)
    for packed in (gzip.compress(bytes(1_000_000)), zipped(a_gpx=bytes(1_000_000))):
        with pytest.raises(UnreadableFile, match="too big"):
            read_file(packed)


def test_figures_that_are_none_are_left_out():
    odd = run_gpx(extra="<extensions><hr>NaN</hr><power>-4</power></extensions>").replace(b"<ele>20<", b"<ele>inf<")
    data = uploaded(odd)["data"]
    assert "heartRate" not in data and "power" not in data
    assert "altitude" not in data["route"][0]


# --- storing it -----------------------------------------------------------


def send(client, content: bytes, activity: str | None = None):
    params = {"activity_type": activity} if activity else {}
    return client.post(
        "/api/workouts/import", content=content, params=params, headers={"Content-Type": "application/octet-stream"}
    )


def imported(client, content: bytes, activity: str | None = None) -> dict:
    r = send(client, content, activity)
    assert r.status_code == 200, r.text
    [workout] = r.json()["workouts"]
    return workout


def workouts(client) -> list[dict]:
    return client.get("/api/workouts").json()


def from_phone(client, start=START, seconds=1500, data=None, workout_id=None, **more) -> str:
    body = {
        "id": workout_id or str(uuid.uuid4()),
        "activityType": "running",
        "startDate": start.isoformat(),
        "endDate": (start + timedelta(seconds=seconds)).isoformat(),
        "duration": seconds,
        "totalDistance": 4510,
        "source": "com.apple.health.X",
        **(data or {}),
        **more,
    }
    r = client.post("/api/workouts", json=body)
    assert r.status_code == 201, r.text
    return body["id"]


PHONES = {"splits": [{"index": 1, "distance": 1001.0, "duration": 330.0}]}


def test_an_imported_run_is_an_ordinary_workout(client_a):
    done = imported(client_a, run_fit())
    assert done["outcome"] == "added"
    assert (done["activity_type"], done["duration"], done["total_distance"]) == ("running", 1500, 4500)
    [listed] = workouts(client_a)
    assert listed["id"] == done["workout_id"]
    assert listed["source"] == "loopback.import.fit"
    assert len(client_a.get(f"/api/workouts/{listed['id']}/splits").json()) == 5
    best = client_a.get("/api/workouts/best-efforts").json()
    assert best["runs_with_splits"] == 1


def test_the_same_file_twice_is_one_workout(client_a, client_b):
    first = imported(client_a, run_fit())
    again = imported(client_a, gzip.compress(run_fit()))
    assert (again["outcome"], again["workout_id"]) == ("already_there", first["workout_id"])
    assert len(workouts(client_a)) == 1
    assert imported(client_b, run_fit())["outcome"] == "added"


def test_the_same_run_in_another_format_is_already_there(client_a):
    first = imported(client_a, run_fit())
    other = imported(client_a, run_gpx(segments=((0, 1490),)))
    assert (other["outcome"], other["workout_id"]) == ("already_there", first["workout_id"])


def test_a_short_workout_inside_a_long_one_is_its_own(client_a):
    from_phone(client_a, start=START - timedelta(minutes=30), seconds=5400, data=PHONES)
    assert imported(client_a, run_fit())["outcome"] == "added"


def test_a_file_that_does_not_say_what_it_is_waits_for_an_answer(client_a):
    asked = imported(client_a, run_gpx(""))
    assert (asked["outcome"], asked["workout_id"]) == ("needs_activity", None)
    assert workouts(client_a) == []
    assert send(client_a, run_gpx(""), "juggling").status_code == 422
    assert imported(client_a, run_gpx(""), "hiking")["activity_type"] == "hiking"
    # What the file says itself goes before the answer.
    assert imported(client_a, run_fit(start=at(90_000)), "hiking")["activity_type"] == "running"


def test_a_file_that_cannot_be_read_is_a_422_that_says_why(client_a):
    r = send(client_a, b"hello")
    assert (r.status_code, r.json()["detail"]) == (422, "This is not a FIT or GPX file.")


def test_a_run_the_phone_sent_stays_as_it_is(client_a):
    there = from_phone(client_a, data=PHONES)
    done = imported(client_a, run_fit())
    assert (done["outcome"], done["workout_id"]) == ("already_there", there)
    stored = client_a.get(f"/api/workouts/{there}").json()
    assert stored["data"] == PHONES
    assert stored["total_distance"] == 4510


def test_a_run_the_phone_sent_without_a_route_gets_the_files(client_a):
    there = from_phone(client_a, heartRate=[{"timestamp": START.isoformat(), "value": 140}])
    done = imported(client_a, run_fit())
    assert (done["outcome"], done["workout_id"]) == ("filled_in", there)
    data = client_a.get(f"/api/workouts/{there}").json()["data"]
    assert len(data["splits"]) == 5
    assert data["heartRate"][0]["value"] == 140  # its own stays
    assert imported(client_a, run_fit())["outcome"] == "already_there"
    # The phone sends every workout again, and has no route to send.
    from_phone(client_a, workout_id=there, heartRate=[{"timestamp": START.isoformat(), "value": 141}])
    data = client_a.get(f"/api/workouts/{there}").json()["data"]
    assert len(data["splits"]) == 5
    assert data["heartRate"][0]["value"] == 141


def test_the_phones_version_takes_the_place_of_the_imported_one(client_a):
    old = imported(client_a, run_fit(session={"workout_rpe": 60}))["workout_id"]
    shoe = client_a.post("/api/shoes", json={"name": "Pair"}).json()["id"]
    assert client_a.put(f"/api/workouts/{old}/shoe", json={"shoeId": shoe}).status_code == 200
    assert client_a.put(f"/api/workouts/{old}/analysis", json={"summary": "Steady."}).status_code == 200
    fuel = client_a.put(f"/api/workouts/{old}/fuel", json={"entries": [{"name": "Gel", "kind": "gel", "carbsG": 25}]})
    assert fuel.status_code == 200, fuel.text
    session = client_a.post(
        "/api/queue",
        json={"activity_type": "running", "title": "Easy", "workout_data": {"displayName": "Easy"}, "scheduled_date": START.isoformat()},
    ).json()["id"]
    assert client_a.put(f"/api/workouts/{old}/plan-link", json={"planWorkoutId": session}).status_code == 200

    new = from_phone(client_a, start=START + timedelta(seconds=4), data=PHONES)
    [left] = workouts(client_a)
    assert left["id"] == new
    assert (left["shoe_id"], left["plan_workout_id"], left["has_analysis"]) == (shoe, session, True)
    assert left["effort_score"] == 6
    assert left["total_distance"] == 4510
    assert len(client_a.get(f"/api/workouts/{new}/fuel").json()["entries"]) == 1
    assert client_a.get(f"/api/workouts/{new}").json()["data"] == PHONES
    assert [(s["id"], s["status"]) for s in client_a.get("/api/queue").json()] == [(session, "completed")]


def test_the_phones_version_keeps_the_files_route_when_it_has_none(client_a):
    imported(client_a, run_fit())
    new = from_phone(client_a)
    from_phone(client_a, workout_id=new)
    [left] = workouts(client_a)
    assert left["id"] == new
    assert len(client_a.get(f"/api/workouts/{new}/splits").json()) == 5


def test_an_upload_from_the_phone_leaves_other_peoples_and_other_days_alone(client_a, client_b):
    imported(client_b, run_fit())
    imported(client_a, run_fit(start=START - timedelta(days=1)))
    from_phone(client_a)
    assert (len(workouts(client_a)), len(workouts(client_b))) == (2, 1)
