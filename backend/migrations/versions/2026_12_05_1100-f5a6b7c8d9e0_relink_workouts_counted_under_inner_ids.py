"""relink workouts counted under a composition's inner id

A queue item has its own id, and the composition stored with it carries
another one inside. An edit the coach sent under the inner id put the edited
session on the watch under that id, so the run that fulfilled it was uploaded
with a `plan_workout_id` no queue item has: the workout showed no session,
the session stayed open and in time read as missed.

This points such a workout at the queue item whose composition carries the id
it was uploaded with, and completes that item, stamped with the workout's
end, the way a link made by hand does. Only where there is no doubt: the id
names no queue item, exactly one of the same athlete's items carries it, no
other stray workout claims that item, and no workout counts for it already.

Nothing to undo on the way down: which rows were moved is not recorded, and
the links are right either way.

Revision ID: f5a6b7c8d9e0
Revises: d3e4f5a6b7c8
Create Date: 2026-12-05 11:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f5a6b7c8d9e0'
down_revision: Union[str, None] = 'd3e4f5a6b7c8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        WITH stray AS (
            SELECT w.id AS workout_id,
                   w.end_date,
                   q.id AS queue_id,
                   count(*) OVER (PARTITION BY w.id) AS items_carrying,
                   count(*) OVER (PARTITION BY q.id) AS workouts_claiming
            FROM workout w
            JOIN workout_queue q
              ON q.user_id = w.user_id
             AND lower(q.workout_data->>'id') = w.plan_workout_id::text
            WHERE NOT EXISTS (SELECT 1 FROM workout_queue own WHERE own.id = w.plan_workout_id)
        ),
        relinked AS (
            UPDATE workout w
               SET plan_workout_id = s.queue_id
              FROM stray s
             WHERE w.id = s.workout_id
               AND s.items_carrying = 1
               AND s.workouts_claiming = 1
               AND NOT EXISTS (SELECT 1 FROM workout taken WHERE taken.plan_workout_id = s.queue_id)
            RETURNING s.queue_id, s.end_date
        )
        UPDATE workout_queue q
           SET status = 'completed',
               completed_at = r.end_date
          FROM relinked r
         WHERE q.id = r.queue_id
           AND q.status <> 'completed'
        """
    )


def downgrade() -> None:
    pass
