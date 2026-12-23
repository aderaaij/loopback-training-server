"""Inviting someone, instead of making their account for them.

Until this, an admin chose a username and a password for each member of the
household and had to get both to them. With this the admin hands out a link.
Whoever opens it picks their own username and password, is signed in on the
spot, and is shown how to connect their phone and their coach.

The flow, and who makes each request:

1. An admin asks for an invitation (`create`). The dashboard builds the link
   from the address it is open at and the code, and shows it once: to copy,
   to share, or as a QR code for someone standing next to them.
2. The person opens the link, which is a page of the dashboard (`/join`). The
   page asks whether the code is good and who it is from (`find`).
3. They pick a username and a password (`accept`). The answer has the shape
   of a login's, with an ordinary full token for that browser.

Things worth not re-deriving:

- **The link holds a code, not an account.** Nothing exists for the person
  until they accept, so an invitation nobody opens leaves no half-made
  account behind, and the admin never knows anyone's password.
- **It works once, and for seven days** (`INVITE_TTL`). Days where a pairing
  code gets minutes, because it travels in a message and is opened whenever
  that is read. What limits the damage of a link that got into the wrong
  hands is what it is good for: one new account of the ordinary kind, empty,
  never an admin, and visible to every admin from the moment it exists.
- **Only the hash is stored**, as with tokens and pairing codes. So the
  admin's list can withdraw a waiting invitation and cannot show its link
  again: a lost link is replaced by a new invitation.
- **One statement takes the invitation**, a `DELETE … RETURNING`, so two
  people holding the same link cannot both get an account out of it. When
  the account then cannot be made (the username is taken, the password too
  short) the transaction is rolled back, which puts the invitation back.
- **A used invitation leaves no row.** What happened is in the audit trail
  (`user_created`, with `method: invite` and the admin who invited).
- **It is good only while the admin who made it is one.** `find` and
  `accept` both look, and `forget` drops an admin's waiting invitations when
  their password is changed or reset or their account is deactivated: the
  three things someone does who thinks another person had access, the same
  rule as for pairing codes. An invitation that person made beforehand would
  otherwise still make them an account afterwards.
- **The address is not the server's business.** The dashboard puts the
  address it is open at into the link and the admin can change it there; the
  server only ever sees the code. The link works wherever the dashboard
  does, which on an install that publishes only the coach is not the
  internet.
- **The code is never in an address the server is asked for.** In the link
  it sits after the `#`, which a browser does not send, and the page hands
  it over in the body of a POST. So it is in no access log and no referrer.
- **What the person types is checked here, not by the request models.** The
  two routes take no token, and FastAPI's own refusal quotes the offending
  value back, which failed as a 500 for text that cannot be encoded until
  app/request_errors.py (see the same note in app/pairing.py). A password
  that cannot be encoded would fail the same way inside the hashing.
- **Usernames picked here are plain**: lower-case letters, digits, dots,
  hyphens and underscores. Narrower than what an admin may type by hand, on
  purpose: the person types it again on a phone to sign in, where an
  accented letter can arrive in two different encodings and then not match.
  The display name is where the real name goes.
"""

import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.hashing import hash_for_member
from app.models.api_token import ApiToken
from app.models.invite import Invite
from app.models.user import User
from app.security import generate_token, hash_token

# Long enough for a message to be read at leisure, short enough that a link
# nobody used does not stay good for ever.
INVITE_TTL = timedelta(days=7)

# What `secrets.token_urlsafe` makes codes from, with room to spare on the
# length. Anything else was never a code, and is not hashed or looked up.
_CODE_SHAPE = re.compile(r"[A-Za-z0-9_-]{1,200}")

_USERNAME_SHAPE = re.compile(r"[a-z0-9._-]{1,32}")
MIN_PASSWORD = 8
# Far above any real password; it only keeps a stranger from having megabytes
# hashed.
_MAX_PASSWORD = 1024
_MAX_DISPLAY_NAME = 100

# What the browser that accepted is called under Devices & tokens. The same
# name a login from the dashboard gives itself.
SESSION_NAME = "Web dashboard"


class Refused(ValueError):
    """What the person typed cannot be used. The message is for them."""


class UsernameTaken(Refused):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def clean_display_name(value: str | None) -> str | None:
    """A name as it can be stored and shown, or None when nothing is left.

    Control characters and halves of a surrogate pair are dropped: the
    database refuses some of them.
    """
    if value is None:
        return None
    text = "".join(ch for ch in value if ch.isprintable()).strip()[:_MAX_DISPLAY_NAME].strip()
    return text or None


def _checked_username(value: str) -> str:
    username = value.strip().lower()
    if not _USERNAME_SHAPE.fullmatch(username):
        raise Refused("A username is 1 to 32 letters, digits, dots, hyphens or underscores, without spaces.")
    return username


def _check_password(value: str) -> None:
    if len(value) < MIN_PASSWORD:
        raise Refused(f"The password needs at least {MIN_PASSWORD} characters.")
    if len(value) > _MAX_PASSWORD:
        raise Refused("That password is too long.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused("That password holds a character that cannot be stored. Pick another.") from None


def _still_admin(user: User | None) -> bool:
    return user is not None and user.is_active and user.role == "admin"


def create(db: Session, admin: User, display_name: str | None) -> tuple[Invite, str]:
    """A fresh invitation from `admin`. Returns the row and the code, once.

    Staged, not committed, so the caller's audit event lands with it.
    """
    now = _now()
    # Everyone's that have run out: nothing reads those any more, and this is
    # the only tidying the table gets.
    db.execute(delete(Invite).where(Invite.expires_at <= now))
    code = secrets.token_urlsafe(32)
    row = Invite(
        created_by=admin.id,
        code_hash=hash_token(code),
        display_name=clean_display_name(display_name),
        expires_at=now + INVITE_TTL,
    )
    db.add(row)
    db.flush()
    return row, code


def waiting(db: Session) -> list[tuple[Invite, User]]:
    """The invitations that can still be used, newest first, each with its admin."""
    rows = db.execute(
        select(Invite, User)
        .join(User, User.id == Invite.created_by)
        .where(Invite.expires_at > _now(), User.is_active.is_(True), User.role == "admin")
        .order_by(Invite.created_at.desc())
    ).all()
    return [(invite, admin) for invite, admin in rows]


def find(db: Session, code: str) -> tuple[Invite, User] | None:
    """The waiting invitation a code belongs to, with the admin who made it."""
    if not _CODE_SHAPE.fullmatch(code):
        return None
    row = db.execute(
        select(Invite, User)
        .join(User, User.id == Invite.created_by)
        .where(Invite.code_hash == hash_token(code), Invite.expires_at > _now())
    ).first()
    if row is None or not _still_admin(row[1]):
        return None
    return row[0], row[1]


def accept(
    db: Session, code: str, *, username: str, password: str, display_name: str | None
) -> tuple[User, User, ApiToken, str] | None:
    """Trade an invitation for an account and a session in it.

    Returns the new user, the admin who invited them, the token row and the
    token itself; None when the code is not good. Raises `Refused` (with
    `UsernameTaken` as one kind of it) when the code is good and what was
    typed is not, after putting the invitation back.

    Stages the account and the token without committing, so the caller's
    audit event lands with them.
    """
    if find(db, code) is None:
        return None
    # Everything that can be said about what was typed comes first, and then
    # the hash, which takes long enough that neither the invitation nor a
    # database connection should be held for it.
    name = _checked_username(username)
    _check_password(password)
    if db.scalar(select(User.id).where(User.username == name)) is not None:
        raise UsernameTaken("That username is taken. Pick another.")
    password_hash = hash_for_member(db, password)
    taken = db.execute(
        delete(Invite)
        .where(Invite.code_hash == hash_token(code), Invite.expires_at > _now())
        .returning(Invite.created_by, Invite.display_name)
    ).first()
    if taken is None:
        return None
    try:
        admin = db.get(User, taken.created_by)
        if not _still_admin(admin):
            # No longer an admin since the invitation was made. It goes back
            # as it was, and stays as worthless.
            db.rollback()
            return None
        user = User(
            username=name,
            # What they typed, else what the admin called them, else the username.
            display_name=clean_display_name(display_name) or taken.display_name or name,
            role="user",
            password_hash=password_hash,
        )
        db.add(user)
        try:
            db.flush()
        except IntegrityError:
            # Someone took the name between the look above and here.
            raise UsernameTaken("That username is taken. Pick another.") from None
    except Refused:
        db.rollback()
        raise
    raw = generate_token()
    token = ApiToken(user_id=user.id, token_hash=hash_token(raw), name=SESSION_NAME)
    db.add(token)
    return user, admin, token, raw


def withdraw(db: Session, invite_id: uuid.UUID) -> Invite | None:
    """Delete a waiting invitation. Staged, not committed. None when there is none."""
    row = db.get(Invite, invite_id)
    if row is None:
        return None
    db.delete(row)
    return row


def forget(db: Session, user_id: uuid.UUID) -> None:
    """Drop the invitations `user_id` made that are still waiting. Staged, not committed."""
    db.execute(delete(Invite).where(Invite.created_by == user_id))
