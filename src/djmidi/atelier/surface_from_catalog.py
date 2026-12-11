"""A Designer surface made from a controller of the catalog. Qt-free.

Each control of the catalog profile (official docs or real captures) is placed
with the exact message it sends: one matrix per section and deck, decks side by
side. When the controller's photo positions are known (`positions`), each matrix
copies the real rows and columns of its buttons (and the matrices follow the
unit from top to bottom); otherwise the pads take the controller's own grid. Only what the profile knows: the
plain layer (a SHIFT variant is the same button), the first pad bank (the pads
are the same in every mode), decks 1 and 2 (decks 3 and 4 are layers on their
buttons). No function is set: the profile says what the control sends, not what
the DJ software does with it.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable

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


Box = tuple[float, float, float, float]  # x, y, width, height: fractions of the controller's photo


def _lines(centres: list[float], sizes: list[float]) -> list[int]:
    """The row (or column) index of each centre: a new line where the gap passes half a control's size."""
    order = sorted(range(len(centres)), key=lambda i: centres[i])
    step = 0.5 * min(sizes) if sizes else 0.0
    index, line, last = [0] * len(centres), -1, None
    for i in order:
        if last is None or centres[i] - last > step:
            line += 1
        index[i], last = line, centres[i]
    return index


def real_cells(boxes: list[Box]) -> tuple[list[tuple[int, int]], int, int] | None:
    """(column, row) of each control as on the unit, with the matrix's columns and rows; None when two
    controls would share a cell or the matrix would be too big."""
    columns = _lines([x + w / 2 for x, _y, w, _h in boxes], [w for _x, _y, w, _h in boxes])
    rows = _lines([y + h / 2 for _x, y, _w, h in boxes], [h for _x, _y, _w, h in boxes])
    cells = list(zip(columns, rows, strict=True))
    width, height = max(columns) + 1, max(rows) + 1
    if len(set(cells)) != len(cells) or width > model.MAX_SIZE or height > model.MAX_SIZE:
        return None
    return cells, width, height


def surface_from_controller(
    controller: str,
    name: str,
    translate: Translate = untranslated,
    positions: Callable[[Feature], Box | None] = lambda _feature: None,
) -> model.Surface:
    """A new surface with `controller`'s catalog controls and their messages, laid out as on the unit
    when `positions` knows where each one is on its photo."""
    groups: dict[tuple[str, int | None], list[Feature]] = {}
    for feature in catalog_controls(controller):
        groups.setdefault((feature.section, feature.deck), []).append(feature)
    placed: dict[tuple[str, int | None], tuple[list[tuple[int, int]], int, int]] = {}
    tops: dict[tuple[str, int | None], tuple[float, float]] = {}
    for key, features in groups.items():
        boxes = [positions(feature) for feature in features]
        if all(boxes):
            found = real_cells(boxes)  # type: ignore[arg-type]
            if found is not None:
                placed[key] = found
                tops[key] = (min(b[1] for b in boxes), min(b[0] for b in boxes))  # type: ignore[index]
    if len(placed) == len(groups):  # the unit from top to bottom, left to right
        groups = dict(sorted(groups.items(), key=lambda item: tops[item[0]]))
    pad_columns = max(1, catalog.get_definition(controller).pad_columns)
    surface = model.Surface(name, controller=controller)
    default = surface.panels[0]
    y = 0
    row_section, row_height, x = None, 0, 0
    for (section, deck), features in groups.items():
        real = placed.get((section, deck))
        if real is not None:
            cells, columns, rows = real
        else:
            columns = pad_columns if all(f.kind == "pad" for f in features) else min(ROW_COLUMNS, len(features))
            columns = min(columns, model.MAX_SIZE)
            rows = min(model.MAX_SIZE, math.ceil(len(features) / columns))
            cells = [(index % columns, index // columns) for index in range(columns * rows)]
        title = translate(DECK_NAME).format(section=section, deck=deck) if deck is not None else section
        panel = surface.add_panel(columns, rows, title)
        if section != row_section:  # a new section starts a new row of matrices
            y += row_height
            row_section, row_height, x = section, 0, 0
        panel.x, panel.y = x, y
        x += panel.width + model.GAP_UNITS
        row_height = max(row_height, panel.height + model.GAP_UNITS)
        for feature, (column, row) in zip(features, cells, strict=False):
            control = surface.add(_KINDS.get(feature.kind, "button"), column, row, translate, panel.id)
            if control.width > 1 or control.height > 1:  # one cell each: the next control takes the one beside
                surface.resize_control(control, 1, 1)
            surface.learn(control, _TYPES.get(feature.input.kind, model.NOTE), feature.input.channel, feature.input.number)
            control.name = short_name(feature)
    if len(surface.panels) > 1:
        surface.panels.remove(default)
    return surface


__all__ = ["DECK_NAME", "catalog_controls", "real_cells", "short_name", "surface_from_controller"]
