"""A Designer surface as a Serato DJ Pro MIDI mapping. Qt-free.

Every binding is a copy of a real one (`serato_templates`), with the deck and
slot of the surface: deck N is ``deck_id`` N-1, as the maintainer's Serato
5.1 learn shows. Each ``<control>`` is written `COPIES` times, the whole list
repeated, as Serato DJ Pro 5.1 saves its own files (the maintainer's
``iac-learn.xml`` and ``AUTO_SAVE.xml``: nine identical copies of every
trigger; Serato 4.0 files have ten).

Left out, and said in `ExportResult.skipped`:

- the SHIFT layer: none of the real files shows how Serato saves one;
- a function on the other message type than its real binding (Play, hot cues… are
  notes; the effect knob is a control change, written as learned);
- a function with no real binding to copy;
- a second deck on the same control: no real file binds one message to two
  decks; the first deck set is kept.

The file is written only where the DJ chooses (default: the workspace's
Exports folder), never into Serato's own folder.
"""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from djmidi import function_names, parser
from djmidi.atelier import surface as model
from djmidi.atelier.serato_templates import APP, TEMPLATES
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated
from djmidi.model import Control, MappingElement, MidiConfig, UserIO

COPIES = 9  # copies of each trigger in a file Serato DJ Pro 5.1 saved

_SHIFT = QT_TRANSLATE_NOOP("SeratoExport", "{function} on SHIFT: no real Serato file shows how it saves a SHIFT layer yet")
_CC = QT_TRANSLATE_NOOP(
    "SeratoExport", "{function}: this control sends a control change; the real Serato binding of it is a note"
)
_NEEDS_CC = QT_TRANSLATE_NOOP(
    "SeratoExport", "{function}: Serato binds it to a knob or fader (control change); this control sends a note"
)
_UNKNOWN = QT_TRANSLATE_NOOP("SeratoExport", "{function}: no real Serato file binds this function yet")
_SECOND_DECK = QT_TRANSLATE_NOOP("SeratoExport", "{function} on deck {deck}: one deck per control; deck {kept} is kept")
_EXPORTED = QT_TRANSLATE_NOOP("SeratoExport", "{function} · deck {deck}")
_EXPORTED_AS_LEARNED = QT_TRANSLATE_NOOP("SeratoExport", "{function} · as Serato learned it")


@dataclass
class ExportResult:
    config: MidiConfig
    exported: list[tuple[str, str]] = field(default_factory=list)  # (control name, what)
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (control name, why)

    def xml(self) -> str:
        from djmidi import exporter

        return exporter.to_xml_string(self.config)


def exportable(tag: str) -> bool:
    return tag in TEMPLATES


def _element(xml_text: str, deck: int, slot: int, fixed: bool = False) -> MappingElement:
    element = parser._parse_mapping(ET.fromstring(xml_text))
    if fixed:
        return element
    element.deck_id = str(deck - 1)
    element.slot_id = str(slot)
    return element


def _label(function: model.Function, translate: Translate) -> str:
    slot = str(function.slot) if function.slot or function.tag == "cue_point" else None
    return function_names.function_label(function.tag, slot, translate)


def export(surface: model.Surface, translate: Translate = untranslated) -> ExportResult:
    """The surface as a Serato mapping, and what was left out."""
    result = ExportResult(MidiConfig(app_version=APP))
    for control in sorted(surface.controls, key=lambda c: (c.row, c.column)):
        kept: int | None = None
        for deck in model.DECKS:
            shifted = control.function("shift", deck)
            if shifted is not None:
                label = _label(shifted, translate)
                result.skipped.append((control.name, translate(_SHIFT).format(function=label)))
            function = control.function("normal", deck)
            if function is None:
                continue
            label = _label(function, translate)
            template = TEMPLATES.get(function.tag)
            if template is None:
                result.skipped.append((control.name, translate(_UNKNOWN).format(function=label)))
            elif control.event_type != template.event_type:
                why = _NEEDS_CC if template.event_type == model.CC else _CC
                result.skipped.append((control.name, translate(why).format(function=label)))
            elif kept is not None:
                why = translate(_SECOND_DECK).format(function=label, deck=deck, kept=kept)
                result.skipped.append((control.name, why))
            else:
                kept = deck
                fixed = template.fixed
                userios = [UserIO("click", [_element(template.click, deck, function.slot, fixed)])]
                if template.output:
                    userios.append(UserIO("output", [_element(template.output, deck, function.slot, fixed)]))
                result.config.controls.append(
                    Control(str(control.channel), template.event_type, str(control.number), userios=userios)
                )
                what = translate(_EXPORTED_AS_LEARNED if fixed else _EXPORTED).format(function=label, deck=deck)
                result.exported.append((control.name, what))
    once = result.config.controls
    result.config.controls = [copy.deepcopy(control) for _ in range(COPIES) for control in once]
    return result


__all__ = ["COPIES", "ExportResult", "export", "exportable"]
