import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, func, select
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.database import Base

# Statuses whose schedules still describe sessions that are going to happen.
# "upcoming" is a block built ahead of its start date: it must stay out of
# "which plan am I on right now" answers, but its sessions are real and dated,
# so anything reasoning over the *future timeline* — calendar, strength
# collisions, next-plan — has to include it. It becomes "active" by itself on
# its start date (app/plan_start.py). Readers picking the current plan
# use "active" alone. Getting this wrong is silent: the sessions simply don't
# appear, and a check that finds nothing looks identical to a check that passed.
SCHEDULED_STATUSES = ("active", "upcoming")


class PlanReview(Base):
    """What the coach concluded about a whole plan, written to the athlete.

    The coach has always looked back on a block before building the next
    one, and the conclusion went into the next plan's description, where the
    athlete never read it as the result of the block it was about. Saved
    here, it is shown on the finished plan beside the plan's figures
    (app/plan_summary.py), and a later conversation reads it back.

    One per plan, which is why the plan's id is the key: saving again
    replaces it. A table of its own rather than keys in the plan's metadata,
    for the reasons `workout_analysis` is one: the coach rewrites a plan's
    metadata as a whole when it edits the plan and would drop the review
    without meaning to, lists of plans never load the text, and saving a
    review leaves the plan's own `updated_at` alone.

    `summary` and `headline` are plain text or light Markdown, as for a
    workout's analysis. `goal_outcomes` is the coach's verdict on single
    goals, a list of `{position, outcome, note}` where `position` is the
    goal's place in `metadata.goals`, counted from 1.
    """

    __tablename__ = "plan_review"

    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plans.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # A few words for the top of the card. Optional.
    headline: Mapped[str | None] = mapped_column(String(140), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    goal_outcomes: Mapped[list | None] = mapped_column(JSONB(none_as_null=True), nullable=True)
    # Set by the route, not the database: created_at is when the plan first
    # got a review and stays through replacements, updated_at moves only
    # when something in it changes.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    activity_type: Mapped[str] = mapped_column(String(100), index=True)
    status: Mapped[str] = mapped_column(String(50), index=True, default="active")
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    # Whether the coach's review of this plan has been saved (PlanReview
    # above). Read with the row as a yes or no, so a list of plans can show
    # which finished ones have none without loading any text.
    has_review: Mapped[bool] = column_property(
        select(PlanReview.plan_id).where(PlanReview.plan_id == id).correlate_except(PlanReview).exists()
    )
