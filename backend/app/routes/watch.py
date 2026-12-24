"""What the Loopback app on a Garmin watch reads: the coming sessions, and each
as a FIT workout file the watch can open.

These two are all a `watch` token is good for (app/token_scope.py). The watch
sends its requests through the athlete's phone and has little memory, so the
list is short and small. Neither route writes anything, so asking twice is
harmless; both answers and their refusals are `no-store`, or a phone could
hand the watch yesterday's list. Every refusal is JSON with a `detail`, on the
file's route too: the watch app shows it.
"""

import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel

from app.auth import CurrentUser
from app.database import DbSession
from app.fit_workout import MEDIA_TYPE, NotAGarminWorkout, workout_file
from app.local_day import today_for
from app.watch_sessions import detail, session_for_watch, sessions_for_watch, short_name

router = APIRouter()

_NO_STORE = {"Cache-Control": "no-store"}


class WatchWorkout(BaseModel):
    id: uuid.UUID
    name: str
    date: date
    detail: str
    # Where its file is, on this server.
    file: str


class WatchWorkouts(BaseModel):
    today: date
    workouts: list[WatchWorkout]


@router.get("/workouts", response_model=WatchWorkouts)
def list_watch_workouts(response: Response, db: DbSession, user: CurrentUser):
    response.headers.update(_NO_STORE)
    miles = user.units == "imperial"
    return WatchWorkouts(
        today=today_for(user),
        workouts=[
            WatchWorkout(
                id=session.id,
                name=short_name(session),
                date=day,
                detail=detail(session.composition, miles=miles),
                file=f"/api/watch/workouts/{session.id}/fit",
            )
            for day, session in sessions_for_watch(db, user)
        ],
    )


@router.get("/workouts/{session_id}/fit", response_class=Response, responses={200: {"content": {MEDIA_TYPE: {}}}})
def get_watch_workout_file(session_id: uuid.UUID, db: DbSession, user: CurrentUser):
    session = session_for_watch(db, user, session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="This workout is no longer planned.", headers=_NO_STORE
        )
    try:
        content = workout_file(
            session.composition,
            name=session.name,
            session_id=session.id,
            when=session.when,
            created=session.created,
        )
    except NotAGarminWorkout as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e), headers=_NO_STORE
        ) from None
    return Response(content, media_type=MEDIA_TYPE, headers=_NO_STORE)
