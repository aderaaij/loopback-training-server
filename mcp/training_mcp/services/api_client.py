"""HTTP client for Training API."""

import logging
import re
from datetime import date, datetime
from typing import Any

import httpx
from fastmcp.server.dependencies import get_http_headers

from training_mcp.config import settings

logger = logging.getLogger(__name__)


def _error_message(response: httpx.Response, method: str, path: str) -> str:
    """Readable error including the backend's detail, so the calling LLM can
    see *which* field failed (e.g. a 422's "summary: at most 280 characters")
    instead of a bare status code it can only retry blindly against."""
    try:
        detail = response.json().get("detail")
    except Exception:
        detail = None
    if isinstance(detail, list):
        # FastAPI validation errors: [{loc: ["body", "summary"], msg: ...}, ...]
        parts = []
        for err in detail:
            loc = ".".join(str(p) for p in err.get("loc", []) if p != "body")
            msg = err.get("msg", "invalid")
            parts.append(f"{loc}: {msg}" if loc else msg)
        detail = "; ".join(parts)
    if not detail:
        detail = response.text[:300] or response.reason_phrase
    return f"Training API returned {response.status_code} for {method} {path}: {detail}"


# One TLS context for every request. httpx otherwise reads the certificate
# store again for each client it makes, which is most of the work of a call
# and is done even for a plain http address.
_TLS = httpx.create_ssl_context()

_PATH = re.compile(r"(/[A-Za-z0-9_-]+)+")


def _check_path(path: str) -> None:
    """Refuse a path that an argument has bent out of shape.

    Ids and dates go into the path as the model wrote them. An empty one asks
    for another resource ("/api/workouts/"), and one with dots or slashes in
    it walks to another endpoint altogether ("../plans"), whose answer then
    reads as the one that was asked for.
    """
    if not _PATH.fullmatch(path):
        raise ValueError(
            f"No request was made: {path!r} is not an address. An id or date in it is empty or has "
            "characters that do not belong there. Pass ids exactly as another tool returned them, "
            "and dates as YYYY-MM-DD."
        )


def _no_answer(error: httpx.TransportError, method: str, timeout: float) -> str:
    """What a request that got no answer means. httpx's own text is empty for
    a timeout, and an empty error tells the model nothing."""
    if isinstance(error, (httpx.ConnectError, httpx.ConnectTimeout)):
        return "Could not reach the Loopback server, so nothing was read or changed. Try again in a moment."
    what = (
        f"The Loopback server did not answer within {timeout:g} seconds."
        if isinstance(error, httpx.TimeoutException)
        else f"The connection to the Loopback server broke off ({type(error).__name__})."
    )
    if method == "GET":
        return f"{what} Try again, or ask for a shorter period or fewer items."
    return f"{what} The change may or may not have been saved: read it back before you send it again."


def _feedback_settles(entry: dict, scheduled: date) -> bool:
    """Whether a feedback entry settles the run the inventory has on `scheduled`.

    A move re-dates the run, so its entry only settles the day the run left.
    Once the run is past its new day unfinished it is missed again. The
    inventory can lag a move and still show the old day, which the entry does
    settle.
    """
    new_date = entry.get("newDate") or entry.get("new_date")
    if entry.get("action") != "move" or not new_date or entry.get("dismissed"):
        return True
    return scheduled < datetime.fromisoformat(new_date).date()


class TrainingClient:
    """Client for interacting with Training REST API.

    An assistant's token is a coach token, which the API accepts only for the
    requests made here: each method and path below is listed in
    `COACH_ROUTES` (backend/app/token_scope.py). A call to a new endpoint
    needs a line there, or it answers 403 for everyone who signed in;
    backend/tests/test_token_scope.py compares the two by reading this file,
    so write each call with the method and the path as literals, the way the
    ones below are.
    """

    def __init__(self) -> None:
        self.base_url = settings.training_api_url.rstrip("/")
        self.timeout = settings.request_timeout
        self._api_key = settings.training_api_key.get_secret_value()
        # On the same machine, as in the Docker image, compressing an answer
        # and undoing it again only costs time.
        local = httpx.URL(self.base_url).host in ("localhost", "127.0.0.1", "::1")
        self._no_compression = {"Accept-Encoding": "identity"} if local else {}

    def resolve_auth(self) -> str:
        """Resolve the Authorization header for this request.

        An Authorization header on the incoming MCP request is forwarded as-is,
        so each caller acts as their own Training API user. Any presented header
        disables the fallback — a malformed credential must fail, not silently
        act as the fallback user. Outside an HTTP request context (stdio) or
        with no header, the env token is used unless REQUIRE_AUTH_HEADER is set.
        """
        # get_http_headers() strips `authorization` unless explicitly included
        incoming = get_http_headers(include={"authorization"}).get("authorization", "").strip()
        if incoming:
            return incoming
        if settings.require_auth_header:
            raise ValueError(
                "This MCP requires a per-user token: send an 'Authorization: Bearer "
                "<training-api token>' header with the request."
            )
        if not self._api_key:
            from training_mcp.config import Settings

            env_file = Settings.model_config.get("env_file")
            raise ValueError(
                f"No Authorization header on the request and TRAINING_API_KEY is not set (expected in: {env_file})"
            )
        return f"Bearer {self._api_key}"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": self.resolve_auth(),
            "Content-Type": "application/json",
            # Every request this server makes is on the coach's behalf, so the
            # scope goes on centrally rather than per call site: a tool added
            # later is consent-filtered without anyone remembering to opt it
            # in. The backend drops unshared columns and refuses unshared
            # resources; unscoped callers (dashboard, iOS app) are untouched.
            "X-Consent-Scope": "coach",
        } | self._no_compression

    async def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """Send one request. Anything but a good answer is raised as a
        ValueError whose text is written for the model that reads it."""
        _check_path(path)
        headers = self._headers()
        url = f"{self.base_url}{path}"
        logger.debug(f"Making {method} request to {url}")

        try:
            async with httpx.AsyncClient(timeout=self.timeout, verify=_TLS) as http_client:
                response = await http_client.request(method, url, headers=headers, **kwargs)
        except httpx.TransportError as e:
            raise ValueError(_no_answer(e, method, self.timeout)) from e

        if response.status_code == 401:
            raise ValueError("Training API rejected the token (invalid, expired, or revoked).")
        if response.status_code >= 400:
            raise ValueError(_error_message(response, method, path))
        return response

    async def _request(self, method: str, path: str, **kwargs: Any) -> list | dict:
        """Make an HTTP request to the Training API."""
        return (await self._send(method, path, **kwargs)).json()

    async def _delete(self, path: str) -> dict:
        """DELETE a resource. Separate from _request because a 204 has no JSON body."""
        await self._send("DELETE", path)
        return {"deleted": path.rsplit("/", 1)[-1]}

    async def list_workouts(
        self,
        activity_type: str | None = None,
        start_after: str | None = None,
        start_before: str | None = None,
        limit: int = 50,
        shoe_id: str | None = None,
    ) -> list | dict:
        """List workouts with optional filters."""
        params: dict[str, Any] = {"limit": limit}
        if shoe_id:
            params["shoe_id"] = shoe_id
        if activity_type:
            params["activity_type"] = activity_type
        if start_after:
            params["start_after"] = start_after
        if start_before:
            params["start_before"] = start_before
        return await self._request("GET", "/api/workouts", params=params)

    async def get_workout(self, workout_id: str, include_samples: bool = True) -> list | dict:
        """Get a single workout by ID. With include_samples=False the backend
        replaces the raw sample arrays (route, cadence, heart rate and the
        running series: ~600 kB and up for a GPS run) with a compact
        data.samplesSummary."""
        params: dict[str, Any] = {}
        if not include_samples:
            params["include_samples"] = "false"
        return await self._request("GET", f"/api/workouts/{workout_id}", params=params)

    async def get_workout_context(self, workout_id: str) -> list | dict:
        """Get plan linkage context (queue item, plan, feedback) for a workout,
        and the analysis saved for it."""
        return await self._request("GET", f"/api/workouts/{workout_id}/context")

    async def save_workout_analysis(
        self, workout_id: str, summary: str, headline: str | None = None
    ) -> list | dict:
        """Save the coach's analysis of a workout, replacing an earlier one."""
        body: dict[str, Any] = {"summary": summary}
        if headline:
            body["headline"] = headline
        return await self._request("PUT", f"/api/workouts/{workout_id}/analysis", json=body)

    async def delete_workout(self, workout_id: str) -> dict:
        """Delete a workout by ID."""
        return await self._delete(f"/api/workouts/{workout_id}")

    async def get_workout_splits(self, workout_id: str) -> list | dict:
        """Get splits for a workout."""
        return await self._request("GET", f"/api/workouts/{workout_id}/splits")

    async def get_workout_steps(self, workout_id: str) -> list | dict:
        """Get a workout's steps, planned against run."""
        return await self._request("GET", f"/api/workouts/{workout_id}/steps")

    async def get_workout_heartrate(
        self, workout_id: str, max_samples: int | None = None
    ) -> list | dict:
        """Get heart rate samples for a workout, optionally downsampled."""
        params: dict[str, Any] = {}
        if max_samples:
            params["max_samples"] = max_samples
        return await self._request("GET", f"/api/workouts/{workout_id}/heartrate", params=params)

    async def get_workout_summary(
        self,
        activity_type: str | None = None,
        period: str = "month",
        start_after: str | None = None,
        start_before: str | None = None,
        limit: int | None = None,
    ) -> list | dict:
        """Get workout summary grouped by period."""
        params: dict[str, Any] = {"period": period}
        if activity_type:
            params["activity_type"] = activity_type
        if start_after:
            params["start_after"] = start_after
        if start_before:
            params["start_before"] = start_before
        if limit:
            params["limit"] = limit
        return await self._request("GET", "/api/workouts/summary", params=params)

    async def get_best_efforts(
        self,
        activity_type: str | None = None,
        days: int | None = None,
        start_after: str | None = None,
        start_before: str | None = None,
    ) -> list | dict:
        """Get the fastest stretch over each standard distance, all-time and
        for a recent window."""
        params: dict[str, Any] = {}
        if activity_type:
            params["activity_type"] = activity_type
        if days:
            params["days"] = days
        if start_after:
            params["start_after"] = start_after
        if start_before:
            params["start_before"] = start_before
        return await self._request("GET", "/api/workouts/best-efforts", params=params)

    async def get_training_load(
        self,
        weeks: int | None = None,
        end_date: str | None = None,
        timezone: str | None = None,
        daily: bool = True,
    ) -> list | dict:
        """Training load per day and week, and the last week against the usual one."""
        params: dict[str, Any] = {}
        if weeks is not None:
            params["weeks"] = weeks
        if end_date:
            params["end_date"] = end_date
        if timezone:
            params["timezone"] = timezone
        if not daily:
            params["daily"] = "false"
        return await self._request("GET", "/api/workouts/load", params=params)

    async def get_pending_queue(self) -> list | dict:
        """Get pending queue items."""
        return await self._request("GET", "/api/queue/pending")

    async def list_queue(
        self,
        status: str | None = None,
        limit: int = 50,
    ) -> list | dict:
        """List queue items with optional status filter."""
        params: dict[str, Any] = {"limit": limit}
        if status:
            params["status"] = status
        return await self._request("GET", "/api/queue", params=params)

    async def create_queue_item(
        self,
        activity_type: str,
        title: str,
        description: str | None = None,
        workout_data: dict | None = None,
        plan_id: str | None = None,
        optional: bool = False,
    ) -> list | dict:
        """Create a new queue item. Sends camelCase keys as required by the API."""
        body: dict[str, Any] = {
            "activityType": activity_type,
            "title": title,
        }
        if description is not None:
            body["description"] = description
        if workout_data is not None:
            body["workoutData"] = workout_data
        if plan_id is not None:
            body["planId"] = plan_id
        if optional:
            body["optional"] = True
        return await self._request("POST", "/api/queue", json=body)

    async def update_queue_item(self, item_id: str, **fields: Any) -> list | dict:
        """Update a queue item's fields."""
        body: dict[str, Any] = {}
        key_map = {
            "activity_type": "activityType",
            "title": "title",
            "description": "description",
            "workout_data": "workoutData",
            "plan_id": "planId",
            "optional": "optional",
        }
        for key, value in fields.items():
            if value is not None and key in key_map:
                body[key_map[key]] = value
        return await self._request("PATCH", f"/api/queue/{item_id}", json=body)

    async def update_queue_status(self, item_id: str, status: str) -> list | dict:
        """Update the status of a queue item."""
        return await self._request("PATCH", f"/api/queue/{item_id}/status", json={"status": status})

    async def get_inventory(self) -> list | dict:
        """Get the on-device workout inventory."""
        return await self._request("GET", "/api/workouts/inventory")

    async def get_pending_actions(self) -> list | dict:
        """Get pending workout actions (edits/deletes)."""
        return await self._request("GET", "/api/workouts/actions")

    async def create_action(
        self,
        workout_id: str,
        action: str,
        composition: dict | None = None,
    ) -> list | dict:
        """Create a workout action (edit or delete)."""
        body: dict[str, Any] = {
            "workoutId": workout_id,
            "action": action,
        }
        if composition is not None:
            body["composition"] = composition
        return await self._request("POST", "/api/workouts/actions", json=body)

    async def get_feedback(
        self,
        since: str | None = None,
        limit: int = 20,
        action: str | None = None,
    ) -> list | dict:
        """Get workout feedback entries."""
        params: dict[str, Any] = {"limit": limit}
        if since:
            params["since"] = since
        if action:
            params["action"] = action
        return await self._request("GET", "/api/workouts/feedback", params=params)

    async def athlete_today(self) -> date:
        """Today's date where the athlete lives.

        With a zone on their account, the server works it out from that zone.
        This process's own clock is the server's, which for an athlete in New
        York on a UTC server is already tomorrow from the early evening on.

        With no zone set, the answer is this process's own date, as it was
        before the setting existed, so a server whose container has `TZ` set
        goes on counting by it. A server from before the setting does not
        answer, and then the local clock is all there is too.
        """
        try:
            answer = await self._request("GET", "/api/me/timezone")
            if answer.get("timezone"):
                return date.fromisoformat(answer["today"])
        except Exception:
            pass
        return date.today()

    async def get_missed_workouts(self) -> list | dict:
        """Get past-due incomplete workouts not yet checked in for their current day."""
        # Fetch inventory and feedback, compute the difference
        inventory = await self._request("GET", "/api/workouts/inventory")
        feedback = await self._request("GET", "/api/workouts/feedback", params={"limit": 100})

        # The inventory's days are the phone's calendar days.
        today = await self.athlete_today()
        # The backend keeps one entry per workout (the latest check-in).
        feedback_by_workout: dict[str, dict] = {}
        if isinstance(feedback, list):
            for f in feedback:
                wid = f.get("workoutId") or f.get("workout_id")
                if wid:
                    feedback_by_workout.setdefault(str(wid), f)

        missed = []
        if isinstance(inventory, list):
            for item in inventory:
                if item.get("complete"):
                    continue
                # A session the athlete may leave out is not missed by being
                # left out.
                if item.get("optional"):
                    continue
                y, m, d = item.get("year"), item.get("month"), item.get("day")
                if not all(v is not None for v in (y, m, d)):
                    continue
                scheduled = date(y, m, d)
                if scheduled >= today:
                    continue
                wid = str(item.get("id", ""))
                entry = feedback_by_workout.get(wid)
                if entry is not None and _feedback_settles(entry, scheduled):
                    continue
                missed.append({
                    "workoutId": wid,
                    "displayName": item.get("display_name", ""),
                    "scheduledDate": scheduled.isoformat(),
                    "daysMissed": (today - scheduled).days,
                })

        return missed

    async def create_actions_batch(self, actions: list[dict]) -> list | dict:
        """Create multiple workout actions in one request."""
        return await self._request("POST", "/api/workouts/actions/batch", json=actions)

    async def create_queue_items_batch(self, items: list[dict]) -> list | dict:
        """Create multiple queue items in one request."""
        return await self._request("POST", "/api/queue/batch", json=items)

    async def create_plan(self, plan: dict) -> list | dict:
        """Create a training plan."""
        return await self._request("POST", "/api/plans", json=plan)

    async def list_plans(
        self,
        status: str | None = None,
        activity_type: str | None = None,
    ) -> list | dict:
        """List training plans."""
        params: dict[str, Any] = {}
        if status:
            params["status"] = status
        if activity_type:
            params["activity_type"] = activity_type
        return await self._request("GET", "/api/plans", params=params)

    async def get_plan(self, plan_id: str) -> list | dict:
        """Get a single plan by ID."""
        return await self._request("GET", f"/api/plans/{plan_id}")

    async def update_plan(self, plan_id: str, updates: dict) -> list | dict:
        """Update a plan."""
        return await self._request("PATCH", f"/api/plans/{plan_id}", json=updates)

    async def get_plan_workouts(self, plan_id: str) -> list | dict:
        """Get all queued workouts for a plan."""
        return await self._request("GET", f"/api/plans/{plan_id}/workouts")

    async def get_plan_summary(self, plan_id: str) -> list | dict:
        """How a plan went: its weeks, goals and figures, and the saved review."""
        return await self._request("GET", f"/api/plans/{plan_id}/summary")

    async def save_plan_review(
        self,
        plan_id: str,
        summary: str,
        headline: str | None = None,
        goal_outcomes: list[dict] | None = None,
    ) -> list | dict:
        """Save the coach's review of a plan, replacing an earlier one."""
        body: dict[str, Any] = {"summary": summary}
        if headline:
            body["headline"] = headline
        if goal_outcomes:
            body["goal_outcomes"] = goal_outcomes
        return await self._request("PUT", f"/api/plans/{plan_id}/review", json=body)

    async def validate_plan(self, plan_id: str) -> list | dict:
        """Run the deterministic schedule-soundness check for a plan."""
        return await self._request("POST", f"/api/plans/{plan_id}/validate")

    async def get_plan_schedule(self, plan_id: str) -> list | dict:
        """Get a plan's recurring schedule, resolved to dates with conflicts."""
        return await self._request("GET", f"/api/plans/{plan_id}/schedule")

    async def set_plan_schedule(self, plan_id: str, schedule: dict) -> list | dict:
        """Set (replace) a plan's recurring weekly schedule."""
        return await self._request("PUT", f"/api/plans/{plan_id}/schedule", json=schedule)

    async def add_plan_schedule_session(self, plan_id: str, session: dict) -> list | dict:
        """Add one strength session on its own date."""
        return await self._request("POST", f"/api/plans/{plan_id}/schedule/sessions", json=session)

    async def remove_plan_schedule_session(self, plan_id: str, day: str) -> list | dict:
        """Take the session(s) on one date off a plan's schedule."""
        return await self._request("DELETE", f"/api/plans/{plan_id}/schedule/sessions/{day}")

    async def move_plan_schedule_session(self, plan_id: str, day: str, to: str) -> list | dict:
        """Move the session(s) on one date to another date."""
        return await self._request(
            "POST", f"/api/plans/{plan_id}/schedule/sessions/{day}/move", json={"to": to}
        )

    async def clear_plan_schedule(self, plan_id: str) -> list | dict:
        """Remove a plan's recurring schedule."""
        return await self._request("DELETE", f"/api/plans/{plan_id}/schedule")

    async def get_training_calendar(
        self,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list | dict:
        """Get the unified run + strength calendar over a date window."""
        params: dict[str, Any] = {}
        if date_from:
            params["from"] = date_from
        if date_to:
            params["to"] = date_to
        return await self._request("GET", "/api/schedule/calendar", params=params)

    async def get_plan_context(
        self,
        plan_id: str | None = None,
        since_days: int = 60,
        limit: int = 40,
    ) -> list | dict:
        """Get the aggregated plan-continuity payload for an LLM conversation."""
        params: dict[str, Any] = {"since_days": since_days, "limit": limit}
        if plan_id:
            params["plan_id"] = plan_id
        return await self._request("GET", "/api/plan-notes/context", params=params)

    async def list_plan_notes(
        self,
        plan_id: str | None = None,
        kind: str | None = None,
        conversation_id: str | None = None,
        since_days: int | None = None,
        include_expired: bool = False,
        limit: int = 50,
    ) -> list | dict:
        """List plan notes with optional filters."""
        params: dict[str, Any] = {"limit": limit, "include_expired": include_expired}
        if plan_id:
            params["plan_id"] = plan_id
        if kind:
            params["kind"] = kind
        if conversation_id:
            params["conversation_id"] = conversation_id
        if since_days is not None:
            params["since_days"] = since_days
        return await self._request("GET", "/api/plan-notes", params=params)

    async def create_plan_note(self, note: dict) -> list | dict:
        """Create a plan note."""
        return await self._request("POST", "/api/plan-notes", json=note)

    async def update_plan_note(self, note_id: str, updates: dict) -> list | dict:
        """Update a plan note."""
        return await self._request("PATCH", f"/api/plan-notes/{note_id}", json=updates)

    async def delete_plan_note(self, note_id: str) -> dict:
        """Delete a plan note."""
        return await self._delete(f"/api/plan-notes/{note_id}")

    async def get_health_metrics(
        self,
        start_date: str,
        end_date: str | None = None,
    ) -> list | dict:
        """Get daily health metrics for a date range."""
        params: dict[str, Any] = {"start_date": start_date}
        if end_date:
            params["end_date"] = end_date
        return await self._request("GET", "/api/health/metrics", params=params)

    async def get_metrics_vs_usual(self) -> list | dict:
        """The last week of the daily metrics against the four weeks before."""
        return await self._request("GET", "/api/health/metrics/usual")

    async def get_sleep_nights(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list | dict:
        """When the athlete slept, night by night, and the usual clock times."""
        params: dict[str, Any] = {}
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        return await self._request("GET", "/api/health/sleep/nights", params=params)

    async def get_nutrition(
        self,
        start_date: str,
        end_date: str | None = None,
        limit: int | None = None,
    ) -> list | dict:
        """Get daily nutrition totals for a date range."""
        params: dict[str, Any] = {"start_date": start_date}
        if end_date:
            params["end_date"] = end_date
        if limit is not None:
            params["limit"] = limit
        return await self._request("GET", "/api/nutrition", params=params)

    async def get_nutrition_summary(
        self,
        start_date: str,
        end_date: str | None = None,
        period: str = "week",
        timezone: str | None = None,
    ) -> list | dict:
        """Get nutrition aggregated per period alongside weight and training load."""
        params: dict[str, Any] = {"start_date": start_date, "period": period}
        if end_date:
            params["end_date"] = end_date
        if timezone:
            params["timezone"] = timezone
        return await self._request("GET", "/api/nutrition/summary", params=params)

    async def list_shoes(self) -> list | dict:
        """Every pair of shoes with its mileage, in use first."""
        return await self._request("GET", "/api/shoes")

    async def create_shoe(self, shoe: dict) -> list | dict:
        """Add a pair of shoes."""
        return await self._request("POST", "/api/shoes", json=shoe)

    async def update_shoe(self, shoe_id: str, changes: dict) -> list | dict:
        """Change the fields present in `changes` on a pair."""
        return await self._request("PATCH", f"/api/shoes/{shoe_id}", json=changes)

    async def set_workout_shoe(self, workout_id: str, shoe_id: str | None) -> list | dict:
        """Put a pair on a workout, or take it off with None."""
        return await self._request("PUT", f"/api/workouts/{workout_id}/shoe", json={"shoeId": shoe_id})

    async def set_session_shoe(self, session_id: str, shoe_id: str | None) -> list | dict:
        """Plan a pair on a planned session, or take the plan off with None."""
        return await self._request("PUT", f"/api/workouts/queue/{session_id}/shoe", json={"shoeId": shoe_id})

    async def list_setbacks(self, active: bool | None = None, since: str | None = None) -> list | dict:
        """Illnesses and injuries, open ones first."""
        params: dict[str, Any] = {}
        if active is not None:
            params["active"] = "true" if active else "false"
        if since:
            params["since"] = since
        return await self._request("GET", "/api/setbacks", params=params)

    async def create_setback(self, setback: dict) -> list | dict:
        """Log an illness or injury."""
        return await self._request("POST", "/api/setbacks", json=setback)

    async def update_setback(self, setback_id: str, changes: dict) -> list | dict:
        """Change a setback; only the keys present are touched."""
        return await self._request("PATCH", f"/api/setbacks/{setback_id}", json=changes)

    async def get_plan_return(self, setback_id: str) -> list | dict:
        """How the plan a setback interrupted can be picked up again."""
        return await self._request("GET", f"/api/setbacks/{setback_id}/plan-return")

    async def choose_plan_return(self, setback_id: str, choice: str) -> list | dict:
        """Pick that plan up again the way the athlete chose."""
        return await self._request("POST", f"/api/setbacks/{setback_id}/plan-return", json={"choice": choice})

    async def put_setback_checkin(self, setback_id: str, day: str, checkin: dict) -> list | dict:
        """Record how the athlete felt on one day of a setback."""
        return await self._request("PUT", f"/api/setbacks/{setback_id}/checkins/{day}", json=checkin)

    async def list_fuel_products(self) -> list | dict:
        """The athlete's saved drinks, gels and other fuel."""
        return await self._request("GET", "/api/fuel/products")

    async def create_fuel_product(self, product: dict) -> list | dict:
        """Save a product."""
        return await self._request("POST", "/api/fuel/products", json=product)

    async def get_fuel_history(self, limit: int = 10) -> list | dict:
        """The latest workouts with a fuelling log, each with its plan."""
        return await self._request("GET", "/api/fuel/history", params={"limit": limit})

    async def get_workout_fuel(self, workout_id: str) -> list | dict:
        """What was taken on a workout, next to what was planned."""
        return await self._request("GET", f"/api/workouts/{workout_id}/fuel")

    async def add_workout_fuel(self, workout_id: str, entry: dict) -> list | dict:
        """Add one entry to a workout's fuelling log."""
        return await self._request("POST", f"/api/workouts/{workout_id}/fuel", json=entry)

    async def set_workout_fuel(self, workout_id: str, entries: list[dict]) -> list | dict:
        """Replace a workout's fuelling log."""
        return await self._request("PUT", f"/api/workouts/{workout_id}/fuel", json={"entries": entries})

    async def get_session_fuel(self, session_id: str) -> list | dict:
        """The fuelling plan on a planned session."""
        return await self._request("GET", f"/api/workouts/queue/{session_id}/fuel")

    async def set_session_fuel(self, session_id: str, entries: list[dict]) -> list | dict:
        """Replace the fuelling plan on a planned session."""
        return await self._request("PUT", f"/api/workouts/queue/{session_id}/fuel", json={"entries": entries})

    async def get_data_consent(self) -> dict:
        """Which data categories this athlete shares with the coach.

        Read by training_mcp/consent.py to decide which tools to advertise. Never
        exposed as a tool: the coach does not need to discuss the athlete's
        privacy settings, it just works with the tools it has.
        """
        result = await self._request("GET", "/api/me/data-consent")
        return result if isinstance(result, dict) else {}


# Singleton instance
client = TrainingClient()
