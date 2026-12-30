"""The DDJ-XP2's deck light blinks while it isn't on the XDJ-XZ's deck (captured 2026-12-30, issue #356)."""

from djmidi.deck_layers import LEFT, RIGHT, DeckLayers, deck_light_messages


def _switch(layers, port, channel):
    number = "102" if port.startswith("XDJ") else "60"
    kind = "Control Change" if port.startswith("XDJ") else "Note On"
    return layers.feed(port, "in", kind, str(channel), number, "127")


def test_the_xp2_light_cue_names_the_deck_to_go_to():
    layers = DeckLayers()
    _switch(layers, "DDJ-XP2", 1)
    _switch(layers, "XDJ-XZ (1)", 3)
    assert layers.light_cues() == {("DDJ-XP2", LEFT): (1, 3)}
    _switch(layers, "DDJ-XP2", 3)  # the XP2 follows: no cue left
    assert layers.light_cues() == {}
    _switch(layers, "XDJ-XZ (1)", 1)  # the XZ goes back: the XP2 on 3 has to leave it
    assert layers.light_cues() == {("DDJ-XP2", LEFT): (3, 1)}


def test_an_xp2_that_never_switched_counts_as_deck_1_or_2():
    layers = DeckLayers()
    layers.feed("DDJ-XP2", "in", "Note On", "8", "0", "127")  # a pad: the XP2 is there
    _switch(layers, "XDJ-XZ (1)", 4)
    assert layers.light_cues() == {("DDJ-XP2", RIGHT): (2, 4)}


def test_the_xz_never_gets_a_cue_and_the_messages_are_the_captured_ones():
    layers = DeckLayers()
    _switch(layers, "XDJ-XZ (1)", 1)
    _switch(layers, "DDJ-XP2", 3)  # the XP2 switched last: the XZ lags, it has no deck light
    assert layers.light_cues() == {}
    assert deck_light_messages("DDJ-XP2", LEFT, True) == [("Note On", 3, 114, 127)]
    assert deck_light_messages("DDJ-XP2", RIGHT, False) == [("Note On", 4, 114, 0)]
    assert deck_light_messages("XDJ-XZ", LEFT, True) == []


def test_the_main_window_blinks_the_xp2_light_then_shows_its_real_deck(monkeypatch):
    from djmidi import midi_io
    from djmidi.gui import main_window as module
    from djmidi.gui.main_window import MainWindow

    sent: list[tuple[str, list[int]]] = []

    class FakeOutput:
        name = "DDJ-XP2"

        def send(self, message):
            sent.append((self.name, list(message.bytes())))

        def close(self):
            sent.append((self.name, ["closed"]))

    opened = []
    monkeypatch.setattr(module, "list_output_ports", lambda: ["XDJ-XZ (1)", "DDJ-XP2"])
    monkeypatch.setattr(midi_io, "open_output", lambda port: opened.append(port) or FakeOutput())
    window = MainWindow()
    window.preferences.deck_light_cue = True
    layers = window.live_monitor_view.deck_layers
    _switch(layers, "DDJ-XP2", 1)
    _switch(layers, "XDJ-XZ (1)", 3)
    window._update_deck_light_cue()
    window._blink_deck_light()
    assert sent[:2] == [("DDJ-XP2", [0x92, 114, 127]), ("DDJ-XP2", [0x92, 114, 0])]  # ch 3 note 114 on, off
    assert opened == ["DDJ-XP2"]  # one output kept open, not one per message
    sent.clear()
    _switch(layers, "DDJ-XP2", 3)  # the XP2 follows: its light shows deck 3, lit
    window._update_deck_light_cue()
    assert sent == [("DDJ-XP2", [0x92, 114, 127]), ("DDJ-XP2", ["closed"])]
    assert not window._deck_light_timer.isActive()


def test_the_cue_is_off_when_the_dj_turned_it_off(monkeypatch):
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window.preferences.deck_light_cue = False
    layers = window.live_monitor_view.deck_layers
    _switch(layers, "DDJ-XP2", 1)
    _switch(layers, "XDJ-XZ (1)", 3)
    window._update_deck_light_cue()
    assert window._deck_light_cues == {}
