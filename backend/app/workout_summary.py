"""Compact views of the HealthKit-derived Workout.data blob.

A GPS run stores ~600 kB of raw route/cadence/heart-rate samples, and a run
that carries the watch's running series (speed, power, stride length,
vertical oscillation, ground contact time) up to five arrays more. Consumers
that reason about a workout rather than chart it (the MCP feeding an LLM)
request `include_samples=false` on the detail endpoint and get the output of
`strip_samples` instead: the arrays replaced by a small `samplesSummary`,
redundant event copies pruned, and float noise rounded away.
The dashboard keeps the default full payload for its route map and charts.
"""

import re

from app.elevation import altitude_points, climbs, watch_climb, with_split_climbs


def _numbers(values: list) -> list[float]:
    return [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]


def round_floats(value, ndigits: int = 2):
    """Recursively round floats in a JSON-shaped structure. HealthKit floats
    serialize at full double precision (distance: 1000.2151937251687); at
    metres/seconds/bpm scale, two decimals loses nothing."""
    if isinstance(value, float):
        return round(value, ndigits)
    if isinstance(value, list):
        return _uniform_number_types([round_floats(v, ndigits) for v in value])
    if isinstance(value, dict):
        return {k: round_floats(v, ndigits) for k, v in value.items()}
    return value


def _uniform_number_types(items: list) -> list:
    """Promote ints to floats under keys that hold a float in any sibling dict.
    Swift's JSONEncoder drops the fraction on whole-number doubles, so an
    exactly-60-second step arrives as 60 amid 60.0 siblings — one field, two
    JSON types once the floats are rounded."""
    float_keys = {
        k
        for item in items
        if isinstance(item, dict)
        for k, v in item.items()
        if isinstance(v, float)
    }
    if not float_keys:
        return items
    return [
        {k: float(v) if k in float_keys and type(v) is int else v for k, v in item.items()}
        if isinstance(item, dict)
        else item
        for item in items
    ]


def downsample_timed(samples: list, target: int) -> list:
    """Reduce a timed sample array ({timestamp, value}) to ~target entries by
    averaging `value` over evenly-sized buckets; each bucket keeps its middle
    sample's other fields (timestamp). Non-dict entries pass through by
    decimation. A three-hour run's HR series stays chart-shaped at any cap."""
    if target <= 0 or len(samples) <= target:
        return samples
    n = len(samples)
    out = []
    for i in range(target):
        bucket = samples[i * n // target : (i + 1) * n // target]
        mid = bucket[len(bucket) // 2]
        if isinstance(mid, dict):
            values = _numbers([s.get("value") for s in bucket if isinstance(s, dict)])
            entry = dict(mid)
            if values:
                entry["value"] = round(sum(values) / len(values), 1)
            out.append(entry)
        else:
            out.append(mid)
    return out


def _stats(samples: list, ndigits: int = 1) -> dict:
    out: dict = {"count": len(samples)}
    values = _numbers([s.get("value") for s in samples if isinstance(s, dict)])
    if values:
        out["avg"] = round(sum(values) / len(values), ndigits)
        out["min"] = round(min(values), ndigits)
        out["max"] = round(max(values), ndigits)
    return out


def _fine_stats(samples: list) -> dict:
    """For series whose whole range is a few units wide: speed in m/s and
    stride length in metres, where one decimal would round the differences
    that matter away."""
    return _stats(samples, ndigits=2)


def _route_summary(points: list) -> dict:
    out: dict = {"count": len(points)}
    located = altitude_points(points)
    if located:
        moves = [delta for _, delta in climbs(located)]
        altitudes = [p["altitude"] for p in located]
        out["elevationGainM"] = round(sum((m for m in moves if m > 0), 0.0), 1)
        out["elevationLossM"] = round(-sum((m for m in moves if m < 0), 0.0), 1)
        out["altitudeMinM"] = round(min(altitudes), 1)
        out["altitudeMaxM"] = round(max(altitudes), 1)
    return out


# Every sample array the phone puts in a workout's data: its key, the name
# its summary goes under, and how it is summarised. A new series in the
# phone's upload (`DetailedWorkout` in the app) gets a line here, for its unit
# and a fitting number of decimals; until it has one, `_is_series` below keeps
# it from reaching the coach whole.
_SAMPLE_ARRAYS = (
    ("route", "route", _route_summary),
    ("cadence", "cadence", _stats),  # steps/min
    ("heartRate", "heartRate", _stats),  # bpm
    ("heartRateSamples", "heartRate", _stats),  # legacy key, same content
    ("power", "power", _stats),  # watts
    ("speed", "speed", _fine_stats),  # m/s
    ("strideLength", "strideLength", _fine_stats),  # metres
    ("verticalOscillation", "verticalOscillation", _stats),  # centimetres
    ("groundContactTime", "groundContactTime", _stats),  # milliseconds
)
_SAMPLE_KEYS = frozenset(key for key, _, _ in _SAMPLE_ARRAYS)


def _is_series(value) -> bool:
    """A sample array the table above does not name yet: a list of
    `{timestamp, value}` points, the shape the phone gives every series.
    Splits, activities and events carry start and end dates instead."""
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(p, dict) and "timestamp" in p and "value" in p for p in value)
    )


_HUMIDITY = "HKWeatherHumidity"
_PERCENT = re.compile(r"(\d+(?:\.\d+)?) %")


def _readable_humidity(metadata: dict) -> dict:
    """The workout's metadata with its humidity as a percentage.

    The phone sends HealthKit's metadata as text, the way HealthKit writes it.
    HealthKit counts a percentage as a share (56% is 0.56, written "56 %"), but
    the watch reportedly stores 56% as 56, which is written "5600 %". Another
    app may store the share, so the size tells the two apart: over 100 is the
    watch's form. Anything else, a text not recognised included, stays as it
    is. Only this compact view is corrected: the full answer is what was
    stored, and the phone app corrects that for its own display."""
    raw = metadata.get(_HUMIDITY)
    found = _PERCENT.fullmatch(raw) if isinstance(raw, str) else None
    if found is None or not 100 < float(found[1]) <= 10000:
        return metadata
    return {**metadata, _HUMIDITY: f"{round(float(found[1]) / 100, 2):g} %"}


def strip_samples(data: dict) -> dict:
    """Return a copy of a workout data blob compacted for reasoning (LLM)
    consumers: the sample arrays removed with a `samplesSummary` key in their
    place (camelCase, matching the HealthKit-derived keys it sits alongside),
    redundant events pruned, the watch's humidity made a percentage, and
    floats rounded to 2 decimals. The climb in each split is worked out again
    from the route, and the watch's own climb is added as
    `watchElevationGainM` where there is one (app/elevation.py).

    The arrays are the ones in `_SAMPLE_ARRAYS`, and any other top-level list
    of `{timestamp, value}` points: a series a newer phone app sends before
    this server knows its name is summarised too, under its own key.

    Event pruning: HealthKit `segment` events carry no metadata, overlap each
    other, and duplicate the interval structure already properly encoded in
    `activities` (WOIntervalStepKeyPath) and `splits` — dropped. Pause/resume
    events are real information — kept. Each activity also carries an `events`
    array of copies of the top-level events matched by start date (often
    mis-scoped past the activity's end) — dropped wholesale."""
    out = dict(data)
    if "splits" in out:
        out["splits"] = with_split_climbs(out["splits"], out.get("route"))
    summary: dict = {}
    for key, name, summarize in _SAMPLE_ARRAYS:
        value = out.get(key)
        if isinstance(value, list):
            del out[key]
            if name not in summary:
                summary[name] = summarize(value)
    for key in [k for k, v in out.items() if k not in _SAMPLE_KEYS and _is_series(v)]:
        summary[key] = _fine_stats(out.pop(key))
    if summary:
        out["samplesSummary"] = summary

    metadata = out.get("metadata")
    if isinstance(metadata, dict):
        out["metadata"] = _readable_humidity(metadata)
    climbed = watch_climb(metadata)
    if climbed is not None:
        out["watchElevationGainM"] = round(climbed, 1)

    activities = out.get("activities")
    if isinstance(activities, list):
        out["activities"] = [
            {k: v for k, v in a.items() if k != "events"} if isinstance(a, dict) else a
            for a in activities
        ]

    events = out.get("events")
    if isinstance(events, list):
        out["events"] = [
            {k: v for k, v in e.items() if not (k == "metadata" and not v)}
            if isinstance(e, dict)
            else e
            for e in events
            if not (isinstance(e, dict) and e.get("type") == "segment")
        ]

    return round_floats(out)
