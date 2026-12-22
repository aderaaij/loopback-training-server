"""What each tool tells the client about itself: a title, and the MCP hints.

A client reads the hints to decide what it may run without asking the athlete:
one that only reads can go ahead, one that can lose something deserves a
question. The protocol's defaults are the cautious ones (a tool that says
nothing may destroy things and talks to the outside world), so a tool without
hints gets the athlete asked about reading their own runs.

Pick one for each tool and give it a short title in plain words:

    @router.tool(**reads("Recent workouts"))
    @text_result
    async def get_recent_runs(...)

- `reads`: changes nothing.
- `adds`: only ever adds something new. The same call again adds it again.
- `sets`: changes a value that can be set back (a status, a pair of shoes).
  The same call again changes nothing further.
- `replaces`: can remove something, or put new text, a new plan or a new
  session in the place of the old one, which is then gone. `repeatable=True`
  when the same call again changes nothing further.

They are hints: what a token may do is decided by the API, not here.
`tests/test_annotations.py` lists every tool with the one it uses.
"""

from typing import Any

from mcp.types import ToolAnnotations


def _hints(title: str, *, read_only: bool, destructive: bool, idempotent: bool) -> dict[str, Any]:
    return {
        "title": title,
        "annotations": ToolAnnotations(
            # Twice, because older clients look for the title in here.
            title=title,
            readOnlyHint=read_only,
            destructiveHint=destructive,
            idempotentHint=idempotent,
            # Every tool works on the athlete's own data on their own server.
            openWorldHint=False,
        ),
    }


def reads(title: str) -> dict[str, Any]:
    return _hints(title, read_only=True, destructive=False, idempotent=True)


def adds(title: str) -> dict[str, Any]:
    return _hints(title, read_only=False, destructive=False, idempotent=False)


def sets(title: str) -> dict[str, Any]:
    return _hints(title, read_only=False, destructive=False, idempotent=True)


def replaces(title: str, *, repeatable: bool = False) -> dict[str, Any]:
    return _hints(title, read_only=False, destructive=True, idempotent=repeatable)
