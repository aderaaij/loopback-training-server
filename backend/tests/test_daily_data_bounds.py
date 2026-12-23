"""Daily data that cannot be stored or worked out is refused, not a 500.

Health metrics, nutrition and sleep samples: numbers JSON does not have but
its parser reads, counts past what the column holds, and days at the ends of
the calendar.
"""

import json

import pytest

METRICS = "/api/health/metrics"
NUTRITION = "/api/nutrition"
SUMMARY = "/api/nutrition/summary"
SAMPLES = "/api/health/sleep/samples"
REDERIVE = "/api/health/sleep/rederive"
DAY = "2026-07-01"


def post(client, path, body):
    # Written here and not by the client, which refuses to send NaN.
    raw = json.dumps(body)
    return client.post(path, content=raw, headers={"Content-Type": "application/json"})


@pytest.mark.parametrize("number", [float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize(
    "path, key, field",
    [
        (METRICS, "metrics", lambda n: {"weight": n}),
        (METRICS, "metrics", lambda n: {"sleep_stages": {"rem": n}}),
        (NUTRITION, "days", lambda n: {"energy_kcal": n}),
        (NUTRITION, "days", lambda n: {"micros": {"iron_mg": n}}),
    ],
    ids=["weight", "sleep stage", "energy", "micros"],
)
def test_a_number_json_does_not_have_is_refused(client_a, path, key, field, number):
    r = post(client_a, path, {key: [{"date": DAY, **field(number)}]})
    assert r.status_code == 422, r.text
    assert client_a.get(path, params={"start_date": DAY}).json() == []


@pytest.mark.parametrize(
    "path, key, field", [(METRICS, "metrics", "steps"), (NUTRITION, "days", "entry_count")]
)
def test_a_count_past_what_the_column_holds_is_refused(client_a, path, key, field):
    assert post(client_a, path, {key: [{"date": DAY, field: 2**31}]}).status_code == 422
    assert post(client_a, path, {key: [{"date": DAY, field: 2**31 - 1}]}).status_code == 200
    assert client_a.get(path, params={"start_date": DAY}).json()[0][field] == 2**31 - 1


@pytest.mark.parametrize("period", ["week", "month"])
@pytest.mark.parametrize("start, end", [("0001-01-01", "0001-01-10"), (DAY, "9999-12-31"), ("0001-01-01", None)])
def test_a_summary_at_the_ends_of_the_calendar_is_refused(client_a, period, start, end):
    params = {"start_date": start, "period": period, **({"end_date": end} if end else {})}
    assert client_a.get(SUMMARY, params=params).status_code == 400


def test_sleep_at_the_ends_of_the_calendar_is_refused(client_a):
    for start, end in (
        ("0001-01-01T01:00:00Z", "0001-01-01T05:00:00Z"),
        ("9999-12-31T01:00:00Z", "9999-12-31T05:00:00Z"),
    ):
        sample = {"start": start, "end": end, "stage": "core", "source": "watch"}
        r = client_a.post(SAMPLES, json={"timezone": "America/New_York", "samples": [sample]})
        assert r.status_code == 422, r.text
    body = {"timezone": "UTC", "start_date": "0001-01-01", "end_date": "0001-01-02"}
    assert client_a.post(REDERIVE, json=body).status_code == 422
    assert client_a.get(SAMPLES, params={"start_date": DAY, "end_date": "9999-12-31"}).status_code == 400


def test_a_zone_name_too_long_to_be_a_file_is_an_unknown_zone(client_a):
    name = "a" * 300
    sample = {"start": f"{DAY}T01:00:00Z", "end": f"{DAY}T05:00:00Z", "stage": "core", "source": "watch"}
    assert client_a.post(SAMPLES, json={"timezone": name, "samples": [sample]}).status_code == 422
    assert client_a.get(SUMMARY, params={"start_date": DAY, "timezone": name}).status_code == 400
    assert client_a.get("/api/workouts/load", params={"timezone": name}).status_code == 400


def test_rederiving_more_days_than_a_statement_has_parameters(client_a):
    """Two centuries of days, one of them a night on record. Each day was a
    parameter of its own, and Postgres takes 65,535."""
    sample = {"start": f"{DAY}T01:00:00Z", "end": f"{DAY}T05:00:00Z", "stage": "core", "source": "watch"}
    client_a.post(SAMPLES, json={"timezone": "UTC", "samples": [sample]})
    # Read in Tokyo that sleep ran past noon, so two days hold a part of it.
    r = client_a.post(REDERIVE, json={"timezone": "Asia/Tokyo", "start_date": "1800-01-01", "end_date": "2026-12-31"})
    assert r.status_code == 200
    assert r.json()["days_updated"] == [DAY, "2026-07-02"]
