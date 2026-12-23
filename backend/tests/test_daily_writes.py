"""Two uploads of the same athlete's days at the same time (app/daily_writes.py).

Each test holds one upload open in the middle of its transaction and sends the
other, so what used to depend on timing happens every time.
"""

import threading
from datetime import date, timedelta

import pytest
from sqlalchemy import event, text

METRICS = "/api/health/metrics"
NUTRITION = "/api/nutrition"
SAMPLES = "/api/health/sleep/samples"


def together(engine, first, second, pause_after):
    """Run two requests at once. Each stops after its first statement that
    starts with `pause_after`, until the other has got as far or is waiting
    for a lock."""
    here = threading.local()
    reached = threading.Barrier(2)

    def hold(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith(pause_after) and not getattr(here, "held", False):
            here.held = True
            try:
                reached.wait(timeout=1)
            except threading.BrokenBarrierError:
                pass  # the other one is waiting for this one: that is the fix

    answers = {}

    def run(name, request):
        try:
            answers[name] = request().status_code
        except Exception as exc:  # the test client raises what would be a 500
            answers[name] = exc

    event.listen(engine, "after_cursor_execute", hold)
    try:
        threads = [
            threading.Thread(target=run, args=("first", first)),
            threading.Thread(target=run, args=("second", second)),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)
    finally:
        event.remove(engine, "after_cursor_execute", hold)
    return answers


@pytest.mark.parametrize(
    "path, key, field, table",
    [(METRICS, "metrics", "steps", "daily_health_metrics"), (NUTRITION, "days", "energy_kcal", "daily_nutrition")],
)
def test_the_same_days_in_another_order_do_not_deadlock(client_a, engine, path, key, field, table):
    days = ["2026-07-01", "2026-07-02"]
    answers = together(
        engine,
        lambda: client_a.post(path, json={key: [{"date": d, field: 100} for d in days]}),
        lambda: client_a.post(path, json={key: [{"date": d, field: 100} for d in reversed(days)]}),
        pause_after=f"INSERT INTO {table}",
    )
    assert answers == {"first": 200, "second": 200}
    assert len(client_a.get(path, params={"start_date": "2026-07-01"}).json()) == 2


def test_a_night_sent_in_two_halves_at_once_is_whole(client_a, engine):
    def half(start, end):
        return {
            "timezone": "UTC",
            "samples": [{"start": start, "end": end, "stage": "core", "source": "com.apple.health.watch"}],
        }

    answers = together(
        engine,
        lambda: client_a.post(SAMPLES, json=half("2026-07-01T22:00:00Z", "2026-07-02T02:00:00Z")),
        lambda: client_a.post(SAMPLES, json=half("2026-07-02T02:00:00Z", "2026-07-02T06:00:00Z")),
        pause_after="INSERT INTO sleep_samples",
    )
    assert answers == {"first": 200, "second": 200}
    [night] = client_a.get(METRICS, params={"start_date": "2026-07-01"}).json()
    assert night["date"] == "2026-07-02"
    assert night["sleep_duration"] == 8 * 3600


def test_another_athletes_upload_does_not_wait(client_a, user_b, engine):
    """The lock is on the athlete's own row."""
    with engine.begin() as other:
        other.execute(text("SELECT id FROM users WHERE id = :id FOR NO KEY UPDATE"), {"id": user_b[0]})
        r = client_a.post(METRICS, json={"metrics": [{"date": "2026-07-01", "steps": 1}]})
        assert r.status_code == 200
