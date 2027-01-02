"""Tests → Machines Power-On: each machine listened to as it starts."""

from djmidi.power_on import (
    QUIET_S,
    SILENT_START_S,
    PowerOnSession,
    is_machine_port,
    machine_of,
)


def test_ports_of_one_machine_and_virtual_buses():
    assert machine_of("XDJ-XZ (2)") == machine_of("XDJ-XZ (1)") == "XDJ-XZ"
    assert machine_of("DDJ-XP2") == "DDJ-XP2"
    assert not is_machine_port("IAC Driver Bus 1") and is_machine_port("MIDI4x4 Midi In 1")


def test_a_machine_settles_after_a_quiet_spell():
    session = PowerOnSession()
    assert session.port_seen("IAC Driver Bus 1", 0.0) is None
    session.port_seen("XDJ-XZ (2)", 10.0)
    session.port_seen("XDJ-XZ (1)", 10.2)
    session.feed("XDJ-XZ (1)", "sysex", [0xF0, 0x00, 0x40, 0x05, 0x00, 0x01, 0x7F, 0xF7], 10.5)
    session.feed("XDJ-XZ (1)", "Control Change", None, 11.0)
    session.feed("DDJ-XP2", "Note On", None, 11.0)  # not switched on yet: ignored
    assert [m.machine for m in session.listening(12.0)] == ["XDJ-XZ"]
    assert session.newly_settled(11.0 + QUIET_S - 0.1) == []
    [xz] = session.newly_settled(11.0 + QUIET_S)
    assert session.newly_settled(20.0) == []  # once
    summary = xz.summary()
    assert summary["ports"] == ["XDJ-XZ (2)", "XDJ-XZ (1)"]
    assert summary["messages"] == 2 and summary["seconds"] == 1.0
    assert summary["sysex_headers"] == {"F0 00 40 05 00 01": 1}


def test_a_silent_machine_settles_later_and_a_late_port_listens_again():
    session = PowerOnSession()
    session.port_seen("XDJ-XZ (2)", 5.0)
    assert session.newly_settled(5.0 + QUIET_S) == []  # silent: maybe still opening ports
    session.port_seen("XDJ-XZ (1)", 15.0)  # 10 s later, as a real XDJ-XZ did
    assert session.newly_settled(5.0 + SILENT_START_S) == []
    [xz] = session.newly_settled(15.0 + SILENT_START_S)
    assert xz.messages == 0 and xz.ports == ["XDJ-XZ (2)", "XDJ-XZ (1)"]
    session.port_seen("XDJ-XZ (3)", 40.0)
    session.feed("XDJ-XZ (3)", "Note On", None, 40.5)
    assert session.newly_settled(40.5 + QUIET_S) == [xz]  # reported again, with its new port


def test_the_window_notes_each_machine_in_the_recording():
    from djmidi.gui.power_on_dialog import PowerOnDialog

    now = [0.0]
    notes = []
    dialog = PowerOnDialog(note=lambda kind, **data: notes.append((kind, data)), clock=lambda: now[0])
    assert "first machine" in dialog.next_step.text()
    dialog.session.port_seen("DDJ-XP2", 0.0)
    dialog.session.feed("DDJ-XP2", "Note On", None, 0.5)
    dialog.refresh()
    assert "Listening to DDJ-XP2" in dialog.next_step.text()
    now[0] = 3.6
    dialog.refresh()
    assert "next machine" in dialog.next_step.text()
    assert dialog.table.item(0, 2).text() == "1"
    dialog.close()
    assert [kind for kind, _ in notes] == ["power_on_start", "machine_ready", "power_on_end"]
    assert notes[1][1]["machine"] == "DDJ-XP2"


def test_main_window_feeds_the_live_monitor_into_the_window(monkeypatch):
    from djmidi.gui import main_window as mw

    window = mw.MainWindow()
    monkeypatch.setattr(window.live_monitor_view, "start_recording", lambda: None)
    dialog = window.open_power_on()
    assert window.live_monitor_view.power_on is dialog.session
    assert window.open_power_on() is dialog
    window.live_monitor_view._on_raw("DDJ-XP2", "in", "sysex", [0xF0, 0xF7], 1.0)  # not seen: ignored
    dialog.close()
    assert window.live_monitor_view.power_on is None


def test_a_kill_closes_the_window_as_a_click_would(monkeypatch):
    import signal

    from PySide6.QtWidgets import QWidget

    from djmidi.gui import app as gui_app

    handlers = {}
    monkeypatch.setattr(signal, "signal", lambda signum, handler: handlers.setdefault(signum, handler))
    window = QWidget()
    window.show()
    order = []
    window.closeEvent = lambda event: (order.append("close"), event.accept())
    wake = gui_app.install_quit_on_signals(window, before_close=lambda: order.append("filters off"))
    assert set(handlers) == {signal.SIGTERM, signal.SIGINT} and wake.isActive()
    exits = []
    monkeypatch.setattr(gui_app.os, "_exit", exits.append)
    monkeypatch.setattr(gui_app.logging, "shutdown", lambda: None)
    handlers[signal.SIGTERM](signal.SIGTERM, None)
    assert not window.isVisible()
    assert order == ["filters off", "close"]  # app-wide filters off before any widget is torn down (2026-12-29 crash)
    assert exits == [0]  # 2027-01-02: out at once, Qt's teardown after a kill crashed
    window.show()
    window.closeEvent = lambda event: event.ignore()
    handlers[signal.SIGTERM](signal.SIGTERM, None)
    assert window.isVisible() and exits == [0]  # a refused close keeps the app running
    wake.stop()


def test_app_wide_filters_come_off_once():
    from PySide6.QtCore import QObject
    from PySide6.QtWidgets import QApplication

    from djmidi.gui import app as gui_app

    app = QApplication.instance()
    event_filter = QObject()
    app.installEventFilter(event_filter)
    filters = [event_filter]
    gui_app.remove_app_filters(app, filters)
    assert filters == []
    gui_app.remove_app_filters(app, filters)  # twice (signal, then aboutToQuit) is harmless


# The maintainer's 2026-12-16 power-on, as the recording's events keep it (no power_on_end: the
# app quit with the window open).
DEC16 = [
    {"t": 0.0, "kind": "power_on_start"},
    {"t": 10.3, "kind": "port_added", "port": "XDJ-XZ (2)"},
    {"t": 20.0, "kind": "port_added", "port": "XDJ-XZ (1)"},
    {"t": 35.3, "kind": "machine_ready", "machine": "XDJ-XZ"},
    {"t": 54.0, "kind": "port_added", "port": "DDJ-XP2"},
    {"t": 69.2, "kind": "machine_ready", "machine": "DDJ-XP2"},
    {"t": 144.0, "kind": "port_added", "port": "MIDI4x4 Midi In 1"},
    {"t": 144.1, "kind": "port_added", "port": "MIDI4x4 Midi In 2"},
    {"t": 144.1, "kind": "port_added", "port": "IAC Driver Bus 1"},
    {"t": 159.2, "kind": "machine_ready", "machine": "MIDI4x4 Midi In 1"},
    {"t": 159.2, "kind": "machine_ready", "machine": "MIDI4x4 Midi In 2"},
]


def test_the_last_power_on_gives_the_order_machines_switched_on_together_in_one_step(tmp_path):
    import json

    from djmidi.power_on import last_power_on, power_on_steps, step_label

    steps = power_on_steps(DEC16)
    assert steps == [["XDJ-XZ"], ["DDJ-XP2"], ["MIDI4x4 Midi In 1", "MIDI4x4 Midi In 2"]]
    assert [step_label(step) for step in steps] == ["XDJ-XZ", "DDJ-XP2", "MIDI4x4 Midi In"]
    assert step_label(["XDJ-XZ", "EA-1"]) == "XDJ-XZ + EA-1"

    def events(name, rows):
        (tmp_path / f"{name}.events.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    events("live-20261216-130931", DEC16)
    events("live-20261217-200000", [{"t": 1.0, "kind": "port_added", "port": "DDJ-XP2"}])  # no power-on: skipped
    events("live-20261218-171155", [{"t": 0.0, "kind": "power_on_start"}])  # the one going on
    assert last_power_on(tmp_path, exclude=tmp_path / "live-20261218-171155.jsonl") == steps
    assert last_power_on(tmp_path / "missing") == []


def test_the_window_says_which_machine_to_turn_on_next_as_last_time():
    from djmidi.gui.power_on_dialog import PowerOnDialog

    now = [0.0]
    dialog = PowerOnDialog(clock=lambda: now[0], previous=[["XDJ-XZ"], ["DDJ-XP2"]])
    assert dialog.next_step.text() == "Turn on XDJ-XZ first, as last time."
    assert [dialog.table.item(row, 1).text() for row in range(2)] == ["○ to turn on", "○ to turn on"]
    dialog.session.port_seen("XDJ-XZ (1)", 0.0)
    now[0] = SILENT_START_S + 1
    dialog.refresh()
    assert dialog.next_step.text() == "✓ XDJ-XZ has started. Next, as last time: turn on DDJ-XP2."
    assert dialog.table.item(0, 1).text() == "✓ started" and dialog.table.rowCount() == 2
    dialog.session.port_seen("DDJ-XP2", now[0])
    now[0] += SILENT_START_S + 1
    dialog.refresh()
    assert "start the DJ software" in dialog.next_step.text()
    dialog.close()


def test_socket_notifiers_left_at_quit_are_turned_off_and_named():
    """2026-12-29: Qt delivered a socket event to a destroyed notifier when the app was stopped (segfault)."""
    from PySide6.QtCore import QProcess, QSocketNotifier
    from PySide6.QtWidgets import QApplication, QWidget

    from djmidi.gui import app as gui_app

    window = QWidget()
    process = QProcess(window)
    process.start("/bin/sleep", ["5"])
    assert process.waitForStarted()
    try:
        found = gui_app.quiet_socket_notifiers(QApplication.instance())
        assert any(name.startswith("QProcess fd") for name in found)
        assert not any(notifier.isEnabled() for notifier in window.findChildren(QSocketNotifier))
    finally:
        process.kill()
        process.waitForFinished(1000)
        window.deleteLater()
