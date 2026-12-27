"""Presses a sync set makes in Serato itself, Qt-free (live test 2026-12-27).

A sync set replays the controller's own presses. Sent to a controller Serato plays natively (the XDJ-XZ, over
HID), they only light its LEDs: Serato never hears them, so SYNC lit but never synced. Serato hears what the app
sends on its virtual port "DJ MIDI Studio Follow" through the MIDI mapping it has loaded, so the app adds to a
copy of that mapping one trigger per Serato function it presses (channel 16, apart from the controllers), and a
sync set sends those triggers instead.

Only real Serato tags: ``sync`` (learned in Serato 5.1, `function_names`), with ``behaviour="explicit"`` so a
press sets SYNC on rather than toggling it.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from djmidi.atelier import serato_export
from djmidi.atelier import surface as model
from djmidi.atelier.features import features_for

CHANNEL = 16
FIRST_NOTE = 96  # SYNC of deck 1; decks 2-4 follow. The Serato check uses channel 16 notes 0-3 and CC 20.
DECKS = (1, 2, 3, 4)
SUFFIX = " + DJ MIDI Studio"
FUNCTIONS = {"SYNC": "sync"}  # the controller's control name → the Serato tag it presses


def trigger(function: str, deck: int) -> tuple[int, int]:
    """(channel 1-16, note) the app sends for ``function`` on ``deck``."""
    if function != "sync" or deck not in DECKS:
        raise KeyError((function, deck))
    return CHANNEL, FIRST_NOTE + deck - 1


def bindings_xml() -> str:
    """The <control> elements to add, as the Designer's Serato export writes them (10 copies each)."""
    surface = model.Surface("DJ MIDI Studio")
    for index, deck in enumerate(DECKS):
        control = surface.add("pad", index, 0)
        channel, note = trigger("sync", deck)
        surface.learn(control, model.NOTE, channel, note)
        control.set_function("normal", deck, model.Function("sync"))
    result = serato_export.export(surface)
    assert not result.skipped, result.skipped
    xml = result.xml()
    return xml[xml.index("\n") + 1 : xml.rindex("</midi>")]


def has_presses(preset_xml: str) -> bool:
    return f'channel="{CHANNEL}" event_type="Note On" control="{FIRST_NOTE}"' in preset_xml


def with_presses(preset_xml: str) -> str:
    """``preset_xml`` with the app's triggers added before its closing tag; already there, unchanged."""
    if has_presses(preset_xml):
        return preset_xml
    end = preset_xml.rindex("</midi>")
    return preset_xml[:end] + bindings_xml() + preset_xml[end:]


def copy_name(preset: str) -> str:
    return preset if preset.endswith(SUFFIX) else preset + SUFFIX


def write_copy(folder: Path, preset: str) -> Path:
    """Writes ``<preset> + DJ MIDI Studio.xml`` next to the DJ's preset, which stays untouched."""
    source = folder / f"{preset}.xml"
    target = folder / f"{copy_name(preset)}.xml"
    target.write_text(with_presses(source.read_text(encoding="utf-8")), encoding="utf-8")
    return target


def _features(controller: str) -> list:
    """The controller's features; a sync set named after a port ("XDJ-XZ (2)", seen 2026-12-27) is matched to
    its catalog controller, and one no profile knows has none (it never crashes the startup check)."""
    from djmidi import catalog

    for name in (controller, *(match.controller.name for match in catalog.detect_controller(controller))):
        try:
            return list(features_for(name))
        except ValueError:
            continue
    return []


def serato_presses(controller: str, messages: Iterable[tuple[str, int, int, int]]) -> list[tuple[int, int, int]]:
    """The presses of a sync set (event type, channel 1-16, data1, data2) that Serato must make itself, as
    (channel, note, velocity) to send on the virtual port: a press (velocity > 0) of a control named in
    `FUNCTIONS` on a deck. Releases and every other message are left to the controller."""
    by_input = {
        (feature.input.channel, feature.input.number): feature
        for feature in _features(controller)
        if feature.input is not None and feature.input.kind == "NOTE" and not feature.shift and feature.deck
    }
    presses = []
    for event_type, channel, data1, data2 in messages:
        if event_type != "Note On" or data2 <= 0:
            continue
        feature = by_input.get((channel, data1))
        function = FUNCTIONS.get(feature.name) if feature is not None else None
        if function is None or feature.deck not in DECKS:
            continue
        out_channel, note = trigger(function, feature.deck)
        presses.append((out_channel, note, 127))
    return presses
