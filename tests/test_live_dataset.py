"""A live set recording as a dataset: machines in the order they appeared, MIDI Clock tempos, the folder."""

import json

from djmidi import live_dataset, user_paths
from djmidi.gui.live_monitor import LiveMonitorView
from djmidi.gui.power_on_dialog import PowerOnDialog
from djmidi.gui.set_analysis_dialog import SetAnalysisDialog
from djmidi.live_dataset import (
    ClockRun,
    clock_runs,
    create_dataset,
    read_dataset,
    report,
)
from djmidi.set_analysis import analyse, load_set


def _lines(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def _ticks(port, start, seconds, bpm):
    gap = 60.0 / bpm / 24
    return [{"t": start + n * gap, "port": port, "dir": "in", "type": "clock", "b": [248]}
            for n in range(int(seconds / gap))]


def _recording(tmp_path):
    rows = [
        {"t": 112.0, "port": "XDJ-XZ (2)", "dir": "in", "type": "sysex", "b": [240, 0, 64, 5, 0, 0, 2, 247]},
        {"t": 113.0, "port": "XDJ-XZ (1)", "dir": "in", "ch": 1, "type": "Note On", "d1": 1, "d2": 127},
        {"t": 113.5, "port": "XDJ-XZ (1)", "dir": "out", "ch": 1, "type": "Note On", "d1": 1, "d2": 127},
    ]
    # Bursts, as a MIDI interface passes ticks on: the count still gives the tempo.
    rows += _ticks("MIDI4x4 Midi In 3", 120.0, 30, 160)
    rows += _ticks("MIDI4x4 Midi In 2", 125.0, 30, 120)
    rows.sort(key=lambda row: row["t"])
    path = _lines(tmp_path / "live-20261216-130931.jsonl", rows)
    (tmp_path / "live-20261216-130931.manifest.json").write_text(
        json.dumps({"started": 1100.0, "wall_offset": 1000.0}), encoding="utf-8"
    )
    _lines(tmp_path / "live-20261216-130931.events.jsonl", [
        {"t": 110.0, "kind": "port_added", "port": "XDJ-XZ (2)"},
        {"t": 111.0, "kind": "port_added", "port": "XDJ-XZ (1)"},
        {"t": 115.0, "kind": "machine_ready", "machine": "XDJ-XZ", "ports": ["XDJ-XZ (2)", "XDJ-XZ (1)"]},
        {"t": 118.0, "kind": "port_added", "port": "MIDI4x4 Midi In 3"},
        {"t": 118.0, "kind": "port_added", "port": "MIDI4x4 Midi In 2"},
        {"t": 140.0, "kind": "port_gone", "port": "XDJ-XZ (1)"},
    ])
    return path


def test_machines_come_in_the_order_they_appeared_with_what_they_sent(tmp_path):
    dataset = read_dataset(_recording(tmp_path))
    ports = [machine.port for machine in dataset.machines]
    assert ports == ["XDJ-XZ (2)", "XDJ-XZ (1)", "MIDI4x4 Midi In 3", "MIDI4x4 Midi In 2"]
    xz2, xz1, in3, _in2 = dataset.machines
    assert (xz2.added_at, xz2.ready_at, xz2.first_message_at) == (10.0, 15.0, 12.0)
    assert xz2.sysex == {"F0 00 40 05 00 00": 1}
    assert xz1.messages == 1 and xz1.gone_at == [40.0]  # the outgoing echo is not counted
    assert in3.messages == 0 and in3.clock_ticks > 1000


def test_clock_tempo_is_counted_over_the_run_and_a_different_tempo_is_flagged(tmp_path):
    dataset = read_dataset(_recording(tmp_path))
    tempos = {run.port: round(run.tempo, 1) for run in dataset.clocks}
    assert tempos == {"MIDI4x4 Midi In 3": 160.0, "MIDI4x4 Midi In 2": 120.0}
    assert [run.port for run in dataset.off_tempo()] == ["MIDI4x4 Midi In 2"]
    warning = live_dataset.off_tempo_lines(dataset)
    assert warning == ["⚠ MIDI4x4 Midi In 2 runs at 120.0 BPM, not at the tempo of MIDI4x4 Midi In 3 (160.0 BPM)."]


def test_double_or_half_tempo_is_not_a_warning_and_a_pause_splits_runs():
    base = ClockRun("a", 0.0, 60.0, 24 * 160 + 1)
    half = ClockRun("b", 0.0, 60.0, 24 * 80 + 1)
    dataset = live_dataset.LiveDataset(clocks=[base, half])
    assert dataset.off_tempo() == []
    times = [n * 0.01 for n in range(100)] + [10 + n * 0.01 for n in range(100)]
    assert [run.ticks for run in clock_runs("a", times)] == [100, 100]
    assert clock_runs("a", [0.0, 0.1]) == []  # too short for a tempo


def test_the_dataset_folder_holds_the_set_the_scenes_and_the_analysis(tmp_path):
    path = _recording(tmp_path)
    sync = tmp_path / "Sync"
    sync.mkdir()
    (sync / "ddj-xp2.setup-1-0.json").write_text("{}", encoding="utf-8")
    dataset = read_dataset(path)
    text = report("live-20261216-130931", dataset, analyse(load_set(path)), scene="Setup 1.0")
    assert "## Machines, in the order they appeared" in text and "| XDJ-XZ (2) | 0:10.0 | 0:15.0 |" in text
    assert "Sync scene: Setup 1.0" in text and "⚠ MIDI4x4 Midi In 2" in text
    folder = create_dataset(path, tmp_path / "Datasets", text, sync_folder=sync, scene="Setup 1.0")
    names = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
    assert names == [
        "Sync/ddj-xp2.setup-1-0.json",
        "analysis.md",
        "dataset.json",
        "live-20261216-130931.events.jsonl",
        "live-20261216-130931.jsonl",
        "live-20261216-130931.manifest.json",
    ]
    info = json.loads((folder / "dataset.json").read_text(encoding="utf-8"))
    assert info["scene"] == "Setup 1.0" and info["recording"] == path.name
    assert path.is_file()  # the recording is copied, never moved


def test_the_analysis_window_shows_machines_clocks_and_saves_the_dataset(tmp_path):
    view = LiveMonitorView()
    view.active_scene_provider = lambda: "Setup 1.0"
    dialog = view.analyse_set(_recording(tmp_path))
    assert isinstance(dialog, SetAnalysisDialog)
    titles = [dialog.tabs.tabText(i) for i in range(dialog.tabs.count())]
    assert titles[:2] == ["Machines", "Clocks"]
    assert dialog.machines_table.rowCount() == 4 and dialog.clocks_table.rowCount() == 2
    assert not dialog.tempo_warning.isHidden() and "120.0 BPM" in dialog.tempo_warning.text()
    folder = dialog.save()
    assert folder == user_paths.subfolder(user_paths.DATASETS) / "live-20261216-130931"
    assert (folder / "analysis.md").is_file() and "Dataset saved in" in dialog.dataset_label.text()
    dialog.close()


def test_a_stopped_recording_offers_its_analysis_and_power_on_analyses_the_one_going_on(tmp_path, monkeypatch):
    view = LiveMonitorView()
    assert view.analyse_last_button.isHidden()
    opened = []
    monkeypatch.setattr(view, "analyse_set", lambda path: opened.append(path))
    view.last_recording = tmp_path / "live-1.jsonl"
    view.analyse_last()
    assert opened == [tmp_path / "live-1.jsonl"]
    calls = []
    dialog = PowerOnDialog(analyse=lambda: calls.append(1))
    dialog.analyse_button.click()
    assert calls == [1]
    dialog.close()
    assert PowerOnDialog().analyse_button is None


def test_new_ports_are_looked_for_faster_while_machines_power_on():
    from djmidi.gui.live_monitor import PORT_CHECK_MS

    view = LiveMonitorView()
    view.set_port_check_interval(100)
    assert view._ports_timer.interval() == 100
    view.set_port_check_interval(None)
    assert view._ports_timer.interval() == PORT_CHECK_MS
