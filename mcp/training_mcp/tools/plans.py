"""MCP tools for managing training plans."""

import logging
from typing import Annotated, Any

from training_mcp.router import Router
from pydantic import Field

from training_mcp.annotations import adds, reads, replaces, sets
from training_mcp.schemas import GoalOutcome, JsonTolerant, PlanStatus, WeeklyDays
from training_mcp.services.api_client import client
from training_mcp.wire import text_result

logger = logging.getLogger(__name__)

plans_router = Router(name="Plan Tools")


@plans_router.tool(**adds("Create a training plan"))
@text_result
async def create_plan(
    name: str,
    activity_type: str,
    start_date: str,
    end_date: str | None = None,
    description: str | None = None,
    metadata: JsonTolerant[dict[str, Any] | None] = None,
    status: PlanStatus | None = None,
) -> dict | list:
    """Create a new training plan.

    Call this before batch_create_workouts to get a plan_id that links
    all queued workouts together.

    Args:
        name: Plan name (e.g. "Slow Burn 8-Week Return").
        activity_type: Primary activity (e.g. "running", "cycling").
        start_date: Plan start date (YYYY-MM-DD).
        end_date: Plan end date (YYYY-MM-DD), or null if open-ended.
        description: High-level what and why.
        metadata: Flexible JSON object for goals, guardrails, phases,
            athlete context, etc. No required keys. Example, for a plan of
            eight weeks:
            {
                "goals": [{"type": "weekly_volume", "target": 32, "unit": "km", "by_week": 8}],
                "guardrails": ["Miss a run: don't make it up"],
                "phases": [
                    {"name": "Base", "weeks": [1, 2, 3], "volume_target_km": 18},
                    {"name": "Build", "weeks": [4, 5, 6, 7], "volume_target_km": 28},
                    {"name": "Consolidate", "weeks": [8], "volume_target_km": 32}
                ],
                "athlete_context": {"fitness_level": "Detrained"}
            }
            Week numbers are 1-based: week 1 is the plan's first week, the
            seven days that begin on start_date, and week 2 is the seven
            days after those. There is no week 0, also not for a short
            first week. This goes for a phase's `weeks` (a list of every
            week the phase covers) and for a goal's `by_week` (8 above is
            the plan's eighth and last week). The app and the dashboard
            count a plan's weeks from start_date, not from Monday: a plan
            that starts on a Thursday has weeks from Thursday to
            Wednesday. For plan weeks that are calendar weeks, put
            start_date on the first day of the athlete's week (the first
            session may come later in that week).
            A race is a goal of the list too, one entry per race:
            {"type": "race", "name": "Harbour Half", "race_date": "2027-02-07",
             "distance": "half_marathon", "target_time": "1:55:00", "priority": "A"}
            priority "A" is the race the plan builds to, one per plan; "B"
            is a race on the way to it, such as a tune-up 10K, written the
            same way. race_date is the day of the race (YYYY-MM-DD). What
            the race aims for is optional, and the athlete's app shows it
            beside the count of days to the race: distance ("5k", "10k",
            "half_marathon", "marathon", or kilometres such as "15k"),
            target_time as H:MM:SS ("1:55:00"), and target_pace as M:SS per
            km ("5:27/km", or "/mi" for per mile) when the athlete aims for
            a pace rather than a time; with a distance and a target_time the
            pace is worked out. The validator checks the taper before the A
            race, and get_plan returns the plan's races as `races`. Keep `goals` a list: the
            app, the dashboard and the plan summary read nothing from goals
            written as an object.
        status: Defaults to "active" — the block being run right now. Pass
            "upcoming" for a plan built ahead of its start date: it stays out
            of "which plan am I on" answers, while its sessions still appear
            in the calendar and schedule checks so the new block can be
            validated before it starts. Only one plan per activity should be
            active at a time; if one is already running, the next block is
            "upcoming". It starts by itself on its start date: that day it
            becomes active once no other plan of its activity is running
            (one whose end date has passed does not count), and at once when
            that plan is completed. Nothing needs doing on the day.

    Returns:
        The created plan with its id.
    """
    try:
        body: dict[str, Any] = {
            "name": name,
            "activityType": activity_type,
            "startDate": start_date,
        }
        if status is not None:
            body["status"] = status
        if end_date is not None:
            body["endDate"] = end_date
        if description is not None:
            body["description"] = description
        if metadata is not None:
            body["metadata"] = metadata
        return await client.create_plan(body)
    except Exception as e:
        logger.exception(f"Error in create_plan: {e}")
        return {"error": str(e)}


@plans_router.tool(**reads("Training plan"))
@text_result
async def get_plan(plan_id: str) -> dict | list:
    """Get a training plan by ID, including its metadata.

    Args:
        plan_id: UUID of the plan.

    Returns:
        Plan object with name, activity_type, status, dates, description,
        metadata, plus these computed fields:
        - progress: session counts (total/completed/skipped/remaining) —
          queued Apple Watch runs, plus scheduled strength sessions for plans
          with a recurring schedule. A strength session counts as completed
          when a strength workout (`traditionalStrength`, as the athlete's
          strength app writes it to Apple Health) landed on its date, skipped
          when the date passed with no match, remaining otherwise. (The
          runs_* field names predate strength support; they count sessions
          of either kind.)
        - finishable: true when an active plan looks done (window passed, or
          every session retired with ≥1 completed and no end date still
          ahead — a plan queued a week at a time is not done each time its
          queue runs empty). Nothing auto-completes;
          if true, offer the athlete a wrap-up (complete_plan on the dashboard
          or update_plan status="completed").
        - has_review: true when your review of this plan has been saved
          (save_plan_review). The text is not here: get_plan_summary
          returns it, with the plan's figures.
        - races: every race the plan names, soonest first, past ones too,
          each as {name, date, priority, distance, target_time,
          target_pace}: distance in metres, target_time in seconds and
          target_pace in seconds per km, each null when the race goal
          doesn't say (the pace is worked out from the time and the
          distance when the coach gave no pace). Read from the race goals in
          metadata.goals (see create_plan) and from the places older plans
          wrote a race date. priority "A" is the race the plan builds to
          (when none is marked, the plan's last race), "B" a race on the
          way. name is null when the race has none. Empty when the plan
          names no race.

        Week numbers in metadata (a phase's `weeks`, a goal's `by_week`)
        are 1-based: week 1 is the seven days that begin on start_date
        (see create_plan). The exception is an older plan with a week 0 in
        its phases: that plan counts from 0, so each of its week numbers
        is one lower, and its week 0 is the first week.
    """
    try:
        return await client.get_plan(plan_id)
    except Exception as e:
        logger.exception(f"Error in get_plan: {e}")
        return {"error": str(e)}


@plans_router.tool(**reads("Training plans"))
@text_result
async def list_plans(
    status: PlanStatus | None = None,
    activity_type: str | None = None,
) -> dict | list:
    """List the athlete's training plans, each with its progress. Read-only.

    Use it to find a plan's id, or to see which blocks exist besides the
    current one: earlier ones (completed, abandoned, archived) and upcoming
    ones. At the start of a conversation get_plan_context already returns the
    active plan, and with an id in hand get_plan returns that one plan.

    Args:
        status: Only plans in this status — "active", "upcoming", "completed",
            "archived" or "abandoned". Omit for every status. "upcoming" is a
            block built ahead of its start date: its sessions still show in
            the calendar and schedule checks, but it is not the plan the
            athlete is on. It becomes active by itself on its start date.
        activity_type: Only plans whose activity_type is exactly this string,
            as it was given to create_plan: "running", "cycling", or
            "strength" for a gym cycle. Omit for every activity. Given
            together with status, a plan has to match both.

    Returns:
        Every matching plan, most recently created first. There is no limit
        and no paging (an athlete has a handful of plans); an empty list
        means none match. Each is the object get_plan returns: id, name,
        activity_type, status, start_date, end_date, description, metadata,
        and the computed `progress`, `finishable` and `races` — see get_plan
        for their semantics (progress counts queued runs and scheduled
        strength sessions alike; finishable=true means offer a wrap-up).
    """
    try:
        return await client.list_plans(status=status, activity_type=activity_type)
    except Exception as e:
        logger.exception(f"Error in list_plans: {e}")
        return {"error": str(e)}


@plans_router.tool(**replaces("Change a training plan", repeatable=True))
@text_result
async def update_plan(
    plan_id: str,
    name: str | None = None,
    status: PlanStatus | None = None,
    description: str | None = None,
    metadata: JsonTolerant[dict[str, Any] | None] = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict | list:
    """Update a training plan.

    Common uses: mark as completed/abandoned, start an upcoming block,
    update metadata, adjust dates.

    Args:
        plan_id: UUID of the plan.
        name: New plan name.
        status: New status — "active", "upcoming", "completed", "archived"
            or "abandoned". An upcoming block starts by itself on its start
            date, once no other plan of its activity is running (one whose
            end date has passed does not count), so there is nothing to set
            on the day; status="active" starts one early. Setting "upcoming"
            on a block whose start date has come does not hold it back, it
            starts again: move its start_date instead.
        description: Updated description.
        metadata: Replacement metadata object (replaces entire metadata, not merged).
            Week numbers in it (a phase's `weeks`, a goal's `by_week`) are
            1-based, as create_plan describes: week 1 begins on the plan's
            start_date. An older plan may count from 0 instead; it has a
            week 0 in its phases, and get_plan says how to read it. The
            app shows such a plan correctly, so keep the numbering the
            plan already has when you send its metadata back: do not
            renumber it unasked, and never mix the two in one plan.
            Send the plan's race goals back too (see create_plan); a race
            left out of the metadata is gone from the plan.
        start_date: New start date (YYYY-MM-DD). Week numbers in the
            metadata count from it, so moving it moves the weeks.
        end_date: New end date (YYYY-MM-DD).

    Returns:
        The updated plan.
    """
    try:
        updates: dict[str, Any] = {}
        if name is not None:
            updates["name"] = name
        if status is not None:
            updates["status"] = status
        if description is not None:
            updates["description"] = description
        if metadata is not None:
            updates["metadata"] = metadata
        if start_date is not None:
            updates["startDate"] = start_date
        if end_date is not None:
            updates["endDate"] = end_date
        return await client.update_plan(plan_id, updates)
    except Exception as e:
        logger.exception(f"Error in update_plan: {e}")
        return {"error": str(e)}


@plans_router.tool(**reads("Workouts of a plan"))
@text_result
async def get_plan_workouts(plan_id: str) -> dict | list:
    """List the workouts queued for the Apple Watch under one plan, in every
    status. Read-only.

    Use it to review or revise a plan's sessions: what was prescribed, what
    is still to come, what was completed or skipped. For nearby questions:
    get_training_calendar is the dated view of a window of days, runs and
    gym days together; list_queued_workouts is the queue whatever the plan,
    including sessions that belong to none; get_pending_workouts is only
    what the phone has not picked up yet. A strength plan's gym sessions are
    not queued workouts and are not listed here; see get_plan_schedule.

    Args:
        plan_id: UUID of the plan, the `id` from list_plans or from the plan
            in get_plan_context.

    Returns:
        All of the plan's queue items, with no limit, in the order they were
        created (oldest first). That need not be the order they are scheduled
        in: sort by scheduled_date to read them as a calendar. Each has: id,
        activity_type, title, description, workout_data (the full
        composition), plan_id, status, scheduled_date, optional, created_at,
        fetched_at, completed_at.

        status is "pending" (waiting for the phone), "fetched" (the phone has
        it), "synced" (on the watch), "completed" or "skipped"; completed and
        skipped sessions stay in the list. `optional` is true for a session
        the athlete may leave out (see create_workout): one that is past its
        day and neither completed nor skipped was left out, not missed, and
        keeps the status it had. An empty list means the plan has
        nothing queued. An id that is not one of the athlete's plans returns
        {"error": ...}.
    """
    try:
        return await client.get_plan_workouts(plan_id)
    except Exception as e:
        logger.exception(f"Error in get_plan_workouts: {e}")
        return {"error": str(e)}


@plans_router.tool(**replaces("Set the weekly strength schedule", repeatable=True))
@text_result
async def set_strength_schedule(
    plan_id: str,
    start_date: str,
    weeks: int,
    days: WeeklyDays,
    time: str | None = None,
    timezone: str | None = None,
) -> dict | list:
    """Set a recurring weekly schedule on a plan — which routine runs on which
    weekday, for a number of weeks.

    Only for an athlete who lifts on fixed weekdays. One who fits strength
    around the rest of the week has no "every Tuesday": give them individual
    sessions with `add_strength_session` instead, and skip this tool. The two
    also combine: a weekly pattern, with `move_strength_session` or
    `remove_strength_session` for the weeks that differ.

    Use this for strength cycles: each day names its session by title, and
    can name a routine in the athlete's strength app by its id.
    `strength_hint` in get_plan_context says which app that is and where its
    routine ids come from; with no app, leave routineId out. These sessions
    are plan markers only — they are NOT pushed to the Apple Watch (that's
    for running interval workouts). Completed strength sessions auto-match by
    date via the HealthKit `traditionalStrength` workouts the athlete's
    strength app writes to Apple Health.

    IMPORTANT — avoid conflicts: call `get_training_calendar` first to see
    scheduled runs, and place strength days on free weekdays. The response also
    returns a `warnings` list flagging any day where a strength session lands on
    the same date as a scheduled run (surfaced, not blocked — you decide).

    Args:
        plan_id: UUID of the plan this cycle belongs to (create one first via
            create_plan with activity_type "strength").
        start_date: First week's anchor date (YYYY-MM-DD).
        weeks: How many weeks the cycle runs (1–52).
        days: Which weekday gets which routine — set only the days that have
            a session. Example:
            {
                "mon": {"title": "Lower", "routineId": "routine-abc"},
                "wed": {"title": "Upper Push", "routineId": "routine-def"},
                "fri": {"title": "Deadlifts + Pull", "routineId": "routine-ghi"}
            }
        time: Optional default time of day "HH:MM".
        timezone: Optional IANA timezone (e.g. "Europe/Lisbon").

    Returns:
        The resolved schedule: concrete dated `sessions` (each with a `conflict`
        flag) and a `warnings` list for run collisions.
    """
    try:
        schedule: dict[str, Any] = {
            "startDate": start_date,
            "weeks": weeks,
            "days": days.model_dump(exclude_none=True),
        }
        if time is not None:
            schedule["time"] = time
        if timezone is not None:
            schedule["timezone"] = timezone
        return await client.set_plan_schedule(plan_id, schedule)
    except Exception as e:
        logger.exception(f"Error in set_strength_schedule: {e}")
        return {"error": str(e)}


@plans_router.tool(**sets("Add a strength session"))
@text_result
async def add_strength_session(
    plan_id: str,
    date: str,
    title: str,
    routine_id: str | None = None,
) -> dict | list:
    """Put one strength session on one date, leaving the rest of the plan's
    schedule as it is.

    This is how to schedule strength for an athlete without fixed gym days:
    look at the week's runs with `get_training_calendar`, then add each
    session on the day it fits. It also adds an extra session next to a weekly
    pattern. A plan needs no weekly pattern at all; the first session added
    starts its schedule.

    Like every strength session it is a plan marker, not a watch workout, and
    it counts as done when a strength workout syncs in on that date (the one
    the athlete's strength app writes to Apple Health). Adding the same title
    on the same date again replaces it.

    Args:
        plan_id: UUID of the strength plan (create_plan with activity_type
            "strength").
        date: The day of the session (YYYY-MM-DD).
        title: What the session is, e.g. "Lower body + core".
        routine_id: Optional id of the routine in the athlete's strength app.
            `strength_hint` in get_plan_context says where it comes from;
            leave it out when there is none.

    Returns:
        The resolved schedule: dated `sessions` (`recurring` is false for
        individual ones, each with a `conflict` flag) and `warnings` for run
        collisions.
    """
    try:
        session: dict[str, Any] = {"date": date, "title": title}
        if routine_id is not None:
            session["routineId"] = routine_id
        return await client.add_plan_schedule_session(plan_id, session)
    except Exception as e:
        logger.exception(f"Error in add_strength_session: {e}")
        return {"error": str(e)}


@plans_router.tool(**sets("Move a strength session"))
@text_result
async def move_strength_session(plan_id: str, date: str, to_date: str) -> dict | list:
    """Move the strength session on one date to another date, keeping its
    title and routine.

    Works for an individual session and for one occurrence of a weekly
    pattern; the pattern's other weeks stay where they are. Use it when the
    athlete says a session doesn't fit that day this week.

    Args:
        plan_id: UUID of the strength plan.
        date: The day the session is on now (YYYY-MM-DD).
        to_date: The day to move it to (YYYY-MM-DD).

    Returns:
        The resolved schedule after the move. An error when nothing is
        scheduled on `date`.
    """
    try:
        return await client.move_plan_schedule_session(plan_id, date, to_date)
    except Exception as e:
        logger.exception(f"Error in move_strength_session: {e}")
        return {"error": str(e)}


@plans_router.tool(**replaces("Remove a strength session", repeatable=True))
@text_result
async def remove_strength_session(plan_id: str, date: str) -> dict | list:
    """Take the strength session on one date off the plan.

    An individual session is removed. One occurrence of a weekly pattern is
    skipped for that date only and the pattern carries on. To drop the whole
    schedule use `clear_plan_schedule`.

    Args:
        plan_id: UUID of the strength plan.
        date: The day of the session to remove (YYYY-MM-DD).

    Returns:
        The resolved schedule after the removal. An error when nothing is
        scheduled on `date`.
    """
    try:
        return await client.remove_plan_schedule_session(plan_id, date)
    except Exception as e:
        logger.exception(f"Error in remove_strength_session: {e}")
        return {"error": str(e)}


@plans_router.tool(**reads("Strength schedule"))
@text_result
async def get_plan_schedule(plan_id: str) -> dict | list:
    """Get a plan's schedule (weekly pattern and individual sessions) expanded
    into concrete dated sessions.

    Args:
        plan_id: UUID of the plan.

    Returns:
        {plan_id, schedule, sessions[], warnings[]} — sessions carry a
        `conflict` flag where they collide with a queued run.
    """
    try:
        return await client.get_plan_schedule(plan_id)
    except Exception as e:
        logger.exception(f"Error in get_plan_schedule: {e}")
        return {"error": str(e)}


@plans_router.tool(**replaces("Clear the strength schedule", repeatable=True))
@text_result
async def clear_plan_schedule(plan_id: str) -> dict | list:
    """Remove a plan's whole schedule: the weekly pattern and every individual
    session. For a single session use `remove_strength_session`.

    Args:
        plan_id: UUID of the plan.

    Returns:
        The plan's now-empty schedule response.
    """
    try:
        return await client.clear_plan_schedule(plan_id)
    except Exception as e:
        logger.exception(f"Error in clear_plan_schedule: {e}")
        return {"error": str(e)}


@plans_router.tool(**reads("Check the schedule"))
@text_result
async def validate_plan(plan_id: str) -> dict | list:
    """Deterministically check the athlete's upcoming schedule for soundness,
    using this plan's context (guardrails, race date from metadata).

    Run this after queueing or reshuffling a plan's workouts, and before
    presenting a plan to the athlete as final. It is pure arithmetic over the
    queue + the athlete's real workout history — no LLM judgment — checking
    the coaching playbook's numeric invariants: weekly ramp vs the actual
    4-week baseline, missing down weeks, long-run share, back-to-back hard
    days, taper shape before the plan's A race (its race goal, see
    create_plan), and the plan's own declared guardrails.

    Interpreting results: `critical` warnings should be resolved (adjust the
    schedule and re-queue) or explicitly signed off by the athlete; `warn`
    items should at least be mentioned; `info` is context. `estimated: true`
    means the numbers rest on a pace assumption (time-based steps without a
    pace alert). Warnings never block anything.

    Note `strength_collision` (info) fires for a hard run the day *after* a
    strength session — an interference heads-up, deliberately broader than
    the calendar's `conflict` flag, which only marks two sessions sharing a
    date. A day-after warning here with conflict=false on the calendar is
    consistent, not contradictory.

    Args:
        plan_id: UUID of the plan whose context (guardrails, race date)
            frames the check. The schedule itself is always the athlete's
            full upcoming queue — runs from other plans count too.

    Returns:
        {plan_id, warnings[], weeks[]} — warnings have {code, severity,
        message, week, data, estimated}; weeks summarize each planned week
        (week_start, planned_km, actual_km, total_km, run_days, hard_days,
        longest_km, baseline_km, ratio). `week` and `week_start` are the
        Monday (YYYY-MM-DD) of a calendar week, Monday to Sunday; `week`
        is null on a warning about no one week. They are not the plan's
        week numbers, which count from its start_date (see create_plan).
    """
    try:
        return await client.validate_plan(plan_id)
    except Exception as e:
        logger.exception(f"Error in validate_plan: {e}")
        return {"error": str(e)}


@plans_router.tool(**reads("Training calendar"))
@text_result
async def get_training_calendar(
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict | list:
    """Get the unified training calendar: scheduled runs (Apple Watch queue)
    merged with recurring strength sessions (from active plan schedules), with
    same-day conflicts flagged.

    Call this before scheduling strength days so you can place them on days that
    don't already have a run.

    Args:
        date_from: Window start (YYYY-MM-DD). Defaults to today.
        date_to: Window end (YYYY-MM-DD). Defaults to today + 28 days. At
            most two years after date_from.
            Days are the athlete's: a run is on the date its scheduled
            time falls on where they live (get_plan_context: timezone).

    Returns:
        {from, to, entries[]} where each entry has: date, kind ("run" or
        "strength"), title, activityType, status, planId, planName, routineId,
        completed, conflict. `conflict` marks same-day double-bookings only;
        adjacent-day concerns (hard run right after a strength day) surface
        through validate_plan instead. A run also has queueId, the session's
        id in the queue, and plannedShoeId, the pair of shoes picked for it
        ahead of the run (an id from get_shoes; null when none, see
        plan_shoe). `optional` is true for a run the athlete may leave out
        (see create_workout): past its day and not completed, it was left
        out, not missed.
    """
    try:
        return await client.get_training_calendar(date_from=date_from, date_to=date_to)
    except Exception as e:
        logger.exception(f"Error in get_training_calendar: {e}")
        return {"error": str(e)}


@plans_router.tool(**reads("How a plan went"))
@text_result
async def get_plan_summary(plan_id: str) -> dict | list:
    """How a plan went, in figures, with your review of it when one was
    saved. Read-only, and worked out from the athlete's recorded workouts
    each time, so it is right for any plan, old ones included.

    Use it to look back on a plan: when it has just ended or is in its last
    days (get_plan_context says so in `review_hint`), before you build the
    next block, and whenever the athlete asks how a block went. It is the
    same summary the athlete sees on the finished plan in the phone app, so
    quote these figures and not ones you added up yourself. For a plan that
    is still running it counts up to today (`in_progress` true).

    Args:
        plan_id: UUID of the plan, from get_plan_context or list_plans.

    Returns:
        Object (snake_case; distances in METERS, durations in seconds):
        - plan_id, name, activity_type, status.
        - start_date, end_date, days: the days counted. They stop on the
          plan's end date, or on the day it was wrapped up when that came
          first. A plan you closed with update_plan (no wrap-up) stops on
          the day it was last changed, so close a plan when it ends and
          not weeks later. in_progress true means they stop at today
          instead.
        - sessions: the plan's own session counts (runs_total,
          runs_completed, runs_skipped, runs_remaining), as in get_plan.
        - totals: workouts, distance and duration of EVERY workout of the
          plan's activity in those days, planned or not; planned_workouts
          (they count for one of this plan's sessions) and extra_workouts
          (done besides); longest: {workout_id, date, distance}.
        - weeks: one row per week of the plan: week (1 = the seven days that
          begin on start_date, as in the plan's own phases and goals; these
          are NOT Monday-to-Sunday weeks, so they can differ from
          get_training_summary), start_date, end_date, days, complete (false
          for a last week cut short), workouts, distance, duration,
          longest_distance.
        - weekly_distance and longest_run: {first, best, last}, each {week,
          value}. first is the first week that has a workout, best the
          highest week, last the last complete week. Null when the plan's
          days hold no workout.
        - vo2_max: {first, last, highest: {date, value}, readings, series}:
          the readings (mL/kg/min) Apple Health recorded inside the plan.
          Only some outdoor runs and walks produce one and a single reading
          moves with heat and hills, so mind `readings` before calling a
          change a gain. Null when there was no reading.
        - resting_heart_rate: {first, last: {value, days}}: the average
          (bpm) over the plan's first seven days and over its last seven.
          Null for a plan under two weeks or with too few readings.
        - setbacks: illnesses and injuries that overlap the plan (kind,
          severity, start_date, end_date, body_part, days inside the plan).
          Read them before judging a low week.
          vo2_max, resting_heart_rate and setbacks are ABSENT when the
          athlete does not share that data with the coach. That is their
          choice: leave the subject alone, and do not ask them to start
          tracking it.
        - goals: the plan's metadata.goals, each with position (its place
          in that list, counted from 1), type, target, unit, by_week,
          description, and:
            measured: {actual, met, week} for the goals the workouts can
              answer: weekly_volume (a week's distance), long_run (the
              longest single workout) and frequency (workouts in a week).
              actual is the best the plan reached, in the goal's unit; week
              is the week the target was first reached in, or the best week
              when it never was. The plan is not held to by_week. Null for
              every other goal: those are yours to judge.
            outcome: {outcome, note}: what your saved review said about this
              goal; null when it said nothing.
        - completion: {completed_on, rating, feedback}: the athlete's own
          rating (1 to 5) and words from when they wrapped the plan up.
          Null when they have not.
        - review: the review saved with save_plan_review (headline, summary,
          goal_outcomes, created_at, updated_at); null when there is none,
          or the athlete removed it.
    """
    try:
        return await client.get_plan_summary(plan_id)
    except Exception as e:
        logger.exception(f"Error in get_plan_summary: {e}")
        return {"error": str(e)}


@plans_router.tool(**replaces("Save a plan review", repeatable=True))
@text_result
async def save_plan_review(
    plan_id: str,
    summary: Annotated[str, Field(min_length=1, max_length=6000)],
    headline: Annotated[str | None, Field(max_length=140)] = None,
    goal_outcomes: JsonTolerant[Annotated[list[GoalOutcome], Field(max_length=30)] | None] = None,
) -> dict | list:
    """
    Save your review of a whole plan on that plan. The athlete reads it
    there afterwards, on the finished plan in the phone app, beside the
    plan's figures; a later conversation gets it back from get_plan_summary.
    Without this the look back exists only in the conversation it happened
    in, or buried in the next plan's description.

    Call this once you have looked back on a plan WITH the athlete: you read
    get_plan_summary, talked through how the block went, and they have seen
    your conclusion in the conversation and corrected what they disagreed
    with. What is saved should be what they were told. The usual moment is
    the conversation in which the next block is planned, in the plan's last
    days or just after it ended. Do NOT save one for a plan the athlete has
    not talked through with you, for a plan with most of its weeks still to
    go, or as a place for a passing remark.

    One review per plan: saving again REPLACES the earlier one, goal
    outcomes included. When the plan already has one (get_plan_summary
    returns it as `review`), write the new text as a whole, folding in what
    still holds. There is no tool for removing a review; the athlete can, in
    the app.

    What the athlete tells you that matters beyond this plan (a preference,
    a decision, an injury) goes in append_plan_note as well. What the next
    block takes from this one still belongs in the next plan too: the review
    is for the athlete to read, the plan is what you work from.

    Args:
        plan_id: UUID of the plan, from get_plan_context or list_plans.
        summary: The review, written TO the athlete in the second person
            ("you built from 20 to 30 km a week", never "the athlete
            built"), in the language you talk with them in. About 120 to
            300 words (6000 characters at most) saying: what the block set
            out to do and whether it did, what the figures show (use
            get_plan_summary's, in the athlete's units, `units_hint` from
            get_plan_context), what got in the way, and what the next block
            takes from it. Say plainly what did not go well; a block cut
            short or half done gets an honest account, not a pep talk. It
            has to stand on its own: the athlete reads it weeks later
            without the conversation beside it.
            Formatting: plain text, or this much Markdown and no more:
            paragraphs separated by an empty line, **bold**, *italic*, and
            bullet lines starting with "- ". No headings, tables, links or
            images: the app shows anything else as the characters you typed.
            A star means bold or italic and nothing else: write repeats as
            "4 × 1 km" or "4 x 1 km", never "4*1 km".
        headline: Optional. A few words that sum the block up, shown above
            the text: "A steady build, one week lost to a cold". No
            formatting, 140 characters at most.
        goal_outcomes: Optional. Your verdict on single goals, shown beside
            each goal: a list of {position, outcome, note}. position is the
            goal's `position` in get_plan_summary's `goals`; outcome is
            "met", "partly" or "missed"; note is one short sentence saying
            why (280 characters at most). Give one for each goal that has
            no `measured` figure and that you can honestly judge from the
            data or from what the athlete said; leave a goal out rather
            than guess. A goal with a `measured` figure already shows
            whether it was met: add an outcome only to say something the
            figure does not.

    Returns:
        The saved review: headline, summary, goal_outcomes, created_at
        (when this plan first got one) and updated_at (when it last
        changed). {"error": ...} when the id is not one of the athlete's
        plans, or an outcome names a position the plan has no goal at.
    """
    try:
        return await client.save_plan_review(
            plan_id, summary, headline, [o.wire() for o in goal_outcomes] if goal_outcomes else None
        )
    except Exception as e:
        logger.exception(f"Error in save_plan_review: {e}")
        return {"error": str(e)}
