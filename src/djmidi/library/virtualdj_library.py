"""VirtualDJ's track database, read-only (issue #456, step 4).

VirtualDJ keeps one ``database.xml`` in its home folder: ``~/Library/Application
Support/VirtualDJ`` on recent macOS installs, ``Documents/VirtualDJ`` on older
ones (VDJPedia, "How to transfer to a new computer"). Each ``<Song FilePath=…>``
holds a ``<Tags … Bpm=… Key=…/>`` element with VirtualDJ's own analysis.

``Bpm`` is the length of one beat in seconds, not beats per minute: checked
on 2026-12-22 against the BPM tags of a dozen files of a real 10,907-track
database (60 / ``Bpm`` gave the files' tagged 138, 152, 175, 180 BPM). ``Key`` is a note
name such as ``Cm`` or ``F#m``.

The file is only ever read; nothing here writes VirtualDJ's files.
"""

from __future__ import annotations

import logging
import os
import xml.etree.ElementTree as ET
from pathlib import Path

_LOGGER = logging.getLogger(__name__)

DATABASE_NAME = "database.xml"


def _dj_home() -> Path:
    override = os.environ.get("DJMIDI_DJ_HOME")  # tests never read the real home
    return Path(override) if override else Path.home()


def default_database() -> Path | None:
    """VirtualDJ's database on this computer, or None when VirtualDJ never
    ran here."""
    home = _dj_home()
    candidates = [
        home / "Library" / "Application Support" / "VirtualDJ" / DATABASE_NAME,
        home / "AppData" / "Local" / "VirtualDJ" / DATABASE_NAME,
        home / "Documents" / "VirtualDJ" / DATABASE_NAME,
    ]
    return next((path for path in candidates if path.is_file()), None)


def bpm_from_beat_length(value: str | None) -> float | None:
    """VirtualDJ's ``Bpm`` attribute (seconds per beat) as beats per minute."""
    try:
        seconds = float(value or "")
    except ValueError:
        return None
    if seconds <= 0:
        return None
    return round(60.0 / seconds, 2)


def read_analysis(path: str | os.PathLike[str]) -> dict[str, tuple[float | None, str | None]]:
    """File path -> (BPM, key) as VirtualDJ analysed them; songs with
    neither are left out. An unreadable database gives an empty result."""
    found: dict[str, tuple[float | None, str | None]] = {}
    try:
        for _event, elem in ET.iterparse(path):
            if elem.tag != "Song":
                continue
            file_path = elem.get("FilePath")
            tags = elem.find("Tags")
            if file_path and tags is not None:
                bpm = bpm_from_beat_length(tags.get("Bpm"))
                key = (tags.get("Key") or "").strip() or None
                if bpm is not None or key is not None:
                    found[file_path] = (bpm, key)
            elem.clear()
    except (OSError, ET.ParseError):
        _LOGGER.warning("Could not read VirtualDJ's database %s", path, exc_info=True)
        return {}
    return found


__all__ = ["DATABASE_NAME", "bpm_from_beat_length", "default_database", "read_analysis"]
