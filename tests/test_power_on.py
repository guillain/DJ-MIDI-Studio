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
    wake = gui_app.install_quit_on_signals(window)
    assert set(handlers) == {signal.SIGTERM, signal.SIGINT} and wake.isActive()
    handlers[signal.SIGTERM](signal.SIGTERM, None)
    assert not window.isVisible()
    wake.stop()
