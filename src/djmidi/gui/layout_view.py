from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QGraphicsEllipseItem,
    QGraphicsLineItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog
from djmidi.gui import controller_image_view, help_texts, simple_mode
from djmidi.gui import geometry as geometry_mod
from djmidi.gui import jog as jog_mod
from djmidi.gui import layout as layout_mod
from djmidi.gui.deferred_rebuild import DeferredRebuild
from djmidi.gui.help_button import help_button
from djmidi.gui.layer_toggles import LayerToggles
from djmidi.gui.layout import CellKey
from djmidi.gui.live_send import LiveSendControl
from djmidi.gui.theme import colors as theme_colors
from djmidi.gui.theme import current_mode as current_theme_mode
from djmidi.gui.theme import signals as theme_signals

_KEY_ROLE = 0
# The VisualKind ("knob"/"fader"/"jog"/"button"/"pad") a glyph item was
# drawn as, set by draw_control_glyph() on every sub-item alongside
# _KEY_ROLE -- lets a caller (the Controller Emulator's drag-to-set
# gesture, phase 3) tell a continuous control apart from a discrete one
# without re-deriving visual_kind_for()/_DISPLAY_CONTROLS itself.
_KIND_ROLE = 1


@dataclass(frozen=True)
class LayoutMetrics:
    """Per-controller schematic proportions.

    Still a schematic, not a scaled replica — but a DDJ-XP2 (a compact,
    pad-dominant battle controller) and an XDJ-XZ (a wide 2-deck standalone
    with a big central mixer) should not render as the same uniform grid of
    identical boxes. Only the pixel geometry changes here; the (row, col)
    grid from ``layout.build_layout`` is untouched.
    """

    cell_w: int = 170
    half_h: int = 44
    margin: int = 6
    pad_glyph: int = 30
    button_glyph: int = 28
    knob_glyph: int = 32
    jog_glyph: int = 32
    fader_glyph_h: int = 32
    label_x: int = 42

    @property
    def cell_h(self) -> int:
        return self.half_h * 2


_DEFAULT_METRICS = LayoutMetrics()
_METRICS: dict[str, LayoutMetrics] = {
    # Compact and pad-forward: narrower cells, tighter gaps, chunky battle pads.
    "DDJ-XP2": LayoutMetrics(
        cell_w=158,
        half_h=42,
        margin=5,
        pad_glyph=34,
        button_glyph=26,
        knob_glyph=30,
        jog_glyph=30,
        fader_glyph_h=30,
        label_x=46,
    ),
    # Wide, airy 2-deck standalone: roomy cells, taller mixer faders and jogs,
    # slimmer performance pads.
    "XDJ-XZ": LayoutMetrics(
        cell_w=198,
        half_h=46,
        margin=9,
        pad_glyph=26,
        button_glyph=28,
        knob_glyph=34,
        jog_glyph=36,
        fader_glyph_h=40,
        label_x=44,
    ),
}


def metrics_for(controller: str) -> LayoutMetrics:
    return _METRICS.get(controller, _DEFAULT_METRICS)


# Reuse controller_image_view's own CONTROLLERS_DIR (it already handles the
# PyInstaller-frozen-app case via sys._MEIPASS) rather than recomputing the
# same path resolution here -- a second, independent implementation of
# "find the repo/bundle root" is exactly the kind of thing that quietly
# drifts out of sync (an earlier version of this code did, using the wrong
# number of .parents[] hops and always falling back to _DEFAULT_CANVAS).
_DEFAULT_CANVAS = (1200, 800)
_REFERENCE_SIZE_CACHE: dict[str, tuple[int, int]] = {}
_REFERENCE_PIXMAP_CACHE: dict[str, QPixmap | None] = {}


def reference_pixmap(controller: str) -> QPixmap | None:
    """The controller's real reference photo (the same asset the Controller
    Images tab shows) as a QPixmap, or None when the controller declares no
    image or the file is missing. Cached; the one pixmap backs both
    _reference_canvas_size() below and the optional photo backdrop
    ControllerLayoutView / EmulatorLayoutView draw behind their
    real-position markers. Needs a QApplication, like any QPixmap."""
    if controller in _REFERENCE_PIXMAP_CACHE:
        return _REFERENCE_PIXMAP_CACHE[controller]
    pixmap: QPixmap | None = None
    reference_image = catalog.get_definition(controller).reference_image
    if reference_image:
        path = Path(reference_image)
        if not path.is_absolute():
            path = controller_image_view.CONTROLLERS_DIR / reference_image
        if path.exists():
            loaded = QPixmap(str(path))
            if not loaded.isNull():
                pixmap = loaded
    _REFERENCE_PIXMAP_CACHE[controller] = pixmap
    return pixmap


def _reference_canvas_size(controller: str) -> tuple[int, int]:
    """The real photo's pixel dimensions for `controller`, used as the
    coordinate space for CONTROL_GEOMETRY's x/y/w/h fractions in the
    real-position layout mode -- matching controller_image_view.py's own
    fraction -> pixel math so a schematic marker lands where the photo
    overlay's marker would. Falls back to a fixed canvas if the reference
    image is missing (still renders something rather than crashing)."""
    cached = _REFERENCE_SIZE_CACHE.get(controller)
    if cached is not None:
        return cached
    pixmap = reference_pixmap(controller)
    size = (pixmap.width(), pixmap.height()) if pixmap is not None else _DEFAULT_CANVAS
    _REFERENCE_SIZE_CACHE[controller] = size
    return size


# Z-value for the real-photo backdrop -- well below every marker/glyph
# (which sit at the scene's default 0, some nudged to +1) so the schematic
# always draws on top of the photo, never behind it.
_PHOTO_Z = -100.0


def draw_reference_photo(scene: QGraphicsScene, controller: str) -> bool:
    """Add the controller's real reference photo as a backdrop behind a
    real-position schematic's markers, returning whether one was drawn
    (False when the controller declares no bundled/attached image). The
    marker rects real_position_markers() produces are already in this
    photo's own pixel space, so it drops in at (0, 0) with no scaling and
    the caller's existing setSceneRect(0, 0, canvas_w, canvas_h) still
    frames it exactly."""
    pixmap = reference_pixmap(controller)
    if pixmap is None:
        return False
    item = QGraphicsPixmapItem(pixmap)
    item.setZValue(_PHOTO_Z)
    scene.addItem(item)
    return True


_MIDI_PIXMAP_CACHE: dict[str, QPixmap | None] = {}


def midi_pixmap(controller: str) -> QPixmap | None:
    """The controller's photo with its MIDI callouts printed on it (the
    ``reference-midi.png`` sibling of its reference image), or None when it
    doesn't ship one. Cached like reference_pixmap()."""
    if controller in _MIDI_PIXMAP_CACHE:
        return _MIDI_PIXMAP_CACHE[controller]
    pixmap: QPixmap | None = None
    reference_image = catalog.get_definition(controller).reference_image
    clean, annotated = controller_image_view.image_variants(reference_image)
    if annotated is not None and annotated != clean and annotated.exists():
        loaded = QPixmap(str(annotated))
        if not loaded.isNull():
            pixmap = loaded
    _MIDI_PIXMAP_CACHE[controller] = pixmap
    return pixmap


def draw_midi_photo(scene: QGraphicsScene, controller: str) -> QPixmap | None:
    """Add the MIDI picture as the scene's only layer (the Layout markers
    don't line up with it, see gui/layer_toggles.py); returns it, so the
    caller can frame the scene to its own size."""
    pixmap = midi_pixmap(controller)
    if pixmap is not None:
        item = QGraphicsPixmapItem(pixmap)
        item.setZValue(_PHOTO_Z)
        scene.addItem(item)
    return pixmap

# Real-position mode's *own* supplementary geometry for a controller's
# right-side mirrored cluster, for a controller/section where
# gui/geometry.CONTROL_GEOMETRY can't carry the right-side copy itself.
#
# DDJ-XP2's right-side DECK/PAD MODE/EFFECT cluster and XDJ-XZ's right-tray
# transport+PAD MODE cluster both *used* to live only here, on the theory
# that a same-named "BEAT SYNC (R)"/"PLAY/PAUSE (R)" entry in
# geometry.CONTROL_GEOMETRY would collide with the left one in
# geometry._reverse_index and break its live flash on Controller Images.
# That theory didn't hold up: the reverse index is keyed by the label text
# itself, so a distinctly-*named* "... (R)" entry never collides with its
# unsuffixed left counterpart -- confirmed while fixing the issue-#118
# ("layout" session) geometry pass, where both controllers' right clusters
# moved into geometry.CONTROL_GEOMETRY directly instead (also fixing
# Controller Images, which this table never covered -- only the
# schematic/emulator read it). Keeping both tables populated for the same
# buttons made real_position_markers() double-count them (two overlapping
# markers with the same " (R)" label) -- confirmed for DDJ-XP2 by a failing
# test and, on inspection, already silently true for XDJ-XZ too, since its
# CONTROL_GEOMETRY right-tray entries had existed since v0.47.88 alongside
# this table's own copies. Both controllers' entries were removed here once
# their geometry.CONTROL_GEOMETRY counterparts existed, leaving this table
# empty -- kept only as an extension point for a hypothetical future
# controller whose right-side cluster can't be expressed as ordinary
# "X (R)" geometry.CONTROL_GEOMETRY labels.
_RIGHT_MIRROR_GEOMETRY: dict[str, dict[str, geometry_mod.ControlGeometry]] = {}


@dataclass(frozen=True)
class RealPositionMarker:
    """One real-position marker: a resolved CellKey, its true rect in the
    reference photo's own pixel space, and enough presentation data (shape,
    resting color, glyph kind) to draw it -- the single source of truth
    shared by ControllerLayoutView's real-position mode (this module) and
    the Controller Emulator's EmulatorLayoutView (gui/controller_emulator.py),
    so a controller's schematic reads identically in both places rather
    than two independently-drifting layouts (the maintainer explicitly
    asked for this parity after the two initially diverged)."""

    key: CellKey
    label: str
    rect: QRectF
    shape: geometry_mod.Shape
    color: str
    visual_kind: layout_mod.VisualKind


def real_position_markers(controller: str) -> list[RealPositionMarker]:
    """Every real-position marker for `controller` -- empty for a controller
    with no gui/geometry.CONTROL_GEOMETRY entries, which is exactly the
    signal callers use to fall back to the classic uniform card grid
    instead. Combines CONTROL_GEOMETRY with this module's own
    _RIGHT_MIRROR_GEOMETRY (see its docstring for why that table exists
    separately) and resolves each label to a schematic CellKey via
    layout.cell_key_for_geometry_label().

    A _RIGHT_MIRROR_GEOMETRY entry whose resolved cell falls in a section
    layout._RIGHT_SIDE_CHANNELS lists for this controller (DECK/PAD MODE --
    DDJ-XP2's second physical DECK+PAD MODE cluster, XDJ-XZ's right-tray
    transport; DDJ-XP2's EFFECT -- its second Slide FX chain's EFFECT
    1/2/3 + TOUCH STRIP HOLD buttons) gets its *displayed* label suffixed
    " (R)", even though its resolved `key` stays the same merged CellKey as
    the left cluster's. This mirrors exactly how a right-pad-grid label
    already carries the suffix directly in CONTROL_GEOMETRY (e.g. "Pad 3
    (R)"): callers that split click/flash identity on that suffix
    (gui/controller_emulator.py, gui/controller_image_view.py) and
    layout.resolve_side_aware_variant() (which narrows such an entry's
    multi-channel `channels` down to one side) then treat the two physical
    clusters independently for free, without this function needing to know
    anything about resolution itself.

    A mirror entry with NO resolved cell at all (a continuous, display-only
    control with no catalog entry, e.g. XDJ-XZ's right-tray "Tempo"/"Jog
    wheel") gets a *fully* distinct key too, not just a distinct label --
    unlike DECK/PAD MODE/EFFECT, there is no real shared trigger for the
    two sides to keep routing back to, so nothing is lost by giving each
    side its own independent `("DISPLAY", ...)` key; the alternative (both
    sides sharing one key) would make dragging the right Tempo fader also
    move the left one's glyph in EmulatorLayoutView, and vice versa -- the
    same class of bug as the click-through cases, just for a drag instead
    of a click. Any other EFFECT/MIXER-section mirror entry (e.g. XDJ-XZ
    has none; a future controller's Slide FX-style fader would be
    display-only too) is left unsuffixed -- it already resolves to its own
    distinct cell (e.g. "Slide FX 2" is a real cell in its own right, not a
    merged duplicate of "Slide FX 1"), so there is nothing to disambiguate."""
    geometry_entries = geometry_mod.CONTROL_GEOMETRY.get(controller)
    if not geometry_entries:
        return []
    canvas_w, canvas_h = _reference_canvas_size(controller)
    cells_by_key = {cell.key: cell for cell in layout_mod.build_layout(controller)}
    markers: list[RealPositionMarker] = []
    all_entries = itertools.chain(
        ((label, geom, False) for label, geom in geometry_entries.items()),
        ((label, geom, True) for label, geom in _RIGHT_MIRROR_GEOMETRY.get(controller, {}).items()),
    )
    for label, geom, is_mirror in all_entries:
        key = layout_mod.cell_key_for_geometry_label(controller, label)
        display_label = label
        if key is None:
            # No real trigger to share -- give a mirror entry its own fully
            # independent DISPLAY key (see the docstring above).
            display_label = f"{label}{layout_mod._RIGHT_GRID_SUFFIX}" if is_mirror else label
            key = (controller, "DISPLAY", display_label)
        elif is_mirror and key[1] in layout_mod._RIGHT_SIDE_CHANNELS.get(controller, {}):
            display_label = f"{label}{layout_mod._RIGHT_GRID_SUFFIX}"
        rect = QRectF(geom.x * canvas_w, geom.y * canvas_h, geom.w * canvas_w, geom.h * canvas_h)
        # A MIXER/display cell's kind comes from _DISPLAY_CONTROLS (e.g.
        # "Slide FX 2" is explicitly a fader), not the generic name-based
        # heuristic visual_kind_for() falls back to -- that heuristic
        # doesn't recognize "Slide FX 2" as a fader at all (no "fader"/
        # "level"/... substring), so it must come from the real LayoutCell
        # when one exists.
        resolved_cell = cells_by_key.get(key)
        visual_kind = (
            resolved_cell.visual_kind
            if resolved_cell is not None
            else layout_mod.visual_kind_for(key[1], key[2])
        )
        markers.append(RealPositionMarker(key, display_label, rect, geom.shape, geom.color, visual_kind))
    return markers


def glyph_size_for(metrics: LayoutMetrics, visual_kind: layout_mod.VisualKind) -> int:
    """The fixed glyph pixel size draw_control_glyph() will actually draw
    for `visual_kind`, so a caller centering that glyph inside a real
    geometry box (which is often a different size/aspect than the glyph
    itself) knows how big a footprint to center."""
    return {
        "pad": metrics.pad_glyph,
        "button": metrics.button_glyph,
        "knob": metrics.knob_glyph,
        "jog": metrics.jog_glyph,
        "fader": metrics.fader_glyph_h,
    }[visual_kind]


# cell key -> Serato deck number -> set of Serato function tags (mapping.tag)
# bound to that cell for that deck.
Usage = dict[CellKey, dict[str, set[str]]]
# cell key -> the other-controller cell key(s) that share at least one real
# (channel, event_type, control) trigger with it in the loaded config.
LinkedCells = dict[CellKey, set[CellKey]]

_SCENE_BRUSH = QBrush(QColor(13, 17, 25))  # the dark theme's canvas (see scene_colours)


def scene_colours() -> dict[str, QColor]:
    """The canvas around the controller (background, section zones, plain
    text) in the active theme: dark on dark, light on light. The cells and
    the photo keep their own colours, as on the hardware."""
    c = theme_colors()
    if current_theme_mode() == "dark":
        return {
            "background": QColor(13, 17, 25), "zone_fill": QColor(17, 23, 34), "zone_border": QColor(44, 58, 80),
            "zone_title": QColor("#6fe7d0"), "message": QColor("#c5d0df"), "frame": QColor(c["panel_border"]),
        }
    return {
        "background": QColor("#e9eef5"), "zone_fill": QColor(c["panel_bg"]), "zone_border": QColor(c["panel_border"]),
        "zone_title": QColor(c["title"]), "message": QColor(c["label_text"]), "frame": QColor(c["panel_border"]),
    }


def scene_view_stylesheet() -> str:
    colours = scene_colours()
    return (
        f"background: {colours['background'].name()}; border: 1px solid {colours['frame'].name()};"
        " border-radius: 8px;"
    )
_UNUSED_BRUSH = QBrush(QColor(29, 36, 49))
_EMPTY_HALF_BRUSH = QBrush(QColor(20, 26, 37))
_MULTI_DECK_BRUSH = QBrush(QColor(20, 91, 99))
_BORDER_PEN = QPen(QColor(65, 78, 98))
_DIVIDER_PEN = QPen(QColor(70, 83, 104))
_SELECTED_PEN = QPen(QColor(255, 61, 103))
_SELECTED_PEN.setWidth(3)
_HISTORY_PEN = QPen(QColor(142, 82, 98))
_HISTORY_PEN.setWidth(2)
_CONTROL_PEN = QPen(QColor(55, 65, 80))
_CONTROL_BRUSH = QBrush(QColor(215, 225, 238))
_PAD_BRUSH = QBrush(QColor(95, 125, 170))
_KNOB_BRUSH = QBrush(QColor(235, 190, 90))
_KNOB_RING_BRUSH = QBrush(QColor(47, 57, 73))
_FADER_PEN = QPen(QColor(55, 65, 80))
_FADER_PEN.setWidth(3)
_KNOB_MARKER_PEN = QPen(QColor(35, 38, 46))
_KNOB_MARKER_PEN.setWidth(2)
_FLASH_BRUSH = QBrush(QColor(255, 255, 255))
_FLASH_DURATION_MS = 220
# Persistent "toggled on" highlight for the Controller Emulator's phase 5
# toggle-state tracking (gui/output_state.py) -- distinct from both the
# transient white _FLASH_BRUSH (a 220ms press pulse) and _SELECTED_PEN
# (unrelated cross-tab selection, not used by the emulator at all): a warm
# amber border, evoking a lit hardware LED, that stays until the tracked
# state flips off again.
_ACTIVE_BORDER_PEN = QPen(QColor(255, 196, 60))
# Pressed on the controller: a thick amber outline only. The fill is kept for
# a light we've actually seen the DJ software send: a pad's light belongs to
# the software (Serato lights the DDJ-XP2's pads itself), not to the press.
_PRESSED_PEN = QPen(QColor(255, 196, 60), 3)
_ACTIVE_BORDER_PEN.setWidth(3)
_ACTIVE_FILL_ALPHA = 200
_MIDI_MAX = 127
_MIDI_DEFAULT = _MIDI_MAX // 2
_KNOB_MIN_ANGLE_DEG = -135.0
_KNOB_MAX_ANGLE_DEG = 135.0
# Degrees the jog notch turns per relative MIDI tick. Defined in gui/jog.py
# (a Qt-free module both this and controller_image_view import without a
# cycle); re-exported here under the name existing call sites already use.
_JOG_DEGREES_PER_TICK = jog_mod.DEGREES_PER_TICK


def _knob_angle_rad(value: int) -> float:
    """Angle (radians, clockwise from straight up) of a knob's marker for a
    7-bit MIDI value, sweeping a typical 270-degree rotary pot range."""
    clamped = max(0, min(_MIDI_MAX, value))
    angle_deg = _KNOB_MIN_ANGLE_DEG + (clamped / _MIDI_MAX) * (_KNOB_MAX_ANGLE_DEG - _KNOB_MIN_ANGLE_DEG)
    return math.radians(angle_deg)


def _fader_thumb_top(value: int, track_top: float, track_height: float, thumb_height: float) -> float:
    """Vertical position of a fader's thumb for a 7-bit MIDI value -- 0 at
    the bottom of the track, 127 at the top."""
    clamped = max(0, min(_MIDI_MAX, value))
    return track_top + (1 - clamped / _MIDI_MAX) * (track_height - thumb_height)

# One color per Serato deck number, so a glance at the layout shows which
# deck each physical control currently drives.
_DECK_BRUSHES = {
    "1": QBrush(QColor(35, 83, 132)),
    "2": QBrush(QColor(35, 102, 70)),
    "3": QBrush(QColor(126, 76, 30)),
    "4": QBrush(QColor(105, 58, 108)),
}
_DECK_FALLBACK_BRUSH = QBrush(QColor(70, 80, 98))


def _brush_for_decks(decks: set[str]) -> QBrush:
    if not decks:
        return _UNUSED_BRUSH
    if len(decks) > 1:
        return _MULTI_DECK_BRUSH
    (deck,) = decks
    return _DECK_BRUSHES.get(deck, _DECK_FALLBACK_BRUSH)


def _deck_sort_key(value: str) -> tuple[bool, int, str]:
    return (not value.isdigit(), int(value) if value.isdigit() else 0, value)


def _elide(text: str, max_len: int) -> str:
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


def _button_brush(label: str) -> QBrush:
    lowered = label.casefold()
    if "play" in lowered:
        return QBrush(QColor(53, 166, 113))
    if "cue" in lowered:
        return QBrush(QColor(207, 72, 91))
    if "sync" in lowered:
        return QBrush(QColor(51, 173, 190))
    if "shift" in lowered:
        return QBrush(QColor(132, 87, 196))
    if "effect" in lowered or "fx" in lowered:
        return QBrush(QColor(181, 77, 176))
    return _CONTROL_BRUSH


def draw_control_glyph(
    scene: QGraphicsScene,
    metrics: LayoutMetrics,
    x: float,
    y: float,
    visual_kind: layout_mod.VisualKind,
    key: CellKey,
    value: int | None,
    flashed: bool,
    jog_angle_deg: float | None = None,
) -> None:
    """Draw a compact DJ control glyph at (x, y) inside a layout half, sized
    by the given LayoutMetrics. Shared by ControllerLayoutView (the
    read-only By Channel/Deck/Controller schematic, via _draw_control_shape)
    and the interactive controller emulator (gui/controller_emulator.py), so
    both draw identical glyphs from one place.

    ``jog_angle_deg`` (jog glyphs only): an absolute notch angle in degrees,
    accumulated from live relative jog-turn MIDI (see ControllerLayoutView.
    spin_jog / gui/jog.py). When given, it drives the notch instead of the
    bounded ``value``->pot-sweep mapping the emulator's drag gesture uses."""
    m = metrics
    left = x + 8
    top = y + 8
    resolved_value = _MIDI_DEFAULT if value is None else value
    if visual_kind in ("pad", "button"):
        size = m.pad_glyph if visual_kind == "pad" else m.button_glyph
        shape = QGraphicsRectItem(QRectF(left, top, size, size))
        if flashed:
            shape.setBrush(_FLASH_BRUSH)
        else:
            shape.setBrush(_PAD_BRUSH if visual_kind == "pad" else _button_brush(key[2]))
        shape.setPen(_CONTROL_PEN)
    elif visual_kind == "knob":
        d = m.knob_glyph
        ring = QGraphicsEllipseItem(QRectF(left, top, d, d))
        ring.setBrush(_KNOB_RING_BRUSH)
        ring.setPen(_CONTROL_PEN)
        ring.setData(_KEY_ROLE, key)
        ring.setData(_KIND_ROLE, visual_kind)
        scene.addItem(ring)
        inset = d / 8
        shape = QGraphicsEllipseItem(QRectF(left + inset, top + inset, d - 2 * inset, d - 2 * inset))
        shape.setBrush(_KNOB_BRUSH)
        shape.setPen(_CONTROL_PEN)
        center_x, center_y = left + d / 2, top + d / 2
        radius = d / 2 - d / 6
        angle = _knob_angle_rad(resolved_value)
        tip_x = center_x + radius * math.sin(angle)
        tip_y = center_y - radius * math.cos(angle)
        marker = QGraphicsLineItem(QLineF(center_x, center_y, tip_x, tip_y))
        marker.setPen(_KNOB_MARKER_PEN)
        marker.setZValue(1)  # above the dial ellipse (`shape`, added after this in scene order)
        marker.setData(_KEY_ROLE, key)
        marker.setData(_KIND_ROLE, visual_kind)
        scene.addItem(marker)
    elif visual_kind == "jog":
        d = m.jog_glyph
        shape = QGraphicsEllipseItem(QRectF(left, top, d, d))
        shape.setBrush(_CONTROL_BRUSH)
        shape.setPen(_CONTROL_PEN)
        # A position notch, reusing the knob's own angle math -- real jog
        # wheels spin continuously with no absolute position, but the
        # Controller Emulator's drag-to-spin gesture (phase 3) still needs
        # *some* visible feedback that a drag did something, so `value`
        # here is read as "wherever the wheel was last left", the same
        # convention set_value() already uses for knobs/faders elsewhere.
        center_x, center_y = left + d / 2, top + d / 2
        radius = d / 2 - d / 10
        angle = (
            math.radians(jog_angle_deg)
            if jog_angle_deg is not None
            else _knob_angle_rad(resolved_value)
        )
        tip_x = center_x + radius * math.sin(angle)
        tip_y = center_y - radius * math.cos(angle)
        notch = QGraphicsLineItem(QLineF(center_x, center_y, tip_x, tip_y))
        notch.setPen(_KNOB_MARKER_PEN)
        notch.setZValue(1)
        notch.setData(_KEY_ROLE, key)
        notch.setData(_KIND_ROLE, visual_kind)
        scene.addItem(notch)
    else:  # fader
        h = m.fader_glyph_h
        track = QGraphicsLineItem(QLineF(left + 16, top, left + 16, top + h))
        track.setPen(_FADER_PEN)
        track.setData(_KEY_ROLE, key)
        track.setData(_KIND_ROLE, visual_kind)
        scene.addItem(track)
        thumb_top = _fader_thumb_top(resolved_value, top, h, 8)
        shape = QGraphicsRectItem(QRectF(left + 7, thumb_top, 18, 8))
        shape.setBrush(_CONTROL_BRUSH)
        shape.setPen(_CONTROL_PEN)
    shape.setData(_KEY_ROLE, key)
    shape.setData(_KIND_ROLE, visual_kind)
    shape.setToolTip(f"{key[0]} — {key[1]} {key[2]}")
    scene.addItem(shape)


class _ClickableView(QGraphicsView):
    cellClicked = Signal(tuple)
    viewportResized = Signal()

    def mousePressEvent(self, event) -> None:
        item = self.itemAt(event.pos())
        if item is not None:
            key = item.data(_KEY_ROLE)
            if key is not None:
                self.cellClicked.emit(key)
        super().mousePressEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # The outer ControllerLayoutView's own resizeEvent isn't a reliable
        # signal that *this* viewport's size actually changed -- a parent
        # QSplitter/layout pass can resize this QGraphicsView without the
        # outer widget's own size changing, and (seen in an offscreen
        # test/screenshot script) the reverse: the outer widget's resize()
        # can run before this viewport's layout has caught up. Fitting from
        # here instead reacts to the actual viewport size whenever it
        # settles, however that happened.
        self.viewportResized.emit()


class ControllerLayoutView(DeferredRebuild, QWidget):
    """Schematic, clickable layout of a controller's physical buttons/pads.
    Each cell is split in two: the top half is this controller's own view
    (physical name, Serato function(s), deck(s)); the bottom half shows the
    same real MIDI trigger(s) as interpreted by the *other* controller, since
    a merged config doesn't record which physical device actually sent a
    given channel/note — DDJ-XP2 and XDJ-XZ can disagree on what a trigger
    means. An optional deck filter narrows both halves to a single deck."""

    cellActivated = Signal(tuple)  # CellKey

    def __init__(self, show_deck_filter: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._init_deferred_rebuild(_FLASH_DURATION_MS)
        # Built-in catalog modules are discovered dynamically.  A frozen
        # application can briefly start with an empty registry if discovery
        # failed or a future plugin package is unavailable; the layout must
        # remain usable instead of crashing during window construction.
        controller_names = catalog.CONTROLLER_NAMES
        self._controller = controller_names[0] if controller_names else ""
        self._metrics = metrics_for(self._controller)
        self._usage: Usage = {}
        self._linked_cells: LinkedCells = {}
        self._selected_keys: set[CellKey] = set()
        self._selection_history: list[set[CellKey]] = []
        self._pad_center: QPointF | None = None
        # Discrete pad/button glyphs briefly flash white when a live MIDI hit
        # resolves to them (MainWindow._on_live_midi_event), independent of
        # the (persistent, until the next selection) red selection border --
        # this mimics a real pad lighting up on hit. Continuous controls
        # (knob/fader/jog) don't react yet; animating an actual value is a
        # separate follow-up (#13 part 2 continued).
        self._flash_keys: set[CellKey] = set()
        # Keys whose physical control is currently held down (live Note On,
        # cleared on Note Off -- MainWindow._on_live_midi_event). Unlike the
        # 220ms _flash_keys pulse this persists until the button is released,
        # drawn as a steady amber border/tint (_ACTIVE_BORDER_PEN, the same
        # look the Controller Emulator's phase-5 toggle state uses).
        self._active_keys: set[CellKey] = set()
        # Keys whose LED is currently lit according to *output-direction* MIDI
        # (Serato -> controller feedback, seen on the virtual monitor port).
        # Latched: set on a Note On with velocity > 0, cleared on Note Off /
        # velocity 0. Rendered with the same amber look as _active_keys and
        # OR'd with it, but kept in a separate set so an input-direction
        # release can't clear an LED the software is still driving (and vice
        # versa). See MainWindow._on_live_midi_event's direction == "out" path.
        self._led_keys: set[CellKey] = set()
        # Last known 7-bit MIDI value per key, from a live event -- drives the
        # knob marker angle and fader thumb position (#13 part 2 continued).
        # Unlike a flash, this is a level, not a pulse: it persists (like a
        # real knob staying wherever it was left) until the next event for
        # that key. Pads/buttons ignore it; no VU glyph exists yet.
        self._values: dict[CellKey, int] = {}
        # Accumulated jog-notch angle (degrees, 0..360) per jog CellKey, from
        # live *relative* jog-turn MIDI (gui/jog.py -> spin_jog). Separate
        # from _values: a jog turn has no absolute position, only a running
        # delta, so this integrates ticks rather than storing a level. When
        # present it overrides the emulator drag gesture's value->notch
        # mapping for that key (draw_control_glyph's jog_angle_deg).
        self._jog_angles: dict[CellKey, float] = {}
        # Set by set_zoom() (performance mode's manual "shrink everything"
        # toggle) -- resizeEvent's auto-fit-to-window (real-position mode)
        # is skipped whenever this isn't 1.0, so performance mode's own
        # tested zoom behavior is completely undisturbed by it.
        self._manual_zoom_factor = 1.0

        self._controller_tabs = QTabBar()
        self._controller_tabs.setExpanding(False)
        self._controller_tabs.setUsesScrollButtons(False)
        for name in catalog.CONTROLLER_NAMES:
            self._controller_tabs.addTab(name)

        self._controller_scroll = QScrollArea()
        self._controller_scroll.setWidgetResizable(False)
        self._controller_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._controller_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._controller_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._controller_scroll.setWidget(self._controller_tabs)
        self._resize_controller_selector()
        self._controller_tabs.currentChanged.connect(self._on_controller_tab_changed)

        self._deck_combo: QComboBox | None = None
        controls_layout = QHBoxLayout()
        controls_layout.addWidget(self._controller_scroll, 1)
        controls_layout.addStretch(0)  # strip hidden (Working on picks): the toggles stay on the right
        if show_deck_filter:
            deck_combo = QComboBox()
            # The deck id is the item data, so the filter never depends on
            # the translated "All decks" / "Deck N" labels.
            deck_combo.addItem(self.tr("All decks"), None)
            deck_combo.currentIndexChanged.connect(lambda _: self._rebuild())
            controls_layout.addWidget(deck_combo)
            self._deck_combo = deck_combo
        self._restyle_selectors()
        theme_signals.themeChanged.connect(self._restyle_selectors)

        # Off by default (see gui/live_send.py's docstring for why): this
        # tab is browsed constantly while just auditing a mapping, so a
        # click must never send real MIDI unless the user has deliberately
        # switched this on.
        # Starts on a hidden tab: scan ports when first shown (issue #264).
        self._live_send = LiveSendControl(defer_port_scan=True)
        simple_mode.expert_only(self._live_send)  # an output port to pick: Expert mode only
        controls_layout.addWidget(self._live_send)

        # The display layers (gui/layer_toggles.py): the real Controller
        # photo (on by default) and the Layout markers, or the MIDI picture
        # alone. Photo layers only exist in real-position mode -- the classic
        # card grid has no measured positions to put a photo behind.
        self._layers = LayerToggles(controller=True, midi=False, layout=True)
        self._layers.changed.connect(self._rebuild)
        self._photo_checkbox = self._layers.controller_box
        controls_layout.addWidget(self._layers)
        controls_layout.addWidget(help_button(self, *help_texts.MAPPING_VIEWS))

        self._scene = QGraphicsScene(self)
        self._scene.setBackgroundBrush(scene_colours()["background"])
        self._view = _ClickableView(self._scene)
        self._view.setStyleSheet(scene_view_stylesheet())
        self._view.cellClicked.connect(self.cellActivated)
        self._view.cellClicked.connect(self._on_cell_clicked_for_detail)
        self._view.cellClicked.connect(self._on_cell_clicked_for_live_send)
        self._view.viewportResized.connect(self._apply_fit)

        # Real-position mode (see _rebuild_real_position) draws compact,
        # unlabelled glyphs -- there's no room left in a marker for the name
        # or the "what does the other controller think this means" text the
        # classic card mode shows inline, so it moves here instead, updated
        # on click. Hidden/empty in classic card mode, which already shows
        # that information inline on every cell.
        self._detail_label = QLabel("")
        self._detail_label.setWordWrap(True)
        self._detail_label.setStyleSheet(
            "QLabel { color: #c5d0df; padding: 4px 2px; }"
        )
        self._detail_label.hide()

        # controls_layout's trailing widgets (deck filter, live-send port
        # picker, "Controller photo" checkbox) have no scroll protection of
        # their own -- self._controller_scroll only absorbs overflow from
        # the controller tab strip itself (its own fix, v0.47.73). Once the
        # tab strip scroll hits its own minimum and the row still doesn't
        # fit, Qt has nowhere left to take space from but those trailing
        # widgets, squeezing their labels below legible (issue #19; found
        # by the same proactive audit that caught Controller Images'
        # toolbar, v0.47.91 -- "Controller photo" truncated to "C", the
        # live-send port combo to a sliver). Same fix: wrap the whole row
        # in a QScrollArea with a height fixed to its own sizeHint, so it
        # scrolls horizontally as a unit instead. Not a plain QScrollArea
        # nested directly around self._controller_scroll (TODO.md's issue
        # #19 history flags that exact shape -- a scroll area whose sole
        # content is another scroll area -- as a real under-sizing pitfall
        # in this codebase); here the outer scroll area's content is a
        # QWidget with four siblings, only one of which is itself a scroll
        # area, which is the same shape already verified safe for
        # Controller Images' row.
        self._controls_container = QWidget()
        self._controls_container.setLayout(controls_layout)
        controls_row_height = self._controls_container.sizeHint().height()
        self._controls_scroll = QScrollArea()
        self._controls_scroll.setWidgetResizable(True)
        self._controls_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._controls_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._controls_scroll.setFixedHeight(controls_row_height)
        self._controls_scroll.setWidget(self._controls_container)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._controls_scroll, 0)
        layout.addWidget(self._view)
        layout.addWidget(self._detail_label)

        self._rebuild()

    def set_picker_visible(self, visible: bool) -> None:
        """The Controller tabs' shared bar (Working on) picks the controller: this view's own strip of
        every catalog model can go (a click on it changed this view alone, out of step with the bar)."""
        self._controller_scroll.setVisible(visible)

    def _on_controller_tab_changed(self, index: int) -> None:
        if index < 0:
            return
        self._controller = self._controller_tabs.tabText(index)
        self._rebuild()

    def show_only(self, names: set[str]) -> None:
        """Simple mode: only these controllers' tabs (empty = all of them);
        the shown controller moves to the first one kept if it was hidden."""
        tabs = self._controller_tabs
        for index in range(tabs.count()):
            tabs.setTabVisible(index, not names or tabs.tabText(index) in names)
        if names and self._controller not in names:
            first = next((i for i in range(tabs.count()) if tabs.isTabVisible(i)), None)
            if first is not None:
                tabs.setCurrentIndex(first)
        self._resize_controller_selector()

    def refresh_controllers(self) -> None:
        """Repopulates the controller tabs from the live registry — call after
        a controller is registered mid-session (see gui/controller_setup.py's
        "Apply now" action), since CONTROLLER_NAMES was only read once at
        __init__ time otherwise."""
        current = self._controller
        self._controller_tabs.blockSignals(True)
        while self._controller_tabs.count() > 0:
            self._controller_tabs.removeTab(0)
        restored = -1
        for name in catalog.CONTROLLER_NAMES:
            index = self._controller_tabs.addTab(name)
            if name == current:
                restored = index
        self._controller_tabs.setCurrentIndex(max(restored, 0))
        self._controller_tabs.blockSignals(False)
        self._resize_controller_selector()
        current_index = self._controller_tabs.currentIndex()
        self._controller = self._controller_tabs.tabText(current_index)
        self._rebuild()

    def _restyle_selectors(self, *_args: object) -> None:
        """The controller tabs, the deck filter and the canvas, in the active
        theme's colours (they used to keep the dark theme's on a light theme)."""
        c = theme_colors()
        if hasattr(self, "_view"):  # a theme switch, not the first build
            self._view.setStyleSheet(scene_view_stylesheet())
            self._rebuild()
        self._controller_tabs.setStyleSheet(
            f"""
            QTabBar::tab {{
                background: {c["tab_bg"]};
                color: {c["tab_text"]};
                border: 1px solid {c["panel_border"]};
                border-bottom: 2px solid {c["panel_border"]};
                padding: 7px 14px;
                margin-right: 3px;
            }}
            QTabBar::tab:selected {{
                background: {c["accent"]};
                color: #ffffff;
                border-color: {c["accent_soft"]};
                border-bottom-color: {c["accent_soft"]};
            }}
            QTabBar::tab:hover:!selected {{
                background: {c["tree_hover_bg"]};
                color: {c["tree_hover_text"]};
            }}
            """
        )
        if self._deck_combo is not None:
            self._deck_combo.setStyleSheet(
                f"""
                QComboBox {{
                    background: {c["button_bg"]};
                    color: {c["button_text"]};
                    border: 1px solid {c["button_border"]};
                    border-radius: 6px;
                    padding: 6px 10px;
                }}
                QComboBox QAbstractItemView {{
                    background: {c["field_bg"]};
                    color: {c["text"]};
                    selection-background-color: {c["accent"]};
                    selection-color: #ffffff;
                }}
                """
            )
        self._resize_controller_selector()  # the tab height depends on the style

    def _resize_controller_selector(self) -> None:
        """Keep the tab strip wide while letting its container scroll.

        The tab bar is the scroll area's content, not a constraint on the
        layout view itself. Keeping its minimum width on the tab bar made
        every parent splitter inherit the width of all controller tabs and
        prevented the main or floating window from being reduced.
        """
        self._controller_tabs.adjustSize()
        self._controller_tabs.setMinimumWidth(0)
        # Reserve room for the horizontal scrollbar unconditionally, not just
        # tall enough for the tab bar alone: this height is fixed once here
        # and never revisited per-resize, but the scroll area's *width* (and
        # so whether ScrollBarAsNeeded actually shows a scrollbar) changes on
        # every window/splitter resize after this runs. With no room
        # reserved, a scrollbar appearing later steals its height from the
        # viewport instead, squashing the tab bar into an unreadable sliver
        # with the scrollbar painted across the bottom half of its text --
        # caught docked at 900x600 on the By Deck tab (its extra deck-filter
        # combo narrows the tab strip's own column below the tab bar's
        # natural width) during the routing-dock clipping audit.
        scrollbar_extent = self._controller_scroll.horizontalScrollBar().sizeHint().height()
        self._controller_scroll.setFixedHeight(
            self._controller_tabs.sizeHint().height() + scrollbar_extent + 2
        )

    def set_controller(self, name: str) -> bool:
        """Selects a controller tab by name; returns False if unknown."""
        for index in range(self._controller_tabs.count()):
            if self._controller_tabs.tabText(index) == name:
                self._controller_tabs.setCurrentIndex(index)
                return True
        return False

    def set_usage(self, usage: Usage, linked_cells: LinkedCells | None = None) -> None:
        """usage maps a layout cell to {deck_id: {Serato function tags mapped
        on that deck}}. linked_cells maps a cell to the other controller's
        cell(s) sharing the same real trigger, for the split-cell view."""
        self._usage = usage
        self._linked_cells = linked_cells or {}
        if self._deck_combo is not None:
            all_decks = sorted({d for per_deck in usage.values() for d in per_deck}, key=_deck_sort_key)
            current = self._deck_combo.currentData()
            self._deck_combo.blockSignals(True)
            self._deck_combo.clear()
            self._deck_combo.addItem(self.tr("All decks"), None)
            for deck in all_decks:
                self._deck_combo.addItem(self.tr("Deck {deck}").format(deck=deck), deck)
            restored = self._deck_combo.findData(current) if current is not None else 0
            self._deck_combo.setCurrentIndex(max(restored, 0))
            self._deck_combo.blockSignals(False)
        self._rebuild()

    def set_selected_keys(self, keys: set[CellKey]) -> None:
        """Highlights the cell(s) currently selected in a paired tree (or clicked
        here), so the same selection is visible across tree <-> layout."""
        if keys == self._selected_keys:
            return
        if self._selected_keys:
            self._selection_history.insert(0, set(self._selected_keys))
            self._selection_history = self._selection_history[:5]
        self._selected_keys = keys
        self._rebuild()

    def flash_key(self, key: CellKey) -> None:
        """Briefly highlight a pad/button glyph in response to a live MIDI hit."""
        self._flash(key)

    def set_value(self, key: CellKey, value: int) -> None:
        """Record a live 7-bit MIDI value for a knob/fader glyph."""
        if self._values.get(key) == value:
            return
        self._values[key] = value
        self._rebuild()

    def _pressed_or_lit(self, item, key: CellKey, pen: QPen) -> QPen:
        """Amber fill when the software lit it (seen on the monitor port),
        amber outline while pressed; a selection pen still wins the border."""
        if key in self._led_keys:
            amber = QColor(_ACTIVE_BORDER_PEN.color())
            amber.setAlpha(_ACTIVE_FILL_ALPHA)
            item.setBrush(QBrush(amber))
            if pen in (_BORDER_PEN, _HISTORY_PEN):
                pen = _ACTIVE_BORDER_PEN
        if key in self._active_keys and pen in (_BORDER_PEN, _HISTORY_PEN, _ACTIVE_BORDER_PEN):
            pen = _PRESSED_PEN
        return pen

    def set_active(self, key: CellKey, active: bool) -> None:
        """Persistent "held down" highlight for a pad/button, from a live
        Note On (active=True) / Note Off (active=False) -- see the
        _active_keys comment. A no-op rebuild is skipped when the state
        doesn't actually change, same discipline as set_value()."""
        if (key in self._active_keys) == active:
            return
        if active:
            self._active_keys.add(key)
        else:
            self._active_keys.discard(key)
        self._rebuild()

    def set_led(self, key: CellKey, active: bool) -> None:
        """Latched LED highlight for a pad/button, driven by output-direction
        MIDI (Serato lighting the control up). Same amber look as set_active
        but a separate set -- see the _led_keys comment."""
        if (key in self._led_keys) == active:
            return
        if active:
            self._led_keys.add(key)
        else:
            self._led_keys.discard(key)
        self._rebuild()

    def spin_jog(self, key: CellKey, delta_ticks: int) -> None:
        """Turn a jog glyph's notch by ``delta_ticks`` relative MIDI ticks
        (signed: positive = forward/clockwise). Integrates into a running
        0..360 angle -- a jog wheel has no absolute position -- and is a
        no-op for a zero delta. See gui/jog.py for how a live jog CC becomes
        a (key, delta) pair."""
        if not delta_ticks:
            return
        current = self._jog_angles.get(key, 0.0)
        self._jog_angles[key] = (current + delta_ticks * _JOG_DEGREES_PER_TICK) % 360.0
        self._rebuild()

    def clear_selection_history(self) -> None:
        """Forget the faded selection trail while keeping the current cell."""
        self._selection_history.clear()

    @property
    def _show_reference_photo(self) -> bool:
        return self._layers.state().photo

    def set_show_reference_photo(self, enabled: bool) -> None:
        """Toggle the Controller photo layer from code (keeps the checkbox
        in sync so the UI still reflects the state)."""
        self._photo_checkbox.setChecked(enabled)

    def set_zoom(self, factor: float) -> None:
        """Scale the whole schematic uniformly (performance mode's larger glyphs)."""
        self._manual_zoom_factor = factor
        self._view.resetTransform()
        if factor != 1.0:
            self._view.scale(factor, factor)
        self._rebuild()

    def _on_cell_clicked_for_detail(self, key: CellKey) -> None:
        # No isVisible() guard: that reflects the whole window's visibility,
        # not just this label's own show()/hide() call (isVisible() is
        # False for a widget that's never been shown at all, e.g. in a
        # test, or briefly during construction) -- updating text on a
        # hidden label is harmless, so just always do it.
        if self._detail_label.isHidden():
            return
        self._detail_label.setText(self._detail_text_for(key))

    def _on_cell_clicked_for_live_send(self, key: CellKey) -> None:
        """No-ops unless the embedded LiveSendControl is switched on (default
        off) -- see gui/live_send.py's docstring. Never interferes with the
        existing cellActivated/cross-tab-navigation click behavior, which
        keeps firing exactly as before regardless of this toggle's state."""
        sent = self._live_send.resolve_and_send(self._controller, key)
        if sent is not None and not self._detail_label.isHidden():
            channel = sent.channels[0] if sent.channels else "?"
            current = self._detail_label.text()
            sent_text = self.tr("[LIVE SENT: ch{channel} {kind} {data1}]").format(
                channel=channel, kind=sent.note_or_cc, data1=sent.data1
            )
            self._detail_label.setText(f"{current}\n{sent_text}")

    def _detail_text_for(self, key: CellKey) -> str:
        """The per-cell text real-position mode can't fit inline (name, this
        controller's deck(s)/function(s), and what the *other* controller
        thinks the same real trigger means) -- the classic card mode already
        shows all of this inline via _draw_half, this is its equivalent for
        the compact glyph mode."""
        deck_filter = self._selected_deck_filter()
        decks, tags = self._cell_decks_and_tags(key, deck_filter)
        deck_text, tag_text = self._usage_texts(decks, tags)
        lines = [f"{key[1]} {key[2]} — {deck_text} — {tag_text}"]
        linked_keys = sorted(self._linked_cells.get(key, set()))
        if linked_keys:
            other_controller = linked_keys[0][0]
            other_labels = ", ".join(k[2] for k in linked_keys)
            other_decks: set[str] = set()
            other_tags: set[str] = set()
            for linked_key in linked_keys:
                d, t = self._cell_decks_and_tags(linked_key, deck_filter)
                other_decks |= d
                other_tags |= t
            other_deck_text, other_tag_text = self._usage_texts(other_decks, other_tags)
            lines.append(f"{other_controller}: {other_labels} — {other_deck_text} — {other_tag_text}")
        return "\n".join(lines)

    def _usage_texts(self, decks: set[str], tags: set[str]) -> tuple[str, str]:
        """The deck(s) and Serato function(s) of a cell, as shown in its
        tooltip and detail line -- the function tags stay as Serato names them."""
        deck_text = (
            ", ".join(self.tr("Deck {deck}").format(deck=d) for d in sorted(decks))
            if decks
            else self.tr("not used")
        )
        tag_text = ", ".join(sorted(tags)) if tags else self.tr("no function mapped")
        return deck_text, tag_text

    def _selection_pen(self, key: CellKey) -> QPen:
        if key in self._selected_keys:
            return _SELECTED_PEN
        if any(key in previous for previous in self._selection_history):
            return _HISTORY_PEN
        return _BORDER_PEN

    def _selected_deck_filter(self) -> str | None:
        if self._deck_combo is None:
            return None
        return self._deck_combo.currentData()

    def _cell_decks_and_tags(self, cell_key: CellKey, deck_filter: str | None) -> tuple[set[str], set[str]]:
        """`cell_key` may be a side-aware *presentation* key (a real-position
        marker's " (R)" suffix) even though `self._usage` (built by
        MainWindow._refresh_layout_usage) stays keyed by the merged
        schematic key throughout -- deliberately: the "By Controller" text
        tree (gui/controller_tree.py) and the classic card grid both read
        the *same* usage dict and have no per-side concept at all, so
        splitting it at the source would silently under-report their
        aggregate deck/tag counts. Side-awareness lives here instead: look
        up the merged key, then narrow the per-deck dict down to the
        requested physical side's deck_ids for any section that's actually
        split (layout_mod.is_side_split_section) -- a plain key for a
        non-split section is returned unfiltered, exactly as before."""
        controller_name, section, label = cell_key
        right_side = label.endswith(layout_mod._RIGHT_GRID_SUFFIX)
        base_label = label.removesuffix(layout_mod._RIGHT_GRID_SUFFIX) if right_side else label
        per_deck = self._usage.get((controller_name, section, base_label), {})
        if layout_mod.is_side_split_section(controller_name, section):
            right_deck_ids = layout_mod.right_side_usage_deck_ids(controller_name)
            if right_deck_ids is not None:
                per_deck = {
                    deck_id: tags for deck_id, tags in per_deck.items() if (deck_id in right_deck_ids) == right_side
                }
        if deck_filter is not None:
            if deck_filter not in per_deck:
                return set(), set()
            return {deck_filter}, set(per_deck[deck_filter])
        decks = set(per_deck.keys())
        tags: set[str] = set()
        for deck_tags in per_deck.values():
            tags |= deck_tags
        return decks, tags

    def _draw_half(
        self,
        x: float,
        y: float,
        key: CellKey,
        header: str,
        decks: set[str],
        tags: set[str],
        small_font: QFont,
        clickable_key: CellKey,
        visual_kind: layout_mod.VisualKind = "button",
    ) -> None:
        m = self._metrics
        rect = QGraphicsRectItem(QRectF(0, 0, m.cell_w, m.half_h))
        rect.setPos(x, y)
        rect.setBrush(_brush_for_decks(decks) if (decks or tags) else _EMPTY_HALF_BRUSH)
        pen = self._selection_pen(clickable_key)
        if clickable_key not in self._flash_keys:
            pen = self._pressed_or_lit(rect, clickable_key, pen)
        rect.setPen(pen)
        rect.setData(_KEY_ROLE, clickable_key)
        deck_text, tag_text = self._usage_texts(decks, tags)
        rect.setToolTip(
            self.tr("{name}\n{decks}\nMapped to: {functions}").format(
                name=f"{key[0]} — {key[1]} {key[2]}", decks=deck_text, functions=tag_text
            )
        )
        self._scene.addItem(rect)
        self._draw_control_shape(x, y, visual_kind, clickable_key)

        text_x = x + m.label_x
        label = QGraphicsSimpleTextItem(_elide(header, 24))
        label.setPos(text_x, y + 2)
        label.setBrush(QColor("#f3f6fb"))
        label.setData(_KEY_ROLE, clickable_key)
        self._scene.addItem(label)

        if tags:
            tag_label = QGraphicsSimpleTextItem(_elide(", ".join(sorted(tags)), 26))
            tag_label.setFont(small_font)
            tag_label.setPos(text_x, y + 18)
            tag_label.setBrush(QColor("#c5d0df"))
            tag_label.setData(_KEY_ROLE, clickable_key)
            self._scene.addItem(tag_label)

        if decks:
            deck_label = QGraphicsSimpleTextItem(", ".join(f"D{d}" for d in sorted(decks)))
            deck_label.setFont(small_font)
            deck_label.setPos(text_x, y + m.half_h - 14)
            deck_label.setBrush(QColor("#91e8d2"))
            deck_label.setData(_KEY_ROLE, clickable_key)
            self._scene.addItem(deck_label)

    def _draw_control_shape(
        self, x: float, y: float, visual_kind: layout_mod.VisualKind, key: CellKey
    ) -> None:
        """Draw a compact DJ control glyph inside a layout half, sized by the
        current controller's LayoutMetrics."""
        draw_control_glyph(
            self._scene, self._metrics, x, y, visual_kind, key,
            self._values.get(key), key in self._flash_keys,
            self._jog_angles.get(key),
        )

    _ZONE_HEADER_H = 20

    def _draw_zone_frames(
        self, cells: list[layout_mod.LayoutCell], col_step: float, row_step: float
    ) -> None:
        """One rounded, labelled panel per section, sized to its cells' grid
        bounds. Purely decorative — no key data, never intercepts a click."""
        m = self._metrics
        bounds: dict[str, list[int]] = {}
        for cell in cells:
            b = bounds.get(cell.section)
            if b is None:
                bounds[cell.section] = [cell.col, cell.row, cell.col, cell.row]
            else:
                b[0], b[1] = min(b[0], cell.col), min(b[1], cell.row)
                b[2], b[3] = max(b[2], cell.col), max(b[3], cell.row)

        # Horizontal padding stays under half the inter-column gap so the
        # frames of two side-by-side zones only touch, never overlap; vertical
        # padding is generous because zones are anchored rows apart.
        hpad = max(1, (m.margin - 2) // 2)
        vpad = 9
        for section, (min_c, min_r, max_c, max_r) in bounds.items():
            x0 = min_c * col_step - hpad
            y0 = min_r * row_step - self._ZONE_HEADER_H
            w = (max_c - min_c + 1) * col_step - m.margin + 2 * hpad
            h = (max_r - min_r + 1) * row_step - m.margin + self._ZONE_HEADER_H + vpad
            frame = QGraphicsRectItem(QRectF(x0, y0, w, h))
            colours = scene_colours()
            frame.setBrush(colours["zone_fill"])
            frame.setPen(QPen(colours["zone_border"]))
            self._scene.addItem(frame)
            title = QGraphicsSimpleTextItem(section.replace("_", " ").upper())
            title.setFont(QFont("Helvetica Neue", 8, QFont.Weight.Bold))
            title.setBrush(colours["zone_title"])
            title.setPos(x0 + 10, y0 + 4)
            self._scene.addItem(title)

    def _rebuild_scene(self) -> None:
        self._scene.clear()
        self._pad_center = None
        self._scene.setBackgroundBrush(scene_colours()["background"])
        if not self._controller:
            self._detail_label.hide()
            message = QGraphicsSimpleTextItem(
                self.tr("No controller catalog is available. Check the bundled controller data.")
            )
            message.setBrush(scene_colours()["message"])
            message.setPos(16, 16)
            self._scene.addItem(message)
            self._scene.setSceneRect(self._scene.itemsBoundingRect().adjusted(-10, -10, 10, 10))
            return
        markers = real_position_markers(self._controller)
        self._layers.set_available(
            photo=bool(markers) and reference_pixmap(self._controller) is not None,
            midi=bool(markers) and midi_pixmap(self._controller) is not None,
            layout=True,
        )
        if markers:
            self._detail_label.show()
            self._rebuild_real_position(markers)
            return
        self._detail_label.hide()
        if not self._layers.state().layout:
            self._scene.setSceneRect(0, 0, 1, 1)
            return
        self._metrics = metrics_for(self._controller)
        m = self._metrics
        col_step = m.cell_w + m.margin
        row_step = m.cell_h + m.margin
        cells = layout_mod.build_layout(self._controller)
        deck_filter = self._selected_deck_filter()
        small_font = QFont()
        small_font.setPointSize(7)

        # Frame each physical zone (PAD, DECK, EFFECT, MIXER, …) as a labelled
        # panel behind its cells, so the schematic reads as grouped hardware
        # areas instead of a flat field of boxes. Drawn first => cells on top.
        self._draw_zone_frames(cells, col_step, row_step)

        for cell in cells:
            x = cell.col * col_step
            y = cell.row * row_step

            decks, tags = self._cell_decks_and_tags(cell.key, deck_filter)
            self._draw_half(
                x,
                y,
                cell.key,
                cell.label,
                decks,
                tags,
                small_font,
                cell.key,
                cell.visual_kind,
            )

            linked_keys = sorted(self._linked_cells.get(cell.key, set()))
            if linked_keys:
                other_controller = linked_keys[0][0]
                other_labels = ", ".join(k[2] for k in linked_keys)
                other_decks: set[str] = set()
                other_tags: set[str] = set()
                for linked_key in linked_keys:
                    d, t = self._cell_decks_and_tags(linked_key, deck_filter)
                    other_decks |= d
                    other_tags |= t
                header = f"{other_controller}: {other_labels}"
                # Clicking the bottom half jumps using the *first* linked cell's key.
                linked_key = linked_keys[0]
                self._draw_half(
                    x,
                    y + m.half_h,
                    linked_key,
                    header,
                    other_decks,
                    other_tags,
                    small_font,
                    linked_key,
                    layout_mod.visual_kind_for(linked_key[1], linked_key[2]),
                )
            else:
                empty = QGraphicsRectItem(QRectF(0, 0, m.cell_w, m.half_h))
                empty.setPos(x, y + m.half_h)
                empty.setBrush(_EMPTY_HALF_BRUSH)
                empty.setPen(_BORDER_PEN)
                empty.setToolTip(self.tr("No other controller shares this trigger in this config."))
                self._scene.addItem(empty)
                placeholder = QGraphicsSimpleTextItem(self.tr("(other controller: n/a)"))
                placeholder.setFont(small_font)
                placeholder.setPos(x + 4, y + m.half_h + 15)
                placeholder.setBrush(QColor("#78869b"))
                self._scene.addItem(placeholder)

            divider = QGraphicsLineItem(QLineF(x, y + m.half_h, x + m.cell_w, y + m.half_h))
            divider.setPen(_DIVIDER_PEN)
            self._scene.addItem(divider)

        self._scene.setSceneRect(self._scene.itemsBoundingRect().adjusted(-10, -10, 10, 10))
        pad_cells = [cell for cell in cells if cell.section == "PAD"]
        if pad_cells:
            self._pad_center = QPointF(
                sum(cell.col * col_step + m.cell_w / 2 for cell in pad_cells) / len(pad_cells),
                sum(cell.row * row_step + m.cell_h / 2 for cell in pad_cells) / len(pad_cells),
            )
        if not self._fit_card_view():
            self._center_on_pad_zone()

    def _rebuild_real_position(self, markers: list[RealPositionMarker]) -> None:
        """Real-position mode: one compact marker per real_position_markers()
        entry, placed at its true photographed coordinate -- the "By ..."
        tabs' equivalent of the Controller Images real-photo overlay (and,
        via that same shared function, identical to what the Controller
        Emulator draws for the same controller). With the "Controller photo"
        checkbox on, the real reference photo is drawn behind the markers
        (draw_reference_photo) so this reads exactly like Controller Images'
        "Show real layout"; off, the markers sit on the plain dark canvas.
        A marker whose key has no
        real catalog trigger (a continuous/display-only geometry entry,
        e.g. "FX LEVEL") still renders (decorative, harmless to click --
        MainWindow._on_layout_cell_activated already tolerates a key with no
        matching control). Diff-view content that doesn't fit inline a
        compact marker moves to self._detail_label (see
        _on_cell_clicked_for_detail), updated on click."""
        layers = self._layers.state()
        if layers.midi:
            pixmap = draw_midi_photo(self._scene, self._controller)
            if pixmap is not None:
                self._scene.setSceneRect(0, 0, pixmap.width(), pixmap.height())
                self._fit_real_position_view()
                return
        canvas_w, canvas_h = _reference_canvas_size(self._controller)
        photo_shown = layers.photo and draw_reference_photo(self._scene, self._controller)
        deck_filter = self._selected_deck_filter()
        for marker in markers if layers.layout else ():
            # A right-side marker ("Pad 3 (R)", "BEAT SYNC (R)", ...) shares
            # its *schematic* CellKey with its left counterpart by design
            # (see real_position_markers()'s docstring) -- using that same
            # key here would show/select/click both physical
            # grids/clusters together, exactly the "pressing a button on
            # one deck also activates the second deck" class of bug fixed
            # for the Controller Emulator (gui/controller_emulator.py,
            # gui/layout.py's resolve_side_aware_variant()). This tab has
            # cross-tab navigation to preserve (MainWindow.node_to_item and
            # the tree views), unlike the emulator, so the fix threads all
            # the way through: layout.find_controls_for_cell(),
            # layout.presentation_key_for_hit(), and this same presentation
            # key are all what MainWindow now uses to keep the two sides
            # independent end to end -- see main_window.py's
            # _on_layout_cell_activated/_select_deck_group/
            # _update_layout_selection/_on_live_midi_event.
            key = (
                (marker.key[0], marker.key[1], marker.label)
                if marker.label.endswith(layout_mod._RIGHT_GRID_SUFFIX)
                else marker.key
            )
            rect = marker.rect
            decks, tags = self._cell_decks_and_tags(key, deck_filter)

            # A background box the real geometry box's true size -- carries
            # the deck-usage color, the selection border, and the bigger
            # click target a small glyph alone wouldn't give. Drawn first so
            # the glyph on top of it stays visible.
            bg_item: QGraphicsRectItem | QGraphicsEllipseItem = (
                QGraphicsEllipseItem(rect) if marker.shape == "circle" else QGraphicsRectItem(rect)
            )
            if decks or tags:
                bg_item.setBrush(_brush_for_decks(decks))
            else:
                resting = QColor(marker.color)
                # Thinner wash over a photo so the real control stays legible
                # under the marker; the opaque-ish fill is only needed when
                # there's a blank canvas behind it.
                resting.setAlpha(30 if photo_shown else 90)
                bg_item.setBrush(QBrush(resting))
            pen = self._selection_pen(key)
            # Held-down state: steady amber fill + border, but a live
            # selection (red) still wins the border so cross-tab navigation
            # stays legible; the amber fill keeps "lit" visible underneath.
            if key not in self._flash_keys:
                pen = self._pressed_or_lit(bg_item, key, pen)
            bg_item.setPen(pen)
            bg_item.setData(_KEY_ROLE, key)
            deck_text, tag_text = self._usage_texts(decks, tags)
            bg_item.setToolTip(
                self.tr("{name}\n{decks}\nMapped to: {functions}").format(
                    name=f"{self._controller} — {marker.label}", decks=deck_text, functions=tag_text
                )
            )
            self._scene.addItem(bg_item)

            # The glyph itself -- reused verbatim from the classic card mode
            # (draw_control_glyph) so a knob still rotates and a fader thumb
            # still moves from a live MIDI value here too, not just in card
            # mode. Centered on the geometry box rather than draw_control_glyph's
            # own "+8, +8 from top-left" convention (built for a much bigger
            # uniform card, not a real, often-smaller photographed control).
            glyph_size = glyph_size_for(self._metrics, marker.visual_kind)
            glyph_x = rect.center().x() - glyph_size / 2 - 8
            glyph_y = rect.center().y() - glyph_size / 2 - 8
            draw_control_glyph(
                self._scene, self._metrics, glyph_x, glyph_y, marker.visual_kind, key,
                self._values.get(key), key in self._flash_keys,
                self._jog_angles.get(key),
            )
        self._scene.setSceneRect(0, 0, canvas_w, canvas_h)
        self._fit_real_position_view()

    def _fit_real_position_view(self) -> None:
        if self._manual_zoom_factor != 1.0:
            return
        self._view.resetTransform()
        self._view.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def _fit_card_view(self) -> bool:
        """Shrinks (never enlarges) the classic card schematic to fit the
        viewport when it's larger than available space, so a controller
        with many sections doesn't need scrolling to see in full -- the
        classic-mode half of "maximize space", alongside real-position
        mode's own auto-fit. Returns whether a shrink was applied; when it
        wasn't (content already fits, or performance mode's own manual zoom
        is active), the caller falls back to the existing
        center-on-pad-zone behavior, unchanged."""
        if self._manual_zoom_factor != 1.0:
            return False
        scene_rect = self._scene.itemsBoundingRect()
        viewport = self._view.viewport().size()
        if scene_rect.width() <= 0 or scene_rect.height() <= 0:
            return False
        if viewport.width() <= 0 or viewport.height() <= 0:
            return False
        scale = min(1.0, viewport.width() / scene_rect.width(), viewport.height() / scene_rect.height())
        self._view.resetTransform()
        if scale < 1.0:
            self._view.scale(scale, scale)
            return True
        return False

    def _center_on_pad_zone(self) -> None:
        if self._pad_center is None:
            return
        scene_rect = self._scene.sceneRect()
        half_view_width = max(320, self._view.viewport().width() / 2)
        if self._pad_center.x() - half_view_width < scene_rect.left():
            scene_rect.setLeft(self._pad_center.x() - half_view_width - 20)
            self._scene.setSceneRect(scene_rect)
        self._view.centerOn(self._pad_center)

    def _apply_fit(self) -> None:
        """Re-applies the current mode's "maximize space" fit against the
        *actual* current viewport size. Triggered both by this widget's own
        resizeEvent and by the inner QGraphicsView's viewportResized signal
        (see _ClickableView.resizeEvent) -- a parent splitter/layout pass
        can resize the inner viewport without this outer widget's own size
        changing, so relying on only one of the two misses real cases."""
        if geometry_mod.CONTROL_GEOMETRY.get(self._controller):
            self._fit_real_position_view()
        elif not self._fit_card_view():
            self._center_on_pad_zone()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_fit()


__all__ = [
    "ControllerLayoutView",
    "LayoutMetrics",
    "RealPositionMarker",
    "draw_control_glyph",
    "draw_reference_photo",
    "glyph_size_for",
    "metrics_for",
    "real_position_markers",
    "reference_pixmap",
]
