"""Serato DJ Pro 4+ play history, from its own library database, read-only.

Since Serato DJ Pro 4, the history is no longer written to
``~/Music/_Serato_/History/Sessions/*.session`` (the maintainer's folder stopped
on 2025-12-07) but to ``~/Library/Application Support/Serato/Library/master.sqlite``,
next to its write-ahead log ``master.sqlite-wal``. The tables read here were
checked on the maintainer's real file (Serato DJ Pro 5.2, 2026-12-04: 532
sessions, 18,960 rows from 2023-11-14 on, older sessions included):

- ``history_session``: ``id``, ``start_time``/``end_time`` (Unix seconds), ``name``
  (the day, e.g. ``04/12/2026``);
- ``history_entry``: ``session_id``, ``location_id``, ``portable_id`` (the file
  path without its leading ``/``, e.g. ``Users/…/Close Your Eyes.mp3``),
  ``name`` (title), ``artist``, ``start_time``/``end_time`` (Unix seconds),
  ``played`` (0/1), ``deck`` (text, ``"1"``-``"4"``), ``length_sec``;
- ``location``: ``id``, ``path`` (empty for the start-up disk).

The database and its log are copied to a temporary folder and only the copy
is opened: Serato's own file is never opened, locked or written.
"""

from __future__ import annotations

import logging
import os
import shutil
import sqlite3
import tempfile
from datetime import UTC, datetime
from pathlib import Path

_LOGGER = logging.getLogger(__name__)

DB_NAME = "master.sqlite"
_COMPANIONS = ("-wal",)  # the log holds the newest rows until Serato checkpoints it

_QUERY = """
SELECT e.session_id, s.name, s.start_time, l.path, e.portable_id, e.file_name, e.name, e.artist,
       e.start_time, e.played, e.deck, e.length_sec
FROM history_entry e
LEFT JOIN history_session s ON s.id = e.session_id
LEFT JOIN location l ON l.id = e.location_id
WHERE e.start_time >= ?
ORDER BY e.start_time, e.id
"""


class SeratoLibraryError(Exception):
    """The file is not a readable Serato library database."""


def default_library_dir(home: str | os.PathLike[str]) -> Path:
    return Path(home) / "Library" / "Application Support" / "Serato" / "Library"


def is_library(folder: str | os.PathLike[str]) -> bool:
    return (Path(folder) / DB_NAME).is_file()


def change_key(folder: str | os.PathLike[str]) -> tuple[int, ...]:
    """Changes whenever Serato writes the database or its log."""
    base = Path(folder) / DB_NAME
    key = []
    for path in (base, *(base.with_name(base.name + suffix) for suffix in _COMPANIONS)):
        try:
            stat = path.stat()
            key += [stat.st_mtime_ns, stat.st_size]
        except OSError:
            key += [0, 0]
    return tuple(key)


def _when(seconds: object) -> datetime | None:
    if not isinstance(seconds, int) or seconds <= 0:
        return None
    try:
        return datetime.fromtimestamp(seconds, tz=UTC).astimezone()
    except (OverflowError, OSError, ValueError):
        return None


def _path(location: str | None, portable_id: str | None, file_name: str | None) -> str:
    relative = (portable_id or file_name or "").lstrip("/")
    return os.path.join(location or "/", relative)


def read_rows(folder: str | os.PathLike[str], since: datetime | None = None) -> list[dict]:
    """The history rows played since `since` (all of them when None), oldest first."""
    source = Path(folder) / DB_NAME
    first = int(since.timestamp()) if since is not None else 0
    with tempfile.TemporaryDirectory(prefix="djmidi-serato-") as temp:
        copy = Path(temp) / DB_NAME
        try:
            shutil.copy2(source, copy)
            for suffix in _COMPANIONS:
                companion = source.with_name(source.name + suffix)
                if companion.is_file():
                    shutil.copy2(companion, copy.with_name(copy.name + suffix))
        except OSError as exc:
            raise SeratoLibraryError(str(exc)) from exc
        try:
            connection = sqlite3.connect(copy)
            try:
                rows = connection.execute(_QUERY, (first,)).fetchall()
            finally:
                connection.close()
        except sqlite3.Error as exc:
            raise SeratoLibraryError(f"{source}: {exc}") from exc
    result = []
    for session_id, session_name, session_start, location, portable_id, file_name, title, artist, start, played, deck, length in rows:
        when = _when(session_start)
        result.append(
            {
                "session": session_name or (f"Serato {when:%Y-%m-%d}" if when else f"Serato session {session_id}"),
                "path": _path(location, portable_id, file_name),
                "title": title or None,
                "artist": artist or None,
                "played_at": _when(start),
                "played": bool(played),
                "deck": int(deck) if str(deck or "").isdigit() else None,
                "duration": float(length) if isinstance(length, (int, float)) and length > 0 else None,
            }
        )
    return result


__all__ = ["DB_NAME", "SeratoLibraryError", "change_key", "default_library_dir", "is_library", "read_rows"]
