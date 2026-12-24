import asyncio
import logging
import os
import time
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import DataError

from app.auth import get_current_user
from app.auth_events import client_ip, record_auth_event
from app.backup import run_scheduler
from app.body_limit import BodyLimit
from app.compression import CompressJSON, static_file
from app.database import SessionLocal
from app.garmin_sync import sync_garmin_continually
from app.mcp_mount import MCPDispatch, mcp_app
from app.plan_start import start_plans_hourly
from app.rate_limit import client_key, limiter
from app.request_errors import request_invalid, unencodable, unstorable
from app.routes import actions, admin, auth, coach, config, export, feedback, fuel, garmin, health, health_metrics, inventory, me, nutrition, oauth, plan_notes, plans, queue, schedule, setbacks, shoes, sleep, steps, watch, workout_import, workouts
from app.version import __version__


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Nightly-backup scheduler; exits on its own when backups are disabled or
    # the backup dir isn't writable (see app/backup.py).
    backup_task = asyncio.create_task(run_scheduler())
    # Starts each block on its start date (see app/plan_start.py).
    plan_start_task = asyncio.create_task(start_plans_hourly())
    # Fetches from Garmin Connect for whoever connected it (app/garmin_sync.py).
    garmin_task = asyncio.create_task(sync_garmin_continually())
    async with AsyncExitStack() as stack:
        if mcp_app is not None:
            # The MCP's session manager only runs inside its own lifespan;
            # without this every /mcp request fails.
            await stack.enter_async_context(mcp_app.lifespan(mcp_app))
        yield
    for task in (backup_task, plan_start_task, garmin_task):
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title="Training API",
    version=__version__,
    lifespan=lifespan,
    # The server sends nothing about itself anywhere (SECURITY.md). FastAPI can
    # report each request to an OpenTelemetry collector, switched on by
    # variables in the environment; not here.
    telemetry={"tracing": False, "metrics": False, "logs": False, "auto_configure": False},
)

# The coach MCP at /mcp, dispatched ahead of the router (see app/mcp_mount.py).
app.add_middleware(MCPDispatch)
# Outside of it, and never touching it (see app/compression.py).
app.add_middleware(CompressJSON)

# Nobody without a working token gets a large body read (app/body_limit.py).
app.add_middleware(BodyLimit)

# React dashboard build (frontend/dist), baked into the image at /app/static.
# Served same-origin so the existing Tailscale Funnel setup needs no CORS.
# Absent in local dev, where Vite serves the frontend and proxies /api here.
SPA_DIST = Path(os.environ.get("SPA_DIST", "static")).resolve()
SPA_INDEX = SPA_DIST / "index.html"

# Rate limiting (used by /api/auth/login)
app.state.limiter = limiter


# The login endpoint is publicly reachable (Tailscale Funnel), so a hammered
# rate limit must not translate every 429 into a DB write: audit at most one
# event per IP per window, tracked in-process.
_RL_EVENT_WINDOW_S = 60.0
_rl_event_last: dict[str, float] = {}


def _rate_limited(request: Request, exc: Exception):
    ip = client_ip(request)
    key = client_key(request)
    now = time.monotonic()
    last = _rl_event_last.get(key)
    if last is None or now - last >= _RL_EVENT_WINDOW_S:
        if len(_rl_event_last) > 1024:  # bound the map under a many-IP flood
            _rl_event_last.clear()
        _rl_event_last[key] = now
        try:
            # The route's own DB session is unusable here (the request never
            # entered the route), so the audit row gets its own session.
            with SessionLocal() as db:
                # The path says which limit: the login, a QR code for the
                # phone app, or an assistant signing in.
                record_auth_event(
                    db, "login_rate_limited", ip=ip, detail={"path": request.url.path[:200]}, commit=True
                )
        except Exception:
            # Auditing must never turn a 429 into a 500.
            logging.getLogger("uvicorn.error").exception("failed to record login_rate_limited")
    return _rate_limit_exceeded_handler(request, exc)  # type: ignore[arg-type]


app.add_exception_handler(RateLimitExceeded, _rate_limited)

# A 422 quotes the input it refused, and some input cannot be written back:
# without this such a request got a 500 (app/request_errors.py).
app.add_exception_handler(RequestValidationError, request_invalid)

# What passes validation and the database cannot take, for every route.
app.add_exception_handler(DataError, unstorable)
app.add_exception_handler(UnicodeEncodeError, unencodable)

# The old unauthenticated server-rendered dashboard was removed 2026-07-18
# (replaced by the authenticated SPA below); it lives on in git history only.


# The dashboard is never meant to be shown inside another site's page. With
# the approval page for assistants (/oauth/consent) it matters: a site that
# could frame it could dress up its Allow button as something else.
#
# Scripts come from this server only. The session's token is in localStorage,
# where any script on the page can read it, so text that found its way into
# the page as markup must not run. Vite's build has no inline script. Styles,
# images and connections are left open: map tiles come from whichever provider
# is configured, and the dashboard tries other addresses of the server.
#
# No Referrer-Policy: a tile provider may ask for the referrer (OpenStreetMap
# does), and what browsers send by default is the address without the path.
#
# no-cache is "ask every time", not "never keep". Without it a browser goes by
# the file's age and may show the dashboard of before an upgrade for days.
_DASHBOARD_HEADERS = {
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-cache",
}
_FILE_HEADERS = {"X-Content-Type-Options": "nosniff"}
# Vite puts a hash of the content in the name of everything under assets/, so
# a file there never changes and a changed one has another name.
_ASSETS = "assets/"
_ASSET_HEADERS = {**_FILE_HEADERS, "Cache-Control": "public, max-age=31536000, immutable"}


def _dashboard(request: Request) -> FileResponse:
    return static_file(SPA_INDEX, request.headers.get("accept-encoding", ""), _DASHBOARD_HEADERS)


@app.get("/", include_in_schema=False)
def root(request: Request):
    if SPA_INDEX.is_file():
        return _dashboard(request)
    return {"service": "training-api", "status": "ok"}


# Health endpoint — no auth
app.include_router(health.router, prefix="/api", tags=["health"])

# Auth endpoints — login is public; me/revoke self-enforce via CurrentUser
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])

# OAuth for the coach endpoint: discovery documents, /oauth/authorize and
# /oauth/token. No token needed, and ahead of the catch-all at the bottom,
# which would answer the /.well-known paths itself.
app.include_router(oauth.public)

# Authenticated routes
api_router = APIRouter(prefix="/api", dependencies=[Depends(get_current_user)])
api_router.include_router(queue.workout_queue_router, prefix="/workouts/queue", tags=["queue"])
api_router.include_router(actions.router, prefix="/workouts/actions", tags=["actions"])
api_router.include_router(feedback.router, prefix="/workouts/feedback", tags=["feedback"])
api_router.include_router(inventory.router, prefix="/workouts/inventory", tags=["inventory"])
api_router.include_router(workouts.router, prefix="/workouts", tags=["workouts"])
api_router.include_router(steps.router, prefix="/workouts", tags=["workouts"])
api_router.include_router(workout_import.router, prefix="/workouts", tags=["workouts"])
api_router.include_router(queue.router, prefix="/queue", tags=["queue"])
api_router.include_router(config.router, prefix="/config", tags=["config"])
api_router.include_router(coach.router, prefix="/coach", tags=["coach"])
api_router.include_router(me.router, prefix="/me", tags=["me"])
api_router.include_router(export.router, prefix="/me", tags=["me"])
api_router.include_router(garmin.router, prefix="/me", tags=["me"])
api_router.include_router(health_metrics.router, prefix="/health/metrics", tags=["health-metrics"])
api_router.include_router(sleep.router, prefix="/health/sleep", tags=["sleep"])
api_router.include_router(nutrition.router, prefix="/nutrition", tags=["nutrition"])
api_router.include_router(plans.router, prefix="/plans", tags=["plans"])
api_router.include_router(plan_notes.router, prefix="/plan-notes", tags=["plan-notes"])
api_router.include_router(schedule.router, prefix="/schedule", tags=["schedule"])
api_router.include_router(shoes.router, prefix="/shoes", tags=["shoes"])
api_router.include_router(setbacks.router, prefix="/setbacks", tags=["setbacks"])
api_router.include_router(fuel.router, prefix="/fuel", tags=["fuel"])
api_router.include_router(fuel.workout_router, prefix="/workouts", tags=["fuel"])
api_router.include_router(fuel.session_router, prefix="/workouts/queue", tags=["fuel"])
api_router.include_router(watch.router, prefix="/watch", tags=["watch"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(oauth.api, prefix="/oauth", tags=["oauth"])
app.include_router(api_router)


# SPA catch-all — registered last, so it only sees paths no API route matched.
# Real build files (assets/, favicon) are served as-is; anything else gets
# index.html so client-side routes like /workouts/<id> deep-link correctly.
# Never dashboard pages: whatever sits under the API, the coach endpoint and
# the two OAuth endpoints. It matters for a server that publishes only the
# coach's paths (README "MCP Server"): a proxy forwards by prefix, so
# /mcp/anything reaches this route, and would be answered with the dashboard.
_NOT_DASHBOARD = ("api/", "mcp/", "oauth/token/", "oauth/authorize/")


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str, request: Request):
    if full_path.startswith(_NOT_DASHBOARD) or not SPA_INDEX.is_file():
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    try:
        candidate = (SPA_DIST / full_path).resolve()
        is_file = candidate.is_file() and candidate.is_relative_to(SPA_DIST)
    except (OSError, ValueError):
        # A NUL in it, or a name longer than the file system takes.
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    if candidate == SPA_INDEX:
        return _dashboard(request)  # asked for by name: still the dashboard
    if is_file:
        headers = _ASSET_HEADERS if full_path.startswith(_ASSETS) else _FILE_HEADERS
        return static_file(candidate, request.headers.get("accept-encoding", ""), headers)
    # A script or stylesheet of another build, asked for by a page from before
    # an upgrade. The dashboard's HTML in its place is a script that does not
    # parse; it must not be kept under that name either.
    if full_path.startswith(_ASSETS):
        return JSONResponse({"detail": "Not Found"}, status_code=404, headers={"Cache-Control": "no-store"})
    # /.well-known/* is read by programs, not people. An MCP client that got
    # the 401 from /mcp looks here for OAuth metadata; the dashboard's HTML
    # with a 200 reads as a broken metadata document, where a 404 says "this
    # server has no OAuth" and the client reports that instead.
    if full_path.startswith(".well-known/"):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    return _dashboard(request)
