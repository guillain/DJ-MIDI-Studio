"""Which pad presses play which sound (Qt-free).

`PadSoundMap` is built from the Designer's surfaces: every pad or button that
has a sound, keyed by the MIDI message it sends. `PadSoundMap.match` turns a live
event into the sounds it triggers, and `gesture` says whether the event is a
press or a release. A surface drawn for a catalog controller only answers to
that controller's port, so two units sending the same note don't both play;
a surface drawn by hand answers on any port.

Knobs and faders given a job in the Designer (`surface.SoundKnob`) turn the
volume or the filter of one pad's sound or of every sound of their surface:
`PadSoundMap.knobs` finds them for a live Control Change; their `scope` is the
prefix of the sampler's voice keys they act on.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from djmidi.atelier import surface as model
from djmidi.atelier.features import Feature, feature_for_message
from djmidi.sampler import PadSound

PRESS = "press"
RELEASE = "release"


@dataclass(frozen=True)
class PadEntry:
    surface: str
    controller: str  # "" = drawn by hand: any port
    control: str  # its name, for messages
    sound: PadSound

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.surface, self.control, self.sound.path)


@dataclass(frozen=True)
class PadLight:
    """A pad that carries a sound, and the LED message that shows it on the real controller."""

    feature: Feature
    value: int  # the LED value to send
    colour: str  # the colour the pad was given in the Designer, "" = the usual one


@dataclass(frozen=True)
class KnobEntry:
    surface: str
    controller: str  # "" = drawn by hand: any port
    control: str
    job: str  # surface.VOLUME or surface.FILTER
    pad: str  # "" = every sound of the surface

    @property
    def scope(self) -> tuple[str, ...]:
        """The sampler voice keys it turns: those starting with this (see `PadEntry.key`)."""
        return (self.surface, self.pad) if self.pad else (self.surface,)


def gesture(event_type: str, value: int) -> str | None:
    """``press`` / ``release`` for a live note or control change, else ``None``."""
    if event_type in (model.NOTE, "Note On"):
        return PRESS if value > 0 else RELEASE
    if event_type == "Note Off":
        return RELEASE
    if event_type == model.CC:
        return PRESS if value > 0 else RELEASE
    return None


class PadSoundMap:
    def __init__(self, surfaces: Iterable[model.Surface] = ()) -> None:
        self._entries: dict[tuple[str, int, int], list[tuple[PadEntry, model.SurfaceControl]]] = {}
        self._knobs: dict[tuple[int, int], list[KnobEntry]] = {}
        for surface in surfaces:
            for control in surface.controls:
                if control.sound_knob is not None and control.turns_sounds:
                    knob = KnobEntry(surface.name, surface.controller, control.name, control.sound_knob.job, control.sound_knob.pad)
                    self._knobs.setdefault((control.channel, control.number), []).append(knob)
                if control.sound is None or not control.lit:
                    continue
                event_type, channel, number = control.message()
                entry = PadEntry(surface.name, surface.controller, control.name, control.sound)
                self._entries.setdefault((event_type, channel, number), []).append((entry, control))

    def __bool__(self) -> bool:
        return bool(self._entries)

    def sounds(self) -> list[PadSound]:
        return [entry.sound for entries in self._entries.values() for entry, _ in entries]

    def lights(self) -> list[PadLight]:
        """The pads to light: those of a catalog controller that carry a sound and have recorded LED data.

        The value is the colour picked in the Designer, else the pad's recorded "on" value; a pad
        without LED data, or on a surface drawn by hand, is left out (nothing is ever guessed)."""
        found: dict[str, PadLight] = {}
        for entries in self._entries.values():
            for entry, control in entries:
                if not entry.controller:
                    continue
                feature = feature_for_message(entry.controller, *control.message())
                if feature is None or feature.led is None:
                    continue
                value = control.light if control.light is not None else feature.led.on_value
                found[feature.id] = PadLight(feature, value, control.colour)
        return list(found.values())

    def match(
        self,
        event_type: str,
        channel: int,
        number: int,
        port_controller: str | None = None,
    ) -> list[PadEntry]:
        """The sounds a note or control change triggers. `port_controller` = the catalog
        controller of the port it came from (None when unknown)."""
        kind = model.NOTE if event_type in ("Note On", "Note Off", model.NOTE) else model.CC if event_type == model.CC else None
        if kind is None:
            return []
        found = self._entries.get((kind, channel, number), [])
        return [
            entry
            for entry, _control in found
            if not entry.controller or port_controller is None or entry.controller == port_controller
        ]


    def knobs(self, event_type: str, channel: int, number: int, port_controller: str | None = None) -> list[KnobEntry]:
        """The knobs a live Control Change turns (same port rule as `match`)."""
        if event_type != model.CC:
            return []
        return [
            knob
            for knob in self._knobs.get((channel, number), [])
            if not knob.controller or port_controller is None or knob.controller == port_controller
        ]


def build(directory: str, load: Callable[[str], list[model.Surface]] = model.load_all) -> PadSoundMap:
    return PadSoundMap(load(directory))
