import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class GarminLink(Base):
    """An athlete's Garmin Connect (app/garmin_sync.py). None until they paste
    a key.

    A table of its own and not columns on `users`: that row is loaded with
    every request, and the key has no business there. The server has to send the
    key, so unlike a token of its own it cannot be kept as a hash, and a key to
    decrypt it with would lie next to it. It is left out of the data export
    and is in no answer of the API.
    """

    __tablename__ = "garmin_link"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    api_key: Mapped[str] = mapped_column(Text, nullable=False)
    # What the key was last traded for; good for a day.
    access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    access_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Workouts from this day on are still to be looked at.
    read_from: Mapped[date] = mapped_column(Date, nullable=False)
    # The daily figures, sleep and food (app/garmin_health.py). Off unless asked
    # for: with the iPhone app they come from Apple Health already, and with
    # both the last one to write a day wins.
    health: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    # How far back to go, and how far back it has come.
    health_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    health_reached: Mapped[date | None] = mapped_column(Date, nullable=True)
    # When the latest days were last read.
    health_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Null while the sync is stopped, because Garmin refused the key.
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Why the last try failed (key_refused, busy, unreachable, unexpected).
    problem: Mapped[str | None] = mapped_column(String(40), nullable=True)
    failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self) -> str:
        return f"<GarminLink {self.user_id}>"


class GarminActivity(Base):
    """A Garmin activity that was looked at. It is not looked at again, so a
    workout the athlete deletes here does not come back with the next sync."""

    __tablename__ = "garmin_activity"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    activity_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    # added, already_there, filled_in or failed.
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
