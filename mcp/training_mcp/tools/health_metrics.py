"""MCP tools for querying daily health metrics."""

import logging
from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from training_mcp.annotations import reads
from training_mcp.services.api_client import client
from training_mcp.wire import text_result

logger = logging.getLogger(__name__)

health_metrics_router = FastMCP("health-metrics")


@health_metrics_router.tool(**reads("Daily health metrics"))
@text_result
async def get_health_metrics(
    start_date: str,
    end_date: str | None = None,
    limit: Annotated[int, Field(ge=1, le=1000)] = 120,
) -> list | dict:
    """Get daily health metrics synced from HealthKit.

    One row per day, newest first. Which metrics a row carries varies by athlete — sleep,
    resting HR, HRV, respiratory rate, SpO2, sleeping wrist temperature, weight, body composition, VO2Max,
    steps and energy are all possible. Read the fields that are present rather
    than assuming a fixed set; a field that isn't there is not a zero, and not
    something to ask the athlete to start recording.

    `wrist_temperature` is the Apple Watch's sleeping wrist temperature in °C,
    filed on the day the athlete woke up. The absolute figure means little and
    differs between people; what matters is the change against the athlete's
    own recent nights. A rise of about half a degree or more that lasts
    several nights often goes with illness (also with alcohol, a warm room,
    and the menstrual cycle), so read it alongside resting HR and HRV.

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
        limit: Max days returned, newest first (default 120). A longer period
            is cut off at its older end: ask for the part you need, or raise
            the limit when it takes every day of a year.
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
        return [
            {key: value for key, value in row.items() if key not in ("created_at", "updated_at")}
            for row in rows[:limit]
        ]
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

    HRV (`hrv_sdnn`) comes from a few short readings the watch takes when it
    chooses to, so a single day says very little. It is only good for change
    within this one athlete over several days: never compare it with another
    person, with a published norm, or with HRV from another device or app.
    """
    try:
        return await client.get_metrics_vs_usual()
    except Exception as e:
        logger.error(f"Failed to compare metrics with the usual: {e}")
        return {"error": str(e)}
