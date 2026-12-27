"""What the app does by itself, and the clean test mode that pauses it, Qt-free.

A test on the real rig went wrong on 2026-12-27 because the app kept acting on its own: macros fired by pad
presses (made for a test a month earlier), sync sets sent when a controller came back, pad sounds lighting
pads. Nothing showed it. :func:`automations` lists everything that sends MIDI or sound without a click, and
the clean test mode pauses the ones marked ``pausable`` until the DJ resumes them (nothing is deleted or
changed in the files; quitting the app resumes everything).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

MACRO = "macro"
SYNC_PLUG_IN = "sync_plug_in"
PAD_SOUNDS = "pad_sounds"
DECK_FOLLOW = "deck_follow"
SYNC_AT_LAUNCH = "sync_at_launch"
CLOCK_AT_LAUNCH = "clock_at_launch"

PAUSABLE = frozenset({MACRO, SYNC_PLUG_IN, PAD_SOUNDS})

_TEXTS = {
    MACRO: QT_TRANSLATE_NOOP("Automations", "Macro “{name}” plays when you press {trigger}"),
    SYNC_PLUG_IN: QT_TRANSLATE_NOOP("Automations", "A controller plugged in gets its sync set ({count} recorded)"),
    PAD_SOUNDS: QT_TRANSLATE_NOOP("Automations", "Pads with a sound play it and stay lit on {controllers}"),
    DECK_FOLLOW: QT_TRANSLATE_NOOP("Automations", "The DDJ-XP2 plays the XDJ-XZ's decks through “DJ MIDI Studio Follow”"),
    SYNC_AT_LAUNCH: QT_TRANSLATE_NOOP("Automations", "At launch, every controller gets its sync set"),
    CLOCK_AT_LAUNCH: QT_TRANSLATE_NOOP("Automations", "At launch, MIDI Clock goes to your machines"),
}


@dataclass(frozen=True)
class Automation:
    kind: str
    text: str

    @property
    def pausable(self) -> bool:
        return self.kind in PAUSABLE


def automations(
    *,
    macros: Iterable[tuple[str, str]] = (),
    sync_sets: int = 0,
    sync_at_launch: bool = False,
    sync_on_plug_in: bool = False,
    sound_controllers: Iterable[str] = (),
    deck_follow: bool = False,
    clock_at_launch: bool = False,
    translate: Translate = untranslated,
) -> list[Automation]:
    """Everything that acts by itself, the pausable ones first. ``macros``: (name, trigger label) of the macros
    a controller press fires."""
    found = [Automation(MACRO, translate(_TEXTS[MACRO]).format(name=name, trigger=trigger)) for name, trigger in macros]
    if sync_on_plug_in and sync_sets:
        found.append(Automation(SYNC_PLUG_IN, translate(_TEXTS[SYNC_PLUG_IN]).format(count=sync_sets)))
    if controllers := sorted(set(sound_controllers)):
        found.append(Automation(PAD_SOUNDS, translate(_TEXTS[PAD_SOUNDS]).format(controllers=", ".join(controllers))))
    if deck_follow:
        found.append(Automation(DECK_FOLLOW, translate(_TEXTS[DECK_FOLLOW])))
    if sync_at_launch and sync_sets:
        found.append(Automation(SYNC_AT_LAUNCH, translate(_TEXTS[SYNC_AT_LAUNCH])))
    if clock_at_launch:
        found.append(Automation(CLOCK_AT_LAUNCH, translate(_TEXTS[CLOCK_AT_LAUNCH])))
    return found


__all__ = ["PAUSABLE", "Automation", "automations"]
