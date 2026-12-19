"""How long a pad press takes to become sound, as far as the app can tell."""

from __future__ import annotations

import numpy as np

from djmidi import pad_latency
from djmidi.gui.sampler_output import SamplerOutput
from djmidi.pad_latency import Delay
from djmidi.plugins import PluginPreferences
from djmidi.sampler import PadSound


def test_typical_is_half_a_read_plus_the_card_and_worst_adds_the_opening():
    delay = Delay(poll_ms=10, open_ms=20, first_ms=8)
    assert delay.typical_ms == 13 and delay.worst_ms == 38


def test_the_verdict_and_the_sentence_follow_the_typical_delay():
    assert Delay(10, 20, 8).verdict() == "great"
    assert Delay(30, 20, 15).verdict() == "ok"  # 30 ms
    assert Delay(30, 20, 40).verdict() == "slow"
    assert "About 13 ms" in Delay(10, 20, 8).text() and "38 ms at worst" in Delay(10, 20, 8).text()
    assert "audio interface" in Delay(30, 20, 40).text()


class _Output:
    def __init__(self):
        self.written, self._ticks = [], 0

    def free_frames(self):
        return 480

    def queued_frames(self):
        return 0

    def write(self, samples):
        self.written.append(samples)

    def consumed(self):
        self._ticks += 1
        return self._ticks > 2

    def close(self):
        pass


class _Backend:
    unavailable = None

    def __init__(self, fail=False):
        self.fail = fail

    def outputs(self):
        return ["Out"]

    def open_output(self, name):
        if self.fail:
            raise RuntimeError("busy")
        return _Output()


def test_measuring_opens_the_output_afresh_and_gives_a_delay():
    service = SamplerOutput(lambda: _Backend())
    delay = service.measure_delay()
    assert isinstance(delay, Delay) and delay.poll_ms == pad_latency.FAST_POLL_MS
    assert delay.open_ms >= 0 and delay.first_ms >= 0 and not service.is_open()


def test_a_card_that_cannot_open_gives_a_sentence():
    assert SamplerOutput(lambda: _Backend(fail=True)).measure_delay() == "busy"


def test_a_press_writes_its_first_block_at_once_not_at_the_next_tick():
    backend = _Backend()
    service = SamplerOutput(lambda: backend)
    service.sampler._loader = lambda _p: np.full((2000, 2), 0.5, dtype=np.float32)
    outputs = []
    original = backend.open_output
    backend.open_output = lambda name: outputs.append(original(name)) or outputs[-1]
    assert service.press("p", PadSound("a.wav")) is None
    assert len(outputs[0].written) == 1
    service.close()


def test_the_monitor_reads_faster_while_pads_carry_sounds(tmp_path):
    from djmidi.atelier import surface as model
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window.preferences = PluginPreferences()
    assert window.live_monitor_view._timer.interval() == pad_latency.POLL_MS
    surface = model.Surface("Mine")
    pad = surface.add("pad", 0, 0)
    pad.sound = PadSound("kick.wav")
    model.save(surface, window.surface_designer.directory())
    window._pad_sound_map = None
    window._pad_sound_map_now()
    assert window.live_monitor_view._timer.interval() == pad_latency.FAST_POLL_MS
    window.close()
