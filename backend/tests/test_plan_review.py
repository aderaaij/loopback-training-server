"""PUT and DELETE /api/plans/{id}/review: the coach saves what it concluded
about a plan, the athlete reads it on the finished plan and can remove it,
and the plan context tells the coach when a plan that just ended has none."""

import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import local_day
from app.main import app
from app.models.plan import PlanReview
from app.read_only import REFUSED

TODAY = "2026-05-01T09:00:00+00:00"

SUMMARY = (
    "You built from 13 km to 20 km a week and held it, with the long run up from 8 km to 13 km.\n\n"
    "- **What worked:** three runs a week, every week but one\n"
    "- *What to change:* the easy days crept up in effort\n\n"
    "Next block: keep the long run and add one faster session."
)
HEADLINE = "A steady build, one week lost to a cold"

GOALS = {
    "goals": [
        {"type": "weekly_volume", "unit": "km", "target": 20, "by_week": 4},
        {"type": "quality_effort", "detail": "Thursday sessions land at effort 7-8"},
        "not an object",
        {"type": "decision", "description": "Decide on an autumn race"},
    ]
}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    instant = datetime.fromisoformat(TODAY)
    monkeypatch.setattr(local_day, "now", lambda: instant)


def make_plan(client, name="Spring base", start="2026-03-05", end="2026-04-08", activity="running", **more):
    body = {"name": name, "activityType": activity, "startDate": start, "metadata": GOALS, **more}
    if end:
        body["endDate"] = end
    r = client.post("/api/plans", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def put(client, plan_id, summary=SUMMARY, **more):
    return client.put(f"/api/plans/{plan_id}/review", json={"summary": summary, **more})


def remove(client, plan_id):
    return client.delete(f"/api/plans/{plan_id}/review")


def stored(client, plan_id):
    r = client.get(f"/api/plans/{plan_id}/summary")
    assert r.status_code == 200, r.text
    return r.json()["review"]


def flags(client, plan_id) -> set[bool]:
    """`has_review` for one plan, everywhere a plan is read."""
    in_list = next(p for p in client.get("/api/plans").json() if p["id"] == plan_id)
    alone = client.get(f"/api/plans/{plan_id}").json()
    return {in_list["has_review"], alone["has_review"]}


def coach_of(client) -> TestClient:
    r = client.post("/api/auth/tokens", json={"name": "Coach · Claude", "scope": "coach"})
    assert r.status_code == 201, r.text
    c = TestClient(app)
    c.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return c


def rows(session_factory) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(PlanReview))


def hint(client) -> str:
    r = client.get("/api/plan-notes/context")
    assert r.status_code == 200, r.text
    return r.json()["review_hint"]


# ── saving and reading ──────────────────────────────────────────────────────


def test_a_plan_has_no_review_until_one_is_saved(client_a):
    plan_id = make_plan(client_a)
    assert stored(client_a, plan_id) is None
    assert flags(client_a, plan_id) == {False}


def test_a_review_is_saved_and_read_with_the_plans_summary(client_a):
    plan_id = make_plan(client_a)
    outcomes = [
        {"position": 4, "outcome": "missed", "note": "Left for the summer."},
        {"position": 2, "outcome": "partly", "note": " Two of four Thursdays. "},
    ]
    r = put(client_a, plan_id, headline=HEADLINE, goal_outcomes=outcomes)
    assert r.status_code == 200, r.text
    saved = r.json()

    assert saved["summary"] == SUMMARY and saved["headline"] == HEADLINE
    assert saved["created_at"] == saved["updated_at"] and saved["created_at"].endswith("Z")
    # In the order of the goals, notes trimmed.
    assert saved["goal_outcomes"] == [
        {"position": 2, "outcome": "partly", "note": "Two of four Thursdays."},
        {"position": 4, "outcome": "missed", "note": "Left for the summer."},
    ]

    summary = client_a.get(f"/api/plans/{plan_id}/summary").json()
    assert summary["review"] == saved
    # Each verdict sits on its goal; a goal without one has none.
    assert {g["position"]: g["outcome"] for g in summary["goals"]} == {
        1: None,
        2: {"outcome": "partly", "note": "Two of four Thursdays."},
        4: {"outcome": "missed", "note": "Left for the summer."},
    }
    assert flags(client_a, plan_id) == {True}


def test_the_text_is_trimmed_and_headline_and_outcomes_are_optional(client_a):
    plan_id = make_plan(client_a)
    saved = put(client_a, plan_id, summary="  A good block.  \n", headline="   ").json()
    assert saved["summary"] == "A good block."
    assert saved["headline"] is None
    assert saved["goal_outcomes"] == []

    assert put(client_a, plan_id, summary="A good block.", goal_outcomes=[]).json()["goal_outcomes"] == []


def test_a_new_review_replaces_the_old_one_outcomes_included(client_a, session_factory):
    plan_id = make_plan(client_a)
    first = put(client_a, plan_id, headline=HEADLINE, goal_outcomes=[{"position": 2, "outcome": "met"}]).json()

    second = put(client_a, plan_id, summary="Looked at again: the build was faster than it needed to be.").json()
    assert second["summary"].startswith("Looked at again")
    assert second["headline"] is None and second["goal_outcomes"] == []
    assert second["created_at"] == first["created_at"]
    assert second["updated_at"] > first["updated_at"]
    assert rows(session_factory) == 1
    assert stored(client_a, plan_id) == second


def test_the_same_review_again_is_not_a_change(client_a):
    plan_id = make_plan(client_a)
    body = {"headline": HEADLINE, "goal_outcomes": [{"position": 2, "outcome": "partly", "note": "Half."}]}
    first = put(client_a, plan_id, **body).json()
    assert put(client_a, plan_id, **body).json() == first

    # A verdict that changed is a change, though the text is the same.
    again = put(client_a, plan_id, headline=HEADLINE, goal_outcomes=[{"position": 2, "outcome": "met"}]).json()
    assert again["updated_at"] > first["updated_at"]
    assert again["goal_outcomes"] == [{"position": 2, "outcome": "met", "note": None}]


def test_what_is_refused(client_a):
    plan_id = make_plan(client_a)
    for body in (
        {},
        {"summary": ""},
        {"summary": "   "},
        {"summary": "x" * 6001},
        {"summary": "ok", "headline": "h" * 141},
        {"summary": "ok", "goal_outcomes": [{"position": 2, "outcome": "smashed it"}]},
        {"summary": "ok", "goal_outcomes": [{"position": 0, "outcome": "met"}]},
        {"summary": "ok", "goal_outcomes": [{"position": 2, "outcome": "met", "note": "n" * 281}]},
        {"summary": "ok", "goal_outcomes": [{"position": 2, "outcome": "met"}, {"position": 2, "outcome": "missed"}]},
    ):
        r = client_a.put(f"/api/plans/{plan_id}/review", json=body)
        assert r.status_code == 422, (body, r.text)
    assert stored(client_a, plan_id) is None


def test_an_outcome_for_a_goal_the_plan_does_not_have_is_refused(client_a):
    plan_id = make_plan(client_a)
    # Position 3 is the entry that is not a goal; 5 is past the end.
    for position in (3, 5):
        r = put(client_a, plan_id, goal_outcomes=[{"position": position, "outcome": "met"}])
        assert r.status_code == 422, r.text
        assert f"position {position}" in r.json()["detail"] and "3 goal(s)" in r.json()["detail"]
    assert stored(client_a, plan_id) is None

    bare = client_a.post(
        "/api/plans", json={"name": "No goals", "activityType": "running", "startDate": "2026-03-05"}
    ).json()["id"]
    assert put(client_a, bare, goal_outcomes=[{"position": 1, "outcome": "met"}]).status_code == 422
    assert put(client_a, bare).status_code == 200


def test_text_the_database_cannot_hold_is_dropped_not_a_500(client_a):
    plan_id = make_plan(client_a)
    r = put(
        client_a,
        plan_id,
        summary="A good\x00 block.",
        headline="Stea\x00dy",
        goal_outcomes=[{"position": 2, "outcome": "met", "note": "Ye\x00s."}],
    )
    assert r.status_code == 200, r.text
    saved = r.json()
    assert (saved["summary"], saved["headline"], saved["goal_outcomes"][0]["note"]) == (
        "A good block.", "Steady", "Yes.",
    )


def test_removing(client_a, session_factory):
    plan_id = make_plan(client_a)
    put(client_a, plan_id, goal_outcomes=[{"position": 2, "outcome": "met"}])

    assert remove(client_a, plan_id).status_code == 204
    assert stored(client_a, plan_id) is None
    assert flags(client_a, plan_id) == {False}
    assert rows(session_factory) == 0
    assert [g["outcome"] for g in client_a.get(f"/api/plans/{plan_id}/summary").json()["goals"]] == [None] * 3
    # Nothing to remove is not an error.
    assert remove(client_a, plan_id).status_code == 204


def test_a_plan_that_does_not_exist_is_not_found(client_a):
    missing = uuid.uuid4()
    assert put(client_a, missing).status_code == 404
    assert remove(client_a, missing).status_code == 404


def test_another_athletes_plan_is_not_found(client_a, client_b, session_factory):
    plan_id = make_plan(client_a)
    assert put(client_b, plan_id).status_code == 404
    put(client_a, plan_id)
    assert remove(client_b, plan_id).status_code == 404
    assert rows(session_factory) == 1


# ── who may do what ─────────────────────────────────────────────────────────


def test_the_coach_saves_and_replaces_but_does_not_remove(client_a):
    plan_id = make_plan(client_a)
    coach = coach_of(client_a)

    r = put(coach, plan_id, headline=HEADLINE)
    assert r.status_code == 200, r.text
    # A later conversation finds it where it reads the plan's figures from.
    assert coach.get(f"/api/plans/{plan_id}/summary").json()["review"] == r.json()
    assert coach.get(f"/api/plans/{plan_id}").json()["has_review"] is True

    assert put(coach, plan_id, summary="Replaced by the coach.").status_code == 200

    refused = remove(coach, plan_id)
    assert refused.status_code == 403
    assert "coach only" in refused.json()["detail"]
    assert stored(client_a, plan_id)["summary"] == "Replaced by the coach."

    # The athlete can.
    assert remove(client_a, plan_id).status_code == 204
    assert coach.get(f"/api/plans/{plan_id}/summary").json()["review"] is None


def test_what_the_athlete_shares_does_not_hold_it_back(client_a):
    """It is the coach's own text about a plan, and plans are always shared."""
    plan_id = make_plan(client_a)
    assert client_a.put("/api/me/data-consent", json={"domains": []}).status_code == 200
    coach = coach_of(client_a)

    assert put(coach, plan_id).status_code == 200
    assert coach.get(f"/api/plans/{plan_id}/summary").json()["review"]["summary"] == SUMMARY


def test_a_read_only_account_reads_it_and_changes_nothing(client_a, client_admin, user_a):
    plan_id = make_plan(client_a)
    put(client_a, plan_id)
    r = client_admin.patch(f"/api/admin/users/{user_a[0]}", json={"readOnly": True})
    assert r.status_code == 200, r.text

    assert stored(client_a, plan_id)["summary"] == SUMMARY
    for refused in (put(client_a, plan_id, summary="Changed."), remove(client_a, plan_id)):
        assert refused.status_code == 403
        assert refused.json()["detail"] == REFUSED
    assert stored(client_a, plan_id)["summary"] == SUMMARY


# ── what it survives, and what it goes with ─────────────────────────────────


def test_rewriting_the_plans_metadata_keeps_it(client_a):
    """The coach edits a plan by sending its whole metadata again. A review
    kept in there would be dropped by an edit that did not repeat it."""
    plan_id = make_plan(client_a)
    put(client_a, plan_id)
    r = client_a.patch(f"/api/plans/{plan_id}", json={"metadata": {"goals": []}, "status": "completed"})
    assert r.status_code == 200, r.text
    assert r.json()["has_review"] is True
    assert stored(client_a, plan_id)["summary"] == SUMMARY


def test_saving_it_leaves_the_plan_itself_untouched(client_a):
    plan_id = make_plan(client_a)
    before = client_a.get(f"/api/plans/{plan_id}").json()["updated_at"]
    put(client_a, plan_id)
    assert client_a.get(f"/api/plans/{plan_id}").json()["updated_at"] == before


def test_it_goes_with_the_plan(client_a, session_factory):
    plan_id = make_plan(client_a)
    put(client_a, plan_id)
    assert client_a.delete(f"/api/plans/{plan_id}").status_code == 204
    assert rows(session_factory) == 0


def test_it_goes_with_the_account_and_nobody_elses_does(client_a, client_b, client_admin, user_a, session_factory):
    put(client_a, make_plan(client_a))
    kept = make_plan(client_b)
    put(client_b, kept)

    assert client_admin.patch(f"/api/admin/users/{user_a[0]}", json={"isActive": False}).status_code == 200
    assert client_admin.delete(f"/api/admin/users/{user_a[0]}").status_code == 204

    assert rows(session_factory) == 1
    assert stored(client_b, kept)["summary"] == SUMMARY


# ── the hint in the plan context ────────────────────────────────────────────


def test_no_plan_no_hint(client_a):
    assert hint(client_a) == ""


def test_a_plan_that_just_ended_without_a_review_is_named(client_a):
    plan_id = make_plan(client_a, name="Spring base", start="2026-03-20", end="2026-04-23")
    text = hint(client_a)
    assert '"Spring base" ended on 2026-04-23' in text
    assert f'get_plan_summary("{plan_id}")' in text and "save_plan_review" in text

    # Until it has one.
    put(client_a, plan_id)
    assert hint(client_a) == ""
    remove(client_a, plan_id)
    assert hint(client_a) != ""


def test_a_plan_in_its_last_days_is_named_and_one_with_weeks_to_go_is_not(client_a):
    make_plan(client_a, name="Ending", start="2026-04-01", end="2026-05-03")
    assert '"Ending" ends on 2026-05-03' in hint(client_a)


def test_which_plans_are_left_out(client_a):
    make_plan(client_a, name="Weeks to go", start="2026-04-01", end="2026-05-20")
    make_plan(client_a, name="Long ago", start="2026-01-05", end="2026-03-01")
    make_plan(client_a, name="Open-ended", start="2026-04-01", end=None)
    make_plan(client_a, name="Not started", start="2026-05-02", end="2026-05-03", status="upcoming")
    make_plan(client_a, name="Dropped", start="2026-03-20", end="2026-04-23", status="abandoned")
    make_plan(client_a, name="Shelved", start="2026-03-20", end="2026-04-23", status="archived")
    make_plan(client_a, name="Gym", start="2026-03-20", end="2026-04-23", activity="strength")
    assert hint(client_a) == ""


def test_the_latest_of_several_is_the_one_named(client_a):
    make_plan(client_a, name="Earlier block", start="2026-03-01", end="2026-04-10")
    make_plan(client_a, name="Later block", start="2026-04-11", end="2026-04-28")
    assert '"Later block"' in hint(client_a)


def test_a_plan_wrapped_up_early_is_named_by_the_day_it_stopped(client_a):
    plan_id = make_plan(client_a, name="Cut short", start="2026-04-01", end="2026-06-30")
    assert hint(client_a) == ""
    assert client_a.post(f"/api/plans/{plan_id}/complete", json={}).status_code == 200
    # Wrapped up today: it has ended, though today is not over.
    assert '"Cut short" ended on 2026-05-01' in hint(client_a)


def test_the_hint_is_the_athletes_own(client_a, client_b):
    make_plan(client_a, start="2026-03-20", end="2026-04-23")
    assert hint(client_b) == ""
