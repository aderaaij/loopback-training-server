"""Importing a workout from a .fit or .gpx file."""

from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Query, status

from app.auth import CurrentUser
from app.database import DbSession
from app.models.workout import Workout
from app.recording import ACTIVITIES, Recording, UnreadableFile, as_upload
from app.routes.workouts import _store_workout
from app.schemas.workout import WorkoutCreate
from app.schemas.workout_import import ImportedWorkout, WorkoutImportRead
from app.tenancy import one_at_a_time
from app.workout_files import read_file
from app.workout_import import fill_in, find_twin

router = APIRouter()


def _import(db: DbSession, user, recording: Recording, chosen: str | None) -> ImportedWorkout:
    activity = recording.activity or chosen
    upload = as_upload(recording, activity or "other", user.id)
    about = {
        "activity_type": activity,
        "start_date": recording.start,
        "duration": upload["duration"],
        "total_distance": upload["totalDistance"],
    }
    # Looked for and stored in one go: two imports of a file at once, or one
    # while the phone uploads the same run, must not both find nothing.
    one_at_a_time(db, user)
    there = db.get(Workout, upload["id"]) or find_twin(db, user, recording.start, recording.end)
    if there is not None:
        filled = fill_in(db, there, upload["data"])
        found = {"workout_id": there.id, "activity_type": there.activity_type}
        db.commit()
        return ImportedWorkout(outcome="filled_in" if filled else "already_there", **{**about, **found})
    if activity is None:
        db.rollback()
        return ImportedWorkout(outcome="needs_activity", **about)
    workout = _store_workout(WorkoutCreate(**upload), db, user)
    return ImportedWorkout(outcome="added", workout_id=workout.id, **about)


@router.post("/import", response_model=WorkoutImportRead)
def import_workouts(
    db: DbSession,
    user: CurrentUser,
    file: Annotated[bytes, Body(media_type="application/octet-stream")],
    activity_type: Annotated[str | None, Query(description="For a file that does not say what it is")] = None,
):
    """Add the workouts in a .fit or .gpx file, sent as the body as it is
    (`Content-Type: application/octet-stream`). It may be packed: a .gz, or a
    zip with up to 20 of them. Sending a file twice adds nothing."""
    if activity_type is not None and activity_type not in ACTIVITIES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="There is no such kind of workout.")
    try:
        recordings = read_file(file)
    except UnreadableFile as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from None
    return WorkoutImportRead(workouts=[_import(db, user, recording, activity_type) for recording in recordings])
