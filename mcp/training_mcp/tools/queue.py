"""MCP tools for managing the training queue."""

import logging
import uuid
from typing import Annotated

from training_mcp.router import Router
from pydantic import Field

from training_mcp.annotations import adds, reads, replaces, sets
from training_mcp.cut_lists import up_to
from training_mcp.schemas import (
    ActivityType,
    BatchWorkoutItem,
    IntervalBlock,
    IsoDateTime,
    JsonTolerant,
    Location,
    QueueStatus,
    WorkoutStep,
    dump_step,
)
from training_mcp.services.api_client import client
from training_mcp.wire import text_result

logger = logging.getLogger(__name__)

queue_router = Router(name="Queue Tools")


@queue_router.tool(**reads("Workouts waiting for the phone"))
@text_result
async def get_pending_workouts() -> dict | list:
    """
    Get all pending workout queue items waiting to be processed.

    Returns:
        List of pending queue items, each with: id, activity_type, title,
        description, workout_data, status, planned_shoe_id, optional,
        created_at, fetched_at, completed_at. `planned_shoe_id` is the pair of
        shoes picked for the session ahead of the run (an id from get_shoes),
        null when none is; plan_shoe sets it. `optional` is true for a session the athlete may leave out (see
        create_workout): not done, it is not a missed one.
    """
    try:
        return await client.get_pending_queue()
    except Exception as e:
        logger.exception(f"Error in get_pending_workouts: {e}")
        return {"error": str(e)}


@queue_router.tool(**reads("Queued workouts"))
@text_result
async def list_queued_workouts(
    status: QueueStatus | None = None,
    limit: Annotated[int, Field(ge=1, le=200)] = 50,
) -> dict | list:
    """
    List all queued workouts, including ones already synced to Apple Watch.

    Use this to find the UUID of a workout that has been synced, so you can
    issue edit or delete actions against it. That UUID is the item's own
    `id`. The `id` inside its `workout_data` is a different one and not the
    session's.

    Args:
        status: Optional filter — "pending", "fetched", "synced",
            "completed", or "skipped". Omit to return all items.
        limit: Max number of items to return (default 50, max 200).

    Returns:
        List of queue items sorted by creation date (newest first), each with:
        id, activity_type, title, description, workout_data, status,
        planned_shoe_id, optional, created_at, fetched_at, completed_at.
        `planned_shoe_id` is the pair of shoes picked for the session ahead of
        the run (an id from get_shoes), null when none is; plan_shoe sets it.
        `optional` is true for a session the athlete may leave out (see
        create_workout): not done, it is not a missed one.

        When `limit` cut the list short the answer is an object instead:
        `truncated` says what is missing and how to get it, `items` is the list.
    """
    try:
        return await up_to(
            limit,
            200,
            lambda n: client.list_queue(status=status, limit=n),
            "most recently created items",
            "A session that is not here can still exist: filter by status, or use "
            "get_plan_workouts for all sessions of one plan.",
        )
    except Exception as e:
        logger.exception(f"Error in list_queued_workouts: {e}")
        return {"error": str(e)}


@queue_router.tool(**adds("Queue a workout"))
@text_result
async def create_workout(
    activity_type: ActivityType,
    display_name: str,
    location: Location,
    scheduled_date: IsoDateTime,
    blocks: list[IntervalBlock],
    warmup: JsonTolerant[WorkoutStep | None] = None,
    cooldown: JsonTolerant[WorkoutStep | None] = None,
    description: str | None = None,
    plan_id: str | None = None,
    optional: bool = False,
) -> dict | list:
    """
    Create a structured workout and queue it for the user's Apple Watch.

    Full WorkoutKit support: repeatable interval blocks, warmup/cooldown steps,
    goals (distance / time / energy / open), and an optional per-step ALERT that
    coaches effort on the watch — pace/speed range, heart-rate range (BPM),
    heart-rate ZONE (1-5), cadence, or running power. E.g. a Zone 2 base run is
    a single time- or distance-goal step with alert
    {"type": "heartRateZone", "zone": 2}. WorkoutKit allows one alert per step.

    The exact structure of blocks/steps/goals/alerts is defined in this tool's
    input schema. The workout appears on the watch after the iPhone app syncs.

    Args:
        activity_type: Sport for the WorkoutKit session.
        display_name: Name shown on Apple Watch (e.g. "6x400m Intervals", "Tempo Run").
        location: Where the workout happens (affects GPS).
        scheduled_date: When the workout should appear, ISO 8601 (e.g. "2026-03-18T07:00:00+01:00"):
            the athlete's local time with its UTC offset (timezone_hint in
            get_plan_context).
        blocks: Interval blocks, each repeated `iterations` times.
        warmup: Optional warmup step (goal + optional alert).
        cooldown: Optional cooldown step (goal + optional alert).
        description: Optional text description of the workout.
        plan_id: Optional UUID of the training plan this workout belongs to.
        optional: True for a session the athlete may leave out, such as an
            extra easy run for a week that goes well. It goes on the watch
            like any other and counts like any other when it is done. When
            its day passes without it, it is not a missed session: the app
            does not ask the athlete why, get_missed_workouts leaves it out,
            and the plan's progress has it with the sessions let go. Use it
            when the athlete says a run is optional or you plan one as a
            bonus, and build the week so that it works without it. The
            schedule check still counts its distance, so the week is sound
            when the athlete does run it.

    Returns:
        The created queue item object, plus a `validation` list of
        schedule-soundness warnings (ramp rate vs the athlete's actual
        4-week baseline, back-to-back hard days, guardrail breaches, …)
        covering the athlete's whole upcoming schedule. ALWAYS review it:
        resolve `critical` warnings (adjust and re-queue, or get the
        athlete's explicit sign-off); mention `warn` items to the athlete.
        Warnings never block creation.

    Example — 6x400m intervals with 800m warmup and cooldown:
        activity_type: "running"
        display_name: "6x400m Intervals"
        location: "outdoor"
        scheduled_date: "2026-03-18T07:00:00+01:00"
        warmup: {"goal": {"type": "distance", "value": 800, "unit": "meters"}}
        blocks: [
            {
                "iterations": 6,
                "steps": [
                    {
                        "purpose": "work",
                        "goal": {"type": "distance", "value": 400, "unit": "meters"},
                        "alert": {"type": "speed", "min": 4.5, "max": 5.0, "unit": "metersPerSecond"}
                    },
                    {
                        "purpose": "recovery",
                        "goal": {"type": "distance", "value": 400, "unit": "meters"}
                    }
                ]
            }
        ]
        cooldown: {"goal": {"type": "distance", "value": 800, "unit": "meters"}}

    Example — 20-minute tempo run:
        activity_type: "running"
        display_name: "20min Tempo"
        location: "outdoor"
        scheduled_date: "2026-03-19T07:00:00+01:00"
        warmup: {"goal": {"type": "distance", "value": 1600, "unit": "meters"}}
        blocks: [
            {
                "iterations": 1,
                "steps": [
                    {
                        "purpose": "work",
                        "goal": {"type": "time", "value": 20, "unit": "minutes"},
                        "alert": {"type": "heartRateZone", "zone": 4}
                    }
                ]
            }
        ]
        cooldown: {"goal": {"type": "distance", "value": 1600, "unit": "meters"}}
    """
    try:
        workout_data = {
            "id": str(uuid.uuid4()),
            "displayName": display_name,
            "activityType": activity_type,
            "location": location,
            "scheduledDate": scheduled_date,
            "blocks": [b.model_dump(exclude_none=True) for b in blocks],
            "warmup": dump_step(warmup),
            "cooldown": dump_step(cooldown),
        }
        return await client.create_queue_item(
            activity_type=activity_type,
            title=display_name,
            description=description,
            workout_data=workout_data,
            plan_id=plan_id,
            optional=optional,
        )
    except Exception as e:
        logger.exception(f"Error in create_workout: {e}")
        return {"error": str(e)}


@queue_router.tool(**replaces("Change a queued workout", repeatable=True))
@text_result
async def update_queued_workout(
    item_id: str,
    display_name: str | None = None,
    activity_type: ActivityType | None = None,
    location: Location | None = None,
    scheduled_date: IsoDateTime | None = None,
    blocks: JsonTolerant[list[IntervalBlock] | None] = None,
    warmup: JsonTolerant[WorkoutStep | None] = None,
    cooldown: JsonTolerant[WorkoutStep | None] = None,
    clear_warmup: bool = False,
    clear_cooldown: bool = False,
    description: str | None = None,
    plan_id: str | None = None,
    optional: bool | None = None,
) -> dict | list:
    """
    Update an existing queued workout. Only provided fields are changed.

    Use this to reschedule a workout, change the interval structure,
    rename it, or modify any part of the composition before it syncs
    to Apple Watch. Steps support the same goals and alerts (incl.
    heart-rate zones) as create_workout — see that tool's input schema.

    It changes the queue, which the phone reads once. A session the phone
    already has (status "fetched" or "synced") stays as it was on the watch:
    use edit_scheduled_workout for that one. `optional` is the exception: it
    is not on the watch, so it is changed here for a session in any status.

    Args:
        item_id: UUID of the queue item (from get_pending_workouts).
        display_name: New name shown on Apple Watch.
        activity_type: New activity type (running, cycling, etc.).
        location: New location ("outdoor" or "indoor").
        scheduled_date: New date and time, local with its UTC offset, as in
            create_workout.
        blocks: New interval blocks (replaces all existing blocks).
        warmup: New warmup step (omit to leave unchanged).
        cooldown: New cooldown step (omit to leave unchanged).
        clear_warmup: Set true to remove the existing warmup.
        clear_cooldown: Set true to remove the existing cooldown.
        description: New text description.
        plan_id: UUID of the training plan to assign this workout to.
        optional: True makes it a session the athlete may leave out, false an
            ordinary one again (see create_workout). Omit to leave it as it
            is.

    Returns:
        The updated queue item object. `watch_note` is added when the phone
        already had the session, so that this change did not reach the watch.
    """
    try:
        # Read back the current item so the fields we aren't changing survive.
        # This MUST cover every status, not just "pending": the app flips items
        # pending -> synced within minutes, so a pending-only read found
        # nothing, started from {}, and the PATCH below then overwrote
        # workout_data with a blob missing displayName/activityType/location/
        # warmup/cooldown — and nulled scheduled_date, which the backend
        # re-derives from the blob unconditionally.
        current = await client.list_queue(limit=200)
        existing_data = None
        for item in current if isinstance(current, list) else []:
            if str(item.get("id")) == item_id.strip().lower():
                existing_data = dict(item.get("workout_data") or {})
                break

        if existing_data is None:
            return {
                "error": (
                    f"Queue item {item_id} not found in the 200 most recent items — "
                    "refusing to update, because writing a composition without the "
                    "current one would silently drop its unspecified fields. Check "
                    "the id with list_queued_workouts."
                )
            }

        # Update workout_data fields
        updated = False
        if display_name is not None:
            existing_data["displayName"] = display_name
            updated = True
        if activity_type is not None:
            existing_data["activityType"] = activity_type
            updated = True
        if location is not None:
            existing_data["location"] = location
            updated = True
        if scheduled_date is not None:
            existing_data["scheduledDate"] = scheduled_date
            updated = True
        if blocks is not None:
            existing_data["blocks"] = [b.model_dump(exclude_none=True) for b in blocks]
            updated = True
        if warmup is not None or clear_warmup:
            existing_data["warmup"] = dump_step(warmup)
            updated = True
        if cooldown is not None or clear_cooldown:
            existing_data["cooldown"] = dump_step(cooldown)
            updated = True

        result = await client.update_queue_item(
            item_id=item_id.strip().lower(),
            activity_type=activity_type,
            title=display_name,
            description=description,
            workout_data=existing_data if updated else None,
            plan_id=plan_id,
            optional=optional,
        )
        if updated and isinstance(result, dict) and result.get("status") in ("fetched", "synced"):
            result["watch_note"] = (
                "The phone already has this session, so the watch still shows it as it was. "
                "Send the same change with edit_scheduled_workout."
            )
        return result
    except Exception as e:
        logger.exception(f"Error in update_queued_workout: {e}")
        return {"error": str(e)}


@queue_router.tool(**sets("Set a queued workout's status"))
@text_result
async def update_workout_status(item_id: str, status: QueueStatus) -> dict | list:
    """
    Update the status of a queue item.

    Lifecycle: pending -> fetched -> synced -> completed. "skipped" retires
    the item (the watch endpoints stop serving it and it no longer counts as
    a schedule collision) — normally set via missed-workout feedback with
    action "skip", but it can be set directly here too.

    Args:
        item_id: UUID of the queue item.
        status: New status. Setting "fetched" records the fetch timestamp;
                "completed" records the completion timestamp.

    Returns:
        The updated queue item object.
    """
    try:
        return await client.update_queue_status(item_id=item_id, status=status)
    except Exception as e:
        logger.exception(f"Error in update_workout_status: {e}")
        return {"error": str(e)}


@queue_router.tool(**adds("Queue several workouts"))
@text_result
async def batch_create_workouts(workouts: list[BatchWorkoutItem]) -> dict | list:
    """
    Queue multiple workouts for Apple Watch in a single call.

    Use this instead of calling create_workout repeatedly when you need to
    schedule an entire training plan (e.g. 4 weeks of workouts). Each workout
    supports the same full composition as create_workout: interval blocks,
    warmup/cooldown, goals (distance/time/energy/open), and per-step alerts —
    pace/speed range, heart-rate range, heart-rate zone (1-5), cadence, power.

    Args:
        workouts: Workouts to queue — see the input schema for the full
            structure. Omit workoutData.id to have a UUID generated per
            workout. Set planId to link a workout to a training plan, and
            optional to true for a session the athlete may leave out (see
            create_workout).

    Example:
        workouts: [
            {
                "activityType": "running",
                "title": "Easy Z2 5K",
                "workoutData": {
                    "displayName": "Easy Z2 5K",
                    "activityType": "running",
                    "location": "outdoor",
                    "scheduledDate": "2026-03-20T07:00:00+01:00",
                    "blocks": [{"iterations": 1, "steps": [{"purpose": "work",
                        "goal": {"type": "distance", "value": 5000, "unit": "meters"},
                        "alert": {"type": "heartRateZone", "zone": 2}}]}]
                }
            }
        ]

    Returns:
        Object with `items` (the created queue items) and `validation` — a
        list of schedule-soundness warnings (ramp rate vs the athlete's
        actual 4-week baseline, missing down weeks, long-run share,
        back-to-back hard days, taper shape, guardrail breaches, …) covering
        the athlete's whole upcoming schedule. ALWAYS review it after
        queueing a plan: resolve `critical` warnings (adjust and re-queue,
        or get the athlete's explicit sign-off); mention `warn` items.
        Warnings never block creation.
    """
    try:
        items: list[dict] = []
        for w in workouts:
            comp = w.workoutData
            if comp.id is None:
                comp = comp.model_copy(update={"id": str(uuid.uuid4())})
            body: dict = {
                "activityType": w.activityType,
                "title": w.title,
                "workoutData": comp.wire_dict(),
            }
            if w.description is not None:
                body["description"] = w.description
            if w.planId is not None:
                body["planId"] = w.planId
            if w.optional:
                body["optional"] = True
            items.append(body)
        return await client.create_queue_items_batch(items)
    except Exception as e:
        logger.exception(f"Error in batch_create_workouts: {e}")
        return {"error": str(e)}
