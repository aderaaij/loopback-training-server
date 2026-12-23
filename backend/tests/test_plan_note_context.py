"""Which notes the coach is handed at the start of a conversation.

GET /api/plan-notes/context returned only what was written in the last 60
days, so a trip mentioned three months ahead was gone by the time it came.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.models.plan_note import PlanNote


@pytest.fixture()
def note(session_factory, user_a):
    """Stores a note of a given age, with its expiry in days from now."""

    def store(summary: str, age: int, expires_in: float | None = None, importance: int = 2, user_id=None):
        now = datetime.now(timezone.utc)
        with session_factory() as db:
            db.add(
                PlanNote(
                    user_id=user_id or user_a[0],
                    kind="life_context",
                    summary=summary,
                    importance=importance,
                    created_at=now - timedelta(days=age),
                    expires_at=None if expires_in is None else now + timedelta(days=expires_in),
                )
            )
            db.commit()

    return store


def summaries(client, **params) -> list[str]:
    r = client.get("/api/plan-notes/context", params=params)
    assert r.status_code == 200, r.text
    return [n["summary"] for n in r.json()["notes"]]


def test_a_note_about_something_still_ahead_stays(client_a, note):
    note("Hiking in Norway, no running", age=90, expires_in=5)
    assert summaries(client_a) == ["Hiking in Norway, no running"]


def test_old_notes_without_an_expiry_and_expired_ones_still_drop_out(client_a, note):
    note("old, no expiry", age=61)
    note("old, expired", age=90, expires_in=-1)
    note("recent, expired", age=3, expires_in=-1)
    note("recent, no expiry", age=59)
    assert summaries(client_a) == ["recent, no expiry"]


def test_older_notes_take_no_place_from_recent_ones(client_a, note):
    for n in range(3):
        note(f"recent {n}", age=n)
    note("trip", age=90, expires_in=5, importance=3)
    # The limit is for the recent notes; the trip comes on top, in its place
    # by importance.
    assert summaries(client_a, limit=2) == ["trip", "recent 0", "recent 1"]


def test_of_many_older_notes_the_ones_that_run_out_first_come_along(client_a, note):
    for n in range(12):
        note(f"ahead {n}", age=100 + n, expires_in=20 - n)
    assert set(summaries(client_a)) == {f"ahead {n}" for n in range(2, 12)}


def test_an_older_note_does_not_make_continuity_look_fresh_or_thin(client_a, note):
    note("trip", age=90, expires_in=5)
    body = client_a.get("/api/plan-notes/context").json()
    assert body["last_note_age_days"] is None
    assert body["continuity_hint"].startswith("No recent notes.")


def test_another_athletes_note_stays_theirs(client_a, note, user_b):
    note("not yours", age=90, expires_in=5, user_id=user_b[0])
    assert summaries(client_a) == []


def test_an_older_note_on_another_plan_is_left_out(client_a, session_factory, note, user_a):
    note("trip", age=90, expires_in=5)
    plan = client_a.post(
        "/api/plans",
        json={"name": "Block", "activity_type": "running", "start_date": "2026-01-05", "status": "archived"},
    )
    assert plan.status_code == 201, plan.text
    with session_factory() as db:
        db.query(PlanNote).update({PlanNote.plan_id: plan.json()["id"]})
        db.commit()
    assert summaries(client_a) == []


@pytest.mark.parametrize("when", ["9999-12-31T23:59:59-05:00", "0001-01-01T00:00:00+14:00"])
def test_an_expiry_that_cannot_be_read_back_is_not_stored(client_a, when):
    """It was stored behind an error, and every list with the note on it, the
    context among them, failed from then on."""
    note = {"kind": "life_context", "summary": "trip"}
    assert client_a.post("/api/plan-notes", json={**note, "expiresAt": when}).status_code == 422
    assert summaries(client_a) == []

    stored = client_a.post("/api/plan-notes", json=note).json()
    assert client_a.patch(f"/api/plan-notes/{stored['id']}", json={"expiresAt": when}).status_code == 422
    assert summaries(client_a) == ["trip"]
