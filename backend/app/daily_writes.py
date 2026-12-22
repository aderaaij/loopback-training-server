"""One upload of daily rows at a time per athlete.

The phone sends whole days (health metrics, nutrition) and raw sleep samples,
and two uploads of the same days can be under way at once: the history pass
next to an ordinary sync, a second phone, a request repeated after a timeout.
Two things went wrong then:

- **Deadlock.** An upload writes its days one by one in a single transaction.
  Two uploads that list the same days in a different order each hold a day the
  other one wants; Postgres ends one of them, which was a 500 and an upload
  lost.
- **Half a night.** A night is worked out from all the samples stored for it.
  Two uploads that each bring part of a night do not see each other's samples
  until they commit, so each works it out from its own part and the last one
  to finish leaves that as the night.

So each of these routes first locks the athlete's own row in `users` and
holds it until it commits. The second upload waits, and then reads what the
first one stored. Uploads of different athletes do not wait for each other.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def one_at_a_time(db: Session, user_id: uuid.UUID) -> None:
    """Wait for any other upload of this athlete's daily rows, and hold the
    next one off until this transaction ends. Call it before the first read
    the upload's writes depend on."""
    # FOR NO KEY UPDATE: every row that points at the athlete takes a key
    # share lock on this one when it is inserted, and those must not wait.
    db.execute(select(User.id).where(User.id == user_id).with_for_update(key_share=True))
