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
    assert "## Machines, in the order they appeared" in text and "| XDJ-XZ (2) | — | 0:10.0 | 0:15.0 |" in text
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


SYSTEM_LOG = """\
2026-12-16 13:09:53.104 Df kernel[0:147ca6e] (IOUSBHostFamily) AppleUSB20HubPort@02141100: AppleUSBHostPort::enumerateDeviceComplete_block_invoke: enumerated 0x2b73/002d/0116 (XDJ-XZ (2) / 6) at 480 Mbps
2026-12-16 13:09:53.300 I  MIDIServer[1425:3334] [com.apple.coremidi:usbmdm] something else
2026-12-16 13:12:06.976 Df kernel[0:1] (IOUSBHostFamily) AppleUSB20HubPort@02142000: AppleUSBHostPort::enumerateDeviceComplete_block_invoke: enumerated 0x1acc/1a0b/0100 (MIDI4x4 / 7) at 12 Mbps
2026-12-16 13:20:00.000 Df kernel[0:2] (IOUSBHostFamily) AppleUSB20HubPort@02141200: AppleUSBHostPort::terminateDevice: destroying 0x2b73/002c/0126 (XDJ-XZ (1)): port is powering off
"""


def test_the_system_log_says_when_macos_saw_each_usb_device(tmp_path):
    from datetime import datetime

    from djmidi import system_usb_log

    events = system_usb_log.parse(SYSTEM_LOG.splitlines())
    assert [(e.plugged, e.name, e.vendor, e.product, e.detail) for e in events] == [
        (True, "XDJ-XZ (2)", "2b73", "002d", "480 Mbps"),
        (True, "MIDI4x4", "1acc", "1a0b", "12 Mbps"),
        (False, "XDJ-XZ (1)", "2b73", "002c", "port is powering off"),
    ]
    assert system_usb_log.matches_port(events[1], "MIDI4x4 Midi In 3")
    assert not system_usb_log.matches_port(events[0], "XDJ-XZ (1)")
    assert not system_usb_log.available("linux")

    path = _recording(tmp_path)
    started = datetime(2026, 12, 16, 13, 9, 43).astimezone().timestamp()  # XZ (2) USB at 10.104 s
    (tmp_path / "live-20261216-130931.manifest.json").write_text(
        json.dumps({"started": started, "wall_offset": started - 100.0}), encoding="utf-8"
    )
    (tmp_path / "live-20261216-130931.system.log").write_text(SYSTEM_LOG, encoding="utf-8")
    dataset = read_dataset(path)
    xz2 = dataset.machines[0]
    assert xz2.port == "XDJ-XZ (2)" and round(xz2.usb_at, 3) == 10.104
    assert dataset.machines[2].usb_at is not None  # MIDI4x4 Midi In 3, by the device's name
    assert len(dataset.usb) == 3 and "## USB devices seen by macOS" in report("x", dataset)
    dialog = SetAnalysisDialog(analyse(load_set(path)), path, dataset=dataset)
    assert "USB" in [dialog.tabs.tabText(i) for i in range(dialog.tabs.count())]
    assert dialog.usb_table.item(0, 2).text() == "XDJ-XZ (2)"
    dialog.close()
    folder = create_dataset(path, tmp_path / "Datasets", "text")
    assert (folder / "live-20261216-130931.system.log").is_file()


def test_the_system_log_is_captured_only_when_asked(tmp_path, monkeypatch):
    view = LiveMonitorView()
    started = []

    class _Process:  # a plain child process (no QProcess: it crashed Qt when the app was stopped)
        def __init__(self, command, **_kwargs):
            started.append(command)
            self.stopped = False

        def terminate(self):
            self.stopped = True

        def wait(self, _timeout):
            return 0

    monkeypatch.setattr("djmidi.gui.live_monitor.subprocess.Popen", _Process)
    view._start_system_log(tmp_path / "live-1.jsonl")
    assert started == [] and view._system_log is None  # tests and docs: off
    view.capture_system_log = True
    monkeypatch.setattr("djmidi.system_usb_log.available", lambda: True)
    view._start_system_log(tmp_path / "live-1.jsonl")
    assert started and started[0][1] == "stream"
    process = view._system_log
    view._stop_system_log()
    assert process.stopped
    assert view._system_log is None


LOST_LOG = """\
2026-12-16 13:09:00.000 Df kernel[0:1] (IOUSBHostFamily) AppleUSB20HubPort@1: AppleUSBHostPort::terminateDevice: destroying 0x0bda/5411/0101 (USB2.0 Hub): reset API call
2026-12-16 13:10:23.500 Df kernel[0:2] (IOUSBHostFamily) AppleUSB20HubPort@2: AppleUSBHostPort::terminateDevice: destroying 0x2b73/002c/0126 (XDJ-XZ (1)): hardware connection lost
2026-12-16 13:11:00.000 Df kernel[0:3] (IOUSBHostFamily) AppleUSB20HubPort@1: AppleUSBHostPort::terminateDevice: destroying 0x0bda/5411/0101 (USB2.0 Hub): hardware connection lost
2026-12-16 13:11:00.100 Df kernel[0:4] (IOUSBHostFamily) AppleUSB20HubPort@3: AppleUSBHostPort::terminateDevice: destroying 0x1acc/1a0b/0100 (MIDI4x4): upstream hub is terminating
"""


def test_machines_lost_during_the_set_are_flagged_first_with_the_reason_macos_gave(tmp_path):
    from datetime import datetime

    path = _recording(tmp_path)
    plain = live_dataset.warning_lines(read_dataset(path))
    assert plain[0] == "⚠ XDJ-XZ (1) went away at 0:40.0."
    assert "BPM" in plain[1]

    started = datetime(2026, 12, 16, 13, 9, 43).astimezone().timestamp()
    (tmp_path / "live-20261216-130931.manifest.json").write_text(
        json.dumps({"started": started, "wall_offset": started - 100.0}), encoding="utf-8"
    )
    (tmp_path / "live-20261216-130931.system.log").write_text(LOST_LOG, encoding="utf-8")
    dataset = read_dataset(path)
    lost = live_dataset.lost_lines(dataset)
    assert lost == [  # the hub reset before the recording is setting up, not a loss
        "⚠ XDJ-XZ (1) went away at 0:40.0 (macOS: hardware connection lost).",
        "⚠ macOS lost 2 USB devices at 1:17.0 (hardware connection lost): USB2.0 Hub, MIDI4x4.",
    ]
    text = report("x", dataset)
    assert text.index("## To check") < text.index("## Machines")
    dialog = SetAnalysisDialog(analyse(load_set(path)), path, dataset=dataset)
    assert not dialog.tempo_warning.isHidden() and "went away" in dialog.tempo_warning.text()
    dialog.close()


def test_inputs_lost_together_make_one_line_and_quick_returns_or_the_end_of_the_set_are_said(tmp_path):
    """The 2026-12-18 set: at the end every input went away at once, IAC buses back 0.05 s later."""
    from djmidi.live_dataset import LiveDataset, MachineStart

    dataset = LiveDataset(
        machines=[
            MachineStart("XDJ-XZ (1)", gone_at=[600.0]),
            MachineStart("IAC Driver Bus 1", gone_at=[1000.0], back_at=[1000.05]),
            MachineStart("DDJ-XP2", gone_at=[1000.0]),
            MachineStart("CMD LC-1", gone_at=[1001.5]),
        ],
        end=1010.0,
    )
    assert live_dataset.lost_lines(dataset) == [
        "⚠ XDJ-XZ (1) went away at 10:00.0.",
        (
            "⚠ 2 MIDI inputs went away together at 16:40.0: DDJ-XP2, CMD LC-1."
            " At the end of the set: probably the machines being switched off."
        ),
    ]

    path = _recording(tmp_path)  # XDJ-XZ (1) goes away at 0:40
    events = tmp_path / "live-20261216-130931.events.jsonl"
    events.write_text(events.read_text() + json.dumps({"t": 140.3, "kind": "port_added", "port": "XDJ-XZ (1)"}) + "\n")
    (tmp_path / "live-20261216-130931.manifest.json").write_text(
        json.dumps({"started": 1100.0, "wall_offset": 1000.0, "stopped": 1190.0}), encoding="utf-8"
    )
    dataset = read_dataset(path)
    assert dataset.end == 90.0
    assert live_dataset.lost_lines(dataset) == []  # back 0.3 s later: macOS refreshing its list


def test_a_machine_lost_while_recording_is_said_at_once_over_every_app(tmp_path, monkeypatch):
    from djmidi.gui import live_monitor as live_monitor_mod
    from djmidi.gui.main_window import MainWindow
    from djmidi.session_recorder import SessionRecorder

    class Inputs:
        raw_sink = None

        def __init__(self):
            self.input_names = ["XDJ-XZ (1)", "DDJ-XP2"]

        def open_input(self, name):
            self.input_names.append(name)

        def close_input(self, name):
            self.input_names.remove(name)

    window = MainWindow()
    view = window.live_monitor_view
    view._monitor = Inputs()
    view._recorder = SessionRecorder(tmp_path)
    view._recorder.start({})
    monkeypatch.setattr(live_monitor_mod, "list_input_ports", lambda: ["DDJ-XP2"])
    view._open_new_inputs()
    assert view.machine_alert == "⚠ XDJ-XZ (1) disconnected: check the cable"
    toast = window._deck_alert_toast
    assert toast is not None and toast.isVisible() and toast.label.text() == view.machine_alert
    assert "⚠ XDJ-XZ (1) disconnected at" in view._recording_label.text()
    assert view._machine_alert_timer.isActive()  # the big window goes after a while, the line stays

    monkeypatch.setattr(live_monitor_mod, "list_input_ports", lambda: ["DDJ-XP2", "XDJ-XZ (1)"])
    view._open_new_inputs()  # plugged back in
    assert view.machine_alert == "" and not toast.isVisible()
    assert "disconnected" not in view._recording_label.text()

    view.power_on = object()  # while machines power on, a port going away is expected
    monkeypatch.setattr(live_monitor_mod, "list_input_ports", lambda: ["DDJ-XP2"])
    view._open_new_inputs()
    assert view.machine_alert == "" and view.lost_inputs == {}
    view.power_on = None
    view.stop_recording()
    window.close()


def test_the_stretches_with_controllers_on_different_decks_are_counted(tmp_path):
    """2026-12-20 set: the XDJ-XZ and the DDJ-XP2 apart 5 times; the analysis now says when and how long."""
    path = tmp_path / "live-20261220-174713.jsonl"
    _lines(path, [{"t": 100.0, "port": "XDJ-XZ (1)", "dir": "in", "ch": 1, "type": "Note On", "d1": 1, "d2": 127}])
    (tmp_path / "live-20261220-174713.manifest.json").write_text(
        json.dumps({"started": 1100.0, "wall_offset": 1000.0, "stopped": 1400.0}), encoding="utf-8"
    )
    first = "⚠ XDJ-XZ on deck 3 · DDJ-XP2 too?\n→ switch DDJ-XP2 to deck 3"
    second = "⚠ DDJ-XP2 on deck 1 · XDJ-XZ on deck 3\n→ switch XDJ-XZ to deck 1"
    _lines(tmp_path / "live-20261220-174713.events.jsonl", [
        {"t": 160.0, "kind": "deck_alert", "text": first},
        {"t": 190.0, "kind": "deck_alert", "text": second},  # another disagreement right after
        {"t": 220.0, "kind": "deck_alert", "text": ""},
        {"t": 340.0, "kind": "deck_alert", "text": first},  # till the end of the set (400)
    ])
    dataset = read_dataset(path)
    assert [(a.start, a.end) for a in dataset.decks_apart] == [(60.0, 90.0), (90.0, 120.0), (240.0, None)]
    assert live_dataset.decks_row(dataset.decks_apart[2], dataset.end) == [
        "4:00.0", "till the end", "1:00.0", "⚠ XDJ-XZ on deck 3 · DDJ-XP2 too? → switch DDJ-XP2 to deck 3"
    ]
    text = report("set", dataset)
    assert "## Controllers on different decks" in text and "3 time(s), 2.0 min in all" in text
    dialog = SetAnalysisDialog(analyse(load_set(path)), path, dataset=dataset)
    assert dialog.decks_table is not None and dialog.decks_table.rowCount() == 3
