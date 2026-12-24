"""MCP tools for querying daily health metrics."""

import logging
from typing import Annotated

from training_mcp.router import Router
from pydantic import Field

from training_mcp.annotations import reads
from training_mcp.cut_lists import cut
from training_mcp.services.api_client import client
from training_mcp.wire import text_result

logger = logging.getLogger(__name__)

health_metrics_router = Router("health-metrics")


@health_metrics_router.tool(**reads("Daily health metrics"))
@text_result
async def get_health_metrics(
    start_date: str,
    end_date: str | None = None,
    limit: Annotated[int, Field(ge=1, le=1000)] = 120,
) -> list | dict:
    """Get daily health metrics, from Apple Health or Garmin Connect.

    One row per day, newest first. Which metrics a row carries varies by athlete — sleep,
    resting HR, HRV, respiratory rate, SpO2, sleeping wrist temperature, weight, body composition, VO2Max,
    steps and energy are all possible. Read the fields that are present rather
    than assuming a fixed set; a field that isn't there is not a zero, and not
    something to ask the athlete to start recording.

    `sleep_stages` is in seconds. `unspecified` is sleep of which no stage was
    recorded, as from a phone or an app that does not measure them: it counts
    in `sleep_duration` and says nothing about deep or REM, so a night with only
    that is not a night without deep sleep. An older night with `core` and
    neither `deep` nor `rem` may be the same thing under another name.

    `wrist_temperature` is the Apple Watch's sleeping wrist temperature in °C,
    filed on the day the athlete woke up. The absolute figure means little and
    differs between people; what matters is the change against the athlete's
    own recent nights. A rise of about half a degree or more that lasts
    several nights often goes with illness (also with alcohol, a warm room,
    and the menstrual cycle), so read it alongside resting HR and HRV.

    `hrv_sdnn` is SDNN from an Apple Watch, but from a Garmin it is Garmin's
    average for the whole night, another measure that keeps this name. Only
    compare it with the athlete's own values, and when they changed watches,
    not with those from before the change.

    Where energy is present: `active_energy_burned` is movement + exercise (it
    already includes workout calories); `basal_energy_burned` is resting burn,
    and may be null on older app builds. Their sum is total daily expenditure.
    For anything comparing expenditure against intake, prefer
    get_nutrition_summary — it aligns both sides on the same periods and
    excludes days still in progress, which these raw rows do not.

    Use these to correlate recovery/readiness with training patterns:
    - Low HRV + poor sleep → suggest an easier workout or a rest day
    - Declining resting HR trend → improving cardiovascular fitness
    - Weight/body composition trends alongside training volume
    - Steps and active energy alongside training load: how much of the day's
      movement was the session, and how much was the rest of life

    Args:
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD), defaults to today
        limit: Max days returned, newest first (default 120, max 1000). A longer
            period is cut off at its older end, and the answer is then an
            object instead of a list: `truncated` says so, `items` is the list.
            Ask for the part you need, or raise the limit when it takes every
            day of a year.
    """
    try:
        rows = await client.get_health_metrics(
            start_date=start_date,
            end_date=end_date,
        )
        if not isinstance(rows, list):
            return rows
        # When the row was stored says nothing about the athlete, and on a
        # long period it is a fifth of the answer.
        days = [
            {key: value for key, value in row.items() if key not in ("created_at", "updated_at")}
            for row in rows[: limit + 1]
        ]
        # The API sends the whole period, so whether there is more is known
        # here at any limit.
        if len(days) <= limit:
            return days
        return cut(
            days,
            limit,
            1000,
            "newest days of the period",
            "For older ones, set end_date to the day before the last one here.",
        )
    except Exception as e:
        logger.error(f"Failed to get health metrics: {e}")
        return {"error": str(e)}


@health_metrics_router.tool(**reads("Daily metrics against the usual"))
@text_result
async def get_metrics_vs_usual() -> list | dict:
    """The athlete's last 7 days of each daily metric against their own usual.

    Use this instead of averaging rows from get_health_metrics yourself when
    you want to know how the athlete's week compares with their norm.

    Under `metrics`, per metric:
    - `recent.mean`: the mean of the last 7 complete days (today is left out)
    - `usual.median` and `usual.spread`: the median and standard deviation of
      the 28 days before those. `low` and `high` are the median minus and plus
      the spread. About a day in three falls outside that range in an ordinary
      month, so being outside it is not a finding by itself.
    - `difference`: `recent.mean` minus `usual.median`
    - `readings`: how many days are behind each figure. Say so when it is low.
    - `status`: "not_enough_readings" means a figure is null because too few
      days have that metric. Then there is no comparison to make; do not work
      one out from the raw rows, and do not ask the athlete to record more.
    Units are in `unit` (sleep is in seconds). A metric that is not in the
    answer is not a gap, and not something to bring up.

    This is a description, not a readiness score, and must not become one:
    do not add the metrics up, grade the week, or name a cause. Say what
    changed and by how much ("resting heart rate averaged 3 bpm above your
    usual"), ask how the athlete feels, and decide together. It is not medical
    information either: never read an illness or a condition into breathing
    rate, blood oxygen or wrist temperature. If the athlete is worried about a
    figure, that is a question for a doctor.

    HRV (`hrv_sdnn`) comes from a few short readings an Apple Watch takes when
    it chooses to, so a single day says very little. From a Garmin it is the
    average of the night, and one night still says little. It is only good for
    change within this one athlete over several days: never compare it with
    another person, with a published norm, or with HRV from another device or
    app.
    """
    try:
        return await client.get_metrics_vs_usual()
    except Exception as e:
        logger.error(f"Failed to compare metrics with the usual: {e}")
        return {"error": str(e)}


@health_metrics_router.tool(**reads("Sleep, night by night"))
@text_result
async def get_sleep_nights(
    start_date: str | None = None,
    end_date: str | None = None,
) -> list | dict:
    """When the athlete slept: each night's start and end, and their usual times.

    get_health_metrics has how long they slept and in which stages; this has
    the clock times. Use it for questions about bedtimes and rhythm, or before
    putting a session early in the morning.

    `nights` (newest first), each filed on the day the athlete woke up:
    - `fell_asleep`, `woke_up`: first falling asleep and last waking up of the
      day's main sleep. Not when they went to bed: the watch does not know that.
    - `asleep_seconds`, `awake_seconds`, `awakenings`: a watch counts every
      short stir as an awakening, and several a night is ordinary. Compare
      only with this athlete's other nights.
    - `unrecorded_seconds`: gaps nobody recorded; `other_sleep_seconds`: naps.
    - `counted` false: still going on, or under three hours. Not in `typical`.

    `typical` is the median clock time over the counted nights, with the
    standard deviation in minutes as `..._spread_minutes`. "not_enough_nights"
    means there is no usual time to give; do not work one out yourself.

    Each night is in its own `time_zone`, what the clock said where they
    slept. When that is not known, as for older nights, it is
    `timezone`, the athlete's home zone, and a night on a trip then looks
    shifted by the time difference. Check for travel before reading a shift
    as a change of habit: a new zone takes the body some days as well.
    When `timezone_is_athletes` is false no zone is set on their account: for
    a night whose `time_zone` is "UTC" the times are UTC. Say so, or ask
    where they live, before quoting one.

    There is no sleep score here and you should not make one. An irregular
    week usually has a plain reason (work, children, travel), so ask before
    advising, and leave sleep problems to a doctor. A night that is missing
    was not recorded, which is not something to bring up.

    Args:
        start_date: First night, YYYY-MM-DD (default: the last 28 nights)
        end_date: Last night, YYYY-MM-DD (default: today)
    """
    try:
        return await client.get_sleep_nights(start_date=start_date, end_date=end_date)
    except Exception as e:
        logger.error(f"Failed to get sleep nights: {e}")
        return {"error": str(e)}
