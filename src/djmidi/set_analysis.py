"""What a recorded live set says about how the DJ plays (Qt-free).

Reads a recording (`session_recorder`, or the standalone ``live_rec.py``
format with raw ``bytes``) and counts: button presses per physical control
(named by the catalog, restricted to the controller the port names), the
continuous controls that moved (knobs, faders, jogs), the presses that
follow each other within :data:`SEQUENCE_GAP_S`, and the presses per slice
of :data:`ACTIVITY_SLICE_S`. Nothing here guesses a name: a message no
profile knows keeps its raw "channel / number" label.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from djmidi import catalog
from djmidi.atelier.describe import controller_for_port
from djmidi.continuous_controls import continuous_name
from djmidi.gui.jog import jog_cell_keys_for_event  # Qt-free tables
from djmidi.session_recorder import (
    MANIFEST_SUFFIX,
    TRACKS_SUFFIX,
    companion,
    read_recording,
)

_LOGGER = logging.getLogger(__name__)

SEQUENCE_GAP_S = 1.5
ACTIVITY_SLICE_S = 600
TRIED_S = 30.0  # a track replaced on its deck this soon was tried (loaded by mistake, browsing), not played
PART_SLICE_S = 60  # parts of the set are told minute by minute
PART_MIN_MESSAGES = 5  # fewer in a minute: a stray touch, not playing
PART_MIN_SLICES = 3  # a part shorter than this joins its longer neighbour
PART_DJ, PART_MACHINES, PART_TOGETHER = "dj", "machines", "together"
TRACKS_FROM_RECORDING = "recording"  # the set's own .tracks.jsonl
TRACKS_FROM_HISTORY = "history"  # read afterwards from the DJ software's history, in the set's time window


@dataclass(frozen=True)
class TrackPlay:
    t: float  # on the recording's clock
    title: str
    artist: str = ""
    deck: int | None = None
NOTE, CC, BEND = "note", "cc", "bend"
CLOCK = "clock"  # MIDI Clock: one event per run of ticks (number = seconds, value = BPM), to tell the instruments
CLOCK_GAP_S = 1.0  # a pause this long ends a run of clock ticks (the machine stopped or now follows another clock)
CLOCK_JOIN_S = 30.0  # a pause shorter than this at the same tempo is a hiccup, not a new run
CLOCK_MIN_S = 2.0  # shorter runs are not reported


@dataclass(frozen=True)
class SetEvent:
    t: float
    port: str
    kind: str  # NOTE (a press: velocity > 0), CC, BEND or CLOCK; releases are dropped
    channel: int
    number: int
    value: int


@dataclass(frozen=True)
class ControlKey:
    port: str
    kind: str
    channel: int
    number: int


@dataclass(frozen=True)
class SetPart:
    """A stretch of the set: the DJ controllers alone, the other machines alone, or both playing."""

    start: float  # seconds from the first event
    end: float
    kind: str  # PART_DJ, PART_MACHINES or PART_TOGETHER


def set_parts(minutes: list[str]) -> list[SetPart]:
    """Parts from one label per minute (a PART_* kind, or "" for silence): short stretches join the
    longer stretch beside them, silences are left out."""
    runs: list[list] = []  # [kind, length]
    for kind in minutes:
        if runs and runs[-1][0] == kind:
            runs[-1][1] += 1
        else:
            runs.append([kind, 1])
    while len(runs) > 1:
        short = min(range(len(runs)), key=lambda index: runs[index][1])  # the shortest goes first
        if runs[short][1] >= PART_MIN_SLICES:
            break
        neighbours = [index for index in (short - 1, short + 1) if 0 <= index < len(runs)]
        into = max(neighbours, key=lambda index: runs[index][1])
        runs[into][1] += runs[short][1]
        del runs[short]
        merged: list[list] = []
        for run in runs:
            if merged and merged[-1][0] == run[0]:
                merged[-1][1] += run[1]
            else:
                merged.append(run)
        runs = merged
    parts, at = [], 0
    for kind, length in runs:
        if kind:
            parts.append(SetPart(at * PART_SLICE_S, (at + length) * PART_SLICE_S, kind))
        at += length
    return parts


@dataclass
class SetAnalysis:
    duration_s: float = 0.0
    events: int = 0
    presses: int = 0
    ports: Counter = field(default_factory=Counter)
    buttons: list[tuple[ControlKey, str, int]] = field(default_factory=list)
    continuous: list[tuple[ControlKey, str, int]] = field(default_factory=list)
    sequences: list[tuple[str, str, int]] = field(default_factory=list)
    activity: list[int] = field(default_factory=list)
    unnamed_presses: int = 0
    start_t: float = 0.0  # time of the first event
    tracks: list[tuple[TrackPlay, int]] = field(default_factory=list)  # each track and the presses while it was the newest
    tracks_source: str | None = None
    tracks_tried: int = 0  # loads replaced on the same deck within TRIED_S: left out of `tracks`
    # Inputs that sent MIDI Clock and are no known controller (a sequencer, a drum machine):
    # their notes are music played, not presses -- notes per input.
    instruments: Counter = field(default_factory=Counter)
    # Each run of MIDI Clock an input sent: (port, seconds from the start, duration in seconds, BPM)
    clocks: list[tuple[str, float, float, int]] = field(default_factory=list)
    # When DJ controllers and other machines (instruments, unknown inputs) played; empty when only one kind did.
    parts: list[SetPart] = field(default_factory=list)


def _event_from_row(row: dict) -> SetEvent | None:
    """One recording row as a SetEvent, or None for a release, a message type
    not analysed, or a malformed row."""
    try:
        t = float(row["t"])
        port = str(row.get("port", row.get("p", "")))
        raw = row.get("bytes", row.get("b"))  # standalone recorders: raw MIDI bytes
        if row.get("type") == "clock" or (raw is not None and list(raw)[:1] == [0xF8]):
            return SetEvent(t, port, CLOCK, 0, 0, 0) if row.get("dir", "in") == "in" else None
        if raw is not None:
            if row.get("dir", "in") != "in":
                return None
            status, number, value = (list(raw) + [0, 0])[:3]
            high, channel = status & 0xF0, (status & 0x0F) + 1
            kind = {0x90: NOTE, 0xB0: CC, 0xE0: BEND}.get(high)
            if kind == BEND:
                number, value = 0, number | (value << 7)
        else:
            kind = {"Note On": NOTE, "Control Change": CC, "Pitch Bend": BEND}.get(str(row.get("type")))
            channel, number, value = int(row["ch"]), int(row["d1"]), int(row["d2"])
            if row.get("dir", "in") != "in":
                return None
    except (KeyError, TypeError, ValueError):
        return None
    if kind is None or (kind == NOTE and value == 0):
        return None
    return SetEvent(t, port, kind, int(channel), int(number), int(value))


def load_set(path: str | Path) -> list[SetEvent]:
    events: list[SetEvent] = []
    runs: dict[str, list[float]] = {}  # port -> [first tick, last tick, ticks]

    def close(port: str) -> None:
        first, last, ticks = runs.pop(port)
        bpm = round((ticks - 1) / (last - first) * 60 / 24) if last > first else 0
        events.append(SetEvent(first, port, CLOCK, 0, round(last - first), bpm))

    for row in read_recording(Path(path)):
        event = _event_from_row(row)
        if event is None:
            continue
        if event.kind == CLOCK:  # thousands of ticks say one thing: this input sent its clock, at this tempo
            run = runs.get(event.port)
            if run is not None and event.t - run[1] > CLOCK_GAP_S:
                close(event.port)
                run = None
            if run is None:
                runs[event.port] = [event.t, event.t, 1]
            else:
                run[1], run[2] = event.t, run[2] + 1
            continue
        events.append(event)
    for port in list(runs):
        close(port)
    return events


def _controller(port: str) -> str | None:
    exact = controller_for_port(port)
    if exact is not None:
        return exact
    matches = catalog.detect_controller(port, include_disabled=True)
    return matches[0].controller.name if matches and matches[0].score > 0 else None


def controller_of(port: str) -> str | None:
    """The catalog controller behind an input port, or None (an instrument, a MIDI interface, a bus)."""
    return _controller(port)


class _Namer:
    def __init__(self) -> None:
        self._controllers: dict[str, str | None] = {}
        self._names: dict[ControlKey, str] = {}

    def __call__(self, key: ControlKey) -> str:
        name = self._names.get(key)
        if name is None:
            name = self._names[key] = self._name(key)
        return name

    def _name(self, key: ControlKey) -> str:
        if key.kind == BEND:
            return f"Pitch bend · ch {key.channel}"
        if key.port not in self._controllers:
            self._controllers[key.port] = _controller(key.port)
        controller = self._controllers[key.port]
        if controller is None:
            # Another controller's name for the same message would be a guess (an instrument's notes
            # read as "SLIP LOOP", 2026-12-18): only the input's own controller names it.
            return f"{'Note' if key.kind == NOTE else 'CC'} {key.number} · ch {key.channel}"
        event_type = "Note On" if key.kind == NOTE else "Control Change"
        if key.kind == CC:
            jogs = [cell for cell in jog_cell_keys_for_event(str(key.channel), event_type, str(key.number))
                    if cell[0] == controller]
            if jogs:
                return f"{jogs[0][1]} · {jogs[0][2]} · ch {key.channel}"
            named = continuous_name(controller, key.channel, key.number)
            if named is not None:
                return f"{named[0]} · {named[1]} · ch {key.channel}"
        hits = [hit for hit in catalog.lookup(str(key.channel), event_type, str(key.number)) if hit.controller == controller]
        if hits:
            # The channel tells the decks apart (deck 1 and 2's CUE share a note).
            return f"{hits[0].section} · {hits[0].name} · ch {key.channel}"
        return f"{'Note' if key.kind == NOTE else 'CC'} {key.number} · ch {key.channel}"  # no profile names it

    def known(self, key: ControlKey) -> bool:
        return not self(key).startswith(("Note ", "CC "))


_NAMER = _Namer()


def control_name(port: str, kind: str, channel: int, number: int) -> str:
    """The name the catalog gives a control on this port (section · name · ch), else its raw label."""
    return _NAMER(ControlKey(port, kind, channel, number))


def _tracks_from_history(path: Path, history_dirs: dict | None) -> list[TrackPlay]:
    from djmidi.library import history, serato_master

    try:
        manifest = json.loads(companion(path, MANIFEST_SUFFIX).read_text(encoding="utf-8"))
        offset, started = float(manifest["wall_offset"]), float(manifest["started"])
        stopped = float(manifest.get("stopped") or started + 24 * 3600)
    except (OSError, ValueError, KeyError, TypeError):
        return []
    since = datetime.fromtimestamp(started, UTC)
    dirs = history.default_history_dirs() if history_dirs is None else history_dirs
    entries: list = []
    for source, folder in dirs.items():
        try:
            if source == history.SOURCE_SERATO and serato_master.is_library(folder):
                entries += history.serato_library_entries(folder, since)
            else:
                entries += [entry for session in history.read_history({source: folder}) for entry in session.entries]
        except Exception as exc:  # noqa: BLE001 - a history that can't be read leaves the others
            _LOGGER.warning("History not read from %s: %s", folder, exc)
    plays = []
    for entry in entries:
        at = entry.played_at.timestamp() if entry.played_at is not None else None
        if entry.played and at is not None and started <= at <= stopped:
            title = entry.title or Path(entry.path.replace("\\", "/")).stem
            plays.append(TrackPlay(at - offset, title, entry.artist or "", entry.deck))
    return sorted(plays, key=lambda play: play.t)


def load_tracks(path: str | Path, history_dirs: dict | None = None) -> tuple[list[TrackPlay], str | None]:
    """The set's tracks: its own ``.tracks.jsonl``, else the DJ software's history over the set's time
    (read-only; `history_dirs` = ``{source: folder}``, default the usual folders), and where they came from."""
    path = Path(path)
    own = companion(path, TRACKS_SUFFIX)
    if own.is_file():
        plays = []
        for line in own.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
                deck = row.get("deck")
                plays.append(TrackPlay(float(row["t"]), str(row.get("title") or ""), str(row.get("artist") or ""),
                                       int(deck) if isinstance(deck, int) else None))
            except (ValueError, KeyError, TypeError):
                continue
        if plays:
            return sorted(plays, key=lambda play: play.t), TRACKS_FROM_RECORDING
    plays = _tracks_from_history(path, history_dirs)
    return plays, (TRACKS_FROM_HISTORY if plays else None)


def _parts(events: list[SetEvent], start: float, duration_s: float) -> list[SetPart]:
    known = {port: _controller(port) is not None for port in {event.port for event in events}}
    if all(known.values()) or not any(known.values()):
        return []  # one kind of machine: the set has no parts to tell apart
    slices = int(duration_s // PART_SLICE_S) + 1
    dj, machines = [0] * slices, [0] * slices
    for event in events:
        (dj if known[event.port] else machines)[int((event.t - start) // PART_SLICE_S)] += 1
    labels = []
    for played_dj, played_machines in zip(dj, machines, strict=True):
        played_dj, played_machines = played_dj >= PART_MIN_MESSAGES, played_machines >= PART_MIN_MESSAGES
        labels.append(PART_TOGETHER if played_dj and played_machines else PART_DJ if played_dj
                      else PART_MACHINES if played_machines else "")
    parts = set_parts(labels)
    return parts if {part.kind for part in parts} != {PART_DJ} else []


def played(plays: list[TrackPlay]) -> list[TrackPlay]:
    """The tracks actually played: a load replaced on the same deck within TRIED_S is left out (the DJ
    loaded the wrong track or tried a few; 2026-12-18: six loads on deck 2 in 25 s). Time order kept."""
    kept = []
    for index, play in enumerate(plays):
        replaced = next(
            (later.t - play.t for later in plays[index + 1:] if play.deck is not None and later.deck == play.deck), None
        )
        if replaced is None or replaced >= TRIED_S:
            kept.append(play)
    return kept


def _clock_runs(events: list[SetEvent], start: float) -> list[tuple[str, float, float, int]]:
    """Runs of each input's clock, a short hiccup at the same tempo joined to its run, by input then time."""
    runs: list[tuple[str, float, float, int]] = []
    clocks = sorted((event for event in events if event.kind == CLOCK and event.value > 0), key=lambda e: (e.port, e.t))
    for event in clocks:
        begin = event.t - start
        if runs and runs[-1][0] == event.port and abs(runs[-1][3] - event.value) <= 1:
            port, first, length, bpm = runs[-1]
            if begin - (first + length) <= CLOCK_JOIN_S:
                runs[-1] = (port, first, begin + event.number - first, bpm)
                continue
        runs.append((event.port, begin, float(event.number), event.value))
    return [run for run in runs if run[2] >= CLOCK_MIN_S]


def analyse(events: Iterable[SetEvent], limit: int = 50, tracks: list[TrackPlay] | None = None) -> SetAnalysis:
    events = sorted(events, key=lambda event: event.t)
    result = SetAnalysis()
    if not events:
        return result
    namer = _Namer()
    start = events[0].t
    result.duration_s = events[-1].t - start
    instruments = {event.port for event in events if event.kind == CLOCK and _controller(event.port) is None}
    result.clocks.extend(_clock_runs(events, start))
    events = [event for event in events if event.kind != CLOCK]
    result.events = len(events)
    buttons: Counter = Counter()
    continuous: Counter = Counter()
    pairs: Counter = Counter()
    activity: Counter = Counter()
    previous: tuple[float, ControlKey] | None = None
    for event in events:
        key = ControlKey(event.port, event.kind, event.channel, event.number)
        result.ports[event.port] += 1
        if event.port in instruments:
            if event.kind == NOTE:
                result.instruments[event.port] += 1
            continue
        if event.kind != NOTE:
            continuous[key] += 1
            continue
        buttons[key] += 1
        activity[int((event.t - start) // ACTIVITY_SLICE_S)] += 1
        if previous is not None and previous[1] != key and event.t - previous[0] <= SEQUENCE_GAP_S:
            pairs[(previous[1], key)] += 1
        previous = (event.t, key)
    result.presses = sum(buttons.values())
    result.unnamed_presses = sum(count for key, count in buttons.items() if not namer.known(key))
    result.buttons = [(key, namer(key), count) for key, count in buttons.most_common(limit)]
    result.continuous = [(key, namer(key), count) for key, count in continuous.most_common(limit)]
    result.sequences = [
        (f"{namer(a)} ({a.port})", f"{namer(b)} ({b.port})", count) for (a, b), count in pairs.most_common(limit)
    ]
    slices = int(result.duration_s // ACTIVITY_SLICE_S) + 1
    result.activity = [activity.get(index, 0) for index in range(slices)]
    result.start_t = start
    result.parts = _parts(events, start, result.duration_s)
    plays = played(sorted(tracks or [], key=lambda play: play.t))
    result.tracks_tried = len(tracks or []) - len(plays)
    presses = [event.t for event in events if event.kind == NOTE and event.port not in instruments]
    for index, play in enumerate(plays):
        until = plays[index + 1].t if index + 1 < len(plays) else float("inf")
        result.tracks.append((play, sum(1 for at in presses if play.t <= at < until)))
    return result


__all__ = [
    "ACTIVITY_SLICE_S",
    "CLOCK",
    "PART_DJ",
    "PART_MACHINES",
    "PART_TOGETHER",
    "SEQUENCE_GAP_S",
    "TRACKS_FROM_HISTORY",
    "TRACKS_FROM_RECORDING",
    "TRIED_S",
    "ControlKey",
    "SetAnalysis",
    "SetEvent",
    "SetPart",
    "TrackPlay",
    "analyse",
    "controller_of",
    "load_set",
    "load_tracks",
    "played",
    "set_parts",
]
