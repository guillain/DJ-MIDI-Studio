"""The audio looper: what the pads and the samplers play, recorded for a few bars and played again in a loop,
with takes layered on top.

`Looper` lives in the `Sampler` (`sampler.Sampler.looper`): each block the sampler mixes, it hands the
voices' stereo mix to `process`, which records it when a take runs and returns the loop to add to the output.
The loop's own sound is never recorded again (a layer holds only what was played over it), so a layer can be
taken away (`undo`) without touching the others.

Times are in frames of the sampler's output (`sampler.RATE`): the caller works out the loop's length from the
tempo (`frames_for`) and, when something keeps time, how long to wait for the next bar (`frames_to_bar`).
Qt-free.
"""

from __future__ import annotations

import math

import numpy as np

RATE = 48_000
CHANNELS = 2
BEATS_PER_BAR = 4
MAX_SECONDS = 120  # a longer loop is cut (two minutes of stereo floats = 46 MB a layer)
MAX_LAYERS = 16

EMPTY = "empty"  # nothing recorded
WAITING = "waiting"  # recording starts at the next bar
RECORDING = "recording"  # the first take: it sets the loop
PLAYING = "playing"
LAYERING = "layering"  # playing, and a new take goes on top
STOPPED = "stopped"  # recorded, not playing


def frames_for(bars: int, tempo: float, rate: int = RATE) -> int:
    """How many frames `bars` bars last at `tempo` BPM (capped at `MAX_SECONDS`)."""
    seconds = bars * BEATS_PER_BAR * 60.0 / max(tempo, 1.0)
    return max(1, min(round(seconds * rate), MAX_SECONDS * rate))


def frames_to_bar(beat: float, tempo: float, rate: int = RATE) -> int:
    """The frames from `beat` to the next bar line (0 on the line itself)."""
    into = beat % BEATS_PER_BAR
    if into < 1e-6 or BEATS_PER_BAR - into < 1e-6:
        return 0
    return round((BEATS_PER_BAR - into) * 60.0 / max(tempo, 1.0) * rate)


class Looper:
    def __init__(self) -> None:
        self.state = EMPTY
        self.length = 0  # frames of the loop (0 = none yet)
        self.position = 0  # where the loop plays now
        self.layers: list[np.ndarray] = []
        self.volume = 1.0
        self._wait = 0  # frames left before the recording starts (WAITING)
        self._take: np.ndarray | None = None
        self._take_left = 0  # frames the take still records
        self._mix: np.ndarray | None = None  # the layers summed, rebuilt when they change

    # -- what the DJ does --------------------------------------------------------
    def record(self, length: int, wait: int = 0) -> None:
        """A new loop of `length` frames, recorded after `wait` frames (the next bar): the old one goes."""
        self.clear()
        self.length = max(1, length)
        self._take = np.zeros((self.length, CHANNELS), dtype=np.float32)
        self._take_left = self.length
        self._wait = max(0, wait)
        self.state = WAITING if self._wait else RECORDING

    def layer(self) -> bool:
        """A new take over the loop, from where it plays now, for one whole turn. False without a loop."""
        if not self.layers:
            return False
        if self.state == STOPPED:
            self.position = 0
        self._take = np.zeros((self.length, CHANNELS), dtype=np.float32)
        self._take_left = self.length
        self.state = LAYERING
        return True

    def end_layer(self) -> None:
        """Stop the take that goes on top now: what it got is kept."""
        if self.state == LAYERING:
            self._keep_take()
            self.state = PLAYING

    def play(self) -> bool:
        if not self.layers:
            return False
        if self.state == STOPPED:
            self.position = 0
            self.state = PLAYING
        return True

    def stop(self) -> None:
        """The loop goes quiet (kept); a first take not finished is dropped, a layer keeps what it got."""
        if self.state in (WAITING, RECORDING):
            self.clear()
        elif self.state == LAYERING:
            self._keep_take()
            self.state = STOPPED
        elif self.state == PLAYING:
            self.state = STOPPED

    def undo(self) -> bool:
        """The last layer goes (the first take too: then the loop is empty). False when there was none."""
        if self.state == LAYERING:
            self._take = None
            self.state = PLAYING
            return True
        if not self.layers:
            return False
        self.layers.pop()
        self._mix = None
        if not self.layers:
            self.clear()
        return True

    def clear(self) -> None:
        self.state = EMPTY
        self.length = self.position = self._wait = self._take_left = 0
        self.layers = []
        self._take = self._mix = None

    def press(self, length: int, wait: int = 0) -> str:
        """The looper's one button: record when empty, a layer while it plays, end the layer, play when
        stopped. The state after it."""
        if self.state == EMPTY:
            self.record(length, wait)
        elif self.state in (WAITING, RECORDING):
            self.stop()
        elif self.state == PLAYING:
            self.layer()
        elif self.state == LAYERING:
            self.end_layer()
        elif self.state == STOPPED:
            self.play()
        return self.state

    # -- what it shows -----------------------------------------------------------
    def active(self) -> bool:
        """It needs the output running: it waits, records or plays."""
        return self.state not in (EMPTY, STOPPED)

    def progress(self) -> float:
        """How far through the loop (or the first take) it is, 0..1."""
        if not self.length:
            return 0.0
        if self.state == RECORDING:
            return 1 - self._take_left / self.length
        return self.position / self.length

    def seconds(self, rate: int = RATE) -> float:
        return self.length / rate

    # -- each block of the output ------------------------------------------------
    def process(self, played: np.ndarray) -> np.ndarray:
        """`played`: the voices' stereo mix of this block. Returns the loop's sound for the same frames."""
        frames = len(played)
        out = np.zeros((frames, CHANNELS), dtype=np.float32)
        done = 0
        while done < frames:
            if self.state == WAITING:
                step = min(frames - done, self._wait)
                self._wait -= step
                done += step
                if self._wait <= 0:
                    self.state = RECORDING
                continue
            if self.state == RECORDING:
                assert self._take is not None
                step = min(frames - done, self._take_left)
                start = self.length - self._take_left
                self._take[start : start + step] = played[done : done + step]
                self._take_left -= step
                done += step
                if self._take_left <= 0:
                    self._keep_take()
                    self.position = 0
                    self.state = PLAYING
                continue
            if self.state in (PLAYING, LAYERING):
                step = min(frames - done, self.length - self.position)
                mix = self._mixed()
                out[done : done + step] = mix[self.position : self.position + step] * self.volume
                if self.state == LAYERING and self._take is not None:
                    self._take[self.position : self.position + step] += played[done : done + step]
                    self._take_left -= step
                    if self._take_left <= 0:
                        self._keep_take()
                        self.state = PLAYING
                self.position = (self.position + step) % self.length
                done += step
                continue
            break  # EMPTY / STOPPED: silence
        return out

    def _keep_take(self) -> None:
        if self._take is not None:
            self.layers.append(self._take)
            if len(self.layers) > MAX_LAYERS:  # the oldest layers melt into the first
                first = self.layers.pop(0)
                self.layers[0] = self.layers[0] + first
            self._mix = None
        self._take = None
        self._take_left = 0

    def _mixed(self) -> np.ndarray:
        if self._mix is None:
            self._mix = np.sum(self.layers, axis=0, dtype=np.float32) if self.layers else np.zeros(
                (self.length, CHANNELS), dtype=np.float32
            )
        return self._mix


def bars_of_run(run_bars: float) -> int:
    """The loop length that fits a sampler's run: whole bars, at least one."""
    return max(1, math.ceil(run_bars - 1e-9))
