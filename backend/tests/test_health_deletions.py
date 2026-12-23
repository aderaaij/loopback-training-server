"""What was deleted in Apple Health goes from the server too: `deleted` on the
sleep samples and `clear` on a day of metrics."""

from datetime import date

import pytest
from sqlalchemy import select

from app.models.health_metrics import DailyHealthMetrics
from tests.test_sleep_samples import BASE, METRICS, TZ, get_day, iso, night_payload, sample

COUCH = sample(iso(1, 20, 0), iso(1, 21, 30), "core")
NIGHT = "2026-07-02"


def send(client, samples=(), deleted=None) -> dict:
    body = {"timezone": TZ, "samples": list(samples)}
    if deleted is not None:
        body["deleted"] = deleted
    r = client.post(f"{BASE}/samples", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def stored(client) -> int:
    return len(client.get(f"{BASE}/samples?start_date=2026-06-25").json())


def post_day(client, **day) -> dict:
    r = client.post(METRICS, json={"metrics": [{"date": NIGHT, **day}]})
    assert r.status_code == 200, r.text
    return r.json()


# Sleep


def test_a_deleted_sample_leaves_the_night(client_a):
    night = night_payload()["samples"]
    assert send(client_a, [*night, COUCH])["deleted"] == 0
    assert get_day(client_a, NIGHT)["sleep_duration"] == 35400

    assert send(client_a, deleted=[COUCH]) == {
        "received": 0, "stored": 0, "deleted": 1, "days_updated": [NIGHT],
    }
    assert get_day(client_a, NIGHT)["sleep_duration"] == 30000
    # Said again, it changes nothing.
    assert send(client_a, deleted=[COUCH]) == {"received": 0, "stored": 0, "deleted": 0, "days_updated": []}


def test_a_night_is_rewritten_in_one_request(client_a):
    send(client_a, [sample(iso(1, 23), iso(2, 7), "unspecified")])
    r = send(
        client_a,
        [sample(iso(1, 23, 30), iso(2, 6, 30), "unspecified")],
        deleted=[sample(iso(1, 23), iso(2, 7), "unspecified")],
    )
    assert (r["stored"], r["deleted"]) == (1, 1)
    assert get_day(client_a, NIGHT)["sleep_duration"] == 7 * 3600


@pytest.mark.parametrize("change", [
    {"start": iso(1, 20, 1)}, {"end": iso(1, 21, 31)}, {"stage": "rem"}, {"source": "com.example.other"},
])
def test_only_the_very_same_sample_goes(client_a, change):
    send(client_a, [COUCH])
    assert send(client_a, deleted=[{**COUCH, **change}])["deleted"] == 0
    assert stored(client_a) == 1
    assert get_day(client_a, NIGHT)["sleep_duration"] == 5400


def test_the_same_instant_in_another_offset_is_the_same_sample(client_a):
    send(client_a, [COUCH])
    utc = {**COUCH, "start": "2026-07-01T18:00:00Z", "end": "2026-07-01T19:30:00Z"}
    assert send(client_a, [utc], deleted=[COUCH])["deleted"] == 0  # in both lists: it stays
    assert send(client_a, deleted=[utc])["deleted"] == 1


def test_a_night_whose_samples_are_all_gone_has_no_sleep(client_a, user_a, session_factory):
    night = night_payload()["samples"]
    send(client_a, night)
    post_day(client_a, steps=5000)
    r = send(client_a, deleted=night)
    assert r["deleted"] == 5 and r["days_updated"] == [NIGHT]
    day = get_day(client_a, NIGHT)
    assert day["sleep_duration"] is None and day["sleep_stages"] is None
    assert day["steps"] == 5000
    # Null for the database too, not JSON's null, which `IS NOT NULL` counts.
    with session_factory() as db:
        assert db.scalar(
            select(DailyHealthMetrics.sleep_stages.is_(None)).where(
                DailyHealthMetrics.user_id == user_a[0], DailyHealthMetrics.date == date(2026, 7, 2)
            )
        )


def test_time_in_bed_alone_does_not_keep_a_night(client_a):
    bed = sample(iso(1, 22), iso(2, 7), "in_bed")
    send(client_a, [COUCH, bed])
    send(client_a, deleted=[COUCH])
    assert get_day(client_a, NIGHT)["sleep_duration"] is None


def test_what_was_not_removed_here_erases_nothing(client_a):
    # A total from an old app build, and samples of another night.
    post_day(client_a, sleep_duration=25000)
    bed = sample(iso(1, 22), iso(2, 7), "in_bed")
    send(client_a, [bed, sample(iso(5, 23), iso(6, 7), "core")])

    assert send(client_a, deleted=[COUCH])["days_updated"] == []  # never stored
    assert send(client_a, deleted=[bed])["deleted"] == 1  # never counted as sleep
    client_a.post(
        f"{BASE}/rederive", json={"start_date": "2026-07-01", "end_date": "2026-07-03", "timezone": TZ}
    )
    assert get_day(client_a, NIGHT)["sleep_duration"] == 25000


def test_old_daily_totals_count_again_after_the_last_sample(client_a):
    send(client_a, [COUCH])
    post_day(client_a, sleep_duration=999)
    assert get_day(client_a, NIGHT)["sleep_duration"] == 5400
    send(client_a, deleted=[COUCH])
    post_day(client_a, sleep_duration=999)
    assert get_day(client_a, NIGHT)["sleep_duration"] == 999
    # And the next sample takes over again.
    send(client_a, [COUCH])
    assert get_day(client_a, NIGHT)["sleep_duration"] == 5400


def test_another_athletes_sample_stays(client_a, client_b):
    send(client_a, [COUCH])
    assert send(client_b, deleted=[COUCH])["deleted"] == 0
    assert stored(client_a) == 1


def test_many_at_once(client_a):
    many = [sample(iso(1, h, m), iso(1, h, m + 1), "core", f"app.{s}")
            for s in range(10) for h in range(13, 23) for m in range(59)]
    assert send(client_a, many)["stored"] == 5900
    assert send(client_a, deleted=many)["deleted"] == 5900
    assert stored(client_a) == 0


def test_nothing_to_store_and_nothing_to_delete_is_refused(client_a):
    for extra in ({}, {"deleted": []}, {"deleted": None}):
        r = client_a.post(f"{BASE}/samples", json={"timezone": TZ, "samples": [], **extra})
        assert r.status_code == 422
        # The answer it always was.
        error = r.json()["detail"][0]
        assert (error["type"], error["loc"]) == ("too_short", ["body", "samples"])
    bad = {**COUCH, "stage": "snoring"}
    for body in ({"samples": [], "deleted": [bad]}, {"deleted": [COUCH]}, {"samples": [], "deleted": [COUCH] * 20001}):
        assert client_a.post(f"{BASE}/samples", json={"timezone": TZ, **body}).status_code == 422


# Daily metrics


def test_a_cleared_value_goes_and_the_rest_stays(client_a):
    post_day(client_a, weight=95, bodyFatPercentage=20, steps=5000)
    assert post_day(client_a, clear=["weight", "vo2_max"]) == {"upserted": 1, "cleared": 1}
    day = get_day(client_a, NIGHT)
    assert (day["weight"], day["body_fat_percentage"], day["steps"]) == (None, 20, 5000)

    # Again: nothing held a value, so the row is left as it is.
    assert post_day(client_a, clear=["weight"])["cleared"] == 0
    assert get_day(client_a, NIGHT)["updated_at"] == day["updated_at"]


def test_clearing_next_to_a_new_value(client_a):
    post_day(client_a, weight=95, vo2Max=40)
    assert post_day(client_a, weight=70, clear=["vo2_max", "vo2_max"])["cleared"] == 1
    day = get_day(client_a, NIGHT)
    assert (day["weight"], day["vo2_max"]) == (70, None)


def test_clearing_a_day_that_is_not_there_makes_no_row(client_a):
    assert post_day(client_a, clear=["weight"])["cleared"] == 0
    assert get_day(client_a, NIGHT) is None


def test_without_clear_a_day_is_stored_as_before(client_a):
    post_day(client_a, weight=95)
    assert post_day(client_a) == {"upserted": 1, "cleared": 0}
    assert post_day(client_a, weight=None, clear=[]) == {"upserted": 1, "cleared": 0}
    assert get_day(client_a, NIGHT)["weight"] == 95


@pytest.mark.parametrize("day", [
    {"clear": ["wieght"]}, {"clear": ["bodyFatPercentage"]}, {"clear": ["date"]}, {"clear": ["clear"]},
    {"clear": ["sleep_duration"]}, {"clear": ["sleep_stages"]}, {"clear": ["id"]},
    {"weight": 70, "clear": ["weight"]}, {"bodyFatPercentage": 20, "clear": ["body_fat_percentage"]},
])
def test_a_clear_that_cannot_be_meant_is_refused(client_a, day):
    r = client_a.post(METRICS, json={"metrics": [{"date": NIGHT, **day}]})
    assert r.status_code == 422


def test_another_athletes_value_stays(client_a, client_b):
    post_day(client_a, weight=95)
    assert post_day(client_b, clear=["weight"])["cleared"] == 0
    assert get_day(client_a, NIGHT)["weight"] == 95
