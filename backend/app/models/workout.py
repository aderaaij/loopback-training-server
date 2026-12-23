import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, Numeric, String, Text, func, select, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.database import Base


class WorkoutAnalysis(Base):
    """What the coach concluded about one workout, written to the athlete.

    When the athlete talks a run through with their assistant, the conclusion
    used to live in that conversation only. The coach saves it here, so the
    athlete reads it on the run in the dashboard and the phone app, and a
    later conversation reads what was concluded before.

    One per workout, which is why the workout's id is the key: saving again
    replaces the text. It is a table of its own rather than columns on
    `workout` for three reasons. The phone uploads a workout two or three
    times and that upsert writes the workout's row; nothing in it can reach
    this one. Lists of workouts never load the text. And writing an analysis
    leaves the workout's own `updated_at` alone.

    The text is plain text or light Markdown (paragraphs, **bold**, *italic*,
    "- " bullets). It is stored as given and rendered by the clients.
    """

    __tablename__ = "workout_analysis"

    workout_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workout.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # A few words for the top of the card. Optional.
    headline: Mapped[str | None] = mapped_column(String(140), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    # Set by the route, not the database: created_at is when the first
    # analysis of this workout was saved and stays through replacements,
    # updated_at moves only when the text changes.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Workout(Base):
    __tablename__ = "workout"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_type: Mapped[str] = mapped_column(String(100), index=True)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_distance: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_energy_burned: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # The IANA zone the workout was recorded in, when the upload said which
    # (an Apple Watch workout does, as HKTimeZone in its metadata). Its day
    # is read in this zone; NULL falls back to the athlete's own
    # (app/local_day.py). start_date and end_date stay instants.
    time_zone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    plan_workout_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    # True once the athlete has linked or unlinked this workout by hand. From
    # then on plan_workout_id is theirs: an upload no longer writes it.
    plan_link_manual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    # The pair worn. Deleting the pair keeps the workout and clears this.
    shoe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shoe.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Set once someone picked, changed or took off the pair by hand, and for
    # a pair picked ahead on the session the workout counts for
    # (workout_queue.planned_shoe_id). False means shoe_id is still whatever
    # the automatic default made it.
    shoe_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    effort_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 1), nullable=True)
    estimated_effort_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 1), nullable=True)
    # Heart rate (bpm) as the workout ended, and one and two minutes later.
    # The drop between them is the recovery figure. All null when the watch
    # recorded nothing usable after the end.
    end_heart_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    heart_rate_after_1min: Mapped[float | None] = mapped_column(Float, nullable=True)
    heart_rate_after_2min: Mapped[float | None] = mapped_column(Float, nullable=True)
    # The VO2 max estimate (mL/kg/min) Health recorded for this workout. A
    # `body` figure under data consent, like the daily one.
    vo2_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Everything the phone sent beyond the columns above: for a GPS run the
    # route and every sample series, about 600 kB. Deferred, so a query for
    # workouts does not fetch it: a list, the calendar and the plan checks
    # need a few columns of many rows, and used to pull every row's samples
    # along (87 MB from the database for the 200 rows the phone lists on
    # launch). Reading the attribute still works anywhere and fetches it for
    # that one row. A query that needs it for its rows asks with
    # `undefer(Workout.data)`, as the detail routes do.
    data: Mapped[dict] = mapped_column(JSONB, nullable=False, deferred=True)
    # How this workout differed from the session it counts for, and what the
    # athlete said about it: the phone works out the first, the athlete gives
    # the second (app/schemas/workout.py, PlanDeviationRead). Null for a
    # workout that matched its session or counts for none. It describes the
    # link in plan_workout_id, so it is cleared whenever that changes.
    plan_deviation: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), nullable=True)
    # The session in plan_workout_id as it stood when this was run, title and
    # composition (app/session_as_run.py). NULL when that is not certain, and
    # cleared with the link. Deferred: lists have no use for it.
    session_as_run: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), nullable=True, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    # Whether the coach's analysis of this workout has been saved
    # (WorkoutAnalysis above). Read with the row as a yes or no, so a list of
    # workouts can mark the ones that have one without loading any text.
    has_analysis: Mapped[bool] = column_property(
        select(WorkoutAnalysis.workout_id)
        .where(WorkoutAnalysis.workout_id == id)
        .correlate_except(WorkoutAnalysis)
        .exists()
    )

    __table_args__ = (
        Index("ix_workout_activity_start", "activity_type", "start_date"),
        CheckConstraint(
            "effort_score IS NULL OR (effort_score BETWEEN 1 AND 10)",
            name="effort_score_range",
        ),
        CheckConstraint(
            "estimated_effort_score IS NULL OR (estimated_effort_score BETWEEN 1 AND 10)",
            name="estimated_effort_score_range",
        ),
    )
