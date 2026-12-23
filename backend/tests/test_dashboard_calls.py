"""Every request the dashboard makes has a route that answers it.

A screen that asks for a path or a method the server does not have only fails
when somebody opens it: TypeScript does not know the routes, and the dashboard's
own tests cover helpers, not screens. This reads the calls from the
dashboard's source and looks each one up in the app, as test_token_scope.py
does for the coach's client.

It checks the method and the path. What is in the query, the body and the
answer is not looked at.
"""

import os
import re
from pathlib import Path
from typing import NamedTuple

import pytest
from starlette.routing import Match

from app.main import app

SRC = Path(__file__).resolve().parents[2] / "frontend" / "src"

# The Docker image holds the built dashboard and not its source. CI has the
# whole checkout, so there a missing folder is a failure and not a skip.
pytestmark = pytest.mark.skipif(
    not SRC.exists() and not os.environ.get("CI"), reason="the dashboard's source is not here"
)

# `${name}` in a path is taken for an id, which any value can stand for. One
# that picks between routes instead is listed with what it can be.
CHOICES = {"decision": ("approve", "deny")}

# The one place that is handed its path. Each preference names its own as
# `path: '/api/…'`, and is read with GET and written with PUT.
PREFERENCE = "lib/serverPreference.ts"

VALUE = "{}"


class Call(NamedTuple):
    method: str
    path: str  # with VALUE where the source puts a value in
    where: str


def _sources() -> dict[str, str]:
    files = [p for p in SRC.rglob("*") if p.suffix in (".ts", ".tsx")]
    return {p.relative_to(SRC).as_posix(): p.read_text() for p in sorted(files)}


def _code(source: str) -> str:
    """The source without its comments and imports, which also say `api`."""
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    source = re.sub(r"(?<!:)//.*", "", source)  # not the // of an address
    return re.sub(r"^import\b.*?\bfrom\s+'[^']*'", "", source, flags=re.S | re.M)


def _http_methods(api_ts: str) -> dict[str, str]:
    """What each function of `api` sends: `{"get": "GET", "blob": "GET", …}`."""
    body = _code(api_ts).split("export const api = {", 1)[1]
    names = re.findall(r"^  (\w+): ", body, flags=re.M)
    methods = dict(re.findall(r"^  (\w+): .*?\brequest<\w+>\('([A-Z]+)'", body, flags=re.S | re.M))
    assert list(methods) == names, "a function of `api` that cannot be read"
    return methods


def _after_type_arguments(code: str, at: int) -> int:
    """Past `<NonNullable<X['backup']>>`, when there is one."""
    if code[at : at + 1] != "<":
        return at
    depth = 0
    for i in range(at, len(code)):
        depth += {"<": 1, ">": -1}.get(code[i], 0)
        if depth == 0:
            return i + 1
    return at


# The path is a literal and the whole argument: one that goes on after its
# closing quote (`'/api/x' + id`) is not read as the shorter path.
_ARGUMENT = re.compile(r"""\(\s*(?:'(/api/[^'?]*)'|`(/api/(?:\$\{[^}]*\}|[^`?$])*)`)\s*[,)]""")


def _calls(name: str, source: str, methods: dict[str, str]) -> tuple[list[Call], list[str]]:
    """The calls in one file, and the uses of `api` that could not be read."""
    code = _code(source)
    calls, unread = [], []
    for use in re.finditer(r"(?<![\w/.'`-])api\b", code):
        where = f"{name}: {' '.join(code[use.start() : use.start() + 90].split())}"
        function = re.compile(r"\s*\.\s*(\w+)").match(code, use.end())
        argument = function and _ARGUMENT.match(code, _after_type_arguments(code, function.end()))
        if not argument or function[1] not in methods:
            unread.append(where)
            continue
        paths = [argument[1] or argument[2]]
        for choice, values in CHOICES.items():
            paths = [p.replace(f"${{{choice}}}", v) for p in paths for v in (values if f"${{{choice}}}" in p else [""])]
        calls += [Call(methods[function[1]], re.sub(r"\$\{[^}]*\}", VALUE, p), where) for p in paths]
    return calls, unread


def _problem(call: Call) -> str | None:
    """Why no route answers this call as it is meant, or None when one does."""
    scope = {"type": "http", "method": call.method, "path": call.path.replace(VALUE, "0")}
    route = next((r for r in app.router.routes if r.matches(scope)[0] == Match.FULL), None)
    said, registered = call.path.split("/"), route.path.split("/") if route else []
    # A misspelled `/api/workouts/laod` is answered by `/api/workouts/{workout_id}`,
    # and any GET by the dashboard's own page. So a name has to be a name in
    # the route too, and a value a value.
    fits = len(said) == len(registered) and all(
        r.startswith("{") if s == VALUE else s == r for s, r in zip(said, registered)
    )
    return None if fits else f"{call.method} {call.path} ends up at {route.path if route else 'nothing'} ({call.where})"


def _every_call() -> tuple[list[Call], list[str]]:
    sources = _sources()
    methods = _http_methods(sources["lib/api.ts"])
    calls, unread = [], []
    for name, source in sources.items():
        if name in ("lib/api.ts", PREFERENCE):
            continue
        found, not_found = _calls(name, source, methods)
        calls += found
        unread += not_found
    return calls, unread


def test_every_call_can_be_read_from_the_source():
    """The comparison is only as good as this reading: a call written some
    other way fails here instead of going unchecked."""
    calls, unread = _every_call()
    assert unread == [], "write the path out in the call, as a literal"
    assert len(calls) > 60


def test_nothing_else_talks_to_the_server():
    # api.ts sends the calls; chunks.ts asks for the dashboard's own page;
    # reach.ts tries /api/health at another address.
    asks = re.compile(r"\b(fetch\(|XMLHttpRequest|EventSource|sendBeacon)")
    users = [name for name, source in _sources().items() if asks.search(_code(source))]
    assert users == ["lib/api.ts", "lib/chunks.ts", "lib/reach.ts"]
    assert _problem(Call("GET", "/api/health", "lib/reach.ts")) is None


def test_every_call_has_a_route():
    calls, _ = _every_call()
    assert [p for p in map(_problem, calls) if p] == []


def test_every_preference_has_its_two_routes():
    sources = _sources()
    used = re.findall(r"\bapi\.(\w+)(?:<.*?>)?\((\w+)", _code(sources[PREFERENCE]))
    assert set(used) == {("get", "path"), ("put", "path")}
    paths = {
        name: re.findall(r"\bpath: '(/api/[^']*)'", _code(source))
        for name, source in sources.items()
        if name != PREFERENCE and "createServerPreference" in _code(source)
    }
    assert len(paths) >= 2
    assert [name for name, found in paths.items() if len(found) != 1] == []
    calls = [Call(method, found[0], name) for name, found in paths.items() for method in ("GET", "PUT")]
    assert [p for p in map(_problem, calls) if p] == []


# ── the check itself ──

METHODS = {"get": "GET", "post": "POST", "delete": "DELETE"}


@pytest.mark.parametrize(
    "source",
    [
        "api.get<Plan[]>('/api/plan')",  # a route that is not there
        "api.post('/api/plans/${id}/summary')".replace("'", "`"),  # GET only
        "api.get('/api/workouts/laod')",  # would be taken for a workout's id
        "api.get(`/api/${kind}`)",  # a value where the routes have a name
    ],
)
def test_a_wrong_call_is_found(source):
    [call], unread = _calls("x.ts", source, METHODS)
    assert unread == []
    assert _problem(call)


@pytest.mark.parametrize(
    "source",
    [
        "api.get(path)",
        "api.get('/api/plans/' + id)",
        "api.get(archived ? '/api/plans' : '/api/queue')",
        "api['get']('/api/plans')",
        "const { get } = api",
        "api.fetch('/api/plans')",
    ],
)
def test_a_call_that_cannot_be_read_is_reported(source):
    calls, unread = _calls("x.ts", source, METHODS)
    assert calls == [] and len(unread) == 1


def test_a_right_call_is_read():
    source = """
      // api.get('/api/gone')
      api
        .get<NonNullable<A['b']>>('/api/plans', { status })
      api.delete(`/api/plans/${encodeURIComponent(id ?? '')}/review`)
      api.post(`/api/oauth/requests/${id}/${decision}`)
    """
    calls, unread = _calls("x.ts", source, METHODS)
    assert unread == []
    assert [(c.method, c.path) for c in calls] == [
        ("GET", "/api/plans"),
        ("DELETE", "/api/plans/{}/review"),
        ("POST", "/api/oauth/requests/{}/approve"),
        ("POST", "/api/oauth/requests/{}/deny"),
    ]
    assert [_problem(c) for c in calls] == [None] * 4
