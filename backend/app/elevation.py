"""How much a workout climbed.

There are two sources, and neither is right for every run:

- **The route's altitudes.** They waver by a metre or so while standing still,
  so adding up every change invents climbing: tens of metres on a flat run.
  `climbs` only counts a move once it reaches `HYSTERESIS_M`. The price is
  that undulations smaller than that are missing, so on rolling ground the
  figure can be well under what was climbed.
- **The watch's own figure** for the whole workout, which Health stores as
  `HKElevationAscended`. Not every workout has one. `watch_climb` reads it.
  It is given beside the route's and never mixed with it.

The phone sends a gain and a loss with every split, and those are the sum of
every change. `with_split_climbs` works them out again from the route when a
workout is read. What is stored stays as it was sent, so runs from before this
are right too, and a better rule later needs no repair of old rows.

The moves are found over the whole route and then given to the split they
were completed in. Starting afresh in each split would lose up to 2 m of a
slow climb at every border, and the splits would not add up to the route.
"""

import math
from bisect import bisect_left
from collections.abc import Iterator
from datetime import datetime, timezone

# About the vertical accuracy of GPS: smaller moves in altitude are jitter.
HYSTERESIS_M = 2.0

_METRES = {"mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0, "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344}


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def altitude_points(route) -> list[dict]:
    """The points of a route that carry an altitude."""
    if not isinstance(route, list):
        return []
    return [p for p in route if isinstance(p, dict) and _number(p.get("altitude"))]


def climbs(points: list[dict]) -> Iterator[tuple[dict, float]]:
    """Each move up (positive) or down (negative) of at least
    `HYSTERESIS_M`, with the point it was completed at."""
    if not points:
        return
    reference = points[0]["altitude"]
    for point in points[1:]:
        delta = point["altitude"] - reference
        if abs(delta) >= HYSTERESIS_M:
            reference = point["altitude"]
            yield point, delta


def _instant(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def with_split_climbs(splits, route):
    """The splits with `elevationGain` and `elevationLoss` worked out from the
    route. A split the route says nothing about loses the two: no figure is
    better than one known to be too high. Without any altitudes the splits
    are returned as they are."""
    points = altitude_points(route)
    if not points or not isinstance(splits, list):
        return splits

    spans = []
    for i, split in enumerate(splits):
        if isinstance(split, dict):
            start, end = _instant(split.get("startDate")), _instant(split.get("endDate"))
            if start is not None and end is not None:
                spans.append((start, end, i))
    spans.sort()
    starts = [start for start, _, _ in spans]

    def split_at(point: dict) -> int | None:
        """The split a point falls in; the earlier one on a border."""
        when = _instant(point.get("timestamp"))
        if when is None:
            return None
        after = bisect_left(starts, when)  # the first split that starts at `when` or later
        for start, end, i in spans[max(after - 1, 0) : after + 1]:
            if start <= when <= end:
                return i
        return None

    covered = {split_at(p) for p in points}
    gain = [0.0] * len(splits)
    loss = [0.0] * len(splits)
    for point, delta in climbs(points):
        i = split_at(point)
        if i is not None and delta > 0:
            gain[i] += delta
        elif i is not None:
            loss[i] -= delta

    out = []
    for i, split in enumerate(splits):
        if isinstance(split, dict):
            split = {k: v for k, v in split.items() if k not in ("elevationGain", "elevationLoss")}
            if i in covered:
                split["elevationGain"] = round(gain[i], 1)
                split["elevationLoss"] = round(loss[i], 1)
        out.append(split)
    return out


def watch_climb(metadata) -> float | None:
    """The metres the watch says were climbed, from the text the phone sends
    ("12460 cm", "124.6 m"). None when there is none or it cannot be read.

    The dashboard reads the same text in frontend/src/lib/elevation.ts."""
    raw = metadata.get("HKElevationAscended") if isinstance(metadata, dict) else None
    parts = raw.split(" ") if isinstance(raw, str) else []
    if len(parts) != 2 or parts[1] not in _METRES:
        return None
    try:
        metres = float(parts[0]) * _METRES[parts[1]]
    except ValueError:
        return None
    return metres if math.isfinite(metres) and metres >= 0 else None
