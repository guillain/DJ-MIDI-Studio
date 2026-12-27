from djmidi.automations import MACRO, PAD_SOUNDS, automations


def test_everything_that_acts_by_itself_is_listed_pausable_first():
    found = automations(
        macros=[("CUE → PLAY deck 1", "DDJ-XP2 ch 8 note 80")],
        sync_sets=2,
        sync_at_launch=True,
        sync_on_plug_in=True,
        sound_controllers=["CMD LC-1"],
        deck_follow=True,
        clock_at_launch=False,
    )
    assert [item.kind for item in found] == [MACRO, "sync_plug_in", PAD_SOUNDS, "deck_follow", "sync_at_launch"]
    assert found[0].text == "Macro “CUE → PLAY deck 1” plays when you press DDJ-XP2 ch 8 note 80"
    assert [item.pausable for item in found] == [True, True, True, False, False]


def test_nothing_recorded_nothing_listed():
    assert automations(sync_at_launch=True, sync_on_plug_in=True) == []


def test_the_clean_test_mode_pauses_macros_pad_sounds_and_plug_in_syncs(monkeypatch):
    from djmidi import midi_macros
    from djmidi.gui.main_window import MainWindow
    from djmidi.midi_io import MidiEvent

    window = MainWindow()
    macro = midi_macros.MidiMacro.from_dict(
        {
            "version": 1, "name": "Test", "output_port": "IAC Driver Bus 1", "steps": [],
            "trigger": {"event_type": "Note On", "channel": 8, "data1": 80, "port": "DDJ-XP2"},
        }
    )
    window.macros = [macro]
    played = []
    monkeypatch.setattr(window._macro_player, "play", lambda *args: played.append(args))
    press = MidiEvent("in", "8", "Note On", "80", "127", 0.0, "DDJ-XP2")
    assert any(item.kind == MACRO for item in window.current_automations())

    window.set_automations_paused(True)
    assert window._play_triggered_macros(press) == [] and not played
    assert window._poll_plugged_controllers() == []
    assert window.light_sound_pads() == 0
    assert "test_mode" in [lamp.key for lamp in window.on_air_lamps()]

    window._on_air_lamp_clicked("test_mode")  # the lamp resumes
    assert not window.automations_paused
    assert window._play_triggered_macros(press) == ["Test"] and played


def test_the_test_center_shows_the_automations_and_pauses_them():
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window.preferences.clock_at_launch = True
    window.open_test_center()
    center = window._test_center
    assert "MIDI Clock" in center.clean_list.text()
    assert center.pause_button.text() == "Pause what acts by itself"
    center.pause_button.click()
    assert window.automations_paused and center.pause_button.text() == "Resume what acts by itself"
    center.pause_button.click()
    assert not window.automations_paused


def test_a_port_that_keeps_sending_is_named_after_the_whole_window():
    from djmidi.noisy_ports import NoiseMeter

    meter = NoiseMeter(window=30, threshold=20)
    for tick in range(29 * 50):  # 50 a second for 29 s: not long enough to say
        meter.feed("MIDI4x4 Midi In 1", 1000 + tick / 50)
    meter.feed("DDJ-XP2", 1000.0)
    assert meter.noisy(1029.0) == []
    for tick in range(2 * 50):
        meter.feed("MIDI4x4 Midi In 1", 1029 + tick / 50)
    for tick in range(40):  # a DJ's burst: 40 presses in 2 s, then nothing
        meter.feed("DDJ-XP2", 1029 + tick / 20)
    [(port, rate)] = meter.noisy(1031.0)  # the burst of the XP2 is not noise
    assert port == "MIDI4x4 Midi In 1" and 45 <= rate <= 50


def test_noisy_ports_and_serato_lighting_are_listed_never_paused():
    from djmidi.automations import NOISY_PORT, SERATO_LIGHTING

    found = automations(noisy_ports=[("MIDI4x4 Midi In 1", 50)], serato=(True, "xdj-xz ddj-xp2 - 4 decks"))
    assert [item.kind for item in found] == [SERATO_LIGHTING, NOISY_PORT]
    assert not any(item.pausable for item in found)
    assert "50 messages a second" in found[1].text and "“xdj-xz ddj-xp2 - 4 decks”" in found[0].text
    assert automations(serato=(False, "x")) == []  # lighting off: Serato lights nothing (the startup check says so)


def test_turn_off_all_macros_stops_every_way_a_macro_plays_and_is_remembered(monkeypatch):
    from djmidi import midi_macros
    from djmidi.automations import MACROS_OFF
    from djmidi.gui.main_window import MainWindow
    from djmidi.midi_io import MidiEvent

    window = MainWindow()
    window.macros = [
        midi_macros.MidiMacro.from_dict(
            {
                "version": 1, "name": "Test", "output_port": "IAC Driver Bus 1", "steps": [], "shortcut": "Ctrl+Alt+M",
                "trigger": {"event_type": "Note On", "channel": 8, "data1": 80, "port": "DDJ-XP2"},
            }
        )
    ]
    window._rebuild_macro_menu()
    played = []
    monkeypatch.setattr(window._macro_player, "play", lambda *args: played.append(args))
    assert window._macros_off_action.text() == "Turn Off All Macros" and not window._macros_off_action.isChecked()

    window._macros_off_action.trigger()
    assert not window.preferences.macros_enabled
    assert window._play_macro("Test") is None
    assert window._play_triggered_macros(MidiEvent("in", "8", "Note On", "80", "127", 0.0, "DDJ-XP2")) == []
    assert not played and not window._macro_actions[0].isEnabled()  # its shortcut does nothing either
    assert [item.kind for item in window.current_automations() if item.kind.startswith("macro")] == [MACROS_OFF]

    from djmidi.plugins.preferences import PluginPreferences

    assert PluginPreferences.from_json(window.preferences.to_json()).macros_enabled is False  # kept

    window._macros_off_action.trigger()
    assert window.preferences.macros_enabled and window._macro_actions[0].isEnabled()
    window._play_macro("Test")
    assert played


def test_an_input_the_dj_calls_an_instrument_is_never_listed_as_noisy_again(monkeypatch):
    from djmidi.gui.main_window import MainWindow
    from djmidi.plugins.preferences import PluginPreferences

    window = MainWindow()
    monkeypatch.setattr(window.live_monitor_view.noise, "noisy", lambda _now: [("MIDI4x4 Midi In 1", 120)])
    window.open_test_center()
    center = window._test_center
    assert "A machine playing (a sequencer, a drum machine) does" in center.clean_list.text()
    [button] = center.instrument_buttons
    assert button.text() == "“MIDI4x4 Midi In 1” is an instrument"
    button.click()
    assert window.preferences.instrument_ports == ["MIDI4x4 Midi In 1"]
    assert "MIDI4x4" not in center.clean_list.text() and not center.instrument_buttons
    assert PluginPreferences.from_json(window.preferences.to_json()).instrument_ports == ["MIDI4x4 Midi In 1"]
