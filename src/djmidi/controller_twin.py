"""The controller twin (#802, Studio phase 0): one live model per MIDI port, Qt-free.

For each control it keeps what the hardware says (pressed, value) and what lights it (value, and who sent it: the
app or the DJ software), plus the controller's active layer (SHIFT held, the deck of each side). Fed with the same
messages the Live Monitor sees, or replayed from a recorded live set (`session_recorder` rows), so a set gives the
controller's exact state at any time. Names come from the catalog only; a message it doesn't know keeps its raw
key. Nothing here sends anything.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from djmidi.atelier.describe import controller_for_port
from djmidi.deck_layers import SWITCH_MESSAGES, side_of

NOTE, CC, BEND = "note", "cc", "bend"
HARDWARE, APP, SOFTWARE = "hardware", "app", "software"
# Recording / Live Monitor directions -> who the message comes from.
_SOURCES = {"in": HARDWARE, "app": APP, "software": SOFTWARE, "out": SOFTWARE}


@dataclass(frozen=True)
class ControlKey:
    kind: str  # NOTE, CC or BEND
    channel: int  # 1-16
    number: int  # note or CC number; 0 for pitch bend

    def label(self) -> str:
        return f"{self.kind} {self.number} · ch {self.channel}"


@dataclass
class ControlState:
    pressed: bool = False
    value: int | None = None  # last value the hardware sent (velocity, CC value, bend 0-16383)
    light: int | None = None  # last value sent to the control's light
    light_by: str = ""  # APP or SOFTWARE
    touched_at: float | None = None
    lit_at: float | None = None


@dataclass
class ControllerTwin:
    port: str
    controller: str | None  # the catalog controller the port names, None for an unknown machine
    controls: dict[ControlKey, ControlState] = field(default_factory=dict)
    shift: bool = False
    decks: dict[str, int] = field(default_factory=dict)  # "left"/"right" -> deck, once the controller switched
    _names: dict[ControlKey, str] = field(default_factory=dict, repr=False)

    def state(self, key: ControlKey) -> ControlState:
        return self.controls.setdefault(key, ControlState())

    def name(self, key: ControlKey) -> str:
        """The catalog's name of the control (as the set analysis names it), else its raw label."""
        if key not in self._names:
            from djmidi.set_analysis import control_name

            self._names[key] = control_name(self.port, key.kind, key.channel, key.number)
        return self._names[key]

    def pressed(self) -> list[ControlKey]:
        return [key for key, state in self.controls.items() if state.pressed]

    def lit(self) -> dict[ControlKey, int]:
        return {key: state.light for key, state in self.controls.items() if state.light}

    def feed(self, source: str, event_type: str, channel: int, number: int, value: int, t: float) -> ControlKey | None:
        """One message on this port; returns the control it concerns (None for what has no control)."""
        key = _key(event_type, channel, number)
        if key is None:
            return None
        state = self.state(key)
        if source == HARDWARE:
            state.value = value
            state.touched_at = t
            if self._switch(event_type, channel, number, value):
                return key  # a deck switch is the controller's state, not a press
            if key.kind == NOTE:
                state.pressed = event_type == "Note On" and value > 0
                if _control_part(self.name(key)) == "SHIFT":  # the SHIFT button, not a pad's SHIFT layer
                    self.shift = state.pressed
        else:
            if key.kind == NOTE and event_type == "Note Off":
                value = 0
            state.light = value
            state.light_by = source
            state.lit_at = t
        return key

    def _switch(self, event_type: str, channel: int, number: int, value: int) -> bool:
        """Whether this is the controller's deck switch message (`deck_layers.SWITCH_MESSAGES`)."""
        switch = SWITCH_MESSAGES.get(self.controller or "")
        if switch is None or switch != (event_type, number) or not 1 <= channel <= 4:
            return False
        if value == 127:
            self.decks[side_of(channel)] = channel
        return True


def _control_part(name: str) -> str:
    """The control of a "SECTION · NAME · ch n" name, upper case."""
    parts = name.split(" · ")
    return (parts[1] if len(parts) > 2 else parts[0]).strip().upper()


def _key(event_type: str, channel: int, number: int) -> ControlKey | None:
    if not 1 <= channel <= 16:
        return None
    if event_type in ("Note On", "Note Off"):
        return ControlKey(NOTE, channel, number)
    if event_type == "Control Change":
        return ControlKey(CC, channel, number)
    if event_type == "Pitch Bend":
        return ControlKey(BEND, channel, 0)
    return None


class Twins:
    """Every port's twin, made the first time the port sends or receives a control message."""

    def __init__(self) -> None:
        self.by_port: dict[str, ControllerTwin] = {}
        self._lock = threading.Lock()  # what the app sends can be reported from another thread (deck follow)

    def twin(self, port: str) -> ControllerTwin:
        if port not in self.by_port:
            self.by_port[port] = ControllerTwin(port, controller_for_port(port))
        return self.by_port[port]

    def feed(self, port: str, direction: str, event_type: str, channel: int, d1: int, d2: int, t: float):
        source = _SOURCES.get(direction)
        if source is None or not port or _key(event_type, channel, d1) is None:
            return None
        with self._lock:
            return self.twin(port).feed(source, event_type, channel, d1, d2, t)

    def feed_bytes(self, port: str, direction: str, data: list[int], t: float):
        """Raw bytes, as `midi_io.watch_sent` reports what the app sends."""
        if len(data) < 2:
            return None
        status = data[0] & 0xF0
        channel = (data[0] & 0x0F) + 1
        second = data[2] if len(data) > 2 else 0
        if status == 0x90:
            return self.feed(port, direction, "Note On" if second else "Note Off", channel, data[1], second, t)
        if status == 0x80:
            return self.feed(port, direction, "Note Off", channel, data[1], 0, t)
        if status == 0xB0:
            return self.feed(port, direction, "Control Change", channel, data[1], second, t)
        if status == 0xE0:
            return self.feed(port, direction, "Pitch Bend", channel, 0, data[1] | (second << 7), t)
        return None

    def feed_event(self, event, t: float):
        """A Live Monitor `MidiEvent` (channel and data as text); what the app sent comes by `feed_bytes`."""
        if getattr(event, "direction", "") == "app":
            return None
        try:
            channel, d1, d2 = int(event.channel), int(event.data1), int(event.data2 or 0)
        except (TypeError, ValueError):
            return None
        return self.feed(event.port, event.direction, event.event_type, channel, d1, d2, t)

    def feed_row(self, row: Mapping[str, object]):
        """A recorded live set row (`session_recorder`): t, port, dir, ch, type, d1, d2."""
        try:
            channel, d1, d2 = int(row["ch"]), int(row.get("d1", 0) or 0), int(row.get("d2", 0) or 0)
        except (KeyError, TypeError, ValueError):
            return None
        return self.feed(str(row.get("port", "")), str(row.get("dir", "")), str(row.get("type", "")),
                         channel, d1, d2, float(row.get("t", 0.0) or 0.0))


def replay(rows: Iterable[Mapping[str, object]], until: float | None = None) -> Twins:
    """Every controller's state after the recorded rows (up to ``until`` on the recording's clock)."""
    twins = Twins()
    for row in rows:
        if until is not None and float(row.get("t", 0.0) or 0.0) > until:
            break
        twins.feed_row(row)
    return twins
