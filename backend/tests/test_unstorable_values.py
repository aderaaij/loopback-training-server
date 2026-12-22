"""What passes validation and the database cannot take is a 422 on every route.

A NUL in text, half a surrogate pair, NaN inside a JSON column, text longer
than its column: all of them get past a plain `str` or `dict` field, and the
statement that carried them failed as a 500. See app/request_errors.py.
"""

import asyncio
import collections
import json
import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import DataError

from app.main import app
from app.request_errors import unencodable, unstorable

JSON = {"Content-Type": "application/json"}

# As they stand in a request body. Spelled with chr() so that what is sent is
# the escape, six characters, and not the character it stands for.
BACKSLASH = chr(92)
NUL = f'"a{BACKSLASH}u0000b"'
HALF_A_PAIR = f'"a{BACKSLASH}ud800b"'

SOME_ID = "00000000-0000-4000-8000-000000000001"


@pytest.fixture()
def anon():
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def athlete(client_a):
    # A 500 as the caller sees it, and not as an exception in the test.
    client_a._transport.raise_server_exceptions = False
    return client_a


def send(client, method: str, path: str, raw: str):
    return client.request(method, path, content=raw.encode(), headers=JSON)


@pytest.mark.parametrize("value", [NUL, HALF_A_PAIR])
def test_the_login(anon, user_a, value):
    r = send(anon, "POST", "/api/auth/login", f'{{"username": {value}, "password": "pw"}}')
    assert r.status_code == 422, r.text
    # Words, which the dashboard shows as they are.
    assert "cannot be stored" in r.json()["detail"]


def test_a_password_that_cannot_be_encoded(anon, user_a):
    r = send(anon, "POST", "/api/auth/login", f'{{"username": "alice", "password": {HALF_A_PAIR}}}')
    assert r.status_code == 422, r.text


@pytest.mark.parametrize("value", [NUL, HALF_A_PAIR, "NaN", "[1e999]", f'{{"deep": [{NUL}]}}', f"{{{NUL}: 1}}"])
def test_a_json_column_and_nothing_is_kept(athlete, value):
    body = '{"name": "Block", "activity_type": "running", "start_date": "2026-12-01", "metadata": {"goals": %s}}'
    r = send(athlete, "POST", "/api/plans", body % value)
    assert r.status_code == 422, r.text
    assert athlete.get("/api/plans").json() == []
    # The account goes on as before.
    assert send(athlete, "POST", "/api/plans", body % '"fine"').status_code == 201


def test_a_workout_upload(athlete):
    body = (
        '{"id": "%s", "activityType": %s, "startDate": "2026-12-01T07:00:00Z",'
        ' "endDate": "2026-12-01T07:30:00Z", "data": {"metadata": {"title": %s}}}'
    )
    assert send(athlete, "POST", "/api/workouts", body % (SOME_ID, '"running"', NUL)).status_code == 422
    r = send(athlete, "POST", "/api/workouts", body % (SOME_ID, json.dumps("r" * 101), '"x"'))
    assert r.status_code == 422
    assert "too long" in r.json()["detail"]
    assert athlete.get("/api/workouts").json() == []


def test_a_query_string(athlete):
    assert athlete.get("/api/workouts?activity_type=a%00b").status_code == 422
    assert athlete.get("/api/workouts?activity_type=running").status_code == 200


def test_routes_that_drop_such_characters_still_do(athlete, client_admin):
    r = send(client_admin, "POST", "/api/admin/invites", f'{{"displayName": {NUL}}}')
    assert r.status_code == 201
    assert r.json()["displayName"] == "ab"


def test_the_log_names_the_route_and_not_the_value(athlete, caplog):
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        send(athlete, "POST", "/api/shoes", f'{{"name": "secret{BACKSLASH}u0000"}}')
    assert "POST /api/shoes" in caplog.text
    assert "secret" not in caplog.text


def test_other_failures_stay_a_500():
    class _Original(Exception):
        sqlstate = "22012"  # division by zero: nobody sent that

    error = DataError("SELECT 1/0", {}, _Original())
    with pytest.raises(DataError):
        asyncio.run(unstorable(None, error))
    not_ascii = UnicodeEncodeError("ascii", "é", 0, 1, "ordinal not in range(128)")
    with pytest.raises(UnicodeEncodeError):
        asyncio.run(unencodable(None, not_ascii))


# ── every route ──


def _example(schema, defs, text, path=()):
    """A body for `schema`, with `text(path)` wherever free text or JSON goes."""
    if "$ref" in schema:
        return _example(defs[schema["$ref"].rsplit("/", 1)[-1]], defs, text, path)
    if "anyOf" in schema:
        kinds = [s for s in schema["anyOf"] if s.get("type") != "null"]
        return _example(kinds[0], defs, text, path)
    if "enum" in schema:
        return schema["enum"][0]
    if "const" in schema:
        return schema["const"]
    kind = schema.get("type")
    if "properties" in schema:
        return {k: _example(v, defs, text, (*path, k)) for k, v in schema["properties"].items()}
    if kind == "object":
        return {"key": text((*path, "*"))}
    if kind == "array":
        return [_example(schema.get("items", {}), defs, text, (*path, "[]"))]
    if kind in ("integer", "number"):
        return 1
    if kind == "boolean":
        return False
    fixed = {"uuid": SOME_ID, "date": "2026-12-01", "date-time": "2026-12-01T07:00:00Z"}
    return fixed.get(schema.get("format")) or text(path)


def test_no_route_answers_500_for_text_that_cannot_be_stored(athlete, client_admin):
    """Each free-text spot of each body and query string in turn. Many of these
    are refused for something else first (no such plan), which is fine: what
    may not happen is a 500."""
    client_admin._transport.raise_server_exceptions = False
    spec = app.openapi()
    defs = spec["components"]["schemas"]
    seen = collections.Counter()
    failed = []

    for path, operations in spec["paths"].items():
        client = client_admin if path.startswith("/api/admin/") else athlete
        for method, operation in operations.items():
            url = path
            texts = []
            for p in operation.get("parameters", []):
                if p["in"] == "path":
                    value = _example(p["schema"], defs, lambda _: "2026-12-01")
                    url = url.replace("{%s}" % p["name"], str(value))
                elif p["in"] == "query":
                    _example(p["schema"], defs, lambda _, name=p["name"]: texts.append(name) or "x")
            for name in texts:
                r = client.request(method, f"{url}?{name}=a%00b")
                seen[r.status_code] += 1
                if r.status_code >= 500:
                    failed.append((method, path, f"?{name}"))

            schema = operation.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
            if schema is None:
                continue
            spots = []
            _example(schema, defs, lambda spot: spots.append(spot) or "x")
            for spot in spots:
                body = json.dumps(_example(schema, defs, lambda at, spot=spot: "@here" if at == spot else "running"))
                for value in (NUL, HALF_A_PAIR):
                    app.state.limiter.reset()
                    r = send(client, method, url, body.replace('"@here"', value))
                    seen[r.status_code] += 1
                    if r.status_code >= 500:
                        failed.append((method, path, ".".join(spot)))

    assert not failed
    # The walk reached the statements it is about, and not only refusals ahead of them.
    assert seen[422] > 50
