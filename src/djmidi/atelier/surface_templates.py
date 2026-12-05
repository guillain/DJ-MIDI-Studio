"""Ready-made layouts for the Designer: matrices already filled (a deck, a pad grid, a mixer…) and whole
surfaces made of them. Qt-free.

A template is a *layout*: kinds, cells, sizes and names, plus the Serato functions the app knows from real
files (`function_names`: ``play``, ``cue``, ``sync``, ``load_track``, ``cue_point`` hot cues,
``pitch_slider``, ``effect_level_1_slot_parameter_1``) on the deck the DJ picks. No controller's MIDI is
claimed: every control gets the surface's next free message, to change or learn from the real controller.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from djmidi.atelier import surface as model
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated


@dataclass(frozen=True)
class Item:
    kind: str
    column: int
    row: int
    name: str = ""  # English, context "SurfaceTemplates"; "" = the kind's numbered name
    tag: str = ""  # a function_names tag set on the template's deck
    slot: int = 0
    width: int = 0  # 0 = the kind's usual size
    height: int = 0


@dataclass(frozen=True)
class MatrixTemplate:
    key: str
    name: str  # English, context "SurfaceTemplates"
    columns: int
    rows: int
    items: tuple[Item, ...] = ()
    per_deck: bool = True  # its name and functions follow a deck


@dataclass(frozen=True)
class SurfaceTemplate:
    key: str
    name: str
    description: str
    # (matrix key, deck, x, y) on the board, in steps
    layout: tuple[tuple[str, int, int, int], ...] = field(default_factory=tuple)



MATRICES: dict[str, MatrixTemplate] = {
    t.key: t
    for t in (
        MatrixTemplate(
            "deck", QT_TRANSLATE_NOOP("SurfaceTemplates", "Deck {deck}"), 4, 3,
            (
                Item("jog", 0, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "Jog")),
                Item("fader", 3, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "Tempo"), "pitch_slider", height=2),
                Item("button", 2, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "Load"), "load_track"),
                Item("button", 2, 1, QT_TRANSLATE_NOOP("SurfaceTemplates", "Sync"), "sync"),
                Item("button", 0, 2, QT_TRANSLATE_NOOP("SurfaceTemplates", "Cue"), "cue"),
                Item("button", 1, 2, QT_TRANSLATE_NOOP("SurfaceTemplates", "Play"), "play"),
                Item("button", 2, 2, QT_TRANSLATE_NOOP("SurfaceTemplates", "Shift"), "modifier_1"),  # SHIFT in Export for Serato
                Item("button", 3, 2, QT_TRANSLATE_NOOP("SurfaceTemplates", "Censor"), "censor"),
            ),
        ),
        MatrixTemplate(
            "pads", QT_TRANSLATE_NOOP("SurfaceTemplates", "Pads deck {deck}"), 4, 2,
            tuple(
                Item("pad", n % 4, n // 4, QT_TRANSLATE_NOOP("SurfaceTemplates", "Pad {number}"), "cue_point", n) for n in range(8)
            ),
        ),
        MatrixTemplate(
            "pads16", QT_TRANSLATE_NOOP("SurfaceTemplates", "Pad grid"), 4, 4,
            tuple(Item("pad", n % 4, n // 4, QT_TRANSLATE_NOOP("SurfaceTemplates", "Pad {number}")) for n in range(16)),
            per_deck=False,
        ),
        MatrixTemplate(
            "pads64", QT_TRANSLATE_NOOP("SurfaceTemplates", "Pad grid"), 8, 8,
            tuple(Item("pad", n % 8, n // 8, QT_TRANSLATE_NOOP("SurfaceTemplates", "Pad {number}")) for n in range(64)),
            per_deck=False,
        ),
        MatrixTemplate(
            "channel", QT_TRANSLATE_NOOP("SurfaceTemplates", "Channel {deck}"), 1, 5,
            (
                Item("knob", 0, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "Trim")),
                Item("knob", 0, 1, QT_TRANSLATE_NOOP("SurfaceTemplates", "High")),
                Item("knob", 0, 2, QT_TRANSLATE_NOOP("SurfaceTemplates", "Mid")),
                Item("knob", 0, 3, QT_TRANSLATE_NOOP("SurfaceTemplates", "Low")),
                Item("fader", 0, 4, QT_TRANSLATE_NOOP("SurfaceTemplates", "Volume"), width=1, height=1),
            ),
        ),
        MatrixTemplate(
            "crossfader", QT_TRANSLATE_NOOP("SurfaceTemplates", "Crossfader"), 2, 1,
            (Item("crossfader", 0, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "Crossfader")),),
            per_deck=False,
        ),
        MatrixTemplate(
            "fx", QT_TRANSLATE_NOOP("SurfaceTemplates", "FX unit"), 3, 2,
            (
                Item("knob", 0, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "FX 1 knob 1"), "effect_level_1_slot_parameter_1"),
                Item("knob", 1, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "FX knob 2")),
                Item("knob", 2, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "FX knob 3")),
                Item("button", 0, 1, QT_TRANSLATE_NOOP("SurfaceTemplates", "FX on 1")),
                Item("button", 1, 1, QT_TRANSLATE_NOOP("SurfaceTemplates", "FX on 2")),
                Item("button", 2, 1, QT_TRANSLATE_NOOP("SurfaceTemplates", "FX on 3")),
            ),
            per_deck=False,
        ),
        MatrixTemplate(
            "transport", QT_TRANSLATE_NOOP("SurfaceTemplates", "Transport deck {deck}"), 3, 1,
            (
                Item("button", 0, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "Cue"), "cue"),
                Item("button", 1, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "Play"), "play"),
                Item("button", 2, 0, QT_TRANSLATE_NOOP("SurfaceTemplates", "Sync"), "sync"),
            ),
        ),
    )
}


def width_steps(columns: int) -> int:
    """Board steps a matrix of `columns` takes across (the Designer: a step is half a cell)."""
    return 2 * columns + 1


def height_steps(rows: int) -> int:
    return 2 * rows + 2  # its title bar too


def _row(*parts: tuple[str, int]) -> tuple[tuple[str, int, int, int], ...]:
    """Matrices side by side from the left, one step apart."""
    placed, x = [], 0
    for key, deck in parts:
        placed.append((key, deck, x, 0))
        x += width_steps(MATRICES[key].columns) + 1
    return tuple(placed)


def _under(top: tuple[tuple[str, int, int, int], ...], *parts: tuple[str, int, int]) -> tuple:
    """Matrices placed under the first row, each at the x of a matrix above (index)."""
    y = max(height_steps(MATRICES[key].rows) for key, _deck, _x, _y in top) + 1
    return top + tuple((key, deck, top[index][2], y) for key, deck, index in parts)


def _rows(top: tuple[tuple[str, int, int, int], ...], bottom: tuple[tuple[str, int, int, int], ...]) -> tuple:
    """Two rows of matrices, each laid out by `_row`, the second under the first."""
    y = max(height_steps(MATRICES[key].rows) for key, _deck, _x, _y in top) + 1
    return top + tuple((key, deck, x, y) for key, deck, x, _y in bottom)


SURFACES: dict[str, SurfaceTemplate] = {
    t.key: t
    for t in (
        SurfaceTemplate(
            "two_decks",
            QT_TRANSLATE_NOOP("SurfaceTemplates", "2-deck controller"),
            QT_TRANSLATE_NOOP("SurfaceTemplates", "Two decks with their pads, a 2-channel mixer and a crossfader"),
            _under(
                _row(("deck", 1), ("channel", 1), ("channel", 2), ("deck", 2)),
                ("pads", 1, 0), ("crossfader", 0, 1), ("pads", 2, 3),
            ),
        ),
        SurfaceTemplate(
            "four_decks",
            QT_TRANSLATE_NOOP("SurfaceTemplates", "4-deck controller"),
            QT_TRANSLATE_NOOP("SurfaceTemplates", "Two sides of two decks each, four mixer channels and a crossfader"),
            _rows(
                _row(("deck", 1), ("channel", 3), ("channel", 1), ("channel", 2), ("channel", 4), ("deck", 2)),
                _row(("deck", 3), ("pads", 1), ("crossfader", 0), ("pads", 2), ("deck", 4)),
            ),
        ),
        SurfaceTemplate(
            "pad_controller",
            QT_TRANSLATE_NOOP("SurfaceTemplates", "Pad controller"),
            QT_TRANSLATE_NOOP("SurfaceTemplates", "A 4×4 pad grid with an FX unit"),
            _row(("pads16", 1), ("fx", 1)),
        ),
        SurfaceTemplate(
            "launchpad",
            QT_TRANSLATE_NOOP("SurfaceTemplates", "8×8 pad grid"),
            QT_TRANSLATE_NOOP("SurfaceTemplates", "A big grid of 64 pads"),
            _row(("pads64", 1),),
        ),
        SurfaceTemplate(
            "mixer",
            QT_TRANSLATE_NOOP("SurfaceTemplates", "2-channel mixer"),
            QT_TRANSLATE_NOOP("SurfaceTemplates", "Two channels, a crossfader and an FX unit"),
            _under(_row(("channel", 1), ("channel", 2), ("fx", 1)), ("crossfader", 0, 0)),
        ),
    )
}


def add_matrix(
    surface: model.Surface, key: str, deck: int = 1, x: int | None = None, y: int | None = None,
    translate: Translate = untranslated,
) -> model.Panel:
    """A filled matrix on `surface` (its functions on `deck`); placed at (x, y) steps, else under the others."""
    template = MATRICES[key]
    panel = surface.add_panel(template.columns, template.rows, translate(template.name).format(deck=deck))
    if x is not None and y is not None:
        panel.x, panel.y = x, y
    else:
        panel.x, panel.y = 0, max((p.y + height_steps(p.rows) + 1 for p in surface.panels if p is not panel), default=0)
    for number, item in enumerate(template.items, start=1):
        control = surface.add(item.kind, item.column, item.row, panel=panel.id)
        if item.width or item.height:
            surface.resize_control(control, item.width or control.width, item.height or control.height)
        if item.name:
            control.name = translate(item.name).format(number=number, deck=deck)
            if template.per_deck and "{deck}" not in item.name and item.kind != "pad":
                control.name += f" {deck}"
        if item.tag:
            control.set_function("normal", deck, model.Function(item.tag, item.slot))
    return panel


def surface_from_template(key: str, name: str, translate: Translate = untranslated) -> model.Surface:
    """A new surface laid out as the template `key`."""
    template = SURFACES[key]
    surface = model.Surface(name)
    for index, (matrix, deck, x, y) in enumerate(template.layout):
        add_matrix(surface, matrix, deck, x, y, translate)
        if index == 0:  # the default first matrix made way for the template's own
            surface.panels.pop(0)
    return surface


__all__ = ["MATRICES", "SURFACES", "Item", "MatrixTemplate", "SurfaceTemplate", "add_matrix", "surface_from_template"]
