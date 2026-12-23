"""Remembering that a session had been skipped while a workout counts for it.

A session goes to completed when a workout comes to count for it, and back
when none does any more. Back to skipped if it had been: otherwise the watch
is offered it again. The status alone forgets that, and a session the coach
took off the watch has no check-in to say so either. So a mark is kept in its
composition for as long as it is completed.
"""

from app.models.queue import WorkoutQueue

_SKIPPED_BEFORE = "skippedBefore"


def was_skipped(item: WorkoutQueue) -> bool:
    return bool((item.workout_data or {}).get(_SKIPPED_BEFORE))


def without_mark(composition: dict) -> dict:
    """The composition without that mark, for a copy of it."""
    return {k: v for k, v in composition.items() if k != _SKIPPED_BEFORE}


def set_status(item: WorkoutQueue, status: str) -> None:
    """Every change to or from completed goes through here, so a skipped
    session that a workout counted for can go back to being skipped."""
    if status != "completed" or item.status != "completed":
        _mark_skipped(item, status == "completed" and item.status == "skipped")
    item.status = status


def set_composition(item: WorkoutQueue, workout_data: dict) -> None:
    """A new composition for a session, which says nothing about whether it
    had been skipped, whatever it was copied from."""
    skipped = was_skipped(item)
    item.workout_data = workout_data
    _mark_skipped(item, skipped)


def _mark_skipped(item: WorkoutQueue, skipped: bool) -> None:
    if skipped:
        item.workout_data = {**(item.workout_data or {}), _SKIPPED_BEFORE: True}
    elif was_skipped(item):
        item.workout_data = {k: v for k, v in item.workout_data.items() if k != _SKIPPED_BEFORE} or None
