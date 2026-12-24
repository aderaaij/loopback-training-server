"""Importing a workout from a .fit or .gpx file."""

from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Query, status

from app.auth import CurrentUser
from app.database import DbSession
from app.import_store import store_recording
from app.recording import ACTIVITIES, UnreadableFile
from app.schemas.workout_import import WorkoutImportRead
from app.workout_files import read_file

router = APIRouter()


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
    return WorkoutImportRead(workouts=[store_recording(db, user, recording, activity_type) for recording in recordings])
