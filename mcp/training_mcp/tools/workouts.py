"""MCP tools for querying workout data."""

import logging
from typing import Annotated

from training_mcp.router import Router
from pydantic import Field

from training_mcp.annotations import reads, replaces
from training_mcp.cut_lists import up_to
from training_mcp.schemas import SummaryPeriod
from training_mcp.services.api_client import client
from training_mcp.tools.pace import METERS_PER_MILE, clock
from training_mcp.wire import text_result
from training_mcp.workout_types import RecordedActivity

logger = logging.getLogger(__name__)

workouts_router = Router(name="Workout Tools")


@workouts_router.tool(**reads("Recent workouts"))
@text_result
async def get_recent_runs(
    activity_type: RecordedActivity | None = None,
    limit: Annotated[int, Field(ge=1, le=200)] = 10,
    start_after: str | None = None,
    start_before: str | None = None,
    shoe_id: str | None = None,
) -> dict | list:
    """
    List recent workouts, optionally filtered by activity type, date range and
    the pair of shoes they were done in.

    Args:
        activity_type: Filter by activity type: "running", "cycling", "walking",
                       "hiking", "swimming", "traditionalStrength" (gym work),
                       "flexibility", "yoga", ... An empty list can mean the name
                       is not the one the workouts carry: leave it out to see
                       all types with their names.
        limit: Maximum number of workouts to return, newest first (default 10,
               max 200). For a period, set it to more than the workouts you
               expect in it, all activities counted: 10 is often under two weeks.
        start_after: Only return workouts starting after this datetime (ISO 8601).
                     Example: "2026-03-01T00:00:00"
        start_before: Only return workouts starting before this datetime (ISO 8601).
                      Example: "2026-03-15T23:59:59"
        shoe_id: Only return workouts done in this pair of shoes (an id from
                 get_shoes).

    Returns:
        List of workout objects with fields: id, activity_type, start_date, end_date,
        local_date, time_zone,
        duration, total_distance, total_energy_burned, source, plan_workout_id,
        shoe_id, shoe_confirmed, effort_score, estimated_effort_score,
        end_heart_rate, heart_rate_after_1min, heart_rate_after_2min, vo2_max,
        plan_deviation, has_analysis, created_at.

        When `limit` cut the list short the answer is an object instead:
        `truncated` says what is missing and how to get it, `items` is the list.

        - has_analysis: true when an analysis of this workout has been saved
          on it (save_workout_analysis). The text is not in this list: read
          it with get_workout_context before you analyse the run again. An
          assistant working without a conversation, on a schedule, can use
          the flag to find recent runs that have none yet and write one.

        - local_date: the calendar day the workout was done on, as the athlete
      counts days. start_date and end_date are instants in UTC, and their
      date is another day for an evening run in the Americas or a morning
      run in Asia and Oceania: name the day from local_date.
    - time_zone: the IANA zone the workout was recorded in, when the
      recording says (Apple Watch workouts do); null otherwise, and
      local_date then follows the athlete's own zone.

    - plan_deviation: set when the run did not match the planned session
          it counts for (plan_workout_id), otherwise null. The athlete's
          phone compares the run with the session as the watch ran it, and
          asks them why. Keys:
            kind: "shorter" (stopped before the session was done), "longer"
              (kept running after its last step) or "different".
            difference: for "different" only. "structure": the run carries
              none of the session's steps, so the intervals were not run with
              the watch. "pace": the steps were run, most of the hard ones
              well slower than their target.
            measure, planned, actual: "distance" in metres or "time" in
              seconds. planned is what the session's steps add up to; actual
              is how much of that was done for "shorter", and the whole run
              otherwise. estimated true means the session mixes distance and
              time steps and was added up at this run's average pace.
            steps_planned, steps_completed: steps of the session with repeats
              counted out, and how many were finished. Null when the run has
              no step records.
            session_name: the session's name on the watch.
            reason, note, answered_at: the athlete's answer; reason is null
              until they give one. For "shorter": pain, ill, tired, time,
              weather, too_hard, other. For "longer": felt_good, company,
              route, make_up, forgot_to_stop (the extra is not training),
              other. For "different": eased_off, pain, by_feel, terrain,
              company, watch_trouble, did_it_anyway (they ran the session
              without the watch's steps), other. note is their own words.
            detected_at: when the phone first noted it.
          Read the reason before judging the run or changing the plan: a run
          cut short by pain or illness is a different matter from one cut
          short for time. Null reason means not answered yet, so ask. Null
          plan_deviation means the run matched, or was never compared (an
          older app, or a run linked to no session); it is not proof the
          session was followed.

        - shoe_id: the pair of shoes the athlete has on this workout; look it
          up in get_shoes. Null means no pair was recorded, not barefoot.
        - shoe_confirmed: false means nobody has checked the pair — the run
          still has whatever it got automatically (the default pair, or none).
          See get_shoes for when that is worth asking the athlete about. A
          run that took the pair planned on its session (plan_shoe) is true
          from the start.

        - source: the HealthKit bundle id of the recording app —
          "com.apple.health.<UUID>" means recorded directly on the Apple Watch
          (the UUID is the device, not an app); others name the app, e.g.
          com.hevyapp.hevy (Hevy strength), com.strava.stravaride (Strava),
          com.garmin.connect.mobile (Garmin), com.bowery-digital.bend (Bend
          stretching).
        - effort_score: User-rated post-workout RPE (1–10) from the Apple Watch
          effort prompt. The user's perception of the workout — trust it as the
          primary signal. May be null when the workout predates iOS 18 / watchOS 11
          or the user dismissed the prompt.
        - estimated_effort_score: Apple's algorithmic RPE estimate (1–10) computed
          from heart rate / activity. Useful for cross-referencing against
          effort_score; a large gap (e.g. user 8 vs. estimate 5) can indicate
          non-cardiovascular load (heat, sleep debt, dehydration, illness, life
          stress) that HR-based estimates miss — worth surfacing during weekly
          review when it appears repeatedly. May be null when no estimate exists.

        Treat null as "no signal," not "low effort."

        - end_heart_rate, heart_rate_after_1min, heart_rate_after_2min: heart
          rate (bpm) as the workout ended and one and two minutes later. The
          recovery drop is end_heart_rate minus the later reading. How the
          athlete stopped decides most of it: a hard effort ended abruptly
          gives a large drop, an easy run or a jogged cooldown a small one, so
          compare only like with like (intervals with intervals, races with
          races) and read a trend over several such sessions, never one run.
          A falling drop across comparable hard sessions can point to fatigue;
          resting heart rate and HRV are the stronger signals for that. Null
          when the watch recorded nothing usable after the end, or the workout
          was paused well before it was ended.
        - vo2_max: the VO2 max estimate (mL/kg/min) Apple Health recorded for
          this workout. Only some outdoor runs, walks and hikes produce one,
          and a single reading moves with heat, hills and pacing; the trend
          is what counts. Null means none was recorded for this workout, or
          the athlete does not share body data with the coach. Do not ask
          them to start tracking it.
    """
    try:
        return await up_to(
            limit,
            200,
            lambda n: client.list_workouts(
                activity_type=activity_type,
                start_after=start_after,
                start_before=start_before,
                limit=n,
                shoe_id=shoe_id,
            ),
            "newest workouts that match",
            "For older ones, set start_before to the start_date of the last one here, which then comes first.",
        )
    except Exception as e:
        logger.exception(f"Error in get_recent_runs: {e}")
        return {"error": str(e)}


@workouts_router.tool(**reads("Workout details"))
@text_result
async def get_workout_detail(workout_id: str) -> dict | list:
    """
    Get full details for a single workout by ID.

    Args:
        workout_id: UUID of the workout.

    Returns:
        Workout object with all fields including the nested data object
        (splits, structured activities, events, metadata). The raw per-second
        sample arrays (GPS route, cadence, heart rate, the running series —
        several hundred kB) are replaced by data.samplesSummary: per-series
        count plus avg/min/max, and elevation gain/loss for the route. Use
        get_workout_heartrate for the heart rate series and
        get_workout_splits for splits.

        Climbing comes as two figures that can differ a lot.
        data.watchElevationGainM (metres) is the watch's own for the whole
        workout, there only when the watch saved one: quote it when it is
        there. samplesSummary.route's elevationGainM and the splits' climb
        are worked out from the route's altitudes without the moves under
        2 m, so on rolling ground they can be far too low. Call them
        approximate, and do not explain the difference to the athlete as
        something that happened on the run.

        The running series are what the watch measures on a run besides
        heart rate: power (watts), speed (m/s), strideLength (metres),
        verticalOscillation (centimetres) and groundContactTime
        (milliseconds). A run has them only when the watch measured them and
        the athlete's phone app is recent enough to read them; one that is
        missing means no signal, not zero. The averages are over the whole
        run, warm-up, recoveries and pauses' edges included, so compare them
        between runs of the same kind and not between an interval session and
        an easy run.

        data.events contains only meaningful events (pause/resume); HealthKit
        segment events are pruned — they duplicate the interval structure that
        activities and splits already encode.

        Includes effort_score (user-rated RPE 1–10 from Apple Watch effort prompt;
        primary signal of perceived effort) and estimated_effort_score (Apple's
        algorithmic RPE estimate 1–10). A large gap between the two can indicate
        non-cardiovascular load (heat, sleep debt, illness, stress) that HR-based
        estimates miss. Treat null as "no signal," not "low effort."

        shoe_id is the pair of shoes on this workout (see get_shoes), or null
        when none was recorded. shoe_confirmed false means that pair was
        assigned automatically and nobody has checked it.

        end_heart_rate, heart_rate_after_1min and heart_rate_after_2min give
        the heart rate recovery after the workout, and vo2_max the estimate
        Health recorded for it; see get_recent_runs for how to read them.

        plan_deviation says how the run differed from its planned session
        (shorter, longer, different) and why, in the athlete's words; null
        when it matched. Its keys are described under get_recent_runs.

        has_analysis true means an analysis of this workout was saved
        earlier; get_workout_context returns its text.
    """
    try:
        return await client.get_workout(workout_id, include_samples=False)
    except Exception as e:
        logger.exception(f"Error in get_workout_detail: {e}")
        return {"error": str(e)}


@workouts_router.tool(**reads("Planned session behind a workout"))
@text_result
async def get_workout_context(workout_id: str) -> dict | list:
    """
    Get what the server holds about a recorded workout besides its data: the
    queued session it fulfilled, the training plan behind that session, any
    missed-workout feedback filed against it, how the run differed from the
    session, and the analysis of the run that was saved earlier. For a
    strength workout: the planned strength sessions it counts for, and how the
    athlete's strength app knows it.

    Call it before analysing a specific workout: it says what was planned,
    and what was already concluded about this run in an earlier conversation.

    Args:
        workout_id: UUID of the workout (same id as get_recent_runs /
                    get_workout_detail return).

    Returns:
        Object with workout_id, plan_workout_id, plan_link_manual, and seven
        nullable keys:
        - queue_item: title, description, activity_type, live status (e.g.
          "completed", "skipped"), scheduled_date, plan_id, the workout_data
          composition that was planned, completed_at, and planned_shoe_id:
          the pair picked for the session ahead of the run (plan_shoe), null
          when none was. The pair the run was done in is the workout's own
          shoe_id.
        - session_as_run: title and composition of the session as it stood
          when it was run. Only there when the session was edited or deleted
          since: compare the run with this one, not with queue_item.
        - plan: id, name, activity_type, status, start_date, end_date.
        - feedback: reason, reason_note, action (move/adjust/skip), new_date,
          scheduled_date, dismissed, created_at. Survives queue-item deletion.
        - plan_deviation: how the run differed from the session (kind
          shorter / longer / different, planned against actual) and the
          athlete's reason and note. Null when the run matched. Keys as
          under get_recent_runs. It is there even when queue_item is null
          because the session was replaced or deleted since.
        - analysis: what was concluded about this run before, saved with
          save_workout_analysis: headline, summary (written to the athlete,
          plain text or light Markdown), created_at, updated_at. The athlete
          sees the same text on the run in the app and the dashboard, so
          build on it rather than starting over, and say so when you now
          read the run differently. Null when none was saved, or the athlete
          removed it. It belongs to the run, so an unplanned run can have
          one.
        - strength_app_workout: set when the athlete logs strength in an app
          (strength_app in get_plan_context) and this workout came from it:
          app, workout_id (the app's own id for the session) and title (its
          name there). Find the session by them in that app's connector,
          for the exercises, sets and weights Loopback does not hold; its
          start and end are this workout's. workout_id or title is null when
          the app did not write it. Null for any other workout.

        And one list:
        - strength_sessions: the planned strength sessions (a plan's
          strength schedule) this workout counts for, each with plan_id,
          plan_name, date, title and routine_id. A strength workout counts
          for the sessions on its own day when it is the first strength
          workout of that day, as on get_training_calendar. Empty for any
          other workout.

        The first five null (with plan_workout_id null) means the workout
        fulfilled no queued session. For a run that means it was unplanned,
        which is normal, not an error. A strength workout never fulfils a
        queued session: strength_sessions says whether it was planned.

        plan_link_manual true means the athlete linked this workout to the
        session by hand afterwards (or unlinked it). They are saying it counts
        for that session, not that they followed it: it may be from another
        day, another activity, or a different kind of run than prescribed.
        The session is completed either way; read the workout itself for what
        was actually done.

    Useful when reviewing a completed workout: compare what was planned
    (queue_item.workout_data) against what happened, and see what the athlete
    said about the session. plan_deviation.reason is their own account of why
    the two differ; go by it before guessing from the figures.
    """
    try:
        return await client.get_workout_context(workout_id)
    except Exception as e:
        logger.exception(f"Error in get_workout_context: {e}")
        return {"error": str(e)}


@workouts_router.tool(**replaces("Save a workout analysis", repeatable=True))
@text_result
async def save_workout_analysis(
    workout_id: str,
    summary: Annotated[str, Field(min_length=1, max_length=6000)],
    headline: Annotated[str | None, Field(max_length=140)] = None,
) -> dict | list:
    """
    Save your analysis of one recorded workout on that workout. The athlete
    reads it there afterwards, on the run in the phone app and in the
    dashboard, and a later conversation gets it back from
    get_workout_context. Without this the conclusion exists only in the
    conversation it was reached in.

    Call this WITHOUT BEING ASKED at the end of a conversation that went
    through one specific workout in some depth: you read its splits, heart
    rate or intervals, held it against the planned session or against
    earlier runs, and told the athlete what you found. Save once the athlete
    has seen the analysis in the conversation, and after any correction they
    made to it: what is saved should be what they were told.

    A strength workout gets one the same way, when you went through that
    session with the athlete. It is about the session: how it went against
    the planned strength session (strength_sessions in get_workout_context)
    or earlier sessions, its length and heart rate, and the exercises, sets
    and weights only as you read them in the athlete's strength app
    (strength_hint in get_plan_context) or heard them from the athlete.
    Never write sets or weights you did not read or hear.

    Do NOT save for a quick look at a run ("how far was Tuesday's?"), for a
    weekly review that gives several runs a line each, or for a general talk
    about training. What the athlete tells you that matters beyond this one
    run (a preference, a decision, an injury) goes in append_plan_note as
    well; this is about the run.

    One analysis per workout: saving again REPLACES the earlier one. When
    the run already has one (get_workout_context returns it as `analysis`),
    write the new text as a whole, folding in what still holds from the old
    one. Do not append "Update:" notes, and do not put a passing remark in
    the place of a fuller analysis. There is no tool for removing an
    analysis; the athlete can, in the app and the dashboard.

    Without a conversation (an assistant running on a schedule):
    get_recent_runs rows carry `has_analysis`, so recent runs that have none
    yet can be found and given one. Leave the ones that have one alone, and
    write only what the data shows.

    Args:
        workout_id: UUID of the recorded workout, the `id` from
            get_recent_runs. Not the id of a queued session.
        summary: The analysis, written TO the athlete in the second person
            ("you held the pace", never "the athlete held the pace"), in the
            language you talk with them in. About 60 to 200 words (6000
            characters at most) saying: what the run showed, how it compared
            with the planned session or with earlier comparable runs, and
            one thing to take into the next session; for a strength session
            the same, held against the planned session or earlier sessions.
            Give figures in the athlete's units (`units_hint` from
            get_plan_context). It has to stand on its own: the athlete reads
            it days later without the conversation beside it.
            Formatting: plain text, or this much Markdown and no more:
            paragraphs separated by an empty line, **bold**, *italic*, and
            bullet lines starting with "- ". No headings, tables, links or
            images: the app shows anything else as the characters you typed.
            A star means bold or italic and nothing else: write repeats as
            "4 × 1 km" or "4 x 1 km", never "4*1 km".
        headline: Optional. A few words that sum the run up, shown above the
            text: "Even tempo, strong finish". No formatting, 140 characters
            at most.

    Returns:
        The saved analysis: headline, summary, created_at (when this run
        first got one) and updated_at (when its text last changed).
        {"error": ...} when the id is not one of the athlete's workouts.
    """
    try:
        return await client.save_workout_analysis(workout_id, summary, headline)
    except Exception as e:
        logger.exception(f"Error in save_workout_analysis: {e}")
        return {"error": str(e)}


@workouts_router.tool(**reads("Workout splits"))
@text_result
async def get_workout_splits(workout_id: str) -> dict | list:
    """
    Get a recorded workout's per-kilometre splits: pace, heart rate, cadence
    and elevation for each kilometre. Read-only.

    Use it to read pacing across a run: an even effort, a fade, a negative
    split, heart rate drifting up at the same pace. For the steps of a
    structured session (warmup, work, recovery) use get_workout_activities
    instead, because a kilometre boundary cuts across intervals and averages
    work and rest together. get_workout_heartrate has the whole heart rate
    curve, get_workout_detail the workout's totals.

    Args:
        workout_id: UUID of the workout, the `id` from get_recent_runs.

    Returns:
        List of splits in order, one per kilometre plus a shorter last one
        for the remainder, each with: index, distance (m), duration (s,
        paused time left out), pace (s/km), startDate, endDate, and where
        recorded averageHeartRate (bpm), averageCadence (steps/min),
        averagePower (W), elevationGain and elevationLoss (m).

        elevationGain and elevationLoss are estimates from the route's
        altitudes, with moves under 2 m left out as noise. They show where a
        real hill was, not every undulation, so 0 means no hill was found and
        not that the kilometre was flat; missing means the altitude is not
        known. For the climb of the whole run use the watch's own figure in
        get_workout_detail when it has one, not the sum of these.

        Splits are cut from the GPS route, always by kilometre whatever units
        the athlete uses. A workout without a route (treadmill, strength) has
        none: the list is then empty, or holds the workout's pause/resume and
        segment events instead, so an entry without `pace` is not a split.
        An id that is not one of the athlete's workouts returns
        {"error": ...}.
    """
    try:
        return await client.get_workout_splits(workout_id)
    except Exception as e:
        logger.exception(f"Error in get_workout_splits: {e}")
        return {"error": str(e)}


def _readable(effort: dict | None) -> None:
    """Add the clock time and both paces to a best effort, written out, so
    they are quoted as they are and not converted from seconds by hand."""
    if not isinstance(effort, dict):
        return
    time, pace = effort.get("time"), effort.get("pace")
    if isinstance(time, (int, float)) and time > 0:
        effort["time_text"] = clock(time)
    if isinstance(pace, (int, float)) and pace > 0:
        effort["pace_per_km"] = clock(pace)
        effort["pace_per_mile"] = clock(pace * METERS_PER_MILE / 1000.0)


@workouts_router.tool(**reads("Best efforts"))
@text_result
async def get_best_efforts(
    days: Annotated[int, Field(ge=1, le=3650)] = 90,
    start_after: str | None = None,
    start_before: str | None = None,
    activity_type: RecordedActivity = "running",
) -> dict | list:
    """
    Get the athlete's best efforts: their fastest 1 km, 5 km, 10 km, half
    marathon and marathon, measured inside the runs they recorded. Each comes
    twice: over all their runs (all_time) and over a recent window (recent,
    the last 90 days unless you say otherwise). Read-only.

    Use it when you need a real reference performance:
    - setting or checking training paces: anchor them to `recent`, not to
      `all_time` (an old peak is not current fitness) and not to averages;
    - judging whether a goal time is realistic, by comparing the goal pace
      (calculate_pace) with what they have run lately over that distance or
      a shorter one;
    - noticing progress: `new_best` true means the recent best beat
      everything before the window, by `improved_by` seconds. Worth a
      mention to the athlete.

    What these numbers are, and are not:
    - A best is the fastest stretch of that length found inside a run, on
      the clock (pauses count, as in a race). It is a performance that
      happened, not a prediction and not a race result.
    - It is only as hard as the run it came from. `workout` says which run
      (`title` is the planned session when there was one) and
      `start_distance` where in it the stretch began. A best set in a race
      or a hard session is a usable anchor; one that fell out of an easy or
      long run only says the athlete is at least this fast. Look at the run
      (get_workout_detail, effort_score) before leaning on it, and ask about
      a race you cannot see.
    - `runs` is how many runs held a stretch that long. A best out of one or
      two runs says little.
    - It is exact to the kilometre splits: a part of a kilometre at either
      end is taken at that kilometre's average pace. Efforts shorter than
      the splits around them (track reps, a finishing sprint) are blurred,
      so the 1 km best is usually a little slower than the athlete's true
      one. Distances are the watch's, and a watch usually measures a
      certified race course a little long, so an official race time tends
      to be slightly slower than the best shown here.
    - Only runs with a GPS route count (`runs_with_splits` of `runs`).
      Treadmill runs, and runs recorded by something that wrote no route to
      Apple Health, are not in it, so a missing or slow best is not proof
      of anything; ask.

    Args:
        days: Length of the recent window in days (default 90, max 3650),
              counted back from now, or from start_before when given.
        start_after: Start of the recent window instead of `days`
                     (ISO 8601, e.g. "2026-09-01T00:00:00").
        start_before: End of the recent window (ISO 8601). Default: now.
        activity_type: Which activity's workouts to read (default "running").

    Returns:
        - window: start_after and start_before of the recent window.
        - runs, runs_with_splits: all the athlete's runs, and how many carry
          splits. recent_runs, recent_runs_with_splits: the same within the
          window.
        - efforts: one entry per distance, shortest first: `distance` ("1k",
          "5k", "10k", "half_marathon", "marathon"; the last four are what
          calculate_pace takes as `race`), `distance_m`, `all_time`,
          `recent`, `new_best`, `improved_by`. `all_time` and `recent` are
          null when no run is long enough, otherwise: `time` (seconds) and
          `time_text` ("26:40"), `pace` (seconds per km) with `pace_per_km`
          and `pace_per_mile` ("5:20", "8:35"), `start_distance` (meters
          into the run), `started_at`, `runs`, and `workout` (`id`,
          `start_date`, `title`, `total_distance` in meters).

        Quote time_text and the pace that matches the athlete's `units`
        (get_plan_context); do not convert the seconds yourself.
    """
    try:
        result = await client.get_best_efforts(
            activity_type=activity_type,
            days=days,
            start_after=start_after,
            start_before=start_before,
        )
        if isinstance(result, dict):
            for entry in result.get("efforts") or []:
                if isinstance(entry, dict):
                    _readable(entry.get("all_time"))
                    _readable(entry.get("recent"))
        return result
    except Exception as e:
        logger.exception(f"Error in get_best_efforts: {e}")
        return {"error": str(e)}


@workouts_router.tool(**reads("Workout heart rate"))
@text_result
async def get_workout_heartrate(
    workout_id: str,
    max_samples: Annotated[int | None, Field(ge=1, le=5000)] = 500,
) -> dict | list:
    """
    Get the heart rate series recorded during a workout.

    Args:
        workout_id: UUID of the workout.
        max_samples: Cap on series length (default 500, max 5000; null for the
            raw series). Longer series are downsampled by averaging over
            evenly-sized time buckets, so shape and peaks survive — raw counts
            grow with workout duration (a 3 h run is ~2000 samples).

    Returns:
        List of {timestamp, value} heart rate samples in workout order.
    """
    try:
        return await client.get_workout_heartrate(workout_id, max_samples=max_samples)
    except Exception as e:
        logger.exception(f"Error in get_workout_heartrate: {e}")
        return {"error": str(e)}


def _readable_step(step: dict) -> None:
    """Add a step's pace and its pace target written out in both units, slow
    end last, so they are quoted and not converted by hand."""
    per_mile = METERS_PER_MILE / 1000.0
    pace = step.get("pace")
    if isinstance(pace, (int, float)) and pace > 0:
        step["pace_per_km"] = clock(pace)
        step["pace_per_mile"] = clock(pace * per_mile)
    target = step.get("target")
    if isinstance(target, dict) and target.get("pace_fast") and target.get("pace_slow"):
        fast, slow = target["pace_fast"], target["pace_slow"]
        target["pace_per_km"] = f"{clock(fast)}-{clock(slow)}"
        target["pace_per_mile"] = f"{clock(fast * per_mile)}-{clock(slow * per_mile)}"


@workouts_router.tool(**reads("Workout intervals"))
@text_result
async def get_workout_activities(workout_id: str) -> dict | list:
    """
    Get the steps of a structured workout (warmup, reps, recoveries,
    cooldown), what was planned next to what was run. This is the tool that
    answers "did I hit the reps?".

    The watch leaves one record per step it ran; the server joins them to the
    session the workout counts for. Each step is held against its own target.
    There is no verdict on the whole run here: whether the run matched its
    session is plan_deviation (get_recent_runs).

    Args:
        workout_id: UUID of the workout.

    Returns:
        - matched: true when the steps are those of the planned session,
          repeats counted out, in order, with steps that were not run
          included. False when they could not be joined; reason says why, and
          steps then holds only what the watch recorded, with role, goal and
          target null. Do not work out yourself which step was which: say
          that the plan and the run cannot be compared step by step.
        - reason: null, or
            no_session: the workout counts for no planned session.
            session_gone: that session was deleted, and what it was when it
              was run is not known.
            no_steps_recorded: the watch wrote no steps (the session was not
              run with the watch's steps, or another app or device recorded
              it).
            no_planned_steps: the session has no steps stored.
            session_changed: the session's steps were edited, and the watch
              may have run the version before the edit.
            steps_differ: the records do not fit the session as it is stored
              now, so the watch ran something else (an edit since, or a step
              the watch did not record).
        - session_id, session_name.
        - steps, each with:
            role: warmup, work, recovery or cooldown.
            block, repeat, repeats: which block of the session (from 1; null
              for warmup and cooldown) and which repeat of how many. Rep 3 of
              6 is repeat 3, repeats 6.
            goal: type (distance in metres, time in seconds, energy in kcal,
              open) and value.
            target: null when the step had none. type speed: min and max in
              m/s, and the same as a pace, pace_per_km and pace_per_mile
              ("4:55-5:10"). heartRate, cadence, power: min and max.
              heartRateZone, powerZone: zone.
            state: done, short (stopped before its goal), not_run, or null
              when that cannot be said.
            started_at, distance (metres), duration (seconds, without
              pauses), pace (seconds per km, also written out as pace_per_km
              and pace_per_mile), average_heart_rate.
            in_target, off_target: whether the step's average was inside its
              target, and if not on which side: faster, slower, lower,
              higher. On a step whose state is short this is about the part
              that was run: such a rep was cut short, not hit. Null when
              there is no target, less than half the step was run, a heart
              rate target is on a step under 5 minutes, or the target is a
              zone, cadence or power, which the server cannot judge.

    How to read them:
      - Pace over a short rep comes from GPS and is noisy. Over 200 to 400 m
        an error of 5 to 10 seconds per km is ordinary, and trees, tall
        buildings and a track's bends make it worse. Do not make anything of
        a rep that is a few seconds outside its target; look at the reps
        together, and at how the athlete felt.
      - average_heart_rate covers the whole step, and heart rate takes a
        minute or more to climb. On a short rep it reads low whatever the
        effort, and on a short recovery high, so do not judge it there.
      - Uphill, in heat or into wind, a slower rep can be the right effort.
      - Quote the pace that matches the athlete's `units` (get_plan_context).
    """
    try:
        result = await client.get_workout_steps(workout_id)
        if isinstance(result, dict):
            for step in result.get("steps") or []:
                if isinstance(step, dict):
                    _readable_step(step)
        return result
    except Exception as e:
        logger.exception(f"Error in get_workout_activities: {e}")
        return {"error": str(e)}


@workouts_router.tool(**replaces("Delete a workout", repeatable=True))
@text_result
async def delete_workout(workout_id: str) -> dict | list:
    """Delete a recorded workout by ID.

    This permanently removes a HealthKit workout record from the database.
    The workout can be re-synced from the iPhone if needed.

    Args:
        workout_id: UUID of the workout to delete.

    Returns:
        Confirmation with the deleted workout ID.
    """
    try:
        return await client.delete_workout(workout_id)
    except Exception as e:
        logger.exception(f"Error in delete_workout: {e}")
        return {"error": str(e)}


@workouts_router.tool(**reads("Training summary"))
@text_result
async def get_training_summary(
    activity_type: RecordedActivity | None = None,
    period: SummaryPeriod = "month",
    start_after: str | None = None,
    start_before: str | None = None,
    limit: Annotated[int, Field(ge=1, le=500)] = 52,
) -> dict | list:
    """
    Get aggregated training summary grouped by time period, newest first.

    Args:
        activity_type: Filter by activity type (e.g. "running"). Omit for all types.
        period: Grouping period - one of "week", "month", or "year" (default "month").
        start_after: Only aggregate workouts starting after this datetime (ISO 8601).
        start_before: Only aggregate workouts starting before this datetime (ISO 8601).
        limit: Max rows returned (default 52, max 500). One row per period ×
               activity_type, newest first — without activity_type a period
               spans multiple rows. History past the limit stays reachable by
               paging back with start_before.

    Returns:
        List of summary objects, each with: period, activity_type, count,
        total_distance, total_duration, avg_distance, avg_duration, total_energy_burned.
        `period` is the first day of the week (Monday), month or year, and
        a workout counts in the period its local_date falls in (see
        get_recent_runs), so the weeks are the athlete's own.

        When `limit` cut the list short the answer is an object instead:
        `truncated` says what is missing and how to get it, `items` is the list.
    """
    try:
        return await up_to(
            limit,
            500,
            lambda n: client.get_workout_summary(
                activity_type=activity_type,
                period=period,
                start_after=start_after,
                start_before=start_before,
                limit=n,
            ),
            "newest rows",
            "The last period here can lack some of its activities. For older periods, set "
            "start_before to the day after that last period ends: it then comes first, complete.",
        )
    except Exception as e:
        logger.exception(f"Error in get_training_summary: {e}")
        return {"error": str(e)}


@workouts_router.tool(**reads("Training load"))
@text_result
async def get_training_load(
    weeks: Annotated[int, Field(ge=1, le=53)] = 8,
    end_date: str | None = None,
    timezone: str | None = None,
    include_daily: bool = True,
) -> dict | list:
    """
    How hard the athlete has actually been training, day by day and week by
    week across every activity, and how the last 7 days compare with their
    usual week. Read-only.

    Look at it before adding volume or intensity, after a break, an illness
    or a missed week, when the athlete says they are tired, and in a weekly
    review. get_training_summary gives distance and time; this adds how hard
    it was, and counts rides, walks and gym sessions next to the runs.

    How it is worked out:
      - A workout's load is its effort (1-10) times its minutes: a 50 minute
        run at effort 6 is 300. Effort is the athlete's own rating when they
        gave one, otherwise the watch's estimate. The number has no unit and
        only means something next to this athlete's other weeks.
      - A workout with no effort score is NOT in the load. It is counted in
        unscored_workouts and unscored_minutes, and its time is in minutes.
        The watch scores what it records itself; workouts another app wrote
        to Apple Health (Hevy strength, Strava, a stretching app) usually
        have none. So read load and minutes together: a week with a lot of
        unscored time was not a light week.
      - A workout belongs to the day it started on where it was recorded.
        One that names no zone, and today, follow the athlete's zone. Weeks
        run Monday to Sunday.

    Args:
        weeks: Calendar weeks to return, ending with the week of end_date
               (default 8, max 53).
        end_date: Last day (YYYY-MM-DD). Defaults to today.
        timezone: Leave this out: days then follow the zone on the athlete's
                  account (UTC when they set none). Give an IANA zone (e.g.
                  "Europe/Amsterdam") only to count today, and workouts that
                  name no zone, somewhere else.
        include_daily: False leaves the day-by-day series out, for a long
                       window where the weeks are enough.

    Returns:
        Object with:
        - totals: load, minutes, workouts, unscored_workouts,
          unscored_minutes for the whole window; scored_workouts, of which
          rated_workouts used the athlete's rating and estimated_workouts
          the watch's estimate; by_activity, the same tally per activity
          type ("running", "walking", "traditionalStrength", ...).
        - comparison:
            recent: the last 7 complete days (today is left out, so a
              morning before the day's run does not read as a light week).
            baseline: the 28 days before those, with load_per_week and
              minutes_per_week, the usual week. The 7 days are not part of
              their own baseline.
            ratio: recent.load / baseline.load_per_week, and change_percent,
              the same as a percentage above or below the usual week.
            by_activity: recent against usual per activity type, so the
              running load can be read on its own; minutes are there for
              activities that are never scored.
            status: "ok"; "not_enough_history" (under 28 days since the
              athlete's first workout: no baseline and no ratio, do not
              make one up); "no_baseline" (nothing scored in the 28 days
              before: a break, or only unscored workouts, see
              baseline.workouts).
            history_days: days since their first recorded workout.
        - weekly: newest first. week_start, week_end, days, complete (false
          for the week still in progress: do not read it as a light week),
          the tally, days_without_workout, by_activity.
        - daily: newest first, every day of the window. load, minutes,
          workouts, unscored_workouts and load_by_activity (null for an
          activity done that day without a score).

    How to talk about it:
      - As context, in plain words: "you did about 40% more than your usual
        week", "running is about where it has been, the extra is two long
        walks". Say what it is made of when it matters (effort times
        minutes, from their watch).
      - It is NOT a risk score. Do not call a ratio safe or dangerous, do
        not quote a "safe zone" or a threshold for it, and do not predict
        injury from it: the research behind such zones (the acute:chronic
        workload ratio) is contested, and effort scores are subjective. A
        big jump is a reason to ask how they feel and to look at sleep,
        resting heart rate and what is planned next, not a verdict.
      - A long easy walk carries a lot of load here (3 hours at effort 3
        outweighs a hard hour's run), so look at by_activity before saying
        the week was hard.
      - days_without_workout counts days with nothing recorded at all; a
        day with only ten minutes of stretching is not one of them.
      - Never ask the athlete to start rating workouts or to record
        differently so that the number fills in.
    """
    try:
        return await client.get_training_load(
            weeks=weeks,
            end_date=end_date,
            timezone=timezone,
            daily=include_daily,
        )
    except Exception as e:
        logger.exception(f"Error in get_training_load: {e}")
        return {"error": str(e)}
