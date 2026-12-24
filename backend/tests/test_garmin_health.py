"""Daily data from Garmin Connect (app/garmin_health.py).

The answers have the shape of the API's description; none was recorded from
Garmin. `GarminError` here stands in for the one of app/garmin_client.py.
"""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app import garmin_health, local_day
from app.garmin_health import lay_out, sync_health
from app.models.health_metrics import DailyHealthMetrics
from app.models.nutrition import DailyNutrition
from app.models.sleep_sample import SleepSample
from app.models.user import User
from app.sleep_merge import TOTALS_ONLY, Sample, derive_night
from app.sleep_timing import nights as sleep_nights

UTC = timezone.utc
TODAY = date(2026, 7, 20)
HOME = "Europe/Amsterdam"

DAILY = "/usersummary-service/v2/dailysummaries"
SLEEP = "/sleep-service/sleep/dailySleepSummariesByDate"
HRV = "/hrv-service/hrv/daily/"
VO2 = "/metrics-service/metrics/maxmet/daily/"
WEIGHT = "/weight-service/weight/all/"
FOOD = "/nutrition-service/food/logs/"


class GarminError(Exception):
    def __init__(self, status: int | None) -> None:
        super().__init__(status)
        self.status = status


class Garmin:
    """Answers by the start of the path; an exception is raised."""

    def __init__(self, **answers) -> None:
        self.answers = {globals()[name]: answer for name, answer in answers.items()}
        self.calls: list[tuple[str, dict | None]] = []

    def __call__(self, path: str, query: dict | None = None):
        self.calls.append((path, query))
        for start, answer in self.answers.items():
            if path.startswith(start):
                if callable(answer):
                    answer = answer(path, query)
                if isinstance(answer, Exception):
                    raise answer
                return answer
        return None


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    monkeypatch.setattr(local_day, "now", lambda: datetime(2026, 7, 20, 12, 0, tzinfo=UTC))


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def athlete(db, user_a):
    user = db.get(User, user_a[0])
    user.timezone = HOME
    db.commit()
    return user


def sync(db, user, garmin, first=TODAY - timedelta(days=2), last=TODAY):
    return sync_health(db, user, garmin, first, last)


def metrics(db, user, day) -> DailyHealthMetrics | None:
    db.expire_all()
    return db.scalar(
        select(DailyHealthMetrics).where(DailyHealthMetrics.user_id == user.id, DailyHealthMetrics.date == day)
    )


def eaten(db, user, day) -> DailyNutrition | None:
    db.expire_all()
    return db.scalar(select(DailyNutrition).where(DailyNutrition.user_id == user.id, DailyNutrition.date == day))


def summary(day=TODAY - timedelta(days=1), **groups) -> dict:
    row = {
        "calendarDate": day.isoformat(),
        "includesWellnessData": True,
        "movement": {"steps": {"goal": 8000, "value": 9123}},
        "calories": {"burnedResting": 1700, "burnedActive": 640, "burnedTotal": 2340},
        "heartRate": {"minValue": 44, "maxValue": 171, "restingValue": 49},
        "respiration": {"avgValue": 16},
        "pulseOx": {"avgValue": 96},
    }
    return row | groups


def night(day=TODAY, start="2026-07-19T21:00:00.0", end="2026-07-20T05:00:00.0", ahead=2, **fields) -> dict:
    """23:00 to 07:00 in Amsterdam: 7 h asleep, 40 min awake, 20 min unknown."""

    def local(text):
        return (datetime.fromisoformat(text) + timedelta(hours=ahead)).isoformat()

    return {
        "calendarDate": day.isoformat(),
        "sleepTimeSeconds": 25200,
        "napTimeSeconds": 0,
        "sleepStartTimestampGMT": start,
        "sleepEndTimestampGMT": end,
        "sleepStartTimestampLocal": local(start),
        "sleepEndTimestampLocal": local(end),
        "unmeasurableSleepSeconds": 1200,
        "deepSleepSeconds": 5400,
        "lightSleepSeconds": 14400,
        "remSleepSeconds": 5400,
        "awakeSleepSeconds": 2400,
        "awakeCount": 3,
        "averageRespirationValue": 13.5,
        "averageSpO2Value": 94.0,
    } | fields


STAGES = {"deep": 5400, "core": 14400, "rem": 5400, "awake": 2400}


# --- Daily metrics ---------------------------------------------------------


def test_a_day_lands_in_the_columns_the_phone_fills(db, athlete):
    day = TODAY - timedelta(days=1)
    result = sync(
        db,
        athlete,
        Garmin(
            DAILY={"data": [summary()]},
            SLEEP=[night(day, "2026-07-18T21:00:00.0", "2026-07-19T05:00:00.0")],
            HRV={"hrvSummaries": [{"calendarDate": day.isoformat(), "lastNightAvg": 62, "weeklyAvg": 58}]},
            VO2=[
                {
                    "generic": {"calendarDate": day.isoformat(), "vo2MaxPreciseValue": 51.3, "vo2MaxValue": 51.0},
                    "cycling": {"calendarDate": day.isoformat(), "vo2MaxPreciseValue": 58.0},
                }
            ],
            WEIGHT=[{"calendarDate": day.isoformat(), "weight": 71.4, "bodyFat": 15.2, "timestampGMT": 1784440000000}],
        ),
    )
    row = metrics(db, athlete, day)
    assert (row.steps, row.active_energy_burned, row.basal_energy_burned) == (9123, 640, 1700)
    assert (row.resting_heart_rate, row.hrv_sdnn, row.spo2) == (49, 62, 96)
    # Asleep, not the whole day's 16.
    assert row.respiratory_rate == 13.5
    # Running, not cycling.
    assert row.vo2_max == 51.3
    assert (row.weight, row.body_fat_percentage, row.lean_body_mass) == (71.4, 15.2, None)
    assert (result.days, result.nights, result.failed, result.hrv_left_out) == (1, 1, [], False)


def test_nothing_recorded_stores_nothing(db, athlete):
    empty = {"calendarDate": TODAY.isoformat()}
    garmin = Garmin(
        DAILY={"data": [empty]},
        SLEEP=[empty | {"dailyNapDTOS": None}],
        HRV={"hrvSummaries": [empty]},
        VO2=[{}],
        WEIGHT=[],
    )
    assert sync(db, athlete, garmin).days == 0
    assert sync(db, athlete, Garmin()).days == 0
    assert metrics(db, athlete, TODAY) is None and eaten(db, athlete, TODAY) is None


def test_a_day_without_the_watch_is_not_a_day_without_steps(db, athlete):
    zeros = {
        "movement": {"steps": {"value": 0}},
        "calories": {"burnedResting": 1700, "burnedActive": 0},
        "heartRate": {},
    }
    rows = [
        summary(TODAY, includesWellnessData=False, pulseOx={}, **zeros),
        summary(TODAY - timedelta(days=1), includesWellnessData=None, pulseOx={}, **zeros),
    ]
    sync(db, athlete, Garmin(DAILY={"data": rows}))
    assert metrics(db, athlete, TODAY) is None
    assert metrics(db, athlete, TODAY - timedelta(days=1)) is None


@pytest.mark.parametrize("lowest", [49, 52, None])
def test_the_lowest_heart_rate_is_not_stored_as_the_resting_one(db, athlete, lowest):
    sync(db, athlete, Garmin(DAILY={"data": [summary(TODAY, heartRate={"restingValue": 49, "minValue": lowest})]}))
    assert metrics(db, athlete, TODAY).resting_heart_rate is None


def test_what_garmin_leaves_out_keeps_what_was_stored(db, athlete):
    sync(db, athlete, Garmin(DAILY={"data": [summary(TODAY)]}))
    sync(db, athlete, Garmin(DAILY={"data": [summary(TODAY, movement={"steps": {"value": 9500}}, calories=None)]}))
    row = metrics(db, athlete, TODAY)
    assert (row.steps, row.active_energy_burned) == (9500, 640)


def test_the_last_weight_of_the_day_counts_and_grams_are_seen(db, athlete):
    day = TODAY.isoformat()
    sync(
        db,
        athlete,
        Garmin(
            WEIGHT=[
                {"calendarDate": day, "weight": 71400, "timestampGMT": 1784530000000},
                {"calendarDate": day, "weight": 72.0, "bodyFat": 15.0, "timestampGMT": 1784510000000},
            ]
        ),
    )
    row = metrics(db, athlete, TODAY)
    assert (row.weight, row.body_fat_percentage) == (71.4, 15.0)


@pytest.mark.parametrize("odd", ["text", 7, [], [None, 3], {"data": "x"}, {"data": [{"calendarDate": 5}, None]}])
def test_an_odd_answer_costs_only_itself(db, athlete, odd):
    result = sync(db, athlete, Garmin(DAILY=odd, HRV=odd, VO2=odd, WEIGHT=odd, SLEEP=[night()]))
    assert (result.nights, result.failed) == (1, [])


def test_an_odd_field_costs_only_that_field(db, athlete):
    row = summary(
        TODAY,
        movement={"steps": {"value": "many"}},
        pulseOx=[1],
        heartRate={"restingValue": float("nan"), "minValue": -1},
    )
    sync(db, athlete, Garmin(DAILY={"data": [row]}, SLEEP=[night(sleepStartTimestampGMT="yesterday")]))
    stored = metrics(db, athlete, TODAY)
    assert (stored.steps, stored.spo2, stored.resting_heart_rate) == (None, None, None)
    assert (stored.active_energy_burned, stored.respiratory_rate, stored.sleep_duration) == (640, 13.5, None)


def test_a_day_that_was_not_asked_for_is_left_out(db, athlete):
    sync(db, athlete, Garmin(DAILY={"data": [summary(TODAY - timedelta(days=9))]}))
    assert metrics(db, athlete, TODAY - timedelta(days=9)) is None


# --- HRV of two origins ----------------------------------------------------


def hrv(day, value):
    return {"hrvSummaries": [{"calendarDate": day.isoformat(), "lastNightAvg": value}]}


def test_hrv_waits_until_apple_healths_is_out_of_reach(db, athlete, client_a):
    client_a.post("/api/health/metrics", json={"metrics": [{"date": "2026-06-20", "hrvSdnn": 41.37}]})
    near, far = date(2026, 7, 20), date(2026, 5, 10)
    assert sync(db, athlete, Garmin(HRV=hrv(near, 62))).hrv_left_out is True
    assert metrics(db, athlete, near) is None
    assert sync(db, athlete, Garmin(HRV=hrv(far, 62)), far, far).hrv_left_out is False
    assert metrics(db, athlete, far).hrv_sdnn == 62
    assert metrics(db, athlete, date(2026, 6, 20)).hrv_sdnn == 41.37


def test_garmins_own_revision_is_not_another_origin(db, athlete):
    sync(db, athlete, Garmin(HRV=hrv(TODAY, 62)))
    assert sync(db, athlete, Garmin(HRV=hrv(TODAY, 64))).hrv_left_out is False
    assert metrics(db, athlete, TODAY).hrv_sdnn == 64


# --- Sleep -----------------------------------------------------------------


def test_a_night_gives_the_figures_garmin_gave(db, athlete, client_a):
    sync(db, athlete, Garmin(SLEEP=[night()]))
    row = metrics(db, athlete, TODAY)
    assert (row.sleep_duration, row.sleep_stages) == (25200, STAGES)

    [read] = client_a.get("/api/health/sleep/nights?start_date=2026-07-20").json()["nights"]
    assert read["date"] == "2026-07-20" and read["time_zone"] == HOME
    assert (read["fell_asleep"], read["woke_up"]) == ("2026-07-19T23:00:00+02:00", "2026-07-20T07:00:00+02:00")
    assert (read["asleep_seconds"], read["awake_seconds"], read["unrecorded_seconds"]) == (25200, 2400, 1200)
    assert read["awakenings"] == 3


def test_the_same_night_again_changes_nothing(db, athlete):
    sync(db, athlete, Garmin(SLEEP=[night()]))
    before = metrics(db, athlete, TODAY).updated_at, set(db.scalars(select(SleepSample.id)))
    # Only the sleep: breathing rate is written again on each upload.
    sync(db, athlete, Garmin(SLEEP=[night(averageRespirationValue=None)]))
    assert (metrics(db, athlete, TODAY).updated_at, set(db.scalars(select(SleepSample.id)))) == before


def test_a_revised_night_replaces_the_earlier_one(db, athlete):
    sync(db, athlete, Garmin(SLEEP=[night()]))
    shorter = night(
        start="2026-07-19T23:00:00.0",
        sleepTimeSeconds=18000,
        deepSleepSeconds=3600,
        lightSleepSeconds=10800,
        remSleepSeconds=3600,
        awakeSleepSeconds=600,
        awakeCount=1,
    )
    sync(db, athlete, Garmin(SLEEP=[shorter]))
    row = metrics(db, athlete, TODAY)
    assert (row.sleep_duration, row.sleep_stages["awake"]) == (18000, 600)
    assert db.scalar(select(SleepSample.start_at).order_by(SleepSample.start_at)) == datetime(
        2026, 7, 19, 23, tzinfo=UTC
    )


def test_a_night_missing_from_the_answer_stays(db, athlete):
    sync(db, athlete, Garmin(SLEEP=[night()]))
    sync(db, athlete, Garmin(SLEEP=[]))
    sync(db, athlete, Garmin(SLEEP=[{"calendarDate": "2026-07-20", "napTimeSeconds": 0, "dailyNapDTOS": []}]))
    assert metrics(db, athlete, TODAY).sleep_duration == 25200


NAP = {
    "calendarDate": "2026-07-19",
    "napTimeSec": 1800,
    "napStartTimestampGMT": "2026-07-19T12:00:00.0",
    "napEndTimestampGMT": "2026-07-19T12:35:00.0",
    "napEndTimeOffset": 120,
}


def test_a_nap_is_sleep_without_stages_and_goes_when_garmin_drops_it(db, athlete, client_a):
    yesterday = night(TODAY - timedelta(days=1), "2026-07-18T21:00:00.0", "2026-07-19T05:00:00.0")
    sync(db, athlete, Garmin(SLEEP=[night(), yesterday | {"napTimeSeconds": 1800, "dailyNapDTOS": [NAP]}]))
    # From noon to noon, as for a nap from the phone.
    assert metrics(db, athlete, TODAY).sleep_stages == STAGES | {"unspecified": 1800}
    read = client_a.get("/api/health/sleep/nights?start_date=2026-07-19").json()["nights"]
    assert [n["other_sleep_seconds"] for n in read] == [0, 1800]

    # An answer that says nothing of naps is no evidence.
    sync(db, athlete, Garmin(SLEEP=[yesterday | {"napTimeSeconds": None}]))
    assert metrics(db, athlete, TODAY).sleep_duration == 27000
    sync(db, athlete, Garmin(SLEEP=[yesterday]))
    assert metrics(db, athlete, TODAY).sleep_duration == 25200


@pytest.mark.parametrize(
    ("ahead", "name"), [(9, "Etc/GMT-9"), (-7, "Etc/GMT+7"), (0, "Etc/GMT"), (2, HOME), (5.5, None)]
)
def test_where_a_night_was_slept(db, athlete, ahead, name):
    sync(db, athlete, Garmin(SLEEP=[night(ahead=ahead)]))
    assert set(db.scalars(select(SleepSample.time_zone))) == {name}


def test_a_night_far_from_home_is_not_cut_at_noon_at_home(db, athlete, client_a):
    # 23:00 to 07:00 at UTC-7 is 08:00 to 16:00 in Amsterdam.
    sync(db, athlete, Garmin(SLEEP=[night(TODAY, "2026-07-19T06:00:00.0", "2026-07-19T14:00:00.0", ahead=-7)]))
    assert metrics(db, athlete, date(2026, 7, 19)).sleep_duration == 25200
    assert metrics(db, athlete, TODAY) is not None and metrics(db, athlete, TODAY).sleep_duration is None
    [read] = client_a.get("/api/health/sleep/nights?start_date=2026-07-18").json()["nights"]
    assert (read["date"], read["fell_asleep"]) == ("2026-07-19", "2026-07-18T23:00:00-07:00")


def test_timestamps_in_milliseconds(db, athlete):
    def ms(*moment):
        return int(datetime(*moment, tzinfo=UTC).timestamp() * 1000)

    sync(
        db,
        athlete,
        Garmin(
            SLEEP=[
                night(
                    sleepStartTimestampGMT=ms(2026, 7, 19, 21),
                    sleepEndTimestampGMT=ms(2026, 7, 20, 5),
                    sleepEndTimestampLocal=ms(2026, 7, 20, 7),
                )
            ]
        ),
    )
    assert metrics(db, athlete, TODAY).sleep_duration == 25200
    assert set(db.scalars(select(SleepSample.time_zone))) == {HOME}


def test_a_night_from_the_phone_never_mixes_with_garmins(db, athlete, client_a):
    phone = {
        "timezone": HOME,
        "samples": [
            {
                "start": "2026-07-19T23:10:00+02:00",
                "end": "2026-07-20T03:00:00+02:00",
                "stage": "core",
                "source": "watch",
            },
            {
                "start": "2026-07-20T03:00:00+02:00",
                "end": "2026-07-20T06:00:00+02:00",
                "stage": "rem",
                "source": "watch",
            },
        ],
    }
    own = (24600, {"core": 13800, "rem": 10800})
    sync(db, athlete, Garmin(SLEEP=[night()]))
    client_a.post("/api/health/sleep/samples", json=phone)
    row = metrics(db, athlete, TODAY)
    assert (row.sleep_duration, row.sleep_stages) == own
    sync(db, athlete, Garmin(SLEEP=[night(deepSleepSeconds=5000)]))
    row = metrics(db, athlete, TODAY)
    assert (row.sleep_duration, row.sleep_stages) == own


def test_an_app_that_guesses_does_not_lengthen_garmins_night(db, athlete, client_a):
    client_a.post(
        "/api/health/sleep/samples",
        json={
            "timezone": HOME,
            "samples": [
                {
                    "start": "2026-07-19T20:00:00+02:00",
                    "end": "2026-07-20T09:00:00+02:00",
                    "stage": "unspecified",
                    "source": "x",
                }
            ],
        },
    )
    sync(db, athlete, Garmin(SLEEP=[night()]))
    assert metrics(db, athlete, TODAY).sleep_duration == 25200


START = datetime(2026, 7, 19, 21, tzinfo=UTC)


@pytest.mark.parametrize(
    ("hours", "figures", "stages", "awakenings"),
    [
        (8, dict(asleep=28800), {"unspecified": 28800}, 0),
        # Time asleep is what counts, not the length of the window.
        (8, dict(asleep=18000), {"unspecified": 18000}, 0),
        (8, dict(asleep=20000, deep=5000, core=9000), {"deep": 5000, "core": 9000, "unspecified": 6000}, 0),
        (8, dict(asleep=20000, core=20000, awake=300), {"core": 20000, "awake": 300}, 1),
        (8, dict(asleep=None, core=20000, awake=300, awakenings=500), {"core": 20000, "awake": 300}, 300),
        # Stages that contradict the time asleep.
        (8, dict(asleep=20000, core=25000), {"unspecified": 20000}, 0),
        # Rounded seconds that do not quite fit.
        (1, dict(asleep=3500, core=3500, awake=130), {"core": 3500, "awake": 100}, 1),
        (1, dict(asleep=3640, deep=1000, core=2640), {"deep": 1000, "core": 2600}, 0),
    ],
)
def test_the_samples_add_up(hours, figures, stages, awakenings):
    end = START + timedelta(hours=hours)
    samples = lay_out(START, end, **figures)
    assert (samples[0].start, samples[-1].end) == (START, end)
    assert all(a.end <= b.start for a, b in zip(samples, samples[1:]))
    tz = ZoneInfo(HOME)
    duration, found = derive_night(samples, TODAY, tz)
    assert found == stages
    assert duration == sum(seconds for stage, seconds in stages.items() if stage != "awake")
    [read] = sleep_nights(samples, TODAY, TODAY, tz, datetime(2026, 7, 21, tzinfo=UTC))
    assert (read["fell_asleep"], read["woke_up"], read["awakenings"]) == (START, end, awakenings)


@pytest.mark.parametrize(
    "figures",
    [dict(asleep=None), dict(asleep=0), dict(asleep=9 * 3600), dict(asleep=20000, awake=20000), dict(asleep=3)],
)
def test_figures_that_do_not_fit_make_no_sleep(figures):
    assert lay_out(START, START + timedelta(hours=8), **figures) == []


def test_garmins_samples_are_marked(db, athlete):
    assert {s.source for s in lay_out(START, START + timedelta(hours=8), asleep=20000)} == {TOTALS_ONLY}


# --- Food and water --------------------------------------------------------


def food(quantity=1, **content):
    return {"foodMetaData": {"foodName": "private"}, "servingQty": quantity, "nutritionContent": content}


def food_log(calories, *foods, **totals):
    return {
        "dailyNutritionContent": {"calories": calories, "carbs": 250.5, "protein": 120, "fat": 70} | totals,
        "mealDetails": [{"loggedFoods": list(foods)}],
    }


def with_food(day, energy, water=None):
    return summary(
        day, calories={"consumedValue": energy}, hydration={"consumedInFractionalMl": water, "goalInMl": 2000}
    )


def test_the_food_log_is_only_asked_for_days_with_food(db, athlete):
    yesterday = TODAY - timedelta(days=1)
    garmin = Garmin(
        DAILY={
            "data": [
                with_food(yesterday, 1000, 1500.5),
                with_food(TODAY, 0, 250),
                with_food(TODAY - timedelta(days=2), None),
            ]
        },
        FOOD=food_log(
            1000,
            food(2, calories=300, fiber=4, iron=1, sodium=100),
            food(1, calories=400, iron=3, saturatedFat=2, calcium=50),
        ),
    )
    sync(db, athlete, garmin)
    assert [path for path, _ in garmin.calls if path.startswith(FOOD)] == [FOOD + "2026-07-19"]

    row = eaten(db, athlete, yesterday)
    assert (row.energy_kcal, row.carbs_g, row.protein_g, row.fat_g, row.water_ml) == (1000, 250.5, 120, 70, 1500.5)
    # Per serving: 2 x 300 + 400 is the day's 1000. Calcium was in half the foods.
    assert (row.fiber_g, row.sodium_mg, row.saturated_fat_g, row.sugar_g) == (8, 200, 2, None)
    assert row.micros == {"iron_mg": 5}
    assert (row.entry_count, row.sources, row.partial) == (2, ["Garmin Connect"], False)

    today = eaten(db, athlete, TODAY)
    assert (today.water_ml, today.energy_kcal, today.partial) == (250, None, True)
    assert eaten(db, athlete, TODAY - timedelta(days=2)) is None


def test_figures_for_all_servings_are_not_multiplied_again(db, athlete):
    garmin = Garmin(DAILY={"data": [with_food(TODAY, 1000)]}, FOOD=food_log(1000, food(2, calories=1000, fiber=8)))
    sync(db, athlete, garmin)
    assert eaten(db, athlete, TODAY).fiber_g == 8


def test_foods_that_do_not_add_up_give_no_details(db, athlete):
    garmin = Garmin(DAILY={"data": [with_food(TODAY, 1000)]}, FOOD=food_log(1000, food(3, calories=100, fiber=8)))
    sync(db, athlete, garmin)
    row = eaten(db, athlete, TODAY)
    assert (row.energy_kcal, row.fiber_g, row.entry_count) == (1000, None, 1)


def test_energy_from_another_app_without_a_log(db, athlete):
    sync(db, athlete, Garmin(DAILY={"data": [with_food(TODAY, 1800)]}))
    row = eaten(db, athlete, TODAY)
    assert (row.energy_kcal, row.carbs_g) == (1800, None)


def test_a_half_day_is_not_finished_by_a_log_that_failed(db, athlete, monkeypatch):
    sync(db, athlete, Garmin(DAILY={"data": [with_food(TODAY, 900, 500)]}, FOOD=food_log(900)))
    monkeypatch.setattr(local_day, "now", lambda: datetime(2026, 7, 21, 12, 0, tzinfo=UTC))
    garmin = Garmin(DAILY={"data": [with_food(TODAY, 2400, 2000)]}, FOOD=GarminError(500))
    assert sync(db, athlete, garmin, last=date(2026, 7, 21)).failed == ["food"]
    row = eaten(db, athlete, TODAY)
    assert (row.energy_kcal, row.partial) == (900, True)


# --- Requests and failures -------------------------------------------------


def test_thirty_days_take_five_requests(db, athlete):
    garmin = Garmin()
    sync(db, athlete, garmin, TODAY - timedelta(days=29))
    assert len(garmin.calls) == 5
    assert not any("periodichealth" in path or "menstrual" in path for path, _ in garmin.calls)


def test_a_longer_history_goes_newest_first_without_a_gap(db, athlete):
    garmin = Garmin()
    sync(db, athlete, garmin, TODAY - timedelta(days=69), TODAY + timedelta(days=3))
    asked = [(q["startDate"], q["endDate"]) for path, q in garmin.calls if path == DAILY]
    assert asked == [("2026-06-21", "2026-07-20"), ("2026-05-22", "2026-06-20"), ("2026-05-12", "2026-05-21")]


@pytest.mark.parametrize("status", [None, 403, 404, 500])
def test_one_kind_failing_leaves_the_others(db, athlete, status):
    garmin = Garmin(DAILY={"data": [summary(TODAY)]}, SLEEP=GarminError(status), HRV=hrv(TODAY, 62))
    result = sync(db, athlete, garmin, TODAY - timedelta(days=59))
    assert result.failed == ["sleep"]
    assert (metrics(db, athlete, TODAY).steps, metrics(db, athlete, TODAY).hrv_sdnn) == (9123, 62)
    # Not asked again for the older half.
    assert len([path for path, _ in garmin.calls if path == SLEEP]) == 1


@pytest.mark.parametrize("status", [401, 429])
def test_what_holds_for_everything_is_raised_and_what_was_read_is_kept(db, athlete, status):
    garmin = Garmin(DAILY={"data": [summary(TODAY)]}, SLEEP=GarminError(status))
    with pytest.raises(GarminError) as caught:
        sync(db, athlete, garmin)
    assert caught.value.status == status and len(garmin.calls) == 2
    assert metrics(db, athlete, TODAY).steps == 9123


def test_a_limit_during_the_food_logs_keeps_today_partial(db, athlete):
    def logs(path, _query):
        return food_log(900) if path.endswith("2026-07-20") else GarminError(429)

    rows = [with_food(TODAY, 900, 400), with_food(TODAY - timedelta(days=1), 2100, 1500)]
    with pytest.raises(GarminError):
        sync(db, athlete, Garmin(DAILY={"data": rows}, FOOD=logs))
    assert eaten(db, athlete, TODAY).partial is True
    assert eaten(db, athlete, TODAY - timedelta(days=1)) is None


def test_garmin_out_of_reach_is_raised(db, athlete):
    down = GarminError(None)
    with pytest.raises(GarminError):
        sync(db, athlete, Garmin(DAILY=down, SLEEP=down, HRV=down, VO2=down, WEIGHT=down))


def test_a_fault_of_our_own_is_not_taken_for_garmins(db, athlete):
    with pytest.raises(ValueError):
        sync(db, athlete, Garmin(HRV=ValueError("bug")))


def test_no_transaction_is_open_while_waiting_for_garmin(db, athlete):
    open_during = []

    def answer(_path, _query):
        open_during.append(db.in_transaction())
        return {"data": [with_food(TODAY, 900)]}

    sync(db, athlete, Garmin(DAILY=answer, FOOD=answer), TODAY - timedelta(days=40))
    assert open_during and not any(open_during)


def test_another_athletes_days_are_left_alone(db, athlete, user_b):
    sync(db, athlete, Garmin(DAILY={"data": [summary(TODAY)]}, SLEEP=[night()]))
    assert db.scalar(select(DailyHealthMetrics.id).where(DailyHealthMetrics.user_id == user_b[0])) is None
    assert db.scalar(select(SleepSample.id).where(SleepSample.user_id == user_b[0])) is None


def test_the_batch_fits_the_endpoints():
    assert garmin_health.BATCH_DAYS <= 31


def test_samples_that_do_not_say_when_lose_to_those_that_do():
    ours = lay_out(START, START + timedelta(hours=8), asleep=25000, deep=5000, core=20000)
    theirs = [Sample(START, START + timedelta(hours=2), "core", "watch")]
    # Two hours is a watch that ran out: then it is Garmin's night, whole.
    assert derive_night([*ours, *theirs], TODAY, ZoneInfo(HOME)) == (25000, {"deep": 5000, "core": 20000})
    theirs.append(Sample(START + timedelta(hours=2), START + timedelta(hours=5), "deep", "watch"))
    assert derive_night([*ours, *theirs], TODAY, ZoneInfo(HOME)) == (18000, {"core": 7200, "deep": 10800})
