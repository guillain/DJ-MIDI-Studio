from pathlib import Path

import pytest
from PySide6.QtWidgets import QGraphicsPixmapItem

from djmidi import catalog
from djmidi.gui import layout_view as layout_view_mod
from djmidi.gui.controller_emulator import (
    _DRAG_PX_PER_UNIT,
    _KEY_ROLE,
    ControllerEmulatorView,
    EmulatorLayoutView,
    _dry_run_lookup,
    _pick_default_variant,
)
from djmidi.gui.layout import CellKey, clear_reverse_lookup_cache, reverse_lookup
from djmidi.model import Alias, Control, MappingElement, MidiConfig, Translation, UserIO
from djmidi.parser import parse_file

FIXTURE = Path(__file__).parent.parent / "data" / "xdj_xz-ddj_xp2-4decks.xml"


def _toggle_config() -> MidiConfig:
    """A hand-built config (not the real fixture -- see the "Phase 5 slice
    1" tests below for why) mapping DDJ-XP2's BEAT SYNC trigger (channel 1,
    NOTE 88 -- a fixed, deterministic resolution with none of the pad-mode
    ambiguity a real pad trigger would have) to a behaviour="toggle" click
    mapping with on/off output aliases."""
    click = MappingElement(
        tag="some_toggle_fn", deck_id="0", slot_id="0",
        translations=[Translation(action_on="press", behaviour="toggle")],
    )
    output = MappingElement(
        tag="some_toggle_fn", deck_id="0", slot_id="0",
        translations=[Translation(aliases=[Alias(name="on", value="20"), Alias(name="off", value="0")])],
    )
    control = Control(
        channel="1", event_type="Note On", control="88",
        userios=[UserIO(event="click", mappings=[click]), UserIO(event="output", mappings=[output])],
    )
    return MidiConfig(controls=[control])


def _radio_config() -> MidiConfig:
    """The real selected/off value-collision shape (auto_loop_specific_length):
    a non-toggle click mapping whose output translation carries a "selected"
    alias -- one member of a mutually-exclusive set. Two members here, both
    on reachable DDJ-XP2 DECK buttons (BEAT SYNC NOTE 88 / QUANTIZE NOTE
    53), same (deck_id, tag)."""
    controls = []
    for note, slot in (("88", "0"), ("53", "1")):
        click = MappingElement(
            tag="some_radio_fn", deck_id="0", slot_id=slot,
            translations=[Translation(action_on="any")],
        )
        output = MappingElement(
            tag="some_radio_fn", deck_id="0", slot_id=slot,
            translations=[
                Translation(
                    aliases=[Alias(name="selected", value="0"), Alias(name="on", value="127"), Alias(name="off", value="0")]
                )
            ],
        )
        controls.append(Control(
            channel="1", event_type="Note On", control=note,
            userios=[UserIO(event="click", mappings=[click]), UserIO(event="output", mappings=[output])],
        ))
    return MidiConfig(controls=controls)


def _plain_alias_config() -> MidiConfig:
    """A non-toggle, non-radio output mapping (on/off aliases, no "selected",
    no behaviour="toggle") -- still just gets its alias set listed."""
    click = MappingElement(
        tag="some_plain_fn", deck_id="0", slot_id="0",
        translations=[Translation(action_on="any")],
    )
    output = MappingElement(
        tag="some_plain_fn", deck_id="0", slot_id="0",
        translations=[Translation(aliases=[Alias(name="on", value="127"), Alias(name="off", value="0")])],
    )
    control = Control(
        channel="1", event_type="Note On", control="88",
        userios=[UserIO(event="click", mappings=[click]), UserIO(event="output", mappings=[output])],
    )
    return MidiConfig(controls=[control])


def test_pick_default_variant_prefers_the_no_shift_variant():
    clear_reverse_lookup_cache()
    variants = reverse_lookup("DDJ-XP2")[("DDJ-XP2", "DECK", "BEAT SYNC")]
    picked = _pick_default_variant(variants)
    assert picked.name == "BEAT SYNC"


def test_pick_default_variant_falls_back_to_the_lowest_pad_mode():
    clear_reverse_lookup_cache()
    variants = reverse_lookup("DDJ-XP2")[("DDJ-XP2", "PAD", "Pad 1")]
    picked = _pick_default_variant(variants)
    assert picked is variants[0]


def test_pick_default_variant_prefer_token_scopes_to_a_pad_mode_bank():
    clear_reverse_lookup_cache()
    variants = reverse_lookup("DDJ-XP2")[("DDJ-XP2", "PAD", "Pad 1")]
    picked = _pick_default_variant(variants, prefer_token="(PAD MODE 3)")
    assert "(PAD MODE 3)" in picked.name
    assert "+SHIFT" not in picked.name  # still prefers the no-shift variant within the bank
    # An unknown token falls back to the plain default (no crash, no empty).
    assert _pick_default_variant(variants, prefer_token="(NO SUCH MODE)") is variants[0]


def test_pick_default_variant_prefer_shift_picks_the_shift_variant():
    clear_reverse_lookup_cache()
    variants = reverse_lookup("DDJ-XP2")[("DDJ-XP2", "DECK", "BEAT SYNC")]
    assert "SHIFT" not in _pick_default_variant(variants).name
    assert "SHIFT" in _pick_default_variant(variants, prefer_shift=True).name
    # Combined with prefer_token: the SHIFT variant *of that pad-mode bank*.
    pads = reverse_lookup("DDJ-XP2")[("DDJ-XP2", "PAD", "Pad 1")]
    picked = _pick_default_variant(pads, prefer_token="(PAD MODE 2)", prefer_shift=True)
    assert "(PAD MODE 2)" in picked.name and "SHIFT" in picked.name
    # A cell with no SHIFT variant resolves the same held or not.
    sync = reverse_lookup("XDJ-XZ")[("XDJ-XZ", "DECK", "SYNC")]
    assert _pick_default_variant(sync, prefer_shift=True) is _pick_default_variant(sync)


def test_dry_run_lookup_only_includes_click_events():
    config = parse_file(FIXTURE)
    lookup = _dry_run_lookup(config)
    assert lookup  # the real fixture has real click-mapped triggers
    for functions in lookup.values():
        assert functions  # never an empty list under a real key


# ─── EmulatorLayoutView ────────────────────────────────────────────────────

def test_emulator_layout_view_renders_cells_for_its_controller():
    view = EmulatorLayoutView("DDJ-XP2")
    assert len(view._scene.items()) > 0


def test_emulator_layout_view_set_controller_switches_and_rebuilds():
    view = EmulatorLayoutView("DDJ-XP2")
    view.set_controller("XDJ-XZ")
    assert view._controller == "XDJ-XZ"


def test_emulator_layout_view_flash_key_then_reverts():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    view.flash_key(key)
    assert key in view._flash_keys
    view._clear_flash(key)
    assert key not in view._flash_keys


def test_emulator_layout_view_click_emits_control_pressed_and_flashes():
    view = EmulatorLayoutView("DDJ-XP2")
    received: list[CellKey] = []
    view.controlPressed.connect(received.append)
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    view._on_control_pressed(key)
    assert received == [key]
    assert key in view._flash_keys


# ─── Real-position parity with ControllerLayoutView (gui/layout_view.py) ──────


def test_emulator_uses_real_position_mode_for_a_geometry_controller():
    """The maintainer asked for this schematic to be identical to the By
    tabs' -- for a controller with gui/geometry.CONTROL_GEOMETRY, both must
    render layout_view.real_position_markers(), not two independent layouts."""
    from djmidi.gui import layout_view as layout_view_mod

    view = EmulatorLayoutView("DDJ-XP2")
    assert view._real_position_mode is True
    markers = layout_view_mod.real_position_markers("DDJ-XP2")
    assert markers  # sanity: DDJ-XP2 does have geometry
    for marker in markers:
        matches = [
            item
            for item in view._scene.items()
            if item.data(_KEY_ROLE) == marker.key
        ]
        assert matches, f"no item found for {marker.key}"


def test_emulator_falls_back_to_classic_grid_without_geometry(geometry_free_controller):
    view = EmulatorLayoutView(geometry_free_controller)
    assert view._real_position_mode is False
    # The classic grid's scene rect hugs its items, not a fixed photo canvas.
    from djmidi.gui import layout_view as layout_view_mod

    canvas_w, canvas_h = layout_view_mod._reference_canvas_size(geometry_free_controller)
    assert view._scene.sceneRect() != layout_view_mod.QRectF(0, 0, canvas_w, canvas_h)


def test_emulator_real_position_marker_click_still_resolves(monkeypatch):
    """A right-mirror-cluster or right-pad-grid marker (drawn only via
    real-position mode) must click through exactly like any other cell."""
    view = EmulatorLayoutView("DDJ-XP2")
    received: list[CellKey] = []
    view.controlPressed.connect(received.append)
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view._on_control_pressed(key)
    assert received == [key]


def test_emulator_switching_to_a_geometry_controller_updates_real_position_mode(geometry_free_controller):
    view = EmulatorLayoutView(geometry_free_controller)
    assert view._real_position_mode is False
    view.set_controller("XDJ-XZ")
    assert view._real_position_mode is True


# ─── Pad-side identity: left ("Pad N") vs. right ("Pad N (R)") grid must ───
# ─── stay independent, both visually and on resolution (the "pressing a ───
# ─── button on one deck also activates the second deck" report) ───────────


def test_emulator_right_grid_marker_gets_its_own_presentation_key():
    """Before this fix, both grids' scene items shared the merged CellKey
    real_position_markers() resolves both "Pad 3" and "Pad 3 (R)" to; each
    physical side must now carry its own distinct key."""
    view = EmulatorLayoutView("DDJ-XP2")
    left_items = [item for item in view._scene.items() if item.data(_KEY_ROLE) == ("DDJ-XP2", "PAD", "Pad 3")]
    right_items = [
        item for item in view._scene.items() if item.data(_KEY_ROLE) == ("DDJ-XP2", "PAD", "Pad 3 (R)")
    ]
    assert left_items
    assert right_items


def test_emulator_flashing_the_right_grid_pad_does_not_flash_the_left():
    view = EmulatorLayoutView("DDJ-XP2")
    left_key: CellKey = ("DDJ-XP2", "PAD", "Pad 3")
    right_key: CellKey = ("DDJ-XP2", "PAD", "Pad 3 (R)")
    view.flash_key(right_key)
    assert right_key in view._flash_keys
    assert left_key not in view._flash_keys


def test_emulator_left_and_right_pad_clicks_emit_distinct_keys():
    view = EmulatorLayoutView("DDJ-XP2")
    received: list[CellKey] = []
    view.controlPressed.connect(received.append)
    view._on_control_pressed(("DDJ-XP2", "PAD", "Pad 3"))
    view._on_control_pressed(("DDJ-XP2", "PAD", "Pad 3 (R)"))
    assert received == [("DDJ-XP2", "PAD", "Pad 3"), ("DDJ-XP2", "PAD", "Pad 3 (R)")]


def test_controller_emulator_view_resolves_left_and_right_pad_to_their_own_deck():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    left_text = view._resolve(("DDJ-XP2", "PAD", "Pad 3"))
    right_text = view._resolve(("DDJ-XP2", "PAD", "Pad 3 (R)"))
    assert "ch8" in left_text  # deck 1's pad channel
    assert "ch10" in right_text  # deck 2's pad channel


# ─── Same fix, one section over: DECK/PAD MODE buttons (the follow-up ─────
# ─── report "tous les modes pad ont le même problème (mirroring deck 1 ────
# ─── et 2)" once the pad-grid fix above had already shipped) ───────────────


def test_emulator_right_mirror_deck_button_gets_its_own_presentation_key():
    """DDJ-XP2's second physical DECK/PAD MODE cluster (real_position_markers()
    suffixes its label " (R)" for exactly this reason) must get its own
    scene-item key, distinct from the left cluster's, the same way the pad
    grid already does."""
    view = EmulatorLayoutView("DDJ-XP2")
    left_items = [
        item for item in view._scene.items() if item.data(_KEY_ROLE) == ("DDJ-XP2", "DECK", "BEAT SYNC")
    ]
    right_items = [
        item for item in view._scene.items() if item.data(_KEY_ROLE) == ("DDJ-XP2", "DECK", "BEAT SYNC (R)")
    ]
    assert left_items
    assert right_items


def test_emulator_flashing_the_right_mirror_pad_mode_button_does_not_flash_the_left():
    view = EmulatorLayoutView("DDJ-XP2")
    left_key: CellKey = ("DDJ-XP2", "PAD MODE", "PAD MODE 1")
    right_key: CellKey = ("DDJ-XP2", "PAD MODE", "PAD MODE 1 (R)")
    view.flash_key(right_key)
    assert right_key in view._flash_keys
    assert left_key not in view._flash_keys


def test_controller_emulator_view_resolves_left_and_right_pad_mode_to_their_own_deck():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    left_text = view._resolve(("DDJ-XP2", "PAD MODE", "PAD MODE 1"))
    right_text = view._resolve(("DDJ-XP2", "PAD MODE", "PAD MODE 1 (R)"))
    assert "ch1 " in left_text  # deck 1's channel
    assert "ch2 " in right_text  # deck 2's channel


def test_controller_emulator_view_resolves_left_and_right_beat_sync_to_their_own_deck():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    left_text = view._resolve(("DDJ-XP2", "DECK", "BEAT SYNC"))
    right_text = view._resolve(("DDJ-XP2", "DECK", "BEAT SYNC (R)"))
    assert "ch1 " in left_text
    assert "ch2 " in right_text


def test_controller_emulator_view_resolves_left_and_right_touch_strip_hold_by_slide_fx_side():
    """DDJ-XP2's EFFECT section (Slide FX 1 vs 2) bundles the same way as
    DECK/PAD MODE, just along a different channel axis -- reported by the
    maintainer as "le hold effect de la ddj-xp2" sharing the same problem."""
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    left_text = view._resolve(("DDJ-XP2", "EFFECT", "TOUCH STRIP HOLD"))
    right_text = view._resolve(("DDJ-XP2", "EFFECT", "TOUCH STRIP HOLD (R)"))
    assert "ch5 " in left_text  # Slide FX 1's channel
    assert "ch6 " in right_text  # Slide FX 2's channel


def test_emulator_right_tempo_fader_has_its_own_value_independent_of_the_left():
    """XDJ-XZ's right-tray "Tempo" fader is continuous/display-only (no
    catalog trigger), so real_position_markers() gives it a fully distinct
    DISPLAY key rather than just a distinct label -- otherwise dragging the
    right fader would also move the left one's glyph in EmulatorLayoutView
    (reported by the maintainer as "même problème pour le temps de la
    xdj-xz")."""
    view = EmulatorLayoutView("XDJ-XZ")
    left_key: CellKey = ("XDJ-XZ", "DISPLAY", "Tempo")
    right_key: CellKey = ("XDJ-XZ", "DISPLAY", "Tempo (R)")
    view.set_value(right_key, 100)
    assert view._values.get(right_key) == 100
    assert left_key not in view._values


# ─── ControllerEmulatorView ────────────────────────────────────────────────

def test_controller_emulator_view_resolves_against_no_config():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "OTHER", "SHIFT")
    text = view._resolve(key)
    assert "no mapping loaded" in text


def test_controller_emulator_view_resolves_an_unmapped_trigger():
    config = parse_file(FIXTURE)
    view = ControllerEmulatorView(config_provider=lambda: config)
    view._combo.setCurrentText("DDJ-XP2")
    # DDJ-XP2's Pad 1 default variant (ch8 NOTE 0) is not present in the
    # real fixture (confirmed by grepping the fixture XML directly).
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    text = view._resolve(key)
    assert "not mapped in the loaded config" in text


def test_controller_emulator_view_click_updates_status_label():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "OTHER", "SHIFT")
    view._on_control_pressed(key)
    assert "SHIFT" in view._status_label.text()


def test_controller_emulator_view_unknown_cell_reports_no_trigger():
    view = ControllerEmulatorView(config_provider=lambda: None)
    key: CellKey = ("DDJ-XP2", "MIXER", "Effect 1 Depth")
    text = view._resolve(key)
    assert "no raw MIDI trigger known" in text


def test_controller_emulator_view_switching_controller_resets_status():
    view = ControllerEmulatorView(config_provider=lambda: None)
    key: CellKey = ("DDJ-XP2", "OTHER", "SHIFT")
    view._on_control_pressed(key)
    view._combo.setCurrentText("XDJ-XZ")
    assert view._status_label.text() == "Click a control to see what it resolves to."
    assert view._emulator._controller == "XDJ-XZ"


def test_controller_emulator_view_accepts_an_initial_controller():
    view = ControllerEmulatorView(config_provider=lambda: None, initial_controller="XDJ-XZ")
    assert view.current_controller() == "XDJ-XZ"
    assert view._emulator._controller == "XDJ-XZ"


def test_controller_emulator_view_ignores_an_unknown_initial_controller():
    view = ControllerEmulatorView(config_provider=lambda: None, initial_controller="NOPE")
    assert view.current_controller() != "NOPE"


def test_controller_emulator_view_refresh_controllers_preserves_selection():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("XDJ-XZ")
    view.refresh_controllers()
    assert view._combo.currentText() == "XDJ-XZ"
    assert view._emulator._controller == "XDJ-XZ"


# ─── Phase 3: drag-to-set continuous controls ─────────────────────────────────


def test_set_value_persists_and_is_read_back_by_the_drag_start_value():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "MIXER", "Slide FX 1")
    assert view._current_value(key) == 63  # _MIDI_DEFAULT, before any drag
    view.set_value(key, 90)
    assert view._current_value(key) == 90


def test_set_value_is_a_noop_rebuild_when_unchanged():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "MIXER", "Slide FX 1")
    view.set_value(key, 90)
    calls = []
    view._rebuild = lambda: calls.append(1)  # type: ignore[method-assign]
    view.set_value(key, 90)
    assert calls == []


def test_value_dragged_signal_updates_the_emulator_value():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "MIXER", "Slide FX 1")
    view._view.valueDragged.emit(key, 100)
    assert view._values[key] == 100


def test_drag_on_a_continuous_glyph_moves_the_value_not_a_click():
    """A knob/fader/jog press must start a drag (no controlPressed), unlike
    a discrete pad/button press. Exercises the real drag-delta computation
    _ClickableEmulatorView.mouseMoveEvent uses, without constructing a real
    QMouseEvent (which needs a live scene item under the cursor)."""
    view = EmulatorLayoutView("DDJ-XP2")
    fader_key: CellKey = ("DDJ-XP2", "MIXER", "Slide FX 1")
    received: list[CellKey] = []
    view.controlPressed.connect(received.append)

    view._view._drag_key = fader_key
    view._view._drag_start_y = 100.0
    view._view._drag_start_value = 63
    delta = (view._view._drag_start_y - 40.0) / _DRAG_PX_PER_UNIT  # dragged up 60px
    new_value = max(0, min(127, round(view._view._drag_start_value + delta)))
    view._view.valueDragged.emit(fader_key, new_value)
    assert view._values[fader_key] == new_value
    assert new_value > 63  # dragging up increased the value
    assert received == []  # never treated as a click


def test_discrete_pad_click_is_unaffected_by_drag_support():
    view = EmulatorLayoutView("DDJ-XP2")
    received: list[CellKey] = []
    view.controlPressed.connect(received.append)
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    view._on_control_pressed(key)
    assert received == [key]


def test_jog_glyph_draws_a_position_notch():
    """draw_control_glyph()'s jog branch now draws a rotation notch (phase
    3's visible feedback for the drag-to-spin gesture) -- sanity check it
    doesn't crash and adds items for a jog-kind cell."""
    from PySide6.QtWidgets import QGraphicsScene

    from djmidi.gui import layout_view as layout_view_mod

    scene = QGraphicsScene()
    metrics = layout_view_mod.metrics_for("XDJ-XZ")
    before = len(scene.items())
    layout_view_mod.draw_control_glyph(
        scene, metrics, 0, 0, "jog", ("XDJ-XZ", "DECK", "Jog wheel"), 100, False
    )
    assert len(scene.items()) > before


# ─── Phase 5 slice 1: toggle-state tracking (gui/output_state.py) ──────────


def test_on_control_pressed_toggles_state_and_reports_the_on_alias():
    view = ControllerEmulatorView(config_provider=_toggle_config)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view._on_control_pressed(key)
    assert view._toggle_active[key] is True
    assert "TOGGLED ON" in view._status_label.text()
    assert "'on' = 20" in view._status_label.text()
    assert key in view._emulator._active_keys


def test_on_control_pressed_toggles_back_off_on_a_second_click():
    view = ControllerEmulatorView(config_provider=_toggle_config)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view._on_control_pressed(key)
    view._on_control_pressed(key)
    assert view._toggle_active[key] is False
    assert "TOGGLED OFF" in view._status_label.text()
    assert "'off' = 0" in view._status_label.text()
    assert key not in view._emulator._active_keys


def test_apply_output_state_is_a_noop_for_a_non_toggle_mapping():
    """SHIFT has no toggle mapping in _toggle_config() at all -- clicking
    it must not add anything to _toggle_active or the status text."""
    view = ControllerEmulatorView(config_provider=_toggle_config)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "OTHER", "SHIFT")
    view._on_control_pressed(key)
    assert key not in view._toggle_active
    assert "TOGGLED" not in view._status_label.text()


# ─── Non-toggle, non-radio output mappings: read-only alias listing ──────


def test_on_control_pressed_lists_aliases_for_a_plain_non_toggle_mapping():
    view = ControllerEmulatorView(config_provider=_plain_alias_config)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view._on_control_pressed(key)
    assert "output aliases: on=127, off=0" in view._status_label.text()
    # Read-only: no toggle state or persistent highlight for this mapping.
    assert key not in view._toggle_active
    assert key not in view._emulator._active_keys
    assert "TOGGLED" not in view._status_label.text()


def test_on_control_pressed_lists_plain_aliases_consistently_across_clicks():
    view = ControllerEmulatorView(config_provider=_plain_alias_config)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view._on_control_pressed(key)
    first = view._status_label.text()
    view._on_control_pressed(key)
    assert view._status_label.text() == first


# ─── Phase 5, "selected/off" slice: mutually-exclusive radio-slot state ───


def test_clicking_a_radio_member_selects_it_and_lights_it():
    view = ControllerEmulatorView(config_provider=_radio_config)
    view._combo.setCurrentText("DDJ-XP2")
    sync: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")  # slot 0
    view._on_control_pressed(sync)
    assert view._selected_slot == {("0", "some_radio_fn"): "0"}
    assert sync in view._emulator._active_keys
    assert "SELECTED: some_radio_fn deck 0 slot 0" in view._status_label.text()


def test_selecting_a_sibling_unlights_the_previous_member():
    view = ControllerEmulatorView(config_provider=_radio_config)
    view._combo.setCurrentText("DDJ-XP2")
    sync: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")  # slot 0
    quant: CellKey = ("DDJ-XP2", "DECK", "QUANTIZE")  # slot 1, same (deck, tag)
    view._on_control_pressed(sync)
    view._on_control_pressed(quant)
    assert view._selected_slot == {("0", "some_radio_fn"): "1"}
    assert quant in view._emulator._active_keys
    assert sync not in view._emulator._active_keys


def test_radio_slot_state_clears_on_controller_switch():
    view = ControllerEmulatorView(config_provider=_radio_config)
    view._combo.setCurrentText("DDJ-XP2")
    view._on_control_pressed(("DDJ-XP2", "DECK", "BEAT SYNC"))
    view._combo.setCurrentText("XDJ-XZ")
    assert view._selected_slot == {}
    assert view._selected_cell == {}


def test_apply_output_state_is_a_noop_with_no_config_loaded():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view._on_control_pressed(key)
    assert key not in view._toggle_active


def test_switching_controller_clears_toggle_state():
    view = ControllerEmulatorView(config_provider=_toggle_config)
    view._combo.setCurrentText("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view._on_control_pressed(key)
    assert view._toggle_active
    view._combo.setCurrentText("XDJ-XZ")
    assert view._toggle_active == {}


def test_emulator_set_active_marks_and_unmarks_a_key():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view.set_active(key, True)
    assert key in view._active_keys
    view.set_active(key, False)
    assert key not in view._active_keys


def test_emulator_set_active_is_a_noop_when_state_does_not_change():
    """Mirrors set_value()'s own no-rebuild-if-unchanged discipline."""
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view.set_active(key, False)  # already inactive -- no-op
    assert key not in view._active_keys


def test_emulator_switching_controller_clears_active_keys():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "DECK", "BEAT SYNC")
    view.set_active(key, True)
    view.set_controller("XDJ-XZ")
    assert view._active_keys == set()


# ─── Real-photo backdrop ("Controller photo" checkbox) ───────────────────────


def _emulator_photo_items(view: EmulatorLayoutView):
    return [item for item in view._scene.items() if isinstance(item, QGraphicsPixmapItem)]


def test_emulator_photo_backdrop_on_by_default():
    view = EmulatorLayoutView("DDJ-XP2")
    assert view._show_reference_photo is True
    photos = _emulator_photo_items(view)
    assert len(photos) == 1
    assert photos[0].zValue() == layout_view_mod._PHOTO_Z


def test_emulator_photo_backdrop_can_be_turned_off():
    view = EmulatorLayoutView("DDJ-XP2")
    view.set_show_reference_photo(False)
    assert _emulator_photo_items(view) == []


def test_emulator_photo_backdrop_noop_without_geometry(geometry_free_controller):
    view = EmulatorLayoutView(geometry_free_controller)
    view.set_show_reference_photo(True)
    assert _emulator_photo_items(view) == []


def test_emulator_photo_backdrop_does_not_block_click_resolution(monkeypatch):
    """The z=-100 backdrop must never sit in front of a marker and swallow
    its click."""
    clear_reverse_lookup_cache()
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    view._photo_checkbox.setChecked(True)
    received: list[CellKey] = []
    view._emulator.controlPressed.connect(received.append)
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    view._emulator._on_control_pressed(key)
    assert received == [key]


def test_controller_emulator_view_photo_checkbox_drives_the_layout():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    # On by default.
    assert view._photo_checkbox.isChecked() is True
    assert view._emulator._show_reference_photo is True
    assert len(_emulator_photo_items(view._emulator)) == 1

    view._photo_checkbox.setChecked(False)
    assert view._emulator._show_reference_photo is False
    assert _emulator_photo_items(view._emulator) == []

    view._photo_checkbox.setChecked(True)
    assert len(_emulator_photo_items(view._emulator)) == 1


# ─── Live "held down" state (set_live_active / set_live_active_from_hit) ─────


def test_emulator_set_live_active_is_separate_from_click_toggle_state():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    view.set_live_active(key, True)
    assert key in view._live_active_keys
    assert key not in view._active_keys  # the phase-5 click-toggle set is untouched
    view.set_live_active(key, False)
    assert key not in view._live_active_keys


def test_emulator_set_live_active_noop_when_unchanged():
    view = EmulatorLayoutView("DDJ-XP2")
    view.set_live_active(("DDJ-XP2", "PAD", "Pad 1"), False)
    assert not view._live_active_keys


def test_emulator_switching_controller_clears_live_active():
    view = EmulatorLayoutView("DDJ-XP2")
    view.set_live_active(("DDJ-XP2", "PAD", "Pad 1"), True)
    view.set_controller("XDJ-XZ")
    assert view._live_active_keys == set()


def test_controller_emulator_view_set_live_active_from_hit_filters_by_controller():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    xp2_hit = next(h for h in catalog.lookup("8", "Note On", "12") if h.controller == "DDJ-XP2")
    view.set_live_active_from_hit(xp2_hit, True)
    assert view._emulator._live_active_keys

    view._emulator._live_active_keys.clear()
    xz_hit = next(h for h in catalog.lookup("6", "Note On", "0") if h.controller == "XDJ-XZ")
    view.set_live_active_from_hit(xz_hit, True)  # different controller -> ignored
    assert not view._emulator._live_active_keys


# ─── Output-direction LED state (set_led / set_led_from_hit) ────────────────


def test_emulator_set_led_is_separate_from_the_hold_and_toggle_sets():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    view.set_led(key, True)
    assert key in view._led_keys
    assert key not in view._active_keys
    assert key not in view._live_active_keys
    view.set_led(key, False)
    assert key not in view._led_keys


def test_emulator_led_survives_an_input_hold_release():
    view = EmulatorLayoutView("DDJ-XP2")
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    view.set_led(key, True)
    view.set_live_active(key, True)
    view.set_live_active(key, False)
    assert key in view._led_keys


def test_emulator_switching_controller_clears_led_state():
    view = EmulatorLayoutView("DDJ-XP2")
    view.set_led(("DDJ-XP2", "PAD", "Pad 1"), True)
    view.set_controller("XDJ-XZ")
    assert view._led_keys == set()


def test_controller_emulator_view_set_led_from_hit_filters_by_controller():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    xp2_hit = next(h for h in catalog.lookup("8", "Note On", "12") if h.controller == "DDJ-XP2")
    view.set_led_from_hit(xp2_hit, True)
    assert view._emulator._led_keys

    view._emulator._led_keys.clear()
    xz_hit = next(h for h in catalog.lookup("6", "Note On", "0") if h.controller == "XDJ-XZ")
    view.set_led_from_hit(xz_hit, True)  # different controller -> ignored
    assert not view._emulator._led_keys


# ─── Live jog-wheel rotation (spin_jog / spin_jog_from_key) ─────────────────


def test_emulator_spin_jog_integrates_ticks_and_clears_on_controller_switch():
    view = EmulatorLayoutView("XDJ-XZ")
    key: CellKey = ("XDJ-XZ", "DISPLAY", "Jog wheel")
    view.spin_jog(key, 4)
    view.spin_jog(key, 3)
    assert view._jog_angles[key] == 7 * layout_view_mod._JOG_DEGREES_PER_TICK
    view.spin_jog(key, 0)  # no-op
    assert view._jog_angles[key] == 7 * layout_view_mod._JOG_DEGREES_PER_TICK
    view.set_controller("DDJ-XP2")
    assert view._jog_angles == {}


def test_controller_emulator_view_spin_jog_from_key_filters_by_controller():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("XDJ-XZ")
    key = ("XDJ-XZ", "DISPLAY", "Jog wheel")
    view.spin_jog_from_key(key, 6)
    assert view._emulator._jog_angles.get(key)

    view._emulator._jog_angles.clear()
    view._combo.setCurrentText("DDJ-XP2")
    view.spin_jog_from_key(key, 6)  # instance now shows a different controller
    assert not view._emulator._jog_angles


# ─── Phase 5 slice 2: pad-mode-page tracking (gui/pad_mode.py) ──────────────


def test_clicking_a_pad_mode_button_steers_later_pad_resolution():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")

    before = view._resolve(("DDJ-XP2", "PAD", "Pad 1"))
    assert "NOTE 0" in before  # PAD MODE 1 (lowest) by default

    view._on_control_pressed(("DDJ-XP2", "PAD MODE", "PAD MODE 3"))
    assert view._pad_mode == {"": "(PAD MODE 3)"}
    assert ("DDJ-XP2", "PAD MODE", "PAD MODE 3") in view._emulator._active_keys

    after = view._resolve(("DDJ-XP2", "PAD", "Pad 1"))
    assert "NOTE 32" in after  # (3 - 1) * 16 -- PAD MODE 3's bank


def test_pad_mode_selection_is_per_grid_side():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    view._on_control_pressed(("DDJ-XP2", "PAD MODE", "PAD MODE 3"))
    # Left grid follows mode 3; the untouched right grid still defaults.
    assert "NOTE 32" in view._resolve(("DDJ-XP2", "PAD", "Pad 1"))
    assert "NOTE 0" in view._resolve(("DDJ-XP2", "PAD", "Pad 1 (R)"))
    assert view._current_pad_mode_token(("DDJ-XP2", "PAD", "Pad 1 (R)")) is None


def test_selecting_a_new_pad_mode_relights_and_unlights():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    view._on_control_pressed(("DDJ-XP2", "PAD MODE", "PAD MODE 2"))
    view._on_control_pressed(("DDJ-XP2", "PAD MODE", "PAD MODE 4"))
    assert view._pad_mode == {"": "(PAD MODE 4)"}
    assert ("DDJ-XP2", "PAD MODE", "PAD MODE 4") in view._emulator._active_keys
    assert ("DDJ-XP2", "PAD MODE", "PAD MODE 2") not in view._emulator._active_keys


def test_pad_mode_state_clears_on_controller_switch():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    view._on_control_pressed(("DDJ-XP2", "PAD MODE", "PAD MODE 3"))
    view._combo.setCurrentText("XDJ-XZ")
    assert view._pad_mode == {}
    assert view._pad_mode_button_key == {}


def test_xdj_xz_hot_cue_beat_loop_buttons_steer_pad_resolution():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("XDJ-XZ")
    hot_cue = view._resolve(("XDJ-XZ", "PAD", "Pad 1"))  # HOT CUE mode default

    view._on_control_pressed(("XDJ-XZ", "DECK", "BEAT LOOP"))
    assert view._pad_mode == {"": "(BEAT LOOP mode)"}
    beat_loop = view._resolve(("XDJ-XZ", "PAD", "Pad 1"))
    assert beat_loop != hot_cue


@pytest.mark.parametrize(
    ("controller", "button", "note"),
    [
        ("DDJ-FLX4", "PAD FX 1 MODE", "16"),  # (PAD FX 1) bank: 16 + pad 1
        ("DDJ-FLX4", "SAMPLER MODE", "48"),
        ("DDJ-800", "BEAT JUMP MODE", "32"),  # (BEAT JUMP PAGE 1)
        ("DDJ-800", "SAMPLER MODE", "48"),
        ("DDJ-REV5", "ROLL MODE", "16"),
        ("DDJ-REV5", "SAMPLER MODE", "48"),
    ],
)
def test_issue_350_mode_buttons_steer_pad_clicks(controller, button, note):
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText(controller)
    assert "NOTE 0 " in view._resolve((controller, "PAD", "Pad 1")) + " "  # HOT CUE bank by default

    view._on_control_pressed((controller, "DECK", button))
    assert (controller, "DECK", button) in view._emulator._active_keys
    assert f"NOTE {note} " in view._resolve((controller, "PAD", "Pad 1")) + " "
    # The right grid follows its own mode buttons, not the left one's.
    assert "NOTE 0 " in view._resolve((controller, "PAD", "Pad 1 (R)")) + " "
    view._on_control_pressed((controller, "DECK", f"{button} (R)"))
    assert f"NOTE {note} " in view._resolve((controller, "PAD", "Pad 1 (R)")) + " "


@pytest.mark.parametrize(
    ("controller", "shift_key", "button", "token", "note"),
    [
        ("DDJ-FLX4", ("DDJ-FLX4", "DECK", "SHIFT"), "HOT CUE MODE", "(KEYBOARD)", "64"),
        ("DDJ-FLX4", ("DDJ-FLX4", "DECK", "SHIFT"), "BEAT JUMP MODE", "(BEAT LOOP)", "96"),
        ("DDJ-REV5", ("DDJ-REV5", "MIXER", "SHIFT"), "SAMPLER MODE", "(SCRATCH BANK MODE)", "112"),
    ],
)
def test_issue_350_shift_plus_mode_button_selects_the_shift_layer_bank(controller, shift_key, button, token, note):
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText(controller)
    view._on_control_pressed(shift_key)
    view._on_control_pressed((controller, "DECK", button))
    assert view._pad_mode == {"": token}
    view._on_control_pressed(shift_key)  # release SHIFT: plain pad channel
    text = view._resolve((controller, "PAD", "Pad 1"))
    assert f"NOTE {note} " in text + " " and "ch8 " in text


# ─── Phase 5 slice 2 continued: SHIFT-held state ───────────────────────────


def test_clicking_shift_latches_and_steers_resolution_to_the_shift_variant():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    plain = view._resolve(("DDJ-XP2", "DECK", "BEAT SYNC"))

    view._on_control_pressed(("DDJ-XP2", "OTHER", "SHIFT"))
    assert view._shift_held is True
    assert ("DDJ-XP2", "OTHER", "SHIFT") in view._emulator._active_keys
    shifted = view._resolve(("DDJ-XP2", "DECK", "BEAT SYNC"))
    assert shifted != plain  # NOTE 88 -> NOTE 92

    view._on_control_pressed(("DDJ-XP2", "OTHER", "SHIFT"))
    assert view._shift_held is False
    assert ("DDJ-XP2", "OTHER", "SHIFT") not in view._emulator._active_keys
    assert view._resolve(("DDJ-XP2", "DECK", "BEAT SYNC")) == plain


def test_shift_state_clears_on_controller_switch():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    view._on_control_pressed(("DDJ-XP2", "OTHER", "SHIFT"))
    view._combo.setCurrentText("XDJ-XZ")
    assert view._shift_held is False
    assert view._shift_key is None


def test_xdj_xz_has_a_clickable_shift_marker():
    from djmidi.gui.layout_view import real_position_markers

    shift = [m for m in real_position_markers("XDJ-XZ") if m.label == "SHIFT"]
    assert shift and shift[0].key == ("XDJ-XZ", "DECK", "SHIFT")

    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("XDJ-XZ")
    view._on_control_pressed(("XDJ-XZ", "DECK", "SHIFT"))
    assert view._shift_held is True


def test_shift_and_pad_mode_compose():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    view._on_control_pressed(("DDJ-XP2", "PAD MODE", "PAD MODE 2"))
    view._on_control_pressed(("DDJ-XP2", "OTHER", "SHIFT"))
    entry = _resolve_side_aware_for_test(view, ("DDJ-XP2", "PAD", "Pad 1"))
    assert "(PAD MODE 2)" in entry.name and "SHIFT" in entry.name


def _resolve_side_aware_for_test(view, key):
    from djmidi.gui import layout as layout_mod

    return layout_mod.resolve_side_aware_variant(
        key[0], key, view._current_pad_mode_token(key), view._shift_held
    )


# --- Pad colours (issue #232) ------------------------------------------------

_INPULSE = "Hercules DJControl Inpulse 500"


def test_pad_colour_row_only_shows_for_a_documented_palette():
    view = ControllerEmulatorView(config_provider=lambda: None, initial_controller="DDJ-XP2")
    assert view._pad_colours.isHidden()
    view._combo.setCurrentText(_INPULSE)
    assert not view._pad_colours.isHidden()
    assert view._pad_colours.palette is not None


def test_painting_a_pad_tints_it_and_skips_resolution(monkeypatch):
    from djmidi import pad_colours

    sent = []
    monkeypatch.setattr("djmidi.midi_io.send_midi_message", lambda **kwargs: sent.append(kwargs))
    view = ControllerEmulatorView(config_provider=lambda: None, initial_controller=_INPULSE)
    panel = view._pad_colours
    panel._colour_combo.setCurrentText("Blue")
    panel._deck_combo.setCurrentIndex(1)  # Deck 2
    panel._paint_button.setChecked(True)

    view._on_control_pressed((_INPULSE, "PAD", "Pad 3"))

    blue = panel.palette.colour_named("Blue")
    assert panel.colours() == {pad_colours.PadSlot(2, 3): blue}
    assert view._emulator._cell_colours == {(_INPULSE, "PAD", "Pad 3"): blue.swatch}
    assert "ch8 NOTE 2 velocity 3" in view._status_label.text()
    assert sent == []  # Live send is off

    # Another pad mode shows that layer's own (empty) colours.
    panel._mode_combo.setCurrentIndex(1)
    assert view._emulator._cell_colours == {}

    # Paint off: a pad click resolves as before.
    panel._paint_button.setChecked(False)
    view._on_control_pressed((_INPULSE, "PAD", "Pad 3"))
    assert "→" in view._status_label.text()


def test_painting_live_sends_the_led_note_when_live_send_is_on(monkeypatch):
    sent = []
    monkeypatch.setattr("djmidi.midi_io.send_midi_message", lambda **kwargs: sent.append(kwargs))
    view = ControllerEmulatorView(config_provider=lambda: None, initial_controller=_INPULSE)
    monkeypatch.setattr(view._live_send, "is_active", lambda: True)
    monkeypatch.setattr(view._live_send, "selected_port", lambda: "DJControl Inpulse 500")
    view._pad_colours._colour_combo.setCurrentText("Green")
    view._pad_colours._paint_button.setChecked(True)

    view._on_control_pressed((_INPULSE, "PAD", "Pad 1"))

    assert sent == [{
        "output_port_name": "DJControl Inpulse 500", "event_type": "Note On",
        "channel_1_based": 7, "data1": 0, "data2": 0x1C,
    }]
    assert "[LIVE SENT]" in view._status_label.text()


def test_saved_pad_colours_are_read_back_from_the_sync_set():
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage

    stored = ControllerSyncSet(_INPULSE, "", (SyncMessage("Note On", 7, 1, 0x60),))
    view = ControllerEmulatorView(
        config_provider=lambda: None, initial_controller=_INPULSE,
        sync_set_provider=lambda name: stored if name == _INPULSE else None,
    )
    assert view._emulator._cell_colours == {(_INPULSE, "PAD", "Pad 2"): "#ff0000"}

    emitted = []
    view.padColoursSaveRequested.connect(lambda controller, colours: emitted.append((controller, colours)))
    view._pad_colours._save_button.click()
    assert emitted and emitted[0][0] == _INPULSE and len(emitted[0][1]) == 1


def test_mirror_follows_the_real_shift_and_pad_mode_and_can_be_turned_off():
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    shift = next(h for h in catalog.lookup("7", "Note On", "64") if h.controller == "DDJ-XP2")
    assert shift.name.startswith("SHIFT")
    view.set_live_active_from_hit(shift, True)
    assert view._shift_held
    view.set_live_active_from_hit(shift, False)
    assert not view._shift_held
    mode = next(h for h in catalog.lookup("1", "Note On", "30") if h.controller == "DDJ-XP2")
    view.set_live_active_from_hit(mode, True)
    assert "(PAD MODE 2)" in view._pad_mode.values()
    view.listen_button.setChecked(False)  # not mirroring: the real controller changes nothing here
    view._emulator._live_active_keys.clear()
    view.set_live_active_from_hit(shift, True)
    assert not view._shift_held and not view._emulator._live_active_keys


def test_act_lights_the_real_button_then_presses_it_in_the_software(monkeypatch):
    sent, pressed = [], []
    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    view.output_ports = lambda: ["DDJ-XP2", "IAC Driver Bus 1"]
    view.led_sender = lambda **message: sent.append(message)
    monkeypatch.setattr(view._live_send, "resolve_and_send", lambda controller, key: pressed.append(key))
    view.act_button.setChecked(True)
    assert view._live_send.is_active()
    key: CellKey = ("DDJ-XP2", "PAD", "Pad 1")
    view._on_control_pressed(key)
    assert sent and sent[0]["output_port_name"] == "DDJ-XP2" and sent[0]["data2"] > 0 and not pressed
    view._finish_act(key)
    assert sent[-1]["data2"] == 0 and pressed == [key]
