"""Workouts out of a .gpx file: a line of points with a time on each.

Each track is a workout. A track in several segments was paused between them.
Heart rate, cadence and power are not part of GPX; Garmin's extension for the
first two is what nearly everyone writes, and is read by the names of its
elements whatever their namespace.

The file is read as it streams past, without building the document, and one
that declares a document type is refused before anything in it is: GPX has no
use for one, and it is where a small file can say it is a gigabyte.
"""

import re
from datetime import datetime, timezone
from xml.etree import ElementTree

from app.recording import Point, Recording, Series, Span, UnreadableFile, metres_between, number

# What the type of a track is called, without case, spaces and signs. Strava
# wrote numbers for a time.
_TYPES = {
    "running": "running", "run": "running", "9": "running", "trailrunning": "running", "trailrun": "running",
    "streetrunning": "running", "trackrunning": "running", "treadmillrunning": "running", "virtualrun": "running",
    "cycling": "cycling", "biking": "cycling", "ride": "cycling", "1": "cycling", "roadbiking": "cycling",
    "roadcycling": "cycling", "mountainbiking": "cycling", "gravelcycling": "cycling", "indoorcycling": "cycling",
    "virtualride": "cycling", "ebikeride": "cycling",
    "walking": "walking", "walk": "walking", "10": "walking", "hiking": "hiking", "hike": "hiking", "4": "hiking",
    "swimming": "swimming", "swim": "swimming", "openwaterswimming": "swimming", "lapswimming": "swimming",
    "rowing": "rowing", "snowboarding": "snowboarding", "snowboard": "snowboarding",
    "alpineski": "downhillSkiing", "downhillskiing": "downhillSkiing", "resortskiing": "downhillSkiing",
    "nordicski": "crossCountrySkiing", "crosscountryskiing": "crossCountrySkiing",
    "elliptical": "elliptical", "strengthtraining": "traditionalStrength", "traditionalstrength": "traditionalStrength",
    "iceskate": "skating", "inlineskate": "skating", "skating": "skating", "surfing": "surfing", "golf": "golf",
}  # fmt: skip
_SERIES = {"hr": "heartRate", "cad": "cadence", "power": "power", "powerinwatts": "power"}
_LIMITS = {"heartRate": (20, 254), "cadence": (0, 300), "power": (0, 5000)}


def _moment(text: str) -> datetime | None:
    try:
        at = datetime.fromisoformat(text)
        # GPX times are UTC, also when the file forgets to say so.
        return at.replace(tzinfo=timezone.utc) if at.tzinfo is None else at.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


class _Track:
    def __init__(self) -> None:
        self.type: str | None = None
        self.segments: list[list[tuple[Point, dict[str, float]]]] = []
        self.points_without_a_time = 0


class _Reader:
    """What the parser calls as it goes through the file."""

    def __init__(self) -> None:
        self.tracks: list[_Track] = []
        self.creator: str | None = None
        self._path: list[str] = []
        self._text: list[str] = []
        self._point: dict[str, str] | None = None

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        raise UnreadableFile("This is not a GPX file that can be read.")

    def start(self, tag: str, attributes: dict[str, str]) -> None:
        name = tag.rsplit("}", 1)[-1].lower()
        self._path.append(name)
        self._text = []
        if name == "gpx":
            self.creator = attributes.get("creator")
        elif name == "trk":
            self.tracks.append(_Track())
        elif name == "trkseg" and self.tracks:
            self.tracks[-1].segments.append([])
        elif name == "trkpt":
            self._point = {"lat": attributes.get("lat", ""), "lon": attributes.get("lon", "")}

    def data(self, text: str) -> None:
        self._text.append(text)

    def end(self, tag: str) -> None:
        name = self._path.pop()
        text = "".join(self._text).strip()
        self._text = []
        if name == "trkpt":
            self._add_point()
        elif self._point is not None:
            if text:
                self._point.setdefault(name, text)
        elif name == "type" and self._path[-1:] == ["trk"]:
            self.tracks[-1].type = text

    def close(self) -> None:
        pass

    def _add_point(self) -> None:
        said, self._point = self._point, None
        if said is None or not self.tracks or not self.tracks[-1].segments:
            return
        at = _moment(said.get("time", ""))
        if at is None:
            self.tracks[-1].points_without_a_time += 1
            return
        lat, lon = number(said["lat"], -90, 90), number(said["lon"], -180, 180)
        if lat is None or lon is None or (lat == 0 and lon == 0):
            lat = lon = None
        point = Point(at, lat, lon, number(said.get("ele"), -500, 20_000), number(said.get("speed"), 0, 200))
        figures = {}
        for name, key in _SERIES.items():
            value = number(said.get(name), *_LIMITS[key])
            if value is not None:
                figures[key] = value
        self.tracks[-1].segments[-1].append((point, figures))


def _recording(track: _Track, creator: str | None) -> Recording | None:
    segments = [sorted(s, key=lambda p: p[0].at) for s in track.segments if s]
    segments.sort(key=lambda s: s[0][0].at)
    points: list[Point] = []
    series: dict[str, Series] = {key: [] for key in _LIMITS}
    pauses: list[Span] = []
    covered = 0.0
    for segment in segments:
        before: Point | None = None
        for point, figures in segment:
            if points and point.at <= points[-1].at:
                continue  # the same moment twice
            if before is None and points:
                pauses.append((points[-1].at, point.at))
            if point.latitude is not None:
                if before is not None and before.latitude is not None:
                    covered += metres_between(before, point)
                before = point
                point.distance = covered
            elif before is None:
                before = point
            points.append(point)
            for key, value in figures.items():
                series[key].append((point.at, value))
    if len(points) < 2:
        return None
    said = re.sub(r"[^a-z0-9]", "", (track.type or "").lower())
    return Recording(
        kind="gpx",
        activity=_TYPES.get(said),
        start=points[0].at,
        end=points[-1].at,
        points=points,
        series=series,
        pauses=pauses,
        distance=covered or None,
        recorded_by=(creator or "").strip()[:100] or None,
    )


def read_gpx(content: bytes) -> list[Recording]:
    reader = _Reader()
    try:
        parser = ElementTree.XMLParser(target=reader)
        parser.feed(content)
        parser.close()
    except (ElementTree.ParseError, ValueError, LookupError) as error:
        raise UnreadableFile("The GPX file is damaged or breaks off halfway.") from error
    out = [r for track in reader.tracks if (r := _recording(track, reader.creator)) is not None]
    if not out:
        if any(track.points_without_a_time for track in reader.tracks):
            raise UnreadableFile("This GPX file is a route without times, so there is no workout in it.")
        raise UnreadableFile("There is no recorded workout in this GPX file.")
    return out
