"""Asking Garmin Connect for an athlete's own data, over its Personal API.

The athlete makes a key in Garmin Connect. It is traded for an access token
that is good for a day, and with that token everything is a GET: nothing can
be written to Garmin this way, and nothing about the athlete is sent there.
https://developer.garmin.com/gc-developer-program/personal/personal-api

The address is fixed, so nobody can point the server somewhere else with it.
No redirect is followed, and an answer has a largest size.

No line of the log and no message of an error holds the key or the token.
"""

import base64
import json
import time
from datetime import datetime, timedelta, timezone

import httpx

BASE = "https://personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"

_TIMEOUT = httpx.Timeout(30.0, connect=10.0)
_RENEW_BEFORE = timedelta(hours=1)
# When the token does not say.
_USUAL_LIFE = timedelta(hours=12)
MAX_ANSWER = 32 * 1024 * 1024

KEY_REFUSED = "key_refused"
BUSY = "busy"
UNREACHABLE = "unreachable"
UNEXPECTED = "unexpected"


class GarminError(Exception):
    """`reason` is one of the words above. `status` is what Garmin answered,
    None when it did not."""

    def __init__(self, reason: str, status: int | None = None, retry_after: float | None = None) -> None:
        super().__init__(f"{reason} ({status})" if status else reason)
        self.reason = reason
        self.status = status
        self.retry_after = retry_after

    @property
    def for_everything(self) -> bool:
        """Whether the next request would fail the same way, whatever it asks for."""
        return self.reason != UNEXPECTED


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after", "")
    return float(value) if value.isascii() and value.isdecimal() else None


def _failure(response: httpx.Response) -> GarminError:
    status = response.status_code
    if status == 429:
        return GarminError(BUSY, status, _retry_after(response))
    if status >= 500:
        return GarminError(UNREACHABLE, status, _retry_after(response))
    return GarminError(UNEXPECTED, status)


def _expiry(token: str) -> datetime:
    """When the token says it ends. It is only read, not checked: it goes back
    to the one who made it."""
    now = datetime.now(timezone.utc)
    try:
        body = token.split(".")[1]
        said = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))["exp"]
        return datetime.fromtimestamp(float(said), timezone.utc)
    except (IndexError, KeyError, TypeError, ValueError, OverflowError, OSError):
        return now + _USUAL_LIFE


class Garmin:
    """One athlete's Garmin Connect. `token` and `expires_at` change when a
    new token was needed; the caller keeps them for the next time."""

    def __init__(
        self,
        key: str,
        token: str | None = None,
        expires_at: datetime | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._key = key
        self.token = token
        self.expires_at = expires_at
        self._http = httpx.Client(
            base_url=BASE, timeout=_TIMEOUT, follow_redirects=False, trust_env=True, transport=transport
        )

    def __enter__(self) -> "Garmin":
        return self

    def __exit__(self, *_exc: object) -> None:
        self._http.close()

    def _ask(self, method: str, path: str, params: dict | None, accept: str, authorization: str) -> httpx.Response:
        try:
            with self._http.stream(
                method, path, params=params, headers={"Accept": accept, "Authorization": authorization}
            ) as response:
                read = bytearray()
                started = time.monotonic()
                for piece in response.iter_bytes():
                    read += piece
                    if len(read) > MAX_ANSWER:
                        raise GarminError(UNEXPECTED, response.status_code)
                    if time.monotonic() - started > 120:
                        raise GarminError(UNREACHABLE)
                headers = {k: v for k, v in response.headers.items() if k.lower() == "retry-after"}
                return httpx.Response(response.status_code, content=bytes(read), headers=headers)
        except (httpx.HTTPError, httpx.InvalidURL):
            # Without the original: its text holds the address asked for.
            raise GarminError(UNREACHABLE) from None

    def sign_in(self) -> None:
        """Trade the key for a token."""
        response = self._ask("POST", TOKEN_PATH, None, "*/*", f"ApiKey {self._key}")
        if response.status_code in (401, 403):
            raise GarminError(KEY_REFUSED, response.status_code)
        if not response.is_success:
            raise _failure(response)
        token = response.text.strip().strip('"')
        if not token or not token.isascii() or not token.isprintable() or " " in token:
            raise GarminError(UNEXPECTED, response.status_code)
        self.token, self.expires_at = token, _expiry(token)

    def _fetch(self, path: str, params: dict | None, accept: str) -> httpx.Response:
        soon = datetime.now(timezone.utc) + _RENEW_BEFORE
        fresh = self.token is None or self.expires_at is None or self.expires_at <= soon
        if fresh:
            self.sign_in()
        response = self._ask("GET", path, params, accept, f"Bearer {self.token}")
        if response.status_code == 401 and not fresh:
            # Tokens can end before their time.
            self.sign_in()
            response = self._ask("GET", path, params, accept, f"Bearer {self.token}")
        if response.status_code == 401:
            raise GarminError(KEY_REFUSED, 401)
        if not response.is_success:
            raise _failure(response)
        return response

    def get(self, path: str, params: dict | None = None) -> object | None:
        """The answer, or None when Garmin has nothing for it."""
        response = self._fetch(path, params, "application/json")
        if not response.content.strip():
            return None
        try:
            return response.json()
        except ValueError:
            raise GarminError(UNEXPECTED, response.status_code) from None

    def file(self, activity_id: int) -> bytes:
        """The recording of an activity as the watch made it, in a zip."""
        return self._fetch(f"/download-service/files/activity/{activity_id:d}", None, "application/zip, */*").content
