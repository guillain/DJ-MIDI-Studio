"""Set insights and My tracks windows."""

import json
from datetime import UTC, datetime

from djmidi import set_catalogue as cat
from djmidi import set_insights as ins
from djmidi import user_paths
from djmidi.gui.set_catalogue_dialog import SetCatalogueDialog
from djmidi.gui.set_insights_dialog import SetInsightsDialog, TimelineWidget
from djmidi.gui.track_index_dialog import TrackIndexDialog


def _entry(name="live-20261220-140637", **manifest):
    logs = user_paths.subfolder(user_paths.LOGS)
    logs.mkdir(parents=True, exist_ok=True)
    (logs / f"{name}.jsonl").write_text("{}", encoding="utf-8")
    (logs / f"{name}.manifest.json").write_text(
        json.dumps({"started": 0.0, "stopped": 7200.0, "inputs": ["XDJ-XZ"], **manifest}), encoding="utf-8"
    )
    return cat.entry_for(logs / f"{name}.jsonl")


PLAYS = [
    ins.Play(0, None, "A", path="/m/Dub/a.mp3", deck=1, duration=300),
    ins.Play(100, None, "B", path="/m/Tek/b.mp3", deck=2, duration=300),
    ins.Play(900, None, "C", path="/m/Dub/c.mp3", deck=1, duration=300),
]


def _dialog(**kwargs):
    facts = {"/m/Dub/a.mp3": ins.TrackFacts(bpm=140, key="8A")}.get
    return SetInsightsDialog(_entry(), PLAYS, [], facts, **kwargs)


def test_the_overview_lists_styles_alerts_and_audio():
    dialog = _dialog()
    text = dialog.overview_label.text()
    assert "Dub: " in text and "Tek: " in text and "not recorded" in text
    assert "No audio recording" in text and dialog.tabs.count() == 4


def test_the_timeline_has_a_lane_per_deck_and_finds_its_tracks():
    dialog = _dialog()
    widget = dialog.timeline_widget
    assert isinstance(widget, TimelineWidget) and widget.decks == [1, 2]
    widget.resize(900, widget.height())
    first = widget.line.segments[0]
    centre = widget._segment_rect(first).center().toPoint()
    assert widget.segment_at(centre) is first
    assert dialog.gaps_table.rowCount() == 1  # nothing playing between +400 s and +900 s


def test_the_tracks_tab_shows_tempo_key_and_style():
    dialog = _dialog()
    table = dialog.tracks_table
    assert table.rowCount() == 3
    row = [table.item(0, column).text() for column in range(6)]
    assert row == ["0", "1", "A", "140", "8A", "Dub"]
    assert table.item(1, 3).text() == "—"


def test_a_set_with_no_track_says_so_instead_of_drawing():
    dialog = SetInsightsDialog(_entry(), [], [], ins.no_facts)
    assert not hasattr(dialog, "timeline_widget") and dialog.tracks_table.rowCount() == 0


def test_comparing_with_another_set():
    logs = user_paths.subfolder(user_paths.LOGS)
    other = _entry("live-20261216-130931")
    (logs / "live-20261216-130931.tracks.jsonl").write_text(
        json.dumps({"t": 0, "title": "A", "path": "/m/Dub/a.mp3", "deck": 1, "duration": 300}) + "\n", encoding="utf-8"
    )
    dialog = _dialog(others=[_entry(), other])
    assert dialog.compare_combo.count() == 1  # the set itself is not offered
    assert dialog.compare_table.rowCount() == 6
    assert "1 track(s) in both sets, 2 only in this one" in dialog.compare_label.text()
    assert dialog.common_table.item(0, 0).text() == "A"


def test_comparing_the_controls_used_reads_both_recordings_in_the_background():
    import time

    from PySide6.QtWidgets import QApplication

    from djmidi.set_analysis import ControlKey, SetAnalysis

    key = ControlKey("XDJ-XZ", "note", 1, 11)  # the catalog knows this port's name
    analyses = {
        "live-20261220-140637": SetAnalysis(buttons=[(key, "Deck 1 · PLAY · ch 1", 12), (key, "Deck 1 · CUE · ch 1", 3)]),
        "live-20261216-130931": SetAnalysis(buttons=[(key, "Deck 1 · PLAY · ch 1", 5)], continuous=[(key, "Mixer · FILTER · ch 1", 40)]),
    }
    read = []

    def analyse(path):
        read.append(path.stem)
        return analyses[path.stem]

    dialog = _dialog(others=[_entry("live-20261216-130931")], analyse=analyse)
    assert dialog.controls_table is None
    dialog.controls_button.click()
    deadline = time.monotonic() + 3
    while dialog.controls_table is None and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    rows = [[dialog.controls_table.item(r, c).text() for c in range(3)] for r in range(dialog.controls_table.rowCount())]
    assert rows == [["XDJ-XZ · Mixer · FILTER · ch 1", "0", "40"], ["XDJ-XZ · Deck 1 · PLAY · ch 1", "12", "5"], ["XDJ-XZ · Deck 1 · CUE · ch 1", "3", "0"]]
    assert "1 control(s) used only in this set, 1 only in the other" in dialog.controls_label.text()
    dialog.controls_button.click()  # already read: shown at once, nothing read again
    assert sorted(read) == ["live-20261216-130931", "live-20261220-140637"] and dialog.controls_table is not None


def test_the_report_is_written_where_asked(tmp_path):
    dialog = _dialog()
    path = dialog.export_report(tmp_path / "out" / "report.md")
    assert path is not None and path.read_text(encoding="utf-8").startswith("# live-20261220-140637")
    assert "Report written" in dialog.report_label.text()


def test_the_track_index_filters_and_shows_what_followed():
    d1, d2 = datetime(2026, 12, 1, tzinfo=UTC), datetime(2026, 12, 20, tzinfo=UTC)
    sets = [
        ins.SetPlays("s1", d1, [ins.Play(0, None, "Alpha", path="/a"), ins.Play(1, None, "Beta", path="/b")]),
        ins.SetPlays("s2", d2, [ins.Play(0, None, "Alpha", path="/a"), ins.Play(1, None, "Gamma", path="/c")]),
    ]
    dialog = TrackIndexDialog(sets)
    assert dialog.table.rowCount() == 3 and "3 track(s) played in 2 set(s) · 2 played only once" in dialog.summary_label.text()
    assert dialog.table.item(0, 0).text() == "Alpha" and dialog.table.item(0, 1).text() == "2"
    assert {dialog.followed_table.item(r, 0).text() for r in range(dialog.followed_table.rowCount())} == {"Beta", "Gamma"}
    dialog.once_box.setChecked(True)
    assert dialog.table.rowCount() == 2
    dialog.search.setText("gam")
    assert dialog.table.rowCount() == 1


def test_the_track_index_offers_tracks_that_fit_by_bpm_and_key():
    d1 = datetime(2026, 12, 1, tzinfo=UTC)
    plays = [ins.Play(0, None, "Alpha", path="/a"), ins.Play(1, None, "Beta", path="/b"), ins.Play(2, None, "Gamma", path="/c")]
    facts = {"/a": ins.TrackFacts(bpm=174.0, key="8A"), "/c": ins.TrackFacts(bpm=87.0, key="8B")}
    dialog = TrackIndexDialog([ins.SetPlays("s1", d1, plays), ins.SetPlays("s2", d1, plays[2:] + plays[:1])], facts.get)
    dialog.search.setText("alpha")
    assert dialog.fits_table.rowCount() == 1 and dialog.fits_table.item(0, 0).text() == "Gamma"
    assert "half time" in dialog.fits_table.item(0, 1).text() and dialog.fits_table.item(0, 2).text() == "8B"
    dialog.search.setText("beta")
    assert dialog.fits_table.rowCount() == 0 and "BPM isn't known" in dialog.fits_label.text()


def test_an_empty_track_index_says_so():
    dialog = TrackIndexDialog([])
    assert dialog.table.rowCount() == 0 and "0 track(s) played in 0 set(s)" in dialog.summary_label.text()


def test_the_catalogue_hands_a_set_to_insights_and_suggests_tags():
    _entry()
    seen = {}
    dialog = SetCatalogueDialog(
        user_paths.subfolder(user_paths.LOGS),
        user_paths.subfolder(user_paths.DATASETS),
        insights=lambda entry, entries: seen.update(insights=(entry.name, len(entries))),
        tracks=lambda entries: seen.update(tracks=len(entries)),
        suggest=lambda entry: ["Dub", "Tek"],
    )
    dialog.insights_selected()
    dialog.open_tracks()
    dialog.tags_edit.setText("home, dub")
    dialog.suggest_tags()
    assert seen == {"insights": ("live-20261220-140637", 1), "tracks": 1}
    assert dialog.tags_edit.text() == "home, dub, Tek"  # dub was there: no double
