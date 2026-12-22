"""Shared slowapi limiter.

Lives in its own module so routes and ``main`` can import the same limiter
instance without a circular import.

The key is the client address as uvicorn reports it. Behind a reverse proxy
that is the proxy's own address — one bucket shared by every client, so a
single client hammering the login locks everyone out — unless the proxy's
address is listed in FORWARDED_ALLOW_IPS, in which case uvicorn takes the
client from X-Forwarded-For. deploy/https/caddy.yml sets that up; see README
"Exposing the server".

An IPv6 address counts by its first 64 bits. That is what one connection is
given, and whoever has it can send every request from another address in it:
counted one by one, five logins a minute were as many as anyone cared to make.

One customer is often given a /48, which is 65,536 of those, so the login has a
second and looser limit per /48 (`site_key`). Not a limit per account name,
which would stop guessing from anywhere: whoever knows a name could then use
it up and keep its owner out. This one can only be in the way of the attacker's
own neighbours. What it leaves, guessing from many networks at once, is held
down by how many passwords the server checks at a time (app/hashing.py).
"""

import ipaddress

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request


def _network(request: Request, prefix: int) -> str:
    address = get_remote_address(request)
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:  # not an address (the test client, a socket)
        return address
    if ip.version == 4:
        return str(ip)
    if ip.ipv4_mapped:
        return str(ip.ipv4_mapped)
    return str(ipaddress.ip_network((int(ip), prefix), strict=False))


def client_key(request: Request) -> str:
    """Who to count a request under: the address, or its network for IPv6."""
    return _network(request, 64)


def site_key(request: Request) -> str:
    """The same, with everything one IPv6 customer may have been given."""
    return "site:" + _network(request, 48)


def account_key(request: Request) -> str:
    """The signed-in account, for a route that takes a token."""
    return f"account:{request.state.user_id}"


limiter = Limiter(key_func=client_key)
