"""A request that fails validation gets a 422, whatever is in it.

FastAPI's 422 quotes the refused input back. Input that cannot be written
as JSON in UTF-8 (half a surrogate pair, NaN, bytes that are not UTF-8) made
that answer fail while it was written, and the caller got a 500. See
app/request_errors.py.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.request_errors import writable

LOGIN = "/api/auth/login"
JSON = {"Content-Type": "application/json"}


def post(path: str, raw: bytes, headers: dict | None = None, client: TestClient | None = None):
    return (client or TestClient(app)).post(path, content=raw, headers=JSON if headers is None else headers)


def test_an_ordinary_422_is_what_it_always_was():
    r = post(LOGIN, b'{"username": "x"}')
    assert r.status_code == 422
    assert r.content == (
        b'{"detail":[{"type":"missing","loc":["body","password"],"msg":"Field required","input":{"username":"x"}}]}'
    )


def test_a_whole_character_outside_the_basic_plane_is_quoted_as_it_is():
    # Both halves of a pair, written as escapes: one character once parsed.
    r = post(LOGIN, b'{"username": "\\ud83d\\ude00 ok"}')
    assert r.status_code == 422
    assert r.json()["detail"][0]["input"] == {"username": "\U0001f600 ok"}


@pytest.mark.parametrize(
    "raw, quoted",
    [
        # Half a surrogate pair, next to a missing field.
        (b'{"username": "a\\ud800b"}', {"username": "a�b"}),
        (b'{"username": "\\udfff"}', {"username": "�"}),
        # As a key, and nested.
        (b'{"\\ud83d": 1}', {"�": 1}),
        (b'{"other": {"a": ["x", {"\\udc00": "\\ud800\\ud800"}]}}', {"other": {"a": ["x", {"�": "��"}]}}),
        # Numbers json.loads reads and JSON cannot write.
        (b'{"username": NaN}', {"username": "nan"}),
        (b'{"username": Infinity}', {"username": "inf"}),
        (b'{"username": -Infinity}', {"username": "-inf"}),
        (b'{"username": 1e999}', {"username": "inf"}),
    ],
)
def test_input_that_cannot_be_written_back_is_still_a_422(raw, quoted):
    r = post(LOGIN, raw)
    assert r.status_code == 422, r.text
    missing = [e for e in r.json()["detail"] if e["type"] == "missing"]
    assert missing, r.text
    # The same shape as any 422: clients read `loc` and `msg`.
    assert set(missing[0]) == {"type", "loc", "msg", "input"}
    assert missing[0]["input"] == quoted


def test_a_mistyped_field_holding_such_text_is_a_422():
    r = post(LOGIN, b'{"username": "a", "password": ["\\udfff"]}')
    assert r.status_code == 422, r.text
    (error,) = r.json()["detail"]
    assert error["loc"] == ["body", "password"]
    assert error["input"] == ["�"]


@pytest.mark.parametrize("headers", [{"Content-Type": "text/plain"}, {}])
def test_a_body_that_is_not_utf8_and_not_sent_as_json_is_a_422(headers):
    r = post(LOGIN, b"\xff\xfe\x00\x01", headers)
    assert r.status_code == 422, r.text
    (error,) = r.json()["detail"]
    assert error["loc"] == ["body"]
    assert error["input"] == "��\x00\x01"


@pytest.mark.parametrize(
    "path",
    ["/api/auth/setup", "/api/auth/pairing/redeem", "/api/auth/invite/check", "/api/auth/invite/accept"],
)
def test_the_other_routes_that_take_no_token(path):
    r = post(path, b'{"\\ud800": "\\ud800"}')
    assert r.status_code == 422, r.text


def test_a_route_that_takes_a_token(client_a):
    r = post("/api/plan-notes", b'{"summary": "\\ud800"}', client=client_a)
    assert r.status_code == 422, r.text
    assert ("body", "kind") in {tuple(e["loc"]) for e in r.json()["detail"]}

    r = post(
        "/api/workouts",
        b'{"id": "00000000-0000-4000-8000-000000000001", "activityType": "running",'
        b' "startDate": "2026-12-01T07:00:00Z", "endDate": "2026-12-01T07:30:00Z", "effortScore": NaN}',
        client=client_a,
    )
    assert r.status_code == 422, r.text
    assert r.json()["detail"][0]["loc"] == ["body", "effortScore"]


def test_what_can_be_written_is_left_alone():
    value = {"a": [1, 2.5, None, True, "text \U0001f600", ("x", 0.0)], "b": {"c": -1e300}}
    assert writable(value) == {"a": [1, 2.5, None, True, "text \U0001f600", ["x", 0.0]], "b": {"c": -1e300}}
