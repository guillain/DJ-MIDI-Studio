"""Which pad presses play which sound and light which colour (Qt-free).

`PadSoundMap` is built from the Designer's surfaces: every pad or button that
has a sound or a colour when pressed, keyed by the MIDI message it sends. `PadSoundMap.match` turns a live
event into the sounds it triggers, and `gesture` says whether the event is a
press or a release. A surface drawn for a catalog controller only answers to
that controller's port, so two units sending the same note don't both play;
a surface drawn by hand answers on any port. `PressLights` says what the real
pad shows on a press or a release: its colour at rest, or its colour when pressed
(once, on until pressed again, or while held).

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
from djmidi.atelier.led_data import LedRecord
from djmidi.sampler import HOLD, LOOP, ONE_SHOT, PadSound

PRESS = "press"
RELEASE = "release"
FLASH_MS = 250  # "once" without a sound: the pressed colour shows this long


@dataclass(frozen=True)
class PadEntry:
    surface: str
    controller: str  # "" = drawn by hand: any port
    control: str  # its name, for messages
    sound: PadSound | None  # None: it only lights when pressed
    source: model.SurfaceControl | None = None

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.surface, self.control, self.sound.path if self.sound else "")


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
    job: str  # surface.VOLUME, FILTER or an equaliser band (LOW / MID / HIGH)
    pad: str  # "" = every sound of the surface
    relative: bool = False  # an encoder: each message is a step, not a position (`sampler.encoder_steps`)
    channel: int = 0  # the Control Change it sends
    number: int = 0

    @property
    def scope(self) -> tuple[str, ...]:
        """The sampler voice keys it turns: those starting with this (see `PadEntry.key`)."""
        return (self.surface, self.pad) if self.pad else (self.surface,)


@dataclass(frozen=True)
class RingLight:
    """A ring of LEDs around a knob, lit by the app: at `value` (an LED, or its off value), or with value None
    where its sound knob stands (`knob`)."""

    controller: str
    record: LedRecord
    value: int | None
    knob: KnobEntry | None = None


def ring_led(record: LedRecord, amount: float) -> int:
    """The LED of `record`'s ring showing `amount` (0..1): LED 1 at the left end, the last one at the right."""
    if record.positions < 1:
        return record.on_value
    return 1 + round(max(0.0, min(1.0, amount)) * (record.positions - 1))


def ring_for(records: Iterable[LedRecord], channel: int, number: int) -> LedRecord | None:
    return next((r for r in records if (r.channel, r.note) == (channel, number)), None)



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
        self._throws: dict[tuple[str, int, int], list[KnobEntry]] = {}  # buttons that throw the echo while held
        # knobs of a catalog controller whose ring of LEDs the app lights: (controller, control, its sound knob)
        self._ring_knobs: list[tuple[str, model.SurfaceControl, KnobEntry | None]] = []
        for surface in surfaces:
            samplers = {panel.id for panel in surface.panels if panel.sampler is not None}
            for control in surface.controls:
                knob = None
                if control.sound_knob is not None and control.turns_sounds:
                    knob = KnobEntry(
                        surface.name,
                        surface.controller,
                        control.name,
                        control.sound_knob.job,
                        control.sound_knob.pad,
                        control.kind == "encoder",
                        control.channel,
                        control.number,
                    )
                    self._knobs.setdefault((control.channel, control.number), []).append(knob)
                if control.sound_knob is not None and control.sound_knob.job in model.PRESS_JOBS and control.presses_sounds:
                    throw = KnobEntry(
                        surface.name, surface.controller, control.name, control.sound_knob.job, control.sound_knob.pad,
                        channel=control.channel, number=control.number,
                    )
                    self._throws.setdefault(control.message(), []).append(throw)
                if surface.controller and control.turns_sounds and (knob is not None or control.ring_led is not None):
                    self._ring_knobs.append((surface.controller, control, knob))
                if (control.sound is None and not control.pressed_colour) or not control.lit:
                    continue
                if control.panel in samplers:
                    continue  # a sampler's pad switches its step (`step_sampler`), it doesn't play on a press
                event_type, channel, number = control.message()
                entry = PadEntry(surface.name, surface.controller, control.name, control.sound, control)
                self._entries.setdefault((event_type, channel, number), []).append((entry, control))

    def __bool__(self) -> bool:
        return bool(self._entries or self._knobs or self._ring_knobs)

    def entries(self) -> list[PadEntry]:
        return [entry for entries in self._entries.values() for entry, _ in entries]

    def sounds(self) -> list[PadSound]:
        return [entry.sound for entries in self._entries.values() for entry, _ in entries if entry.sound is not None]

    def lights(self) -> list[PadLight]:
        """The pads to light: those of a catalog controller that carry a sound or a colour when pressed, and
        have recorded LED data, in their colour at rest.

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
                value, colour = rest_light(control, feature)
                found[feature.id] = PadLight(feature, value, colour)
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


    def rings(self, records_for: Callable[[str], list[LedRecord]]) -> list[RingLight]:
        """The rings of LEDs to light at rest: a knob's LED at rest from the Designer, else (a sound knob) where it
        stands. Only rings recorded with Rings of LEDs… (`records_for(controller)`): nothing is guessed."""
        found = []
        for controller, control, knob in self._ring_knobs:
            record = ring_for(records_for(controller), control.channel, control.number)
            if record is None:
                continue
            if control.ring_led is not None:
                value = record.off_value if control.ring_led == 0 else control.ring_led
                found.append(RingLight(controller, record, value, knob))
            else:
                found.append(RingLight(controller, record, None, knob))
        return found

    def throws(self, event_type: str, channel: int, number: int, port_controller: str | None = None) -> list[KnobEntry]:
        """The buttons that throw the echo a live message presses or lets go (same port rule as `match`)."""
        return [
            throw
            for throw in self._throws.get((event_type, channel, number), [])
            if not throw.controller or port_controller is None or throw.controller == port_controller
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
def rest_light(control: model.SurfaceControl, feature: Feature) -> tuple[int, str]:
    """The LED value and colour of a pad at rest: its colour, else lit as usual when it carries a sound, else off."""
    if control.light is not None:
        return control.light, control.colour
    lit = bool(control.colour) or control.sound is not None
    return (feature.led.on_value if lit else feature.led.off_value), control.colour


def pressed_light(control: model.SurfaceControl, feature: Feature) -> tuple[int, str]:
    if control.pressed_light is not None:
        return control.pressed_light, control.pressed_colour
    return feature.led.on_value, control.pressed_colour


@dataclass(frozen=True)
class LightChange:
    """What to send to the real pad now; `back_after_ms`: show its rest colour again after that long."""

    feature: Feature
    value: int
    colour: str
    back_after_ms: int | None = None


class PressLights:
    """The pressed colours of the pads, press by press. Remembers which "on until pressed again" pads are on."""

    def __init__(self) -> None:
        self._on: set[str] = set()

    def change(
        self, entry: PadEntry, what: str, playing: bool | None = None, sound_ms: int | None = None
    ) -> LightChange | None:
        """The light for a press or a release of `entry`'s pad; None when it doesn't change (or can't be lit).

        `playing`: whether its looped sound plays after this press (the light follows the sound); `sound_ms`:
        how long its sound lasts, for "once"."""
        control = entry.source
        if control is None or not control.pressed_colour or not entry.controller:
            return None
        feature = feature_for_message(entry.controller, *control.message())
        if feature is None or feature.led is None:
            return None
        mode = control.mode
        if mode == HOLD:
            value, colour = pressed_light(control, feature) if what == PRESS else rest_light(control, feature)
            return LightChange(feature, value, colour)
        if what != PRESS:
            return None
        if mode == LOOP:
            on = playing if playing is not None else feature.id not in self._on
            (self._on.add if on else self._on.discard)(feature.id)
            value, colour = pressed_light(control, feature) if on else rest_light(control, feature)
            return LightChange(feature, value, colour)
        if mode == ONE_SHOT:
            value, colour = pressed_light(control, feature)
            return LightChange(feature, value, colour, sound_ms if sound_ms else FLASH_MS)
        return None

    def is_on(self, entry: PadEntry) -> bool:
        """Whether its pad is lit by an "until pressed again" press."""
        control = entry.source
        feature = feature_for_message(entry.controller, *control.message()) if control is not None and entry.controller else None
        return feature is not None and feature.id in self._on

    def rest(self, entry: PadEntry) -> LightChange | None:
        """Its colour at rest (after a "once" press)."""
        control = entry.source
        feature = feature_for_message(entry.controller, *control.message()) if control is not None and entry.controller else None
        if feature is None or feature.led is None:
            return None
        self._on.discard(feature.id)
        value, colour = rest_light(control, feature)
        return LightChange(feature, value, colour)


def build(
    directory: str, load: Callable[[str], list[model.Surface]] = model.load_all, scene: str = ""
) -> PadSoundMap:
    """The pads of every surface, with the sounds of `scene` (the app's active scene; its own set, else the
    default one)."""
    from djmidi.controller_sync import DEFAULT_SCENE

    surfaces = load(directory)
    for surface in surfaces:
        surface.use_sound_scene("" if scene in ("", DEFAULT_SCENE) else scene)
    return PadSoundMap(surfaces)
