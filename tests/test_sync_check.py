"""Sync console: a heard clock against the reference, a machine's beat against it, the verdicts."""

from types import SimpleNamespace

import numpy as np

from djmidi.ableton_link import LinkState
from djmidi.sync_check import CHECK, NONE, OFF, OK, ClockMeter, beat_offset_ms, verdict


def test_a_clock_on_the_reference_grid_reads_aligned_and_a_late_one_reads_late():
    meter = ClockMeter()
    tempo = 120.0
    tick = 60.0 / tempo / 24
    for n in range(96):
        at = n * tick + 0.004  # 4 ms late every tick
        meter.tick(at, reference_beat=at * tempo / 60.0, reference_tempo=tempo)
    reading = meter.reading()
    assert abs(reading.tempo - 120.0) < 0.01 and reading.jitter_ms < 0.01
    assert abs(reading.grid_ms - 4.0) < 0.1  # 4 ms after the grid
    assert verdict(tempo=reading.tempo, reference_tempo=tempo, offset_ms=reading.grid_ms, jitter_ms=reading.jitter_ms) == OK
    assert ClockMeter().reading() is None


def test_a_machines_beat_against_the_reference():
    assert abs(beat_offset_ms(9.98, 10.0, 120.0) - 10.0) < 1e-6  # heard 0.02 beat behind = 10 ms late
    assert abs(beat_offset_ms(10.02, 10.0, 120.0) + 10.0) < 1e-6
    assert abs(beat_offset_ms(3.0, 10.0, 120.0)) < 1e-6  # whole beats apart: same phase
    assert verdict(offset_ms=10.0) == CHECK and verdict(offset_ms=40.0) == OFF
    assert verdict(tempo=121.5, reference_tempo=120.0) == OFF and verdict() == NONE


def test_the_console_lists_reference_routes_heard_clocks_click_and_a_machine():
    from djmidi.gui.sync_console_dialog import SyncConsoleDialog

    clock = {"t": 0.0}

    class Reference:
        def state_at(self, at):
            return LinkState(120.0, at * 2.0, False)

    class Port:
        def __init__(self):
            self.pending = []

        def iter_pending(self):
            pending, self.pending = self.pending, []
            return iter(pending)

        def close(self):
            pass

    port = Port()

    class Backend:
        def inputs(self):
            return ["Electribe out"]

        def open_input(self, _name):
            return SimpleNamespace(read=lambda: np.zeros((0, 2), dtype=np.float32), close=lambda: None)

    route = SimpleNamespace(destination_port_ids=("MIDI4x4 Midi Out 1",), clock_active=lambda _now: True)
    dialog = SyncConsoleDialog(
        lambda: ("Automatic", Reference()),
        inputs=lambda: ["Drum machine"],
        open_input=lambda _name: port,
        routes=lambda: [route],
        click=lambda: "Headphones",
        audio_backend_factory=Backend,
        now=lambda: clock["t"],
    )
    for n in range(72):  # three beats of a clock exactly on the grid
        clock["t"] = n / 48.0
        port.pending.append(SimpleNamespace(type="clock"))
        dialog.poll()
    assert dialog.toggle_listening()
    dialog.poll()
    lines = dialog.lines()
    whats = [line[0] for line in lines]
    assert whats[0] == "Reference: Automatic" and "Clock sent to MIDI4x4 Midi Out 1" in whats
    heard = next(line for line in lines if line[0] == "Clock heard on Drum machine")
    assert heard[1] == "120.00" and heard[3] == OK
    assert "Click on Headphones" in whats and lines[-1][0] == "Machine's sound"
    dialog.refresh()
    assert dialog.table.rowCount() == len(lines)
    dialog.close()
