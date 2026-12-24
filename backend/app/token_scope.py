"""The kinds of API token, and what the narrower ones may call.

A `full` token is the athlete: the dashboard's session, the phone, a script
of their own.

A `coach` token is what an assistant holds, whether it signed
in (app/oauth.py) or was pasted from the dashboard's Connect dialog. It lives
on someone else's servers or in a config file, so it is held to what the
coach does:

- it is refused on every route that is not in `COACH_ROUTES` below, checked in
  `get_current_user` (app/auth.py), the one place every authenticated request
  passes through. A route added later is therefore closed to it until someone
  lists it here;
- what the athlete shares with the coach is applied to it whether or not the
  `X-Consent-Scope` header is sent (app/data_consent.py).

So with a coach token nobody can create or revoke tokens, change what is
shared, approve another assistant, or upload data as if they were the phone.
It can still do everything the coach's tools can, which includes deleting a
workout and rewriting a plan.

`COACH_ROUTES` is exactly the set of requests the coach's own client makes
(`mcp/training_mcp/services/api_client.py`). `tests/test_token_scope.py`
reads that file and fails when the two differ in either direction: a tool
that calls something unlisted would work with a full token and answer 403
for everyone who signed in, and an entry nothing uses is access for no
reason. An entry is the request method and the route's path as it is
registered, parameter names included.

A `watch` token is what the Loopback app on a Garmin watch holds. It is typed
into that app's settings in Garmin Connect, so it is kept outside this server
and the athlete's own devices, and it is held to the two reads the watch app makes
(`WATCH_ROUTES`): the coming sessions and the workout file of one. It opens
nothing of the coach's, and a coach token opens nothing of the watch's. The
coach's endpoint at /mcp turns it away as well (app/mcp_mount.py).

A kind that is not in `_MAY` may call nothing.
"""

FULL = "full"
COACH = "coach"
WATCH = "watch"
SCOPES: tuple[str, ...] = (FULL, COACH, WATCH)

COACH_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        # What the athlete shares; read to decide which tools to offer.
        ("GET", "/api/me/data-consent"),
        # What day it is where the athlete lives; the coach's own clock is
        # the server's.
        ("GET", "/api/me/timezone"),
        # Workouts
        ("GET", "/api/workouts"),
        ("GET", "/api/workouts/summary"),
        ("GET", "/api/workouts/best-efforts"),
        ("GET", "/api/workouts/load"),
        ("GET", "/api/workouts/{workout_id}"),
        ("DELETE", "/api/workouts/{workout_id}"),
        ("GET", "/api/workouts/{workout_id}/context"),
        ("GET", "/api/workouts/{workout_id}/heartrate"),
        ("GET", "/api/workouts/{workout_id}/splits"),
        ("GET", "/api/workouts/{workout_id}/steps"),
        ("PUT", "/api/workouts/{workout_id}/shoe"),
        # The coach's own analysis of a run. It saves and replaces one;
        # removing it (DELETE on the same path) is left to the athlete.
        ("PUT", "/api/workouts/{workout_id}/analysis"),
        ("GET", "/api/workouts/{workout_id}/fuel"),
        ("POST", "/api/workouts/{workout_id}/fuel"),
        ("PUT", "/api/workouts/{workout_id}/fuel"),
        # What is on the watch, and changes to it
        ("GET", "/api/workouts/inventory"),
        ("GET", "/api/workouts/feedback"),
        ("GET", "/api/workouts/actions"),
        ("POST", "/api/workouts/actions"),
        ("POST", "/api/workouts/actions/batch"),
        ("GET", "/api/workouts/queue/{item_id}/fuel"),
        ("PUT", "/api/workouts/queue/{item_id}/fuel"),
        # The pair of shoes planned on a session. The coach reads it on the
        # queue items themselves, so the GET on this path is not listed.
        ("PUT", "/api/workouts/queue/{item_id}/shoe"),
        # Scheduled workouts
        ("GET", "/api/queue"),
        ("POST", "/api/queue"),
        ("POST", "/api/queue/batch"),
        ("GET", "/api/queue/pending"),
        ("PATCH", "/api/queue/{item_id}"),
        ("PATCH", "/api/queue/{item_id}/status"),
        # Plans and their strength schedule
        ("GET", "/api/plans"),
        ("POST", "/api/plans"),
        ("GET", "/api/plans/{plan_id}"),
        ("PATCH", "/api/plans/{plan_id}"),
        ("GET", "/api/plans/{plan_id}/workouts"),
        ("POST", "/api/plans/{plan_id}/validate"),
        # How a plan went, and the coach's own review of it. It saves and
        # replaces one; removing it (DELETE on the same path) is left to
        # the athlete.
        ("GET", "/api/plans/{plan_id}/summary"),
        ("PUT", "/api/plans/{plan_id}/review"),
        ("GET", "/api/plans/{plan_id}/schedule"),
        ("PUT", "/api/plans/{plan_id}/schedule"),
        ("DELETE", "/api/plans/{plan_id}/schedule"),
        ("POST", "/api/plans/{plan_id}/schedule/sessions"),
        ("DELETE", "/api/plans/{plan_id}/schedule/sessions/{day}"),
        ("POST", "/api/plans/{plan_id}/schedule/sessions/{day}/move"),
        ("GET", "/api/schedule/calendar"),
        # Notes
        ("GET", "/api/plan-notes"),
        ("POST", "/api/plan-notes"),
        ("GET", "/api/plan-notes/context"),
        ("PATCH", "/api/plan-notes/{note_id}"),
        ("DELETE", "/api/plan-notes/{note_id}"),
        # Health, nutrition, fuelling
        ("GET", "/api/health/metrics"),
        ("GET", "/api/health/metrics/usual"),
        ("GET", "/api/health/sleep/nights"),
        ("GET", "/api/nutrition"),
        ("GET", "/api/nutrition/summary"),
        ("GET", "/api/fuel/history"),
        ("GET", "/api/fuel/products"),
        ("POST", "/api/fuel/products"),
        # Shoes
        ("GET", "/api/shoes"),
        ("POST", "/api/shoes"),
        ("PATCH", "/api/shoes/{shoe_id}"),
        # Illness and injury
        ("GET", "/api/setbacks"),
        ("POST", "/api/setbacks"),
        ("PATCH", "/api/setbacks/{setback_id}"),
        ("PUT", "/api/setbacks/{setback_id}/checkins/{day}"),
        ("GET", "/api/setbacks/{setback_id}/plan-return"),
        ("POST", "/api/setbacks/{setback_id}/plan-return"),
    }
)


WATCH_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/api/watch/workouts"),
        ("GET", "/api/watch/workouts/{session_id}/fit"),
    }
)

_MAY: dict[str, frozenset[tuple[str, str]]] = {COACH: COACH_ROUTES, WATCH: WATCH_ROUTES}

_REFUSED = {
    COACH: "This token is for the coach only and cannot be used for this request.",
    WATCH: "This token is for the Garmin watch app only and cannot be used for this request.",
}


def refusal(scope: str) -> str:
    """What a token is told about a request that is not for its kind."""
    return _REFUSED.get(scope, "This token cannot be used for this request.")


def may_call(scope: str, method: str, route_path: str | None) -> bool:
    """Whether a token of this kind may make this request.

    `route_path` is the matched route's own path (`/api/plans/{plan_id}`), not
    the address that was asked for, so there is nothing in it a caller can
    shape. No matched route means no.
    """
    return scope == FULL or (method.upper(), route_path) in _MAY.get(scope, frozenset())
