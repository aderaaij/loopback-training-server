"""Best efforts: the fastest stretch of each standard distance in a run.

Worked out from the per-kilometre splits a run already carries
(`Workout.data["splits"]`, cut from the GPS route by the phone), on request.
Nothing is stored and nothing is predicted: it is arithmetic on what was
recorded. This module is the arithmetic; `routes/workouts.py` reads the runs
and picks the best of them.

How a run is read, and why:

- **A stretch is measured along the splits.** The boundaries between splits
  are the only points where both the distance covered and the time on the
  clock are known. A stretch starts or ends on one of them, and where the
  distance is not a whole number of splits the remaining part is taken at
  that split's average pace. For a stretch of a given length, the fastest
  one always has an end on a boundary, so those are the only ones tried. The
  cost of this resolution: an effort shorter than the splits around it (a
  400 m rep, a finishing sprint) is averaged with what surrounds it, so a
  short best such as 1 km usually comes out a little slow. Whole kilometres
  are exact.

- **The clock, not the moving time.** A split's `duration` leaves paused
  time out, but the route goes on while the watch is paused, so a split with
  a pause in it can hold distance that its `duration` never counted, and
  then comes out far faster than any kilometre around it: 3:50, say, in a
  run of 5:30 kilometres. The time used is therefore the clock between the
  split's `startDate` and `endDate`, pauses included, which is also what a
  race clock does. `duration` times a run only when none of its splits
  carries dates. In a run that has them, a split whose dates are missing
  or do not run forwards has no time on the clock: it ends a stretch, and
  the kilometres around it stay on the clock.

- **Distances are brought in line with the run's recorded distance.** The
  splits add up the route; the run's `total_distance` is the watch's own
  figure, the one every other screen shows, and the two differ by up to a
  percent or so either way. Left alone, a run the watch called 10.05 km
  could hold 9.95 km of splits and no 10 km at all, or its best 5 km would
  be slower than its own average pace. So each split is scaled by the same
  factor to make them add up to the recorded distance. A factor below one
  (the route is longer, as it is after walking around during a pause) only
  makes a run slower. A factor above one is capped at `_MAX_STRETCH`: a
  route that lost the signal for a while is short in one place, and
  stretching every other kilometre to make up for it would flatter them.

- **A split nobody could have run ends the stretch.** A split faster than
  `_FASTEST_PLAUSIBLE` (a GPS jump, a watch left running in a car), or one
  without a usable distance or time, is never part of a stretch; the splits
  before it and after it are read as separate pieces. A split is too fast
  when its time on the clock says so or its moving time does: a jump with a
  pause in the same kilometre is slow on the clock and still a jump.

- **No splits, no efforts.** A run without a route (treadmill, a source that
  writes no route to Health) has no splits, and its total alone says nothing
  about the fastest stretch inside it.
"""

import math
import threading
import uuid
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

# Key and length in metres, shortest first. The keys from 5k on are the ones
# the coach's `calculate_pace` takes as `race`.
DISTANCES: tuple[tuple[str, float], ...] = (
    ("1k", 1_000.0),
    ("5k", 5_000.0),
    ("10k", 10_000.0),
    ("half_marathon", 21_097.5),
    ("marathon", 42_195.0),
)

# How far the splits may be stretched to reach the recorded distance.
_MAX_STRETCH = 1.02

# Seconds per kilometre no split can beat. On foot that is two minutes (the
# world record for 1000 m is 2:11); for anything else it only keeps nonsense
# out.
_FASTEST_PLAUSIBLE_ON_FOOT = 120.0
_FASTEST_PLAUSIBLE_OTHER = 20.0
_ON_FOOT = frozenset({"running", "walking", "hiking"})

# Float noise in sums of distances, in metres.
_EPS = 1e-6


@dataclass(frozen=True, slots=True)
class Effort:
    """The fastest stretch of one distance in one run."""

    time: float  # seconds on the clock
    start_distance: float  # metres into the run where the stretch starts
    started_at: datetime | None  # when that was; None for splits without dates


@dataclass(frozen=True, slots=True)
class RunEfforts:
    """What one run holds: whether it has splits at all, and its efforts."""

    has_splits: bool
    efforts: dict[str, Effort]


class RunEffortsMemo:
    """What each run holds, remembered for as long as the run does not change.

    The splits sit inside `Workout.data`, next to the route and the sample
    series, and Postgres has to unpack a run's whole blob to hand over that
    one key: about a millisecond a run, so a second or more for a few years
    of running, on every visit to the screen. A run's efforts only change
    when the run does, so they are kept here under the run's `updated_at`
    and its blob is read again only after that moves.

    It is memory of this process and nothing else: empty after a restart,
    never the source of anything, and bounded (the oldest entries go first).
    Whose runs are asked about is the caller's business; an entry is only
    ever looked up by an id the caller got from the athlete's own rows.
    """

    def __init__(self, max_runs: int = 5000) -> None:
        self._max = max_runs
        self._runs: dict[uuid.UUID, tuple[datetime, RunEfforts]] = {}
        self._lock = threading.Lock()

    def get(self, workout_id: uuid.UUID, updated_at: datetime) -> RunEfforts | None:
        kept = self._runs.get(workout_id)
        return kept[1] if kept is not None and kept[0] == updated_at else None

    def put(self, workout_id: uuid.UUID, updated_at: datetime, run: RunEfforts) -> None:
        with self._lock:
            self._runs.pop(workout_id, None)
            while len(self._runs) >= self._max:
                self._runs.pop(next(iter(self._runs)))
            self._runs[workout_id] = (updated_at, run)

    def clear(self) -> None:
        with self._lock:
            self._runs.clear()


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) and value > 0 else None


def _instant(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _clock_times(entries: list[dict]) -> list[tuple[float | None, datetime | None]] | None:
    """Each split's time on the clock and the instant it started, or None
    when no split carries dates (such a run is timed by its `duration`s).

    A split's time is counted from where the one before it ended, so time
    between two splits, if there is any, is not lost. A split whose dates
    are missing or do not run forwards has no time (None). One such split
    must not send the whole run to its moving time, which would take every
    pause out of it; it ends a stretch instead.
    """
    out: list[tuple[float | None, datetime | None]] = []
    previous_end: datetime | None = None
    dated = False
    for entry in entries:
        start, end = _instant(entry.get("startDate")), _instant(entry.get("endDate"))
        if start is None or end is None:
            out.append((None, None))
            previous_end = None
            continue
        dated = True
        begun = previous_end if previous_end is not None else start
        seconds = (end - begun).total_seconds()
        if seconds <= 0:
            out.append((None, begun))
            previous_end = begun
            continue
        out.append((seconds, begun))
        previous_end = end
    return out if dated else None


def _fastest(distance: list[float], time: list[float], length: float) -> tuple[float, float, float] | None:
    """The fastest stretch of `length` metres in one unbroken piece of a run.

    `distance` and `time` are cumulative at each split boundary, both
    starting at 0. Returns the stretch's time, and the distance and time
    into the piece at which it starts. The first of equals wins.
    """
    last = len(distance) - 1
    if distance[last] < length - _EPS:
        return None

    def clock_at(metres: float) -> float:
        # The split that holds this point: the first boundary at or past it.
        j = min(max(bisect_left(distance, metres - _EPS), 1), last)
        share = (metres - distance[j - 1]) / (distance[j] - distance[j - 1])
        return time[j - 1] + min(max(share, 0.0), 1.0) * (time[j] - time[j - 1])

    best: tuple[float, float, float] | None = None
    # Starting on a boundary, then ending on one. The whole piece is both.
    starts = [d for d in distance if d + length <= distance[last] + _EPS]
    starts += [d - length for d in distance[bisect_right(distance, length - _EPS) :] if d - length >= -_EPS]
    for start in sorted(max(s, 0.0) for s in starts):
        begun = clock_at(start)
        taken = clock_at(start + length) - begun
        if best is None or taken < best[0] - 1e-9:
            best = (taken, start, begun)
    return best


def run_efforts(
    splits, total_distance: float | None = None, activity_type: str = "running"
) -> dict[str, Effort]:
    """The best effort over each of `DISTANCES` that this run holds, by key.
    A distance the run is too short for is left out; a run without usable
    splits gives an empty dict."""
    if not isinstance(splits, list) or not splits:
        return {}

    entries = [s if isinstance(s, dict) else {} for s in splits]
    metres = [_number(e.get("distance")) for e in entries]

    clock = _clock_times(entries)
    if clock is not None:
        seconds: list[float | None] = [c[0] for c in clock]
        begins: list[datetime | None] = [c[1] for c in clock]
    else:
        seconds = [_number(e.get("duration")) for e in entries]
        begins = [None] * len(entries)

    # Bring the splits in line with the recorded distance. Only when every
    # split has a distance: a sum with holes in it says nothing.
    recorded = _number(total_distance)
    if recorded is not None and all(m is not None for m in metres) and math.isfinite(sum(metres)):
        factor = min(recorded / sum(metres), _MAX_STRETCH)
        metres = [m * factor for m in metres]

    floor = _FASTEST_PLAUSIBLE_ON_FOOT if activity_type in _ON_FOOT else _FASTEST_PLAUSIBLE_OTHER

    # Cut the run into unbroken pieces of usable splits.
    # Each piece: the metres into the run and the instant at which it
    # starts, then distance and time at each of its split boundaries.
    pieces: list[tuple[float, datetime | None, list[float], list[float]]] = []
    covered = 0.0
    piece: tuple[float, datetime | None, list[float], list[float]] | None = None
    # A split is judged on its moving time as well as on the clock: a GPS
    # jump with a pause in the same kilometre is slow enough on the clock to
    # pass, and its `duration` gives it away.
    moving = [_number(e.get("duration")) for e in entries]
    for m, s, moved, begun_at in zip(metres, seconds, moving, begins):
        usable = (
            m is not None
            and s is not None
            and s / m * 1000.0 >= floor
            and (moved is None or moved <= 0 or moved / m * 1000.0 >= floor)
        )
        if usable:
            if piece is None:
                piece = (covered, begun_at, [0.0], [0.0])
                pieces.append(piece)
            piece[2].append(piece[2][-1] + m)
            piece[3].append(piece[3][-1] + s)
        else:
            piece = None
        covered += m or 0.0

    found: dict[str, Effort] = {}
    for key, length in DISTANCES:
        best: Effort | None = None
        for offset_m, piece_start, distance, time in pieces:
            hit = _fastest(distance, time, length)
            if hit is None or (best is not None and hit[0] >= best.time):
                continue
            taken, start, begun = hit
            best = Effort(
                time=taken,
                start_distance=offset_m + start,
                started_at=piece_start + timedelta(seconds=begun) if piece_start is not None else None,
            )
        if best is not None:
            found[key] = best
    return found
