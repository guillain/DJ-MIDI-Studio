"""The controller twin (#802): each port's controls, lights and layer, live or replayed from a recorded set."""

from types import SimpleNamespace

from djmidi import controller_twin as ct


def _row(t, port, direction, kind, ch, d1, d2):
    return {"t": t, "port": port, "dir": direction, "type": kind, "ch": ch, "d1": d1, "d2": d2}


# Shaped like a recorded set (session_recorder rows): the DDJ-XP2's deck switch is its own capture of 2026-12-27
# (Note 60 velocity 127 on the new deck's channel, 0 on the old one).
SET = [
    _row(1.0, "DDJ-XP2", "in", "Note On", 1, 60, 0),
    _row(1.0, "DDJ-XP2", "in", "Note On", 3, 60, 127),
    _row(2.0, "XDJ-XZ (1)", "in", "Control Change", 5, 2, 85),
    _row(3.0, "CMD LC-1", "app", "Note On", 8, 20, 1),
    _row(4.0, "DDJ-XP2", "out", "Note On", 8, 64, 127),
    _row(5.0, "DDJ-XP2", "in", "Note On", 8, 64, 127),
    _row(6.0, "DDJ-XP2", "in", "Note On", 8, 64, 0),
    {"t": 6.5, "port": "MIDI4x4 Midi In 1", "dir": "in", "type": "clock", "b": [248]},
]


def test_a_recorded_set_replays_into_each_controllers_state():
    twins = ct.replay(SET)
    xp2 = twins.by_port["DDJ-XP2"]
    assert xp2.controller == "DDJ-XP2" and xp2.decks == {"left": 3}
    pad = ct.ControlKey(ct.NOTE, 8, 64)
    assert not xp2.state(pad).pressed and xp2.state(pad).light == 127 and xp2.state(pad).light_by == ct.SOFTWARE
    xz = twins.by_port["XDJ-XZ (1)"]
    eq = ct.ControlKey(ct.CC, 5, 2)
    assert xz.state(eq).value == 85 and xz.name(eq).startswith("MIXER · EQ")
    assert twins.by_port["CMD LC-1"].lit() == {ct.ControlKey(ct.NOTE, 8, 20): 1}
    assert "MIDI4x4 Midi In 1" not in twins.by_port  # a clock is no control

    halfway = ct.replay(SET, until=5.5)
    assert halfway.by_port["DDJ-XP2"].pressed() == [pad]


def test_live_events_and_what_the_app_sends_feed_the_twins():
    twins = ct.Twins()
    event = SimpleNamespace(port="DDJ-XP2", direction="in", event_type="Note On", channel="7", data1="64", data2="127")
    key = twins.feed_event(event, 1.0)
    assert twins.by_port["DDJ-XP2"].state(key).pressed and twins.by_port["DDJ-XP2"].shift  # its SHIFT (ch 7 note 64)
    twins.feed_bytes("DDJ-XP2", "app", [0x96, 0x40, 0x05], 2.0)  # the app lights the same pad (channel 7)
    assert twins.by_port["DDJ-XP2"].state(key).light == 5 and twins.by_port["DDJ-XP2"].state(key).light_by == ct.APP
    app_event = SimpleNamespace(port="DDJ-XP2", direction="app", event_type="Note On", channel="7", data1="64", data2="9")
    assert twins.feed_event(app_event, 3.0) is None  # already counted by feed_bytes
    assert twins.feed_bytes("X", "in", [0xF8], 4.0) is None


def test_the_main_window_keeps_the_twins(monkeypatch):
    from djmidi import midi_io
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    midi_io.notify_sent("CMD LC-1", [0x97, 20, 1])
    assert window.twins.by_port["CMD LC-1"].lit() == {ct.ControlKey(ct.NOTE, 8, 20): 1}


def test_the_studio_follows_the_real_controllers_shift_and_decks():
    """#805: SHIFT held on the DDJ-XP2 shows the photo's SHIFT layer; its deck switch is said live."""
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window.left_tabs.setCurrentIndex(window._tab_indexes["atelier"])
    window.atelier_view.controller_combo.setCurrentText("DDJ-XP2")
    window.show()
    studio = window.atelier_view
    assert studio.photo is not None and studio.controller == "DDJ-XP2"
    twins = window.twins
    twins.feed("DDJ-XP2", "in", "Note On", 3, 60, 127, 1.0)  # the XP2's own deck switch (capture of 2026-12-27)
    twins.feed("DDJ-XP2", "in", "Note On", 7, 64, 127, 1.1)  # its SHIFT, held
    assert studio.follow_twin(twins.by_port["DDJ-XP2"])
    assert studio.live_label.text() == "● Live · left: deck 3 · SHIFT held" and studio._picker.shift_held
    twins.feed("DDJ-XP2", "in", "Note On", 7, 64, 0, 1.2)
    studio.follow_twin(twins.by_port["DDJ-XP2"])
    assert not studio._picker.shift_held and studio.live_label.text() == "● Live · left: deck 3"
    assert not studio.follow_twin(twins.twin("XDJ-XZ (1)"))  # another controller than the one on screen


def test_the_studio_warns_when_another_controller_plays_another_deck_on_the_same_side():
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window.left_tabs.setCurrentIndex(window._tab_indexes["atelier"])
    window.atelier_view.controller_combo.setCurrentText("DDJ-XP2")
    window.show()
    twins = window.twins
    twins.feed("DDJ-XP2", "in", "Note On", 3, 60, 127, 1.0)  # XP2 left on deck 3
    twins.feed("XDJ-XZ (1)", "in", "Control Change", 1, 102, 127, 1.1)  # XZ left on deck 1
    window.atelier_view.follow_twin(twins.by_port["DDJ-XP2"], list(twins.by_port.values()))
    assert window.atelier_view.live_label.text() == "● Live · left: deck 3 · ⚠ XDJ-XZ on deck 1"
def test_a_pad_played_in_its_shift_layer_is_not_the_shift_button():
    twins = ct.Twins()
    twins.feed("DDJ-XP2", "in", "Note On", 8, 64 + 128 - 128, 127, 1.0)  # a pad
    pad_names = [twins.by_port["DDJ-XP2"].name(key) for key in twins.by_port["DDJ-XP2"].controls]
    assert not twins.by_port["DDJ-XP2"].shift, pad_names
    assert ct._control_part("PAD · Deck 1 Pad 1 (PAD MODE 1) +SHIFT · ch 8") != "SHIFT"
    assert ct._control_part("OTHER · SHIFT · ch 7") == "SHIFT"


def test_the_studio_goes_full_screen_with_its_live_line_and_comes_back():
    """#805: on stage, the photo and the Live line alone on the screen; Esc brings them back."""
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window.left_tabs.setCurrentIndex(window._tab_indexes["atelier"])
    window.atelier_view.controller_combo.setCurrentText("DDJ-XP2")
    window.show()
    studio = window.atelier_view
    studio.full_screen_button.click()
    assert studio.full_screen and studio._photo_scroll.window() is studio._full_screen_window
    assert studio.live_label.window() is studio._full_screen_window
    window.twins.feed("DDJ-XP2", "in", "Note On", 3, 60, 127, 1.0)
    assert studio.follow_twin(window.twins.by_port["DDJ-XP2"])  # still follows the controller in full screen
    studio.set_full_screen(False)
    assert not studio.full_screen and studio._photo_scroll.window() is window
    assert studio.full_screen_button.text() == "Full screen" and not studio.full_screen_button.isChecked()
