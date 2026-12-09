"""The click on the beat: where the clicks fall, the accent, the sync pulse, no double click."""

import numpy as np

from djmidi.ableton_link import LinkState
from djmidi.click_track import CLICK, PULSE, ClickTrack, stereo

RATE = 48_000


class _Steady:
    def __init__(self, tempo=120.0):
        self.tempo = tempo

    def state_at(self, now):
        return LinkState(self.tempo, now * self.tempo / 60.0, False)


def _onsets(samples):
    loud = np.flatnonzero(np.abs(samples) > 0.05)
    return [int(i) for n, i in enumerate(loud) if n == 0 or i - loud[n - 1] > 100]


def test_clicks_fall_on_the_beats_block_after_block():
    track = ClickTrack(_Steady(120.0), RATE)
    blocks = [track.render(i * 0.01, 480) for i in range(200)]  # 2 s in 10 ms blocks
    onsets = _onsets(np.concatenate(blocks))
    assert len(onsets) == 4 and all(abs(o - e) <= 2 for o, e in zip(onsets, (0, 24_000, 48_000, 72_000), strict=True))  # 120 BPM: none doubled or lost
    assert track.clicks == 4


def test_the_first_beat_of_a_bar_is_accented_and_the_pulse_counts_steps():
    track = ClickTrack(_Steady(120.0), RATE)
    audio = track.render(0.0, RATE * 2)
    spectrum = lambda start: np.abs(np.fft.rfft(audio[start : start + 480]))
    peak = lambda start: int(np.argmax(spectrum(start))) * RATE / 480
    assert peak(0) == 2000 and peak(24_000) == 1000  # the 1 is higher
    pulses = ClickTrack(_Steady(120.0), RATE, pulses_per_beat=2, sound=PULSE)
    out = pulses.render(0.0, RATE)
    assert _onsets(out) == [0, 12_000, 24_000, 36_000] and out.max() <= 1.0 and out.min() >= 0.0
    assert stereo(out).shape == (RATE, 2)


def test_offset_and_silence_until_the_source_is_ready():
    late = ClickTrack(_Steady(120.0), RATE, offset_ms=20.0)  # the sound reaches the ear 20 ms late
    assert abs(_onsets(late.render(0.0, RATE))[0] - (24_000 - 960)) <= 2  # so each click goes out 20 ms earlier
    quiet = ClickTrack(_Steady(), RATE, sound=CLICK)
    assert not quiet.render(0.0, RATE, ready=False).any()
