"""Sending less over the wire: gzip and Brotli for a browser or phone that takes it.

Nothing in front of the server does this on a plain LAN address or behind
Tailscale Serve, so the server does. Two parts:

- **The dashboard's files are compressed once, when it is built**
  (frontend/scripts/compress.mjs puts app.js.br and app.js.gz next to app.js),
  and `static_file` picks the one the browser takes. No work per request.
- **JSON answers of the API are compressed as they are sent** (`CompressJSON`),
  at gzip's lightest level. That gives nearly all of the gain: a run with its
  samples goes from 755 kB to 149 kB in 2 ms, and level 6 takes five times as
  long to reach 133 kB. It earns its time back on anything slower than a fast
  wired network, also on a server ten times slower than the laptop this was
  measured on.

`CompressJSON` only touches what it was made for, a 200 with JSON from a GET
under /api/, in one piece. Everything else passes through as it is: the coach
endpoint and its event streams, downloads (a zip is compressed already), and
answers too small to gain from it.

Answers under _WITH_SECRETS are left alone too. Compressing a secret together
with text an attacker chose gives the secret away through the length of the
answer (the BREACH attack). It would take a browser that can be made to ask,
and one cannot here: the session is a header the dashboard adds, not a cookie.
But those answers are small, so there is nothing to win either. The ones that
hold a token, a pairing code or an invitation answer a POST and are out for
that reason alone.
"""

import gzip
from mimetypes import guess_type
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import FileResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# What fits in one network packet arrives no sooner for being smaller.
_MIN_BYTES = 1400
_LEVEL = 1
# From here on compressing is worth a thread: it would hold up every other
# request for milliseconds on a small server.
_THREAD_BYTES = 64 * 1024

_WITH_SECRETS = ("/api/auth/", "/api/oauth/", "/api/admin/")


def accepted(header: str) -> set[str]:
    """The codings an Accept-Encoding header names and does not refuse."""
    found = set()
    for part in header.lower().split(","):
        coding, _, parameters = part.partition(";")
        name, _, weight = parameters.partition("=")
        try:
            refused = name.strip() == "q" and float(weight) == 0
        except ValueError:
            refused = True
        if coding.strip() and not refused:
            found.add(coding.strip())
    return found


def static_file(path: Path, accept_encoding: str, headers: dict[str, str]) -> FileResponse:
    """A file of the dashboard's build, compressed when the build has it so
    and the browser takes it. Each form has an ETag of its own, since that is
    made from the size and time of the file that is sent."""
    takes = accepted(accept_encoding)
    chosen, extra = path, {}
    for coding, suffix in (("gzip", ".gz"), ("br", ".br")):  # the smallest last
        smaller = path.with_name(path.name + suffix)
        if smaller.is_file():
            extra["Vary"] = "Accept-Encoding"
            if coding in takes:
                chosen = smaller
                extra["Content-Encoding"] = coding
    return FileResponse(chosen, media_type=guess_type(path.name)[0], headers={**headers, **extra})


class CompressJSON:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        if (
            scope["type"] != "http"
            or scope["method"] != "GET"
            or not path.startswith("/api/")
            or path.startswith(_WITH_SECRETS)
        ):
            await self.app(scope, receive, send)
            return

        takes_gzip = "gzip" in accepted(",".join(Headers(scope=scope).getlist("accept-encoding")))
        # The start of an answer that may be compressed: held back until its
        # body is there, because the length is in the headers.
        held: Message | None = None

        async def send_smaller(message: Message) -> None:
            nonlocal held
            if message["type"] == "http.response.start":
                headers = MutableHeaders(raw=message["headers"])
                if (
                    message["status"] == 200
                    and headers.get("content-type", "").startswith("application/json")
                    and "content-encoding" not in headers
                    and "etag" not in headers
                ):
                    # Also on the answer that is not compressed: a cache must
                    # not hand it to the next client as the only form.
                    headers.add_vary_header("Accept-Encoding")
                    message["headers"] = headers.raw
                    held = message
                    return
            elif held is not None:
                start, held = held, None
                body = message.get("body", b"")
                if takes_gzip and not message.get("more_body", False) and len(body) >= _MIN_BYTES:
                    if len(body) >= _THREAD_BYTES:
                        body = await run_in_threadpool(gzip.compress, body, _LEVEL)
                    else:
                        body = gzip.compress(body, _LEVEL)
                    headers = MutableHeaders(raw=start["headers"])
                    headers["Content-Encoding"] = "gzip"
                    headers["Content-Length"] = str(len(body))
                    start["headers"] = headers.raw
                    message = {**message, "body": body}
                await send(start)
            await send(message)

        await self.app(scope, receive, send_smaller)
