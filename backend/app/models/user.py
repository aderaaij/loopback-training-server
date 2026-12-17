import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

# Kept as a literal rather than imported from app.data_consent: that module
# depends on app.auth, which depends on this one. `test_data_consent.py`
# asserts a freshly created user ends up with exactly DEFAULT_DOMAINS, so the
# duplication cannot drift silently.
_DEFAULT_CONSENT_SQL = "ARRAY['training','recovery','body','activity','nutrition']::text[]"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    # NULL password_hash = login disabled until a password is set (e.g. the
    # seeded bootstrap admin before the first `cli bootstrap`).
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False, default="")
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Can be looked at and not changed (app/read_only.py). For the public
    # demo's account, whose password everyone has.
    read_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Which categories of health data the coach may read (app/data_consent.py).
    # A text[] rather than five booleans so a new domain needs no migration and
    # an unknown one round-trips harmlessly.
    data_consent: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text(_DEFAULT_CONSENT_SQL)
    )
    # Two stamps on purpose: the app re-reports on every launch, so `reported`
    # answers "is this athlete's app still telling us?" (NULL = never has) while
    # `updated` answers "when did the choice last change?".
    data_consent_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_consent_reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Display units the athlete reads in: "metric" or "imperial" (app/units.py).
    # NULL = never chosen, which is not the same as metric: each client then
    # falls back to its own default (the phone to the device's region) and the
    # coach to metric. Display only; everything stored and sent stays metric.
    units: Mapped[str | None] = mapped_column(String(16), nullable=True)
    units_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # First day of the week on the dashboard calendar: "monday" or "sunday".
    # NULL = never chosen, which clients read as Monday, so installs that
    # predate the setting look exactly as they did. Display only.
    week_start: Mapped[str | None] = mapped_column(String(16), nullable=True)
    week_start_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Where the athlete lives, as an IANA zone name ("America/New_York"): the
    # zone their days are counted in (app/local_day.py). NULL = never set,
    # which reads as UTC, so installs that predate the setting count days
    # exactly as they did.
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    timezone_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # The app the athlete logs strength training in, a key of
    # app/strength_apps.py ("hevy"). NULL = none of them, or never chosen;
    # strength_app_updated_at tells the two apart (NULL = never chosen). The
    # coach is told about the app in the plan context, and about no app when
    # there is none. The migration that added it set "hevy" for every account
    # that already had a workout from Hevy.
    strength_app: Mapped[str | None] = mapped_column(String(32), nullable=True)
    strength_app_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tokens: Mapped[list["ApiToken"]] = relationship(  # noqa: F821
        "ApiToken", back_populates="user", cascade="all, delete-orphan"
    )
