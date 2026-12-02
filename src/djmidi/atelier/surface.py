"""A controller surface drawn by the DJ: pads, buttons, knobs, encoders and
faders placed on a grid, each with a function per layer and deck. Qt-free.

The Designer tab (`gui/surface_designer.py`) edits one :class:`Surface`. A
control placed on the grid gets the next free MIDI message of its kind (a
Note for what you press, a Control Change for what you turn or slide); the
DJ can change it or learn it from the real controller. Two controls sending
the same message on the same channel are a conflict: the DJ software could
not tell them apart.

Functions are Serato tags the app already knows from real files
(`function_names.FUNCTION_NAMES`, which includes the public Serato-saved
tags), with their slot: nothing here invents a tag or what a slot means. A
pad's colour is shown in the app only: no controller palette is documented,
so nothing is sent to a machine from it.

Stored next to the controller profiles as ``<slug>.surface.json``
(a sidecar file, skipped by the profile loader).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

FORMAT = "djmidi-surface/1"
SUFFIX = ".surface.json"
COLUMNS = 8
ROWS = 5
LAYERS = ("normal", "shift")
DECKS = (1, 2, 3, 4)
NOTE = "Note On"
CC = "Control Change"
FIRST_NUMBER = {NOTE: 36, CC: 16}  # where automatic numbering starts

# kind -> (English name marked for translation, message type)
KINDS: dict[str, tuple[str, str]] = {
    "pad": (QT_TRANSLATE_NOOP("Surface", "Pad"), NOTE),
    "button": (QT_TRANSLATE_NOOP("Surface", "Button"), NOTE),
    "knob": (QT_TRANSLATE_NOOP("Surface", "Knob"), CC),
    "encoder": (QT_TRANSLATE_NOOP("Surface", "Encoder"), CC),
    "fader": (QT_TRANSLATE_NOOP("Surface", "Fader"), CC),
}
LIT_KINDS = ("pad", "button")  # the ones with a light

# Colours the DJ can give a pad, shown in the app only.
COLOURS = ("#ff3b5c", "#ff8c1a", "#ffd21a", "#3ddc84", "#1ad1ff", "#4c6fff", "#b04cff", "#ffffff")

_CONFLICT = QT_TRANSLATE_NOOP("Surface", "{count} controls send the same message: the DJ software can't tell them apart")
_UNSET = QT_TRANSLATE_NOOP("Surface", "{count} controls have no function yet on deck 1")
_EMPTY = QT_TRANSLATE_NOOP("Surface", "Drag a pad, a knob or a fader onto the surface to start, or click From my live set.")
_READY = QT_TRANSLATE_NOOP("Surface", "{count} controls, no conflict, each one has a function.")


@dataclass(frozen=True)
class Function:
    """A Serato tag and its slot (``cue_point`` slot 0 = hot cue 1)."""

    tag: str
    slot: int = 0

    def to_json(self) -> list[object]:
        return [self.tag, self.slot]


@dataclass
class SurfaceControl:
    kind: str
    column: int
    row: int
    name: str
    number: int
    channel: int = 1  # 1-based
    colour: str = ""
    message_type: str = ""  # NOTE or CC; "" = the kind's usual one
    uses: int = 0  # times used in the live set it was made from
    # "layer/deck" -> function, e.g. "shift/3"
    functions: dict[str, Function] = field(default_factory=dict)

    @property
    def event_type(self) -> str:
        return self.message_type or KINDS[self.kind][1]

    @property
    def lit(self) -> bool:
        return self.kind in LIT_KINDS

    def message(self) -> tuple[str, int, int]:
        return self.event_type, self.channel, self.number

    def function(self, layer: str, deck: int) -> Function | None:
        return self.functions.get(f"{layer}/{deck}")

    def set_function(self, layer: str, deck: int, function: Function | None) -> None:
        key = f"{layer}/{deck}"
        if function is None:
            self.functions.pop(key, None)
        else:
            self.functions[key] = function

    def to_json(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "at": [self.column, self.row],
            "name": self.name,
            "number": self.number,
            "channel": self.channel,
            "colour": self.colour,
            "type": self.message_type,
            "uses": self.uses,
            "functions": {key: f.to_json() for key, f in sorted(self.functions.items())},
        }

    @classmethod
    def from_json(cls, data: dict) -> SurfaceControl:
        column, row = data["at"]
        return cls(
            kind=data["kind"],
            column=int(column),
            row=int(row),
            name=str(data.get("name", "")),
            number=int(data["number"]),
            channel=int(data.get("channel", 1)),
            colour=str(data.get("colour", "")),
            message_type=str(data.get("type", "")),
            uses=int(data.get("uses", 0)),
            functions={k: Function(str(v[0]), int(v[1])) for k, v in data.get("functions", {}).items()},
        )


@dataclass
class Surface:
    name: str
    columns: int = COLUMNS
    rows: int = ROWS
    controls: list[SurfaceControl] = field(default_factory=list)

    def at(self, column: int, row: int) -> SurfaceControl | None:
        return next((c for c in self.controls if (c.column, c.row) == (column, row)), None)

    def inside(self, column: int, row: int) -> bool:
        return 0 <= column < self.columns and 0 <= row < self.rows

    def free_cells(self) -> list[tuple[int, int]]:
        return [(c, r) for r in range(self.rows) for c in range(self.columns) if self.at(c, r) is None]

    def next_number(self, event_type: str, channel: int = 1) -> int:
        """The first message number of that type nobody uses on `channel`."""
        used = {c.number for c in self.controls if c.event_type == event_type and c.channel == channel}
        start = FIRST_NUMBER[event_type]
        for number in [*range(start, 128), *range(start)]:
            if number not in used:
                return number
        raise ValueError("no free MIDI number left on this channel")

    def add(self, kind: str, column: int, row: int, translate: Translate = untranslated) -> SurfaceControl:
        """A new control of `kind` on a free cell, with the next free message."""
        if kind not in KINDS:
            raise ValueError(f"unknown kind {kind!r}")
        if not self.inside(column, row) or self.at(column, row) is not None:
            raise ValueError("that cell is taken or outside the surface")
        same = sum(1 for c in self.controls if c.kind == kind) + 1
        control = SurfaceControl(
            kind=kind,
            column=column,
            row=row,
            name=f"{translate(KINDS[kind][0])} {same}",
            number=self.next_number(KINDS[kind][1]),
        )
        self.controls.append(control)
        return control

    def move(self, control: SurfaceControl, column: int, row: int) -> None:
        """Move `control`; a control already there swaps places with it."""
        if not self.inside(column, row):
            raise ValueError("outside the surface")
        other = self.at(column, row)
        if other is not None and other is not control:
            other.column, other.row = control.column, control.row
        control.column, control.row = column, row

    def find(self, event_type: str, channel: int, number: int) -> SurfaceControl | None:
        """The control that sends this message, if any."""
        return next((c for c in self.controls if c.message() == (event_type, channel, number)), None)

    def learn(self, control: SurfaceControl, event_type: str, channel: int, number: int) -> None:
        """`control` now sends what the real controller sent."""
        if event_type not in (NOTE, CC):
            raise ValueError("only notes and control changes can be learned")
        control.message_type = "" if event_type == KINDS[control.kind][1] else event_type
        control.channel, control.number = channel, number

    def add_touched(self, event_type: str, channel: int, number: int, translate: Translate = untranslated) -> SurfaceControl | None:
        """A control for a message nobody sends yet, on the first free cell:
        a pad for a note, a knob for a control change. None when full."""
        free = self.free_cells()
        if not free or self.find(event_type, channel, number) is not None:
            return None
        control = self.add("pad" if event_type == NOTE else "knob", *free[0], translate=translate)
        self.learn(control, event_type, channel, number)
        return control

    def set_kind(self, control: SurfaceControl, kind: str) -> None:
        """Another shape for `control`; it keeps the message it sends."""
        event_type = control.event_type
        control.kind = kind
        control.message_type = "" if event_type == KINDS[kind][1] else event_type
        if not control.lit:
            control.colour = ""

    def remove(self, control: SurfaceControl) -> None:
        self.controls.remove(control)

    def conflicts(self) -> list[SurfaceControl]:
        """Controls whose message another control also sends."""
        seen: dict[tuple[str, int, int], list[SurfaceControl]] = {}
        for control in self.controls:
            seen.setdefault(control.message(), []).append(control)
        return [c for group in seen.values() if len(group) > 1 for c in group]

    def without_function(self, layer: str = "normal", deck: int = 1) -> list[SurfaceControl]:
        return [c for c in self.controls if c.function(layer, deck) is None]

    def status(self, translate: Translate = untranslated) -> list[tuple[str, str]]:
        """What the DJ should look at, as (level, text): "ok", "todo", "blocking"."""
        if not self.controls:
            return [("todo", translate(_EMPTY))]
        lines = []
        conflicts = self.conflicts()
        if conflicts:
            lines.append(("blocking", translate(_CONFLICT).format(count=len(conflicts))))
        unset = self.without_function()
        if unset:
            lines.append(("todo", translate(_UNSET).format(count=len(unset))))
        if not lines:
            lines.append(("ok", translate(_READY).format(count=len(self.controls))))
        return lines

    def to_json(self) -> dict[str, object]:
        return {
            "format": FORMAT,
            "name": self.name,
            "size": [self.columns, self.rows],
            "controls": [c.to_json() for c in self.controls],
        }

    @classmethod
    def from_json(cls, data: dict) -> Surface:
        if data.get("format") != FORMAT:
            raise ValueError("not a DJ MIDI Studio surface")
        columns, rows = data.get("size", [COLUMNS, ROWS])
        return cls(
            name=str(data.get("name", "")),
            columns=int(columns),
            rows=int(rows),
            controls=[SurfaceControl.from_json(c) for c in data.get("controls", [])],
        )


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-") or "surface"


def path_for(directory: str | Path, name: str) -> Path:
    return Path(directory) / f"{slug(name)}{SUFFIX}"


def save(surface: Surface, directory: str | Path) -> Path:
    path = path_for(directory, surface.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(surface.to_json(), indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)
    return path


def load_all(directory: str | Path) -> list[Surface]:
    """Every surface in `directory`, by name; unreadable files are skipped."""
    found = []
    for path in sorted(Path(directory).glob(f"*{SUFFIX}")):
        try:
            found.append(Surface.from_json(json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(found, key=lambda s: s.name.casefold())


__all__ = [
    "CC",
    "COLOURS",
    "DECKS",
    "KINDS",
    "LAYERS",
    "NOTE",
    "Function",
    "Surface",
    "SurfaceControl",
    "load_all",
    "path_for",
    "save",
]
