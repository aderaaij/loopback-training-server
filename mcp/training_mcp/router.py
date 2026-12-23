"""A FastMCP router whose tools keep the whole of their docstring.

FastMCP 3.4 takes a docstring apart (3.1 did not): the text up to "Args:" becomes the
tool's description, each argument's text goes into the input schema, and
everything after that is dropped without a word. Here what follows ("Returns:"
and the notes under it) is where a tool says what its figures mean and how far
to trust them, and that was 60% of what the coach is told about its tools.

So the description is passed in whole, as it was before. FastMCP adds the
arguments to the schema even then, which would send every one of them twice;
it does not see the docstring while it registers the tool.
"""

import inspect
from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP


class Router(FastMCP):
    """Use as `router = Router("name")`, and `@router.tool(**reads("Title"))`."""

    def tool(self, **options: Any) -> Callable[[Callable[..., Any]], Any]:  # type: ignore[override]
        def register(fn: Callable[..., Any]) -> Any:
            written = fn.__doc__
            options.setdefault("description", inspect.getdoc(fn))
            fn.__doc__ = None
            try:
                return super(Router, self).tool(**options)(fn)
            finally:
                fn.__doc__ = written

        return register
