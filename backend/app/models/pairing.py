import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PairingCode(Base):
    """One code for connecting the phone app without typing (app/pairing.py).

    The dashboard shows the code as a QR code; the app trades it for a token
    of its own. A row is waiting until `redeemed_at` is set or `expires_at`
    passes, and is kept for a while after that only so the dashboard can say
    what became of the code it is still showing.
    """

    __tablename__ = "pairing_codes"

    # What the dashboard asks about while the code is on screen. Knowing it
    # grants nothing: the answer is only given to the athlete who made it.
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # SHA-256 hex of the code; the code itself is never stored.
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    # Set together when a phone trades the code in. The name is the one the
    # phone gave for itself, kept here so the dashboard can show which device
    # connected.
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    device_name: Mapped[str | None] = mapped_column(Text, nullable=True)
