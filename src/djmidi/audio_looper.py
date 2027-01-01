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
import wave
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

RATE = 48_000
CHANNELS = 2
BEATS_PER_BAR = 4
MAX_SECONDS = 120  # a longer loop is cut (two minutes of stereo floats = 46 MB a layer)
MAX_LAYERS = 16
SNAP_FRAMES = 3_840  # 80 ms off the clock: put back in place at once (a tempo jump, Play after Stop)
NUDGE_FRAMES = 240  # 5 ms off: put back in place where the loop starts again (no jump heard mid-loop)
DRIFT_SMOOTHING = 0.2  # each measure weighs this much: the output's 10 ms blocks make single measures jitter
MIN_RATE, MAX_RATE = 0.5, 2.0  # how far the loop follows a tempo change (half to double speed)
LOOPS_FOLDER = "Loops"  # in the workspace's Sounds folder: the loops saved as samples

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
        self.tempo = 0.0  # BPM it was recorded at (0 = unknown)
        self.bars = 0
        self.anchor: float | None = None  # the clock's beat where the loop starts (a bar line), None = not yet
        self._drift: float | None = None  # how far ahead of the clock the loop plays, in frames (smoothed)
        self._hold = 0  # frames of silence before the loop starts again (it was ahead)
        self._wait = 0  # frames left before the recording starts (WAITING)
        self._take: np.ndarray | None = None
        self._take_left = 0  # frames the take still records
        self._mix: np.ndarray | None = None  # the layers summed, rebuilt when they change
        self.rate = 1.0  # how fast the loop plays: the clock's tempo over the tempo it was recorded at

    # -- what the DJ does --------------------------------------------------------
    def record(self, length: int, wait: int = 0, tempo: float = 0.0, bars: int = 0, anchor: float | None = None) -> None:
        """A new loop of `length` frames, recorded after `wait` frames (the next bar): the old one goes.
        `tempo` and `bars`: what it was made at, for its name when saved and to follow the clock (0 = unknown);
        `anchor`: the clock's beat where it starts (None: taken from the clock when it first follows one)."""
        self.clear()
        self.rate = 1.0  # made at the tempo now
        self.tempo, self.bars, self.anchor = tempo, bars, anchor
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
            self.position, self._hold, self._drift = 0, 0, None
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
        self.length = self.position = self._wait = self._take_left = self._hold = 0
        self.anchor = self._drift = None
        self.layers = []
        self._take = self._mix = None

    def press(self, length: int, wait: int = 0, tempo: float = 0.0, bars: int = 0, anchor: float | None = None) -> str:
        """The looper's one button: record when empty, a layer while it plays, end the layer, play when
        stopped. The state after it."""
        if self.state == EMPTY:
            self.record(length, wait, tempo, bars, anchor)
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

    # -- in time with the clock --------------------------------------------------
    def sync(self, beat: float) -> None:
        """The clock is at `beat` now: measure how far the loop is from where the clock says it should be.
        Slightly off, it is put back where it starts again; far off (a tempo jump, Play after Stop), at once.
        A loop made without a clock takes the clock's bar where it plays now as its start."""
        if self.state not in (PLAYING, LAYERING) or self.bars <= 0 or not self.length:
            return
        beats = self.bars * BEATS_PER_BAR
        if self.anchor is None:
            self.anchor = beat - self.position / self.length * beats
            return
        expected = ((beat - self.anchor) % beats) / beats * self.length
        error = (self.position - expected + self.length / 2) % self.length - self.length / 2
        self._drift = error if self._drift is None else self._drift + DRIFT_SMOOTHING * (error - self._drift)
        if abs(self._drift) >= SNAP_FRAMES:
            self.position, self._hold, self._drift = int(expected) % self.length, 0, None

    def follow(self, tempo: float) -> None:
        """The clock's tempo now: the loop plays that much faster or slower, like a record (its pitch moves
        with it), so it stays on the beat after a tempo change. A loop of unknown tempo keeps its speed."""
        if self.tempo > 0 and tempo > 0:
            self.rate = min(MAX_RATE, max(MIN_RATE, tempo / self.tempo))
        else:
            self.rate = 1.0

    def drift_ms(self) -> float:
        """How far ahead of the clock the loop plays (negative: behind), in ms; 0 when unknown."""
        return (self._drift or 0.0) * 1000 / RATE

    def _start_again(self) -> None:
        """The loop comes round: a small drift is put right here (wait if ahead, skip if behind)."""
        drift, self._drift = self._drift, None
        if drift is None or abs(drift) < NUDGE_FRAMES:
            return
        if drift > 0:
            self._hold = int(drift)
        else:
            self.position = min(int(-drift), self.length - 1)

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
                if self._hold > 0:  # ahead of the clock: a moment of silence before it starts again
                    step = min(frames - done, self._hold)
                    self._hold -= step
                    done += step
                    continue
                if abs(self.rate - 1.0) > 1e-6:
                    done += self._play_at_rate(played, out, done, frames - done)
                    continue
                self.position = int(self.position)  # back at its own speed: whole frames again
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
                if self.position == 0:
                    self._start_again()
                continue
            break  # EMPTY / STOPPED: silence
        return out

    def _play_at_rate(self, played: np.ndarray, out: np.ndarray, done: int, frames: int) -> int:
        """Play up to `frames` output frames at `rate` (read between frames, linearly), up to where the loop
        comes round; a layer being taken is written back in the loop's own frames. Returns the frames done."""
        rate, length, start = self.rate, self.length, float(self.position)
        step = min(frames, max(1, math.ceil((length - start) / rate)))
        reads = start + rate * np.arange(step)
        low = np.floor(reads).astype(np.int64)
        frac = (reads - low)[:, None].astype(np.float32)
        mix = self._mixed()
        out[done : done + step] = (mix[low % length] * (1 - frac) + mix[(low + 1) % length] * frac) * self.volume
        end = start + rate * step
        if self.state == LAYERING and self._take is not None:
            first, last = math.ceil(start), min(length, math.ceil(end))
            if last > first:
                frames_in = np.arange(first, last)
                at = np.clip((frames_in - start) / rate, 0, step - 1)  # where each loop frame falls in the block
                below = np.floor(at).astype(np.int64)
                above = np.minimum(below + 1, step - 1)
                weight = (at - below)[:, None].astype(np.float32)
                block = played[done : done + step]
                self._take[first:last] += block[below] * (1 - weight) + block[above] * weight
                self._take_left -= last - first
                if self._take_left <= 0:
                    self._keep_take()
                    self.state = PLAYING
        if end >= length - 1e-9:
            self.position = end - length if end - length < length else 0.0
            self._start_again()
        else:
            self.position = end
        return step

    def audio(self) -> np.ndarray | None:
        """The loop as it sounds (every layer; a layer being taken is left out), never past full scale; None
        without a loop."""
        if not self.layers:
            return None
        mix = self._mixed().copy()
        peak = float(np.max(np.abs(mix))) if len(mix) else 0.0
        return mix / peak if peak > 1.0 else mix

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


def file_name(tempo: float, bars: int, when: datetime) -> str:
    """ "Loop 124 bpm 2 bars 2027-01-01 14-05-09.wav": the tempo in the name, so the sample library reads it."""
    parts = ["Loop"]
    if tempo > 0:
        parts.append(f"{round(tempo, 1):g} bpm")
    if bars > 0:
        parts.append(f"{bars} bar" if bars == 1 else f"{bars} bars")
    parts.append(when.strftime("%Y-%m-%d %H-%M-%S"))
    return " ".join(parts) + ".wav"


def save(looper: Looper, folder: Path, when: datetime | None = None) -> Path | None:
    """The loop written as a 16-bit stereo WAV in `folder` (made when missing), under a name of its own (never
    over another file); None without a loop."""
    audio = looper.audio()
    if audio is None:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    name = file_name(looper.tempo, looper.bars, when or datetime.now(UTC).astimezone())
    path = folder / name
    count = 2
    while path.exists():
        path = folder / f"{Path(name).stem} ({count}).wav"
        count += 1
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")
    temp = path.with_suffix(".tmp")
    with wave.open(str(temp), "wb") as out:
        out.setnchannels(CHANNELS)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm.tobytes())
    temp.replace(path)
    return path
