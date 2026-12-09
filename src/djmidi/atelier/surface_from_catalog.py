"""A Designer surface made from a controller of the catalog. Qt-free.

Each control of the catalog profile (official docs or real captures) is placed
with the exact message it sends: one matrix per section and deck, decks side by
side, the pads in the controller's own grid. Only what the profile knows: the
plain layer (a SHIFT variant is the same button), the first pad bank (the pads
are the same in every mode), decks 1 and 2 (decks 3 and 4 are layers on their
buttons). No function is set: the profile says what the control sends, not what
the DJ software does with it.
"""

from __future__ import annotations

import math
import re

from djmidi import catalog
from djmidi.atelier import surface as model
from djmidi.atelier.features import CC, Feature, features_for
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

_TYPES = {CC: model.CC}
_KINDS = {"pad": "pad", "knob": "knob", "fader": "fader", "jog": "jog"}
ROW_COLUMNS = 8  # buttons per row of a section's matrix
DECK_NAME = QT_TRANSLATE_NOOP("SurfaceFromCatalog", "{section} · Deck {deck}")


def catalog_controls(controller: str) -> list[Feature]:
    """The controls a surface shows: plain layer, first pad bank, decks 1-2, one per message."""
    first_bank: dict[str, str] = {}
    seen: set[tuple[str, int, int]] = set()
    chosen = []
    for feature in features_for(controller):
        if feature.shift or (feature.deck is not None and feature.deck > 2):
            continue
        if feature.bank is not None and feature.bank != first_bank.setdefault(feature.section, feature.bank):
            continue
        message = (feature.input.kind, feature.input.channel, feature.input.number)
        if message in seen:
            continue
        seen.add(message)
        chosen.append(feature)
    return chosen


def short_name(feature: Feature) -> str:
    """"Pad 3" for "Deck 1 Pad 3 (PAD MODE 1)": the matrix already says the deck."""
    name = re.sub(r"^Deck \d+ ", "", feature.name)
    return re.sub(r" \(PAD MODE \d+\)$", "", name)


def surface_from_controller(controller: str, name: str, translate: Translate = untranslated) -> model.Surface:
    """A new surface with `controller`'s catalog controls and their messages."""
    groups: dict[tuple[str, int | None], list[Feature]] = {}
    for feature in catalog_controls(controller):
        groups.setdefault((feature.section, feature.deck), []).append(feature)
    pad_columns = max(1, catalog.get_definition(controller).pad_columns)
    surface = model.Surface(name)
    default = surface.panels[0]
    y = 0
    row_section, row_height, x = None, 0, 0
    for (section, deck), features in groups.items():
        columns = pad_columns if all(f.kind == "pad" for f in features) else min(ROW_COLUMNS, len(features))
        columns = min(columns, model.MAX_SIZE)
        rows = min(model.MAX_SIZE, math.ceil(len(features) / columns))
        title = translate(DECK_NAME).format(section=section, deck=deck) if deck is not None else section
        panel = surface.add_panel(columns, rows, title)
        if section != row_section:  # a new section starts a new row of matrices
            y += row_height
            row_section, row_height, x = section, 0, 0
        panel.x, panel.y = x, y
        x += panel.width + model.GAP_UNITS
        row_height = max(row_height, panel.height + model.GAP_UNITS)
        for index, feature in enumerate(features[: columns * rows]):
            control = surface.add(
                _KINDS.get(feature.kind, "button"), index % columns, index // columns, translate, panel.id
            )
            if control.width > 1 or control.height > 1:  # one cell each: the next control takes the one beside
                surface.resize_control(control, 1, 1)
            surface.learn(control, _TYPES.get(feature.input.kind, model.NOTE), feature.input.channel, feature.input.number)
            control.name = short_name(feature)
    if len(surface.panels) > 1:
        surface.panels.remove(default)
    return surface


__all__ = ["DECK_NAME", "catalog_controls", "short_name", "surface_from_controller"]
