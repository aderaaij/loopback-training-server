"""Writes small .fit files for the tests: enough of the format for an activity.

https://developer.garmin.com/fit/protocol/ has the layout. Field numbers and
scales are the profile's.
"""

import struct
from datetime import datetime, timezone

_EPOCH = datetime(1989, 12, 31, tzinfo=timezone.utc)
# name: (message number, {field: (number, base type, struct code, scale, offset)})
_MESSAGES = {
    "file_id": (0, {"type": (0, 0x00, "B", 1, 0), "manufacturer": (1, 0x84, "H", 1, 0)}),
    "session": (
        18,
        {
            "timestamp": (253, 0x86, "I", 1, 0),
            "start_time": (2, 0x86, "I", 1, 0),
            "sport": (5, 0x00, "B", 1, 0),
            "sub_sport": (6, 0x00, "B", 1, 0),
            "total_elapsed_time": (7, 0x86, "I", 1000, 0),
            "total_timer_time": (8, 0x86, "I", 1000, 0),
            "total_distance": (9, 0x86, "I", 100, 0),
            "total_calories": (11, 0x84, "H", 1, 0),
            "total_ascent": (22, 0x84, "H", 1, 0),
            "workout_rpe": (193, 0x02, "B", 1, 0),
        },
    ),
    "record": (
        20,
        {
            "timestamp": (253, 0x86, "I", 1, 0),
            "position_lat": (0, 0x85, "i", 2**31 / 180, 0),
            "position_long": (1, 0x85, "i", 2**31 / 180, 0),
            "altitude": (2, 0x84, "H", 5, 500),
            "heart_rate": (3, 0x02, "B", 1, 0),
            "cadence": (4, 0x02, "B", 1, 0),
            "distance": (5, 0x86, "I", 100, 0),
            "speed": (6, 0x84, "H", 1000, 0),
        },
    ),
    "event": (21, {"timestamp": (253, 0x86, "I", 1, 0), "event": (0, 0x00, "B", 1, 0), "event_type": (1, 0x00, "B", 1, 0)}),
}


def _crc(data: bytes) -> int:
    table = [0x0, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401, 0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400]
    crc = 0
    for byte in data:
        for nibble in (byte & 0xF, byte >> 4):
            crc = (crc >> 4) ^ table[crc & 0xF] ^ table[nibble]
    return crc


def fit(*messages: tuple[str, dict]) -> bytes:
    """A file with these messages. Moments are given as datetimes, the rest in
    the unit the profile names (metres, seconds, degrees)."""
    body = b""
    for name, values in messages:
        number, fields = _MESSAGES[name]
        body += struct.pack("<BBBHB", 0x40, 0, 0, number, len(values))
        data = b"\x00"
        for key, value in values.items():
            field, base, code, scale, offset = fields[key]
            body += struct.pack("<BBB", field, struct.calcsize(code), base)
            if isinstance(value, datetime):
                value = (value - _EPOCH).total_seconds()
            data += struct.pack("<" + code, round((value + offset) * scale))
        body += data
    header = struct.pack("<BBHI4s", 14, 0x20, 2100, len(body), b".FIT")
    content = header + struct.pack("<H", _crc(header)) + body
    return content + struct.pack("<H", _crc(content))
