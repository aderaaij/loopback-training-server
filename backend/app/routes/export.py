"""GET /api/me/export: the athlete's own data to take away (app/data_export.py)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.auth import CurrentUser
from app.data_export import export_zip
from app.database import DbSession, done_with
from app.local_day import athlete_zone, today_for
from app.rate_limit import limiter
from app.version import __version__

router = APIRouter()

READ_ONLY_REFUSED = "This account is read-only and may be shared, so its data cannot be downloaded."


def _name_the_account(request: Request, user: CurrentUser) -> None:
    request.state.export_account = str(user.id)


def _per_account(request: Request) -> str:
    # Not the client's address, as for the sign-in limits: behind a proxy the
    # server was not told about, a whole household is one address.
    return f"export:{request.state.export_account}"


# Both spellings, as for the other /api/me routes: see app/routes/me.py.
@router.get("/export", response_class=StreamingResponse)
@router.get("/export/", response_class=StreamingResponse, include_in_schema=False)
@limiter.shared_limit("5 per 10 minutes", scope="export", key_func=_per_account)
def export_my_data(
    request: Request,
    db: DbSession,
    user: CurrentUser,
    _: Annotated[None, Depends(_name_the_account)],
) -> StreamingResponse:
    """Everything stored for this account, as a zip.

    A read-only account is refused although this only reads: its password may
    be on a website, and one request would hand a visitor every route in it.
    A coach token is refused too, by not being on the coach's list
    (app/token_scope.py).
    """
    if user.read_only:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=READ_ONLY_REFUSED)
    made_on = today_for(user)
    chunks = export_zip(db.get_bind(), user.id, athlete_zone(user), made_on, __version__)
    # A download can take minutes on a slow line, and until its last byte was
    # sent this request would keep a place from everyone else.
    done_with(db)
    return StreamingResponse(
        chunks,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="loopback-export-{made_on.isoformat()}.zip"',
            "Cache-Control": "no-store",
        },
    )
