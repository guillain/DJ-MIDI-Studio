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
from djmidi.atelier.features import CC, PITCH_BEND, Feature, FeatureInput, features_for
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

_TYPES = {CC: model.CC, PITCH_BEND: model.PITCH_BEND}
_KINDS = {"pad": "pad", "knob": "knob", "encoder": "encoder", "fader": "fader", "jog": "jog", "crossfader": "crossfader", "strip": "strip", "switch": "switch"}
ROW_COLUMNS = 8  # buttons per row of a section's matrix
DECK_NAME = QT_TRANSLATE_NOOP("SurfaceFromCatalog", "{section} · Deck {deck}")


def catalog_controls(controller: str) -> list[Feature]:
    """The controls a surface shows: plain layer, first pad bank, decks 1-2, one per message."""
    first_bank: dict[str, str] = {}
    seen: set[tuple[str, int, int]] = set()
    chosen = []
    for feature in features_for(controller):
        the_shift_button = short_name(feature).upper() == "SHIFT"  # SHIFT itself is a button of the plain layer
        if (feature.shift and not the_shift_button) or (feature.deck is not None and feature.deck > 2):
            continue
        if feature.bank is not None and feature.bank != first_bank.setdefault(feature.section, feature.bank):
            continue
        message = (feature.input.kind, feature.input.channel, feature.input.number)
        if message in seen:
            continue
        seen.add(message)
        chosen.append(feature)
    return chosen


def _extra(
    controller: str, section: str, name: str, kind: str, deck: int | None, channel: int, number: int, message: str = CC
) -> Feature:
    return Feature(
        id=f"extra.{section}.{name}@{channel}.{number}", controller=controller, section=section, name=name, kind=kind,
        deck=deck, shift=False, bank=None, input=FeatureInput(message, channel, number), led=None,
    )


def _continuous_kind(name: str) -> str:
    upper = name.upper()
    if "CUE (HEADPHONE)" in upper:  # CH CUE / MASTER CUE (Headphone): pressed, ON 127 / OFF 0
        return "button"
    if "ASSIGN" in upper or upper.startswith("FX ON/OFF"):  # set positions: A / THRU / B, an FX toggle's 3
        return "switch"
    if upper.startswith(("BROWSE", "ROTARY SELECTOR", "BEATS")):  # turned endlessly, one step a message
        return "encoder"
    if "CURVE" in upper:  # the crossfader's curve is a knob
        return "knob"
    if "CROSSFADER" in upper:
        return "crossfader"
    if "FADER" in upper or upper.startswith("TEMPO"):
        return "fader"
    if upper.startswith("ENCODER"):
        return "encoder"
    return "strip" if "STRIP" in upper or "NEEDLE SEARCH" in upper else "knob"


def extra_controls(controller: str) -> list[Feature]:
    """What the catalog leaves out but official documents give: the jogs (`gui.jog` tables) and the faders and
    knobs (`continuous_controls`, Pitch Bend faders included), decks 1-2, one message each (the coarse one of a
    fine/coarse pair)."""
    from djmidi import continuous_controls
    from djmidi.gui.jog import jog_turn_messages

    found = [_extra(controller, "JOG", "Jog wheel", "jog", deck, channel, number)
             for deck, channel, number in jog_turn_messages(controller)]
    rows = sorted(continuous_controls.table(controller).items())
    names_by_channel: dict[str, set[int]] = {}
    for (channel, _number), (_section, name) in rows:
        names_by_channel.setdefault(name, set()).add(channel)
    seen: set[tuple[int, str]] = set()
    for (channel, number), (section, name) in rows:
        if "(fine)" in name or (channel, name) in seen:  # one message per control (the coarse, the first)
            continue
        seen.add((channel, name))
        deck_match = re.search(r" · Deck (\d)$", name)
        deck = int(deck_match.group(1)) if deck_match else (channel if section == "DECK" else None)
        if deck is not None and deck > 2:
            continue
        label = f"{name} (ch {channel})" if deck is None and len(names_by_channel[name]) > 1 else name
        kind = continuous_controls.kind(controller, name) or _continuous_kind(name)
        found.append(_extra(controller, section, label, kind, deck, channel, number))
    for channel in (1, 2):  # faders sending Pitch Bend (the CMD Studio 4a's pitch faders), decks 1-2
        named = continuous_controls.pitch_bend_name(controller, channel)
        if named is not None:
            found.append(_extra(controller, named[0], named[1], "fader", channel, channel, 0, PITCH_BEND))
    return found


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
    controls would share a cell or the matrix would be too big. A wide area (a whole deck) is read with
    coarser lines until it fits."""
    for factor in (0.5, 1.0, 1.5, 2.0):
        columns = _lines([x + w / 2 for x, _y, w, _h in boxes], [factor * w for _x, _y, w, _h in boxes])
        rows = _lines([y + h / 2 for _x, y, _w, h in boxes], [factor * h for _x, _y, _w, h in boxes])
        cells = list(zip(columns, rows, strict=True))
        width, height = max(columns) + 1, max(rows) + 1
        if len(set(cells)) != len(cells):
            return None
        if width <= model.MAX_SIZE and height <= model.MAX_SIZE:
            return cells, width, height
    return None


def surface_from_controller(
    controller: str,
    name: str,
    translate: Translate = untranslated,
    positions: Callable[[Feature], Box | None] = lambda _feature: None,
) -> model.Surface:
    """A new surface with `controller`'s catalog controls and their messages, laid out as on the unit
    when `positions` knows where each one is on its photo."""
    groups: dict[tuple[str, int | None], list[Feature]] = {}
    chosen = catalog_controls(controller)
    taken = {(f.input.kind, f.input.channel, f.input.number) for f in chosen}
    chosen += [f for f in extra_controls(controller) if (f.input.kind, f.input.channel, f.input.number) not in taken]
    for feature in chosen:
        groups.setdefault((feature.section, feature.deck), []).append(feature)
    placed: dict[tuple[str, int | None], tuple[list[tuple[int, int]], int, int]] = {}
    tops: dict[tuple[str, int | None], tuple[float, float]] = {}
    for key, features in list(groups.items()):
        boxes = [positions(feature) for feature in features]
        seen_boxes: set[Box] = set()  # a long press shares its button's place: the first one takes it
        known = [i for i, box in enumerate(boxes) if box and not (box in seen_boxes or seen_boxes.add(box))]
        found = real_cells([boxes[i] for i in known]) if known else None  # type: ignore[misc]
        if found is None:
            continue
        cells, columns, rows = found
        # the controls the photo doesn't place yet go in a row of their own, under the others
        rest = [i for i in range(len(features)) if i not in known]
        extra_rows = math.ceil(len(rest) / max(columns, 1)) if rest else 0
        if rows + extra_rows > model.MAX_SIZE:
            continue
        groups[key] = [features[i] for i in known] + [features[i] for i in rest]
        cells = cells + [(n % columns, rows + n // columns) for n in range(len(rest))]
        placed[key] = (cells, columns, rows + extra_rows)
        tops[key] = (min(boxes[i][1] for i in known), min(boxes[i][0] for i in known))  # type: ignore[index]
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


def missing_controls(
    surface: model.Surface,
    translate: Translate = untranslated,
    positions: Callable[[Feature], Box | None] = lambda _feature: None,
) -> model.Surface | None:
    """What a surface made from the catalog lacks of what the catalog and documents give today (its
    controller's encoders added since, say): a surface holding only those matrices, else None."""
    if not surface.controller or surface.controller not in catalog.CONTROLLER_NAMES:
        return None
    have = {control.message() for control in surface.controls}
    full = surface_from_controller(surface.controller, surface.name, translate, positions)
    lacking = model.Surface(surface.name, controller=surface.controller)
    lacking.panels.clear()
    for panel in full.panels:
        controls = [c for c in full.controls if c.panel == panel.id and c.message() not in have]
        if controls:
            lacking.panels.append(panel)
            lacking.controls.extend(controls)
    return lacking if lacking.controls else None


def add_missing(surface: model.Surface, lacking: model.Surface, translate: Translate = untranslated) -> int:
    """Adds `lacking`'s matrices (`missing_controls`) under `surface`'s, controls kept as they are; how many."""
    added = 0
    for panel in lacking.panels:
        new = surface.add_panel(panel.columns, panel.rows, panel.name)
        new.x = panel.x
        for control in (c for c in lacking.controls if c.panel == panel.id):
            placed = surface.add(control.kind, control.column, control.row, translate, new.id)
            if placed is None:
                continue
            if placed.width > 1 or placed.height > 1:
                surface.resize_control(placed, 1, 1)
            surface.learn(placed, control.event_type, control.channel, control.number)
            placed.name = control.name
            added += 1
    return added


__all__ = [
    "DECK_NAME",
    "add_missing",
    "catalog_controls",
    "extra_controls",
    "missing_controls",
    "real_cells",
    "short_name",
    "surface_from_controller",
]
