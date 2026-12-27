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
