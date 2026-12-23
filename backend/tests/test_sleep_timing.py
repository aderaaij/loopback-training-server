"""When the athlete slept: the arithmetic (app/sleep_timing.py), then the
route."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app import local_day
from app.data_consent import ACTIVITY, RECOVERY
from app.sleep_merge import Sample, derive_night
from app.sleep_timing import nights, sleeps_in, typical, usual_clock_time

TZ = ZoneInfo("Europe/Lisbon")
WATCH = "com.apple.health.watch"
PHONE = "com.apple.health.iphone"
PATH = "/api/health/sleep/nights"
UPLOAD = "/api/health/sleep/samples"
LATER = datetime(2027, 1, 1, tzinfo=timezone.utc)


def at(day: date, hour: int, minute: int = 0, tz=TZ) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=tz)


def night(day: date, tz=TZ) -> list[Sample]:
    """Asleep 23:10, awake 02:00 to 02:15 and 05:00 to 05:05, up at 07:00."""
    eve = day - timedelta(days=1)
    edges = [
        (at(eve, 23, 10, tz), at(day, 2, 0, tz), "core"),
        (at(day, 2, 0, tz), at(day, 2, 15, tz), "awake"),
        (at(day, 2, 15, tz), at(day, 5, 0, tz), "deep"),
        (at(day, 5, 0, tz), at(day, 5, 5, tz), "awake"),
        (at(day, 5, 5, tz), at(day, 7, 0, tz), "rem"),
    ]
    return [Sample(a, b, stage, WATCH) for a, b, stage in edges]


D = date(2026, 12, 10)
EVE = D - timedelta(days=1)


def one(samples, day=D, tz=TZ, now=LATER):
    (row,) = nights(samples, day, day, tz, now)
    return row


def clock(moment: datetime) -> str:
    return moment.strftime("%m-%d %H:%M")


# ── one night ──


def test_a_night_has_a_start_an_end_and_its_awakenings():
    row = one(night(D))
    assert (clock(row["fell_asleep"]), clock(row["woke_up"])) == ("12-09 23:10", "12-10 07:00")
    assert row["awakenings"] == 2
    assert row["awake_seconds"] == 20 * 60
    assert row["asleep_seconds"] == (7 * 60 + 50 - 20) * 60
    assert (row["unrecorded_seconds"], row["other_sleep_seconds"], row["counted"]) == (0, 0, True)


def test_time_asleep_is_the_daily_total():
    duration, stages = derive_night(night(D), D, TZ)
    row = one(night(D))
    assert (row["asleep_seconds"], row["awake_seconds"]) == (duration, stages["awake"])


def test_a_second_source_changes_nothing_inside_the_night():
    overlay = Sample(at(EVE, 23, 10), at(D, 7), "unspecified", PHONE)
    assert one([*night(D), overlay]) == one(night(D))
    assert one(night(D) + night(D)) == one(night(D))


def test_an_app_that_guesses_does_not_move_the_night():
    """It took sitting still for sleep: an hour in the evening, and from two
    hours before the athlete fell asleep. The watch followed the night."""
    guesses = [
        Sample(at(EVE, 18, 25), at(EVE, 19, 25), "unspecified", "a.sleep.app"),
        Sample(at(EVE, 21, 0), at(D, 8, 30), "unspecified", "a.sleep.app"),
    ]
    assert nights(night(D) + guesses, EVE, D, TZ, LATER) == nights(night(D), EVE, D, TZ, LATER)
    # Without the watch it is all there is.
    alone = one(guesses)
    assert (clock(alone["fell_asleep"]), clock(alone["woke_up"])) == ("12-09 21:00", "12-10 08:30")


def test_lying_awake_and_being_in_bed_are_not_part_of_it():
    extra = [
        Sample(at(EVE, 22, 0), at(D, 8), "in_bed", PHONE),
        Sample(at(EVE, 22, 30), at(EVE, 23, 10), "awake", WATCH),
        Sample(at(D, 7), at(D, 7, 20), "awake", WATCH),
    ]
    assert one(night(D) + extra) == one(night(D))
    assert sleeps_in(extra) == []


def test_one_awake_stretch_seen_by_two_sources_is_one_awakening():
    samples = night(D) + [Sample(at(D, 1, 50), at(D, 2, 10), "awake", "a.sleep.app")]
    assert one(samples)["awakenings"] == 2


def test_being_awake_for_long_does_not_end_the_night_and_a_hole_does():
    def broken(middle):
        return [
            Sample(at(EVE, 23, 0), at(D, 2, 0), "core", WATCH),
            *middle,
            Sample(at(D, 4, 0), at(D, 8, 0), "core", WATCH),
        ]

    whole = one(broken([Sample(at(D, 2, 0), at(D, 4, 0), "awake", WATCH)]))
    assert (clock(whole["fell_asleep"]), whole["awakenings"], whole["other_sleep_seconds"]) == ("12-09 23:00", 1, 0)
    # Nobody knows what happened in between: the longer part is the main sleep.
    parts = one(broken([]))
    assert (clock(parts["fell_asleep"]), parts["other_sleep_seconds"]) == ("12-10 04:00", 3 * 3600)


def test_a_short_hole_stays_in_the_night_and_is_named():
    samples = [
        Sample(at(EVE, 23, 0), at(D, 2, 0), "core", WATCH),
        Sample(at(D, 2, 40), at(D, 7, 0), "core", WATCH),
    ]
    row = one(samples)
    assert (row["unrecorded_seconds"], row["awakenings"]) == (40 * 60, 0)
    span = (row["woke_up"] - row["fell_asleep"]).total_seconds()
    assert span == row["asleep_seconds"] + row["awake_seconds"] + row["unrecorded_seconds"]


def test_a_doze_on_the_sofa_is_not_when_the_night_began():
    """It belongs to the day it was on, next to that day's own night."""
    samples = [*night(EVE), Sample(at(EVE, 20, 30), at(EVE, 21, 15), "core", WATCH), *night(D)]
    today, before = nights(samples, EVE, D, TZ, LATER)
    assert (clock(today["fell_asleep"]), today["other_sleep_seconds"]) == ("12-09 23:10", 0)
    assert (clock(before["fell_asleep"]), before["other_sleep_seconds"]) == ("12-08 23:10", 45 * 60)


def test_sleeping_after_a_night_shift_is_on_the_day_itself():
    """Its middle can fall on either side of noon; its date does not move."""
    for start, end in ((8, 15), (9, 16)):
        row = one([Sample(at(D, start), at(D, end), "core", WATCH)])
        assert (row["date"], row["counted"]) == (D, True)


def test_a_sleep_past_noon_is_not_cut_there():
    row = one([Sample(at(D, 5, 0), at(D, 12, 30), "core", WATCH)])
    assert (clock(row["fell_asleep"]), clock(row["woke_up"])) == ("12-10 05:00", "12-10 12:30")


def test_what_does_not_count_is_still_listed():
    nap = one([Sample(at(D, 6, 0), at(D, 8, 0), "core", WATCH)])
    assert nap["counted"] is False
    # Half a night, sent while the athlete was still asleep.
    assert one(night(D), now=at(D, 7, 30))["counted"] is False
    assert one(night(D), now=at(D, 12, 0))["counted"] is True


# ── the clock ──


def test_times_around_midnight_average_to_midnight():
    assert usual_clock_time([23 * 60 + 50, 10])[0] % 1440 == pytest.approx(0, abs=1e-6)
    middle, spread = usual_clock_time([23 * 60 + 50, 10, 0])
    assert min(middle, 1440 - middle) == pytest.approx(0, abs=1e-6)
    assert spread == pytest.approx(8.165, abs=0.01)


def test_times_around_noon_do_too():
    """Somebody who sleeps after a night shift wakes up around noon, where a
    fixed cut at noon would tear the times apart."""
    middle, spread = usual_clock_time([11 * 60 + 40, 12 * 60 + 20, 12 * 60])
    assert middle == pytest.approx(720)
    assert spread < 20


def test_the_usual_times_and_how_far_they_vary():
    rows = nights([s for i in range(6) for s in night(D - timedelta(days=i))], D - timedelta(days=9), D, TZ, LATER)
    out = typical(rows)
    assert out == {
        "status": "ok",
        "nights": 6,
        "min_nights": 5,
        "fell_asleep": "23:10",
        "fell_asleep_spread_minutes": 0,
        "woke_up": "07:00",
        "woke_up_spread_minutes": 0,
    }


def test_too_few_nights_give_no_usual_times():
    rows = nights([s for i in range(4) for s in night(D - timedelta(days=i))], D - timedelta(days=9), D, TZ, LATER)
    out = typical(rows)
    assert (out["status"], out["nights"], out["fell_asleep"]) == ("not_enough_nights", 4, None)


@pytest.mark.parametrize(("day", "slept_hours"), [(date(2026, 3, 29), 6.5), (date(2026, 10, 25), 8.5)])
def test_a_night_on_which_the_clocks_change_keeps_its_clock_times(day, slept_hours):
    """Lisbon's clocks move at 01:00. The alarm still went at 07:00, and the
    time asleep is an hour shorter or longer."""
    days = [day + timedelta(days=i) for i in range(-3, 4)]
    samples = [Sample(at(d - timedelta(days=1), 23, 30), at(d, 7, 0), "core", WATCH) for d in days]
    rows = nights(samples, days[0], days[-1], TZ, LATER)
    changed = next(r for r in rows if r["date"] == day)
    assert changed["asleep_seconds"] == slept_hours * 3600
    out = typical(rows)
    assert (out["fell_asleep"], out["woke_up"]) == ("23:30", "07:00")
    assert (out["fell_asleep_spread_minutes"], out["woke_up_spread_minutes"]) == (0, 0)


# ── the route ──


@pytest.fixture
def slept(client_a, monkeypatch):
    monkeypatch.setattr(local_day, "now", lambda: at(D, 13, 0))
    samples = [
        {"start": s.start.isoformat(), "end": s.end.isoformat(), "stage": s.stage, "source": s.source}
        for i in range(6)
        for s in night(D - timedelta(days=i))
    ]
    client_a.put("/api/me/timezone", json={"timezone": "Europe/Lisbon"})
    r = client_a.post(UPLOAD, json={"timezone": "Europe/Lisbon", "samples": samples})
    assert r.status_code == 200


def test_the_route_lists_nights_newest_first(client_a, client_b, slept):
    body = client_a.get(PATH).json()
    assert (body["start_date"], body["end_date"]) == ("2026-11-13", "2026-12-10")
    assert (body["timezone"], body["timezone_is_athletes"]) == ("Europe/Lisbon", True)
    assert [n["date"] for n in body["nights"]][:2] == ["2026-12-10", "2026-12-09"]
    assert len(body["nights"]) == 6
    assert body["nights"][0]["fell_asleep"] == "2026-12-09T23:10:00Z"
    assert (body["typical"]["fell_asleep"], body["typical"]["woke_up"]) == ("23:10", "07:00")
    assert client_b.get(PATH).json()["nights"] == []


def test_the_window_holds_whole_nights(client_a, slept):
    body = client_a.get(PATH, params={"start_date": "2026-12-08", "end_date": "2026-12-08"}).json()
    (row,) = body["nights"]
    assert (row["date"], row["asleep_seconds"]) == ("2026-12-08", 27000)


def test_a_night_is_read_where_it_was_slept(client_a, slept):
    """The nights just before the upload are known to be of Lisbon; the older
    ones are not, and follow the zone the request names."""
    body = client_a.get(PATH, params={"timezone": "Asia/Tokyo"}).json()
    assert body["timezone_is_athletes"] is False
    first, last = body["nights"][0], body["nights"][-1]
    assert (first["time_zone"], first["fell_asleep"]) == ("Europe/Lisbon", "2026-12-09T23:10:00Z")
    assert (last["time_zone"], last["fell_asleep"][10:]) == ("Asia/Tokyo", "T08:10:00+09:00")


def test_a_night_on_a_trip(client_a, monkeypatch):
    """Woken at 07:00 in Tokyo, when it is still the evening before in Lisbon."""
    tokyo = ZoneInfo("Asia/Tokyo")
    asleep, awake = datetime(2026, 12, 9, 23, tzinfo=tokyo), datetime(2026, 12, 10, 7, tzinfo=tokyo)
    monkeypatch.setattr(local_day, "now", lambda: awake + timedelta(hours=1))
    client_a.put("/api/me/timezone", json={"timezone": "Europe/Lisbon"})
    sent = {"start": asleep.isoformat(), "end": awake.isoformat(), "stage": "core", "source": WATCH}
    assert client_a.post(UPLOAD, json={"timezone": "Asia/Tokyo", "samples": [sent]}).status_code == 200

    body = client_a.get(PATH).json()
    (row,) = body["nights"]
    assert (row["date"], row["time_zone"]) == ("2026-12-10", "Asia/Tokyo")
    assert (row["fell_asleep"], row["woke_up"]) == ("2026-12-09T23:00:00+09:00", "2026-12-10T07:00:00+09:00")
    assert (body["timezone"], body["end_date"]) == ("Europe/Lisbon", "2026-12-10")

    # Sent again from home, it is still the night in Tokyo.
    r = client_a.post(UPLOAD, json={"timezone": "Europe/Lisbon", "samples": [sent]})
    assert r.json()["stored"] == 0
    assert client_a.get(PATH).json()["nights"][0]["time_zone"] == "Asia/Tokyo"
    # And deleted by what it is, not by where.
    r = client_a.post(UPLOAD, json={"timezone": "Europe/Lisbon", "samples": [], "deleted": [sent]})
    assert r.json()["deleted"] == 1


def test_a_history_sent_on_a_trip_is_not_taken_for_nights_there(client_a, monkeypatch):
    monkeypatch.setattr(local_day, "now", lambda: at(D, 13, 0) + timedelta(days=30))
    client_a.put("/api/me/timezone", json={"timezone": "Europe/Lisbon"})
    samples = [
        {"start": s.start.isoformat(), "end": s.end.isoformat(), "stage": s.stage, "source": s.source}
        for s in night(D)
    ]
    client_a.post(UPLOAD, json={"timezone": "Asia/Tokyo", "samples": samples})
    body = client_a.get(PATH, params={"start_date": D.isoformat()}).json()
    assert [n["time_zone"] for n in body["nights"]] == ["Europe/Lisbon"]


def test_without_a_zone_it_says_so(client_a, slept):
    client_a.put("/api/me/timezone", json={"timezone": None})
    body = client_a.get(PATH).json()
    assert (body["timezone"], body["timezone_is_athletes"]) == ("UTC", False)


def test_the_coach_needs_recovery(client_a, slept):
    coach = {"X-Consent-Scope": "coach"}
    client_a.put("/api/me/data-consent", json={"domains": [ACTIVITY]})
    assert client_a.get(PATH, headers=coach).status_code == 403
    assert client_a.get(PATH).status_code == 200
    client_a.put("/api/me/data-consent", json={"domains": [RECOVERY]})
    assert len(client_a.get(PATH, headers=coach).json()["nights"]) == 6


@pytest.mark.parametrize(
    "params",
    [
        {"timezone": "Mars"},
        {"timezone": "America"},
        {"start_date": "2026-12-09", "end_date": "2026-12-01"},
        {"start_date": "2025-01-01"},
        {"start_date": "0001-01-01", "end_date": "0001-01-02"},
        {"end_date": "0001-01-02"},
    ],
)
def test_a_window_or_zone_that_makes_no_sense_is_refused(client_a, params):
    assert client_a.get(PATH, params=params).status_code == 400


def _slept(day: int, name: str) -> dict:
    tz = ZoneInfo(name)
    start, end = datetime(2026, 12, day - 1, 23, tzinfo=tz), datetime(2026, 12, day, 6, 30, tzinfo=tz)
    return {"start": start.isoformat(), "end": end.isoformat(), "stage": "core", "source": WATCH}


def test_nights_at_home_first_sent_after_landing(client_a, monkeypatch):
    """Two nights in Lisbon, sent from Los Angeles in the afternoon of the
    second: too long ago to have been slept there. The next one was."""
    la = "America/Los_Angeles"

    def sent(at_, zone_, *samples):
        monkeypatch.setattr(local_day, "now", lambda: at_)
        r = client_a.post(UPLOAD, json={"timezone": zone_, "samples": list(samples)})
        assert r.status_code == 200, r.text

    client_a.put("/api/me/timezone", json={"timezone": "Europe/Lisbon"})
    sent(datetime(2026, 12, 8, 8, tzinfo=timezone.utc), "Europe/Lisbon", _slept(8, "Europe/Lisbon"))
    landed = datetime(2026, 12, 10, 21, tzinfo=timezone.utc)
    sent(landed, la, _slept(9, "Europe/Lisbon"), _slept(10, "Europe/Lisbon"))
    sent(datetime(2026, 12, 11, 8, tzinfo=ZoneInfo(la)), la, _slept(11, la))
    nights = client_a.get(PATH).json()["nights"]
    assert [(n["date"], n["time_zone"]) for n in nights] == [
        ("2026-12-11", la),
        ("2026-12-10", "Europe/Lisbon"),
        ("2026-12-09", "Europe/Lisbon"),
        ("2026-12-08", "Europe/Lisbon"),
    ]
    assert {n["other_sleep_seconds"] for n in nights} == {0}
