"""From the bytes of an uploaded file to the workouts in it.

What a file is, is read from its first bytes and not from its name. Garmin
Connect hands out a zip with the .fit file in it, and Strava's export of a
whole account holds files packed one by one (`.fit.gz`), so both are opened.
Everything unpacked is counted against `MAX_UNPACKED`, because a small file
can unpack to any size.
"""

import hashlib
import io
import zipfile
import zlib

from app.fit_file import read_fit
from app.gpx_file import read_gpx
from app.recording import Recording, UnreadableFile, checked

MAX_UNPACKED = 32 * 1024 * 1024
MAX_IN_ZIP = 20

_TOO_BIG = "The file is too big once it is unpacked."


def _gunzipped(content: bytes) -> bytes:
    unpacker = zlib.decompressobj(wbits=31)
    try:
        out = unpacker.decompress(content, MAX_UNPACKED + 1)
    except zlib.error as error:
        raise UnreadableFile("The file is damaged: it cannot be unpacked.") from error
    if len(out) > MAX_UNPACKED:
        raise UnreadableFile(_TOO_BIG)
    if not unpacker.eof:
        raise UnreadableFile("The file is damaged: it breaks off halfway.")
    return out


def _from_zip(content: bytes) -> list[bytes]:
    out: list[bytes] = []
    left = MAX_UNPACKED
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = [
                i
                for i in archive.infolist()
                if i.filename.lower().endswith((".fit", ".gpx", ".fit.gz", ".gpx.gz"))
                and not i.filename.startswith("__MACOSX/")
            ]
            if len(names) > MAX_IN_ZIP:
                raise UnreadableFile("There are too many workouts in this zip. Unpack it and choose the files in it.")
            for info in names:
                with archive.open(info) as packed:
                    unpacked = packed.read(left + 1)
                left -= len(unpacked)
                if left < 0:
                    raise UnreadableFile(_TOO_BIG)
                out.append(unpacked)
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, NotImplementedError, OSError, ValueError) as error:
        raise UnreadableFile("The zip file is damaged or locked.") from error
    if not out:
        raise UnreadableFile("There is no FIT or GPX file in this zip.")
    return out


def _read_one(content: bytes) -> list[Recording]:
    if content[:2] == b"\x1f\x8b":
        content = _gunzipped(content)
    head = content[:4096]
    if content[8:12] == b".FIT":
        found = read_fit(content)
    elif b"TrainingCenterDatabase" in head:
        raise UnreadableFile("TCX files cannot be imported. Export the workout as FIT or GPX.")
    elif b"<gpx" in head:
        found = read_gpx(content)
    else:
        raise UnreadableFile("This is not a FIT or GPX file.")
    digest = hashlib.sha256(content).hexdigest()
    for i, recording in enumerate(found):
        checked(recording).key = f"{digest}/{i}"
    return found


def read_file(content: bytes) -> list[Recording]:
    """The workouts in a file. Raises `UnreadableFile`."""
    contents = _from_zip(content) if content[:4] == b"PK\x03\x04" else [content]
    return [recording for one in contents for recording in _read_one(one)]
