"""The last week of the daily metrics against the four weeks before it: the
arithmetic (app/metrics_usual.py), then the route with its consent filter."""

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app import local_day
from app.data_consent import ACTIVITY, BODY, DOMAIN_METRIC_FIELDS, NUTRITION, RECOVERY
from app.metrics_usual import METRICS, summarize, windows

TODAY = date(2026, 12, 10)
PATH = "/api/health/metrics/usual"
COACH = {"X-Consent-Scope": "coach"}


def row(days_ago: int, **values):
    return SimpleNamespace(
        date=TODAY - timedelta(days=days_ago), **{m.field: values.get(m.field) for m in METRICS}
    )


def weeks(recent: list[float], before: list[float], field="hrv_sdnn"):
    """Readings from yesterday back, the recent week first and then the weeks before."""
    return [row(1 + i, **{field: v}) for i, v in enumerate(recent)] + [
        row(8 + i, **{field: v}) for i, v in enumerate(before)
    ]


def hrv(rows):
    return summarize(rows, TODAY)["metrics"]["hrv_sdnn"]


def test_the_two_windows_touch_and_leave_today_out():
    recent, usual = windows(TODAY)
    assert recent == (date(2026, 12, 3), date(2026, 12, 9))
    assert usual == (date(2026, 11, 5), date(2026, 12, 2))


def test_a_mean_a_median_and_the_spread():
    m = hrv(weeks([50, 52, 54, 50, 52, 54, 52], [58, 62] * 14))
    assert m == {
        "unit": "ms",
        "status": "ok",
        "recent": {"mean": 52.0, "readings": 7},
        "usual": {"median": 60.0, "spread": 2.0, "low": 58.0, "high": 62.0, "readings": 28},
        "difference": -8.0,
    }


def test_one_wild_night_does_not_move_the_usual():
    assert hrv(weeks([60] * 7, [60] * 27 + [180]))["usual"]["median"] == 60.0


def test_today_and_the_days_before_the_window_count_for_nothing():
    rows = weeks([50] * 7, [60] * 28) + [row(0, hrv_sdnn=999), row(36, hrv_sdnn=999)]
    m = hrv(rows)
    assert (m["recent"], m["usual"]["readings"]) == ({"mean": 50.0, "readings": 7}, 28)


def test_a_recent_day_is_never_part_of_the_usual():
    m = hrv(weeks([10] * 7, []))
    assert m["usual"]["readings"] == 0


@pytest.mark.parametrize(
    ("recent", "before", "mean", "median"),
    [(2, 28, None, 60.0), (3, 6, 50.0, None), (3, 7, 50.0, 60.0), (0, 0, None, None)],
)
def test_too_few_readings_give_a_count_and_no_figure(recent, before, mean, median):
    m = hrv(weeks([50] * recent, [60] * before))
    assert (m["recent"]["mean"], m["usual"]["median"]) == (mean, median)
    assert (m["recent"]["readings"], m["usual"]["readings"]) == (recent, before)
    enough = mean is not None and median is not None
    assert m["status"] == ("ok" if enough else "not_enough_readings")
    assert (m["difference"] is not None) == enough
    if median is None:
        assert (m["usual"]["spread"], m["usual"]["low"], m["usual"]["high"]) == (None, None, None)


def test_what_is_shown_adds_up_after_rounding():
    m = hrv(weeks([50.04, 50.04, 50.06], [60.04, 61.06, 59.98] * 9))
    assert m["difference"] == round(m["recent"]["mean"] - m["usual"]["median"], 1)
    assert m["usual"]["high"] == round(m["usual"]["median"] + m["usual"]["spread"], 1)


def test_it_describes_and_does_not_judge():
    """No score over the metrics together, and no status but whether there
    were enough readings, however far a week is from usual."""
    out = summarize(weeks([5] * 7, [60] * 28), TODAY)
    assert set(out) == {"recent", "usual", "metrics"}
    assert {m["status"] for m in out["metrics"].values()} <= {"ok", "not_enough_readings"}


def test_every_metric_has_a_consent_domain_the_route_asks_for():
    assert {m.field for m in METRICS} <= DOMAIN_METRIC_FIELDS[RECOVERY] | DOMAIN_METRIC_FIELDS[ACTIVITY]


# ── the route ──


@pytest.fixture
def history(client_a, monkeypatch):
    monkeypatch.setattr(local_day, "now", lambda: datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc))
    days = [
        {"date": (TODAY - timedelta(days=n)).isoformat(), "restingHeartRate": 52 if n <= 7 else 50, "steps": 9000 + n}
        for n in range(0, 36)
    ]
    assert client_a.post("/api/health/metrics", json={"metrics": days}).status_code == 200


def test_the_athlete_gets_every_metric(client_a, client_b, history):
    body = client_a.get(PATH).json()
    assert set(body["metrics"]) == {m.field for m in METRICS}
    assert body["timezone"] == "UTC"
    assert body["recent"] == {"start_date": "2026-12-03", "end_date": "2026-12-09", "days": 7, "min_readings": 3}
    assert body["usual"] == {"start_date": "2026-11-05", "end_date": "2026-12-02", "days": 28, "min_readings": 7}
    rhr = body["metrics"]["resting_heart_rate"]
    assert (rhr["recent"]["mean"], rhr["usual"]["median"], rhr["difference"]) == (52.0, 50.0, 2.0)
    assert body["metrics"]["spo2"]["status"] == "not_enough_readings"
    # Somebody else's account has none of it.
    other = client_b.get(PATH).json()["metrics"]
    assert {m["recent"]["readings"] + m["usual"]["readings"] for m in other.values()} == {0}


def test_today_is_the_athletes(client_a, history):
    """At 03:00 UTC it is still the evening before in New York."""
    assert client_a.get(PATH, params={"timezone": "America/New_York"}).json()["recent"]["end_date"] == "2026-12-08"
    client_a.put("/api/me/timezone", json={"timezone": "America/New_York"})
    body = client_a.get(PATH).json()
    assert (body["timezone"], body["recent"]["end_date"]) == ("America/New_York", "2026-12-08")
    # "America" is a folder of the zone database, not a zone.
    for name in ("Mars", "America"):
        assert client_a.get(PATH, params={"timezone": name}).status_code == 400


def test_the_coach_sees_only_what_is_shared(client_a, history):
    def shared(*domains):
        client_a.put("/api/me/data-consent", json={"domains": list(domains)})
        return client_a.get(PATH, headers=COACH)

    assert set(shared(ACTIVITY).json()["metrics"]) == {"steps", "active_energy_burned"}
    recovery = set(shared(RECOVERY).json()["metrics"])
    assert "resting_heart_rate" in recovery and "steps" not in recovery
    # Nothing in this answer belongs to these two.
    assert shared(BODY, NUTRITION).status_code == 403
    # The athlete's own dashboard is not filtered.
    assert set(client_a.get(PATH).json()["metrics"]) == {m.field for m in METRICS}
