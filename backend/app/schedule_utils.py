"""Pure helpers for expanding a recurring weekly schedule into dated sessions.

The schedule lives on ``plan.metadata["schedule"]`` (see schemas.PlanSchedule)
and is stored with camelCase keys, matching how the API speaks to the app.
"""

from datetime import date, datetime, timedelta

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEKDAY_INDEX = {d: i for i, d in enumerate(WEEKDAYS)}


def _as_date(value) -> date | None:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


# A cycle is a year at most (PlanSchedule); a longer count is cut to that.
MAX_WEEKS = 52
# Years a date can be reckoned with. Outside them sits a slip ("0026-12-01")
# or a stand-in for "never" ("9999-12-31"), and the day before or after some
# of those does not exist.
_YEARS = range(1900, 2200)


def _text(value) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _session_day(value) -> date | None:
    day = _as_date(value)
    return day if day is not None and day.year in _YEARS else None


def readable_schedule(schedule) -> dict:
    """A stored schedule with everything that can't be read left out; {} for
    one that can't be read at all.

    The schedule routes check what they store, but plan metadata is free-form
    JSON that the coach also writes as a whole, and "Mon/Wed/Fri" under
    `schedule` is a natural thing to write. Every plan list, the calendar
    and the coach's plan check read this key of every plan, so a shape that
    raised here took all of them down over one plan.
    """
    if not isinstance(schedule, dict):
        return {}
    out = dict(schedule)

    start = _session_day(schedule.get("startDate"))
    try:
        weeks = min(int(schedule.get("weeks") or 0), MAX_WEEKS)
    except (TypeError, ValueError, OverflowError):
        weeks = 0

    days = {}
    raw_days = schedule.get("days")
    for weekday, ref in (raw_days if isinstance(raw_days, dict) else {}).items():
        if weekday not in WEEKDAY_INDEX:
            continue
        if isinstance(ref, str):
            ref = {"title": ref}
        elif not isinstance(ref, dict):
            ref = {}
        slot = {"title": _text(ref.get("title")) or weekday.capitalize()}
        if _text(ref.get("routineId")):
            slot["routineId"] = ref["routineId"]
        days[weekday] = slot

    raw_sessions = schedule.get("sessions")
    sessions = []
    for extra in raw_sessions if isinstance(raw_sessions, list) else []:
        day = _session_day(extra.get("date")) if isinstance(extra, dict) else None
        if day is None:
            continue
        entry = {"date": day.isoformat(), "title": _text(extra.get("title")) or "Strength"}
        if _text(extra.get("routineId")):
            entry["routineId"] = extra["routineId"]
        sessions.append(entry)

    raw_skips = schedule.get("skipDates")
    skips = [_session_day(v) for v in (raw_skips if isinstance(raw_skips, list) else [])]

    for key, value in (
        ("startDate", start.isoformat() if start else None),
        ("weeks", weeks if weeks >= 1 else None),
        ("days", days),
        ("sessions", sessions),
        ("skipDates", [d.isoformat() for d in skips if d is not None]),
        ("time", _text(schedule.get("time"))),
        ("timezone", _text(schedule.get("timezone"))),
    ):
        if value:
            out[key] = value
        else:
            out.pop(key, None)
    return out


def resolve_sessions(schedule: dict | None) -> list[dict]:
    """Expand a stored schedule into concrete dated sessions.

    A schedule has two parts, either of which may be absent:

    - a weekly pattern (``startDate``, ``weeks``, ``days``). Weeks are anchored
      to the Monday of the week containing ``startDate``; occurrences before
      ``startDate`` (in week 0) are dropped, and so is any occurrence on a date
      listed in ``skipDates`` (one week's session taken out or moved).
    - individual ``sessions``, each on its own date, for an athlete who fits
      strength around the rest of the week instead of keeping fixed days.

    Returns a list of ``{date, weekday, title, routineId, recurring}`` dicts
    sorted by date; ``recurring`` tells a pattern occurrence from an
    individual session.
    """
    schedule = readable_schedule(schedule)
    sessions: list[dict] = []

    start = _as_date(schedule.get("startDate"))
    weeks = schedule.get("weeks") or 0
    days = schedule.get("days") or {}
    skipped = {_as_date(v) for v in schedule.get("skipDates") or []}

    if start is not None and weeks and days:
        anchor_monday = start - timedelta(days=start.weekday())
        for week in range(weeks):
            week_monday = anchor_monday + timedelta(days=7 * week)
            for weekday, ref in days.items():
                day = week_monday + timedelta(days=WEEKDAY_INDEX[weekday])
                if day < start or day in skipped:
                    continue
                sessions.append({
                    "date": day,
                    "weekday": weekday,
                    "title": ref["title"],
                    "routineId": ref.get("routineId"),
                    "recurring": True,
                })

    for extra in schedule.get("sessions") or []:
        day = date.fromisoformat(extra["date"])
        sessions.append({
            "date": day,
            "weekday": WEEKDAYS[day.weekday()],
            "title": extra["title"],
            "routineId": extra.get("routineId"),
            "recurring": False,
        })

    sessions.sort(key=lambda s: s["date"])
    return sessions


def normalize_schedule(schedule: dict) -> dict | None:
    """Tidy a schedule for storage; None when nothing is left to schedule.

    ``startDate``, ``weeks`` and ``days`` are always written, even for a
    schedule made only of individual sessions: iOS builds up to 1.0 (15)
    decode all three as required and drop the whole plan without them. With no
    weekly pattern they are derived from the sessions, so "start" and "length"
    still describe the cycle.
    """
    out = dict(schedule)
    days = out.get("days") or {}

    dated: dict[tuple[str, str], dict] = {}
    for extra in out.get("sessions") or []:
        day = _as_date(extra.get("date")) if isinstance(extra, dict) else None
        if day is None:
            continue
        entry = {"date": day.isoformat(), "title": extra.get("title") or "Strength"}
        if extra.get("routineId"):
            entry["routineId"] = extra["routineId"]
        # One session per day and title; a repeat replaces the earlier one.
        dated[(entry["date"], entry["title"])] = entry
    sessions = sorted(dated.values(), key=lambda e: (e["date"], e["title"]))

    if not days and not sessions:
        return None

    out["days"] = days
    if days:
        skips = sorted({d.isoformat() for d in (_as_date(v) for v in out.get("skipDates") or []) if d is not None})
    else:
        # Nothing recurs, so there is nothing to skip, and the cycle is as
        # long as its sessions.
        skips = []
        first = date.fromisoformat(sessions[0]["date"])
        last = date.fromisoformat(sessions[-1]["date"])
        monday = first - timedelta(days=first.weekday())
        out["startDate"] = first.isoformat()
        out["weeks"] = min(max((last - monday).days // 7 + 1, 1), 52)

    for key, value in (("sessions", sessions), ("skipDates", skips)):
        if value:
            out[key] = value
        else:
            out.pop(key, None)
    return out


def cycle_end_date(schedule: dict | None) -> date | None:
    """The date of the last session in the cycle, or None."""
    sessions = resolve_sessions(schedule)
    return sessions[-1]["date"] if sessions else None


def to_local_date(value) -> date | None:
    """Coerce a datetime/date/ISO-string to a calendar date."""
    if isinstance(value, datetime):
        return value.date()
    return _as_date(value)
