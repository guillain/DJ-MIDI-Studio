"""2026-12-28: the top bar shows the Live Dashboard's tempo, right of Sync; a click opens the MIDI Clock."""

from djmidi.gui.main_window import MainWindow
from djmidi.live_overview import Master


def test_the_top_bar_shows_the_tempo_and_opens_its_settings(monkeypatch):
    window = MainWindow()
    window.show()
    button = window._tempo_button
    layout = window._menu_corner.layout()
    assert layout.indexOf(button) == layout.indexOf(window._sync_button) + 1  # right of Sync
    monkeypatch.setattr(window.midi_routing_view, "master", lambda now=None: None)
    window.refresh_on_air()
    assert button.text() == "♩ —"
    monkeypatch.setattr(window.midi_routing_view, "master", lambda now=None: Master("Ableton Link", 124.04, 1.0, 2))
    window.refresh_on_air()
    assert button.text() == "♩ 124.0 BPM"
    clock = window._tool_docks["clock"]
    clock.hide()
    button.click()
    assert clock.isVisible()
