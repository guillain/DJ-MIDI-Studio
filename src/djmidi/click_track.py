"""A click on the beat of a tempo source, as audio samples. Qt-free.

The source is any `ableton_link.LinkStateProvider` (Link, `tempo_source`'s sound,
taps or automatic choice): the click falls where the source puts its beats, so
it plays with the MIDI Clock sent from the same source.

Two sounds:

- ``CLICK``: a short tone to hear, higher on the first beat of a bar.
- ``PULSE``: a short square pulse, for gear with an analogue sync input that
  steps on pulses (set `pulses_per_beat` to what the gear expects).

`render(at, frames)` gives the block that will be heard from clock time `at`:
the caller knows when its samples reach the speaker (now + what is queued) and
`offset_ms` moves the clicks to make up for the rest of the way.
"""

from __future__ import annotations

from math import ceil

import numpy as np

from djmidi.ableton_link import BEATS_PER_BAR

CLICK = "click"
PULSE = "pulse"
SOUNDS = (CLICK, PULSE)
CLICK_MS = 12.0
PULSE_MS = 10.0
TONE_HZ, ACCENT_HZ = 1000.0, 2000.0


def _click(rate: int, accent: bool, sound: str, volume: float) -> np.ndarray:
    if sound == PULSE:
        return np.full(int(rate * PULSE_MS / 1000), volume, dtype=np.float32)
    count = int(rate * CLICK_MS / 1000)
    t = np.arange(count) / rate
    tone = np.sin(2 * np.pi * (ACCENT_HZ if accent else TONE_HZ) * t) * np.exp(-t * 400.0)
    return (tone * volume).astype(np.float32)


class ClickTrack:
    def __init__(
        self,
        provider,
        sample_rate: int,
        *,
        pulses_per_beat: int = 1,
        sound: str = CLICK,
        volume: float = 0.8,
        offset_ms: float = 0.0,
    ) -> None:
        if sound not in SOUNDS:
            raise ValueError(f"unknown click sound {sound!r}")
        self.provider = provider
        self.rate = sample_rate
        self.pulses_per_beat = max(1, int(pulses_per_beat))
        self.sound = sound
        self.volume = volume
        self.offset_ms = offset_ms
        self._tail = np.zeros(0, dtype=np.float32)  # the end of a click cut by the last block
        self.clicks = 0
        self._last_pulse: int | None = None  # never the same pulse twice when blocks overlap a little

    def render(self, at: float, frames: int, *, ready: bool = True) -> np.ndarray:
        """Mono float samples for `frames` frames heard from clock time `at`; silent when not `ready`."""
        out = np.zeros(frames, dtype=np.float32)
        carried = self._tail[:frames]
        out[: len(carried)] += carried
        self._tail = self._tail[frames:]
        if not ready or frames <= 0:
            return out
        # the block's first sample reaches the ear `offset_ms` later: render what is due then
        start = at + self.offset_ms / 1000.0
        state = self.provider.state_at(start)
        if state.tempo <= 0:
            return out
        pulse = ceil(state.beat * self.pulses_per_beat - 1e-9)
        if self._last_pulse is not None and pulse < self._last_pulse - 2 * self.pulses_per_beat:
            self._last_pulse = None  # the source started counting again (new taps, another source)
        if self._last_pulse is not None and pulse - 1 > self._last_pulse and pulse - 1 - self._last_pulse < 2:
            pulse -= 1  # due just before this block (the blocks left a small gap): played at its start
        while True:
            frame = round(((pulse / self.pulses_per_beat) - state.beat) * 60.0 / state.tempo * self.rate)
            if frame >= frames:
                break
            if self._last_pulse is None or pulse > self._last_pulse:
                frame = max(0, frame)
                accent = pulse % (BEATS_PER_BAR * self.pulses_per_beat) == 0
                sample = _click(self.rate, accent, self.sound, self.volume)
                end = min(frames, frame + len(sample))
                out[frame:end] += sample[: end - frame]
                rest = sample[end - frame :]
                if len(rest):
                    tail = np.zeros(max(len(self._tail), len(rest)), dtype=np.float32)
                    tail[: len(self._tail)] += self._tail
                    tail[: len(rest)] += rest
                    self._tail = tail
                self.clicks += 1
                self._last_pulse = pulse
            pulse += 1
        return np.clip(out, -1.0, 1.0)


def stereo(mono: np.ndarray) -> np.ndarray:
    return np.repeat(mono[:, None], 2, axis=1)


__all__ = ["CLICK", "PULSE", "SOUNDS", "ClickTrack", "stereo"]
