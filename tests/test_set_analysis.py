"""Analysing a recorded live set: presses per control, sequences, activity."""

import json

import djmidi.gui.live_monitor as live_monitor_mod
from djmidi.gui.live_monitor import LiveMonitorView
from djmidi.gui.set_analysis_dialog import SetAnalysisDialog
from djmidi.set_analysis import BEND, CC, CLOCK, NOTE, SetEvent, analyse, load_set


def _write(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def test_both_recording_formats_load_and_releases_are_dropped(tmp_path):
    app_rows = [
        {"t": 1.0, "port": "DDJ-XP2", "dir": "in", "ch": 1, "type": "Note On", "d1": 88, "d2": 127},
        {"t": 1.1, "port": "DDJ-XP2", "dir": "in", "ch": 1, "type": "Note On", "d1": 88, "d2": 0},
        {"t": 1.2, "port": "DDJ-XP2", "dir": "out", "ch": 1, "type": "Note On", "d1": 88, "d2": 127},
    ]
    script_rows = [
        {"t": 2.0, "port": "XDJ-XZ (1)", "bytes": [0x90, 1, 127]},
        {"t": 2.1, "port": "XDJ-XZ (1)", "bytes": [0xB0, 33, 65]},
        {"t": 2.2, "port": "XDJ-XZ (1)", "bytes": [0xE1, 0, 64]},
    ]
    assert [e.kind for e in load_set(_write(tmp_path / "a.jsonl", app_rows))] == [NOTE]
    events = load_set(_write(tmp_path / "b.jsonl", script_rows))
    assert [(e.kind, e.channel, e.number, e.value) for e in events] == [
        (NOTE, 1, 1, 127),
        (CC, 1, 33, 65),
        (BEND, 2, 0, 8192),
    ]


def test_presses_are_named_per_deck_and_counted():
    events = [SetEvent(float(n), "XDJ-XZ (1)", NOTE, 1, 1, 127) for n in range(3)]
    events += [SetEvent(10.0, "XDJ-XZ (1)", NOTE, 2, 1, 127), SetEvent(11.0, "XDJ-XZ (1)", NOTE, 1, 99, 127)]
    result = analyse(events)
    names = [(name, count) for _key, name, count in result.buttons]
    assert names[0] == ("DECK · CUE · ch 1", 3)
    assert ("DECK · CUE · ch 2", 1) in names
    assert result.presses == 5


def test_jogs_are_named_and_unknown_messages_keep_their_numbers():
    events = [SetEvent(0.0, "XDJ-XZ (1)", CC, 1, 33, 65), SetEvent(0.1, "XDJ-XZ (1)", CC, 9, 120, 3)]
    names = {name for _key, name, _count in analyse(events).continuous}
    assert "DISPLAY · Jog wheel · ch 1" in names and "CC 120 · ch 9" in names


def test_quick_pairs_become_sequences_and_presses_fill_activity_slices():
    cue, play = (1, 1), (1, 0)
    events = []
    for start in (0.0, 30.0, 700.0):
        events += [SetEvent(start, "XDJ-XZ (1)", NOTE, *cue, 127), SetEvent(start + 0.5, "XDJ-XZ (1)", NOTE, *play, 127)]
    events.append(SetEvent(800.0, "XDJ-XZ (1)", NOTE, *play, 127))  # too late to follow anything
    result = analyse(events)
    assert result.sequences[0] == ("DECK · CUE · ch 1 (XDJ-XZ (1))", "DECK · PLAY/PAUSE · ch 1 (XDJ-XZ (1))", 3)
    assert result.activity == [4, 3]


def test_an_instrument_s_notes_are_music_not_presses_and_get_no_controller_s_name(tmp_path):
    """The 2026-12-18 set: an ES-1 behind a MIDI4x4 sent 200,000 notes, read as "SLIP LOOP" presses."""
    rows = [{"t": 0.5 + n / 100, "port": "MIDI4x4 Midi In 2", "dir": "in", "type": "clock", "b": [248]} for n in range(50)]
    rows += [{"t": 1.0 + n, "port": "MIDI4x4 Midi In 2", "bytes": [0x91, 36, 100]} for n in range(5)]
    rows += [{"t": 2.0, "port": "XDJ-XZ (1)", "bytes": [0x90, 1, 127]}]
    rows.sort(key=lambda row: row["t"])
    events = load_set(_write(tmp_path / "set.jsonl", rows))
    assert sum(event.kind == CLOCK for event in events) == 1  # one run of ticks, one event
    result = analyse(events)
    assert result.presses == 1 and [name for _key, name, _count in result.buttons] == ["DECK · CUE · ch 1"]
    assert result.instruments == {"MIDI4x4 Midi In 2": 5}
    assert result.events == 6 and result.ports["MIDI4x4 Midi In 2"] == 5
    # Without a clock it stays an input of its own, still never named after another controller.
    unknown = analyse([SetEvent(0.0, "MIDI4x4 Midi In 2", NOTE, 2, 36, 100)])
    assert unknown.buttons[0][1] == "Note 36 · ch 2"
    dialog = SetAnalysisDialog(result, tmp_path / "set.jsonl")
    assert "not counted as presses: MIDI4x4 Midi In 2 (5)" in dialog.summary_label.text()
    dialog.close()


def test_an_empty_set_analyses_to_nothing():
    assert analyse([]).events == 0


def test_the_live_monitor_opens_the_dialog(tmp_path):
    view = LiveMonitorView()
    path = _write(tmp_path / "live.jsonl", [{"t": 1.0, "port": "DDJ-XP2", "bytes": [0x90, 88, 127]}])
    dialog = view.analyse_set(path)
    assert isinstance(dialog, SetAnalysisDialog)
    assert dialog.buttons_table.rowCount() == 1 and "live.jsonl" in dialog.summary_label.text()
    dialog.close()
    assert view.analyse_set(_write(tmp_path / "empty.jsonl", [])) is None
    assert "no MIDI event" in view._recording_label.text()
    assert live_monitor_mod.SetAnalysisDialog is SetAnalysisDialog


def test_documented_faders_and_knobs_are_named():
    # Pioneer's MIDI Message Lists: XDJ-XZ mixer on channel 5, DDJ-XP2 touch strip / browse.
    events = [
        SetEvent(1.0, "XDJ-XZ (2)", CC, 5, 4, 30),
        SetEvent(2.0, "XDJ-XZ (2)", CC, 5, 11, 64),
        SetEvent(3.0, "XDJ-XZ (1)", CC, 1, 0, 64),
        SetEvent(4.0, "DDJ-XP2", CC, 5, 2, 10),
        SetEvent(5.0, "DDJ-XP2", CC, 7, 64, 1),
        SetEvent(6.0, "XDJ-XZ (1)", CC, 2, 28, 1),  # ambiguous in the document: left unnamed
    ]
    names = {name for _key, name, _count in analyse(events).continuous}
    assert names == {
        "MIXER · EQ LOW · Deck 1 · ch 5",
        "MIXER · CROSSFADER · ch 5",
        "DECK · TEMPO · ch 1",
        "EFFECT · TOUCH STRIP · ch 5",
        "BROWSE · BROWSE rotate · ch 7",
        "CC 28 · ch 2",
    }


def test_short_key_capture_rows_load(tmp_path):
    rows = [{"t": 1.0, "p": "XDJ-XZ (1)", "b": [0x90, 1, 127]}, {"t": 0.0, "event": "port+", "port": "x"}]
    events = load_set(_write(tmp_path / "c.jsonl", rows))
    assert [(e.port, e.kind, e.number) for e in events] == [("XDJ-XZ (1)", NOTE, 1)]


def test_the_tracks_of_a_set_come_with_the_presses_made_during_each(tmp_path):
    from djmidi.set_analysis import TRACKS_FROM_RECORDING, load_tracks

    path = _write(tmp_path / "live-1.jsonl", [
        {"t": t, "port": "DDJ-XP2", "bytes": [0x90, 88, 127]} for t in (10.0, 11.0, 70.0)
    ])
    (tmp_path / "live-1.tracks.jsonl").write_text(
        json.dumps({"t": 5.0, "title": "A", "artist": "X", "deck": 1}) + "\n"
        + json.dumps({"t": 60.0, "title": "B", "artist": "", "deck": 2}) + "\n",
        encoding="utf-8",
    )
    tracks, source = load_tracks(path, history_dirs={})
    assert source == TRACKS_FROM_RECORDING
    result = analyse(load_set(path), tracks=tracks)
    assert [(play.title, presses) for play, presses in result.tracks] == [("A", 2), ("B", 1)]
    dialog = SetAnalysisDialog(result, path)
    assert dialog.tabs.tabText(0) == "Tracks" and dialog.tracks_table.rowCount() == 2
    assert dialog.tracks_table.item(0, 2).text() == "A — X" and dialog.tracks_table.item(1, 1).text() == "2"
    assert "2 track(s)" in dialog.summary_label.text()
    dialog.close()


def test_a_set_recorded_without_tracks_takes_them_from_the_dj_history(tmp_path):
    """Serato DJ Pro 4+ history (its library database), in the set's time window only."""
    import sqlite3

    from djmidi.set_analysis import TRACKS_FROM_HISTORY, load_tracks

    library = tmp_path / "Serato" / "Library"
    library.mkdir(parents=True)
    db = sqlite3.connect(library / "master.sqlite")
    db.executescript(
        "CREATE TABLE location (id INTEGER PRIMARY KEY, path TEXT);"
        "CREATE TABLE history_session (id INTEGER PRIMARY KEY, start_time INTEGER, end_time INTEGER, name TEXT);"
        "CREATE TABLE history_entry (id INTEGER PRIMARY KEY, session_id INTEGER, location_id INTEGER,"
        " portable_id TEXT, file_name TEXT, name TEXT, artist TEXT, start_time INTEGER, end_time INTEGER,"
        " played INTEGER, deck TEXT, length_sec INTEGER);"
        "INSERT INTO location VALUES (3, '');"
        "INSERT INTO history_entry (session_id, location_id, portable_id, name, artist, start_time, played, deck)"
        " VALUES (1, 3, 'before.mp3', 'Before', '', 1999990000, 1, '1'),"
        " (1, 3, 'in.mp3', 'In', 'Y', 2000000100, 1, '2'), (1, 3, 'after.mp3', 'After', '', 2000009999, 1, '1');"
    )
    db.commit()
    db.close()
    path = _write(tmp_path / "live-2.jsonl", [{"t": 50.0, "port": "DDJ-XP2", "bytes": [0x90, 88, 127]}])
    (tmp_path / "live-2.manifest.json").write_text(
        json.dumps({"started": 2000000000.0, "stopped": 2000003600.0, "wall_offset": 1999999990.0}), encoding="utf-8"
    )
    tracks, source = load_tracks(path, history_dirs={"serato": library})
    assert source == TRACKS_FROM_HISTORY
    assert [(play.title, play.artist, play.deck, play.t) for play in tracks] == [("In", "Y", 2, 110.0)]
    view = LiveMonitorView()
    view.history_dirs = {"serato": library}
    dialog = view.analyse_set(path)
    assert "1 track(s), from the DJ software's history" in dialog.summary_label.text()
    dialog.close()
    assert load_tracks(path, history_dirs={}) == ([], None)


def test_a_set_with_controllers_and_machines_is_told_in_parts():
    """The 2026-12-16 set: Electribes alone, then the DJ mix over them."""
    from djmidi.live_dataset import parts_line
    from djmidi.set_analysis import (
        PART_DJ,
        PART_MACHINES,
        PART_TOGETHER,
        SetPart,
        set_parts,
    )

    # Stray minutes join the longer stretch beside them; silences are left out.
    labels = [PART_TOGETHER] * 2 + [PART_MACHINES] + [PART_TOGETHER] * 10 + [PART_MACHINES] * 20 + [""] * 5
    assert set_parts(labels) == [SetPart(0, 780, PART_TOGETHER), SetPart(780, 1980, PART_MACHINES)]
    assert set_parts([PART_DJ] * 4) == [SetPart(0, 240, PART_DJ)]

    events = [SetEvent(float(t), "MIDI4x4 Midi In 1", CC, 1, 7, 64) for t in range(0, 600, 5)]
    events += [SetEvent(float(t), "XDJ-XZ (1)", CC, 1, 33, 65) for t in range(300, 600, 5)]
    result = analyse(events)
    assert result.parts == [SetPart(0, 300, PART_MACHINES), SetPart(300, 600, PART_TOGETHER)]
    assert parts_line(result.parts) == "Parts of the set: 0–5 min machines running alone · 5–10 min DJ, with machines running"
    dialog = SetAnalysisDialog(result, None)
    assert "Parts of the set: 0–5 min machines running alone" in dialog.summary_label.text()
    dialog.close()
    # Controllers only (or machines only): nothing to tell apart.
    assert analyse([event for event in events if event.port == "XDJ-XZ (1)"]).parts == []


def test_a_track_replaced_on_its_deck_within_30_s_was_tried_not_played():
    """The 2026-12-18 set: six loads on deck 2 in 25 s before the one that played."""
    from djmidi.set_analysis import TrackPlay, played

    loads = [
        TrackPlay(0.0, "We See Dem", deck=1),
        TrackPlay(207.0, "Comme Nous", deck=2),
        TrackPlay(224.0, "We See Dem", deck=2),
        TrackPlay(227.0, "Comme Nous", deck=2),
        TrackPlay(500.0, "Pieces", deck=1),
        TrackPlay(510.0, "No deck"),
        TrackPlay(512.0, "No deck either"),
    ]
    assert [play.title for play in played(loads)] == ["We See Dem", "Comme Nous", "Pieces", "No deck", "No deck either"]
    events = [SetEvent(float(t), "XDJ-XZ (1)", NOTE, 1, 1, 127) for t in (210.0, 230.0, 600.0)]
    result = analyse(events, tracks=loads)
    assert result.tracks_tried == 2
    assert [(play.title, presses) for play, presses in result.tracks][:2] == [("We See Dem", 1), ("Comme Nous", 1)]  # the tried loads give their presses to what played
    dialog = SetAnalysisDialog(result, None)
    assert "(+2 loaded and replaced within 30 s, left out)" in dialog.summary_label.text()
    dialog.close()


def test_each_machine_s_own_clock_gives_its_tempo_and_when_it_stopped(tmp_path):
    """The 2026-12-28 set: the ER-1 sent its clock at 160 BPM, then stopped once it followed the app's clock."""
    from djmidi.live_dataset import clocks_line

    tick = 60 / 160 / 24
    rows = [{"t": 10 + n * tick, "port": "MIDI4x4 Midi In 1", "dir": "in", "type": "clock", "b": [248]} for n in range(24 * 160)]
    rows += [{"t": 200 + n * 60 / 120 / 24, "port": "MIDI4x4 Midi In 1", "dir": "in", "type": "clock", "b": [248]} for n in range(24 * 8)]
    rows += [{"t": 300.0, "port": "MIDI4x4 Midi In 1", "bytes": [0x90, 36, 100]}]
    result = analyse(load_set(_write(tmp_path / "set.jsonl", rows)))
    assert [(port, round(start), round(length), bpm) for port, start, length, bpm in result.clocks] == [
        ("MIDI4x4 Midi In 1", 0, 60, 160),
        ("MIDI4x4 Midi In 1", 190, 4, 120),
    ]
    assert clocks_line(result.clocks).endswith("MIDI4x4 Midi In 1 at 160 BPM from 0 to 1 min; MIDI4x4 Midi In 1 at 120 BPM from 3 to 3 min")
