"""Controller Emulator (issue #9, phase 1 of the agreed roadmap): a single,
interactive schematic for one controller. Click a pad/button to see which
Serato function the currently loaded mapping resolves it to.

Phase 3 (continuous controls) is delivered: dragging a knob/fader/jog glyph
vertically sets its value (_ClickableEmulatorView, _DRAG_KINDS), reusing
draw_control_glyph()'s existing knob-rotation/fader-thumb math via
EmulatorLayoutView.set_value() -- but deliberately display-only, not
reopening "continuous controls are out of catalog scope" as a side effect:
these visual kinds have no ControlInfo at all, so a drag only ever moves
the glyph, never dry-run-resolves or live-sends (a discrete pad/button
click is unaffected, still routed through controlPressed as before). No
persistent *state* beyond that one local value: SHIFT/pad-mode-page
tracking is phase 5's job; a clicked discrete cell with several
raw-trigger variants still always resolves to one fixed, documented
default -- see layout.pick_default_variant. Multiple simultaneous emulator
windows (phase 2) and real MIDI output (phase 4, partially: dry-run
resolution always happens, and a click also sends a real MIDI message when
the embedded LiveSendControl -- gui/live_send.py, shared with
ControllerLayoutView and ControllerImageView -- is switched on, default
off) are both delivered too.

This does NOT extend gui.layout_view.ControllerLayoutView: that widget's
entire contract is a two-controller diff/audit view (a tab bar, a deck
filter, and a split-half "what does the *other* controller think this
trigger means" row) for the By Channel/Deck/Controller tabs, none of which
fits a single-controller interactive emulator. Instead this reuses the
already-free-standing pieces of that module: layout.build_layout(),
layout_view.metrics_for(), layout_view.draw_control_glyph() (extracted from
ControllerLayoutView._draw_control_shape for exactly this reuse), and
layout_view.real_position_markers() -- for a controller with measured
geometry (gui/geometry.CONTROL_GEOMETRY), this schematic now draws the
exact same real-position markers ControllerLayoutView's real-position mode
does (same rects, same glyphs), so the two read identically rather than
diverging into two independent layouts for the same controller, which the
maintainer explicitly asked for after phase R1 gave ControllerLayoutView
real-position rendering but left this emulator on the old uniform grid.
A controller with no geometry still falls back to that uniform grid here
too, matching ControllerLayoutView's own fallback.

A real-position controller's left ("Pad N") and right ("Pad N (R)") pad
grids (DDJ-XP2/XDJ-XZ decks 1/3 vs. 2/4) get their own click/flash key
here -- the raw "(R)"-suffixed label, not the merged schematic CellKey
real_position_markers() resolves both sides to -- and resolution goes
through layout.resolve_side_aware_variant() rather than a plain
reverse_lookup() + pick_default_variant(). Without this, the two physical
grids would flash/resolve/send together: the maintainer hit exactly that
on real hardware as "pressing a button on one deck also activates the
second deck" while testing this emulator. See layout.resolve_side_aware_variant's
own docstring and the control-layout-geometry project memory.

Phase 5, slice 1 (issue #9's roadmap, the maintainer's chosen smallest safe
slice over a full alias-resolution research pass): a click that resolves
to a `behaviour="toggle"` mapping in the loaded config now tracks its own
on/off state (ControllerEmulatorView._toggle_active) and persists it as a
distinct amber highlight (EmulatorLayoutView.set_active(),
layout_view._ACTIVE_BORDER_PEN) until toggled again, resolving the paired
`userio event="output"` mapping's alias for the new state via
gui/output_state.py -- the first real GUI consumer of that
Alias/Translation data. Deliberately narrow: only an unambiguous on/off
flip is handled (gui/output_state.py's own docstring explains why the
`selected`/`off` value-collision case needs real state about which slot is
active, not just a flip, and is left for a later slice), and nothing here
asserts what a toggle mapping's tag *means* (e.g. whether it's "a hot
cue") -- purely mechanical, driven by the config's own `behaviour`
attribute. A non-toggle click mapping with real output aliases (e.g. the
`selected`/`off` collision case) still gets a read-only listing of its
whole alias set in the status text via `gui/output_state.describe_output_aliases()`
-- informational only, no attempt to guess which alias currently applies.

Phase 5, slice 2: **pad-mode-page tracking** (gui/pad_mode.py). Clicking a
pad-mode-select button (DDJ-XP2's PAD MODE 1-4, XDJ-XZ's HOT CUE / BEAT
LOOP / SLIP LOOP / BEAT JUMP -- the only controllers with such buttons in
the catalog) lights it and records its mode per grid side
(ControllerEmulatorView._pad_mode); subsequent pad clicks on that side
then resolve against that mode's bank via a `prefer_token` threaded into
`layout.pick_default_variant` instead of always the lowest-numbered mode.
Still discrete-click only -- DDJ-XP2's PAD MODE buttons double as modes
5-8 via double click, unreachable here, so a click always selects mode
1-4. Since v0.47.68 a **SHIFT** cell click also latches an instance-wide
SHIFT-held state (ControllerEmulatorView._shift_held, lit while on):
while held, an ambiguous cell resolves to its +SHIFT variant
(prefer_shift threaded into pick_default_variant alongside prefer_token).
A SHIFT geometry marker was added to XDJ-XZ (v0.47.68) so it's clickable
there too, not just DDJ-XP2.

Phase 5, "selected/off" slice (v0.47.69, the roadmap's last-and-largest
piece): an output mapping with a `selected` alias
(gui/output_state.is_radio_group) is one member of a mutually-exclusive
set sharing a (deck_id, tag) -- every `auto_loop_specific_length` slot on
a deck, where `selected` and `off` collide at raw value 0. Clicking one
member records it in `_selected_slot` per group, lights it, un-lights the
previously-selected sibling, and reports `[SELECTED: <tag> deck N slot M
-- siblings now 'off']`. This is genuine per-slot state, not the on/off
flip slice 1 handles; it still makes no claim about what the tag *means*.

All of the phase-5 state (toggle, pad mode, SHIFT, selected slot) is
cleared on controller switch; none of it is persisted across restarts.

Pad colours (issue #232, gui/pad_colour_panel.py + djmidi/pad_colours.py):
for a controller whose bundled MIDI document defines a velocity -> colour
table (only the Hercules DJControl Inpulse 500 today), a "Pad colours" row
lets the user paint pads (a pad click while *Paint* is on colours it
instead of resolving it, and live-sends the LED Note On when Live send is
on) and save them into that controller's sync set. Unlike the phase-5
state, these colours are persisted -- in the sync set, read back when the
controller is shown again."""

from __future__ import annotations

import contextlib
from collections.abc import Callable

from PySide6.QtCore import QCoreApplication, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGraphicsEllipseItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog, pad_colours
from djmidi.atelier.features import Feature, feature_for_message
from djmidi.controller_sync import ControllerSyncSet, resolve_output_port
from djmidi.gui import help_texts, layout_view, machine
from djmidi.gui import layout as layout_mod
from djmidi.gui import pad_mode as pad_mode_mod
from djmidi.gui.action_groups import chip
from djmidi.gui.deferred_rebuild import DeferredRebuild
from djmidi.gui.feature_card import FeatureCard
from djmidi.gui.help_button import help_button
from djmidi.gui.layer_toggles import LayerToggles
from djmidi.gui.layout import CellKey
from djmidi.gui.live_send import LiveSendControl
from djmidi.gui.mapping_group import build_mapping_groups
from djmidi.gui.output_state import (
    describe_output_aliases,
    find_output_group,
    is_radio_group,
    is_toggle_group,
    radio_group_key,
    resolve_toggle_alias,
)
from djmidi.gui.pad_colour_panel import PadColourPanel
from djmidi.gui.theme import signals as theme_signals
from djmidi.model import MidiConfig

_KEY_ROLE = layout_view._KEY_ROLE
_FLASH_DURATION_MS = 220

# NOTE/CC -> the model's own event_type string convention (see CLAUDE.md:
# "MidiEvent.channel/event_type/data1 are pre-formatted to match
# model.Control's string convention"), so a picked ControlInfo's trigger can
# be looked up directly against a MappingGroup's (channel, event_type,
# control_no) key.
_EVENT_TYPE_FOR_KIND: dict[catalog.NoteOrCC, str] = {"NOTE": "Note On", "CC": "Control Change"}

# Moved to layout.py (as pick_default_variant), and this module's own
# resolution now goes through the deck-aware layout.resolve_side_aware_variant()
# instead of calling this directly -- kept as a re-export under the old
# private name purely so tests/test_controller_emulator.py's existing
# pick_default_variant unit tests don't need to change.
_pick_default_variant = layout_mod.pick_default_variant


def _dry_run_lookup(config: MidiConfig) -> dict[tuple[str, str, str], list[str]]:
    """(channel, event_type, control_no) -> the Serato function(s) it's bound
    to, restricted to click (input) triggers -- mirrors
    LiveMonitorView.set_config()'s own _function_lookup construction."""
    lookup: dict[tuple[str, str, str], list[str]] = {}
    for group in build_mapping_groups(config):
        if group.event != "click":
            continue
        key = (group.channel, group.event_type, group.control_no)
        lookup.setdefault(key, []).append(
            QCoreApplication.translate("ControllerEmulatorView", "Deck {deck} slot {slot}: {tag}").format(
                deck=group.deck_id, slot=group.slot_id, tag=group.tag
            )
        )
    return lookup


_KIND_ROLE = layout_view._KIND_ROLE
# Continuous controls -- drag-to-set instead of click-to-resolve (phase 3).
# Deliberately *not* extending catalog scope: these visual kinds have no
# ControlInfo at all (see the module docstring), so a drag only ever moves
# the glyph, never dry-run-resolves or live-sends anything.
_DRAG_KINDS = frozenset({"knob", "fader", "jog"})
# Pixels of vertical drag per one-unit change in the 0-127 MIDI value --
# higher = coarser/less sensitive. Matches a typical software-knob feel
# (a few hundred px of drag to sweep the full range) rather than a literal
# 1:1 pixel mapping, which would make the small glyphs impossible to set
# precisely.
_DRAG_PX_PER_UNIT = 2.5


class _ClickableEmulatorView(QGraphicsView):
    controlPressed = Signal(tuple)  # CellKey
    valueDragged = Signal(tuple, int)  # CellKey, new 0-127 value
    viewportResized = Signal()

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        # Set by EmulatorLayoutView right after construction -- reads the
        # continuous control's *current* value so a drag starts from
        # wherever the glyph was last left, not always from the default.
        self.value_provider: Callable[[CellKey], int] | None = None
        self._drag_key: CellKey | None = None
        self._drag_start_y: float = 0.0
        self._drag_start_value: int = 0

    def mousePressEvent(self, event) -> None:
        item = self.itemAt(event.position().toPoint())
        if item is not None:
            key = item.data(_KEY_ROLE)
            if key is not None:
                if item.data(_KIND_ROLE) in _DRAG_KINDS:
                    self._drag_key = key
                    self._drag_start_y = event.position().y()
                    self._drag_start_value = (
                        self.value_provider(key) if self.value_provider is not None else layout_view._MIDI_DEFAULT
                    )
                else:
                    self.controlPressed.emit(key)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_key is not None:
            # Dragging up increases the value, matching a physical fader/
            # knob's usual "up = more" convention.
            delta = (self._drag_start_y - event.position().y()) / _DRAG_PX_PER_UNIT
            new_value = max(0, min(127, round(self._drag_start_value + delta)))
            self.valueDragged.emit(self._drag_key, new_value)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        # A drag never counts as a "press" -- no dry-run resolution or live
        # send for a continuous control, which has no ControlInfo at all to
        # resolve (see the module docstring); it only ever moves the glyph.
        self._drag_key = None
        super().mouseReleaseEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # See ControllerLayoutView's identical _ClickableView.resizeEvent
        # for why this view's own resize (not the outer widget's) is the
        # reliable trigger for re-fitting real-position mode.
        self.viewportResized.emit()


class EmulatorLayoutView(DeferredRebuild, QWidget):
    """A single controller's interactive, clickable schematic -- one flat row
    per cell (no split-half "other controller" comparison, no tab bar, no
    deck filter). Clicking a pad/button flashes it and emits its CellKey."""

    controlPressed = Signal(tuple)  # CellKey

    def __init__(self, controller: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._init_deferred_rebuild(_FLASH_DURATION_MS)
        self._controller = controller
        self._metrics = layout_view.metrics_for(controller)
        self._flash_keys: set[CellKey] = set()
        # Last drag-to-set value (0-127) per continuous-control key (phase
        # 3) -- a level, not a pulse, like ControllerLayoutView's own
        # set_value(): it persists wherever the glyph was last left. No
        # dry-run/live-send meaning at all (these keys have no ControlInfo),
        # purely local visual state for the emulator's own interaction.
        self._values: dict[CellKey, int] = {}
        # Accumulated jog-notch angle (degrees, 0..360) per jog key, from
        # live *relative* jog-turn MIDI (gui/jog.py -> spin_jog). Overrides
        # the drag gesture's value->notch mapping for that key once a live
        # jog event has arrived; mirrors ControllerLayoutView._jog_angles.
        self._jog_angles: dict[CellKey, float] = {}
        # Persistent "toggled on" highlight (phase 5 slice 1, see
        # gui/output_state.py) -- set/cleared by ControllerEmulatorView via
        # set_active() when a click resolves to a behaviour="toggle"
        # mapping in the loaded config. Purely visual here: this view has
        # no opinion on *why* a key is active, only how to draw it.
        self._active_keys: set[CellKey] = set()
        # Persistent "held down" highlight driven by *live* MIDI (Note On /
        # Note Off via MainWindow._on_live_midi_event -> flash_live_hit's
        # sibling set_live_active_from_hit) -- kept apart from _active_keys
        # (click-driven phase-5 toggle state) so a live press and a
        # click-toggle don't stomp each other, but drawn with the same amber
        # look. OR'd with _active_keys everywhere _active_keys is read.
        self._live_active_keys: set[CellKey] = set()
        # Latched LED state from *output-direction* MIDI (Serato -> device
        # feedback, seen on the virtual monitor port -- set_led_from_hit).
        # Same amber look, OR'd in for rendering, but a separate set so an
        # input-direction release can't clear an LED the software still drives.
        self._led_keys: set[CellKey] = set()
        # Pad colours painted in the owning view (issue #232): CellKey ->
        # swatch colour, drawn as the cell's resting fill.
        self._cell_colours: dict[CellKey, str] = {}
        # Lights set from the Studio or the Designer (gui/pad_light.py): CellKey -> colour drawn,
        # over the painted colours.
        self._light_colours: dict[CellKey, str] = {}
        # Set by _rebuild(); resizeEvent/_fit_view() use it instead of
        # recomputing real_position_markers() on every resize.
        self._real_position_mode = False
        # On by default -- draw the real controller photo behind the
        # real-position markers, matching ControllerLayoutView's own
        # "Controller photo" default. No effect in the classic-grid fallback.
        self._show_reference_photo = True
        # The other display layers (gui/layer_toggles.py), set by the owning
        # ControllerEmulatorView: the MIDI picture alone, or the Layout.
        self._show_midi = False
        self._show_layout = True

        self._scene = QGraphicsScene(self)
        self._scene.setBackgroundBrush(layout_view.scene_colours()["background"])
        self._view = _ClickableEmulatorView(self._scene)
        self._view.setStyleSheet(layout_view.scene_view_stylesheet())
        theme_signals.themeChanged.connect(self._restyle_canvas)
        self._view.value_provider = self._current_value
        self._view.controlPressed.connect(self._on_control_pressed)
        self._view.valueDragged.connect(self.set_value)
        self._view.viewportResized.connect(self._fit_view)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._view)
        self._rebuild()

    def set_controller(self, controller: str) -> None:
        if controller == self._controller:
            return
        self._controller = controller
        self._metrics = layout_view.metrics_for(controller)
        self._flash_keys.clear()
        self._values.clear()
        self._jog_angles.clear()
        self._active_keys.clear()
        self._live_active_keys.clear()
        self._led_keys.clear()
        self._cell_colours.clear()
        self._light_colours.clear()
        self._rebuild()

    @property
    def controller(self) -> str:
        return self._controller

    def clear_leds(self) -> None:
        """Unlights every LED set with `set_led` (the Atelier redraws a
        scene's whole state at once)."""
        if self._led_keys:
            self._led_keys.clear()
            self._rebuild()

    def set_light_colour(self, key: CellKey, colour: str | None) -> None:
        """`key` lit in `colour` (None = unlit), from the Studio or the Designer."""
        if self._light_colours.get(key) == colour:
            return
        if colour:
            self._light_colours[key] = colour
        else:
            self._light_colours.pop(key, None)
        self._rebuild()

    def light_colour(self, key: CellKey) -> str | None:
        return self._light_colours.get(key)

    def set_cell_colours(self, colours: dict[CellKey, str]) -> None:
        """Resting fill colour per cell (painted pad colours, issue #232)."""
        if colours == self._cell_colours:
            return
        self._cell_colours = dict(colours)
        self._rebuild()

    def _current_value(self, key: CellKey) -> int:
        return self._values.get(key, layout_view._MIDI_DEFAULT)

    def set_show_reference_photo(self, enabled: bool) -> None:
        """Toggle the real-photo backdrop (real-position mode only)."""
        if self._show_reference_photo == enabled:
            return
        self._show_reference_photo = enabled
        self._rebuild()

    def set_layers(self, photo: bool, midi: bool, layout: bool) -> None:
        """Show the given display layers (see gui/layer_toggles.py)."""
        if (self._show_reference_photo, self._show_midi, self._show_layout) == (photo, midi, layout):
            return
        self._show_reference_photo, self._show_midi, self._show_layout = photo, midi, layout
        self._rebuild()

    def set_active(self, key: CellKey, active: bool) -> None:
        """Persistent "toggled on" highlight (phase 5 slice 1) -- called by
        ControllerEmulatorView after resolving a click against the loaded
        config's toggle-behaviour mappings (gui/output_state.py). A no-op
        rebuild is skipped when the state doesn't actually change, same
        discipline as set_value()."""
        is_active = key in self._active_keys
        if is_active == active:
            return
        if active:
            self._active_keys.add(key)
        else:
            self._active_keys.discard(key)
        self._rebuild()

    def set_live_active(self, key: CellKey, active: bool) -> None:
        """Persistent "held down" highlight from a live MIDI Note On/Off --
        the same amber look as set_active()'s click-driven toggle state, but
        a separate set so the two don't stomp each other (see
        _live_active_keys)."""
        if (key in self._live_active_keys) == active:
            return
        if active:
            self._live_active_keys.add(key)
        else:
            self._live_active_keys.discard(key)
        self._rebuild()

    def set_led(self, key: CellKey, active: bool) -> None:
        """Latched LED highlight from output-direction MIDI (Serato lighting
        the control up). Same amber look as set_live_active() but a separate
        set -- see the _led_keys comment."""
        if (key in self._led_keys) == active:
            return
        if active:
            self._led_keys.add(key)
        else:
            self._led_keys.discard(key)
        self._rebuild()

    def set_value(self, key: CellKey, value: int) -> None:
        """Drag-to-set a knob/fader/jog glyph (phase 3) -- reuses
        draw_control_glyph()'s existing knob-rotation/fader-thumb math via
        _rebuild(), the same way ControllerLayoutView's own set_value()
        (live MIDI values) already does."""
        if self._values.get(key) == value:
            return
        self._values[key] = value
        self._rebuild()

    def spin_jog(self, key: CellKey, delta_ticks: int) -> None:
        """Turn a jog glyph's notch by ``delta_ticks`` signed relative MIDI
        ticks, integrated into a running 0..360 angle -- the live-MIDI
        counterpart to the drag gesture, mirroring
        ControllerLayoutView.spin_jog. No-op for a zero delta."""
        if not delta_ticks:
            return
        current = self._jog_angles.get(key, 0.0)
        self._jog_angles[key] = (
            current + delta_ticks * layout_view._JOG_DEGREES_PER_TICK
        ) % 360.0
        self._rebuild()

    def flash_key(self, key: CellKey) -> None:
        self._flash(key)

    def _on_control_pressed(self, key: CellKey) -> None:
        self.flash_key(key)
        self.controlPressed.emit(key)

    def _restyle_canvas(self, *_args: object) -> None:
        self._view.setStyleSheet(layout_view.scene_view_stylesheet())
        self._rebuild()

    def _rebuild_scene(self) -> None:
        self._scene.clear()
        self._scene.setBackgroundBrush(layout_view.scene_colours()["background"])
        if not self._controller:
            self._real_position_mode = False
            self._scene.setSceneRect(self._scene.itemsBoundingRect().adjusted(-10, -10, 10, 10))
            return
        markers = layout_view.real_position_markers(self._controller)
        self._real_position_mode = bool(markers)
        if markers:
            self._rebuild_real_position(markers)
        elif self._show_layout:
            self._rebuild_classic_grid()
        else:
            self._scene.setSceneRect(0, 0, 1, 1)

    def _rebuild_real_position(self, markers: list[layout_view.RealPositionMarker]) -> None:
        """Identical rendering to ControllerLayoutView's own real-position
        mode (same markers, same rects, same glyphs) -- see
        layout_view.real_position_markers()'s docstring for why this is a
        shared function rather than two independently-drifting layouts.
        No deck-usage coloring here (this schematic has no loaded-mapping
        concept beyond the dry-run status label below it): a marker rests
        at its own semantic color, like Controller Images, and flashes
        white on press."""
        if self._show_midi:
            pixmap = layout_view.draw_midi_photo(self._scene, self._controller)
            if pixmap is not None:
                self._scene.setSceneRect(0, 0, pixmap.width(), pixmap.height())
                self._fit_view()
                return
        canvas_w, canvas_h = layout_view._reference_canvas_size(self._controller)
        photo_shown = self._show_reference_photo and layout_view.draw_reference_photo(
            self._scene, self._controller
        )
        for marker in markers if self._show_layout else ():
            # A right-pad-grid marker ("Pad 3 (R)") shares its *schematic*
            # CellKey with the left one (marker.key) by design -- see
            # real_position_markers()'s docstring -- but using that same
            # key here would flash/resolve BOTH physical grids together on
            # a single click, exactly the "pressing a button on one deck
            # also activates the second deck" the maintainer reported while
            # testing this emulator. This view has no cross-tab navigation
            # to preserve (unlike ControllerLayoutView), so it's free to use
            # a distinct *presentation* key per physical side instead;
            # layout.resolve_side_aware_variant() (used below in _resolve
            # via ControllerEmulatorView, and by LiveSendControl) knows how
            # to resolve this key back to the correct deck's real trigger.
            key = (
                (marker.key[0], marker.key[1], marker.label)
                if marker.label.endswith(layout_mod._RIGHT_GRID_SUFFIX)
                else marker.key
            )
            rect = marker.rect
            bg_item: QGraphicsRectItem | QGraphicsEllipseItem = (
                QGraphicsEllipseItem(rect) if marker.shape == "circle" else QGraphicsRectItem(rect)
            )
            if key in self._flash_keys:
                bg_item.setBrush(layout_view._FLASH_BRUSH)
                bg_item.setPen(layout_view._BORDER_PEN)
            elif (
                key in self._active_keys
                or key in self._live_active_keys
                or key in self._led_keys
            ):
                active = QColor(layout_view._ACTIVE_BORDER_PEN.color())
                active.setAlpha(layout_view._ACTIVE_FILL_ALPHA)
                bg_item.setBrush(QBrush(active))
                bg_item.setPen(layout_view._ACTIVE_BORDER_PEN)
            else:
                lit = self._light_colours.get(key)
                resting = QColor(lit or self._cell_colours.get(key, marker.color))
                # A thinner wash when a photo sits behind it (keeps the real
                # control legible), the fuller fill on the blank canvas; a light stands out.
                resting.setAlpha(230 if lit else 30 if photo_shown else 90)
                bg_item.setBrush(QBrush(resting))
                bg_item.setPen(QPen(QColor(lit), 3) if lit else layout_view._BORDER_PEN)
            bg_item.setData(_KEY_ROLE, key)
            bg_item.setData(_KIND_ROLE, marker.visual_kind)
            bg_item.setToolTip(f"{self._controller} — {marker.label}")
            self._scene.addItem(bg_item)

            glyph_size = layout_view.glyph_size_for(self._metrics, marker.visual_kind)
            glyph_x = rect.center().x() - glyph_size / 2 - 8
            glyph_y = rect.center().y() - glyph_size / 2 - 8
            layout_view.draw_control_glyph(
                self._scene, self._metrics, glyph_x, glyph_y, marker.visual_kind, key,
                self._values.get(key), key in self._flash_keys,
                self._jog_angles.get(key),
            )
        self._scene.setSceneRect(0, 0, canvas_w, canvas_h)
        self._fit_view()

    def _rebuild_classic_grid(self) -> None:
        """A controller with no gui/geometry.CONTROL_GEOMETRY entries --
        the same uniform-card fallback ControllerLayoutView's classic mode
        uses, unchanged from before real-position mode existed."""
        m = self._metrics
        col_step = m.cell_w + m.margin
        row_step = m.half_h + m.margin
        small_font = QFont()
        small_font.setPointSize(7)
        for cell in layout_mod.build_layout(self._controller):
            x = cell.col * col_step
            y = cell.row * row_step
            rect = QGraphicsRectItem(QRectF(0, 0, m.cell_w, m.half_h))
            rect.setPos(x, y)
            painted = self._light_colours.get(cell.key) or self._cell_colours.get(cell.key)
            rect.setBrush(QBrush(QColor(painted)) if painted else layout_view._UNUSED_BRUSH)
            rect.setPen(
                layout_view._ACTIVE_BORDER_PEN
                if (
                    cell.key in self._active_keys
                    or cell.key in self._live_active_keys
                    or cell.key in self._led_keys
                )
                else layout_view._BORDER_PEN
            )
            rect.setData(_KEY_ROLE, cell.key)
            rect.setData(_KIND_ROLE, cell.visual_kind)
            rect.setToolTip(f"{cell.key[0]} — {cell.key[1]} {cell.label}")
            self._scene.addItem(rect)
            layout_view.draw_control_glyph(
                self._scene, m, x, y, cell.visual_kind, cell.key,
                self._values.get(cell.key), cell.key in self._flash_keys,
                self._jog_angles.get(cell.key),
            )
            label = QGraphicsSimpleTextItem(layout_view._elide(cell.label, 24))
            label.setFont(small_font)
            label.setPos(x + m.label_x, y + 2)
            label.setBrush(QColor("#f3f6fb"))
            label.setData(_KEY_ROLE, cell.key)
            self._scene.addItem(label)
        self._scene.setSceneRect(self._scene.itemsBoundingRect().adjusted(-10, -10, 10, 10))

    def _fit_view(self) -> None:
        """Auto-fits to the available window space in real-position mode
        (matching ControllerLayoutView's own auto-fit); a no-op for the
        classic grid, which keeps its existing natural-size behavior."""
        if not self._real_position_mode:
            return
        self._view.resetTransform()
        self._view.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)


LIGHT_FLASH_MS = 150  # act: the controller's light shows this long before the press goes to the software


class ControllerEmulatorView(QWidget):
    """Dock content for the Controller Emulator: pick a controller, click its
    schematic, see what the currently loaded mapping resolves that trigger
    to. Dry-run resolution always happens; a click additionally sends a real
    MIDI message to a chosen output port when the embedded LiveSendControl
    (gui/live_send.py) is switched on (default off) -- see that module's
    docstring for why every layout surface uses the same widget/default.

    ``sync_set_provider`` returns a controller's sync set for the active
    scene, so its saved pad colours show up again (issue #232);
    ``padColoursSaveRequested`` asks the owner to store painted colours."""

    padColoursSaveRequested = Signal(str, object)  # controller, dict[PadSlot, PadColour]

    def __init__(
        self,
        config_provider: Callable[[], MidiConfig | None],
        initial_controller: str | None = None,
        parent: QWidget | None = None,
        sync_set_provider: Callable[[str], ControllerSyncSet | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._config_provider = config_provider
        self._sync_set_provider = sync_set_provider
        # Phase 5 slice 1 (gui/output_state.py): on/off state per key,
        # tracked only for keys that resolve to a behaviour="toggle" click
        # mapping in the loaded config. Cleared on controller switch (the
        # keys are meaningless across controllers) but NOT on every config
        # reload -- same "no persistent state beyond one clicked value"
        # tradeoff phase 3's continuous _values dict already accepted, and
        # a real limitation if the user swaps to a differently-mapped
        # config without switching controllers first.
        self._toggle_active: dict[CellKey, bool] = {}
        # Phase 5, slice 2 (gui/pad_mode.py): the pad-mode page the user
        # last selected in this instance, per grid side ("" left / " (R)"
        # right). A pad click resolves against that mode's bank instead of
        # pick_default_variant()'s lowest. _pad_mode_button_key remembers
        # which mode button is currently lit for each side so it can be
        # un-lit on a switch. Both cleared on controller change.
        self._pad_mode: dict[str, str] = {}
        self._pad_mode_button_key: dict[str, CellKey] = {}
        # Phase 5, slice 2 continued: SHIFT-held state. Clicking a SHIFT
        # cell toggles it; while on, an ambiguous cell resolves to its
        # +SHIFT variant (prefer_shift threaded into pick_default_variant).
        # Instance-wide (real hardware has a SHIFT per deck, but the
        # emulator's discrete model treats it as one latched modifier).
        # Cleared on controller change.
        self._shift_held = False
        self._shift_key: CellKey | None = None
        # Phase 5, "selected/off" slice (gui/output_state.py's is_radio_group):
        # for a mutually-exclusive set of output mappings sharing a
        # (deck_id, tag) -- every auto_loop_specific_length slot on a deck,
        # where "selected" and "off" collide at value 0 -- clicking one
        # member makes it the selected one and every sibling "off". Tracked
        # per group so a later click un-lights the previous member.
        self._selected_slot: dict[tuple[str, str], str] = {}
        self._selected_cell: dict[tuple[str, str], CellKey] = {}

        self._combo = QComboBox()
        self._combo.addItems(catalog.CONTROLLER_NAMES)

        initial = initial_controller if initial_controller in catalog.CONTROLLER_NAMES else (
            catalog.CONTROLLER_NAMES[0] if catalog.CONTROLLER_NAMES else ""
        )
        if initial:
            self._combo.setCurrentText(initial)
        # Connected after the initial selection so constructing with a
        # specific initial_controller (see MainWindow._create_emulator_instance)
        # doesn't fire a redundant _on_controller_changed before self._emulator
        # exists.
        self._combo.currentTextChanged.connect(self._on_controller_changed)

        self._emulator = EmulatorLayoutView(initial)
        self._emulator.controlPressed.connect(self._on_control_pressed)

        # The display layers (gui/layer_toggles.py): the real Controller
        # photo (on by default) and the Layout markers, or the MIDI picture
        # alone. The old checkbox name stays as an alias.
        self._layers = LayerToggles(controller=True, midi=False, layout=True)
        self._layers.changed.connect(self._sync_layers)
        self._photo_checkbox = self._layers.controller_box
        self._sync_layers()

        self._status_label = QLabel(self.tr("Click a control to see what it resolves to."))
        self._status_label.setWordWrap(True)
        # A pad's light belongs to the DJ software, not to the press (Serato
        # keeps a hot cue pad lit): say which is which.
        self.legend_label = QLabel(
            self.tr(
                "Outline: pressed on your controller. Fill: a light your DJ software sent to the "
                "monitor port. When Serato drives the controller itself, its pad lights don't reach the app."
            )
        )
        self.legend_label.setWordWrap(True)
        self.legend_label.setObjectName("emulatorLegend")
        # The Atelier's inspector (issue #413, step 2): the clicked control
        # as a feature object, raw MIDI underneath.
        self.feature_card = FeatureCard()

        self._live_send = LiveSendControl()

        # Mirroring, one switch per direction: the app shows the real controller (listen), or the real
        # controller does what is clicked here (act: its light, and the press in the DJ software).
        self.listen_button = chip(QPushButton(self.tr("Mirror my controller")), "import")
        self.listen_button.setCheckable(True)
        self.listen_button.setChecked(True)
        self.listen_button.setToolTip(
            self.tr(
                "On: what you press, turn and light on your controller shows here live; "
                "its pad mode and SHIFT follow the real ones"
            )
        )
        self.act_button = chip(QPushButton(self.tr("Act on my controller")), "export")
        self.act_button.setCheckable(True)
        self.act_button.setToolTip(
            self.tr(
                "On: a click here lights that button on your controller, then presses it in your DJ software "
                "(the port picked under Live send)"
            )
        )
        self.act_button.toggled.connect(self._live_send.set_active)
        self.led_sender: Callable[..., None] | None = None  # tests inject one; else midi_io.send_midi_message
        self.output_ports: Callable[[], list[str]] | None = None  # tests inject one; else the system's

        self._pad_colours = PadColourPanel()
        self._pad_colours.coloursChanged.connect(self._show_pad_colours)
        self._pad_colours.saveRequested.connect(self.padColoursSaveRequested)
        self._load_pad_colours(initial)

        # This dock had no scroll protection at all -- the same gap issue
        # #19's audit already found and fixed in the three fixed tool docks
        # (v0.47.82) and the Controller Images toolbar row (v0.47.91), just
        # not yet checked here since a Controller Emulator instance is
        # created dynamically, not one of MainWindow's fixed docks. Confirmed
        # via geometry, not just eyeballing: at 420x320 and 320x240 this
        # dock's own geometry extended past the window's edge (e.g. right
        # edge 516 in a 420-wide window), silently clipping its title bar
        # (Undock/Close, built by MainWindow._build_emulator_dock_title_bar)
        # along with it -- the exact same "aggregate minimum exceeds the
        # window, QMainWindow lets the dock overflow instead of shrinking"
        # bug as MidiClockView/MetronomeView before their v0.47.82 fix. Same
        # fix: wrap the whole content in a QScrollArea (widgetResizable),
        # which reports a small minimumSizeHint regardless of the schematic's
        # real size, letting the dock actually shrink to fit instead of
        # overflowing. A plain QScrollArea, not scroll_utils.AutoSizeScrollArea
        # -- there is no elastic sibling here whose height needs tracking
        # (self._emulator is itself the one stretch=1 widget inside the
        # scrolled content, not a sibling of the scroll area).
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        combo_row = QHBoxLayout()
        combo_row.addWidget(self._combo, 1)
        combo_row.addWidget(help_button(self, *help_texts.CONTROLLER_EMULATOR))
        content_layout.addLayout(combo_row)
        content_layout.addWidget(self._layers)
        mirror_row = QHBoxLayout()
        mirror_row.addWidget(self.listen_button)
        mirror_row.addWidget(self.act_button)
        mirror_row.addStretch(1)
        content_layout.addLayout(mirror_row)
        content_layout.addWidget(self._live_send)
        content_layout.addWidget(self._pad_colours)
        content_layout.addWidget(self._emulator, 1)
        content_layout.addWidget(self._status_label)
        content_layout.addWidget(self.legend_label)
        content_layout.addWidget(self.feature_card)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        # each emulator on a faceplate of its own while the DJ shows it as hardware (kept by its controller)
        self.emulator_machine = machine.enclose(
            scroll, self.current_controller() or self.tr("Controller Emulator"),
            lambda: machine.EMULATOR + self.current_controller(),
        )
        self._combo.currentTextChanged.connect(self._follow_machine_name)
        layout.addWidget(self.emulator_machine)

    def _follow_machine_name(self, name: str) -> None:
        self.emulator_machine.setTitle(name or self.tr("Controller Emulator"))
        machine.refresh()  # its switch is its controller's

    def current_controller(self) -> str:
        """The controller currently selected in this instance -- used by
        MainWindow to persist which controllers had an open emulator
        instance (see MainWindow.closeEvent/_restore_user_layout)."""
        return self._combo.currentText()

    def flash_live_hit(self, hit: catalog.ControlInfo) -> None:
        """Briefly flash the marker a live MIDI hit resolves to, but only
        when `hit` belongs to the controller this instance currently shows
        -- the emulator's own dry-run resolution stays click-driven, this is
        just the same passive "a real pad lit up" feedback the schematic
        By... tabs and Controller Images already give on a live hit
        (MainWindow._on_live_midi_event). No-op otherwise, so MainWindow can
        call it unconditionally for every open emulator dock.

        Uses layout.presentation_key_for_hit() -- the same side-aware key
        EmulatorLayoutView stores on its markers -- so a right-tray (deck
        2/4) hit flashes only the right marker, never both sides."""
        if hit.controller != self._combo.currentText() or not self.listen_button.isChecked():
            return
        self._emulator.flash_key(layout_mod.presentation_key_for_hit(hit))

    def begin_batch(self) -> None:
        """Coalesce the redraws of one batch of live MIDI (gui/deferred_rebuild.py)."""
        self._emulator.begin_batch()

    def end_batch(self) -> None:
        self._emulator.end_batch()

    def set_live_active_from_hit(self, hit: catalog.ControlInfo, active: bool) -> None:
        """Persistent "held down" amber highlight from a live Note On
        (active=True) / Note Off (active=False), self-filtered to this
        instance's controller -- the counterpart to flash_live_hit()'s
        transient pulse. Left click-driven dry-run resolution and the
        phase-5 toggle state untouched (EmulatorLayoutView keeps them in a
        separate set)."""
        if hit.controller != self._combo.currentText() or not self.listen_button.isChecked():
            return
        key = layout_mod.presentation_key_for_hit(hit)
        self._emulator.set_live_active(key, active)
        self._follow_real_state(key, active)

    def set_led_from_hit(self, hit: catalog.ControlInfo, active: bool) -> None:
        """Latched LED-lit amber highlight from an output-direction MIDI note
        (Serato -> device), self-filtered to this instance's controller. The
        counterpart to set_live_active_from_hit() for the "out" direction --
        EmulatorLayoutView keeps the LED state in its own set."""
        if hit.controller != self._combo.currentText() or not self.listen_button.isChecked():
            return
        self._emulator.set_led(layout_mod.presentation_key_for_hit(hit), active)

    def show_light(self, feature: Feature, colour: str | None) -> CellKey | None:
        """A colour picked in the Studio or the Designer for `feature`, shown on
        this virtual controller when it is the same model (gui/pad_light.py).
        Returns the cell lit, or None."""
        if feature.controller != self._combo.currentText():
            return None
        event_type = "Control Change" if feature.input.kind == "CC" else "Note On"
        hits = [
            hit
            for hit in catalog.lookup(str(feature.input.channel), event_type, str(feature.input.number))
            if hit.controller == feature.controller
        ]
        if not hits:
            return None
        key = layout_mod.presentation_key_for_hit(hits[0])
        self._emulator.set_light_colour(key, colour or None)
        return key

    def spin_jog_from_key(self, key: CellKey, delta_ticks: int) -> None:
        """Turn this instance's jog glyph from a live relative jog-turn CC,
        self-filtered to the controller it shows (jog `key`s already carry
        their controller as `key[0]`, e.g. ("XDJ-XZ", "DISPLAY",
        "Jog wheel")). No-op otherwise, so MainWindow can call it over every
        open dock unconditionally, like flash_live_hit."""
        if key[0] != self._combo.currentText() or not self.listen_button.isChecked():
            return
        self._emulator.spin_jog(key, delta_ticks)

    def set_value_from_key(self, key: CellKey, value: int) -> None:
        """Move this instance's fader or knob glyph from a live value (`gui/live_values`), self-filtered to the
        controller it shows while it listens, like spin_jog_from_key."""
        if key[0] != self._combo.currentText() or not self.listen_button.isChecked():
            return
        self._emulator.set_value(key, value)

    def _follow_real_state(self, key: CellKey, pressed: bool) -> None:
        """Mirror: the real SHIFT held or let go, a real pad mode button pressed, set the same state here."""
        if key[2].removesuffix(" (R)") == "SHIFT":
            if pressed != self._shift_held:
                self._toggle_shift(key)
        elif pressed:
            self._select_pad_mode(key)

    def refresh_controllers(self) -> None:
        """Repopulates the controller combo from the live registry -- call
        after a controller is registered/replaced mid-session (see
        MainWindow._on_controller_applied), since CONTROLLER_NAMES was only
        read once at __init__ time otherwise."""
        current = self._combo.currentText()
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.addItems(catalog.CONTROLLER_NAMES)
        restored = self._combo.findText(current)
        self._combo.setCurrentIndex(max(restored, 0))
        self._combo.blockSignals(False)
        new_current = self._combo.currentText()
        if new_current:
            self._emulator.set_controller(new_current)

    def _sync_layers(self) -> None:
        """Offer the layers the shown controller has, then draw the ticked ones."""
        controller = self._emulator._controller
        measured = bool(controller) and bool(layout_view.real_position_markers(controller))
        self._layers.set_available(
            photo=measured and layout_view.reference_pixmap(controller) is not None,
            midi=measured and layout_view.midi_pixmap(controller) is not None,
            layout=True,
        )
        self._emulator.set_layers(*self._layers.state())

    def _on_controller_changed(self, name: str) -> None:
        if not name:
            return
        self._emulator.set_controller(name)
        self._sync_layers()
        self._load_pad_colours(name)
        self._toggle_active.clear()
        self._pad_mode.clear()
        self._pad_mode_button_key.clear()
        self._shift_held = False
        self._shift_key = None
        self._selected_slot.clear()
        self._selected_cell.clear()
        self._status_label.setText(self.tr("Click a control to see what it resolves to."))
        self.feature_card.set_feature(None)

    def _load_pad_colours(self, controller: str) -> None:
        """Shows the Pad colours row for ``controller`` (if it has a
        documented palette), starting from the colours its sync set holds."""
        palette = pad_colours.palette_for(controller)
        sync_set = self._sync_set_provider(controller) if palette and self._sync_set_provider else None
        saved = pad_colours.colours_from_messages(palette, sync_set.messages) if sync_set else {}
        self._pad_colours.set_controller(controller, saved)

    def reload_pad_colours(self) -> None:
        """Re-reads the shown controller's saved colours (after a save or a
        scene switch)."""
        self._load_pad_colours(self._combo.currentText())

    def _show_pad_colours(self) -> None:
        """Tints the pad cells with the colours of the picked deck/mode/layer."""
        controller = self._emulator._controller
        shown = self._pad_colours.shown_colours() if self._pad_colours.palette else {}
        colours: dict[CellKey, str] = {}
        if shown:
            for cell in layout_mod.build_layout(controller):
                number = pad_colours.pad_number(cell.label) if cell.key[1] == "PAD" else None
                if number in shown:
                    colours[cell.key] = shown[number].swatch
        self._emulator.set_cell_colours(colours)

    def _paint_pad(self, key: CellKey) -> str | None:
        """While *Paint* is on, a pad click colours that pad instead of
        resolving it; returns the status text, or ``None`` when the click
        isn't a paint (Paint off, or not a pad)."""
        number = pad_colours.pad_number(key[2]) if key[1] == "PAD" else None
        if not self._pad_colours.is_painting() or number is None:
            return None
        painted = self._pad_colours.paint(number)
        if painted is None:
            return self.tr("{pad}: no such pad on this controller.").format(pad=key[2])
        slot, colour = painted
        message = self._pad_colours.palette.message_for(slot, colour)
        template = (
            self.tr("Deck {deck} Pad {pad} (mode {mode} +SHIFT) → {colour} (ch{channel} NOTE {note} velocity {velocity})")
            if slot.shift
            else self.tr("Deck {deck} Pad {pad} (mode {mode}) → {colour} (ch{channel} NOTE {note} velocity {velocity})")
        )
        text = template.format(
            deck=slot.deck,
            pad=slot.pad,
            mode=slot.mode,
            colour=colour.name,
            channel=message.channel,
            note=message.data1,
            velocity=message.data2,
        )
        port = self._live_send.selected_port() if self._live_send.is_active() else None
        if port:
            from djmidi.midi_io import send_midi_message

            try:
                send_midi_message(
                    output_port_name=port, event_type=message.event_type,
                    channel_1_based=message.channel, data1=message.data1, data2=message.data2,
                )
                text += self.tr("  [LIVE SENT]")
            except Exception as exc:  # noqa: BLE001 - a failing port is reported, not raised
                text += self.tr("  [send failed: {error}]").format(error=exc)
        return text

    def _toggle_shift(self, key: CellKey) -> str:
        """A SHIFT cell was clicked: flip the instance-wide SHIFT-held
        state, keep the button lit while it's on, and return a status
        suffix. ``""`` if ``key`` isn't a SHIFT cell."""
        if key[2].removesuffix(" (R)") != "SHIFT":
            return ""
        self._shift_held = not self._shift_held
        self._shift_key = key if self._shift_held else None
        self._emulator.set_active(key, self._shift_held)
        return self.tr("  [SHIFT held]") if self._shift_held else self.tr("  [SHIFT released]")

    def _current_pad_mode_token(self, key: CellKey) -> str | None:
        """The pad-variant name substring pad resolution should prefer for
        ``key``'s grid side, given what pad-mode button was last clicked in
        this instance -- ``None`` for a non-pad key or an untouched grid."""
        if key[1] != "PAD":
            return None
        return self._pad_mode.get(pad_mode_mod.grid_side(key[2]))

    def _select_pad_mode(self, key: CellKey) -> str:
        """A pad-mode-select button was clicked: record its mode for that
        grid side, move the lit highlight from the previous mode button to
        this one, and return a status suffix. ``""`` if ``key`` isn't a
        pad-mode button."""
        token = pad_mode_mod.mode_token_for_button(key[0], key[2], self._shift_held)
        if token is None:
            return ""
        side = pad_mode_mod.grid_side(key[2])
        previous = self._pad_mode_button_key.get(side)
        if previous is not None and previous != key:
            self._emulator.set_active(previous, False)
        self._pad_mode[side] = token
        self._pad_mode_button_key[side] = key
        self._emulator.set_active(key, True)
        return self.tr("  [pad mode set: {mode}]").format(mode=key[2].removesuffix(" (R)"))

    def _on_control_pressed(self, key: CellKey) -> None:
        painted = self._paint_pad(key)
        if painted is not None:
            self._status_label.setText(painted)
            return
        text = self._resolve(key)
        self._show_feature(key)  # before a mode/SHIFT click changes the state it reads
        text += self._apply_output_state(key)
        text += self._select_pad_mode(key)
        text += self._toggle_shift(key)
        if self.act_button.isChecked() and self._light_on_controller(key):
            text += self.tr("  [lit on your controller]")
            QTimer.singleShot(LIGHT_FLASH_MS, lambda k=key: self._finish_act(k))
            self._status_label.setText(text)
            return
        sent = self._live_send.resolve_and_send(key[0], key)
        if sent is not None:
            text += self.tr("  [LIVE SENT: ch{channel} {kind} {data1}]").format(
                channel=sent.channels[0] if sent.channels else "?", kind=sent.note_or_cc, data1=sent.data1
            )
        self._status_label.setText(text)

    def _controller_port(self) -> str | None:
        from djmidi import midi_io

        ports = (self.output_ports or midi_io.list_output_ports)()
        return resolve_output_port(ControllerSyncSet(self._combo.currentText()), ports)

    def _send_led(self, port: str, channel: int, note: int, value: int) -> None:
        from djmidi import midi_io

        sender = self.led_sender or midi_io.send_midi_message
        sender(output_port_name=port, event_type="Note On", channel_1_based=channel, data1=note, data2=value)

    def _light_on_controller(self, key: CellKey) -> bool:
        """Act: light `key`'s LED on the real controller (its own port); False when it has none or is unplugged."""
        feature = self.feature_for_key(key)
        led = feature.led if feature is not None else None
        port = self._controller_port() if led is not None else None
        if led is None or not port:
            return False
        try:
            self._send_led(port, led.channel, led.note, led.on_value)
        except Exception:  # noqa: BLE001 - a controller unplugged meanwhile
            return False
        self._acting = (port, led.channel, led.note, led.off_value)
        return True

    def _finish_act(self, key: CellKey) -> None:
        """The light goes out, then the press reaches the DJ software (which may light it again itself)."""
        acting, self._acting = getattr(self, "_acting", None), None
        if acting is not None:
            port, channel, note, off = acting
            with contextlib.suppress(Exception):  # a controller unplugged meanwhile
                self._send_led(port, channel, note, off)
        self._live_send.resolve_and_send(key[0], key)

    def _apply_output_state(self, key: CellKey) -> str:
        """Phase 5's output-alias work (gui/output_state.py): finds `key`'s
        click mapping in the loaded config (if any) and reports its paired
        output mapping's aliases in the status text -- returns "" for any
        other key (no config loaded, or no click mapping at this trigger),
        leaving _resolve()'s own dry-run text as the sole output. Kept
        separate from _resolve() (which several tests call repeatedly as a
        pure read-only helper) so only an actual click ever flips state.

        A behaviour="toggle" mapping (slice 1) gets the full stateful
        treatment: flips a tracked on/off state, reflects it as a
        persistent highlight via EmulatorLayoutView.set_active(), and
        resolves the exact alias for the new state. Any other mapping with
        real output aliases (slice 1's immediate follow-up) gets a
        read-only listing of the whole alias set instead -- e.g. the
        confirmed selected/off value-collision case, where this project
        has no state yet to decide which one currently applies."""
        entry = layout_mod.resolve_side_aware_variant(
            key[0], key, self._current_pad_mode_token(key), self._shift_held
        )
        config = self._config_provider()
        if entry is None or config is None:
            return ""
        channel = entry.channels[0] if entry.channels else "?"
        trigger = (channel, _EVENT_TYPE_FOR_KIND[entry.note_or_cc], entry.data1)
        groups = build_mapping_groups(config)
        click_group = next(
            (
                group
                for group in groups
                if group.event == "click" and (group.channel, group.event_type, group.control_no) == trigger
            ),
            None,
        )
        if click_group is None:
            return ""
        output_group = find_output_group(groups, click_group)
        if is_toggle_group(click_group):
            new_state = not self._toggle_active.get(key, False)
            self._toggle_active[key] = new_state
            self._emulator.set_active(key, new_state)
            alias = resolve_toggle_alias(output_group, new_state)
            if alias is not None:
                template = (
                    self.tr("  [TOGGLED ON: output alias '{name}' = {value}]")
                    if new_state
                    else self.tr("  [TOGGLED OFF: output alias '{name}' = {value}]")
                )
                return template.format(name=alias.name, value=alias.value)
            return self.tr("  [TOGGLED ON]") if new_state else self.tr("  [TOGGLED OFF]")
        if is_radio_group(output_group):
            group_key = radio_group_key(click_group)
            previous = self._selected_cell.get(group_key)
            if previous is not None and previous != key:
                self._emulator.set_active(previous, False)
            self._selected_slot[group_key] = click_group.slot_id
            self._selected_cell[group_key] = key
            self._emulator.set_active(key, True)
            return self.tr("  [SELECTED: {tag} deck {deck} slot {slot} — siblings now 'off']").format(
                tag=click_group.tag, deck=click_group.deck_id, slot=click_group.slot_id
            )
        aliases_text = describe_output_aliases(output_group)
        if aliases_text:
            return self.tr("  [output aliases: {aliases}]").format(aliases=aliases_text)
        return ""

    def feature_for_key(self, key: CellKey) -> Feature | None:
        """The atelier feature `key` stands for right now: the same variant
        `_resolve` picks (this side's deck, the latched pad mode and SHIFT)."""
        entry = layout_mod.resolve_side_aware_variant(
            key[0], key, self._current_pad_mode_token(key), self._shift_held
        )
        if entry is None or not entry.channels or not entry.channels[0].isdigit() or not entry.data1.isdigit():
            return None
        return feature_for_message(
            key[0], _EVENT_TYPE_FOR_KIND[entry.note_or_cc], int(entry.channels[0]), int(entry.data1)
        )

    def _show_feature(self, key: CellKey) -> None:
        feature = self.feature_for_key(key)
        self.feature_card.set_feature(feature, unresolved=None if feature else f"{key[1]} {key[2]}")

    def _resolve(self, key: CellKey) -> str:
        # resolve_side_aware_variant (not a plain reverse_lookup() +
        # pick_default_variant()) so a right-pad-grid marker's key (e.g.
        # (controller, "PAD", "Pad 3 (R)")) resolves to *that* grid's real
        # deck (2/4) instead of always falling back to the left grid's.
        entry = layout_mod.resolve_side_aware_variant(
            key[0], key, self._current_pad_mode_token(key), self._shift_held
        )
        if entry is None:
            return self.tr("{section} {name}: no raw MIDI trigger known for this control.").format(
                section=key[1], name=key[2]
            )
        channel = entry.channels[0] if entry.channels else "?"
        trigger = f"ch{channel} {entry.note_or_cc} {entry.data1}"
        config = self._config_provider()
        if config is None:
            return self.tr("{section} {name} → {trigger} (no mapping loaded)").format(
                section=key[1], name=key[2], trigger=trigger
            )
        functions = _dry_run_lookup(config).get(
            (channel, _EVENT_TYPE_FOR_KIND[entry.note_or_cc], entry.data1), []
        )
        if not functions:
            return self.tr("{section} {name} → {trigger}: not mapped in the loaded config").format(
                section=key[1], name=key[2], trigger=trigger
            )
        return f"{key[1]} {key[2]} → " + "; ".join(functions)


__all__ = ["ControllerEmulatorView", "EmulatorLayoutView"]
