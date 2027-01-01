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
GRAIN = 1_920  # 40 ms: the pieces the loop is cut in to change its speed and keep its pitch
HOP = GRAIN // 2  # a new piece every 20 ms, each fading in while the one before fades out
SEEK = 480  # each piece starts up to 10 ms off where the tempo puts it, where it joins the one before best
_WINDOW = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(GRAIN) / GRAIN)).astype(np.float32)  # two halves sum to 1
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
        self.keep_pitch = True  # at another rate: stretched, its pitch kept (False: like a record, the pitch moves)
        self._grains: list[list[int]] = []  # the pieces sounding now: [where in the loop it starts, frames played]
        self._next_grain = 0  # output frames before the next piece starts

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
            self._grains = []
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
        self._grains = []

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
            self._grains = []  # the stretch starts again from there

    def follow(self, tempo: float) -> None:
        """The clock's tempo now: the loop plays that much faster or slower, so it stays on the beat after a
        tempo change; its pitch is kept (`keep_pitch`) or moves with it like a record. A loop of unknown tempo
        keeps its speed."""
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
        self._grains = []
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
                self._grains = []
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
        """Play up to `frames` output frames at `rate`, up to where the loop comes round: stretched with its
        pitch kept (`_stretched`), or read between frames like a record; a layer being taken is written back in
        the loop's own frames. Returns the frames done."""
        rate, length, start = self.rate, self.length, float(self.position)
        step = min(frames, max(1, math.ceil((length - start) / rate)))
        mix = self._mixed()
        if self.keep_pitch and length > GRAIN + 2 * SEEK:
            out[done : done + step] = self._stretched(mix, start, step) * self.volume
        else:
            reads = start + rate * np.arange(step)
            low = np.floor(reads).astype(np.int64)
            frac = (reads - low)[:, None].astype(np.float32)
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

    def _stretched(self, mix: np.ndarray, start: float, frames: int) -> np.ndarray:
        """`frames` output frames of the loop at `rate` with its pitch kept: pieces of `GRAIN` frames, each
        played at the loop's own speed and fading into the next; a new piece every `HOP` frames starts where
        the tempo has got to (`start` + `rate` × frames played), moved by up to `SEEK` to where it joins best."""
        length = self.length
        out = np.zeros((frames, CHANNELS), dtype=np.float32)
        if not self._grains:  # a piece at full sound fading out over one fading in: the sound comes at once
            self._grains = [[round(start) - HOP, HOP], [round(start), 0]]
            self._next_grain = HOP
        played = 0
        while played < frames:
            if self._next_grain <= 0:
                self._grains = [grain for grain in self._grains if grain[1] < GRAIN]
                self._grains.append([self._grain_start(mix, start + self.rate * played), 0])
                self._next_grain = HOP
            step = min(frames - played, self._next_grain)
            for grain in self._grains:
                begin, age = grain
                part = min(step, GRAIN - age)
                if part > 0:
                    reads = (begin + age + np.arange(part)) % length
                    out[played : played + part] += mix[reads] * _WINDOW[age : age + part, None]
                grain[1] += step
            self._next_grain -= step
            played += step
        return out

    def _grain_start(self, mix: np.ndarray, at: float) -> int:
        """Where a new piece starts: near `at` (where the tempo has got to), at the place whose sound is most
        like what the last piece plays next, so the two fade into each other without a bump."""
        length, target = self.length, round(at)
        if not self._grains:
            return target
        last_begin, last_age = self._grains[-1]
        follow_on = (last_begin + last_age + np.arange(0, HOP, 4)) % length  # what the last piece plays next
        wanted = mix[follow_on].sum(axis=1)
        energy = float(np.dot(wanted, wanted))
        if energy < 1e-9:
            return target
        around = (target - SEEK + np.arange(0, 2 * SEEK + HOP, 4)) % length
        there = mix[around].sum(axis=1)
        match = np.correlate(there, wanted, mode="valid")
        squares = np.convolve(there * there, np.ones(len(wanted), dtype=np.float32), mode="valid")
        best = int(np.argmax(match / np.sqrt(squares + 1e-9)))
        return (target - SEEK + 4 * best) % length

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
