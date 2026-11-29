import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Invite(Base):
    """One invitation link an admin handed out (app/invites.py).

    Whoever opens the link picks a username and a password and has an account.
    A row is an invitation nobody has used yet: it is deleted when it is
    used, when the admin withdraws it, and by the next invitation made after
    it ran out.
    """

    __tablename__ = "invites"

    # What the admin's list withdraws it by. Knowing it grants nothing.
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # SHA-256 hex of the code in the link; the code itself is never stored.
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    # The admin who made it. An invitation is only good while that account is
    # still an active admin.
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Who it is for, in the admin's words. Tells the admin's list one waiting
    # invitation from another, and is filled in for the person who opens it.
    display_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
