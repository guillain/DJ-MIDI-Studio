"""A Designer surface read from a Serato DJ Pro MIDI mapping. Qt-free.

The other direction of `serato_export`: each distinct trigger of the file
(its ten or nine copies count once) becomes a control on the grid, in file
order, with the exact message, and each ``click`` binding becomes the
control's function on its deck (``deck_id`` N = deck N+1, as the
maintainer's Serato 5.1 learn shows) and slot. Names come from the catalog
when every controller that sends the message agrees on it.

Left out, and said in the result: bindings inside a ``<case>`` (the meaning
of a file's modifiers is not known), a second binding on the same deck, a
deck outside 1-4 and message types other than notes and control changes.
Nothing is written to the file read.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from djmidi import catalog
from djmidi.atelier import surface as model
from djmidi.atelier.surface_from_set import kind_for, short_name
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated
from djmidi.model import MidiConfig, iter_bindings

_LAYER = QT_TRANSLATE_NOOP("SeratoImport", "{count} bindings in a layer (case): not read yet")
_SAME_DECK = QT_TRANSLATE_NOOP("SeratoImport", "{tag} on deck {deck}: a second function on that deck, the first is kept")
_BAD_DECK = QT_TRANSLATE_NOOP("SeratoImport", "{tag}: deck_id {deck_id} is not deck 1 to 4")
_TYPE = QT_TRANSLATE_NOOP("SeratoImport", "{type}: only notes and control changes are drawn")
_FULL = QT_TRANSLATE_NOOP("SeratoImport", "{count} more controls than the surface can hold")
MAX_ROWS = 16  # 128 controls at most


@dataclass
class ImportResult:
    surface: model.Surface
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (control, why)


def _name(event_type: str, channel: str, number: str) -> str:
    """The catalog's name when every match agrees, else the message."""
    names = {f"{hit.section} · {hit.name}" for hit in catalog.lookup(channel, event_type, number)}
    if len(names) == 1:
        return short_name(f"{names.pop()} · ch {channel}")
    kind = "Note" if event_type == model.NOTE else "CC"
    return f"{kind} {number} · ch {channel}"


def surface_from_config(config: MidiConfig, name: str, translate: Translate = untranslated) -> ImportResult:
    firsts = {}
    for control in config.controls:
        firsts.setdefault((control.channel, control.event_type, control.control), control)
    result = ImportResult(model.Surface(name))
    triggers = []
    for (channel, event_type, number), control in firsts.items():
        if event_type not in (model.NOTE, model.CC):
            result.skipped.append((f"{event_type} {number} · ch {channel}", translate(_TYPE).format(type=event_type)))
            continue
        triggers.append((channel, event_type, number, control))
    capacity = model.COLUMNS * MAX_ROWS
    if len(triggers) > capacity:
        result.skipped.append(("", translate(_FULL).format(count=len(triggers) - capacity)))
        triggers = triggers[:capacity]
    surface = result.surface
    surface.rows = max(model.ROWS, math.ceil(len(triggers) / model.COLUMNS))
    for index, (channel, event_type, number, control) in enumerate(triggers):
        label = _name(event_type, channel, number)
        placed = surface.add(kind_for(event_type, label), index % model.COLUMNS, index // model.COLUMNS, translate)
        surface.learn(placed, event_type, int(channel), int(number))
        placed.name = label
        in_cases = 0
        for userio, case in iter_bindings(control):
            if userio.event != "click":
                continue
            if case is not None:
                in_cases += len(userio.mappings)
                continue
            for element in userio.mappings:
                deck_id = element.deck_id or "0"
                if not deck_id.isdigit() or not 0 <= int(deck_id) < len(model.DECKS):
                    result.skipped.append((label, translate(_BAD_DECK).format(tag=element.tag, deck_id=deck_id)))
                    continue
                deck = int(deck_id) + 1
                if placed.function("normal", deck) is not None:
                    result.skipped.append((label, translate(_SAME_DECK).format(tag=element.tag, deck=deck)))
                    continue
                slot = int(element.slot_id) if (element.slot_id or "").isdigit() else 0
                placed.set_function("normal", deck, model.Function(element.tag, slot))
        if in_cases:
            result.skipped.append((label, translate(_LAYER).format(count=in_cases)))
    return result


__all__ = ["ImportResult", "surface_from_config"]
