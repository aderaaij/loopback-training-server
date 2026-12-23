"""The phone's id for a session is unique within one account only."""

import uuid

PATH = "/api/workouts/inventory"


def _item(session_id, name):
    when = {"year": 2026, "month": 12, "day": 24, "hour": 7, "minute": 0}
    return {"id": session_id, "displayName": name, "date": when, "complete": False}


def test_two_athletes_can_report_the_same_id(client_a, client_b):
    shared, own = str(uuid.uuid4()), str(uuid.uuid4())
    assert client_a.put(PATH, json=[_item(shared, "Easy")]).status_code == 200
    r = client_b.put(PATH, json=[_item(shared, "Tempo"), _item(own, "Long")])
    assert r.status_code == 200, r.text

    def names(client):
        return sorted(i.get("displayName") or i.get("display_name") for i in client.get(PATH).json())

    assert (names(client_a), names(client_b)) == (["Easy"], ["Long", "Tempo"])
    # One of them taking it off the watch leaves the other's alone.
    assert client_b.put(PATH, json=[]).status_code == 200
    assert (names(client_a), names(client_b)) == (["Easy"], [])
