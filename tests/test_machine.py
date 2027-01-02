"""Live tools drawn as machines (gui/machine.py): the looks, the faceplate, the screen, the keys."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QLabel, QPushButton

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
