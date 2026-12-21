"""The races a plan builds to (app/plan_races.py) and `races` on plan reads.

A race is a goal of `metadata.goals` with a day and a priority ("A" for the
race the plan builds to, "B" for one on the way). The places older plans wrote
a race date are read too, and a plan read lists every race it names.
"""

from datetime import date

from app.plan_races import Race, main_race, races
from app.plan_validation import extract_race_date


def _race_goal(day, name=None, priority=None, **extra):
    goal = {"type": "race", "race_date": day, **extra}
    if name is not None:
        goal["name"] = name
    if priority is not None:
        goal["priority"] = priority
    return goal


# ── reading the metadata ──


def test_a_race_goal_of_the_list():
    found = races({"goals": [
        _race_goal("2027-02-07", "Harbour Half", "A", distance="half_marathon", target_time="1:55:00"),
        {"type": "weekly_volume", "target": 40, "unit": "km", "by_week": 5},
    ]})
    assert found == [Race(day=date(2027, 2, 7), name="Harbour Half", priority="A")]


def test_a_tune_up_comes_first_and_stays_a_b_race():
    found = races({"goals": [
        _race_goal("2027-02-07", "Harbour Half", "A"),
        _race_goal("2027-01-17", "Bay 10K", "B"),
    ]})
    assert [(r.day, r.name, r.priority) for r in found] == [
        (date(2027, 1, 17), "Bay 10K", "B"),
        (date(2027, 2, 7), "Harbour Half", "A"),
    ]
    assert main_race(found).name == "Harbour Half"


def test_with_nothing_marked_the_last_race_is_the_one_the_plan_builds_to():
    found = races({"goals": [_race_goal("2027-04-11", "Spring Marathon"), _race_goal("2027-02-07", "Valley Half")]})
    assert [(r.name, r.priority) for r in found] == [("Valley Half", "B"), ("Spring Marathon", "A")]


def test_a_race_marked_a_wins_over_a_later_unmarked_one():
    found = races({"goals": [_race_goal("2027-02-07", "Harbour Half", "a"), _race_goal("2027-03-01", "Hill Run")]})
    assert [(r.name, r.priority) for r in found] == [("Harbour Half", "A"), ("Hill Run", "B")]


def test_of_two_a_races_the_plan_builds_to_the_soonest():
    found = races({"goals": [_race_goal("2027-06-01", "Second", "A"), _race_goal("2027-03-01", "First", "A")]})
    assert main_race(found).name == "First"


def test_a_priority_that_is_neither_a_nor_b_counts_as_unmarked():
    found = races({"goals": [_race_goal("2027-02-07", "Half", "high"), _race_goal("2027-01-10", "10K", "b")]})
    assert [(r.name, r.priority) for r in found] == [("10K", "B"), ("Half", "A")]


def test_a_race_goal_may_give_its_day_as_date_and_other_goals_may_not():
    found = races({"goals": [
        {"type": "Race", "name": "Bay 10K", "date": "2027-01-17"},
        {"type": "long_run", "target": 14, "unit": "km", "date": "2027-01-10"},
    ]})
    assert found == [Race(day=date(2027, 1, 17), name="Bay 10K", priority="A")]


def test_any_goal_with_a_race_date_counts():
    found = races({"goals": [{"type": "half_marathon", "raceDate": "2027-02-07", "race": "Harbour Half"}]})
    assert found == [Race(day=date(2027, 2, 7), name="Harbour Half", priority="A")]


def test_goals_as_an_object_with_its_tune_ups():
    found = races({"goals": {
        "race_date": "2027-02-07",
        "race": "Harbour Half",
        "target": "under 1:55",
        "tune_up_races": [
            {"date": "2027-01-17", "name": "Bay 10K"},
            {"race_date": "2027-01-03", "name": "New Year 5K"},
            {"name": "no day"},
            "not an object",
        ],
    }})
    assert [(r.day, r.name, r.priority) for r in found] == [
        (date(2027, 1, 3), "New Year 5K", "B"),
        (date(2027, 1, 17), "Bay 10K", "B"),
        (date(2027, 2, 7), "Harbour Half", "A"),
    ]


def test_a_race_date_next_to_the_goals():
    assert races({"race_date": "2027-02-07T09:00:00Z", "goals": []}) == [
        Race(day=date(2027, 2, 7), name=None, priority="A")
    ]
    assert races({"raceDate": "2027-02-07"})[0].day == date(2027, 2, 7)


def test_one_day_written_in_two_places_is_one_race():
    found = races({
        "race_date": "2027-02-07",
        "goals": [_race_goal("2027-02-07", "Harbour Half"), _race_goal("2027-01-17", "Bay 10K", "B")],
    })
    assert [(r.name, r.priority) for r in found] == [("Bay 10K", "B"), ("Harbour Half", "A")]


def test_what_is_not_a_race_is_left_out():
    assert races(None) == []
    assert races("a string") == []
    assert races({"goals": "sub-50 10k"}) == []
    assert races({"goals": [{"type": "race", "name": "No day yet"}, "a sentence", 7]}) == []
    assert races({"goals": [_race_goal("2027-02-30", "Not a day")]}) == []
    assert races({"goals": [_race_goal(20270207, "Not text")]}) == []
    assert races({"goals": [_race_goal("2027-02-07", "   ")]})[0].name is None
    assert main_race([]) is None


def test_the_validator_tapers_to_the_a_race():
    metadata = {"goals": [_race_goal("2027-01-17", "Bay 10K", "B"), _race_goal("2027-02-07", "Harbour Half", "A")]}
    assert extract_race_date(metadata) == date(2027, 2, 7)


# ── on plan reads ──


def _plan(client, metadata, name="Harbour Half build"):
    r = client.post("/api/plans", json={
        "name": name, "activityType": "running", "startDate": "2026-12-14", "metadata": metadata,
    })
    assert r.status_code == 201
    return r.json()


def test_plan_reads_list_the_races(client_a):
    created = _plan(client_a, {"goals": [
        {"type": "weekly_volume", "target": 40, "unit": "km", "by_week": 5},
        _race_goal("2027-02-07", "Harbour Half", "A"),
        _race_goal("2027-01-17", "Bay 10K", "B"),
    ]})
    expected = [
        {"name": "Bay 10K", "date": "2027-01-17", "priority": "B"},
        {"name": "Harbour Half", "date": "2027-02-07", "priority": "A"},
    ]
    assert created["races"] == expected
    assert client_a.get(f"/api/plans/{created['id']}").json()["races"] == expected
    assert [p["races"] for p in client_a.get("/api/plans").json()] == [expected]
    # The goals themselves are stored and returned as written.
    assert created["metadata"]["goals"][1]["priority"] == "A"


def test_rewriting_the_metadata_rewrites_the_races(client_a):
    created = _plan(client_a, {"goals": [_race_goal("2027-02-07", "Harbour Half", "A")]})
    r = client_a.patch(f"/api/plans/{created['id']}", json={"metadata": {"goals": {"race_date": "2027-03-14"}}})
    assert r.status_code == 200
    assert r.json()["races"] == [{"name": None, "date": "2027-03-14", "priority": "A"}]


def test_a_plan_without_a_race_has_none(client_a):
    assert _plan(client_a, {"goals": [{"type": "weekly_volume", "target": 30, "unit": "km"}]})["races"] == []
    assert _plan(client_a, {}, name="Open block")["races"] == []
