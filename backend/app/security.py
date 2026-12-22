"""Password hashing and API-token helpers.

Passwords are hashed with argon2. API tokens are high-entropy random strings;
only their SHA-256 hash is stored (the entropy makes a plain hash safe — there
is nothing to brute-force as there is with a low-entropy password).
"""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_ph = PasswordHasher()

# What a password is checked against when there is no account to check, so
# that the answer takes as long as for one that exists.
_NO_ACCOUNT = _ph.hash(secrets.token_urlsafe(32))

# Tokens are prefixed so they are recognisable in configs/logs and greppable.
TOKEN_PREFIX = "tapi_"


def hash_password(password: str) -> str:
    # A route goes through app/hashing.py, which bounds how many run at once.
    return _ph.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Whether the password is right. None (no account, or one that has no
    password) is always wrong, and takes as long to say."""
    try:
        return _ph.verify(password_hash or _NO_ACCOUNT, password) and password_hash is not None
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_token() -> str:
    """Return a fresh opaque API token (shown to the user exactly once)."""
    return TOKEN_PREFIX + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Return the stored form of a token (what lives in api_tokens.token_hash)."""
    return hashlib.sha256(token.encode()).hexdigest()