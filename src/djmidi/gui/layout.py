"""Groups catalog entries into a schematic grid of physical controls per
controller, so the GUI can draw a clickable, non-photorealistic layout and
highlight which physical buttons are actually used in a loaded config.

This is a schematic, not a scaled replica of the real hardware: non-pad
controls are auto-flowed into rows per section, and pad grids use the real
physical row/column arrangement (4x4 on DDJ-XP2, 4x2 on XDJ-XZ)."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Literal

from djmidi import catalog
from djmidi.model import Control, MidiConfig

CellKey = tuple[str, str, str]  # (controller, section, label)
VisualKind = Literal["button", "pad", "knob", "fader", "jog"]

_SHIFT_SUFFIXES = (
    " (+SHIFT press)",
    " (+SHIFT)",
    " +SHIFT",
    " (long press)",
    " (direct button, +SHIFT)",
    " (direct button)",
    " (press twice)",
)

_PAD_NUM_RE = re.compile(r"(?:Pad|Performance Pad) (\d+)")

_COLS_PER_ROW = 4
# The plain card grid (a controller with no anchored layout -- today only
# profiles made in Controller Setup or installed from the profile library)
# is wider, so a profile with dozens of controls stays readable once fitted.
_GRID_COLS_PER_ROW = 8


def _base_name(name: str) -> str:
    for suffix in _SHIFT_SUFFIXES:
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def cell_key(hit: catalog.ControlInfo) -> CellKey:
    """The layout cell a catalog hit belongs to: all pad-modes of one physical pad
    collapse to one cell, and a button collapses with its +SHIFT/long-press variants."""
    if hit.section == "PAD":
        match = _PAD_NUM_RE.search(hit.name)
        label = f"Pad {match.group(1)}" if match else hit.name
    else:
        label = _base_name(hit.name)
    return (hit.controller, hit.section, label)


_REVERSE_LOOKUP_CACHE: dict[str, dict[CellKey, list[catalog.ControlInfo]]] = {}
_ALL_CHANNELS = tuple(str(n) for n in range(1, 17))
_ALL_KINDS: tuple[catalog.NoteOrCC, ...] = ("NOTE", "CC")
_ALL_DATA1 = tuple(str(n) for n in range(128))


def clear_reverse_lookup_cache() -> None:
    """Invalidate every controller's cached reverse lookup. Call whenever the
    catalog registry changes at runtime (see
    MainWindow._on_controller_applied) -- a controller's static entries or
    pad_lookup formula may have just been replaced."""
    _REVERSE_LOOKUP_CACHE.clear()


def reverse_lookup(controller: str) -> dict[CellKey, list[catalog.ControlInfo]]:
    """Every real ControlInfo variant that collapses to each layout cell for
    this controller -- the inverse of catalog.lookup(), needed to turn a
    clicked emulator cell back into a raw MIDI trigger (gui/controller_emulator.py).

    Static entries are a direct scan. Pad-bank entries (bespoke pad_lookup
    formulas, e.g. ddj_1000.py's mode/pad note math) have no stored inverse
    anywhere, so their bounded domain (16 channels x 2 kinds x 128 data1
    values, <=4096 calls) is brute-force enumerated and re-run through
    pad_lookup -- this works for any bespoke formula, including future
    community-submitted ones (see catalog/codegen.py), without hand-inverting
    each one. Enumeration order (channel, then kind, then ascending data1)
    means the lowest-numbered pad-mode bank for a given pad is always first
    in its cell's list -- a deterministic, documented default."""
    cached = _REVERSE_LOOKUP_CACHE.get(controller)
    if cached is not None:
        return cached
    definition = catalog.get_definition(controller)
    index: dict[CellKey, list[catalog.ControlInfo]] = {}
    for entry in definition.static_entries:
        index.setdefault(cell_key(entry), []).append(entry)
    if definition.pad_lookup is not None:
        for channel in _ALL_CHANNELS:
            for kind in _ALL_KINDS:
                for data1 in _ALL_DATA1:
                    hit = definition.pad_lookup(channel, kind, data1)
                    if hit is not None:
                        index.setdefault(cell_key(hit), []).append(hit)
    _REVERSE_LOOKUP_CACHE[controller] = index
    return index


def visual_kind_for(section: str, name: str) -> VisualKind:
    """Infer a DJ-oriented control shape from catalog vocabulary.

    This is deliberately presentation-only: MIDI mappings remain entirely
    defined by the catalog/XML. Unknown controls safely fall back to buttons.
    """
    if section.upper() == "PAD" or _PAD_NUM_RE.search(name):
        return "pad"
    lowered = name.casefold()
    if "jog" in lowered or "wheel" in lowered or "rotary" in lowered:
        return "jog"
    if any(
        word in lowered
        for word in ("fader", "volume", "level", "crossfader", "master level", "booth")
    ):
        return "fader"
    if any(
        word in lowered
        for word in (
            "trim",
            "gain",
            "eq",
            "filter",
            "frequency",
            "parameter",
            "effect",
            "color",
            "sound color",
            "mix",
        )
    ):
        return "knob"
    return "button"


_DISPLAY_CONTROLS: dict[str, tuple[tuple[str, VisualKind], ...]] = {
    "XDJ-XZ": (
        ("Channel 1 Trim", "knob"),
        ("Channel 1 EQ High", "knob"),
        ("Channel 1 EQ Mid", "knob"),
        ("Channel 1 EQ Low", "knob"),
        ("Channel 1 Volume", "fader"),
        ("Channel 2 Trim", "knob"),
        ("Channel 2 EQ High", "knob"),
        ("Channel 2 EQ Mid", "knob"),
        ("Channel 2 EQ Low", "knob"),
        ("Channel 2 Volume", "fader"),
        ("Master Level", "knob"),
        ("Booth Level", "knob"),
        ("Crossfader", "fader"),
    ),
    "DDJ-XP2": (
        ("Slide FX 1", "fader"),
        ("Slide FX 2", "fader"),
        ("Effect 1 Depth", "knob"),
        ("Effect 2 Depth", "knob"),
        ("Effect 3 Depth", "knob"),
    ),
}


_PRO_LAYOUTS: dict[str, dict[str, tuple[int, int]]] = {
    # (column, row) anchors for each physical zone. Still a schematic, but the
    # anchors echo each device's real topology and leave a clear vertical gap
    # between vertically-adjacent zones so the framed zone panels (drawn in
    # gui/layout_view.py) never overlap.
    #
    # XDJ-XZ — wide 2-deck standalone: performance pads over the transport on
    # the left, the mixer strip beside them, the FX bank far right.
    "XDJ-XZ": {
        "PAD": (4, 1),
        "DECK": (4, 5),
        "MIXER": (9, 5),
        "EFFECT": (14, 1),
    },
    # DDJ-XP2 — compact pad controller: pad-mode buttons beside the 4x4 pad
    # grid, transport below, FX to the left, browse/other/MIDI-out along the
    # bottom.
    "DDJ-XP2": {
        "PAD": (4, 1),
        "PAD MODE": (10, 1),
        "EFFECT": (0, 6),
        "DECK": (4, 6),
        "OTHER": (0, 9),
        "BROWSE": (5, 9),
        "MIDI-OUT": (10, 9),
    },
}


@dataclass(frozen=True)
class LayoutCell:
    key: CellKey
    label: str
    section: str
    row: int
    col: int
    visual_kind: VisualKind = "button"


def build_layout(controller: str) -> list[LayoutCell]:
    definition = catalog.get_definition(controller)
    entries = definition.static_entries

    labels: dict[CellKey, str] = {}
    order: list[CellKey] = []
    for entry in entries:
        # cell_key, as live hits use: a static PAD-section entry (a JSON
        # profile's "Pad 3 (HotCue)") groups onto its pad like a pad bank does.
        key = cell_key(entry)
        if key not in labels:
            labels[key] = key[2]
            order.append(key)

    section_order = list(definition.section_order)

    def rank(key: CellKey) -> tuple[int, int, int]:
        try:
            section_rank = section_order.index(key[1])
        except ValueError:
            section_rank = len(section_order)
        # Static pads (a JSON profile's) in pad order, not first-seen order.
        pad = _PAD_NUM_RE.fullmatch(key[2]) if key[1] == "PAD" else None
        return (section_rank, int(pad.group(1)) if pad else 0, order.index(key))

    cells: list[LayoutCell] = []

    # Pads first: they're what a real Serato config maps almost exclusively
    # (see the empirical finding in CLAUDE.md), so lead with the section
    # that's actually populated instead of burying it under rows of unused
    # DECK/EFFECT/BROWSE reference cells.
    pad_cols = definition.pad_columns
    for n in range(1, definition.pad_count + 1):
        r, c = divmod(n - 1, pad_cols)
        key = (controller, "PAD", f"Pad {n}")
        cells.append(LayoutCell(key, f"Pad {n}", "PAD", r, c, "pad"))
    row = -(-definition.pad_count // pad_cols) if definition.pad_count else 0  # ceil division
    col = 0
    current_section: str | None = None

    for key in sorted(order, key=rank):
        section = key[1]
        if section != current_section:
            if current_section is not None:
                row += 1
            current_section = section
            col = 0
        cells.append(LayoutCell(key, labels[key], section, row, col, visual_kind_for(section, labels[key])))
        col += 1
        if col >= _GRID_COLS_PER_ROW:
            col = 0
            row += 1

    # Continuous controls are intentionally not part of the discrete MIDI
    # catalog yet, but they still deserve a visual place in a DJ layout. These
    # display-only cells make the mixer legible without pretending they have a
    # mapping; their key can never resolve to a catalog hit by accident.
    display_controls = _DISPLAY_CONTROLS.get(controller, ())
    if display_controls:
        row += 1
        col = 0
        for label, kind in display_controls:
            key = (controller, "MIXER", label)
            cells.append(LayoutCell(key, label, "MIXER", row, col, kind))
            col += 1
            if col >= _COLS_PER_ROW:
                col = 0
                row += 1

    anchors = _PRO_LAYOUTS.get(controller)
    if not anchors:
        return cells

    positioned: list[LayoutCell] = []
    section_indexes: dict[str, int] = {}
    for cell in cells:
        anchor = anchors.get(cell.section)
        if anchor is None:
            positioned.append(cell)
            continue
        index = section_indexes.get(cell.section, 0)
        section_indexes[cell.section] = index + 1
        if cell.section == "PAD":
            # Preserve the physical pad matrix while moving the whole bank.
            relative_row, relative_col = cell.row, cell.col
        else:
            relative_row, relative_col = divmod(index, _COLS_PER_ROW)
        positioned.append(
            replace(
                cell,
                row=anchor[1] + relative_row,
                col=anchor[0] + relative_col,
            )
        )
    return positioned


_COMBINED_LABEL_RE = re.compile(r"^(?P<prefix>.+ )(?P<numbers>\d+(?:/\d+)+)$")
_RIGHT_GRID_SUFFIX = RIGHT_SUFFIX = " (R)"


def _geometry_label_alternatives(label: str) -> tuple[str, ...]:
    """The individual real-trigger name(s) a gui/geometry.py marker label
    stands for -- the inverse of that module's own combination scheme, kept
    here (not imported from geometry.py) to avoid a layout<->geometry
    circular import. A "Pad 3 (R)" right-pad-grid marker collapses to the
    same base name as its left counterpart (see the docstring on
    cell_key_for_geometry_label below); a combined "PAD MODE 1/5" or
    "LOAD DECK 1/3" marker expands to each individual name it answers to."""
    base = label.removesuffix(_RIGHT_GRID_SUFFIX)
    match = _COMBINED_LABEL_RE.match(base)
    if match is None:
        return (base,)
    prefix = match.group("prefix")
    return tuple(f"{prefix}{n}" for n in match.group("numbers").split("/"))


# A handful of gui/geometry.py labels don't textually match the schematic
# label build_layout() would produce for the same physical control (the two
# modules' naming evolved independently) -- an explicit, narrow alias table
# rather than fuzzy matching. DDJ-XP2's "FX LEVEL" geometry marker only
# records the left SLIDE FX slider (see geometry.py's module docstring's
# "only the left copy's coordinates are recorded" note), which
# _DISPLAY_CONTROLS calls "Slide FX 1".
_LABEL_ALIASES: dict[tuple[str, str], str] = {
    ("DDJ-XP2", "FX LEVEL"): "Slide FX 1",
}

_LABEL_TO_KEY_CACHE: dict[str, dict[str, CellKey]] = {}


def _label_to_key_map(controller: str) -> dict[str, CellKey]:
    cached = _LABEL_TO_KEY_CACHE.get(controller)
    if cached is None:
        cached = {cell.label: cell.key for cell in build_layout(controller)}
        _LABEL_TO_KEY_CACHE[controller] = cached
    return cached


def clear_label_to_key_cache() -> None:
    """Invalidate the geometry-label -> CellKey cache -- call alongside
    clear_reverse_lookup_cache() wherever the catalog registry changes."""
    _LABEL_TO_KEY_CACHE.clear()


def cell_key_for_geometry_label(controller: str, geometry_label: str) -> CellKey | None:
    """Maps a gui/geometry.CONTROL_GEOMETRY marker label (e.g. "Pad 3 (R)",
    "PAD MODE 1/5", "SHIFT") to the schematic CellKey build_layout() already
    uses for that same physical control, so the real-position layout view
    (gui/layout_view.py) can drive selection/click/usage-highlighting
    through the exact same machinery as the classic card grid.

    A right-pad-grid label ("Pad 3 (R)") resolves to the *same* CellKey as
    its left counterpart ("Pad 3") -- a known simplification (both markers
    currently share one usage/selection state) documented in
    gui/geometry.py's module docstring and the project's
    control-layout-geometry memory; splitting them is real follow-up work,
    not a bug here. A combined label ("PAD MODE 1/5") resolves to its
    *first* alternative's CellKey ("PAD MODE 1") -- also a disclosed
    simplification, not a full merge of both triggers' usage data.

    Returns None if no cell in build_layout() carries a matching label,
    even after _LABEL_ALIASES (e.g. geometry's continuous "Jog wheel"/
    "Tempo" display-only markers, which have no discrete catalog entry at
    all) -- the caller should render such a marker as decorative/non-clickable."""
    primary = _geometry_label_alternatives(geometry_label)[0]
    alias = _LABEL_ALIASES.get((controller, primary))
    return _label_to_key_map(controller).get(alias if alias is not None else primary)


# Mirrors geometry.py's own _RIGHT_GRID_DECKS (duplicated, not imported --
# geometry.py already imports FROM this module, so the reverse would be a
# circular import). Which decks land on the physically distinct right pad
# grid/tray; any deck not listed (or any controller not listed) has no
# right-side split modeled.
#
# This copy had drifted out of sync with geometry.py's (missing DDJ-1000,
# DDJ-FLX10, Numark Mixtrack Pro FX, and DDJ-REV1, all of which had already
# gained a real right pad grid there) -- found and re-synced in the
# issue-#118 ("layout" session) pass. The schematic/emulator PAD-section
# side filtering (hit_matches_side, resolve_side_aware_variant, this
# module's other _RIGHT_GRID_DECKS reads below) had silently been treating
# those four controllers as having no right-side split at all. Re-sync both
# tables together if either one changes.
_RIGHT_GRID_DECKS: dict[str, frozenset[int]] = {
    "DDJ-XP2": frozenset({2, 4}),
    "XDJ-XZ": frozenset({2, 4}),
    "DDJ-1000": frozenset({2, 4}),
    "DDJ-FLX10": frozenset({2, 4}),
    "DDJ-REV1": frozenset({2, 4}),
    "Numark Mixtrack Pro FX": frozenset({2}),
    "Numark Mixtrack (Pro) 3": frozenset({2}),
    # issue #338 -- keep in sync with geometry.py's copy.
    "DDJ-FLX4": frozenset({2}),
    "DDJ-800": frozenset({2, 4}),
    # issue #339 (keep in sync with geometry.py's copy).
    "DDJ-REV5": frozenset({2, 4}),
    "Hercules DJControl Inpulse 500": frozenset({2}),
}
_DECK_NUM_RE = re.compile(r"^Deck (\d+)")

# Sections whose entries bundle more than one physical control's channel
# into a *single* catalog entry, unlike PAD (where pad_lookup already
# produces a separate ControlInfo per deck): DDJ-XP2's DECK-section buttons
# (BEAT SYNC, QUANTIZE, ...) and PAD MODE buttons each have one entry whose
# `channels` tuple spans all 4 decks at once (_DECK_CH = ("1", "2", "3",
# "4") in catalog/ddj_xp2.py -- channel string == deck number by
# convention, confirmed by that module's own "1-4 = DECK 1-4" comment;
# XDJ-XZ's DECK section follows the identical convention). DDJ-XP2's
# EFFECT section (EFFECT 1/2/3, TOUCH STRIP HOLD) bundles the *same* way
# but along a different axis -- Slide FX chain, not deck -- via _FX_CH =
# ("5", "6"): channel "5" is the left Slide FX 1's copy of the button,
# "6" the right Slide FX 2's copy. Per-(controller, section) rather than
# a single deck-number set, because the "right side" channel isn't always
# a deck number and isn't always the same value across sections (nor does
# every controller/section combination bundle at all -- XDJ-XZ's EFFECT
# section uses a single, unbundled channel, so it has no entry here).
_RIGHT_SIDE_CHANNELS: dict[str, dict[str, frozenset[str]]] = {
    "DDJ-XP2": {
        "DECK": frozenset({"2", "4"}),
        "PAD MODE": frozenset({"2", "4"}),
        "EFFECT": frozenset({"6"}),
    },
    "XDJ-XZ": {
        "DECK": frozenset({"2", "4"}),
    },
    # One channel per deck (their catalogs' _DECK_CHANNELS = 1-4), the right deck printed 2/4 (as their
    # right pad grids in _RIGHT_GRID_DECKS): without these, a deck 2/4 press lit the left button on the photo.
    "DDJ-REV1": {"DECK": frozenset({"2", "4"})},
    "DDJ-1000": {"DECK": frozenset({"2", "4"})},
    "DDJ-FLX10": {"DECK": frozenset({"2", "4"})},
    "DDJ-REV5": {"DECK": frozenset({"2", "4"}), "MIXER": frozenset({"2", "4"})},
    # Hercules' sheet: deck 2 buttons on channel 3, their SHIFT layer on 6 (deck 1: 2 and 5).
    "Hercules DJControl Inpulse 500": {"DECK": frozenset({"3", "6"}), "PAD MODE": frozenset({"3"})},
    # issue #338: one entry per button spans both decks' channels; the
    # mixer's CH CUE / HEADPHONES CUE pair splits the same way.
    "DDJ-FLX4": {
        "DECK": frozenset({"2"}),
        "MIXER": frozenset({"2"}),
    },
    # Deck buttons and hot cues on channel 1/2, FX1/FX2 on channel 3/4.
    "DDJ-S1": {
        "DECK": frozenset({"2"}),
        "HOT CUE": frozenset({"2"}),
        "EFFECT": frozenset({"4"}),
    },
    "DDJ-800": {
        "DECK": frozenset({"2", "4"}),
        "MIXER": frozenset({"2", "4"}),
    },
    # issue #372: deck buttons on channel 1/2, the loop section on 5/6.
    # deck buttons on channel 2 (deck 1) / 3 (deck 2)
    "Numark Mixtrack (Pro) 3": {"DECK": frozenset({"3"})},
    "Numark Mixtrack Pro FX": {
        "DECK": frozenset({"2"}),
        "LOOP": frozenset({"6"}),
        "PAD MODE": frozenset({"6"}),
    },
}


def hit_matches_side(controller: str, section: str, hit: catalog.ControlInfo, right_side: bool) -> bool:
    """Whether `hit` (a real catalog entry already known to belong to a
    given schematic cell) sits on the physical side `right_side` names --
    True unconditionally for any (controller, section) with no side split
    modeled at all, so callers can apply this filter unconditionally
    without special-casing the common case. Two independent ways a hit can carry
    side information, mirroring resolve_side_aware_variant()'s own two
    branches: a PAD hit's *name* embeds "Deck N" (pad_lookup produces a
    separate ControlInfo per deck); a DECK/PAD MODE/EFFECT hit's *channels*
    tuple spans every side's copy in one shared entry (see
    _RIGHT_SIDE_CHANNELS's own docstring) -- side membership there means
    at least one of its channels belongs to the requested side."""
    if section == "PAD":
        right_decks = _RIGHT_GRID_DECKS.get(controller)
        if not right_decks:
            return True
        match = _DECK_NUM_RE.match(hit.name)
        if match is None:
            return True  # can't tell which deck -- keep it rather than drop it
        return (int(match.group(1)) in right_decks) == right_side
    right_channels = _RIGHT_SIDE_CHANNELS.get(controller, {}).get(section)
    if not right_channels:
        return True
    return any((ch in right_channels) == right_side for ch in hit.channels)


def is_definitively_right_side(controller: str, section: str, hit: catalog.ControlInfo) -> bool:
    """Unlike hit_matches_side() (a permissive filter that defaults to
    True -- "keep this candidate" -- whenever nothing is known about a
    side split), this is a strict yes/no used only to decide whether to
    suffix a *presentation* key: False for a controller/section with no
    side split modeled at all, or for a hit whose deck/channel doesn't
    identify a side, so a no-split hit is never mistakenly labeled
    "right"."""
    if section == "PAD":
        right_decks = _RIGHT_GRID_DECKS.get(controller)
        if not right_decks:
            return False
        match = _DECK_NUM_RE.match(hit.name)
        return match is not None and int(match.group(1)) in right_decks
    right_channels = _RIGHT_SIDE_CHANNELS.get(controller, {}).get(section)
    if not right_channels:
        return False
    return any(ch in right_channels for ch in hit.channels)


def presentation_key_for_hit(hit: catalog.ControlInfo) -> CellKey:
    """The inverse of resolve_side_aware_variant(): given a real catalog
    hit, the presentation CellKey identifying which physical side it's on
    -- the merged schematic key (cell_key(hit)) suffixed " (R)" when the
    hit definitively belongs to the right physical side (per
    is_definitively_right_side()), or the plain merged key for anything
    else (a left-side hit, or any controller/section with no side split
    modeled).

    Lets a caller resolving a *real* trigger back to a schematic cell (the
    reverse direction from a click) emit the same side-aware key
    real_position_markers()/EmulatorLayoutView use for click/flash/
    selection identity, instead of the merged key both physical sides
    would otherwise collide on -- e.g. MainWindow._update_layout_selection
    highlighting only the marker matching the selected control's actual
    deck, not both left and right markers at once."""
    key = cell_key(hit)
    if is_definitively_right_side(hit.controller, hit.section, hit):
        return (key[0], key[1], f"{key[2]}{_RIGHT_GRID_SUFFIX}")
    return key


def find_controls_for_cell(config: MidiConfig, key: CellKey) -> list[Control]:
    """Every real Control in `config` mapped to the schematic cell `key`
    names, narrowed to key's physical side when it has one (a "(R)"
    presentation-key suffix) -- the cross-tab-navigation equivalent of
    resolve_side_aware_variant(), used by
    MainWindow._on_layout_cell_activated so clicking a right-side
    real-position marker (DDJ-XP2/XDJ-XZ decks 2/4) doesn't jump to
    whatever control happens to share the left side's merged cell instead.

    A right-side key with nothing mapped on that specific side returns an
    empty list even when the left side *is* mapped -- there is genuinely
    no control in this file using that physical control, which is exactly
    what the caller should report, not a fallback to the other side.

    Implemented as a straight presentation_key_for_hit() comparison rather
    than re-deriving the merged key + side check by hand -- `key` here is
    always an already-resolved schematic CellKey (from a real-position
    marker or a classic-grid cell), never a raw geometry label, so there's
    no combined-label ("PAD MODE 1/5") form to unpack the way
    cell_key_for_geometry_label() has to."""
    matches: list[Control] = []
    for control in config.controls:
        for hit in catalog.lookup(control.channel, control.event_type, control.control):
            if presentation_key_for_hit(hit) == key:
                matches.append(control)
                break
    return matches


def is_side_split_section(controller: str, section: str) -> bool:
    """Whether (controller, section) has a modeled left/right physical
    split at all -- PAD via _RIGHT_GRID_DECKS, or any other section listed
    in _RIGHT_SIDE_CHANNELS. Lets a caller (ControllerLayoutView's usage
    aggregation) tell "this key's label has no ' (R)' suffix because it's
    the *left* half of a split cell" apart from "this key's label has no
    suffix because the section was never split in the first place" --
    the two need different treatment (filter to left-side decks only, vs.
    keep every deck as before)."""
    if section == "PAD":
        return controller in _RIGHT_GRID_DECKS
    return section in _RIGHT_SIDE_CHANNELS.get(controller, {})


def right_side_usage_deck_ids(controller: str) -> frozenset[str] | None:
    """_RIGHT_GRID_DECKS's 1-indexed catalog deck numbers (e.g. {2, 4}),
    translated to the 0-indexed deck_id strings a loaded config's own
    MappingElement.deck_id attribute uses (e.g. {"1", "3"}) -- the two
    numbering conventions are confirmed to differ by exactly one via the
    real fixture (catalog "Deck 1" pad hits pair with deck_id="0" mapping
    elements). None when the controller has no side split modeled, so a
    caller can tell "no split" apart from "split, but this deck_id isn't
    on either confirmed side" (which can't happen today, but isn't the
    same question)."""
    right_decks = _RIGHT_GRID_DECKS.get(controller)
    if right_decks is None:
        return None
    return frozenset(str(deck - 1) for deck in right_decks)


def resolve_side_aware_variant(
    controller: str,
    key: CellKey,
    prefer_token: str | None = None,
    prefer_shift: bool = False,
) -> catalog.ControlInfo | None:
    """Like reverse_lookup(controller).get(base_key) + pick_default_variant(),
    but first strips a real-position " (R)" suffix from the key's label
    (see geometry.py's "Right pad grid" docstring) and narrows the result
    down to the matching physical side: for a PAD cell, by filtering the
    candidate variants via _RIGHT_GRID_DECKS; for any other cell whose
    (controller, section) has an entry in _RIGHT_SIDE_CHANNELS, by
    narrowing the resolved entry's own multi-channel `channels` tuple down
    to one channel via that table.

    Exists because a right-side marker's *presentation* key (e.g.
    `(controller, "PAD", "Pad 3 (R)")`, `(controller, "DECK", "BEAT
    SYNC (R)")`, or `(controller, "EFFECT", "TOUCH STRIP HOLD (R)")` --
    used by the Controller Emulator to keep the two physical clusters'
    flash/click state independent, see gui/controller_emulator.py and
    layout_view.real_position_markers()) is deliberately NOT a real
    schematic CellKey `reverse_lookup()` knows about; without this
    filtering step, resolving it would either find nothing, or (for PAD)
    silently fall back to the *left* grid's deck (1/3), or (for a bundled
    section) return the single shared entry unnarrowed, whose `channels`
    spans every side at once -- meaning a live send would fire on every
    side simultaneously and dry-run resolution would always check the
    left side's mapping, regardless of which physical cluster was actually
    clicked. Confirmed by the maintainer first for pads ("pressing a
    button on one deck also activates the second deck"), then again after
    the pad fix shipped, for the PAD MODE buttons ("tous les modes pad ont
    le même problème (mirroring deck 1 et 2)"), then again for DDJ-XP2's
    TOUCH STRIP HOLD/EFFECT buttons and XDJ-XZ's Tempo fader -- the same
    root cause recurring section by section as each was exercised in turn.
    A combined label ("PAD MODE 1/5") resolves via its first alternative,
    same as cell_key_for_geometry_label(); a plain key with no suffix
    (unaffected by this fix -- classic-grid cells, or any
    non-real-position caller) behaves exactly as reverse_lookup() +
    pick_default_variant() already did.

    ``prefer_token`` / ``prefer_shift`` are threaded straight to
    pick_default_variant() -- the Controller Emulator's pad-mode-page and
    SHIFT-held state (gui/pad_mode.py, phase 5)."""
    controller_name, section, label = key
    right_side = label.endswith(_RIGHT_GRID_SUFFIX)
    base_label = label.removesuffix(_RIGHT_GRID_SUFFIX) if right_side else label
    primary = _geometry_label_alternatives(base_label)[0]
    variants = reverse_lookup(controller_name).get((controller_name, section, primary))
    if not variants:
        return None
    if section == "PAD" and controller_name in _RIGHT_GRID_DECKS:
        filtered = [
            variant for variant in variants if hit_matches_side(controller_name, section, variant, right_side)
        ]
        if filtered:
            variants = filtered
    entry = pick_default_variant(variants, prefer_token, prefer_shift)
    right_channels = _RIGHT_SIDE_CHANNELS.get(controller_name, {}).get(section)
    if right_channels and len(entry.channels) > 1:
        side_channels = tuple(ch for ch in entry.channels if (ch in right_channels) == right_side)
        if side_channels:
            entry = replace(entry, channels=(side_channels[0],))
    return entry


_AMBIGUOUS_TRIGGER_MARKERS = ("shift", "long press", "press twice", "direct button")
# "Deck 1 Pad 3 (PAD MODE 5)" / "Deck 3 Performance Pad 4 (EXTENSION1 mode) +SHIFT"
# -> "(PAD MODE 5)" / "(EXTENSION1 mode)": the bank a pad variant belongs to,
# the same substring gui/pad_mode.py feeds pick_default_variant() as a token.
PAD_BANK_RE = re.compile(r"Pad \d+ (\([^()]*\))")


def name_without_bank(entry: catalog.ControlInfo) -> str:
    """A variant's name minus its pad bank ("(KEY SHIFT, PAGE 1)"), so the
    bank's own wording never reads as a SHIFT / long-press qualifier."""
    if entry.section != "PAD":
        return entry.name
    match = PAD_BANK_RE.search(entry.name)
    return entry.name.replace(match.group(1), "") if match else entry.name


def is_shift_variant(entry: catalog.ControlInfo) -> bool:
    """Whether a variant is a SHIFT one -- ignoring the bank's own name,
    since DDJ-1000/FLX10/800 have a "KEY SHIFT" pad mode whose plain
    variants are not SHIFT ones (issues #280, #288). The one rule shared by
    pick_default_variant(), gui/cheat_sheet.py and gui/layer_map.py."""
    return "shift" in name_without_bank(entry).casefold()


def is_plain_variant(entry: catalog.ControlInfo) -> bool:
    """Whether a variant carries no SHIFT / long-press / press-twice /
    direct-button qualifier, its pad bank's own name aside."""
    lowered = name_without_bank(entry).casefold()
    return not any(marker in lowered for marker in _AMBIGUOUS_TRIGGER_MARKERS)


def pick_default_variant(
    variants: list[catalog.ControlInfo],
    prefer_token: str | None = None,
    prefer_shift: bool = False,
) -> catalog.ControlInfo:
    """Given every raw ControlInfo variant reverse_lookup() collapsed into one
    CellKey (SHIFT vs. plain, or a 16-pad-mode bank), pick one fixed,
    documented default to actually act on -- neither the live-send click
    path nor an emulator instance with no state set tracks which variant
    the user "means", so the base rule is: prefer a variant whose name
    carries no SHIFT/long-press qualifier; among pad-mode-bank variants
    (which carry no such qualifier at all), take the first one found, which
    is reverse_lookup()'s lowest-numbered mode by construction.

    ``prefer_token`` (case-insensitive substring, e.g. ``"(HOT CUE mode)"``)
    narrows the field to variants whose name contains it *before* applying
    the rule above -- the Controller Emulator passes the token for the
    pad-mode page the user last selected in that instance (gui/pad_mode.py,
    phase 5). Ignored when no variant matches, so an unknown/stale token
    just falls back to the plain default.

    ``prefer_shift`` inverts the base rule: return the first variant whose
    name carries a SHIFT qualifier (still respecting ``prefer_token``; a pad
    bank's own name, e.g. DDJ-1000's "(KEY SHIFT, PAGE 1)", never counts --
    see is_shift_variant(), issue #288) --
    the emulator passes it while its SHIFT-held state is on (phase 5).
    Ignored when no variant is a SHIFT one (a cell with no SHIFT variant
    resolves the same held or not).

    Shared by gui/controller_emulator.py (dry-run resolution) and
    gui/live_send.py (the real-MIDI-send path for ControllerLayoutView and
    ControllerImageView) -- one resolution rule for "what does clicking
    this ambiguous cell actually mean", not two independently-drifting ones."""
    if prefer_token:
        token = prefer_token.casefold()
        scoped = [v for v in variants if token in v.name.casefold()]
        if scoped:
            variants = scoped
    if prefer_shift:
        shifted = [v for v in variants if is_shift_variant(v)]
        if shifted:
            return shifted[0]
    for variant in variants:
        if is_plain_variant(variant):
            return variant
    return variants[0]
