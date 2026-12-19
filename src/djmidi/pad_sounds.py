"""Which pad presses play which sound (Qt-free).

`PadSoundMap` is built from the Designer's surfaces: every pad or button that
has a sound, keyed by the MIDI message it sends. `PadSoundMap.match` turns a live
event into the sounds it triggers, and `gesture` says whether the event is a
press or a release. A surface drawn for a catalog controller only answers to
that controller's port, so two units sending the same note don't both play;
a surface drawn by hand answers on any port.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from djmidi.atelier import surface as model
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
        for surface in surfaces:
            for control in surface.controls:
                if control.sound is None or not control.lit:
                    continue
                event_type, channel, number = control.message()
                entry = PadEntry(surface.name, surface.controller, control.name, control.sound)
                self._entries.setdefault((event_type, channel, number), []).append((entry, control))

    def __bool__(self) -> bool:
        return bool(self._entries)

    def sounds(self) -> list[PadSound]:
        return [entry.sound for entries in self._entries.values() for entry, _ in entries]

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


def build(directory: str, load: Callable[[str], list[model.Surface]] = model.load_all) -> PadSoundMap:
    return PadSoundMap(load(directory))
