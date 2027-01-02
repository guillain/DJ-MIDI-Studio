"""Live tools drawn as machines (gui/machine.py): the looks, the faceplate, the screen, the keys."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from djmidi.gui import machine
from djmidi.plugins.preferences import PluginPreferences


@pytest.fixture(autouse=True)
def _machines_look():
    machine.set_look(machine.MACHINES)
    yield
    machine.set_look(machine.MACHINES)


def test_the_look_switches_every_machine_and_an_unknown_one_means_machines():
    frame = machine.MachineFrame("Sampler", classic="section")
    screen = machine.LcdScreen()
    line = screen.add_line(20)
    key = machine.hardware_key(QPushButton("Play"))
    only = machine.machine_only(QLabel("screen"))
    assert machine.current_look().faceplate and "border-bottom: 3px" in key.styleSheet()
    assert not frame._label.isVisibleTo(frame) and not only.isHidden()
    assert "lcd" not in line.styleSheet() and line.graphicsEffect() is not None  # it glows
    machine.set_look(machine.CLASSIC)
    assert key.styleSheet() == "" and only.isHidden() and line.graphicsEffect() is None
    assert frame._label.isVisibleTo(frame) and frame._label.text() == "SAMPLER"  # as action_section showed it
    machine.set_look("a skin from a newer version")
    assert machine.current_look().id == machine.MACHINES


def test_a_classic_screen_gives_adopted_labels_their_own_font_back():
    label = QLabel("120.0 BPM")
    own = label.font()
    own.setPointSize(31)
    label.setFont(own)
    screen = machine.LcdScreen(bare=True)
    screen.adopt(label, 26)
    assert label.font().pointSize() != 31  # the screen's fixed font
    machine.set_look(machine.CLASSIC)
    assert label.font().pointSize() == 31 and "transparent" in screen.styleSheet()


def test_the_power_light_and_the_title_of_a_machine():
    frame = machine.MachineFrame("Master")
    frame.set_power(True)
    assert frame.power() and frame.title() == "Master"
    frame.setTitle("Looper")
    assert frame._label.text() == "LOOPER"
    frame.resize(300, 120)
    frame.grab()  # paints in both looks without a fault
    machine.set_look(machine.CLASSIC)
    frame.grab()


def test_every_look_has_the_tokens_of_the_machines_for_both_themes():
    needed = set(machine.LOOKS[machine.MACHINES].colours["dark"])
    assert needed == set(machine.LOOKS[machine.MACHINES].colours["light"])
    assert needed <= set(machine.look_colours())


def test_the_look_is_kept_in_the_preferences(tmp_path):
    path = tmp_path / "prefs.json"
    preferences = PluginPreferences()
    assert preferences.live_look == machine.MACHINES
    preferences.live_look = machine.CLASSIC
    preferences.save(path)
    assert PluginPreferences.load(path).live_look == machine.CLASSIC


def test_the_sampler_machine_s_screen_says_what_it_does(monkeypatch):
    from djmidi.atelier import surface as model
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface = model.Surface("Lc1")
    surface.panels[0].columns, surface.panels[0].rows = 4, 1
    for column in range(4):
        surface.add("pad", column, 0)
    surface.panels[0].sampler = model.StepGrid()
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    panel = designer.surface.panels[0]
    designer.canvas.select_panel(panel)
    monkeypatch.setattr(window.sampler_output, "wake", lambda: None)
    designer._show_sampler_screen(panel)
    assert "STOPPED" in designer.sampler_screen_state.text() and "BPM" in designer.sampler_screen_tempo.text()
    assert not designer.sampler_machine.power()
    designer.sampler_play.click()
    designer._show_sampler_screen(panel)
    assert "PLAYING" in designer.sampler_screen_state.text() and "PATTERN 1" in designer.sampler_screen_state.text()
    assert designer.sampler_machine.power()
    window.step_sampler.stop_all()
    designer._show_looper()
    assert designer.loop_screen_state.text() == "EMPTY"
    window.close()


def test_the_metronome_transport_is_a_machine_with_a_screen():
    from djmidi.gui.metronome_view import MetronomeView

    view = MetronomeView()
    assert view.screen_rate.text() == "STOPPED · 2.0 HZ" and not view.transport_machine.power()
    view._loop_timer.start(1000)
    view._show_screen()
    assert view.screen_rate.text() == "LOOP 2.0 HZ" and view.transport_machine.power()
    view._stop_loop()
    assert not view.transport_machine.power() and not view.tick_led.is_on()


def test_stage_mode_shows_the_track_and_the_newest_midi_on_screens():
    from djmidi.gui.stage_window import StageWindow
    from djmidi.library.set_prep import SetTrack

    window = StageWindow(lambda: None, set_provider=lambda: ([SetTrack("/a.mp3", "Intro", "DJ A", 124.0, "8A", 5)], ()))
    assert window.set_screen.isVisibleTo(window.set_machine) and window.set_machine.power()
    assert window._set_current.parent() is not window.set_panel  # on the screen
    empty = StageWindow(lambda: None, set_provider=lambda: ((), ()))
    assert not empty.set_screen.isVisibleTo(empty.set_machine) and not empty.set_machine.power()
    window.close()
    empty.close()


def test_a_dressed_mixer_strip_loses_its_own_frame_only_in_the_machines_look():
    from PySide6.QtWidgets import QFrame

    strip = QFrame()
    strip.setObjectName("mixStrip")
    machine.dress(strip)
    assert "transparent" in strip.styleSheet()
    machine.set_look(machine.CLASSIC)
    assert strip.styleSheet() == ""


def test_classic_only_parts_hide_on_a_faceplate():
    title = machine.classic_only(QLabel("Live MIDI"))
    assert title.isHidden()
    machine.set_look(machine.CLASSIC)
    assert not title.isHidden()


def test_a_custom_look_is_saved_loaded_and_drawn_with_its_own_colours(tmp_path):
    from djmidi import looks

    start = looks.STARTS[4][1]
    saved = looks.save(tmp_path, start.with_colour("name", "My red"))
    again = looks.save(tmp_path, start.with_colour("name", "My red"))
    assert (saved.file, again.file) == ("my-red", "my-red-2")
    (tmp_path / "broken.json").write_text("{not json")
    (tmp_path / "wrong.json").write_text('{"format": "djmidi-look/1", "name": "x", "colours": {"faceplate": "red"}}')
    found = looks.load_all(tmp_path)
    assert [look.file for look in found] == ["my-red", "my-red-2"] and found[0] == saved
    machine.set_custom_looks(found)
    machine.set_look(saved.id)
    assert machine.current_look().faceplate and machine.look_colours()["lcd_text"] == start.screen_text
    assert machine.current_look().shown_label() == "My red"
    looks.delete(tmp_path, saved)
    machine.set_custom_looks(looks.load_all(tmp_path))
    assert machine.current_look().id == machine.MACHINES  # gone: back to Machines
    machine.set_custom_looks([])


def test_tokens_keep_a_light_faceplate_light_and_a_dark_one_dark():
    from djmidi import looks

    silver = looks.tokens(looks.STARTS[1][1])
    graphite = looks.tokens(looks.STARTS[0][1])
    assert looks.lightness(silver["face_top"]) > 0.6 > looks.lightness(graphite["face_top"])
    assert looks.lightness(silver["face_edge"]) < looks.lightness(silver["face_bottom"])


def test_the_look_editor_saves_a_look_that_preferences_offers(tmp_path, monkeypatch):
    from djmidi.gui.look_editor import LookEditor
    from djmidi.gui.preferences_dialog import PreferencesDialog

    editor = LookEditor()
    assert not editor.save_button.isEnabled() and not editor.delete_button.isEnabled()
    editor.name.setText("Club night")
    editor.set_colour("screen_text", "#FF00AA")
    editor.save()
    look = machine.LOOKS["custom:club-night"]
    assert look.custom.screen_text == "#ff00aa" and editor.delete_button.isEnabled()
    dialog = PreferencesDialog(PluginPreferences())
    labels = [dialog._live_look.itemText(i) for i in range(dialog._live_look.count())]
    assert "Club night" in labels
    editor.delete()
    assert "custom:club-night" not in machine.LOOKS and editor.looks.count() == 1
    machine.set_custom_looks([])


def test_a_virtual_controller_wears_a_skin_kept_with_its_surface():
    from djmidi.atelier import surface as model
    from djmidi.gui.surface_designer import SurfaceCanvas

    canvas = SurfaceCanvas()
    board: list[str] = []
    canvas.boardColourChanged.connect(board.append)
    assert canvas.palette_colours() == machine.USUAL_BOARD
    canvas.set_skin(machine.MACHINES)
    assert "plate" in canvas.palette_colours() and board[-1] != machine.USUAL_BOARD["board"]
    again = model.Surface.from_json(canvas.surface.to_json())
    assert again.skin == machine.MACHINES
    assert "skin" not in model.Surface("plain").to_json()
    assert "plate" in machine.skin_palette("custom:gone")  # a deleted look: Machines
    assert "plate" not in machine.skin_palette(machine.CLASSIC)
    canvas.grab()  # paints with the skin


def test_the_clock_panel_has_a_machine_screen_only_in_the_machines_look():
    from djmidi.gui.midi_routing_view import MidiRoutingView

    view = MidiRoutingView()
    view.show_clock_screen(now=0.0)
    assert view.clock_screen_state.text() == "NO CLOCK ROUTE YET" and view.clock_screen_tempo.text() == "— BPM"
    assert not view.clock_machine.power() and not any(led.is_on() for led in view.clock_leds)
    assert not view.clock_screen.isHidden()
    machine.set_look(machine.CLASSIC)
    assert view.clock_screen.isHidden() and not view.clock_machine.plated()


def test_the_live_monitor_shows_the_newest_message_on_its_screen():
    from djmidi.gui.live_monitor import LiveMonitorView
    from djmidi.midi_io import MidiEvent

    view = LiveMonitorView()
    assert view.monitor_screen_event.text() == "WAITING FOR MIDI" and not view.monitor_machine.power()
    view._append_event(MidiEvent(port="DDJ-XP2", channel=1, event_type="Note On", data1="11", data2="127", direction="in", timestamp=0.0))
    assert view.monitor_screen_event.text() == "← NOTE ON · CH 1 · 11 · 127"
    assert view.monitor_screen_detail.text().startswith("Total 1 · DDJ-XP2")
    view._set_start_label(True)
    assert view.monitor_machine.power()


def test_a_look_is_exported_and_imported_by_another_dj(tmp_path):
    from djmidi.gui.look_editor import LookEditor

    editor = LookEditor()
    assert not editor.export_button.isEnabled()
    editor.name.setText("Club night")
    editor.save()
    path = editor.export_look(tmp_path / "club.json")
    assert path is not None and "Club night" in path.read_text()
    editor.delete()
    added = editor.import_look(path)
    assert added is not None and added.name == "Club night" and editor.looks.currentData() == added
    (tmp_path / "junk.json").write_text("[]")
    assert editor.import_look(tmp_path / "junk.json") is None and editor.status.text() == "This file is not a look."
    machine.set_custom_looks([])


def test_the_routes_show_as_cables_on_a_patchbay_and_a_click_picks_one():
    from PySide6.QtCore import QPointF

    from djmidi.gui.midi_routing_view import MidiRoutingView
    from djmidi.midi_router import MidiRoute

    view = MidiRoutingView()
    assert view.patchbay.cables == [] and not view.patchbay_machine.isHidden()
    view._router.add_route(MidiRoute("CMD LC-1", "IAC Driver Bus 1"))
    view._router.add_route(MidiRoute("XDJ-XZ", "MIDI4x4 Out 2", enabled=False))
    view._refresh_routes_table()
    assert [(c.source, c.destination, c.enabled) for c in view.patchbay.cables] == [
        ("CMD LC-1", "IAC Driver Bus 1", True), ("XDJ-XZ", "MIDI4x4 Out 2", False)
    ]
    view.patchbay.resize(400, view.patchbay.sizeHint().height())
    _sources, destinations = view.patchbay._jacks()
    end = destinations["MIDI4x4 Out 2"]
    assert view.patchbay.cable_at(QPointF(end.x() - 1, end.y())) == 1
    view.patchbay.cableClicked.emit(1)
    assert view._routes_table.currentRow() == 1 and view.patchbay.selected == 1
    assert view.patchbay.cable_at(QPointF(200, 2)) == -1
    assert not view.patchbay_machine.power()  # routing not started
    view.patchbay.grab()
    machine.set_look(machine.CLASSIC)
    assert view.patchbay_machine.isHidden()


def test_a_right_click_on_a_machine_offers_every_look_and_keeps_the_pick():
    frame = machine.MachineFrame("Sampler")
    menu = machine.look_menu(frame)
    labels = [action.text() for action in menu.actions() if not action.isSeparator()]
    assert labels[:2] == ["Machines: like hardware", "Classic: the app's usual frames"] and labels[-1] == "My looks…"
    assert menu.actions()[0].isChecked()
    picked: list[str] = []
    machine.signals.lookPicked.connect(picked.append)
    try:
        menu.actions()[1].trigger()
    finally:
        machine.signals.lookPicked.disconnect(picked.append)
    assert machine.current_look().id == machine.CLASSIC and picked == [machine.CLASSIC]


def test_a_look_picked_on_a_machine_is_saved_in_preferences(tmp_path):
    from djmidi.gui.main_window import MainWindow
    from djmidi.plugins.preferences import PluginPreferences

    window = MainWindow()
    machine.pick_look(machine.CLASSIC)
    assert window.preferences.live_look == machine.CLASSIC
    assert PluginPreferences.load(window.preferences_path).live_look == machine.CLASSIC
    window.close()


def test_each_component_is_shown_as_hardware_on_its_own_and_its_menu_switches_it():
    from PySide6.QtWidgets import QLabel

    inner = QLabel("x")
    studio = machine.enclose(inner, "Studio", machine.STUDIO)
    clock = machine.MachineFrame("Clock", classic="plain", component=machine.CLOCK)
    module = machine.MachineFrame("Module")
    machine.enclose(module, "Designer", machine.DESIGNER)
    assert clock.plated() and not studio.plated()  # the live tools by default, the others as usual
    assert not machine.plated_at(inner) and not module.plated()  # a machine inside follows its component
    picked = []
    machine.signals.componentPicked.connect(lambda key, on: picked.append((key, on)))
    menu = machine.look_menu(studio, machine.STUDIO, "Studio")
    switch = menu.actions()[0]
    assert switch.isCheckable() and not switch.isChecked() and "Studio" in switch.text()
    switch.trigger()
    assert studio.plated() and machine.plated_at(inner) and picked == [(machine.STUDIO, True)]
    assert clock.plated() and not module.plated()  # the others keep theirs
    machine.set_hardware_choices({machine.CLOCK: False, machine.DESIGNER: True})
    assert not clock.plated() and module.plated() and not studio.plated()
    emulator = machine.enclose(QLabel(), "XP2", lambda: machine.EMULATOR + "DDJ-XP2")
    assert not emulator.plated()
    machine.set_as_hardware(machine.EMULATOR + "DDJ-XP2", True)
    assert emulator.plated()
    machine.set_look(machine.CLASSIC)
    try:
        assert not emulator.plated() and not module.plated()  # the classic look: none
    finally:
        machine.set_look(machine.MACHINES)


def test_the_hardware_choices_are_kept_in_preferences(tmp_path):
    from djmidi.plugins.preferences import PluginPreferences

    preferences = PluginPreferences()
    preferences.hardware_views = {"studio": True, "emulator:DDJ-XP2": False}
    path = tmp_path / "preferences.json"
    preferences.save(path)
    assert PluginPreferences.load(path).hardware_views == {"studio": True, "emulator:DDJ-XP2": False}


def test_the_library_offers_looks_inspired_by_dj_gear_everywhere_looks_are_picked():
    from djmidi import looks

    library = machine.library_looks()
    assert len(library) == len(looks.LIBRARY) >= 10
    assert all(look.faceplate and look.id.startswith(looks.LIBRARY_PREFIX) for look in library)
    assert not any(look.custom in machine.custom_looks() for look in library)  # never one of the DJ's own
    machine.set_custom_looks([])  # the DJ's looks reloaded: the library stays
    assert machine.library_looks() == library
    groups = machine.grouped_looks(faceplate_only=True)
    assert groups[1] == library and machine.CLASSIC not in [look.id for look in groups[0]]
    menu = machine.look_menu(None)
    submenu = next(a.menu() for a in menu.actions() if a.menu() is not None)
    assert [a.text() for a in submenu.actions()] == [look.shown_label() for look in library]
    submenu.actions()[0].trigger()
    try:
        assert machine.current_look().id == library[0].id
        assert machine.look_colours()["face_top"] != machine.look_colours(machine.MACHINES)["face_top"]
    finally:
        machine.set_look(machine.MACHINES)


def test_the_library_as_pictures_dresses_a_controller_in_one_click():
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    gallery = designer.open_skin_library()
    library = machine.library_looks()
    assert list(gallery.cards)[:1 + len(library)] == ["", *[look.id for look in library]]  # the usual board first
    assert gallery.cards[""].isChecked()  # what the controller wears now
    gallery.cards[library[2].id].click()
    assert designer.canvas.surface.skin == library[2].id
    assert designer.skin_combo.currentData() == library[2].id


def test_the_library_picks_the_live_tools_look_in_preferences():
    from djmidi.gui.preferences_dialog import PreferencesDialog
    from djmidi.plugins.preferences import PluginPreferences

    dialog = PreferencesDialog(PluginPreferences())
    gallery = dialog.open_look_library()
    look = machine.library_looks()[0]
    assert "" not in gallery.cards  # no usual board for the live tools: Classic stays in the list
    gallery.cards[look.id].click()
    assert dialog._live_look.currentData() == look.id


def test_a_whole_page_on_its_plate_shows_the_metal_and_gets_its_own_look_back_when_switched_off():
    from PySide6.QtWidgets import QGroupBox, QScrollArea, QVBoxLayout, QWidget

    page = QWidget()
    inner = QWidget()
    QVBoxLayout(inner).addWidget(QGroupBox("Files"))
    scroll = QScrollArea()
    scroll.setWidget(inner)
    QVBoxLayout(page).addWidget(scroll)
    frame = machine.enclose(page, "Tracks", machine.TRACKS)
    frame.show()
    machine.set_as_hardware(machine.TRACKS, True)
    sheet = frame.body.styleSheet()
    assert "QWidget#machineBody QWidget { background: transparent; }" in sheet  # every container: the metal
    assert "QWidget#machineBody QScrollArea { border: none; }" in sheet
    machine.set_as_hardware(machine.TRACKS, False)
    assert frame.body.styleSheet() == ""  # back as the rest of the app
    assert all(w.objectName() != "machineRow" and not w.styleSheet() for w in (page, inner, scroll))  # nothing left


def test_a_look_is_proposed_for_the_library_through_a_pre_filled_issue():
    from urllib.parse import parse_qs, urlparse

    from djmidi.gui.look_editor import LookEditor

    editor = LookEditor()
    assert not editor.propose_button.isEnabled()
    editor.name.setText("Club night")
    editor.set_colour("screen_text", "#ff00aa")
    editor.save()
    opened = []
    url = editor.propose_look(opened.append)
    assert opened == [url] and url.startswith("https://github.com/guillain/DJ-MIDI-Studio/issues/new?")
    query = parse_qs(urlparse(url).query)
    assert query["title"] == ["Look for the library: Club night"] and query["labels"] == ["look"]
    body = query["body"][0]
    assert "`#ff00aa`" in body and '"format": "djmidi-look/1"' in body and "no brand or model names" in body
    assert "Club night" in editor.status.text()


def test_the_library_in_preferences_can_dress_every_drawn_controller_too():
    from djmidi.atelier import surface as model
    from djmidi.gui import main_window as main_window_module
    from djmidi.gui.preferences_dialog import PreferencesDialog
    from djmidi.plugins.preferences import PluginPreferences

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    for name in ("Lc1", "Pads"):
        model.save(model.Surface(name), designer.directory())
    designer.reload(select="Lc1")
    look = machine.library_looks()[1]
    dialog = PreferencesDialog(PluginPreferences())
    gallery = dialog.open_look_library()
    assert gallery.dress_controllers.isVisibleTo(gallery) and not gallery.dress_controllers.isChecked()
    gallery.dress_controllers.setChecked(True)
    gallery.cards[look.id].click()
    assert dialog.dress_controllers_with == look.id
    assert designer.dress_all(dialog.dress_controllers_with) == 2
    assert {s.skin for s in model.load_all(designer.directory())} == {look.id}
    assert designer.surface.name == "Lc1" and designer.canvas.surface.skin == look.id
    assert designer.dress_all(look.id) == 0  # already dressed: nothing saved again


def test_tools_looks_dresses_the_live_tools_at_once_and_is_kept():
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    assert window._looks_action.text() and not window._looks_action.isVisible()  # simple mode: expert only
    look = machine.library_looks()[2]
    gallery = window.open_looks()
    assert gallery.dress_controllers.isVisibleTo(gallery)
    gallery.cards[look.id].click()
    assert machine.current_look().id == look.id and window.preferences.live_look == look.id


def test_a_control_with_no_function_stays_readable_on_every_library_look():
    from djmidi.gui.accessibility import contrast_ratio

    for look in machine.library_looks():
        palette = machine.skin_palette(look.id)
        faded, plain = palette["muted_ink"], palette["ink"]
        for key in (palette["control"], palette["control_bottom"]):
            # faded only as far as it stays readable (a look whose own ink is darker than that keeps it)
            assert contrast_ratio(faded, key) >= min(4.5, contrast_ratio(plain, key)), look.id


def test_the_designer_board_and_its_settings_share_a_line_the_dj_drags():
    from djmidi.gui import main_window as main_window_module
    from djmidi.gui.surface_designer import SIDE_MINIMUM

    window = main_window_module.MainWindow()
    window.resize(1300, 850)
    window.show()
    designer = window.surface_designer
    window.left_tabs.setCurrentIndex(window._tab_indexes["designer"])
    QApplication.processEvents()
    split = designer.split
    assert not split.childrenCollapsible() and split.handle(1).toolTip()
    total = sum(split.sizes())
    split.setSizes([total * 4 // 10, total * 6 // 10])  # the settings wider than the board
    QApplication.processEvents()
    assert designer.settings_width() > total // 2
    split.setSizes([total - 100, 100])  # never narrower than readable
    QApplication.processEvents()
    assert designer.settings_width() >= SIDE_MINIMUM
