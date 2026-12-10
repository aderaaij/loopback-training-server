"""PUT and DELETE /api/workouts/{id}/analysis: the coach saves what it
concluded about a run, the athlete reads it on the run and can remove it, and
a later conversation reads it back through the workout's context."""

import uuid
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.models.workout import Workout, WorkoutAnalysis
from app.read_only import REFUSED

SCHEDULED = "2026-07-20T08:00:00+00:00"
STARTED = "2026-07-20T08:05:00+00:00"
ENDED = "2026-07-20T08:40:00+00:00"

SUMMARY = (
    "You held the three tempo blocks within a few seconds of each other, and your heart rate "
    "settled lower in the last one than in the first.\n\n"
    "- **Pacing:** 5:02, 5:00 and 4:58 per km\n"
    "- *Recovery:* the two-minute jogs brought you back under 140\n\n"
    "Next time, start the first block ten seconds slower."
)
HEADLINE = "Even tempo, strong finish"


def workout_payload(workout_id, plan_workout_id=None):
    payload = {
        "id": workout_id,
        "activityType": "running",
        "startDate": STARTED,
        "endDate": ENDED,
        "duration": 2100,
        "totalDistance": 7010.2,
    }
    if plan_workout_id:
        payload["planWorkoutId"] = plan_workout_id
    return payload


def make_workout(client, plan_workout_id=None):
    workout_id = str(uuid.uuid4())
    r = client.post("/api/workouts", json=workout_payload(workout_id, plan_workout_id))
    assert r.status_code == 201, r.text
    return workout_id


def make_session(client, title="Tempo 3 x 8 min"):
    r = client.post(
        "/api/queue",
        json={
            "activityType": "running",
            "title": title,
            "scheduledDate": SCHEDULED,
            "workoutData": {"displayName": title, "scheduledDate": SCHEDULED},
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def put(client, workout_id, summary=SUMMARY, **more):
    return client.put(f"/api/workouts/{workout_id}/analysis", json={"summary": summary, **more})


def remove(client, workout_id):
    return client.delete(f"/api/workouts/{workout_id}/analysis")


def stored(client, workout_id):
    r = client.get(f"/api/workouts/{workout_id}/context")
    assert r.status_code == 200, r.text
    return r.json()["analysis"]


def flags(client, workout_id) -> set[bool]:
    """`has_analysis` for one workout, everywhere a workout row is read."""
    in_list = next(w for w in client.get("/api/workouts").json() if w["id"] == workout_id)
    whole = client.get(f"/api/workouts/{workout_id}").json()
    trimmed = client.get(f"/api/workouts/{workout_id}", params={"include_samples": "false"}).json()
    return {in_list["has_analysis"], whole["has_analysis"], trimmed["has_analysis"]}


def _bearer(token: str) -> TestClient:
    c = TestClient(app)
    c.headers["Authorization"] = f"Bearer {token}"
    return c


def coach_of(client) -> TestClient:
    r = client.post("/api/auth/tokens", json={"name": "Coach · Claude", "scope": "coach"})
    assert r.status_code == 201, r.text
    return _bearer(r.json()["token"])


def rows(session_factory) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(WorkoutAnalysis))


# ── saving and reading ──


def test_a_run_has_no_analysis_until_one_is_saved(client_a):
    wid = make_workout(client_a)
    assert stored(client_a, wid) is None
    assert flags(client_a, wid) == {False}


def test_an_analysis_is_saved_and_read_with_the_run(client_a):
    wid = make_workout(client_a)
    other = make_workout(client_a)

    r = put(client_a, wid, headline=HEADLINE)
    assert r.status_code == 200, r.text
    saved = r.json()
    assert set(saved) == {"headline", "summary", "created_at", "updated_at"}
    assert saved["headline"] == HEADLINE
    # Stored as given: the server does not render or rewrite the Markdown.
    assert saved["summary"] == SUMMARY
    assert saved["created_at"] == saved["updated_at"]
    written = datetime.fromisoformat(saved["created_at"])
    assert written.utcoffset().total_seconds() == 0
    assert abs((datetime.now(timezone.utc) - written).total_seconds()) < 60

    # The context is where the app and the coach read it.
    assert stored(client_a, wid) == saved
    # The rows only say that there is one.
    assert flags(client_a, wid) == {True}
    assert flags(client_a, other) == {False}
    assert stored(client_a, other) is None
    for row in client_a.get("/api/workouts").json():
        assert "analysis" not in row and "summary" not in row


def test_it_belongs_to_the_run_not_to_a_session(client_a):
    """An unplanned run has nothing else in its context, and still has this."""
    wid = make_workout(client_a)
    put(client_a, wid)
    context = client_a.get(f"/api/workouts/{wid}/context").json()
    assert context["queue_item"] is None and context["plan"] is None and context["plan_deviation"] is None
    assert context["analysis"]["summary"] == SUMMARY

    # And linking the run to a session by hand answers with it too.
    session_id = make_session(client_a)
    linked = client_a.put(f"/api/workouts/{wid}/plan-link", json={"planWorkoutId": session_id})
    assert linked.status_code == 200, linked.text
    assert linked.json()["analysis"]["summary"] == SUMMARY


def test_the_text_is_trimmed_and_the_headline_is_optional(client_a):
    wid = make_workout(client_a)

    saved = put(client_a, wid, summary="\n  Steady all the way.  \n", headline="   ").json()
    assert saved["summary"] == "Steady all the way."
    assert saved["headline"] is None

    assert put(client_a, wid, summary="Steady.", headline="  Steady  ").json()["headline"] == "Steady"
    assert put(client_a, wid, summary="Steady.", headline=None).json()["headline"] is None
    assert put(client_a, wid, summary="Steady.").json()["headline"] is None


def test_a_new_analysis_replaces_the_old_one(client_a, session_factory):
    wid = make_workout(client_a)
    first = put(client_a, wid, headline=HEADLINE).json()

    r = put(client_a, wid, summary="On a second look the last block was the best of the three.")
    assert r.status_code == 200, r.text
    second = r.json()
    assert second["summary"] == "On a second look the last block was the best of the three."
    # A headline is part of what is replaced: none sent, none kept.
    assert second["headline"] is None
    assert second["created_at"] == first["created_at"]
    assert datetime.fromisoformat(second["updated_at"]) > datetime.fromisoformat(first["updated_at"])

    assert stored(client_a, wid) == second
    assert rows(session_factory) == 1


def test_the_same_text_again_is_not_a_change(client_a):
    """An assistant, or a retry, can send one save twice."""
    wid = make_workout(client_a)
    first = put(client_a, wid, headline=HEADLINE).json()
    assert put(client_a, wid, headline=HEADLINE).json() == first
    assert put(client_a, wid, summary=f"  {SUMMARY}\n", headline=f" {HEADLINE} ").json() == first

    # Only the headline changing is a change.
    changed = put(client_a, wid, headline="Even tempo").json()
    assert changed["updated_at"] != first["updated_at"]
    assert changed["created_at"] == first["created_at"]


def test_what_is_refused(client_a):
    wid = make_workout(client_a)
    url = f"/api/workouts/{wid}/analysis"

    assert client_a.put(url, json={}).status_code == 422
    assert client_a.put(url, json={"headline": HEADLINE}).status_code == 422
    assert put(client_a, wid, summary="").status_code == 422
    assert put(client_a, wid, summary="  \n\t ").status_code == 422
    assert put(client_a, wid, summary=None).status_code == 422
    assert put(client_a, wid, summary="x" * 6001).status_code == 422
    assert put(client_a, wid, headline="x" * 141).status_code == 422
    assert stored(client_a, wid) is None
    assert flags(client_a, wid) == {False}


def test_the_limits_count_what_is_left_after_trimming(client_a):
    wid = make_workout(client_a)
    r = put(client_a, wid, summary="  " + "x" * 6000 + "\n\n", headline=" " + "h" * 140 + " ")
    assert r.status_code == 200, r.text
    assert len(r.json()["summary"]) == 6000
    assert len(r.json()["headline"]) == 140


def test_text_the_database_cannot_hold_is_dropped_not_a_500(client_a):
    wid = make_workout(client_a)
    r = put(client_a, wid, summary="Steady\x00 all the way.", headline="Stea\x00dy")
    assert r.status_code == 200, r.text
    assert r.json()["summary"] == "Steady all the way."
    assert r.json()["headline"] == "Steady"


def test_removing(client_a, session_factory):
    wid = make_workout(client_a)
    put(client_a, wid, headline=HEADLINE)

    assert remove(client_a, wid).status_code == 204
    assert stored(client_a, wid) is None
    assert flags(client_a, wid) == {False}
    assert rows(session_factory) == 0
    # Nothing left to remove is fine too.
    assert remove(client_a, wid).status_code == 204

    # One saved after that is a new one, not the old one back.
    again = put(client_a, wid).json()
    assert again["created_at"] == again["updated_at"]


def test_a_run_that_does_not_exist_is_not_found(client_a):
    missing = uuid.uuid4()
    assert put(client_a, missing).status_code == 404
    assert remove(client_a, missing).status_code == 404


# ── whose it is, and who may write ──


def test_another_users_run_is_not_found(client_a, client_b, session_factory):
    wid = make_workout(client_a)
    saved = put(client_a, wid, headline=HEADLINE).json()

    assert put(client_b, wid, summary="Not mine to write.").status_code == 404
    assert remove(client_b, wid).status_code == 404
    assert client_b.get(f"/api/workouts/{wid}/context").status_code == 404
    assert stored(client_a, wid) == saved

    # Nor does one athlete's analysis mark the other's runs.
    theirs = make_workout(client_b)
    assert flags(client_b, theirs) == {False}
    assert rows(session_factory) == 1


def test_the_coach_saves_and_replaces_but_does_not_remove(client_a):
    wid = make_workout(client_a)
    coach = coach_of(client_a)

    r = put(coach, wid, headline=HEADLINE)
    assert r.status_code == 200, r.text
    # A later conversation finds it where it reads a run from.
    assert coach.get(f"/api/workouts/{wid}/context").json()["analysis"] == r.json()
    assert coach.get("/api/workouts").json()[0]["has_analysis"] is True
    assert coach.get(f"/api/workouts/{wid}", params={"include_samples": "false"}).json()["has_analysis"] is True

    assert put(coach, wid, summary="Replaced by the coach.").status_code == 200

    refused = remove(coach, wid)
    assert refused.status_code == 403
    assert "coach only" in refused.json()["detail"]
    assert stored(client_a, wid)["summary"] == "Replaced by the coach."

    # The athlete can.
    assert remove(client_a, wid).status_code == 204
    assert coach.get(f"/api/workouts/{wid}/context").json()["analysis"] is None


def test_what_the_athlete_shares_does_not_hold_it_back(client_a):
    """It is the coach's own text about a workout, and workouts are always
    shared, so no consent domain applies to it."""
    wid = make_workout(client_a)
    assert client_a.put("/api/me/data-consent", json={"domains": []}).status_code == 200
    coach = coach_of(client_a)

    assert put(coach, wid).status_code == 200
    assert coach.get(f"/api/workouts/{wid}/context").json()["analysis"]["summary"] == SUMMARY
    assert coach.get("/api/workouts").json()[0]["has_analysis"] is True


def test_a_read_only_account_reads_it_and_changes_nothing(client_a, client_admin, user_a):
    wid = make_workout(client_a)
    coach = coach_of(client_a)
    saved = put(client_a, wid, headline=HEADLINE).json()
    locked = client_admin.patch(f"/api/admin/users/{user_a[0]}", json={"readOnly": True})
    assert locked.status_code == 200, locked.text

    for client in (client_a, coach):
        r = put(client, wid, summary="Changed by a visitor.")
        assert r.status_code == 403 and r.json()["detail"] == REFUSED
    r = remove(client_a, wid)
    assert r.status_code == 403 and r.json()["detail"] == REFUSED

    assert stored(client_a, wid) == saved
    assert flags(client_a, wid) == {True}


# ── what leaves it alone, and what takes it along ──


def test_uploading_the_run_again_keeps_it(client_a):
    """The phone sends a run two or three times; the upload writes the run's
    row and nothing else."""
    session_id = make_session(client_a)
    wid = make_workout(client_a, plan_workout_id=session_id)
    saved = put(client_a, wid, headline=HEADLINE).json()

    again = client_a.post("/api/workouts", json=workout_payload(wid, session_id))
    assert again.status_code == 201, again.text
    assert again.json()["has_analysis"] is True
    assert stored(client_a, wid) == saved

    # Also when the upload changes the run itself, or the session it counts
    # for (which does drop a plan deviation).
    other_session = make_session(client_a, title="Easy 8K")
    moved = {**workout_payload(wid, other_session), "duration": 2400, "totalDistance": 8000}
    assert client_a.post("/api/workouts", json=moved).status_code == 201
    assert client_a.post("/api/workouts", json=workout_payload(wid)).status_code == 201
    assert stored(client_a, wid) == saved
    assert flags(client_a, wid) == {True}


def test_a_first_upload_says_there_is_none(client_a):
    r = client_a.post("/api/workouts", json=workout_payload(str(uuid.uuid4())))
    assert r.status_code == 201, r.text
    assert r.json()["has_analysis"] is False


def test_saving_it_leaves_the_run_itself_untouched(client_a):
    wid = make_workout(client_a)
    before = client_a.get(f"/api/workouts/{wid}").json()
    put(client_a, wid, headline=HEADLINE)
    after = client_a.get(f"/api/workouts/{wid}").json()
    assert {**after, "has_analysis": False} == before


def test_it_goes_with_the_run(client_a, session_factory):
    wid = make_workout(client_a)
    kept = make_workout(client_a)
    put(client_a, wid)
    put(client_a, kept, summary="Kept.")
    assert rows(session_factory) == 2

    assert client_a.delete(f"/api/workouts/{wid}").status_code == 204
    with session_factory() as db:
        assert [row.workout_id for row in db.scalars(select(WorkoutAnalysis))] == [uuid.UUID(kept)]

    # The same run uploaded again starts without one.
    assert client_a.post("/api/workouts", json=workout_payload(wid)).status_code == 201
    assert stored(client_a, wid) is None
    assert flags(client_a, wid) == {False}


def test_it_goes_with_the_account_and_nobody_elses_does(client_a, client_b, client_admin, user_a, session_factory):
    mine = make_workout(client_a)
    theirs = make_workout(client_b)
    put(client_a, mine)
    put(client_b, theirs, summary="Bob's long run.")

    assert client_admin.patch(f"/api/admin/users/{user_a[0]}", json={"isActive": False}).status_code == 200
    assert client_admin.delete(f"/api/admin/users/{user_a[0]}").status_code == 204

    with session_factory() as db:
        assert db.get(Workout, uuid.UUID(mine)) is None
        assert [row.workout_id for row in db.scalars(select(WorkoutAnalysis))] == [uuid.UUID(theirs)]
    assert stored(client_b, theirs)["summary"] == "Bob's long run."
