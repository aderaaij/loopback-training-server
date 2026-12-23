"""Lists with a limit, and saying so when the limit cut them short.

A tool that returns "the 10 newest" of 48 workouts as a bare list lets the
coach count to 10 and call it eight weeks of training. So one row more than
the limit is asked for, and when it is there the answer becomes an object:

    {"truncated": "<what is missing and how to get it>", "items": [...]}

`truncated` comes first, to be read before the rows. A list that is complete
stays a bare list. At the most the API gives in one call there is no asking for
one more, so a full answer there says that there may be more.
"""

from collections.abc import Awaitable, Callable
from typing import Any


def cut_note(shown: str, limit: int, most: int, narrow: str, certain: bool) -> str:
    """The sentence for a list that was cut at `limit`.

    `shown` completes "these are the 10 …" ("newest workouts"), `narrow` is a
    sentence on how to reach the rest without a higher limit. `certain` is
    whether a row beyond the limit was seen.
    """
    if limit >= most:
        return (
            f"{'Not' if certain else 'Maybe not'} everything: these are the {limit} {shown}, the most "
            f"one call gives, and there {'are' if certain else 'may be'} more. {narrow}"
        )
    return (
        f"Not everything: these are the {limit} {shown}, and there are more. "
        f"Raise `limit` (at most {most}) to get them. {narrow} "
        "Do not count or add up these items as if they were all of them."
    )


def cut(rows: Any, limit: int, most: int, shown: str, narrow: str) -> Any:
    """`rows`, held to `limit`, with the note when that left something out."""
    if not isinstance(rows, list) or len(rows) < limit or (len(rows) == limit < most):
        return rows
    return {"truncated": cut_note(shown, limit, most, narrow, len(rows) > limit), "items": rows[:limit]}


async def up_to(
    limit: int, most: int, fetch: Callable[[int], Awaitable[Any]], shown: str, narrow: str
) -> Any:
    """Fetch at most `limit` rows with `fetch(how_many)`. `most` is the API's
    own maximum, above which it refuses the request."""
    return cut(await fetch(min(limit + 1, most)), limit, most, shown, narrow)
