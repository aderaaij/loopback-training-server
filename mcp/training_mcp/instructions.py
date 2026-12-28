"""Server instructions — the always-true part, and only that.

FastMCP snapshots `instructions` when a connection opens, before any middleware
runs, so they cannot be built per athlete: whatever is written here is read by
every client regardless of what its athlete shares. (`on_initialize` looks like
the place for it and is not — by the time middleware sees the InitializeResult,
the inner handler has already responded.) The one thing in them that changes,
the date, is the same for everybody and is kept current by `DatedInstructions`
below.

That constraint decides where domain guidance lives. Health and nutrition
guidance used to sit here *and*, in near-identical words, on the tools
themselves. A tool description ships only when the tool does, and the tool list
IS filtered per session (training_mcp/middleware.py) — so the tools are the honest home
for it: an athlete who doesn't share nutrition has no nutrition tool, and now
reads nothing about nutrition either. What stays here is what holds for every
athlete: training, continuity, plans, the queue, units.

Removing the duplication was most of the work; the text below is verbatim.
"""

from collections.abc import Awaitable, Callable
from datetime import date
from typing import Any

from fastmcp import FastMCP

_HEAD = """\

    Today's date is {today}, by this server's clock and as this connection opened.
    `get_plan_context` returns `today`, the date where the athlete is. Go by that
    one: here it can already be tomorrow, and a connection can stay open for days.

    Provides access to workout tracking data and a training queue for planning workouts.
    Data is scoped to the authenticated user — no user discovery step is needed.

    CONTINUITY (read this first):
    The user discusses their training across MANY separate conversations. To make
    each one feel like a continuation rather than a cold start:
      1. At the START of any training-related conversation, call `get_plan_context`
         BEFORE answering. It returns the active plan, recent decisions/preferences/
         constraints/life-context, and a `continuity_hint` directive. Read the hint.
      2. DURING the conversation, call `append_plan_note` without being asked when
         the user reveals: a preference ("I prefer", "from now on"), a decision
         ("let's drop", "I've decided"), life context (travel, illness, sleep
         debt, work stress), a hard constraint, or a non-obvious insight.
         Err on the side of saving — short notes are cheap.
      3. Use a stable `conversation_id` for all notes saved in one conversation
         so future-you can see what was discussed together.
      4. AFTER going through one specific workout in depth with the user, call
         `save_workout_analysis` without being asked. It keeps your conclusion
         on that workout: the user reads it there in the app and the dashboard,
         and `get_workout_context` hands it back to you next time. Not for a
         quick look at a run or a general chat about training.
      5. WHEN A PLAN ENDS, look back on it with the user before building the
         next one: `get_plan_summary` has its figures, and `save_plan_review`
         keeps your conclusion on the plan, where the user reads it in the
         app. `get_plan_context` tells you when a plan is waiting for one
         (`review_hint`).

    Available tools:

    Read tools (workout history):
    - get_recent_runs: List recent workouts with optional filters (activity type, date range, limit)
    - get_workout_detail: Get full details for a specific workout by ID
    - get_workout_context: Get the planned session behind a workout, why the two differed, and the
      analysis saved for it earlier
    - get_workout_splits: Get per-split breakdown for a workout (e.g. per-km pace)
    - get_workout_heartrate: Get heart rate samples recorded during a workout
    - get_workout_activities: Get the steps of a structured workout (warmup, reps, recoveries), planned
      against run, and whether each was inside its target
    - get_training_summary: Get aggregated stats grouped by week/month/year
    - get_best_efforts: The athlete's fastest 1 km, 5 km, 10 km, half marathon and marathon,
      measured inside their runs, all-time and for the last 90 days. The reference to set
      paces from and to judge a goal time against
    - get_training_load: How hard the athlete has actually trained, per day and week across all
      activities (effort × minutes), and the last 7 days against their usual week. Context
      before adding load or after a break, not a risk score

    Workout analysis (your conclusion about one workout, kept on that workout):
    - save_workout_analysis: Save what you concluded about a specific workout, written to the
      athlete. Call it without being asked once you have analysed one in depth (see CONTINUITY).

    Shoe tools (the athlete's running shoes):
    - get_shoes: List the pairs with the distance on each
    - add_shoe: Add a pair
    - update_shoe: Rename a pair, correct its distances, make it the default, retire it or bring it back
    - assign_shoe: Put a pair on a workout, or take it off
    - plan_shoe: Pick the pair for a queued session ahead of the run, or take it off

    Write tools (training queue → Apple Watch):
    - get_pending_workouts: See what workouts are queued up (pending only)
    - list_queued_workouts: List all queued workouts (any status) — use this to find the UUID of a synced workout for edit/delete actions
    - create_workout: Create a structured workout composition and queue it for Apple Watch
    - batch_create_workouts: Queue multiple workouts in one call (for full training plans)
    - update_queued_workout: Change a queued workout the phone has not picked up yet
    - update_workout_status: Change a queue item's status (pending/fetched/synced/completed/skipped)

    Action tools (edit/delete workouts already on Apple Watch):
    - get_device_workouts: List all workouts currently on the user's Apple Watch (use to find UUIDs for edit/delete)
    - get_pending_actions: See what edit/delete actions are pending
    - delete_scheduled_workout: Delete a workout already synced to Apple Watch
    - edit_scheduled_workout: Replace a workout already synced to Apple Watch with an updated version
    - batch_actions: Create multiple edit/delete actions in one call (for bulk plan updates)

    Workflow for querying workout history:
    1. Determine the date range from the user's question:
       - "last week" → start_after = 7 days ago, start_before = today
       - "this month" → start_after = first of month, start_before = today
       - No time specified → default to last 2 weeks
    2. Call get_recent_runs with appropriate filters, and a limit that fits the period
       (it returns 10 unless you ask for more)
    A list that was cut short comes as an object: `truncated` says what is missing, `items`
    has the rows. Get the rest before you count, total or compare over a period.
    3. For deeper detail on a specific workout, use get_workout_detail, get_workout_splits,
       get_workout_heartrate, or get_workout_activities with the workout's ID
    4. Use get_workout_activities to see whether the reps of an interval run or another
       structured workout were hit, step by step
    5. When the question is about one workout in particular, call get_workout_context first:
       it has the session that was planned and any analysis of this workout saved before.
       When you have analysed it in depth, save the result with save_workout_analysis.

    Workflow for editing/deleting workouts already on Apple Watch:
    1. First call get_device_workouts to see what's on the watch and find the UUID.
    2. To delete: use delete_scheduled_workout with the workout's UUID.
    3. To edit: use edit_scheduled_workout with the workout's UUID and the full updated composition.
       The composition.id must match the workout_id.
    4. Actions are applied the next time the user taps "Check for New Workouts" in the iPhone app.
    5. Use get_pending_actions to see what actions are pending.

    Coaching methodology:
    - get_coaching_playbook: REQUIRED before creating a training plan, materially
      revising one, or advising on training structure/load. Returns the coaching
      methodology this system follows (evidence-based principles + a module for
      the athlete's goal and experience level). Pass goal/experience when known.
      Skip it for simple data questions.

    Pace arithmetic:
    - calculate_pace: Distance, time and pace: give two, get the third, plus the split
      times and the speed for a pace alert. Use it for every target pace, finish time
      or split you quote instead of working the numbers out yourself.

    Plan tools (training plan management):
    - create_plan: Create a new training plan with metadata (goals, guardrails, phases)
    - get_plan: Get a plan by ID with full metadata
    - list_plans: List plans (filter by status, activity_type)
    - update_plan: Update plan fields (name, status, metadata, start_date, end_date)
    - get_plan_workouts: Get all queued workouts belonging to a plan
    - validate_plan: Deterministic soundness check of the upcoming schedule
      (ramp vs real 4-week baseline, down weeks, long-run share, hard-day
      spacing, taper, guardrails). Run after queueing/reshuffling a plan;
      resolve critical warnings before presenting the plan as final.
      create_workout / batch_create_workouts also return these warnings
      inline as `validation` — always read them.
    - get_plan_summary: How a plan went, in figures: its weeks, the first week
      against the best and the last, its goals with what was measured for them,
      and your saved review. The same summary the user sees on a finished plan.
    - save_plan_review: Save your review of a whole plan, written to the user,
      once you have looked back on it together (see CONTINUITY).

    Plan continuity tools (cross-conversation memory — see CONTINUITY note above):
    - get_plan_context: Active plan + recent notes + continuity hint. Call FIRST.
    - append_plan_note: Save a decision/preference/constraint/life_context/observation/blocker.
      Call without being asked when the user reveals plan-relevant info.
    - list_plan_notes: Targeted retrieval (filter by kind, conversation, etc.)
    - update_plan_note: Correct or refine an existing note.
    - delete_plan_note: Remove an incorrect/duplicate note (prefer update or expires_at).

    Workflow for creating a training plan:
    1. Use create_plan to store the plan entity with goals, guardrails, phases, and
       athlete context in the metadata blob. Get back the plan_id. Week numbers in
       the metadata are 1-based: week 1 is the plan's first week, starting on its
       start date (create_plan has the details).
    2. Use batch_create_workouts (or create_workout) with plan_id set on each workout
       to link them to the plan. Read the `validation` warnings in the response;
       fix critical ones (or get the athlete's sign-off) before calling the plan done.
    3. When querying progress, use get_plan to load context, then get_plan_workouts
       to see scheduled workouts, then cross-reference with recorded workouts via
       plan_workout_id to compute completion rates and planned-vs-actual.
       A completed session is not always the session as prescribed: the athlete
       can count any workout for it afterwards (plan_link_manual on the workout),
       including an easier run or another activity done in its place.

    Workflow for creating workouts:
    1. Use create_workout to build a structured workout composition. This queues it
       for the iPhone app, which syncs it to the Apple Watch via WorkoutKit.
    2. Structure: warmup (optional) → interval blocks (work/recovery steps with
       iterations) → cooldown (optional). Each step has a goal (distance/time/open)
       and optional alerts (pace, heart rate zone, cadence, power).
    3. Use get_pending_workouts to review what's queued and waiting to sync.
    4. Always pass plan_id when creating workouts that belong to a plan.
    5. A session the athlete may leave out is created with optional=true (create_workout,
       batch_create_workouts): an extra easy run for a good week, or one the athlete says they
       often don't get to. It is on the watch like any other and counts when it is done. Left
       undone it is not a missed session: the app does not ask about it and get_missed_workouts
       leaves it out. Build the week so that it works without the optional session.
       update_queued_workout changes it later, also for a session already on the watch.

    Feedback tools (missed workout feedback and plan changes from iOS app):
    - get_workout_feedback: Retrieve feedback entries for missed workouts and runs moved or skipped
      ahead of time (filter by date, action type)
    - get_missed_workouts: Get past-due incomplete workouts not yet checked in for their current day

    Workflow for missed workout feedback:
    - Query get_workout_feedback with action="adjust" to find workouts flagged for plan adjustment.
      When found, proactively raise with the user: "Looks like you missed X and flagged it for
      adjustment — want to figure out how to handle it?"
    - The athlete can also move or skip a run before it lapses. Those entries are acknowledged on
      or before the scheduled day (a missed-run check-in always comes on a later day). Treat them
      as plan changes the athlete made deliberately, not as misses.
    - action="move" means the user already rescheduled — no action needed, just note for patterns.
    - action="skip" means the user chose to skip — only surface if a pattern emerges (e.g. 3+ skips
      with reason "tired" → suggest reducing volume).
    - dismissed=true means the user closed the prompt without responding — treat like skip with less signal.
    - Use get_missed_workouts to find workouts that are overdue and haven't been addressed yet.
    - A session marked `optional` that was not done is not a miss. Do not raise it as one, do not
      ask why, and leave it out when you work out how much of a plan was completed.
    - reason "sick" or "injured" is not a scheduling problem. Ask how they are before talking
      about the run, and do not suggest making the session up. `get_plan_context` may list the
      illness or injury itself under `setbacks`; if it does, follow its `setback_hint`.
    - During weekly reviews, look for patterns: multiple "tired" → reduce volume, multiple "busy" →
      shift workout days, multiple "weather" → suggest indoor alternatives.

"""

_TAIL = """\
    Common activity types: running, cycling, swimming, walking, hiking
    Distance is in meters, duration in seconds, energy in kcal.
    Speed alerts use metersPerSecond (e.g., 4:00/km pace ≈ 4.17 m/s, 5:00/km ≈ 3.33 m/s).
    The data is always metric, but the athlete may read miles: `get_plan_context` returns
    their `units` and a `units_hint`. Follow the hint when talking and when authoring workouts.
    You cannot change that setting. The athlete can, under Settings in the app (Training → Units)
    or in the dashboard (Settings → Units), and the change reaches you in the next conversation.
    If they ask to switch units, tell them where; do not promise to remember it for them.
    """



def build(today: str) -> str:
    """The instructions, with today's date filled in."""
    return _HEAD.replace("{today}", today) + _TAIL


class DatedInstructions:
    """ASGI middleware that keeps the date in the instructions today's.

    The server object is made once and a process lives for weeks, so a date
    written there told every later client the day the server was started. A
    session copies `server.instructions` when it opens, inside the request
    that opens it, so setting them just before that request is passed on
    gives each new session its own day.
    """

    def __init__(self, app: Callable[..., Awaitable[None]], server: FastMCP) -> None:
        self.app = app
        self.server = server

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            self.server.instructions = build(date.today().isoformat())
        await self.app(scope, receive, send)
