"""Live faders and knobs on screen (issue #442): a Control Change or Pitch
Bend from a controller becomes the position of its fader or knob marker.

Faders and knobs are out of catalog scope (`catalog/__init__.py`), so a
live value can't resolve through `catalog.lookup()` like a press does. Their
messages are in `continuous_controls` (official MIDI lists, the maintainer's
own Traktor exports, Mixxx's maintained mappings), and their markers in
`gui/geometry.CONTROL_GEOMETRY` are named the same way, keyed
``(controller, "DISPLAY", name)`` by `layout_view.real_position_markers`.
Qt-free.

- A Control Change gives its 7-bit value; a "(fine)" LSB is skipped (the
  coarse message moves the glyph).
- A Pitch Bend's 14-bit value (0-16383) is scaled to 0-127.
- Decks 3 and 4 play on the same physical controls as decks 1 and 2 (left
  1/3, right 2/4), so "· Deck 3" falls back to the "· Deck 1" marker.
"""

from __future__ import annotations

from collections.abc import Iterable

from djmidi import continuous_controls
from djmidi.gui import geometry
from djmidi.midi_io import PITCH_BEND

CellKey = tuple[str, str, str]

_SAME_SIDE = {"3": "1", "4": "2"}


def _marker_label(controller: str, name: str) -> str | None:
    markers = geometry.CONTROL_GEOMETRY.get(controller, {})
    if name in markers:
        return name
    head, sep, deck = name.rpartition(" · Deck ")
    if sep and deck in _SAME_SIDE:
        other = f"{head}{sep}{_SAME_SIDE[deck]}"
        if other in markers:
            return other
    return None


def value_keys_for_event(
    controllers: Iterable[str], channel: str | None, event_type: str | None, data1: str | None, data2: str | None
) -> list[tuple[CellKey, int]]:
    """(marker key, 0-127 value) for each of `controllers` whose fader or knob sent this message."""
    try:
        channel_number = int(channel or "")
        raw = int(data2 or "")
    except ValueError:
        return []
    found: list[tuple[CellKey, int]] = []
    for controller in controllers:
        if event_type == PITCH_BEND:
            named = continuous_controls.pitch_bend_name(controller, channel_number)
            value = max(0, min(127, raw >> 7))
        elif event_type == "Control Change":
            try:
                named = continuous_controls.continuous_name(controller, channel_number, int(data1 or ""))
            except ValueError:
                named = None
            value = max(0, min(127, raw))
        else:
            named = None
        if named is None or "(fine)" in named[1]:
            continue
        label = _marker_label(controller, named[1])
        if label is not None:
            found.append(((controller, "DISPLAY", label), value))
    return found


__all__ = ["value_keys_for_event"]
