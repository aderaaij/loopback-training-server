"""An account that can be looked at and not changed.

Made for the public demo: an account whose password is on the website, so
anyone can sign in and look round, and nobody can change what the next
visitor sees. `users.read_only` marks it, and an admin sets it through
`/api/admin/users` (scripts/seed_demo.py does, once the data is in).

With a token of such an account every request that would change something is
refused with a 403, in `get_current_user` (app/auth.py), the one place every
authenticated request passes through. The request method alone decides: GET,
HEAD and OPTIONS pass and everything else is refused. So a route added later
is closed to these accounts without anyone listing it. The price is that a
POST which only reads (validating a plan) is refused with the rest, and that
a GET which writes would slip through. The only one today is the admin's
event feed, which prunes old rows, and an admin cannot be read-only.

What that leaves such an account able to do:

- sign in. Login is not an authenticated request, and it has to make a
  token. The login rate limit is what bounds how many;
- read everything the account holds, in the dashboard, the phone app or
  through the coach's tools. The tools that write get the same 403.

And what it cannot do, beyond changing training data: change its password,
make or revoke tokens (the dashboard's Log out forgets its token and leaves
the row behind), make a QR code for a phone, approve an assistant, upload
from a phone.

Everyone who signs in shares the account, so `GET /api/auth/me` lists only
the token that asked (app/routes/auth.py): one visitor has no business
seeing the devices of the others.

The status is 403 and never 401: the dashboard and the app both read a 401
as "this session is dead" and sign out.
"""

SAFE_METHODS: frozenset[str] = frozenset({"GET", "HEAD", "OPTIONS"})

REFUSED = "This account is read-only: nothing can be changed or uploaded with it."


def read_only_may(method: str) -> bool:
    """Whether a read-only account may make a request with this method."""
    return method.upper() in SAFE_METHODS
