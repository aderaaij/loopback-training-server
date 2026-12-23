"""MCP tools for querying dietary intake synced from HealthKit."""

import logging
from typing import Annotated, Literal

from training_mcp.router import Router
from pydantic import Field

from training_mcp.annotations import reads
from training_mcp.cut_lists import up_to
from training_mcp.services.api_client import client
from training_mcp.wire import text_result

logger = logging.getLogger(__name__)

nutrition_router = Router("nutrition")


@nutrition_router.tool(**reads("Daily nutrition"))
@text_result
async def get_nutrition(
    start_date: str,
    end_date: str | None = None,
    limit: Annotated[int | None, Field(ge=1, le=1000)] = 60,
) -> list | dict:
    """Get daily nutrition totals synced from HealthKit (food logging apps).

    Returns one row per day that has logged food: energy (kcal), carbs, protein,
    fat, saturated fat, fiber, sugar, sodium, potassium, cholesterol, water,
    caffeine, plus any extra micronutrients under `micros`, the number of
    logged entries and which apps wrote them.

    Days with no logging have NO row — absence means "not tracked", not "ate
    nothing". A row with `partial: true` was synced while the day was still in
    progress, so its totals are incomplete; exclude those from any average.

    ONLY `energy_kcal`, `carbs_g`, `protein_g` and `fat_g` are daily totals.
    `sodium_mg`, `fiber_g`, `sugar_g`, `saturated_fat_g`, `cholesterol_mg`,
    `potassium_mg` and every key in `micros` are LOWER BOUNDS — food databases
    record them on only a fraction of entries, so the day sums whichever foods
    happened to carry the field. Nothing in the payload marks them, and a
    plausible-looking value is not evidence of completeness. Never infer a
    deficiency or an excess from one (observed: ~200 mg potassium on a
    2,600 kcal day). Null `water_ml`/`caffeine_mg` means unreported, not zero.

    For trends over more than a couple of weeks, prefer get_nutrition_summary —
    it aggregates per week or month and aligns intake with weight and training
    load, at a fraction of the tokens.

    Args:
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD), defaults to today
        limit: Max days returned, newest first (default 60, max 1000). When it
            cuts the list short the answer is an object instead: `truncated`
            says what is missing and how to get it, `items` is the list.
    """
    try:
        if limit is None:
            return await client.get_nutrition(start_date=start_date, end_date=end_date)
        return await up_to(
            limit,
            1000,
            lambda n: client.get_nutrition(start_date=start_date, end_date=end_date, limit=n),
            "newest logged days of the period",
            "For older ones, set end_date to the day before the last one here.",
        )
    except Exception as e:
        logger.error(f"Failed to get nutrition: {e}")
        return {"error": str(e)}


@nutrition_router.tool(**reads("Nutrition, weight and training"))
@text_result
async def get_nutrition_summary(
    start_date: str,
    end_date: str | None = None,
    period: Literal["week", "month"] = "week",
    timezone: str | None = None,
) -> list | dict:
    """Diet, body weight and training load aligned on the same periods.

    This is the tool for "is my nutrition supporting my training?". Each period
    carries:
      - `nutrition`: average intake per LOGGED day (partial days excluded)
      - `days_logged` / `days_in_period`: how much of the period that average
        actually covers — 2 of 7 days is an anecdote, not a weekly average
      - `protein_g_per_kg`: protein against the period's average body weight
      - `body`: weight start/end/avg and the change across the period
      - `training`: workouts, distance, duration and energy burned
      - `expenditure`: energy OUT — `active_kcal_avg` (movement + exercise),
        `basal_kcal_avg` (resting), `tdee_kcal_avg` (their sum), and
        `balance_kcal_avg` (intake minus TDEE), each with its own day count

    Not every block is in every response: `body` and `expenditure` depend on
    what this athlete's data covers. Work with the blocks you get rather than
    asking after the ones you don't.

    Active energy already includes workout burn: TDEE is active + basal, and
    adding `training.energy_kcal` on top double-counts every session. Basal is
    null until the athlete's app build syncs it, in which case TDEE and balance
    are null too and active alone is what you have. Today is excluded from
    expenditure — health metrics have no partial-day flag, so a day in progress
    holds only the hours elapsed.

    Balance is a direction with a magnitude, not a measurement: intake is
    self-reported and skews low, which biases the computed deficit larger, and
    basal is HealthKit's estimate — the two errors compound rather than cancel.
    `body` carries the unmodelled cross-check: `weight_change` (a least-squares
    fit across the readings' span, not last-minus-first), `weight_sd` (the
    scatter it sits in) and `weigh_ins` (how many readings back both).

    Averages cover energy, macros and the rest of the nutrient columns — but
    only `energy_kcal`, `carbs_g`, `protein_g` and `fat_g` are true totals.
    The averages of `sodium_mg`, `fiber_g`, `sugar_g`, `saturated_fat_g`,
    `cholesterol_mg` and `potassium_mg` are averages OF LOWER BOUNDS, because
    food databases record those on only some entries. Never read one as a
    deficiency or an excess; their trends track logging detail as much as diet.

    Read `days_logged` before drawing any conclusion, and remember intake is
    self-reported: food logging typically under-reports, so treat the *trend*
    and the macro split as the signal rather than absolute calorie totals.
    Weight change over a single week is mostly glycogen and hydration; look
    across 3-4 weeks before calling it a trend.

    Coaching stance:
    - Under-fuelling matters more than over-fuelling for an endurance athlete.
      A persistent deficit alongside hard training is worth flagging even when
      the athlete asked about weight loss — cross-check how sessions have been
      going, and recovery metrics if you have them, before saying it's working.
    - Endurance-relevant anchors: carbohydrate availability around hard/long
      sessions, protein ~1.6-2.0 g/kg for an athlete in training, and fiber
      timing before key sessions.
    - If the athlete wants real micronutrient or sodium status, the answer is a
      blood test or a dietitian, not this data. Say that plainly.
    - You are not a dietitian. Flag patterns worth a professional's attention
      (persistent large deficits, very low intake, an athlete asking about
      restriction) rather than prescribing an intake plan.

    Args:
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD), defaults to today
        period: "week" (default) or "month"
        timezone: Leave this out: workouts then count on the athlete's own
            days. An IANA zone (e.g. "Europe/Amsterdam") counts the ones that
            name no zone of their own somewhere else.
    """
    try:
        return await client.get_nutrition_summary(
            start_date=start_date,
            end_date=end_date,
            period=period,
            timezone=timezone,
        )
    except Exception as e:
        logger.error(f"Failed to get nutrition summary: {e}")
        return {"error": str(e)}
