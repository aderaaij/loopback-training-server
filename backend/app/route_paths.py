"""The full path of the route that answers a request (`/api/plans/{plan_id}`).

What a coach token may do is a list of such paths (app/token_scope.py), so this
decides access, and it has to come from what the app registered and never from
the address that was asked for.

FastAPI does not say it. A route is matched inside the router it was written in,
and since 0.137 `request.scope["route"]` is that router's own route, whose path
lacks what `include_router` put before it (`/{plan_id}`). The full one is only
kept inside FastAPI's private part of the scope. `iter_route_contexts` is the
supported way to list an app's routes with their full paths, so the paths are
taken from there once and looked up by the route that matched.

Whatever cannot be told for certain is None, which no list of paths holds: a
route the app did not list, and one that is reachable under two paths because
its router was included twice.
"""

from fastapi import FastAPI, Request
from fastapi.routing import iter_route_contexts


def _by_route(app: FastAPI) -> dict[int, str | None]:
    # By identity: Starlette's routes compare by value and cannot be hashed.
    # The app holds on to every one of them, so no id is used a second time.
    paths: dict[int, str | None] = {}
    for context in iter_route_contexts(app.routes):
        route = id(context.original_route)
        same = route not in paths or paths[route] == context.path
        paths[route] = context.path if same else None
    return paths


def route_path(request: Request) -> str | None:
    """The path the matched route was registered under, or None."""
    app = request.app
    paths = getattr(app.state, "route_paths", None)
    if paths is None:
        # On the first request, when every router has been included.
        paths = app.state.route_paths = _by_route(app)
    return paths.get(id(request.scope.get("route")))
