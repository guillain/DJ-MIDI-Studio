"""Set insights: styles, timeline and gaps, comparing sets, the track index, alerts, audio, the report."""

import json
import os
import sqlite3
import wave
from datetime import UTC, datetime

from djmidi import set_catalogue as cat
from djmidi import set_insights as ins


def _tracks(tmp_path, name, rows):
    recording = tmp_path / f"{name}.jsonl"
    recording.write_text("{}", encoding="utf-8")
    (tmp_path / f"{name}.tracks.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return recording


def _row(t, title, deck, path="", duration=200.0, artist=""):
    return {"t": t, "wall": 1_000_000 + t, "title": title, "artist": artist, "path": path, "deck": deck, "duration": duration}


def test_plays_are_read_in_time_order_and_a_track_replaced_within_30_s_is_left_out(tmp_path):
    rec = _tracks(tmp_path, "live-20261220-140637", [
        _row(100, "B", 2), _row(0, "A", 1), _row(110, "B2", 2), _row(400, "C", 1),
    ])
    with (tmp_path / "live-20261220-140637.tracks.jsonl").open("a") as handle:
        handle.write("not json\n" + json.dumps({"t": 5}) + "\n")
    assert [p.title for p in ins.load_plays(rec)] == ["A", "B2", "C"]
    assert ins.load_plays(tmp_path / "live-20990101-000000.jsonl") == []


def test_a_style_is_the_genre_tag_else_the_folder(tmp_path):
    play = ins.Play(0, None, "x", path="/m/Tek/Zorglub_Beat/x.mp3")
    assert ins.style_of(play) == "Zorglub Beat"
    facts = {"/m/Tek/Zorglub_Beat/x.mp3": ins.TrackFacts(genre=" Zorglub  Wave ")}.get
    assert ins.style_of(play, facts) == "Zorglub Wave"
    assert ins.style_of(ins.Play(0, None, "no path")) == ""


def test_a_genre_or_folder_the_taxonomy_knows_gets_its_category_name_never_a_fuzzy_one():
    from djmidi.taxonomy import Category, register

    register(Category("Zorglub", "Zorglub Beat", frozenset({"zorg"})))
    assert ins.style_of(ins.Play(0, None, "x", path="/m/Zorglub_Beat/x.mp3")) == "Zorglub Beat"
    facts = {"/m/other/x.mp3": ins.TrackFacts(genre="Zorg")}.get
    assert ins.style_of(ins.Play(0, None, "x", path="/m/other/x.mp3"), facts) == "Zorglub Beat"
    close = {"/m/o/x.mp3": ins.TrackFacts(genre="Zorglub Beets")}.get  # near, not the same: kept as written
    assert ins.style_of(ins.Play(0, None, "x", path="/m/o/x.mp3"), close) == "Zorglub Beets"


def test_shares_are_by_playing_time_and_tags_need_a_real_share():
    plays = [
        ins.Play(0, None, "a", path="/m/Dub/a.mp3", duration=600),
        ins.Play(1, None, "b", path="/m/Tek/b.mp3", duration=300),
        ins.Play(2, None, "c", path="/m/Jungle/c.mp3", duration=60),
        ins.Play(3, None, "d"),  # unknown style: left out
    ]
    shares = ins.style_shares(plays)
    assert [s for s, _ in shares] == ["Dub", "Tek", "Jungle"]
    assert round(shares[0][1], 2) == 0.62
    assert ins.suggested_tags(plays) == ["Dub", "Tek"]  # Jungle is 6 %
    assert ins.style_shares([]) == []


def test_the_timeline_ends_a_track_at_the_next_load_on_its_deck_and_finds_gaps():
    plays = [
        ins.Play(1000, None, "A", deck=1, duration=300, path="/m/a.mp3"),
        ins.Play(1100, None, "B", deck=2, duration=300),
        ins.Play(1150, None, "C", deck=1, duration=300),  # replaces A on deck 1 at +150
        ins.Play(1900, None, "D", deck=2, duration=200),  # B ended at +400, C at +450: gap until +900
    ]
    line = ins.timeline(plays, {"/m/a.mp3": ins.TrackFacts(bpm=172)}.get)
    assert [(s.start_s, s.end_s) for s in line.segments] == [(0, 150), (100, 400), (150, 450), (900, 1100)]
    assert line.segments[0].bpm == 172 and line.segments[1].bpm is None
    assert [(g.start_s, g.end_s) for g in line.gaps] == [(450, 900)]
    assert ins.timeline([]) == ins.Timeline()


def test_a_short_silence_is_no_gap():
    plays = [ins.Play(0, None, "A", deck=1, duration=100), ins.Play(120, None, "B", deck=2, duration=100)]
    assert ins.timeline(plays).gaps == []


def test_two_sets_side_by_side():
    a = [ins.Play(0, None, "A", path="/m/a.mp3", duration=300), ins.Play(300, None, "B", path="/m/b.mp3", duration=300)]
    b = [ins.Play(0, None, "A", path="/m/a.mp3", duration=300), ins.Play(240, None, "C", path="/m/Tek/c.mp3")]
    result = ins.compare(("one", a, 7200.0), ("two", b, None))
    assert result.common == [("A", 1, 1)] and (result.only_a, result.only_b) == (1, 1)
    assert result.a.minutes_per_track == 5.0 and result.b.minutes_per_track == 4.0
    assert result.a.tracks == 2 and result.a.duration_s == 7200.0 and result.b.mean_bpm is None


def test_the_track_index_counts_plays_sets_and_dates_and_follows_transitions():
    d1, d2 = datetime(2026, 12, 1, tzinfo=UTC), datetime(2026, 12, 20, tzinfo=UTC)
    one = ins.SetPlays("s1", d1, [ins.Play(0, None, "A", path="/a"), ins.Play(1, None, "B", path="/b"), ins.Play(2, None, "A", path="/a")])
    two = ins.SetPlays("s2", d2, [ins.Play(0, None, "A", path="/a"), ins.Play(1, None, "C", path="/c"), ins.Play(2, None, "C", path="/c")])
    index = ins.track_index([one, two])
    top = index[0]
    assert (top.label, top.plays, top.sets, top.first, top.last) == ("A", 3, 2, d1, d2)
    assert [s.label for s in index] == ["A", "C", "B"]
    pairs = ins.transitions([one, two])
    assert pairs[("/a", "/b")] == 1 and pairs[("/b", "/a")] == 1 and pairs[("/a", "/c")] == 1 and ("/c", "/c") not in pairs
    labels = {s.key: s.label for s in index}
    assert ins.followed_by("/a", pairs, labels) == [("B", 1), ("C", 1)]


def _entry(tmp_path, name="live-20261220-140637", **manifest):
    logs = tmp_path
    (logs / f"{name}.jsonl").write_text("{}", encoding="utf-8")
    (logs / f"{name}.manifest.json").write_text(json.dumps({"started": 0.0, "stopped": 7200.0, **manifest}), encoding="utf-8")
    return cat.entry_for(logs / f"{name}.jsonl")


def test_alerts_name_what_to_check_after_a_live(tmp_path):
    previous = _entry(tmp_path, "live-20261219-100000", inputs=["XDJ-XZ", "CMD LC-1", "IAC Driver Bus 1"], tracks=10)
    entry = _entry(tmp_path, inputs=["XDJ-XZ", "IAC Driver Bus 1"], tracks=0, software_output_monitor=False)
    plays = [ins.Play(0, None, "A", deck=1, duration=100), ins.Play(400, None, "B", deck=2, duration=100)]
    lines = ins.alerts(entry, previous, [{"kind": "port_gone", "port": "XDJ-XZ (2)"}, {"kind": "deck"}], plays)
    assert any("not recorded" in line for line in lines)
    assert any("No track was recorded" in line for line in lines)
    assert any("CMD LC-1 was plugged in" in line for line in lines)
    assert any("XDJ-XZ (2) disappeared" in line for line in lines)
    assert any("5 min with no track playing, at minute 2" in line for line in lines)
    assert not any("virtual MIDI buses" in line for line in lines)


def test_a_clean_set_has_no_alert_and_only_buses_is_one(tmp_path):
    clean = _entry(tmp_path, inputs=["XDJ-XZ"], tracks=12, software_output_monitor=True)
    assert ins.alerts(clean) == []
    buses = _entry(tmp_path, "live-20261220-150000", inputs=["IAC Driver Bus 1"], tracks=3, software_output_monitor=True)
    assert [line for line in ins.alerts(buses) if "virtual MIDI buses" in line]


def _wav(path, seconds, mtime):
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(100)
        handle.writeframes(b"\0\0" * int(seconds * 100))
    os.utime(path, (mtime, mtime))


def test_the_audio_recording_is_the_wav_that_overlaps_the_set(tmp_path):
    entry = _entry(tmp_path, "live-20261220-140637")
    start = entry.started.timestamp()
    folder = tmp_path / "Recording"
    folder.mkdir()
    _wav(folder / "mix.wav", 3600, start + 600 + 3600)  # starts 10 min after the recording started
    _wav(folder / "other-day.wav", 600, start - 86400)
    (folder / "broken.wav").write_bytes(b"nope")
    (match,) = ins.audio_for(entry, [folder, tmp_path / "missing"])
    assert match.path.name == "mix.wav" and round(match.offset_s) == 600 and round(match.duration_s) == 3600
    assert ins.audio_for(cat.SetEntry(path=None, name="x"), [folder]) == []


def test_library_facts_are_read_only_and_prefer_tags_over_the_estimate(tmp_path):
    db = tmp_path / "library.db"
    connection = sqlite3.connect(db)
    connection.executescript(
        """
        CREATE TABLE tracks (id INTEGER PRIMARY KEY, path TEXT);
        CREATE TABLE track_metadata (track_id INTEGER PRIMARY KEY, genre TEXT, bpm REAL, key TEXT);
        CREATE TABLE analysis_suggestions (track_id INTEGER PRIMARY KEY, bpm REAL, key TEXT);
        INSERT INTO tracks VALUES (1, '/a'), (2, '/b'), (3, '/c');
        INSERT INTO track_metadata VALUES (1, 'Dub', 140, '8A'), (2, NULL, NULL, NULL);
        INSERT INTO analysis_suggestions VALUES (1, 99, '1A'), (2, 172, '5B');
        """
    )
    connection.commit()
    connection.close()
    found = ins.library_facts(db, ["/a", "/b", "/zzz", ""])
    assert found["/a"] == ins.TrackFacts(140, "8A", "Dub") and found["/b"] == ins.TrackFacts(172, "5B", None)
    assert "/zzz" not in found and "/c" not in found
    assert ins.library_facts(tmp_path / "none.db", ["/a"]) == {} and ins.library_facts(db, []) == {}
    assert ins.library_facts(tmp_path, ["/a"]) == {}


def test_the_report_holds_the_set_on_one_page(tmp_path):
    entry = _entry(tmp_path, inputs=["XDJ-XZ", "MIDI4x4 Midi In 1"], tracks=2)
    plays = [
        ins.Play(0, None, "A | x", artist="Art", path="/m/Dub/a.mp3", deck=1, duration=300),
        ins.Play(900, None, "B", path="/m/Tek/b.mp3", deck=2, duration=300),
    ]
    audio = [ins.AudioMatch(tmp_path / "mix.wav", 3600.0, 120.0)]
    text = ins.report_markdown(entry, plays, {"/m/Dub/a.mp3": ins.TrackFacts(bpm=140)}.get, ["Check the cable."], audio)
    assert text.startswith("# live-20261220-140637\n")
    for expected in ("2 h 00", "2 track(s)", "XDJ-XZ, MIDI4x4", "## Styles", "- Dub: 50 %", "| 0 | 1 | Art – A \\| x | 140 | Dub |",
                     "| 15 | 2 | B | — | Tek |", "## Gaps in the mix", "10 min at minute 5", "- Check the cable.", "mix.wav, starts at minute 2"):
        assert expected in text, expected


def test_also_fits_finds_tracks_close_in_bpm_and_key_including_half_time():
    d = datetime(2026, 12, 1, tzinfo=UTC)
    names = ["A", "B", "C", "D", "E", "F"]
    one = ins.SetPlays("s1", d, [ins.Play(i, None, n, path=f"/{n.lower()}") for i, n in enumerate(names)])
    known = {
        "/a": ins.TrackFacts(bpm=140.0, key="Am"),  # 8A
        "/b": ins.TrackFacts(bpm=141.0, key="Am"),  # followed A: excluded
        "/c": ins.TrackFacts(bpm=70.0, key="Em"),  # half time, 9A: fits
        "/d": ins.TrackFacts(bpm=139.0, key="F#m"),  # 11A: key clash
        "/e": ins.TrackFacts(bpm=142.0),  # key unknown: after the matching ones
        "/f": ins.TrackFacts(bpm=100.0, key="Am"),  # too far
    }
    stats = ins.track_index([one])
    fits = ins.also_fits("/a", stats, known.get, exclude={"/b"})
    assert [(f.label, f.ratio, f.key_ok) for f in fits] == [("C", 0.5, True), ("E", 1.0, None)]
    assert fits[0].camelot == "9A"
    assert ins.also_fits("/x", stats, known.get) == [] and ins.also_fits("/a", stats, ins.no_facts) == []


def test_compare_controls_adds_buttons_and_knobs_by_name_most_used_first():
    from djmidi.set_analysis import ControlKey, SetAnalysis

    k, drums = ControlKey("XZ (1)", "note", 1, 1), ControlKey("MIDI4x4 In 1", "note", 1, 42)
    named = {"XZ (1)": "XDJ-XZ"}.get
    a = SetAnalysis(buttons=[(k, "PLAY", 4), (k, "PLAY", 1), (drums, "Note 42 · ch 1", 900)], continuous=[(k, "FILTER", 2)])
    b = SetAnalysis(buttons=[(k, "PLAY", 2), (k, "SYNC", 7)])
    assert ins.compare_controls(a, b, controller_of=named) == [
        ins.ControlUse("XDJ-XZ · PLAY", 5, 2), ins.ControlUse("XDJ-XZ · SYNC", 0, 7), ins.ControlUse("XDJ-XZ · FILTER", 2, 0)
    ]
    assert ins.compare_controls(SetAnalysis(), SetAnalysis()) == []


def test_also_fits_uses_the_bpm_gap_asked():
    d = datetime(2026, 12, 1, tzinfo=UTC)
    one = ins.SetPlays("s1", d, [ins.Play(i, None, n, path=f"/{n.lower()}") for i, n in enumerate("AB")])
    known = {"/a": ins.TrackFacts(bpm=140.0, key="Am"), "/b": ins.TrackFacts(bpm=150.0, key="Am")}  # 7 % apart
    stats = ins.track_index([one])
    assert ins.also_fits("/a", stats, known.get) == []
    assert [f.label for f in ins.also_fits("/a", stats, known.get, tolerance_pct=8.0)] == ["B"]
