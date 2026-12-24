"""What the app on a Garmin watch reads: the list, the file, and the token that
opens those two and nothing else.

There may be no phone app to pick the coach's edits and deletes up, so the
watch is shown the sessions with those applied, as the phone would have.
"""

import io
import re
import uuid
from datetime import datetime, timedelta, timezone

import fitdecode
import pytest
from sqlalchemy import event, select
from test_token_scope import _bearer, _events, _mint, _routes_taking_a_token

import app.local_day as local_day
from app.models.api_token import ApiToken
from app.token_scope import COACH_ROUTES, WATCH_ROUTES, may_call
from app.watch_sessions import detail

LIST = "/api/watch/workouts"
REFUSAL = "Garmin watch app only"
NOW = datetime(2026, 12, 24, 10, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def the_clock(monkeypatch):
    monkeypatch.setattr(local_day, "now", lambda: NOW)


@pytest.fixture()
def watch_a(client_a):
    """Alice's watch. She has the phone app too, so that the coach's changes
    wait for it; without one they are made at once (test_garmin_watch.py)."""
    domains = ["training", "recovery", "body", "activity", "nutrition"]
    assert client_a.put("/api/me/data-consent", json={"domains": domains}).status_code == 200
    return _bearer(_mint(client_a, name="Garmin watch", scope="watch")["token"])


def at(days, hour=7):
    return (NOW + timedelta(days=days)).replace(hour=hour).isoformat().replace("+00:00", "Z")


def step(kind, value=None, unit=None, purpose="work"):
    return {"purpose": purpose, "goal": {"type": kind, **({"value": value, "unit": unit} if value else {})}}


def composition(name="Easy 8 km", when=None, steps=None, **more):
    return {
        "displayName": name,
        "activityType": "running",
        "location": "outdoor",
        "scheduledDate": when or at(0),
        "blocks": [{"iterations": 1, "steps": steps or [step("distance", 8, "kilometers")]}],
        **more,
    }


def queue(client, name="Easy 8 km", when=None, **more):
    data = composition(name, when, **more)
    r = client.post("/api/queue", json={"activityType": "running", "title": name, "workoutData": data})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def act(client, workout_id, kind="edit", data=None):
    r = client.post(
        "/api/workouts/actions", json={"workoutId": workout_id, "action": kind, **({"composition": data} if data else {})}
    )
    assert r.status_code == 201, r.text
    return r.json()


def names(client):
    return [w["name"] for w in client.get(LIST).json()["workouts"]]


def file_of(client, session_id):
    r = client.get(f"{LIST}/{session_id}/fit")
    assert r.status_code == 200, r.text
    with fitdecode.FitReader(io.BytesIO(r.content), check_crc=fitdecode.CrcCheck.RAISE) as fit:
        return {
            f.name: {x.name: x.value for x in f.fields if x.value is not None}
            for f in fit
            if isinstance(f, fitdecode.FitDataMessage)
        }


# ── the list ──


def test_the_list(client_a, watch_a):
    session = queue(client_a)
    r = watch_a.get(LIST)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/json"
    assert r.headers["cache-control"] == "no-store"
    assert r.json() == {
        "today": "2026-12-24",
        "workouts": [
            {
                "id": session,
                "name": "Easy 8 km",
                "date": "2026-12-24",
                "detail": "8 km",
                "file": f"/api/watch/workouts/{session}/fit",
            }
        ],
    }


def test_today_first_then_ahead_then_yesterday(client_a, watch_a):
    for name, days in [("yesterday", -1), ("in a week", 7), ("tomorrow", 1), ("today", 0), ("too late", -2), ("too early", 8)]:
        queue(client_a, name, at(days))
    assert names(watch_a) == ["today", "tomorrow", "in a week", "yesterday"]


def test_the_days_are_the_athletes(client_a, watch_a):
    # Ten in the morning in UTC is already past midnight in Kiribati.
    client_a.put("/api/me/timezone", json={"timezone": "Pacific/Kiritimati"})
    queue(client_a, "late", "2026-12-24T11:00:00Z")
    body = watch_a.get(LIST).json()
    assert body["today"] == "2026-12-25"
    assert [w["date"] for w in body["workouts"]] == ["2026-12-25"]


def test_done_and_skipped_sessions_are_gone(client_a, watch_a):
    done, skipped, fetched = (queue(client_a, n) for n in ("done", "skipped", "fetched"))
    for session, status in ((done, "completed"), (skipped, "skipped"), (fetched, "fetched")):
        assert client_a.patch(f"/api/queue/{session}/status", json={"status": status}).status_code == 200
    assert names(watch_a) == ["fetched"]
    assert [watch_a.get(f"{LIST}/{s}/fit").status_code for s in (done, skipped, fetched)] == [404, 404, 200]


def test_it_stays_small(client_a, watch_a):
    for n in range(14):
        queue(client_a, f"{n} " + "é“" * 120, at(n % 7))
    # As a client that names no coding gets it, which is what a watch may be.
    del watch_a.headers["accept-encoding"]
    r = watch_a.get(LIST)
    assert "content-encoding" not in r.headers
    assert len(r.json()["workouts"]) == 10
    assert len(r.content) < 4096
    assert int(r.headers["content-length"]) == len(r.content)

    small = watch_a.get(LIST, headers={"Accept-Encoding": "gzip"})
    assert small.json() == r.json()


def test_the_time_in_the_address_is_ignored(client_a, watch_a):
    session = queue(client_a)
    assert watch_a.get(LIST, params={"t": 1766570000}).json() == watch_a.get(LIST).json()
    plain = watch_a.get(f"{LIST}/{session}/fit")
    assert watch_a.get(f"{LIST}/{session}/fit?t=1766570000").content == plain.content


@pytest.mark.parametrize(
    "blocks, more, miles, said",
    [
        ([(1, [step("distance", 8, "kilometers")])], {}, False, "8 km"),
        ([(1, [step("distance", 5, "miles")])], {}, True, "5 mi"),
        ([(1, [step("distance", 21.0975, "kilometers")])], {}, False, "21.1 km"),
        ([(1, [step("time", 45, "minutes")])], {}, False, "45 min"),
        ([(1, [step("time", 150, "seconds")])], {}, False, "2:30 min"),
        ([(1, [step("energy", 300, "kilocalories")])], {}, False, "300 kcal"),
        ([(1, [step("open")])], {}, False, "open"),
        ([(6, [step("distance", 400, "meters"), step("time", 90, "seconds", "recovery")])], {}, False, "6 x 400 m"),
        ([(8, [step("time", 60, "seconds"), step("time", 90, "seconds", "recovery")])], {}, True, "8 x 1 min"),
        ([(8, [step("time", 90, "seconds")])], {}, True, "8 x 90 s"),
        # Strides after an easy run.
        ([(1, [step("distance", 8, "kilometers")]), (4, [step("time", 20, "seconds")])], {}, False, "8 km + 80 s"),
        # What stands around the main part counts when there are no reps.
        ([(1, [step("distance", 5, "kilometers")])], {"warmup": {"goal": step("time", 10, "minutes")["goal"]}}, False, "5 km + 10 min"),
        ([], {}, False, "open"),
    ],
)
def test_the_line_under_the_name(blocks, more, miles, said):
    data = {"blocks": [{"iterations": n, "steps": steps} for n, steps in blocks], **more}
    assert detail(data, miles=miles) == said


# ── changes the phone has not picked up ──


def test_a_waiting_edit_is_shown(client_a, watch_a):
    session = queue(client_a, when=at(0))
    before = file_of(watch_a, session)
    act(client_a, session, data=composition("Short 5 km", at(2), [step("distance", 5, "kilometers")]))
    [listed] = watch_a.get(LIST).json()["workouts"]
    assert (listed["id"], listed["name"], listed["date"], listed["detail"]) == (session, "Short 5 km", "2026-12-26", "5 km")
    after = file_of(watch_a, session)
    assert after["workout"]["wkt_name"] == "Short 5 km"
    assert after["workout_step"]["duration_distance"] == 5000
    # Another version is another file to the watch.
    assert after["file_id"]["serial_number"] != before["file_id"]["serial_number"]


def test_an_edit_can_bring_a_session_into_the_week_and_take_it_out(client_a, watch_a):
    far, near = queue(client_a, "far", at(20)), queue(client_a, "near", at(1))
    act(client_a, far, data=composition("far", at(3)))
    act(client_a, near, data=composition("near", at(30)))
    assert names(watch_a) == ["far"]


def test_a_waiting_delete_takes_it_off(client_a, watch_a):
    session = queue(client_a)
    act(client_a, session, "delete")
    assert names(watch_a) == []
    r = watch_a.get(f"{LIST}/{session}/fit")
    assert r.status_code == 404


def test_the_last_change_counts(client_a, watch_a):
    session = queue(client_a)
    act(client_a, session, data=composition("second"))
    act(client_a, session, data=composition("third"))
    assert names(watch_a) == ["third"]
    act(client_a, session, "delete")
    assert names(watch_a) == []


def test_an_edit_under_the_id_inside_the_composition(client_a, watch_a):
    inner = str(uuid.uuid4())
    session = queue(client_a, id=inner)
    act(client_a, inner, data=composition("edited"))
    [listed] = watch_a.get(LIST).json()["workouts"]
    assert (listed["id"], listed["name"]) == (session, "edited")


def test_the_phone_gets_there_and_nothing_changes_for_the_watch(client_a, watch_a):
    session = queue(client_a)
    action = act(client_a, session, data=composition("edited", at(1)))
    before = watch_a.get(LIST).json(), watch_a.get(f"{LIST}/{session}/fit").content
    assert client_a.delete(f"/api/workouts/actions/{action['id']}").status_code == 200
    assert (watch_a.get(LIST).json(), watch_a.get(f"{LIST}/{session}/fit").content) == before


def test_reading_writes_nothing(client_a, watch_a, engine):
    session = queue(client_a)
    act(client_a, session, data=composition("edited"))
    watch_a.get(LIST)  # the token's own last-used stamp, once
    said = []
    listen = lambda conn, cursor, statement, *rest: said.append(statement)  # noqa: E731
    event.listen(engine, "before_cursor_execute", listen)
    try:
        watch_a.get(LIST)
        watch_a.get(f"{LIST}/{session}/fit")
    finally:
        event.remove(engine, "before_cursor_execute", listen)
    assert said
    assert [s for s in said if re.match(r"\s*(insert|update|delete)", s, re.I)] == []
    assert len(client_a.get("/api/workouts/actions").json()) == 1


# ── the file ──


def test_the_file(client_a, watch_a):
    session = queue(client_a)
    r = watch_a.get(f"{LIST}/{session}/fit")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/fit"
    assert r.headers["cache-control"] == "no-store"
    assert "content-encoding" not in r.headers
    assert watch_a.get(f"{LIST}/{session}/fit").content == r.content
    assert file_of(watch_a, session)["workout"]["wkt_name"] == "Easy 8 km"


def test_refusals_are_json_that_can_be_read(client_a, client_b, watch_a, user_a):
    pool = queue(client_a, "Pool", activityType="swimming", location="indoor")
    theirs = queue(client_b)
    coach = _bearer(_mint(client_a, scope="coach")["token"])
    for client, session, status in [
        (watch_a, pool, 422),
        (watch_a, theirs, 404),
        (watch_a, uuid.uuid4(), 404),
        (coach, pool, 403),
        (_bearer("tapi_nothing"), pool, 401),
    ]:
        r = client.get(f"{LIST}/{session}/fit")
        assert r.status_code == status
        assert r.headers["content-type"] == "application/json"
        assert isinstance(r.json()["detail"], str)
    assert "length of the pool" in watch_a.get(f"{LIST}/{pool}/fit").json()["detail"]
    assert _bearer("tapi_nothing").get(LIST).status_code == 401


def test_a_session_without_steps_is_listed_and_says_why_there_is_no_file(client_a, watch_a):
    r = client_a.post(
        "/api/queue", json={"activityType": "running", "title": "Run", "scheduledDate": at(0), "workoutData": None}
    )
    assert r.status_code == 201, r.text
    assert names(watch_a) == ["Run"]
    r = watch_a.get(f"{LIST}/{client_a.get('/api/queue').json()[0]['id']}/fit")
    assert (r.status_code, "no steps" in r.json()["detail"]) == (422, True)


# ── the token ──


def test_a_watch_token_reaches_its_two_routes_and_nothing_else(client_a, watch_a):
    routes = _routes_taking_a_token()
    assert WATCH_ROUTES <= set(routes)
    let_through = []
    for method, template in routes:
        r = watch_a.request(method, re.sub(r"\{[^}]+\}", str(uuid.uuid4()), template))
        refused = r.status_code == 403 and REFUSAL in r.json().get("detail", "")
        if refused == ((method, template) in WATCH_ROUTES):
            let_through.append((method, template, r.status_code))
    assert let_through == []


def test_a_coach_token_does_not_reach_them(client_a):
    assert not WATCH_ROUTES & COACH_ROUTES
    coach = _bearer(_mint(client_a, scope="coach")["token"])
    assert coach.get(LIST).status_code == 403
    assert client_a.get(LIST).status_code == 200


def test_a_kind_nobody_decided_about_may_do_nothing():
    for method, path in COACH_ROUTES | WATCH_ROUTES:
        assert not may_call("something", method, path)
    assert not may_call("watch", "GET", None)


def test_the_coachs_endpoint_turns_a_watch_token_away(client_a, watch_a):
    r = watch_a.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert r.status_code == 403
    assert "watch app" in r.json()["detail"]
    # Not a reason to sign in again.
    assert "www-authenticate" not in r.headers


def test_revoked_means_401(client_a, session_factory):
    made = _mint(client_a, name="Garmin watch", scope="watch")
    watch = _bearer(made["token"])
    assert watch.get(LIST).status_code == 200
    assert client_a.delete(f"/api/auth/tokens/{made['tokenId']}").status_code == 204
    assert watch.get(LIST).status_code == 401
    with session_factory() as db:
        assert "watch" not in db.scalars(select(ApiToken.scope)).all()


def test_the_trail_says_it_was_a_watch_token(client_a, client_admin, watch_a):
    assert watch_a.get("/api/workouts").status_code == 403
    assert {"name": "Garmin watch", "scope": "watch"} in [e["detail"] for e in _events(client_admin, "token_created")]
    [event_] = _events(client_admin, "token_rejected")
    assert event_["detail"] == {
        "reason": "scope", "name": "Garmin watch", "method": "GET", "path": "/api/workouts", "scope": "watch",
    }
    assert {t["name"]: t["scope"] for t in client_a.get("/api/auth/me").json()["tokens"]}["Garmin watch"] == "watch"
