from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QEvent
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QDialog, QMenu

from djmidi.gui.main_window import MainWindow
from djmidi.gui.tree_model import NODE_ROLE
from djmidi.parser import parse_file

FIXTURE = Path(__file__).parent.parent / "data" / "xdj_xz-ddj_xp2-4decks.xml"


def _ratio(splitter) -> float:
    sizes = splitter.sizes()
    total = sizes[0] + sizes[1]
    return sizes[0] / total if total else 0.0


def test_pair_splitters_start_near_half_height():
    window = MainWindow()
    window.show()
    QApplication.processEvents()

    for splitter in window._pair_splitters:
        assert abs(_ratio(splitter) - 0.5) < 0.08

    window.close()


def test_pair_splitter_ratio_is_kept_on_window_resize():
    window = MainWindow()
    window.show()
    QApplication.processEvents()

    splitter = window._pair_splitters[0]
    splitter.setSizes([200, 400])
    window._remember_pair_ratio(splitter)
    QApplication.processEvents()
    before = _ratio(splitter)

    window.resize(1600, 900)
    QApplication.processEvents()
    after = _ratio(splitter)

    assert abs(after - before) < 0.08
    window.close()


def test_intro_drilldown_switches_tab_and_controller():
    window = MainWindow()
    window.show()
    QApplication.processEvents()

    window._on_intro_drilldown_requested("images", "XDJ-XZ")
    QApplication.processEvents()

    assert window.left_tabs.currentIndex() == window._tab_indexes["images"]
    assert window.layout_view._controller == "XDJ-XZ"
    assert window.deck_layout_view._controller == "XDJ-XZ"
    assert window.controller_layout_view._controller == "XDJ-XZ"

    window.close()


def test_intro_tab_is_named_dashboard():
    window = MainWindow()
    assert window.left_tabs.tabText(window._tab_indexes["intro"]) == "Dashboard"
    window.close()


def test_help_menu_exposes_project_and_controller_documentation():
    window = MainWindow()
    help_menu = next(menu for menu in window.findChildren(QMenu) if menu.title() == "&Help")
    submenu_names = {action.text() for action in help_menu.actions() if action.menu()}
    assert "Project Documentation" in submenu_names
    assert "Controller References" in submenu_names
    documentation = next(
        menu for menu in window.findChildren(QMenu) if menu.title() == "Project Documentation"
    )
    assert "MIDI Clock Compatibility" in {action.text() for action in documentation.actions()}
    window.close()


def test_simple_mode_help_menu_keeps_dj_pages_only():
    window = MainWindow()
    try:
        window.preferences.expert_mode = False
        window.apply_expert_mode()
        help_menu = next(menu for menu in window.findChildren(QMenu) if menu.title() == "&Help")
        shown = {action.text() for action in help_menu.actions() if action.isVisible()}
        assert "Project Documentation" in shown
        assert "Controller References" not in shown
        assert "Official and External References" not in shown
        documentation = next(
            menu for menu in window.findChildren(QMenu) if menu.title() == "Project Documentation"
        )
        pages = {action.text() for action in documentation.actions() if action.isVisible()}
        assert "User Guide" in pages and "Architecture" not in pages
    finally:
        window.close()


def test_intro_drilldown_can_open_routing_tab():
    window = MainWindow()
    window.show()
    QApplication.processEvents()

    window._on_intro_drilldown_requested("routing", "DDJ-XP2")
    QApplication.processEvents()

    assert window._tool_docks["routing"].isVisible()
    window.close()


def test_midi_tools_are_independent_closable_docks():
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    assert "monitor" not in window._tab_indexes
    assert "routing" not in window._tab_indexes
    assert not window._tool_docks["monitor"].isVisible()
    assert "clock" in window._tool_docks
    assert not window._tool_docks["clock"].isVisible()
    window._show_tool_dock("monitor")
    assert window._tool_docks["monitor"].isVisible()
    window._tool_docks["monitor"].close()
    assert not window._tool_docks["monitor"].isVisible()
    window.close()


def test_midi_clock_can_be_shown_and_floated_independently():
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    window._show_tool_dock("clock")
    assert window._tool_docks["clock"].isVisible()
    window._set_tool_dock_floating("clock", True)
    QApplication.processEvents()
    assert window._tool_docks["clock"].isFloating()
    window.close()


def test_midi_tools_can_switch_between_docked_and_floating_windows():
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    assert not window._tool_docks["monitor"].isFloating()
    window._set_tool_dock_floating("monitor", True)
    QApplication.processEvents()
    assert window._tool_docks["monitor"].isFloating()
    window._set_tool_dock_floating("monitor", False)
    QApplication.processEvents()
    assert not window._tool_docks["monitor"].isFloating()
    window.close()


def test_window_state_change_schedules_surface_refresh():
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    with patch.object(window, "_refresh_window_surface") as refresh:
        window.changeEvent(QEvent(QEvent.Type.WindowStateChange))
        QApplication.processEvents()
    refresh.assert_called_once()
    window.close()


def _loaded_window() -> MainWindow:
    window = MainWindow()
    window.show()
    window.config = parse_file(FIXTURE)
    window.current_path = FIXTURE
    window._load_tree()
    QApplication.processEvents()
    return window


# ─── config loading ───────────────────────────────────────────────────────────

def test_load_tree_populates_channel_splitter():
    window = _loaded_window()
    assert window.channel_splitter.count() > 0
    window.close()


def test_load_tree_populates_deck_splitter():
    window = _loaded_window()
    assert window.deck_splitter.count() > 0
    window.close()


def test_load_tree_sets_intro_file_info():
    window = _loaded_window()
    assert FIXTURE.name in window.introduction_view._loaded_file_label.text()
    window.close()


def test_load_tree_sets_intro_software_badge():
    """Issue #121: the Dashboard's loaded-file line and the window title
    both name the software once a mapping is loaded, not just the one-time
    load dialog."""
    window = _loaded_window()
    assert window.introduction_view._software_badge_label.text() == "Serato DJ"
    assert window.introduction_view._software_badge_label.isVisible()
    assert window.windowTitle() == f"DJ MIDI Studio — {FIXTURE.name} [Serato DJ]"
    window.close()


def test_window_title_resets_when_nothing_is_loaded():
    window = MainWindow()
    assert window.windowTitle() == "DJ MIDI Studio"
    window.close()


def test_load_tree_sets_live_monitor_config():
    window = _loaded_window()
    assert window.live_monitor_view._config is not None
    window.close()


def test_load_tree_auto_starts_live_monitor_by_default(monkeypatch):
    window = MainWindow()
    calls = []
    monkeypatch.setattr(window.live_monitor_view, "ensure_monitoring_started", lambda: calls.append(True))
    window.config = parse_file(FIXTURE)
    window.current_path = FIXTURE
    window._load_tree()
    assert calls == [True]
    window.close()


def test_load_tree_does_not_auto_start_live_monitor_when_disabled(monkeypatch):
    window = MainWindow()
    window.preferences.auto_start_live_monitor = False
    calls = []
    monkeypatch.setattr(window.live_monitor_view, "ensure_monitoring_started", lambda: calls.append(True))
    window.config = parse_file(FIXTURE)
    window.current_path = FIXTURE
    window._load_tree()
    assert calls == []
    window.close()


# ─── search / filter ──────────────────────────────────────────────────────────

def test_search_box_filters_channel_proxies():
    window = _loaded_window()
    window.search_box.setText("codfather")
    QApplication.processEvents()
    for proxy in window.channel_proxies:
        assert proxy.filterRegularExpression().pattern() != "" or proxy.filterFixedString() != ""
    window.search_box.setText("")
    window.close()


# ─── validate ─────────────────────────────────────────────────────────────────

def test_on_validate_no_config_does_not_populate_table():
    window = MainWindow()
    window._on_validate()
    assert window.issues_table.rowCount() == 0
    window.close()


def test_on_validate_with_config_populates_issues_table():
    window = _loaded_window()
    window._on_validate()
    QApplication.processEvents()
    assert window.issues_table.rowCount() > 0
    window.close()


def test_on_validate_status_bar_shows_counts():
    window = _loaded_window()
    window._on_validate()
    msg = window.statusBar().currentMessage()
    assert "error" in msg or "warning" in msg or "info" in msg
    window.close()


# ─── save guards ──────────────────────────────────────────────────────────────

def test_on_save_no_config_does_nothing():
    window = MainWindow()
    window._on_save()
    window.close()


def test_on_save_with_config_and_no_path_triggers_save_as_dialog():
    window = _loaded_window()
    window.current_path = None
    with patch("djmidi.gui.main_window.QFileDialog.getSaveFileName", return_value=("", "")):
        window._on_save()
    window.close()


def test_on_save_as_no_config_does_nothing():
    window = MainWindow()
    window._on_save_as()
    window.close()


# ─── live MIDI event propagation ──────────────────────────────────────────────

def test_on_live_midi_event_updates_layout_selections():
    from djmidi.midi_io import MidiEvent
    window = _loaded_window()
    event = MidiEvent(direction="in", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    window._on_live_midi_event(event)
    QApplication.processEvents()
    window.close()


def test_a_live_note_lights_only_the_controller_of_its_port():
    """A drum machine on a MIDI interface plays ch 1 note 39 = the XDJ-XZ's BEAT LOOP (+SHIFT) pad mode
    button: it lit that button on every note (2026-12-18). Only the XDJ-XZ's own port lights it now."""
    from djmidi import catalog
    from djmidi.midi_io import MidiEvent

    def event(port):
        return MidiEvent(direction="in", channel="1", event_type="Note On", data1="39", data2="64", timestamp=0.0,
                         port=port)

    window = _loaded_window()
    window._on_live_midi_event(event("MIDI4x4 Midi In 1"))
    assert window.layout_view._selected_keys == set()
    window._on_live_midi_event(event("XDJ-XZ"))
    assert {key[0] for key in window.layout_view._selected_keys} == {"XDJ-XZ"}
    assert catalog.controllers_on_port("MIDI4x4 Midi In 1") == frozenset()
    assert len(catalog.hits_heard_on("", catalog.lookup("1", "Note On", "39"))) > 1
    window.close()


def test_on_live_midi_event_records_the_value_for_knob_fader_animation():
    from djmidi.midi_io import MidiEvent
    window = _loaded_window()
    # DDJ-XP2 EFFECT 1 knob's real trigger; data2 is its 7-bit value.
    event = MidiEvent(direction="in", channel="5", event_type="Note On", data1="112", data2="99", timestamp=0.0)
    window._on_live_midi_event(event)
    QApplication.processEvents()
    assert 99 in window.layout_view._values.values()
    window.close()


def test_on_live_midi_event_flashes_the_resolved_layout_cells():
    from djmidi.midi_io import MidiEvent
    window = _loaded_window()
    event = MidiEvent(direction="in", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    window._on_live_midi_event(event)
    QApplication.processEvents()
    assert window.layout_view._flash_keys
    assert window.deck_layout_view._flash_keys
    assert window.controller_layout_view._flash_keys
    window.close()


def test_on_live_midi_event_flashes_the_controller_image_overlay_for_the_shown_controller():
    """channel 8 / data1 64 is DDJ-XP2 deck-1 Pad 1 (PAD MODE 5) -- see
    catalog/ddj_xp2.py's pad_lookup note math."""
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window.controller_image_view.set_controller("DDJ-XP2")
    window.controller_image_view._geometry_checkbox.setChecked(True)
    event = MidiEvent(direction="in", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    window._on_live_midi_event(event)
    QApplication.processEvents()
    item = window.controller_image_view._overlay_items_by_label["Pad 1"]
    assert item.brush().color() == QColor(255, 255, 255, 200)
    window.close()


def test_on_live_midi_event_does_not_flash_the_image_overlay_for_a_different_shown_controller():
    """channel 8 / data1 12 is DDJ-XP2 deck-1 Pad 13 (PAD MODE 1) -- a
    DDJ-XP2-only label, since XDJ-XZ's own pad grid only goes up to Pad 8."""
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window.controller_image_view.set_controller("XDJ-XZ")
    window.controller_image_view._geometry_checkbox.setChecked(True)
    event = MidiEvent(direction="in", channel="8", event_type="Note On", data1="12", data2="127", timestamp=0.0)
    window._on_live_midi_event(event)
    QApplication.processEvents()
    assert window.controller_image_view._overlay_items_by_label  # markers exist
    assert "Pad 13" not in window.controller_image_view._overlay_items_by_label  # DDJ-XP2-only label
    window.close()


def test_on_live_midi_event_flashes_an_open_controller_emulator_for_its_controller():
    from djmidi.gui.controller_emulator import ControllerEmulatorView
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    dock = window._create_emulator_instance("DDJ-XP2")
    view = dock.widget()
    assert isinstance(view, ControllerEmulatorView)
    event = MidiEvent(direction="in", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    window._on_live_midi_event(event)
    QApplication.processEvents()
    assert view._emulator._flash_keys  # the pad the hit resolves to is lit
    window.close()


def test_on_live_midi_event_does_not_flash_an_emulator_showing_a_different_controller():
    from djmidi.gui.controller_emulator import ControllerEmulatorView
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    dock = window._create_emulator_instance("XDJ-XZ")
    view = dock.widget()
    assert isinstance(view, ControllerEmulatorView)
    # channel 5 / note 112 is DDJ-XP2's EFFECT 1 knob -- resolves to DDJ-XP2
    # only, so the XDJ-XZ emulator must not react.
    event = MidiEvent(direction="in", channel="5", event_type="Note On", data1="112", data2="99", timestamp=0.0)
    window._on_live_midi_event(event)
    QApplication.processEvents()
    assert not view._emulator._flash_keys
    window.close()


# ─── controller applied refresh ───────────────────────────────────────────────

def test_on_controller_applied_updates_status_bar():
    window = _loaded_window()
    window._on_controller_applied("TestController")
    assert "TestController" in window.statusBar().currentMessage()
    window.close()


# ─── layout selection helpers ─────────────────────────────────────────────────

def test_update_layout_selection_with_none_clears_keys():
    window = _loaded_window()
    window._update_layout_selection(None, None, None)
    assert window.layout_view._selected_keys == set()
    window.close()


def test_update_layout_selection_with_known_trigger():
    window = _loaded_window()
    window._update_layout_selection("8", "Note On", "64")
    assert len(window.layout_view._selected_keys) > 0
    window.close()


# ─── pad-side identity: cross-tab navigation and tree<->layout selection ──
# ─── must tell DDJ-XP2/XDJ-XZ's two physical pad grids apart too (the ─────
# ─── By Channel/Deck/Controller tabs' own follow-up to the Controller ─────
# ─── Emulator's identical fix) ─────────────────────────────────────────────


def test_update_layout_selection_selects_the_left_marker_for_a_deck_1_trigger():
    """channel 8 = DDJ-XP2's deck 1 pad channel (no shift) -- real fixture
    trigger, resolves to "Deck 1 Pad 1 (PAD MODE 5)"."""
    window = _loaded_window()
    window._update_layout_selection("8", "Note On", "64")
    assert ("DDJ-XP2", "PAD", "Pad 1") in window.layout_view._selected_keys
    assert ("DDJ-XP2", "PAD", "Pad 1 (R)") not in window.layout_view._selected_keys
    window.close()


def test_update_layout_selection_selects_the_right_marker_for_a_deck_2_trigger():
    """channel 10 = DDJ-XP2's deck 2 pad channel -- real fixture trigger,
    resolves to "Deck 2 Pad 8 (PAD MODE 5)"."""
    window = _loaded_window()
    window._update_layout_selection("10", "Note On", "71")
    assert ("DDJ-XP2", "PAD", "Pad 8 (R)") in window.layout_view._selected_keys
    assert ("DDJ-XP2", "PAD", "Pad 8") not in window.layout_view._selected_keys
    window.close()


def test_on_layout_cell_activated_finds_a_left_side_control_for_the_plain_key():
    window = _loaded_window()
    window._on_layout_cell_activated(("DDJ-XP2", "PAD", "Pad 1"), "channel")
    assert window.statusBar().currentMessage().startswith("'Pad 1':")
    assert "No control" not in window.statusBar().currentMessage()
    window.close()


def test_on_layout_cell_activated_finds_a_right_side_control_for_the_suffixed_key():
    window = _loaded_window()
    window._on_layout_cell_activated(("DDJ-XP2", "PAD", "Pad 8 (R)"), "channel")
    assert "No control" not in window.statusBar().currentMessage()
    # The control the click landed on must actually be the right-side one
    # (channel 10, deck 2's pad channel), not the left grid's deck 1/3
    # control sharing the merged "Pad 8" cell. (The same raw trigger also
    # happens to match other controllers' catalogs at this channel/data1 --
    # expected, unrelated to this fix -- so check membership, not equality.)
    assert ("DDJ-XP2", "PAD", "Pad 8 (R)") in window.layout_view._selected_keys
    assert ("DDJ-XP2", "PAD", "Pad 8") not in window.layout_view._selected_keys
    window.close()


def test_select_deck_group_matches_the_correct_physical_side():
    window = _loaded_window()
    assert window._select_deck_group(("DDJ-XP2", "PAD", "Pad 1")) is True
    assert window._select_deck_group(("DDJ-XP2", "PAD", "Pad 8 (R)")) is True
    window.close()


def test_select_deck_group_selects_a_group_on_the_requested_side_only():
    """The selected group's own real trigger must actually be on the
    requested side -- not just "a match was found somewhere"."""
    window = _loaded_window()
    window._select_deck_group(("DDJ-XP2", "PAD", "Pad 8 (R)"))
    # Find whichever deck tree actually ended up with a selection.
    group = None
    for view in window._deck_tree_views:
        indexes = view.selectionModel().selectedIndexes()
        if indexes:
            candidate = indexes[0].data(NODE_ROLE)
            if candidate is not None:
                group = candidate
                break
    assert group is not None
    assert group.channel == "10"  # DDJ-XP2's deck 2 pad channel -- the right side
    window.close()


def test_select_controller_cell_does_not_corrupt_selection_for_a_right_side_key():
    """A regression guard for a real bug caught during manual verification:
    _select_controller_cell() used to fall back to selecting the merged
    key's tree row when no exact match existed, but that row's own
    CELL_KEY_ROLE is the merged key -- selecting it re-triggers
    _on_controller_selection_changed -> _on_layout_cell_activated with the
    *merged* key, silently overwriting the correct side-aware selection
    with the merged cell's first (often left-side) match. Must return
    False and leave the already-correct selection alone instead."""
    window = _loaded_window()
    window._on_layout_cell_activated(("DDJ-XP2", "PAD", "Pad 3 (R)"), "controller")
    assert ("DDJ-XP2", "PAD", "Pad 3 (R)") in window.layout_view._selected_keys
    assert ("DDJ-XP2", "PAD", "Pad 3") not in window.layout_view._selected_keys
    window.close()


# ─── find_ancestor_control ────────────────────────────────────────────────────

def test_find_ancestor_control_returns_none_for_none_item():
    window = MainWindow()
    assert window._find_ancestor_control(None) is None
    window.close()


def test_find_ancestor_control_traverses_to_control():
    window = _loaded_window()
    for control in window.config.controls:
        for userio in control.userios:
            userio_item = window.node_to_item.get(id(userio))
            if userio_item is not None:
                result = window._find_ancestor_control(userio_item)
                assert result is control
                window.close()
                return
    window.close()


def test_close_event_calls_shutdown_on_monitors():
    window = MainWindow()
    with patch.object(window.live_monitor_view, "shutdown") as mock_live, \
         patch.object(window.midi_routing_view, "shutdown") as mock_routing, \
         patch.object(window.controller_setup_view, "shutdown") as mock_setup:
        window.close()
    mock_live.assert_called_once()
    mock_routing.assert_called_once()
    mock_setup.assert_called_once()


def test_on_save_with_current_path_calls_write_file(tmp_path):
    window = _loaded_window()
    output = tmp_path / "test_out.xml"
    window.current_path = output
    with patch.object(window, "_safe_save", return_value=True) as mock_save:
        window._on_save()
    mock_save.assert_called_once()
    window.close()


def test_on_save_as_with_dialog_path_writes_file(tmp_path):
    window = _loaded_window()
    output = str(tmp_path / "exported.xml")
    with (
        patch("djmidi.gui.main_window.QFileDialog.getSaveFileName", return_value=(output, "")),
        patch.object(window, "_safe_save", return_value=True) as mock_save,
    ):
        window._on_save_as()
    mock_save.assert_called_once()
    window.close()


def test_on_open_shows_error_on_parse_failure():
    window = MainWindow()
    definition = SimpleNamespace(
        name="Serato DJ",
        plugin_id="serato",
        extensions=(".xml",),
        parser=Mock(side_effect=ValueError("bad XML")),
    )
    with (
        patch("djmidi.gui.main_window.QFileDialog.getOpenFileName", return_value=("/some/bad.xml", "")),
        patch("djmidi.gui.main_window.software.active_definitions", return_value=[definition]),
        patch("djmidi.gui.main_window.QInputDialog.getItem", return_value=(definition.name, True)),
        patch("djmidi.gui.main_window.QMessageBox.critical") as mock_err,
    ):
        window._on_open()
    mock_err.assert_called_once()
    window.close()


def test_on_open_loads_config_on_success(tmp_path):
    window = MainWindow()
    with (
        patch("djmidi.gui.main_window.QFileDialog.getOpenFileName", return_value=(str(FIXTURE), "")),
        patch("djmidi.gui.main_window.QInputDialog.getItem", return_value=("Serato DJ", True)),
    ):
        window._on_open()
    QApplication.processEvents()
    assert window.config is not None
    window.close()


def test_on_open_mapping_requested_loads_config_and_switches_to_channel_tab():
    """Controller Setup's "open this XML for editing too" follow-up (emitted
    after an import) behaves like File -> Open on that path, and additionally
    lands on the By Channel tab so the loaded mapping is immediately visible."""
    window = MainWindow()
    window.left_tabs.setCurrentIndex(window._tab_indexes["setup"])
    with patch("djmidi.gui.main_window.QInputDialog.getItem", return_value=("Serato DJ", True)):
        window._on_open_mapping_requested(str(FIXTURE))
    QApplication.processEvents()
    assert window.config is not None
    assert window.left_tabs.currentIndex() == window._tab_indexes["channel"]
    window.close()


def test_refresh_edit_panel_rerenders_current_node():
    from djmidi.model import Control
    window = MainWindow()
    ctrl = Control(channel="1", event_type="Note On", control="60")
    window.edit_panel.set_node(ctrl)
    window._refresh_edit_panel()
    assert window.edit_panel.current_node is ctrl
    window.close()


def test_on_command_applied_with_control_schedules_refresh():
    window = _loaded_window()
    ctrl = window.config.controls[0]
    window._on_command_applied(ctrl)
    QApplication.processEvents()
    window.close()


def test_on_group_edit_applied_does_not_crash():
    window = _loaded_window()
    window._on_group_edit_applied()
    QApplication.processEvents()
    window.close()


def test_on_preferences_without_custom_log_path_preserves_active_log_file():
    window = MainWindow()
    window.preferences.log_path = ""
    with patch("djmidi.gui.main_window.PreferencesDialog") as mock_dialog_cls, \
         patch("djmidi.gui.main_window.current_log_path", return_value=Path("/active/current.log")), \
         patch("djmidi.gui.main_window.configure_logging") as mock_configure, \
         patch.object(window.preferences, "save"):
        mock_dialog_cls.return_value.exec.return_value = QDialog.DialogCode.Accepted
        window._on_preferences()
    mock_configure.assert_called_once_with(window.preferences.log_level, Path("/active/current.log"))
    window.close()


def test_on_preferences_with_custom_log_path_uses_it_over_active_log_file():
    window = MainWindow()
    window.preferences.log_path = "/custom/preference.log"
    with patch("djmidi.gui.main_window.PreferencesDialog") as mock_dialog_cls, \
         patch("djmidi.gui.main_window.current_log_path", return_value=Path("/active/current.log")), \
         patch("djmidi.gui.main_window.configure_logging") as mock_configure, \
         patch.object(window.preferences, "save"):
        mock_dialog_cls.return_value.exec.return_value = QDialog.DialogCode.Accepted
        window._on_preferences()
    mock_configure.assert_called_once_with(window.preferences.log_level, "/custom/preference.log")
    window.close()


def test_default_window_size_is_larger_than_the_legacy_1100x700():
    window = MainWindow()
    size = window._default_window_size()
    assert size.width() >= 1100
    assert size.height() >= 720
    assert size.width() <= MainWindow._PREFERRED_WINDOW_SIZE.width()
    assert size.height() <= MainWindow._PREFERRED_WINDOW_SIZE.height()
    window.close()


def test_default_window_size_never_exceeds_the_available_screen():
    from PySide6.QtGui import QGuiApplication

    window = MainWindow()
    screen = window.screen() or QGuiApplication.primaryScreen()
    available = screen.availableGeometry()
    size = window._default_window_size()
    # Either it fits inside the usable screen, or it was floored at the
    # minimum sensible default because the screen is smaller than that.
    assert size.width() <= max(available.width(), MainWindow._MIN_DEFAULT_WINDOW_SIZE.width())
    assert size.height() <= max(available.height(), MainWindow._MIN_DEFAULT_WINDOW_SIZE.height())
    window.close()


def test_center_on_screen_keeps_the_frame_within_the_usable_area():
    from PySide6.QtGui import QGuiApplication

    window = MainWindow()
    window.resize(800, 600)
    window._center_on_screen()
    screen = window.screen() or QGuiApplication.primaryScreen()
    available = screen.availableGeometry()
    frame = window.frameGeometry()
    assert frame.left() >= available.left()
    assert frame.top() >= available.top()
    window.close()


def test_show_all_controllers_toggle_overrides_disabled_controllers():
    from djmidi import catalog

    window = MainWindow()
    try:
        definition = catalog.all_controller_definitions()[0]
        target = definition.name
        # Enablement is keyed by plugin_id (falling back to name), same as
        # _apply_plugin_preferences and the Preferences dialog.
        window.preferences.disable(definition.plugin_id or definition.name)
        window._show_all_controllers = False
        window._apply_plugin_preferences()
        assert target not in catalog.CONTROLLER_NAMES

        window._on_show_all_controllers_toggled(True)
        assert window._show_all_controllers is True
        assert target in catalog.CONTROLLER_NAMES
        assert catalog._registry._ENABLED_PLUGIN_IDS is None

        window._on_show_all_controllers_toggled(False)
        assert target not in catalog.CONTROLLER_NAMES
    finally:
        catalog.set_enabled_plugin_ids(None)
        window.close()


def test_show_all_controllers_toggle_persists_to_settings():
    from unittest.mock import Mock

    from djmidi import catalog

    window = MainWindow()
    fake_settings = Mock()
    try:
        with patch.object(window, "_layout_settings", return_value=fake_settings):
            window._on_show_all_controllers_toggled(True)
        fake_settings.setValue.assert_any_call("view/show_all_controllers", True)
    finally:
        catalog.set_enabled_plugin_ids(None)
        window.close()


def test_show_all_controllers_action_is_in_the_tools_menu():
    from djmidi import catalog

    window = MainWindow()
    try:
        action = window._show_all_controllers_action
        assert action.isCheckable()
        assert not action.isChecked()
    finally:
        catalog.set_enabled_plugin_ids(None)
        window.close()


def test_performance_mode_action_is_in_the_tools_menu():
    window = MainWindow()
    try:
        action = window._performance_mode_action
        assert action.isCheckable()
        assert not action.isChecked()
    finally:
        window.close()


def test_performance_mode_on_shrinks_tree_and_zooms_layout_views():
    from djmidi.gui.main_window import _PERFORMANCE_TREE_RATIO, _PERFORMANCE_ZOOM_FACTOR

    window = _loaded_window()
    try:
        window._on_performance_mode_toggled(True)
        for splitter in window._pair_splitters:
            assert window._pair_ratio_by_id[id(splitter)] == _PERFORMANCE_TREE_RATIO
        for view in (window.layout_view, window.deck_layout_view, window.controller_layout_view):
            assert view._view.transform().m11() == _PERFORMANCE_ZOOM_FACTOR
    finally:
        window.close()


def test_performance_mode_off_restores_prior_ratios_and_zoom():
    window = _loaded_window()
    try:
        for splitter in window._pair_splitters:
            window._pair_ratio_by_id[id(splitter)] = 0.7
        window._on_performance_mode_toggled(True)
        window._on_performance_mode_toggled(False)
        for splitter in window._pair_splitters:
            assert window._pair_ratio_by_id[id(splitter)] == 0.7
        # Reset means giving up performance mode's manual scale factor, not
        # necessarily an identity transform -- the resize-driven "maximize
        # space" auto-fit may still apply its own scale at factor 1.0 (see
        # test_layout_view.py's test_set_zoom_back_to_one_resets_the_transform).
        for view in (window.layout_view, window.deck_layout_view, window.controller_layout_view):
            assert view._manual_zoom_factor == 1.0
    finally:
        window.close()


def test_performance_mode_ratio_survives_a_resize():
    from djmidi.gui.main_window import _PERFORMANCE_TREE_RATIO

    window = _loaded_window()
    try:
        window._on_performance_mode_toggled(True)
        window.resize(window.width() + 50, window.height() + 50)
        QApplication.processEvents()
        for splitter in window._pair_splitters:
            assert window._pair_ratio_by_id[id(splitter)] == _PERFORMANCE_TREE_RATIO
    finally:
        window.close()


def test_no_emulator_instances_exist_until_requested():
    window = MainWindow()
    try:
        assert window._emulator_docks == {}
    finally:
        window.close()


def test_new_emulator_instance_creates_a_visible_dock():
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    try:
        dock = window._create_emulator_instance()
        QApplication.processEvents()
        assert dock.isVisible()
        assert len(window._emulator_docks) == 1
    finally:
        window.close()


def test_multiple_emulator_instances_can_be_open_at_once_for_different_controllers():
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    try:
        dock_a = window._create_emulator_instance("DDJ-XP2")
        dock_b = window._create_emulator_instance("XDJ-XZ")
        assert len(window._emulator_docks) == 2
        assert dock_a.widget().current_controller() == "DDJ-XP2"
        assert dock_b.widget().current_controller() == "XDJ-XZ"
    finally:
        window.close()


def test_closing_an_emulator_instance_removes_it_from_tracking():
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    try:
        window._create_emulator_instance()
        (instance_id,) = window._emulator_docks.keys()
        window._close_emulator_instance(instance_id)
        assert window._emulator_docks == {}
    finally:
        window.close()


def test_new_controller_emulator_action_triggers_a_new_instance():
    window = MainWindow()
    try:
        assert window._new_emulator_action.text() == "New Controller Emulator…"
        window._new_emulator_action.trigger()
        assert len(window._emulator_docks) == 1
    finally:
        window.close()


def test_controller_emulator_instance_resolves_against_the_loaded_config():
    window = _loaded_window()
    try:
        dock = window._create_emulator_instance()
        assert dock.widget()._config_provider() is window.config
    finally:
        window.close()


def test_controller_applied_refreshes_every_emulator_instance_and_clears_reverse_lookup_cache(monkeypatch):
    from djmidi.gui import layout as layout_mod

    window = MainWindow()
    try:
        dock = window._create_emulator_instance()
        layout_mod.reverse_lookup("DDJ-XP2")  # populate the cache
        cleared = []
        monkeypatch.setattr(layout_mod, "clear_reverse_lookup_cache", lambda: cleared.append(True))
        refreshed = []
        monkeypatch.setattr(dock.widget(), "refresh_controllers", lambda: refreshed.append(True))
        window._on_controller_applied("DDJ-XP2")
        assert cleared == [True]
        assert refreshed == [True]
    finally:
        window.close()


def test_close_event_persists_open_emulator_controllers():
    window = MainWindow()
    window._create_emulator_instance("DDJ-XP2")
    window._create_emulator_instance("XDJ-XZ")
    fake_settings = Mock()
    with patch.object(window, "_layout_settings", return_value=fake_settings):
        window.close()
    saved_calls = {c.args[0]: c.args[1] for c in fake_settings.setValue.call_args_list}
    assert sorted(saved_calls["emulator/open_controllers"]) == ["DDJ-XP2", "XDJ-XZ"]


def test_restore_emulator_instances_reopens_saved_controllers():
    from unittest.mock import Mock

    window = MainWindow()
    try:
        fake_settings = Mock()
        fake_settings.value.return_value = ["DDJ-XP2", "XDJ-XZ"]
        window._restore_emulator_instances(fake_settings)
        controllers = sorted(dock.widget().current_controller() for dock in window._emulator_docks.values())
        assert controllers == ["DDJ-XP2", "XDJ-XZ"]
    finally:
        window.close()


def test_restore_emulator_instances_handles_a_single_saved_controller_as_a_bare_string():
    """QSettings can collapse a single-element string list back to a bare
    string on some platforms/backends."""
    from unittest.mock import Mock

    window = MainWindow()
    try:
        fake_settings = Mock()
        fake_settings.value.return_value = "DDJ-XP2"
        window._restore_emulator_instances(fake_settings)
        assert len(window._emulator_docks) == 1
    finally:
        window.close()


def test_edit_column_hidden_on_non_tree_tabs():
    from djmidi import catalog

    window = MainWindow()
    try:
        for key in ("intro", "setup", "images"):
            window.left_tabs.setCurrentIndex(window._tab_indexes[key])
            assert not window._right_splitter.isVisibleTo(window), key
        for key in ("channel", "deck", "controller"):  # no mapping yet: the hint gets the room
            window.left_tabs.setCurrentIndex(window._tab_indexes[key])
            assert not window._right_splitter.isVisibleTo(window), key
        from djmidi.parser import parse_file

        window.config = parse_file(str(FIXTURE))
        for key in ("channel", "deck", "controller"):
            window.left_tabs.setCurrentIndex(window._tab_indexes[key])
            assert window._right_splitter.isVisibleTo(window), key
    finally:
        catalog.set_enabled_plugin_ids(None)
        window.close()


def test_on_live_midi_event_holds_and_releases_the_active_highlight():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    press = MidiEvent(direction="in", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    window._on_live_midi_event(press)
    QApplication.processEvents()
    assert window.layout_view._active_keys
    assert window.deck_layout_view._active_keys
    assert window.controller_layout_view._active_keys

    release = MidiEvent(direction="in", channel="8", event_type="Note Off", data1="64", data2="0", timestamp=0.1)
    window._on_live_midi_event(release)
    QApplication.processEvents()
    assert not window.layout_view._active_keys
    assert not window.controller_layout_view._active_keys
    window.close()


def test_on_live_midi_event_treats_velocity_zero_note_on_as_a_release():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.layout_view._active_keys
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="8", event_type="Note On", data1="64", data2="0", timestamp=0.1)
    )
    QApplication.processEvents()
    assert not window.layout_view._active_keys
    window.close()


def test_on_live_midi_event_holds_an_open_emulator_and_the_image_overlay():
    from djmidi.gui.controller_emulator import ControllerEmulatorView
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window.controller_image_view.set_controller("DDJ-XP2")
    window.controller_image_view._geometry_checkbox.setChecked(True)
    dock = window._create_emulator_instance("DDJ-XP2")
    emu = dock.widget()
    assert isinstance(emu, ControllerEmulatorView)

    press = MidiEvent(direction="in", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    window._on_live_midi_event(press)
    QApplication.processEvents()
    assert emu._emulator._live_active_keys
    assert window.controller_image_view._active_labels

    release = MidiEvent(direction="in", channel="8", event_type="Note Off", data1="64", data2="0", timestamp=0.1)
    window._on_live_midi_event(release)
    QApplication.processEvents()
    assert not emu._emulator._live_active_keys
    assert not window.controller_image_view._active_labels
    window.close()


def test_output_direction_note_latches_an_led_highlight_without_flashing_or_selecting():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    on = MidiEvent(direction="out", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    window._on_live_midi_event(on)
    QApplication.processEvents()
    assert window.layout_view._led_keys
    assert window.deck_layout_view._led_keys
    assert window.controller_layout_view._led_keys
    # Output-direction feedback is passive state, not a user gesture:
    # no momentary held state, no flash pulse, no cross-tab selection.
    assert not window.layout_view._active_keys
    assert not window.layout_view._flash_keys
    assert not window.layout_view._selected_keys

    off = MidiEvent(direction="out", channel="8", event_type="Note Off", data1="64", data2="0", timestamp=0.1)
    window._on_live_midi_event(off)
    QApplication.processEvents()
    assert not window.layout_view._led_keys
    assert not window.controller_layout_view._led_keys
    window.close()


def test_output_direction_velocity_zero_note_on_clears_the_led():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window._on_live_midi_event(
        MidiEvent(direction="out", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.layout_view._led_keys
    window._on_live_midi_event(
        MidiEvent(direction="out", channel="8", event_type="Note On", data1="64", data2="0", timestamp=0.1)
    )
    QApplication.processEvents()
    assert not window.layout_view._led_keys
    window.close()


def test_output_direction_led_drives_the_emulator_and_image_overlay():
    from djmidi.gui.controller_emulator import ControllerEmulatorView
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window.controller_image_view.set_controller("DDJ-XP2")
    window.controller_image_view._geometry_checkbox.setChecked(True)
    dock = window._create_emulator_instance("DDJ-XP2")
    emu = dock.widget()
    assert isinstance(emu, ControllerEmulatorView)

    window._on_live_midi_event(
        MidiEvent(direction="out", channel="8", event_type="Note On", data1="64", data2="127", timestamp=0.0)
    )
    QApplication.processEvents()
    assert emu._emulator._led_keys
    assert window.controller_image_view._led_labels
    assert not emu._emulator._live_active_keys  # kept apart from the input-direction hold

    window._on_live_midi_event(
        MidiEvent(direction="out", channel="8", event_type="Note Off", data1="64", data2="0", timestamp=0.1)
    )
    QApplication.processEvents()
    assert not emu._emulator._led_keys
    assert not window.controller_image_view._led_labels
    window.close()


def test_output_direction_control_change_does_not_touch_led_state():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window._on_live_midi_event(
        MidiEvent(direction="out", channel="8", event_type="Control Change", data1="64", data2="127", timestamp=0.0)
    )
    QApplication.processEvents()
    assert not window.layout_view._led_keys
    window.close()


def test_live_jog_turn_spins_the_jog_glyph_without_moving_the_selection():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    key = ("XDJ-XZ", "DISPLAY", "Jog wheel")
    window.layout_view.set_selected_keys({("XDJ-XZ", "DECK", "PLAY/PAUSE")})
    before = set(window.layout_view._selected_keys)

    # XDJ-XZ deck-1 platter turn: CC 34 (0x22) on channel 1, value 0x45 = +5.
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="1", event_type="Control Change", data1="34", data2="69", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.layout_view._jog_angles.get(key)
    assert window.deck_layout_view._jog_angles.get(key)
    assert window.controller_layout_view._jog_angles.get(key)
    # A jog turn is motion feedback, not a "user picked this" gesture.
    assert window.layout_view._selected_keys == before
    window.close()


def test_live_jog_turn_drives_an_open_emulator_for_the_same_controller():
    from djmidi.gui.controller_emulator import ControllerEmulatorView
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    dock = window._create_emulator_instance("XDJ-XZ")
    emu = dock.widget()
    assert isinstance(emu, ControllerEmulatorView)
    other = window._create_emulator_instance("DDJ-XP2").widget()

    window._on_live_midi_event(
        MidiEvent(direction="in", channel="2", event_type="Control Change", data1="33", data2="60", timestamp=0.0)
    )
    QApplication.processEvents()
    # deck 2 -> right-tray jog on XDJ-XZ.
    assert emu._emulator._jog_angles.get(("XDJ-XZ", "DISPLAY", "Jog wheel (R)"))
    assert other._emulator._jog_angles == {}  # different controller, untouched
    window.close()


def test_non_jog_control_change_is_left_to_the_normal_lookup_path():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="1", event_type="Control Change", data1="7", data2="100", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.layout_view._jog_angles == {}
    window.close()


def test_live_jog_turn_spins_the_controller_images_overlay_when_it_shows_that_controller():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window.controller_image_view.set_controller("XDJ-XZ")
    window.controller_image_view._geometry_checkbox.setChecked(True)

    # deck 2 -> right-tray jog, which has its own "Jog wheel (R)" marker:
    # it spins, the left one doesn't.
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="2", event_type="Control Change", data1="34", data2="70", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.controller_image_view._jog_angles.get("Jog wheel (R)")
    assert "Jog wheel" not in window.controller_image_view._jog_angles
    # deck 1 -> the left one.
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="1", event_type="Control Change", data1="34", data2="70", timestamp=0.05)
    )
    QApplication.processEvents()
    assert window.controller_image_view._jog_angles.get("Jog wheel")

    # A different controller on that tab -> untouched.
    window.controller_image_view.set_controller("DDJ-XP2")
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="1", event_type="Control Change", data1="34", data2="70", timestamp=0.1)
    )
    QApplication.processEvents()
    assert "Jog wheel" not in window.controller_image_view._jog_angles
    window.close()


def test_live_ddj_rev5_jog_turn_spins_the_matching_side_on_controller_images():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window.controller_image_view.set_controller("DDJ-REV5")
    window.controller_image_view._geometry_checkbox.setChecked(True)
    # Deck 4 platter (CC 0x22 on channel 4) -> the right jog.
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="4", event_type="Control Change", data1="34", data2="70", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.controller_image_view._jog_angles.get("Jog wheel (R)")
    assert "Jog wheel" not in window.controller_image_view._jog_angles
    window.close()


def test_live_ddj_1000_jog_turn_spins_its_layout_jog_glyph():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    key = ("DDJ-1000", "DISPLAY", "Jog wheel")
    # DDJ-1000 platter, deck-1 channel, CC 0x21 ("33"), value 0x46 = +6.
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="1", event_type="Control Change", data1="33", data2="70", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.layout_view._jog_angles.get(key)
    assert window.controller_layout_view._jog_angles.get(key)
    window.close()


def test_live_ddj_flx10_jog_turn_spins_its_layout_jog_glyph():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    key = ("DDJ-FLX10", "DISPLAY", "Jog wheel")
    # DDJ-FLX10 platter (vinyl-off), deck-1 channel, CC 0x23 ("35"), 0x46 = +6.
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="1", event_type="Control Change", data1="35", data2="70", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.layout_view._jog_angles.get(key)
    assert window.controller_layout_view._jog_angles.get(key)
    window.close()


def test_live_ddj_rev1_jog_turn_spins_its_layout_jog_glyph():
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    key = ("DDJ-REV1", "DISPLAY", "Jog wheel")
    # DDJ-REV1 wheel-side, deck-1 channel, CC 0x21 ("33"), value 0x3A = -6.
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="1", event_type="Control Change", data1="33", data2="58", timestamp=0.0)
    )
    QApplication.processEvents()
    assert window.layout_view._jog_angles.get(key)
    assert window.controller_layout_view._jog_angles.get(key)
    window.close()


# ─── theme ──────────────────────────────────────────────────────────────────


def test_mapping_trees_restyle_live_on_a_theme_switch():
    """Every By Channel/Deck/Controller tree used to be built with a literal
    hardcoded copy of the dark palette, so switching to Light in Preferences
    left them stuck dark. _style_mapping_tree must rebuild from the current
    theme.colors() on theme.signals.themeChanged, not just at construction."""
    from PySide6.QtWidgets import QTreeView

    from djmidi.gui import theme

    window = _loaded_window()
    # Only the mapping trees carry a per-widget stylesheet; the Music
    # Library tab's category tree is themed by the app-wide stylesheet.
    views = [
        view
        for view in window.findChildren(QTreeView)
        if not window.music_library_view.isAncestorOf(view)
    ]
    assert views
    try:
        theme.apply_theme(QApplication.instance(), "light")
        QApplication.processEvents()
        for view in views:
            assert theme.colors("light")["field_bg"] in view.styleSheet()
            assert theme.colors("dark")["field_bg"] not in view.styleSheet()

        theme.apply_theme(QApplication.instance(), "dark")
        QApplication.processEvents()
        for view in views:
            assert theme.colors("dark")["field_bg"] in view.styleSheet()
    finally:
        theme.apply_theme(QApplication.instance(), "dark")
        window.close()


def test_reloading_the_mapping_then_switching_theme_does_not_crash():
    """Reloading replaces the whole column splitter (splitter_utils
    .replace_splitter -> deleteLater()) without ever disconnecting the old
    trees' theme.signals.themeChanged connection -- a later theme switch
    must not try to restyle an already-deleted QTreeView."""
    from djmidi.gui import theme

    window = _loaded_window()
    window._load_tree()
    QApplication.processEvents()
    try:
        theme.apply_theme(QApplication.instance(), "light")
        QApplication.processEvents()
        theme.apply_theme(QApplication.instance(), "dark")
        QApplication.processEvents()
    finally:
        theme.apply_theme(QApplication.instance(), "dark")
        window.close()


def test_refresh_tree_row_layout_does_not_change_expand_state():
    """_refresh_tree_row_layout toggles each *visible* branch row's expand
    state off and immediately back to force Qt to repaint it (see the
    docstring for the underlying Qt repaint-cache quirk); across the whole
    tree (visible or not, since a toggle is only ever a net no-op) this
    must never change the tree's actual expand state -- a UI no-op, purely
    to force a repaint, not an intentional collapse/expand."""
    from djmidi.gui.main_window import _refresh_tree_row_layout

    window = _loaded_window()
    window.left_tabs.setCurrentIndex(window._tab_indexes["controller"])
    QApplication.processEvents()
    view = window._controller_tree_views[0]
    model = view.model()

    def branch_indexes(parent=None):
        parent_index = parent if parent is not None else view.rootIndex()
        for row in range(model.rowCount(parent_index)):
            index = model.index(row, 0, parent_index)
            if model.hasChildren(index):
                yield index
                yield from branch_indexes(index)

    before = {index: view.isExpanded(index) for index in branch_indexes()}
    assert before  # sanity: the fixture's DDJ-XP2 catalog has branch rows
    assert not all(before.values())  # and at least one stays collapsed by default

    _refresh_tree_row_layout(view)

    after = {index: view.isExpanded(index) for index in branch_indexes()}
    assert after == before
    window.close()


def test_refresh_tree_row_layout_only_touches_rows_inside_the_viewport():
    """The first version of this function walked the *entire* model
    recursively regardless of what was actually on screen. That's wrong on
    its own terms (an off-screen row has nothing stale to fix -- scrolling
    to it afterwards already repaints correctly on its own), and it turned
    a pre-existing, previously-harmless leak into a real cost: a tree whose
    widget hasn't been destroyed yet (theme.signals.themeChanged is a
    persistent module-level signal a closed-but-not-yet-garbage-collected
    window's trees stay connected to) kept paying for a full recursive
    walk on every future theme switch for as long as it lingered, which
    measurably compounded across this test file's many _loaded_window()
    calls. Bounding the walk to the viewport keeps the cost to "however
    many rows are on screen" regardless of model size or how many stale
    connections have piled up."""
    window = _loaded_window()
    window.left_tabs.setCurrentIndex(window._tab_indexes["channel"])
    QApplication.processEvents()
    view = next(iter(window._channel_model_owner.values()))[0]

    touched: list[object] = []
    original_set_expanded = view.setExpanded

    def spy_set_expanded(index, expand):
        touched.append(index)
        original_set_expanded(index, expand)

    view.setExpanded = spy_set_expanded
    try:
        from djmidi.gui.main_window import _refresh_tree_row_layout

        _refresh_tree_row_layout(view)
    finally:
        view.setExpanded = original_set_expanded

    viewport_bottom = view.viewport().rect().bottom()
    for index in touched:
        assert view.visualRect(index).top() <= viewport_bottom

    def total_row_count(model, parent=None) -> int:
        parent_index = parent if parent is not None else view.rootIndex()
        total = model.rowCount(parent_index)
        for row in range(model.rowCount(parent_index)):
            total += total_row_count(model, model.index(row, 0, parent_index))
        return total

    # setExpanded is called twice per visible branch row (off, then back
    # on) -- this fixture's channel column has far more total rows, across
    # every nesting level, than could ever fit in one screen's viewport.
    assert len(touched) < total_row_count(view.model())
    window.close()


def test_by_controller_collapsed_sections_restyle_live_on_a_theme_switch():
    """A real repaint bug, not just a stale-stylesheet-string one: Qt leaves
    a row's already-laid-out area showing the *previous* theme's background
    until its expand state is touched again. By Controller's sections that
    stay collapsed (_apply_controller_expand_state only expands the ones
    with a used leaf) never got that nudge from a plain setStyleSheet()
    call, so a live theme switch left them stuck dark -- checking
    view.styleSheet() alone (as the test above does) can't catch this,
    since the stylesheet *text* was always correct; only the rendered
    pixels were wrong. Reproduced and fixed via _refresh_tree_row_layout, a
    recursive, net-no-op expand-state toggle."""
    from djmidi.gui import theme

    window = _loaded_window()
    window.left_tabs.setCurrentIndex(window._tab_indexes["controller"])
    QApplication.processEvents()
    view = window._controller_tree_views[0]
    model = view.model()
    collapsed_index = next(
        model.index(row, 0)
        for row in range(model.rowCount())
        if model.hasChildren(model.index(row, 0)) and not view.isExpanded(model.index(row, 0))
    )
    try:
        theme.apply_theme(QApplication.instance(), "light")
        QApplication.processEvents()
        view.scrollTo(collapsed_index)
        QApplication.processEvents()

        rect = view.visualRect(collapsed_index)
        assert not rect.isEmpty()
        pixmap = view.viewport().grab(rect)
        sampled = pixmap.toImage().pixelColor(rect.width() // 2, rect.height() // 2)
        sampled_rgb = (sampled.red(), sampled.green(), sampled.blue())

        light_candidates = {
            QColor(theme.colors("light")[key]).getRgb()[:3] for key in ("field_bg", "table_alt")
        }
        dark_candidates = {
            QColor(theme.colors("dark")[key]).getRgb()[:3] for key in ("field_bg", "table_alt")
        }
        assert sampled_rgb not in dark_candidates
        assert sampled_rgb in light_candidates
    finally:
        theme.apply_theme(QApplication.instance(), "dark")
        window.close()


def test_draft_panel_never_shrinks_below_its_minimum_size_in_main_window():
    """Widening the issue #19 audit (offscreen MainWindow.grab() at more
    window sizes) found a second, worse repro on Controller Setup than the
    already-fixed MIDI input/Output row: at 500x400 (and smaller) the
    tab's aggregate content height exceeds the window, and with no scroll
    protection at the top level Qt compressed every sibling -- including
    the "Draft" panel (hint text + Session/Import/Apply toolbar) -- below
    its minimumSizeHint to fit. A squeezed QLabel doesn't clip cleanly:
    draft_hint kept painting its full wrapped text inside a near-zero-
    height rect, visibly overlapping the toolbar row underneath it
    (confirmed via geometry before the fix: the Draft QFrame fell from its
    120px minimumSizeHint to 61px at 500x400 and 16px at 320x240).

    Reproducing this needs the real MainWindow, not a bare
    ControllerSetupView(): MainWindow's explicit setMinimumSize(320, 240)
    overrides the layout's own computed minimum, which is what actually
    lets the tab be squeezed this far -- a bare top-level view has no such
    override, so Qt just clamps resize() to the layout's minimumSize and
    never reproduces the squeeze (confirmed by trying that shape first).

    Fixed by giving the name row + "Draft" + "MIDI input"/"MIDI Output"
    their own QScrollArea (header_scroll, controller_setup.py) ahead of
    the results table, using a small _AutoSizeScrollArea subclass so the
    scroll area's sizeHint actually tracks its content instead of Qt's
    default (which doesn't, and starved the region of height it should
    get even at sizes with plenty of room -- verified separately at
    1280x820, previously scroll-free, which still renders complete)."""
    from PySide6.QtWidgets import QLabel

    window = _loaded_window()
    window.left_tabs.setCurrentIndex(window._tab_indexes["setup"])
    window.resize(500, 400)
    QApplication.processEvents()

    setup_view = window.controller_setup_view
    draft_frame = next(
        frame
        for frame in setup_view._panel_frames
        if any(lbl.text() == "Your controller profile" for lbl in frame.findChildren(QLabel))
    )
    assert draft_frame.height() >= draft_frame.minimumSizeHint().height()
    window.close()


def test_tool_dock_geometry_never_extends_past_the_window_edge():
    """Widening the issue #19 audit further (after the Draft panel fix)
    found a worse variant of the same "aggregate minimum exceeds the
    window" bug: Live Monitor, MIDI Clock, and Metronome each had no
    scroll protection in their own content at all (unlike MIDI Routing,
    which already wrapped its content in a QScrollArea). At a narrow
    enough docked width, QMainWindow doesn't shrink a dock below its
    minimumSizeHint to keep it inside the window -- it lets the dock's
    *geometry* extend past the window's right edge instead, silently
    clipping that dock's own title bar (the Undock/Close buttons
    MainWindow builds via _build_dock_title_bar) along with it. Confirmed
    via geometry before the fix: the MIDI Clock dock's right edge sat at
    755 in a 700px-wide window. Fixed the same way as MIDI Routing and the
    Draft panel: wrap each view's content in a QScrollArea (MidiClockView,
    MetronomeView) or just its non-elastic header row (LiveMonitorView,
    whose self._log table is already its own QAbstractScrollArea) --
    scroll_utils.AutoSizeScrollArea, not a plain QScrollArea, for
    LiveMonitorView since its top row shares a layout with that stretch=1
    table sibling."""
    window = _loaded_window()
    window.left_tabs.setCurrentIndex(window._tab_indexes["controller"])
    window.resize(700, 500)
    QApplication.processEvents()

    for key in ("clock", "monitor", "metronome"):
        window._show_tool_dock(key)
        QApplication.processEvents()
        dock = window._tool_docks[key]
        right_edge = dock.geometry().x() + dock.geometry().width()
        assert right_edge <= window.width(), f"{key} dock extends past the window edge"
        dock.hide()
    window.close()


def test_controller_emulator_dock_geometry_never_extends_past_the_window_edge():
    """Same bug class as test_tool_dock_geometry_never_extends_past_the_window_edge
    above, found in a later pass of the same issue #19 audit: the Controller
    Emulator dock is created dynamically (_create_emulator_instance), not one
    of MainWindow's three fixed tool docks, so it was never covered by the
    v0.47.82 fix above -- it had no scroll protection in its own content at
    all. Confirmed via geometry before the fix: at a 550px-wide window this
    dock's minimumSizeHint (305 wide) pushed its right edge to 581, clipping
    its title bar (Undock/Close, built by
    MainWindow._build_emulator_dock_title_bar) along with it. Fixed the same
    way as MidiClockView/MetronomeView: wrap the whole content in a plain
    QScrollArea (widgetResizable), which reports a small minimumSizeHint (238
    wide, down from 305) regardless of the schematic's real size, letting the
    dock actually shrink to fit at this width -- confirmed via bisection that
    600px was already clean pre-fix, so 550 is the tightest width that
    isolates this regression. A smaller residual overflow remains below
    ~500px, same as the fixed tool docks' own unchanged behavior at their
    320x240 floor (see the test above) -- not a regression from this fix."""
    window = _loaded_window()
    window.left_tabs.setCurrentIndex(window._tab_indexes["controller"])
    window.resize(550, 500)
    QApplication.processEvents()

    dock = window._create_emulator_instance("DDJ-XP2")
    QApplication.processEvents()
    right_edge = dock.geometry().x() + dock.geometry().width()
    assert right_edge <= window.width(), "Controller Emulator dock extends past the window edge"
    window.close()


def test_many_channel_columns_scroll_instead_of_truncating():
    """A real Traktor XDJ-XZ .tsi spans 10 MIDI channels: every column keeps
    a readable width and the row scrolls sideways instead."""
    import zipfile

    from djmidi.gui.main_window import MAPPING_COLUMN_MIN_WIDTH
    from djmidi.software.traktor import parse_string

    archive = Path(__file__).parent.parent / "data" / "traktor" / "xdj-xz-settings.tsi.zip"
    with zipfile.ZipFile(archive) as bundle:
        text = bundle.read(next(n for n in bundle.namelist() if n.endswith(".tsi"))).decode("utf-8")
    window = MainWindow()
    window.resize(1400, 860)
    window.show()
    window.config = parse_string(text)
    window.software_id = "traktor"
    window.current_path = Path("xdj-xz-settings.tsi")
    window._load_tree()
    window.left_tabs.setCurrentIndex(window._tab_indexes["channel"])
    QApplication.processEvents()
    try:
        assert window.channel_splitter.count() >= 10
        widths = [window.channel_splitter.widget(i).width() for i in range(window.channel_splitter.count())]
        assert min(widths) >= MAPPING_COLUMN_MIN_WIDTH
        assert window._channel_columns_scroll.horizontalScrollBar().maximum() > 0
    finally:
        window.close()


def test_few_channel_columns_still_fill_the_width():
    window = _loaded_window()
    window.resize(1600, 1000)
    QApplication.processEvents()
    try:
        assert window._channel_columns_scroll.horizontalScrollBar().maximum() == 0
    finally:
        window.close()


def test_glyph_only_buttons_leave_room_for_their_glyph():
    """Issue #19, seen on macOS: the theme's button padding left ~4px inside
    the fixed-size gear / refresh / window-menu buttons, so their glyphs
    rendered cut off. Those buttons drop the padding, so each one's own
    minimum size now fits inside its fixed size."""
    from PySide6.QtWidgets import QPushButton

    from djmidi.gui import simple_mode

    window = MainWindow()
    simple_mode.apply(True)  # Live send (and its refresh button) is an Expert-mode tool
    window._show_tool_dock("monitor")
    window.show()
    # The live-send refresh button lives in the By Channel layout view.
    window.left_tabs.setCurrentIndex(window._tab_indexes["channel"])
    QApplication.processEvents()
    try:
        compact = [b for b in window.findChildren(QPushButton) if b.property("compact") and b.isVisible()]
        texts = {b.text() for b in compact}
        assert {"⚙", "⟳", "☰"} <= texts
        for button in compact:
            hint = button.minimumSizeHint()
            assert button.width() >= hint.width() - 1, (button.text(), button.width(), hint.width())
        # The window menu shows a text glyph, not QStyle's title-bar icon
        # (the Qt logo on macOS).
        assert all(b.icon().isNull() for b in compact if b.text() == "☰")
    finally:
        window.close()
        simple_mode.apply(False)


def test_file_menu_is_organized_by_object():
    """Issue #175: the mapping actions, then the controller profile, then
    imports/exports, all reachable from File."""
    window = MainWindow()
    try:
        file_menu = next(a.menu() for a in window.menuBar().actions() if a.text() == "&File")
        labels = [a.text() for a in file_menu.actions() if not a.isSeparator()]
        assert labels[:10] == [
            "&Open Mapping...",
            "Open &Recent Mapping",
            "&Save Mapping",
            "Save Mapping &As...",
            "Restore &Previous Version...",
            "Co&mpare Mapping With...",
            "Compare With Previous &Version",
            "Save S&napshot...",
            "Snapshots...",
            window._reveal_action.text(),
        ]
        assert {"&Controller Profile", "&Import", "&Export"} <= set(labels)
    finally:
        window.close()


def test_recent_mappings_fill_the_menu_and_the_dashboard(tmp_path):
    window = MainWindow()
    try:
        first, second = tmp_path / "a.xml", tmp_path / "b.xml"
        for path in (first, second):
            path.write_text("<midi/>")
            window._remember_mapping(path)
        assert [a.text().split("  —  ")[0] for a in window._recent_menu.actions()] == ["b.xml", "a.xml"]
        assert window._recent_menu.isEnabled()
        assert "a.xml" in window.introduction_view._files_recent_label.text()
    finally:
        window.close()


def test_restore_previous_version_uses_the_backup_next_to_the_mapping(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    window = MainWindow()
    try:
        mapping = tmp_path / "mapping.xml"
        mapping.write_text("new")
        (tmp_path / "mapping.xml.bak").write_text("previous")
        window.current_path = mapping
        window._refresh_file_actions()
        assert window._rollback_action.isEnabled()
        assert window.introduction_view._files_buttons["restore"].isEnabled()
        reloaded = []
        monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
        monkeypatch.setattr(window, "_load_mapping_from_path", reloaded.append)
        window._on_rollback_last_save()
        assert mapping.read_text() == "previous"
        assert reloaded == [mapping]
    finally:
        window.close()


def test_sync_sets_live_in_the_sync_folder(tmp_path):
    """Issue #175: sync sets are read from the user's Sync folder at launch
    and every preferences save mirrors them back there."""
    from djmidi import sync_store, user_paths
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage

    sync_set = ControllerSyncSet("DDJ-XP2", "Port", (SyncMessage.create("Note On", 1, 1, 127),))
    sync_store.save_sync_sets(user_paths.sync_dir(), [sync_set])
    window = MainWindow()
    try:
        assert window.preferences.controller_sync_sets == [sync_set]
        assert (user_paths.workspace_dir() / "README.txt").is_file()
        window.preferences.remove_sync_set("DDJ-XP2")
        window._save_preferences()
        assert list(user_paths.sync_dir().glob("*.json")) == []
    finally:
        window.close()


def test_last_mapping_reopens_with_its_software_without_asking(tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QInputDialog

    from djmidi import first_run

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(MainWindow, "_layout_settings", staticmethod(lambda: settings))
    mapping = tmp_path / "mapping.xml"
    mapping.write_text(FIXTURE.read_text())
    settings.setValue("files/last_mapping", str(mapping))
    settings.setValue("files/last_mapping_software", "serato")
    # A returning user: without it the first-run wizard opens (modal) on this
    # test's fresh preferences file.
    settings.setValue(first_run.WIZARD_DONE_SETTINGS_KEY, True)
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: (_ for _ in ()).throw(AssertionError("asked")))
    window = MainWindow()
    try:
        QApplication.processEvents()  # the reopen is queued
        assert window.current_path == mapping
        assert window.software_id == "serato" and window.config is not None
    finally:
        window.close()


def test_live_inpulse_500_jog_turn_decodes_twos_complement_per_side():
    # issue #347: MIDI COMMANDS sheet D1-16 / D2-16 -- CC 0x09 on B1 (deck
    # 1) / B5 (deck 2 +Shift), 0x01..0x3F clockwise, 0x7F..0x40 backwards.
    import pytest

    from djmidi.gui import jog as jog_mod
    from djmidi.midi_io import MidiEvent

    controller = "Hercules DJControl Inpulse 500"
    window = _loaded_window()
    window.controller_image_view.set_controller(controller)
    window.controller_image_view._geometry_checkbox.setChecked(True)
    emu = window._create_emulator_instance(controller).widget()

    window._on_live_midi_event(
        MidiEvent(direction="in", channel="2", event_type="Control Change", data1="9", data2="2", timestamp=0.0)
    )
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="6", event_type="Control Change", data1="9", data2="127", timestamp=0.01)
    )
    QApplication.processEvents()
    left = (controller, "DISPLAY", "Jog wheel")
    right = (controller, "DISPLAY", "Jog wheel (R)")
    # +2 ticks forward on the left, -1 tick (not +63) on the right.
    assert window.controller_layout_view._jog_angles[left] == pytest.approx(2 * jog_mod.DEGREES_PER_TICK)
    assert window.controller_layout_view._jog_angles[right] == pytest.approx(360 - jog_mod.DEGREES_PER_TICK)
    assert emu._emulator._jog_angles.get(right)
    assert window.controller_image_view._jog_angles.get("Jog wheel")
    assert window.controller_image_view._jog_angles.get("Jog wheel (R)")
    window.close()


def test_live_inpulse_500_shift_encoder_push_flashes_its_marker(monkeypatch):
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    window.controller_image_view.set_controller("Hercules DJControl Inpulse 500")
    window.controller_image_view._geometry_checkbox.setChecked(True)
    flashed: list[str] = []
    monkeypatch.setattr(window.controller_image_view, "flash_key", flashed.append)
    # SHIFT + Autoloop push (deck 1: channel 5, note 44), SHIFT + Browse push
    # (channel 4, note 0).
    for channel, note in (("5", "44"), ("4", "0")):
        window._on_live_midi_event(
            MidiEvent(direction="in", channel=channel, event_type="Note On", data1=note, data2="127", timestamp=0.0)
        )
    QApplication.processEvents()
    assert "AUTOLOOP (press)" in flashed
    assert "BROWSE (press)" in flashed
    window.close()


def test_controller_detection_question_never_blocks_startup(monkeypatch):
    """The question used to be a modal QMessageBox.question: asked while the
    window was built, it held a launch-time live set recording for 21 min."""
    from PySide6.QtWidgets import QMessageBox

    from djmidi.gui import main_window as module
    from djmidi.integration_detection import DetectionCandidate, DetectionResult

    candidate = DetectionCandidate("controller", "x", "Some Controller", 70, ("port name",))
    monkeypatch.setattr(module, "detect_controller_ports", lambda *_a, **_k: DetectionResult((candidate,), "ports"))
    window = MainWindow()
    window.preferences.detection_policy = "ask"
    applied = []
    monkeypatch.setattr(window, "_apply_detected_controller", lambda *args: applied.append(args))
    window._on_midi_ports_changed(["Some Port"])  # returns at once: nothing blocks
    box = window._detection_question
    assert box is not None and box.isVisible() and not applied
    box.button(QMessageBox.StandardButton.Yes).click()
    assert applied == [("Some Controller", 70, "port name")] and window._detection_question is None


def test_live_pitch_bend_moves_the_cmd_studio_4a_pitch_fader_on_its_emulator():
    """Issue #442: the Studio 4a's pitch faders send Pitch Bend; its emulator's
    fader follows, and the layouts' selection doesn't move."""
    from djmidi.gui.controller_emulator import ControllerEmulatorView
    from djmidi.midi_io import MidiEvent

    window = _loaded_window()
    emu = window._create_emulator_instance("Behringer CMD Studio 4a").widget()
    assert isinstance(emu, ControllerEmulatorView)
    other = window._create_emulator_instance("DDJ-XP2").widget()
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="2", event_type="Pitch Bend", data1="0", data2="16383", timestamp=0.0,
                  port="Studio 4A")
    )
    window._on_live_midi_event(
        MidiEvent(direction="in", channel="1", event_type="Control Change", data1="112", data2="90", timestamp=0.0,
                  port="Studio 4A")
    )
    QApplication.processEvents()
    values = emu._emulator._values
    assert values[("Behringer CMD Studio 4a", "DISPLAY", "PITCH FADER · Deck 2")] == 127
    assert values[("Behringer CMD Studio 4a", "DISPLAY", "VOLUME · Deck 1")] == 90
    assert not any(key[0] == "Behringer CMD Studio 4a" for key in other._emulator._values)
    window.close()
