"""The catalogue of the live sets the DJ recorded: one entry per recording in ``Logs/``, with what the
recording's manifest says (date, length, tracks, what was plugged in) and the DJ's own title, tags and note.

Qt-free. Reads the recordings' small ``.manifest.json`` only (never the big ``.jsonl``) and writes only
``Datasets/catalogue.json``, the DJ's notes; the recordings themselves are never touched.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from djmidi.search_text import normalize, tokenize
from djmidi.session_recorder import MANIFEST_SUFFIX, companion

CATALOGUE_FILE = "catalogue.json"
CATALOGUE_FORMAT = "djmidi-set-catalogue/1"
SHORT_SET_S = 600.0  # a recording under 10 minutes is a test, not a set
_NAME = re.compile(r"^live-(\d{8})-(\d{6})(?:~\d+)?$")
_PORT_SUFFIX = re.compile(r"(?:\s+(?:midi\s+)?(?:in|out)\s*\d+|\s*\(\d+\))$", re.IGNORECASE)
_VIRTUAL = ("IAC Driver",)  # the app's own buses between programs, not gear


@dataclass(frozen=True)
class SetNote:
    """What the DJ wrote about a set."""

    title: str = ""
    tags: tuple[str, ...] = ()
    note: str = ""
    # None: decided by the length (a short recording is a test); True / False: the DJ's own call.
    is_set: bool | None = None

    def is_empty(self) -> bool:
        return not (self.title or self.tags or self.note) and self.is_set is None


@dataclass(frozen=True)
class SetEntry:
    path: Path
    name: str
    started: datetime | None = None  # local time
    duration_s: float | None = None
    events: int | None = None
    tracks: int | None = None
    inputs: tuple[str, ...] = ()
    app_version: str = ""
    scene: str = ""
    size: int = 0
    output_recorded: bool = False
    in_dataset: bool = False
    note: SetNote = field(default_factory=SetNote)

    @property
    def devices(self) -> tuple[str, ...]:
        """The gear behind ``inputs``: one name per device (a MIDI interface's four ports are one), the
        virtual buses left out, in the order they appeared."""
        return devices_of(self.inputs)

    @property
    def title(self) -> str:
        return self.note.title or self.name

    @property
    def is_set(self) -> bool:
        """A real set, not a test recording: the DJ's call, else not shorter than ``SHORT_SET_S``."""
        if self.note.is_set is not None:
            return self.note.is_set
        return self.duration_s is None or self.duration_s >= SHORT_SET_S


def devices_of(ports: Iterable[str]) -> tuple[str, ...]:
    seen: dict[str, str] = {}
    for port in ports:
        if port.startswith(_VIRTUAL):
            continue
        name = _PORT_SUFFIX.sub("", port).strip() or port
        seen.setdefault(name.casefold(), name)
    return tuple(seen.values())


def stamp(name: str) -> datetime | None:
    """The start time written in a recording's name (``live-20261220-140637``), local time."""
    match = _NAME.match(name)
    if match is None:
        return None
    try:
        return datetime.strptime(match.group(1) + match.group(2), "%Y%m%d%H%M%S").astimezone()
    except ValueError:
        return None


def _manifest(path: Path) -> dict[str, object]:
    try:
        data = json.loads(companion(path, MANIFEST_SUFFIX).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _count(value: object) -> int | None:
    number = _number(value)
    return int(number) if number is not None else None


def entry_for(path: Path, notes: dict[str, SetNote] | None = None, datasets: Path | None = None) -> SetEntry:
    """The catalogue entry of the recording at ``path``."""
    name = path.name.removesuffix(".jsonl")
    manifest = _manifest(path)
    started, stopped = _number(manifest.get("started")), _number(manifest.get("stopped"))
    duration = stopped - started if started is not None and stopped is not None and stopped >= started else None
    inputs = manifest.get("inputs")
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    return SetEntry(
        path=path,
        name=name,
        started=stamp(name),
        duration_s=duration,
        events=_count(manifest.get("midi_events")),
        tracks=_count(manifest.get("tracks")),
        inputs=tuple(str(item) for item in inputs) if isinstance(inputs, list) else (),
        app_version=str(manifest.get("app_version") or ""),
        scene=str(manifest.get("sync_scene") or ""),
        size=size,
        output_recorded=manifest.get("software_output_monitor") is True,
        in_dataset=datasets is not None and (datasets / name / "dataset.json").is_file(),
        note=(notes or {}).get(name, SetNote()),
    )


def recordings(logs: Path) -> list[Path]:
    """The live set recordings of a folder (not their companion files), newest first."""
    try:
        found = [p for p in logs.glob("live-*.jsonl") if _NAME.match(p.name.removesuffix(".jsonl"))]
    except OSError:
        return []
    return sorted(found, key=lambda p: p.name, reverse=True)


def scan(logs: Path, datasets: Path | None = None) -> list[SetEntry]:
    """Every recording of ``logs`` as an entry, newest first, with the DJ's notes kept in ``datasets``."""
    notes = load_notes(datasets) if datasets is not None else {}
    return [entry_for(path, notes, datasets) for path in recordings(logs)]


# --- the DJ's notes ---------------------------------------------------------


def _clean_tags(tags: Iterable[object]) -> tuple[str, ...]:
    seen: dict[str, str] = {}
    for tag in tags:
        text = " ".join(str(tag).split())
        if text:
            seen.setdefault(normalize(text), text)
    return tuple(seen.values())


def parse_tags(text: str) -> tuple[str, ...]:
    """Tags typed as ``dub, tek; summer`` (commas or semicolons), trimmed, no duplicates."""
    return _clean_tags(re.split(r"[,;]", text))


def load_notes(datasets: Path) -> dict[str, SetNote]:
    """The DJ's notes by recording name; a missing or unreadable file means none."""
    try:
        data = json.loads((datasets / CATALOGUE_FILE).read_text(encoding="utf-8"))
        raw = data["sets"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    notes: dict[str, SetNote] = {}
    if not isinstance(raw, dict):
        return notes
    for name, item in raw.items():
        if not isinstance(item, dict):
            continue
        tags = item.get("tags")
        is_set = item.get("is_set")
        notes[str(name)] = SetNote(
            title=str(item.get("title") or ""),
            tags=_clean_tags(tags) if isinstance(tags, list) else (),
            note=str(item.get("note") or ""),
            is_set=is_set if isinstance(is_set, bool) else None,
        )
    return notes


def save_note(datasets: Path, name: str, note: SetNote) -> None:
    """Keeps ``note`` for the recording ``name`` (an empty note removes it); the file is replaced whole."""
    notes = load_notes(datasets)
    if note.is_empty():
        notes.pop(name, None)
    else:
        notes[name] = replace(note, title=note.title.strip(), tags=_clean_tags(note.tags), note=note.note.strip())
    payload = {
        "format": CATALOGUE_FORMAT,
        "sets": {
            key: {
                "title": value.title,
                "tags": list(value.tags),
                "note": value.note,
                **({"is_set": value.is_set} if value.is_set is not None else {}),
            }
            for key, value in sorted(notes.items())
        },
    }
    datasets.mkdir(parents=True, exist_ok=True)
    target = datasets / CATALOGUE_FILE
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, target)


# --- looking through the catalogue -------------------------------------------


def matches(entry: SetEntry, text: str) -> bool:
    """Whether every word of ``text`` is in the entry's name, title, tags, note, scene or inputs
    (accents and case ignored)."""
    words = tokenize(text)
    if not words:
        return True
    haystack = normalize(
        " ".join([entry.name, entry.note.title, *entry.note.tags, entry.note.note, entry.scene, *entry.inputs])
    )
    return all(word in haystack for word in words)


def filtered(entries: Iterable[SetEntry], text: str = "", only_sets: bool = True, tag: str = "") -> list[SetEntry]:
    wanted = normalize(tag)
    return [
        entry
        for entry in entries
        if (entry.is_set or not only_sets)
        and matches(entry, text)
        and (not wanted or wanted in (normalize(item) for item in entry.note.tags))
    ]


def all_tags(entries: Iterable[SetEntry]) -> list[str]:
    """Every tag in use, alphabetical, one spelling each."""
    seen: dict[str, str] = {}
    for entry in entries:
        for tag in entry.note.tags:
            seen.setdefault(normalize(tag), tag)
    return sorted(seen.values(), key=normalize)


@dataclass(frozen=True)
class Totals:
    sets: int
    hours: float
    tracks: int
    unknown_length: int  # entries whose manifest has no duration (a crash, or still recording)


def totals(entries: Iterable[SetEntry]) -> Totals:
    kept = list(entries)
    return Totals(
        sets=len(kept),
        hours=sum(entry.duration_s or 0.0 for entry in kept) / 3600,
        tracks=sum(entry.tracks or 0 for entry in kept),
        unknown_length=sum(1 for entry in kept if entry.duration_s is None),
    )


__all__ = [
    "CATALOGUE_FILE",
    "SHORT_SET_S",
    "SetEntry",
    "SetNote",
    "Totals",
    "all_tags",
    "devices_of",
    "entry_for",
    "filtered",
    "load_notes",
    "matches",
    "parse_tags",
    "recordings",
    "save_note",
    "scan",
    "stamp",
    "totals",
]
