from djmidi import catalog
from djmidi.gui.set_analysis_dialog import SetAnalysisDialog
from djmidi.gui.set_replay_dialog import SetReplayDialog
from djmidi.set_analysis import CC, CLOCK, NOTE, SetEvent, TrackPlay, analyse
from djmidi.set_replay import SetReplay, clock_text


def _xz_press(t: float) -> SetEvent:
    """A press on a control the catalog knows on the XDJ-XZ."""
    entry = next(e for e in catalog.get_definition("XDJ-XZ").static_entries if e.note_or_cc == "NOTE")
    return SetEvent(t, "XDJ-XZ (1)", NOTE, int(entry.channels[0]), int(entry.data1), 127)


def test_the_replay_plays_each_event_once_at_its_moment_and_speed():
    events = [SetEvent(100.0 + n * 10, "XDJ-XZ (1)", NOTE, 1, 1, 127) for n in range(4)]
    events.append(SetEvent(105.0, "MIDI4x4 Midi In 1", CLOCK, 0, 20, 120))  # a clock run is no gesture
    replay = SetReplay(events)
    assert replay.duration_s == 30 and replay.controllers() == ["XDJ-XZ"]
    assert replay.advance(5) == []  # paused
    replay.playing = True
    assert [e.t for e in replay.advance(0.5)] == [100.0]  # the first press, at the very start
    replay.speed = 8
    assert [e.t for e in replay.advance(2)] == [110.0]  # 0.5 → 16.5 s
    replay.seek(25)  # a jump shows nothing in between
    assert [e.t for e in replay.advance(1)] == [130.0] and not replay.playing  # the end stops it
    assert clock_text(90.5) == "1:30" and clock_text(3725) == "1:02:05"


def test_the_replay_window_flashes_the_pressed_control_and_never_sends(monkeypatch):
    """Studio phase 4 (#806): a recorded set played again on the controllers' pictures."""
    from djmidi import midi_io

    monkeypatch.setattr(midi_io, "open_output", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sent")))
    press = _xz_press(50.0)
    tracks = [TrackPlay(t=50.0, title="Dub Song", artist="Someone")]
    dialog = SetReplayDialog([press, _xz_press(80.0)], tracks=tracks)
    assert list(dialog.views) == ["XDJ-XZ"]
    flashed = []
    monkeypatch.setattr(dialog.views["XDJ-XZ"], "flash_key", flashed.append)
    dialog.toggle_play()
    assert dialog.play_button.text() == "Pause"
    dialog.play(dialog.replay.advance(0.1))
    assert flashed and flashed[0][0] == "XDJ-XZ"
    dialog._refresh_labels()
    assert dialog.track_label.text() == "Playing: Someone – Dub Song"
    assert dialog.time_label.text().endswith("/ 0:30")
    dialog.pause()
    assert dialog.play_button.text() == "Play"


def test_a_set_without_a_known_controller_has_nothing_to_play():
    dialog = SetReplayDialog([SetEvent(0.0, "MIDI4x4 Midi In 2", CC, 1, 7, 64)])
    assert dialog.views == {} and not dialog.play_button.isEnabled()


def test_the_set_analysis_offers_the_replay(tmp_path):
    events = [_xz_press(0.0), _xz_press(4.0)]
    dialog = SetAnalysisDialog(analyse(events), tmp_path / "set.jsonl", events=events)
    assert dialog.replay_button is not None
    replay = dialog.open_replay()
    assert replay.isVisible() and "set" in replay.windowTitle()
    assert SetAnalysisDialog(analyse(events), tmp_path / "set.jsonl").replay_button is None
