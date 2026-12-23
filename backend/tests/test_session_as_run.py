"""app/session_as_run.py: a workout keeps the session it counts for as it stood
when it was run, and only when that is certain."""

import threading
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app import session_as_run
from app.models.workout import Workout
from test_simultaneous_requests import _own_client
from test_step_results import FASTER, HOUR, acknowledged_edit, intervals, patched, queue, session, steps_of, upload


def _long_ago() -> datetime:
    return datetime.now(timezone.utc) - 3 * HOUR


@pytest.fixture
def kept(session_factory):
    def _kept(run: str) -> dict | None:
        with session_factory() as db:
            return db.get(Workout, uuid.UUID(run)).session_as_run

    return _kept


def test_a_session_deleted_after_the_run_is_still_there_for_it(client_a, kept):
    session_id = queue(client_a, session())
    run = upload(client_a, session_id, intervals(), _long_ago())
    before = steps_of(client_a, run)
    assert client_a.delete(f"/api/queue/{session_id}").status_code == 204
    assert steps_of(client_a, run) == before
    context = client_a.get(f"/api/workouts/{run}/context").json()
    assert context["queue_item"] is None
    assert context["session_as_run"]["title"] == "6 x 800 m"
    assert context["session_as_run"]["composition"] == kept(run)["composition"]


def test_the_context_has_it_only_when_the_session_differs(client_a):
    session_id = queue(client_a, session())
    run = upload(client_a, session_id, intervals(), _long_ago())
    path = f"/api/workouts/{run}/context"
    assert client_a.get(path).json()["session_as_run"] is None
    patched(client_a, session_id, FASTER)
    context = client_a.get(path).json()
    assert context["session_as_run"]["composition"]["blocks"] == session()["blocks"]
    assert context["queue_item"]["workout_data"]["blocks"] == FASTER["blocks"]


def test_a_later_upload_changes_neither_the_copy_nor_the_stamp(client_a, kept, session_factory):
    session_id = queue(client_a, session())
    started = _long_ago()
    run = upload(client_a, session_id, intervals(), started)
    copy = kept(run)
    patched(client_a, session_id, FASTER)
    r = client_a.get(f"/api/workouts/{run}").json()
    again = client_a.post(
        "/api/workouts",
        json={
            "id": run, "activityType": r["activity_type"], "startDate": r["start_date"], "endDate": r["end_date"],
            "planWorkoutId": session_id, "data": r["data"],
        },
    )
    assert again.status_code == 201, again.text
    assert kept(run) == copy


def test_an_edit_the_phone_may_have_applied_already_holds_it_back(client_a, kept):
    """Queued before the run and not acknowledged: nobody can say which one the
    watch had, and the copy would settle it wrongly for good."""
    session_id = queue(client_a, session())
    r = client_a.post(
        "/api/workouts/actions", json={"workoutId": session_id, "action": "edit", "composition": FASTER}
    )
    assert r.status_code == 201, r.text
    later = datetime.now(timezone.utc) + HOUR
    run = upload(client_a, session_id, intervals(), later)
    assert kept(run) is None
    # Once the phone says it applied the edit, a run well after that was of it.
    assert client_a.delete(f"/api/workouts/actions/{r.json()['id']}").status_code == 200
    assert kept(run)["composition"]["blocks"] == FASTER["blocks"]


def test_a_run_during_a_change_has_no_copy(client_a, kept):
    session_id = queue(client_a, session())
    assert client_a.patch(f"/api/workouts/queue/{session_id}").status_code == 204
    patched(client_a, session_id, FASTER)
    run = upload(client_a, session_id, intervals(), datetime.now(timezone.utc) + HOUR)
    assert kept(run) is None


def test_the_copy_goes_with_the_link(client_a, kept):
    one, other = queue(client_a, session()), queue(client_a, session(reps=4), title="4 x 800 m")
    run = upload(client_a, one, intervals(), _long_ago())
    link = f"/api/workouts/{run}/plan-link"
    assert client_a.put(link, json={"planWorkoutId": other}).status_code == 200
    assert kept(run)["title"] == "4 x 800 m"
    assert client_a.put(link, json={"planWorkoutId": None}).status_code == 200
    assert kept(run) is None
    assert steps_of(client_a, run)["reason"] == "no_session"

    # And a workout another one takes the place of loses its copy.
    client_a.put(link, json={"planWorkoutId": one})
    second = upload(client_a, None, intervals(), _long_ago() + timedelta(minutes=1))
    assert client_a.put(f"/api/workouts/{second}/plan-link", json={"planWorkoutId": one}).status_code == 200
    assert kept(run) is None and kept(second) is not None


def test_keeping_it_does_not_touch_updated_at(client_a, session_factory):
    session_id = queue(client_a, session())
    run = upload(client_a, session_id, intervals(), _long_ago())
    with session_factory() as db:
        workout = db.get(Workout, uuid.UUID(run))
        stamp = workout.updated_at
        db.query(Workout).filter(Workout.id == workout.id).update(
            {"session_as_run": None, "updated_at": stamp}, synchronize_session=False
        )
        db.commit()
    # A workout from before there were copies gets its own as the session goes.
    acknowledged_edit(client_a, session_id, FASTER)
    with session_factory() as db:
        workout = db.get(Workout, uuid.UUID(run))
        assert workout.session_as_run["composition"]["blocks"] == session()["blocks"]
        assert workout.updated_at == stamp


def test_another_athletes_session_is_not_copied(client_a, client_b, kept):
    theirs = queue(client_b, session())
    assert kept(upload(client_a, theirs, intervals(), _long_ago())) is None


def _without_copy(session_factory, *runs):
    """As a workout from before there were copies."""
    with session_factory() as db:
        for run in runs:
            db.query(Workout).filter(Workout.id == uuid.UUID(run)).update(
                {"session_as_run": None}, synchronize_session=False
            )
        db.commit()


def _edit_queued(client, session_id) -> str:
    r = client.post("/api/workouts/actions", json={"workoutId": session_id, "action": "edit", "composition": FASTER})
    assert r.status_code == 201, r.text
    return f"/api/workouts/actions/{r.json()['id']}"


def test_the_copy_has_the_title_the_session_had(client_a, kept, session_factory):
    session_id = queue(client_a, session())
    run = upload(client_a, session_id, intervals(), _long_ago())
    _without_copy(session_factory, run)
    r = client_a.patch(f"/api/queue/{session_id}", json={"title": "New", "workoutData": FASTER})
    assert (r.status_code, r.json()["title"]) == (200, "New")
    assert kept(run)["title"] == "6 x 800 m"
    assert kept(run)["composition"]["blocks"] == session()["blocks"]


def test_a_second_run_after_an_edit_that_was_not_stored(client_a, kept):
    """The first run came before the edit, so the session keeps its steps. The
    watch has the edited ones by the time of the second."""
    session_id = queue(client_a, session())
    first = upload(client_a, session_id, intervals(), _long_ago())
    assert client_a.delete(_edit_queued(client_a, session_id)).status_code == 200
    second = upload(client_a, session_id, intervals(), datetime.now(timezone.utc) + HOUR)
    assert kept(second) is None
    assert steps_of(client_a, second)["reason"] == "session_changed"
    assert kept(first)["composition"]["blocks"] == session()["blocks"]
    assert steps_of(client_a, first)["matched"] is True


def _again(client, run, session_id):
    r = client.get(f"/api/workouts/{run}").json()
    body = {
        "id": run, "activityType": r["activity_type"], "startDate": r["start_date"], "endDate": r["end_date"],
        "planWorkoutId": session_id, "data": r["data"],
    }
    return client.post("/api/workouts", json=body).status_code


@pytest.mark.parametrize("named", ["by its inner id", "not at all"])
def test_a_later_upload_after_the_session_was_deleted(client_a, kept, named):
    inner = str(uuid.uuid4())
    session_id = queue(client_a, {**session(), "id": inner})
    run = upload(client_a, inner, intervals(), _long_ago())
    assert client_a.delete(f"/api/queue/{session_id}").status_code == 204
    assert _again(client_a, run, inner if named == "by its inner id" else None) == 201
    assert kept(run)["title"] == "6 x 800 m"
    assert steps_of(client_a, run)["matched"] is True
    # Another session is still another session.
    assert _again(client_a, run, queue(client_a, session(reps=4), title="4 x 800 m")) == 201
    assert kept(run)["title"] == "4 x 800 m"


# ── at the same moment ──


@pytest.fixture
def meanwhile(client_a, monkeypatch):
    """Send a request while the first `keep` is under way. It has to wait for
    the first request, or it would have been answered by then."""

    def _meanwhile(send):
        real, answers, threads = session_as_run.keep, [], []

        def keep(db, item):
            if not threads:
                threads.append(threading.Thread(target=lambda: answers.append(send(_own_client(client_a)).status_code)))
                threads[0].start()
                threads[0].join(1)
                assert answers == []
            return real(db, item)

        monkeypatch.setattr(session_as_run, "keep", keep)

        def _answer():
            threads[0].join(20)
            return answers[0]

        return _answer

    return _meanwhile


def test_an_edit_acknowledged_during_the_upload(client_a, kept, meanwhile):
    session_id = queue(client_a, session())
    action = _edit_queued(client_a, session_id)
    answer = meanwhile(lambda c: c.delete(action))
    run = upload(client_a, session_id, intervals(), datetime.now(timezone.utc) + timedelta(minutes=1))
    assert answer() == 200
    assert kept(run) is None


@pytest.mark.parametrize("how", ["patch", "delete", "acknowledge", "upload"])
def test_another_link_during_a_change(client_a, kept, meanwhile, session_factory, how):
    session_id = queue(client_a, session())
    other = queue(client_a, session(reps=4), title="4 x 800 m")
    run = upload(client_a, session_id, intervals(), _long_ago())
    _without_copy(session_factory, run)
    action = _edit_queued(client_a, session_id)
    answer = meanwhile(lambda c: c.put(f"/api/workouts/{run}/plan-link", json={"planWorkoutId": other}))
    status = {
        "patch": lambda: client_a.patch(f"/api/queue/{session_id}", json={"workoutData": FASTER}).status_code,
        "delete": lambda: client_a.delete(f"/api/queue/{session_id}").status_code,
        "acknowledge": lambda: client_a.delete(action).status_code,
        "upload": lambda: _again(client_a, run, session_id),
    }[how]()
    assert status < 300 and answer() == 200
    assert kept(run)["title"] == "4 x 800 m"


def test_two_runs_of_one_session_uploaded_at_once(client_a, meanwhile, session_factory):
    session_id = queue(client_a, session())
    runs = [upload(client_a, session_id, intervals(), datetime.now(timezone.utc) - n * HOUR) for n in (2, 3)]
    _without_copy(session_factory, *runs)

    class Again:
        def __init__(self, client):
            self.status_code = _again(client, runs[1], session_id)

    answer = meanwhile(Again)
    assert _again(client_a, runs[0], session_id) == 201
    assert answer() == 201
