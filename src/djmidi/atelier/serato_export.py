"""A Designer surface as a Serato DJ Pro MIDI mapping. Qt-free.

Every binding is a copy of a real one (`serato_templates`), with the deck and
slot of the surface: deck N is ``deck_id`` N-1, as the maintainer's Serato
5.1 learn shows. Each ``<control>`` is written `COPIES` times, the whole list
repeated, as Serato DJ Pro 5.1 saves its own files (the maintainer's
``iac-learn.xml`` and ``AUTO_SAVE.xml``: nine identical copies of every
trigger; Serato 4.0 files have ten).

Left out, and said in `ExportResult.skipped`:

- the SHIFT layer while no button has the function Modifier 1 (SHIFT): it is
  written as Serato 5.2 saved and played it (`serato_templates.SHIFT_5_2`), a
  ``<case>`` per layer testing ``modifier_1``;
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
from djmidi.atelier.serato_templates import APP, SHIFT_CONDITION, SHIFT_TAG, TEMPLATES
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated
from djmidi.model import Case, Condition, Control, MappingElement, MidiConfig, UserIO

COPIES = 9  # copies of each trigger in a file Serato DJ Pro 5.1 saved

_NO_SHIFT_BUTTON = QT_TRANSLATE_NOOP(
    "SeratoExport", "{function} on SHIFT: first give one button the function Modifier 1, it becomes SHIFT in Serato"
)
_WITH_SHIFT = QT_TRANSLATE_NOOP("SeratoExport", "{what} · with SHIFT held")
_CC = QT_TRANSLATE_NOOP(
    "SeratoExport", "{function}: this control sends a control change; the real Serato binding of it is a note"
)
_NEEDS_CC = QT_TRANSLATE_NOOP(
    "SeratoExport", "{function}: Serato binds it to a knob or fader (control change); this control sends a note"
)
_PITCH_BEND = QT_TRANSLATE_NOOP(
    "SeratoExport", "{function}: this control sends Pitch Bend; no real Serato file binds a function to it yet"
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


def _layer(
    control: model.SurfaceControl, layer: str, result: ExportResult, translate: Translate
) -> list[UserIO]:
    """The bindings of one layer of `control` (its first deck set), the rest said in `result`."""
    kept: int | None = None
    userios: list[UserIO] = []
    for deck in model.DECKS:
        function = control.function(layer, deck)
        if function is None:
            continue
        label = _label(function, translate)
        template = TEMPLATES.get(function.tag)
        if template is None:
            result.skipped.append((control.name, translate(_UNKNOWN).format(function=label)))
        elif control.event_type != template.event_type:
            why = (
                _PITCH_BEND
                if control.event_type == model.PITCH_BEND
                else _NEEDS_CC if template.event_type == model.CC else _CC
            )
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
            what = translate(_EXPORTED_AS_LEARNED if fixed else _EXPORTED).format(function=label, deck=deck)
            if layer == "shift":
                what = translate(_WITH_SHIFT).format(what=what)
            result.exported.append((control.name, what))
    return userios


def _shift_case(cmp_value: str, userios: list[UserIO]) -> Case:
    return Case([Condition(SHIFT_TAG, {**SHIFT_CONDITION, "cmp_value": cmp_value})], userios)


def has_shift_button(surface: model.Surface) -> bool:
    return any(
        (function := control.function("normal", deck)) is not None and function.tag == SHIFT_TAG
        for control in surface.controls
        if control.event_type == model.NOTE
        for deck in model.DECKS
    )


def export(surface: model.Surface, translate: Translate = untranslated) -> ExportResult:
    """The surface as a Serato mapping, and what was left out."""
    result = ExportResult(MidiConfig(app_version=APP))
    shift_button = has_shift_button(surface)
    order = {panel.id: index for index, panel in enumerate(surface.panels)}
    for control in sorted(surface.controls, key=lambda c: (order.get(c.panel, 0), c.row, c.column)):
        normal = _layer(control, "normal", result, translate)
        shifted: list[UserIO] = []
        if shift_button:
            shifted = _layer(control, "shift", result, translate)
        else:
            for deck in model.DECKS:
                if (function := control.function("shift", deck)) is not None:
                    label = _label(function, translate)
                    result.skipped.append((control.name, translate(_NO_SHIFT_BUTTON).format(function=label)))
        if not normal and not shifted:
            continue
        exported = Control(str(control.channel), control.event_type, str(control.number))
        if shifted:
            exported.cases = ([_shift_case("off", normal)] if normal else []) + [_shift_case("on", shifted)]
        else:
            exported.userios = normal
        result.config.controls.append(exported)
    once = result.config.controls
    result.config.controls = [copy.deepcopy(control) for _ in range(COPIES) for control in once]
    return result


__all__ = ["COPIES", "ExportResult", "export", "exportable", "has_shift_button"]
