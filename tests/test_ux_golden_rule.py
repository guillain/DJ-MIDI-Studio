"""Golden rule: our features must become obvious -- the next step is always
on screen, with one clear button."""

from pathlib import Path

from djmidi import startup_check as sc
from djmidi.gui.start_hint import StartHint


def _window(monkeypatch, inputs=()):
    from djmidi.gui import main_window as mw

    monkeypatch.setattr(mw, "list_input_ports", lambda: list(inputs))
    monkeypatch.setattr(mw, "list_output_ports", list)
    return mw, mw.MainWindow()


def test_mapping_views_say_what_to_do_before_a_mapping_is_open(monkeypatch):
    _mw, window = _window(monkeypatch)
    opened = []
    monkeypatch.setattr(window, "_on_open", lambda: opened.append(True))
    for splitter in (window.channel_splitter, window.deck_splitter, window.controller_splitter):
        hint = splitter.widget(0)
        assert isinstance(hint, StartHint) and hint.title_label.text() == "No mapping open yet"
    window.channel_splitter.widget(0).button.click()
    assert opened == [True]


def test_the_mapping_group_is_named_mapping(monkeypatch):
    from PySide6.QtWidgets import QTabWidget

    _mw, window = _window(monkeypatch)
    titles = [tabs.tabText(i) for tabs in window.left_tabs.findChildren(QTabWidget) for i in range(tabs.count())]
    assert "Mapping" in titles and "By…" not in titles


def test_the_dashboard_shows_the_setup_verdict_and_opens_the_check(monkeypatch):
    _mw, window = _window(monkeypatch, ["DDJ-XP2"])
    report = window.update_setup_summary()
    intro = window.introduction_view
    assert report.devices == ["DDJ-XP2"]
    assert intro.setup_headline.text().startswith("Almost ready")
    assert "DDJ-XP2" in intro.setup_devices.text()
    assert intro._setup_card.property("status") == sc.TODO
    intro.setup_check_button.click()
    assert window._startup_check_dialog is not None


def test_nothing_plugged_in_still_tells_the_dj_what_to_do(monkeypatch):
    _mw, window = _window(monkeypatch)
    window.update_setup_summary()
    assert "plug one in" in window.introduction_view.setup_devices.text()


def test_controller_setup_offers_learning_on_its_empty_table(monkeypatch):
    from djmidi.gui.controller_setup import ControllerSetupView

    view = ControllerSetupView()
    assert view._learn_button.text() == "Learn"
    assert view.table_empty_state.title_label.text() == "Nothing learned yet"
    started = []
    monkeypatch.setattr(view, "_start_learning", lambda: started.append(True))
    view._port_list.addItem("DDJ-XP2")
    from PySide6.QtCore import Qt

    view._port_list.item(view._port_list.count() - 1).setCheckState(Qt.CheckState.Unchecked)
    view.start_learning_from_hint()
    assert started and view._is_checked(view._port_list.count() - 1)


def test_the_studio_modes_are_chosen_at_the_top():
    from djmidi.gui.atelier_view import AtelierView

    view = AtelierView()
    labels = [b.text() for b in view.mode_group.buttons()]
    assert labels == ["Light scenes", "Remap", "Macros"]
    assert view.lower_tabs.tabBar().isHidden()
    assert view.mode_group.checkedId() == 0 and "lights up" in view.mode_hint.text()
    view.mode_group.button(2).click()
    assert view.editing_macros and view.mode_group.checkedId() == 2
    assert view.scene_actions.isHidden()  # save / send belong to scenes
    view.lower_tabs.setCurrentIndex(1)  # programmatic switches follow too
    assert view.mode_group.checkedId() == 1 and "act as another" in view.mode_hint.text()
    view.mode_group.button(0).click()
    assert not view.scene_actions.isHidden()


def test_an_empty_scene_says_how_to_start():
    from djmidi.gui.atelier_view import AtelierView

    view = AtelierView()
    view.resize(1000, 700)
    view.show()
    assert view.state_list.count() == 0
    assert view.state_empty.isVisible() and view.state_empty.title_label.text() == "No light in this scene yet"
    view.close()


def test_the_images_tab_says_what_it_is_for():
    from djmidi.gui.controller_image_view import ControllerImageView

    view = ControllerImageView()
    assert "Press a button on your controller" in view.usage_hint.text()


def test_preferences_group_what_a_dj_changes_and_hide_the_advanced():
    from PySide6.QtWidgets import QGroupBox

    from djmidi.gui.preferences_dialog import PreferencesDialog
    from djmidi.plugins.preferences import PluginPreferences

    dialog = PreferencesDialog(PluginPreferences())
    titles = [box.title() for box in dialog.findChildren(QGroupBox)]
    for title in ("Look", "When the app starts", "Controller sync", "Your files", "Advanced"):
        assert title in titles
    assert dialog.advanced_box.isHidden()
    dialog.show_advanced.setChecked(True)
    assert not dialog.advanced_box.isHidden()


def test_routing_off_offers_the_switch_in_its_own_window(monkeypatch):
    _mw, window = _window(monkeypatch)
    window.preferences.routing_enabled = False
    window.midi_routing_view.set_routing_enabled(False)
    assert not window.midi_routing_view.routing_off_banner.isHidden()
    saved = []
    monkeypatch.setattr(window, "_save_preferences", lambda: saved.append(True))
    window.midi_routing_view.enable_routing_button.click()
    assert window.preferences.routing_enabled and saved
    assert window.midi_routing_view.routing_off_banner.isHidden()


def test_the_live_monitor_log_says_how_to_start():
    from djmidi.gui.live_monitor import LiveMonitorView

    view = LiveMonitorView()
    assert view.log_empty_state.title_label.text() == "Nothing received yet"
    assert view._recording_label.isHidden()


def test_the_metronome_says_what_it_does():
    from djmidi.gui.metronome_view import MetronomeView

    assert "Controller Setup session" in MetronomeView().purpose_label.text()


def test_tools_have_their_own_menu_and_the_live_screens_are_buttons_of_the_top_bar(monkeypatch):
    _mw, window = _window(monkeypatch)
    menus = {a.text(): a.menu() for a in window.menuBar().actions() if a.menu()}
    assert list(menus)[:6] == ["&File", "&Edit", "&Tools", "&Macros", "&Tests", "&Help"]  # no View menu
    tools = menus["&Tools"].actions()
    for action in (window._new_emulator_action, window._layer_map_action, window._command_palette_action,
                   window._show_all_controllers_action, window._performance_mode_action):
        assert action in tools
    # The Live Dashboard once in the menus (Tests), and both live screens one click away in the top bar.
    in_menus = [a for menu in menus.values() for a in menu.actions() if a is window._live_dashboard_action]
    assert len(in_menus) == 1 and window._live_dashboard_action in menus["&Tests"].actions()
    corner = window.menuBar().cornerWidget()
    assert window._live_dashboard_button.parent() is corner and window._stage_mode_button.parent() is corner
    assert window._live_dashboard_button.text() == "Live Dashboard"
    from PySide6.QtGui import QKeySequence

    native = QKeySequence.SequenceFormat.NativeText
    assert window._live_dashboard_action.shortcut().toString(native) in window._live_dashboard_button.toolTip()
    assert window._stage_mode_action in window.actions()  # its shortcut works without a menu
    opened = []
    window.open_live_dashboard = lambda: opened.append(True)
    window._live_dashboard_button.click()
    assert opened == [True]
    toggled = []
    window._stage_mode_action.toggled.disconnect()
    window._stage_mode_action.toggled.connect(toggled.append)
    window._stage_mode_action.toggled.connect(window._stage_mode_button.setChecked)
    window._stage_mode_button.click()
    assert toggled == [True] and window._stage_mode_button.isChecked()
    window._stage_mode_action.setChecked(False)  # Esc leaves Stage Mode: the button follows
    assert not window._stage_mode_button.isChecked()
    assert window._latency_action in window._all_tests_menu.actions()  # every tool one submenu away
    assert window._test_center_action in menus["&Tests"].actions()
    assert window._tool_docks["monitor"].toggleViewAction() in tools
    assert window._helpful_notes_action in menus["&Help"].actions()
    assert window._sync_scene_label.text() == "Scene:"


def test_an_untagged_track_shows_its_file_name():
    from djmidi.gui.music_library_view import LibraryTableModel

    class Row:
        path = "/music/07 Anoa - Echoes.mp3"
        metadata = None
        category = None
        category_suggestion = None
        missing = False
        bpm = None
        camelot_key = None

    assert LibraryTableModel._display(Row(), "title") == "07 Anoa - Echoes"
    assert LibraryTableModel._display(Row(), "artist") == ""


def test_folders_fold_into_one_line_once_the_library_has_tracks(monkeypatch):
    from djmidi.gui.music_library_view import MusicLibraryView

    view = MusicLibraryView()
    view._update_first_steps()
    assert view._folders_summary_row.isHidden() and not view._folders_body.isHidden()
    monkeypatch.setattr(view.table_model, "rowCount", lambda *_a: 12)
    view.roots_list.addItem("/music")
    view._update_first_steps()
    assert not view._folders_summary_row.isHidden() and view._folders_body.isHidden()
    assert "12 track(s) in 1 folder(s)" in view.folders_summary.text()
    assert view.status_label.text() == ""
    view.folders_toggle.setChecked(True)
    assert not view._folders_body.isHidden()


def test_an_empty_library_shows_add_folder_alone(monkeypatch):
    from djmidi.gui.music_library_view import MusicLibraryView

    view = MusicLibraryView()
    view._update_first_steps()
    tabs = view.side_tabs
    assert view._filters_widget.isHidden() and view.audio_preview.isHidden()  # nothing to filter or play yet
    assert not any(tabs.isTabVisible(t) for t in (view._track_tab, view._playlists_tab, view._set_tab))
    assert tabs.currentIndex() == view._history_tab  # the DJ software's history works without tracks
    monkeypatch.setattr(view.table_model, "rowCount", lambda *_a: 3)
    view._update_first_steps()
    assert not view._filters_widget.isHidden() and tabs.isTabVisible(view._track_tab)
    assert tabs.currentIndex() == view._track_tab


def test_an_empty_set_says_how_to_fill_it():
    from djmidi.gui.music_library_view import MusicLibraryView
    from djmidi.gui.set_preparation import SetPreparationPanel

    panel = MusicLibraryView().findChild(SetPreparationPanel)
    assert panel.list_empty_state.title_label.text() == "Your set is empty"


def test_a_journey_step_done_offers_the_next_one():
    from djmidi.gui.journey_step_dialog import JourneyStepDialog
    from djmidi.startup_check import TODO, Journey, StartupItem

    item = StartupItem("leds:DDJ-XP2", "DDJ-XP2", TODO, "leds", "leds", "DDJ-XP2")
    dialog = JourneyStepDialog(Journey("DDJ-XP2", 2, item))
    asked = []
    dialog.nextRequested.connect(asked.append)
    assert "●●○○ 2/4" in dialog.headline.text() and dialog.next_label.text() == "Next: find its lights."
    assert dialog.next_button.text() == "Probe its lights" and dialog.next_button.isDefault()
    dialog.next_button.click()
    assert asked == [item]
    ready = JourneyStepDialog(Journey("CMD LC-1", 4, None))
    assert "ready for your live" in ready.headline.text() and ready.next_button is None


def test_closing_a_check_that_moved_the_controller_forward_shows_the_next_step(monkeypatch):
    from djmidi.startup_check import TODO, Journey, StartupItem

    _mw, window = _window(monkeypatch)
    leds = StartupItem("leds:DDJ-XP2", "DDJ-XP2", TODO, "leds", "leds", "DDJ-XP2")
    check = StartupItem("check:DDJ-XP2", "DDJ-XP2", TODO, "never_checked", "check", "DDJ-XP2")
    progress = [Journey("DDJ-XP2", 1, check)]
    monkeypatch.setattr(window, "update_setup_summary", lambda *a: setattr(window, "_last_journeys", progress))
    window._last_journeys = list(progress)
    assert window.after_journey_step("DDJ-XP2", 1) is None  # nothing moved: nothing shown
    progress[:] = [Journey("DDJ-XP2", 2, leds)]
    dialog = window.after_journey_step("DDJ-XP2", 1)
    assert dialog is not None and window._journey_step_dialog is dialog
    opened = []
    monkeypatch.setattr(window, "_on_startup_action", opened.append)
    dialog.nextRequested.disconnect()
    dialog.nextRequested.connect(window._on_startup_action)
    dialog.next_button.click()
    assert opened == [leds]


def test_the_check_opened_from_a_journey_reports_back_once_when_closed(monkeypatch):
    from PySide6.QtWidgets import QDialog

    from djmidi.startup_check import Journey

    _mw, window = _window(monkeypatch)
    window._last_journeys = [Journey("DDJ-XP2", 1, None)]
    seen = []
    monkeypatch.setattr(window, "after_journey_step", lambda device, before: seen.append((device, before)))
    tool = QDialog(window)
    window._follow_journey_step("DDJ-XP2", tool)
    window._follow_journey_step("Unplugged", tool)  # not on the Dashboard: not followed
    tool.done(0)
    tool.done(0)  # the profile check is reused: a later close isn't this step's
    assert seen == [("DDJ-XP2", 1)]


def test_teach_and_scene_steps_report_back_when_saved(monkeypatch):
    from djmidi import startup_check as sc
    from djmidi.startup_check import TODO, Journey, StartupItem

    _mw, window = _window(monkeypatch)
    scene = StartupItem("scene:DDJ-XP2", "DDJ-XP2", TODO, "no_scene", sc.SCENE, "DDJ-XP2")
    window._last_journeys = [Journey("DDJ-XP2", 3, scene)]
    window._on_startup_action(scene)  # opens the Studio tab: nothing closes there
    assert window._pending_journey == ("DDJ-XP2", 3)
    shown = []
    progress = {"done": False}
    monkeypatch.setattr(
        window, "after_journey_step", lambda device, before: shown.append((device, before)) or (progress["done"] or None)
    )
    window._journey_tab_step_saved()  # saved, but the step isn't finished yet: keep waiting
    assert window._pending_journey == ("DDJ-XP2", 3)
    progress["done"] = True
    window._journey_tab_step_saved()
    assert shown == [("DDJ-XP2", 3), ("DDJ-XP2", 3)] and window._pending_journey is None
    window._journey_tab_step_saved()  # nothing pending: nothing asked
    assert len(shown) == 2


def test_a_controller_shows_one_step_at_a_time_on_the_dashboard(monkeypatch):
    from PySide6.QtWidgets import QPushButton

    _mw, window = _window(monkeypatch, ["DDJ-XP2"])
    window.update_setup_summary()
    intro = window.introduction_view
    [journey] = window._last_journeys
    assert journey.device == "DDJ-XP2" and journey.next_item is not None
    step_buttons = [
        button.text()
        for i in range(intro.setup_steps.count())
        if intro.setup_steps.itemAt(i).widget() is not None
        for button in intro.setup_steps.itemAt(i).widget().findChildren(QPushButton)
    ]
    # Its later steps (lights, scene) wait their turn: only the journey's own button is offered.
    assert "Probe its lights" not in step_buttons and "Create a scene" not in step_buttons


def test_the_mapping_views_follow_working_on_without_a_strip_of_their_own():
    """Audit: each mapping view had its own strip of every catalog model; a click there changed that
    view alone, out of step with Working on."""
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    for view in (window.layout_view, window.deck_layout_view, window.controller_layout_view):
        assert view._controller_scroll.isHidden()
    window.close()


def test_check_a_controller_draws_start_as_the_primary_button():
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    dialog = ProfileCheckDialog(["DDJ-XP2"])
    assert dialog.start_button.property("primary")
    dialog.close()


def test_the_samples_editor_is_greyed_until_a_sample_is_picked():
    """Audit: with no sample, the editor showed live fields (Kick, One-shot, a volume) as if one were open."""
    from djmidi.gui.main_window import MainWindow
    from djmidi.gui.samples_view import SamplesView

    window = MainWindow()
    view = window.findChild(SamplesView)
    assert not view.kind_box.isEnabled() and not view.volume_slider.isEnabled()
    window.close()


def test_the_studios_empty_scene_hint_is_at_the_top_of_its_list():
    """Audit: the side panel scrolls and the list is taller than what shows; centred, the hint
    sat under the visible edge."""
    from PySide6.QtWidgets import QApplication, QListWidget

    from djmidi.gui.empty_state import EmptyState

    view = QListWidget()
    view.resize(300, 600)
    view.show()
    top = EmptyState(view, "", "Empty", "Hint", top=True)
    centred = EmptyState(view, "", "Empty", "Hint")
    QApplication.processEvents()
    assert top.title_label.y() < 120 < centred.title_label.y()


def test_the_samples_empty_state_button_shows_in_a_normal_window():
    """Audit: the Samples page scrolls; centred in its tall table, the Add folder… button sat under
    the bottom edge of a 1280x800 window."""
    from PySide6.QtWidgets import QApplication

    from djmidi.gui.main_window import MainWindow
    from djmidi.gui.samples_view import SamplesView

    window = MainWindow()
    window.resize(1280, 800)
    window.show()
    window.left_tabs.setCurrentIndex(window._tab_indexes["samples"])
    QApplication.processEvents()
    view = window.findChild(SamplesView)
    button = view.empty.button
    bottom = button.mapTo(window, button.rect().bottomLeft()).y()
    assert button.isVisible() and bottom < window.height()
    window.close()


def test_simple_mode_keeps_the_search_the_live_monitor_and_one_door_to_the_tests(monkeypatch):
    _mw, window = _window(monkeypatch)
    window.preferences.expert_mode = False
    window.apply_expert_mode()
    menus = {a.text(): a for a in window.menuBar().actions() if a.menu()}
    assert menus["&Tools"].isVisible()
    shown = [a for a in menus["&Tools"].menu().actions() if a.isVisible() and not a.isSeparator()]
    assert shown == [
        window._command_palette_action, window._tool_docks["monitor"].toggleViewAction(), window._new_emulator_action
    ]
    assert not window._all_tests_menu.menuAction().isVisible()  # the Test Center shows them all
    window.preferences.expert_mode = True
    window.apply_expert_mode()
    assert window._all_tests_menu.menuAction().isVisible() and window._layer_map_action.isVisible()


def test_the_headlines_count_in_plain_words():
    # "1 thing", "3 things": never "thing(s)" in the headlines a DJ reads first.
    for path in ("src/djmidi/gui/main_window.py", "src/djmidi/gui/startup_check_dialog.py",
                 "src/djmidi/gui/controller_hub_view.py"):
        assert "thing(s)" not in Path(path).read_text(encoding="utf-8"), path


def test_the_top_bar_shrinks_to_its_buttons_in_simple_mode(monkeypatch):
    _mw, window = _window(monkeypatch)
    window.resize(1280, 800)
    window.show()
    window.preferences.expert_mode = True
    window.apply_expert_mode()
    expert_width = window.menuBar().cornerWidget().width()
    window.preferences.expert_mode = False
    window.apply_expert_mode()
    corner = window.menuBar().cornerWidget()
    assert corner.width() < expert_width
    assert corner.width() <= corner.sizeHint().width()  # no empty band between the buttons


def test_short_windows_scroll_instead_of_squeezing_the_designer_and_the_tracks():
    """Small-window audit: the Designer and Music pages asked for more than 600 px of height, so a short window
    squeezed the board under its hints and the tracks to a sliver; both pages now scroll."""
    from PySide6.QtWidgets import QApplication

    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window.show()
    for key in ("designer", "library"):
        window.left_tabs.setCurrentIndex(window._tab_indexes[key])
        QApplication.processEvents()
        assert window.minimumSizeHint().height() <= 600, key
    assert window.surface_designer.canvas_scroll.minimumHeight() >= 200
    assert window.music_library_view.table.minimumHeight() >= 180
    window.close()


def test_the_live_dashboard_opens_midi_clock_when_no_route_drives_a_machine():
    """Tool-window audit: "No Clock route yet: add one in MIDI Clock" came with no way to get there."""
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    dashboard = window.open_live_dashboard()
    dashboard.refresh()
    assert dashboard.open_clock_button.property("primary") is True
    dashboard.open_clock_button.click()
    assert window._tool_docks["clock"].isVisibleTo(window)
    dashboard.close()
    window.close()


def test_the_live_monitor_fits_a_narrow_dock_and_starts_as_the_next_step():
    """Tool-window audit: in a 480 px dock the Monitoring column was cut and the empty log overlapped."""
    from djmidi.gui.live_monitor import LiveMonitorView

    view = LiveMonitorView()
    view.resize(480, 420)
    view.show()
    assert view.minimumSizeHint().width() <= 480
    assert view._start_button.property("primary") is True
    view._set_start_label(True)
    assert view._start_button.property("primary") is False
    view.close()
