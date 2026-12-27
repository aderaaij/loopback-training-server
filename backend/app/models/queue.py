import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class WorkoutQueue(Base):
    __tablename__ = "workout_queue"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_type: Mapped[str] = mapped_column(String(100), index=True)
    title: Mapped[str] = mapped_column(String(255))
    plan_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("plans.id", ondelete="SET NULL"), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    workout_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(50), index=True, default="pending")
    scheduled_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    # The pair the athlete means to wear, picked ahead of the run. The
    # workout that counts for this session takes it when it arrives
    # (`_planned_shoe_id` in routes/workouts.py). A column and not a key in
    # workout_data, which an edit of the session replaces as a whole.
    # Deleting the pair clears this, and so does retiring it (routes/shoes.py).
    planned_shoe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shoe.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # The athlete may leave this session out. It goes on the watch like any
    # other and counts like any other when it is done; left undone, it is not
    # a missed one once its day has passed: nobody asks about it, and the
    # plan's progress has it with the sessions let go (`_progress_by_plan` in
    # routes/plans.py). The status says nothing of this and stays what it was:
    # whoever reads a session's state looks at this beside it. A column for
    # the reason planned_shoe_id is one.
    optional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
