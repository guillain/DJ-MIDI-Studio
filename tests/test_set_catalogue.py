"""The catalogue of recorded live sets: entries from the manifests, the DJ's notes, filters."""

import json

from djmidi import set_catalogue as cat


def _recording(logs, name, manifest=None, size=10):
    path = logs / f"{name}.jsonl"
    path.write_text("x" * size, encoding="utf-8")
    if manifest is not None:
        (logs / f"{name}.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return path


MANIFEST = {
    "started": 100.0, "stopped": 7300.0, "midi_events": 5000, "tracks": 12, "app_version": "0.50.61",
    "inputs": ["XDJ-XZ", "DDJ-XP2"], "sync_scene": "Setup 1.0", "software_output_monitor": True,
}


def test_only_the_recordings_are_listed_newest_first_not_their_companions(tmp_path):
    for name in ("live-20261216-130931", "live-20261220-140637", "live-20261220-140637~2"):
        _recording(tmp_path, name, MANIFEST)
    (tmp_path / "live-20261220-140637.events.jsonl").write_text("{}", encoding="utf-8")
    (tmp_path / "live-20261220-140637.tracks.jsonl").write_text("{}", encoding="utf-8")
    (tmp_path / "midi-monitor-log.csv").write_text("", encoding="utf-8")
    names = [entry.name for entry in cat.scan(tmp_path)]
    assert names == ["live-20261220-140637~2", "live-20261220-140637", "live-20261216-130931"]


def test_an_entry_reads_the_manifest_and_the_name(tmp_path):
    entry = cat.scan(tmp_path / "nothing")  # a missing folder is an empty catalogue
    assert entry == []
    _recording(tmp_path, "live-20261220-140637", MANIFEST, size=42)
    (entry,) = cat.scan(tmp_path)
    assert entry.started.replace(tzinfo=None).isoformat() == "2026-12-20T14:06:37"
    assert entry.duration_s == 7200.0 and entry.events == 5000 and entry.tracks == 12
    assert entry.inputs == ("XDJ-XZ", "DDJ-XP2") and entry.scene == "Setup 1.0" and entry.size == 42
    assert entry.output_recorded and entry.app_version == "0.50.61" and entry.is_set


def test_a_missing_or_broken_manifest_gives_an_entry_with_unknowns(tmp_path):
    _recording(tmp_path, "live-20261201-100000")
    _recording(tmp_path, "live-20261202-100000")
    (tmp_path / "live-20261202-100000.manifest.json").write_text("{not json", encoding="utf-8")
    entries = cat.scan(tmp_path)
    assert [e.duration_s for e in entries] == [None, None]
    assert all(e.is_set and e.events is None and e.inputs == () for e in entries)
    assert cat.totals(entries).unknown_length == 2


def test_a_short_recording_is_a_test_unless_the_dj_says_otherwise(tmp_path):
    _recording(tmp_path, "live-20261207-193322", {"started": 0.0, "stopped": 90.0})
    datasets = tmp_path / "Datasets"
    (entry,) = cat.scan(tmp_path, datasets)
    assert not entry.is_set and cat.filtered([entry]) == [] and cat.filtered([entry], only_sets=False) == [entry]
    cat.save_note(datasets, entry.name, cat.SetNote(is_set=True))
    (entry,) = cat.scan(tmp_path, datasets)
    assert entry.is_set and cat.filtered([entry]) == [entry]


def test_notes_are_kept_apart_trimmed_and_removed_when_emptied(tmp_path):
    logs, datasets = tmp_path / "Logs", tmp_path / "Datasets"
    logs.mkdir()
    path = _recording(logs, "live-20261220-140637", MANIFEST)
    before = path.read_bytes()
    cat.save_note(datasets, "live-20261220-140637", cat.SetNote(" Soirée dub ", ("Dub", "dub", " tek "), " bien ", None))
    (entry,) = cat.scan(logs, datasets)
    assert entry.title == "Soirée dub" and entry.note.tags == ("Dub", "tek") and entry.note.note == "bien"
    assert path.read_bytes() == before and sorted(p.name for p in logs.iterdir()) == [
        "live-20261220-140637.jsonl", "live-20261220-140637.manifest.json",
    ]
    cat.save_note(datasets, "live-20261220-140637", cat.SetNote())
    (entry,) = cat.scan(logs, datasets)
    assert entry.title == entry.name and entry.note.is_empty()
    assert json.loads((datasets / cat.CATALOGUE_FILE).read_text())["sets"] == {}


def test_an_unreadable_notes_file_means_no_notes(tmp_path):
    (tmp_path / cat.CATALOGUE_FILE).write_text("[1, 2", encoding="utf-8")
    assert cat.load_notes(tmp_path) == {}
    (tmp_path / cat.CATALOGUE_FILE).write_text(json.dumps({"sets": {"a": {"tags": "dub"}, "b": 3}}), encoding="utf-8")
    assert cat.load_notes(tmp_path) == {"a": cat.SetNote()}


def test_a_set_saved_as_a_dataset_is_marked(tmp_path):
    logs, datasets = tmp_path / "Logs", tmp_path / "Datasets"
    logs.mkdir()
    _recording(logs, "live-20261216-130931", MANIFEST)
    (datasets / "live-20261216-130931").mkdir(parents=True)
    assert not cat.scan(logs, datasets)[0].in_dataset
    (datasets / "live-20261216-130931" / "dataset.json").write_text("{}", encoding="utf-8")
    assert cat.scan(logs, datasets)[0].in_dataset


def test_search_ignores_accents_and_case_and_looks_in_tags_notes_and_ports(tmp_path):
    logs, datasets = tmp_path / "Logs", tmp_path / "Datasets"
    logs.mkdir()
    _recording(logs, "live-20261220-140637", MANIFEST)
    _recording(logs, "live-20261216-130931", {**MANIFEST, "inputs": ["CMD LC-1"], "sync_scene": ""})
    cat.save_note(datasets, "live-20261220-140637", cat.SetNote("Soirée Dub", ("Provence",), "chez Léa"))
    entries = cat.scan(logs, datasets)
    for text, count in (("soiree", 1), ("PROVENCE dub", 1), ("lea", 1), ("cmd", 1), ("xdj", 1), ("", 2), ("nothing", 0)):
        assert len(cat.filtered(entries, text)) == count, text
    assert [e.name for e in cat.filtered(entries, tag="provence")] == ["live-20261220-140637"]
    assert cat.all_tags(entries) == ["Provence"]


def test_parse_tags_and_totals():
    assert cat.parse_tags("dub, Tek;  dub ,,summer") == ("dub", "Tek", "summer")
    assert cat.parse_tags("") == ()
    sets = [
        cat.SetEntry(path=None, name="a", duration_s=3600.0, tracks=10),
        cat.SetEntry(path=None, name="b", duration_s=1800.0, tracks=None),
        cat.SetEntry(path=None, name="c"),
    ]
    totals = cat.totals(sets)
    assert (totals.sets, totals.hours, totals.tracks, totals.unknown_length) == (3, 1.5, 10, 1)


def test_devices_are_one_name_each_without_the_virtual_buses():
    ports = ["IAC Driver Bus 1", "XDJ-XZ", "XDJ-XZ (2)", "MIDI4x4 Midi In 1", "MIDI4x4 Midi In 2", "CMD LC-1", "DDJ-XP2"]
    assert cat.devices_of(ports) == ("XDJ-XZ", "MIDI4x4", "CMD LC-1", "DDJ-XP2")
    assert cat.devices_of(["IAC Driver Bus 1"]) == ()
