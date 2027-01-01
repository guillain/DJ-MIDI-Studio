"""Pad samples: the engine that plays the sound files a DJ put on controller pads.

Qt-free and device-free: `PadSound` says which file a pad plays and how,
`load_sound` decodes it once (PyAV, any format it reads) into 48 kHz stereo
floats, and `Sampler` mixes the voices that are playing into blocks that the
GUI hands to an audio output (`gui/sampler_output.py`). Nothing here opens a
sound card or writes a file: the DJ's files are only read.

Modes (what a press does):

- ``one_shot``: plays to the end; pressing again starts it over; the release
  changes nothing.
- ``loop``: a press starts it looping, the next press stops it.
- ``hold``: plays while the pad is held, stops on the release.

A voice that stops fades out over `FADE_FRAMES` (5 ms) so it never clicks.

Knobs (`set_level`, `set_filter`): a knob or fader of the Designer can turn the
volume or a DJ filter of one pad's sound or of every sound of a surface. A
setting is kept for a *scope*, a prefix of the voice keys (``(surface,)`` or
``(surface, pad)``); the most precise scope wins for the filter, volumes
multiply. The filter is one knob: the middle lets everything through, to the
left a low-pass closes down to `LOW_PASS_END`, to the right a high-pass opens
up to `HIGH_PASS_END`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

import numpy as np
from scipy import signal

from djmidi.audio_looper import EMPTY, Looper
from djmidi.i18n import QT_TRANSLATE_NOOP
from djmidi.sound_shape import DEFAULT_TEMPO, Shape, eq_sections
from djmidi.sound_shape import apply as apply_shape

_LOGGER = logging.getLogger(__name__)

RATE = 48_000
CHANNELS = 2
FADE_FRAMES = 240  # 5 ms at 48 kHz
MAX_SECONDS = 600  # a file longer than this is cut (10 minutes of floats = 230 MB)
MAX_VOICES = 32
MAX_SHAPED = 64  # shaped sounds kept (a shape changed while trying makes a new one)

ONE_SHOT = "one_shot"
LOOP = "loop"
HOLD = "hold"
MODES = (ONE_SHOT, LOOP, HOLD)
MODE_LABELS = {
    ONE_SHOT: QT_TRANSLATE_NOOP("Sampler", "Once"),
    LOOP: QT_TRANSLATE_NOOP("Sampler", "Until pressed again"),
    HOLD: QT_TRANSLATE_NOOP("Sampler", "While held"),
}
AUDIO_SUFFIXES = (".wav", ".aif", ".aiff", ".flac", ".mp3", ".m4a", ".aac", ".ogg", ".opus")
DEFAULT_VOLUME = 100
SAMPLE_MIME = "application/x-djmidi-sample"  # a drag from the sample library: JSON list of `PadSound.to_dict()`
FILTER_DEAD_ZONE = 0.04  # around the middle the filter is off
LOW_PASS_END = 120.0  # Hz, the low-pass fully turned left
HIGH_PASS_END = 6000.0  # Hz, the high-pass fully turned right


def is_audio_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in AUDIO_SUFFIXES


@dataclass(frozen=True)
class PadSound:
    """The file a pad plays, and how."""

    path: str
    mode: str = ONE_SHOT
    volume: int = DEFAULT_VOLUME  # 0-100
    # the first of its pair of outputs on a mixer's sound card (2 = outputs 3-4); None = the one in Preferences
    outputs: int | None = None
    # the part of the file that plays, in seconds (a trim, the file is never changed): from `start` to `end`
    # (None = to its end). A loop loops over this part only.
    start: float = 0.0
    end: float | None = None
    # its equaliser, filter, pitch, reverse, echo and reverb (sound_shape.py); plain = as the file is
    shape: Shape = field(default_factory=Shape)

    @property
    def name(self) -> str:
        return Path(self.path).stem

    @property
    def trimmed(self) -> bool:
        return self.start > 0 or self.end is not None

    def cut(self, data: np.ndarray) -> np.ndarray:
        """The part of the decoded sound this pad plays (a view, nothing is copied). A trim that leaves
        nothing (past the end, or end before start) plays the whole sound rather than staying silent."""
        if not self.trimmed:
            return data
        first = max(0, int(self.start * RATE))
        last = len(data) if self.end is None else min(len(data), int(self.end * RATE))
        return data[first:last] if first < last else data

    def seconds(self, data: np.ndarray) -> float:
        """How long it plays once, for a sound decoded as `data`."""
        return len(self.cut(data)) / RATE

    @property
    def gain(self) -> float:
        return max(0, min(100, self.volume)) / 100.0

    def to_dict(self) -> dict:
        data = {"path": self.path, "mode": self.mode, "volume": self.volume}
        if self.outputs is not None:
            data["outputs"] = self.outputs
        if self.start > 0:
            data["start"] = self.start
        if self.end is not None:
            data["end"] = self.end
        if not self.shape.plain:
            data["shape"] = self.shape.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: object) -> PadSound | None:
        """Read back what `to_dict` wrote; ``None`` for anything unusable."""
        if not isinstance(data, dict) or not isinstance(data.get("path"), str) or not data["path"]:
            return None
        mode = data.get("mode")
        volume = data.get("volume")
        outputs = data.get("outputs")
        start, end = data.get("start"), data.get("end")
        start = float(start) if isinstance(start, (int, float)) and not isinstance(start, bool) and start > 0 else 0.0
        end = float(end) if isinstance(end, (int, float)) and not isinstance(end, bool) and end > start else None
        return cls(
            data["path"],
            mode if mode in MODES else ONE_SHOT,
            max(0, min(100, volume)) if isinstance(volume, int) and not isinstance(volume, bool) else DEFAULT_VOLUME,
            outputs if isinstance(outputs, int) and not isinstance(outputs, bool) and 0 <= outputs < 64 and outputs % 2 == 0 else None,
            start,
            end,
            Shape.from_dict(data.get("shape")),
        )


class SoundError(Exception):
    """A sound file that cannot be read."""


def load_sound(path: str | Path) -> np.ndarray:
    """Decode a file into an ``(frames, 2)`` float32 array at 48 kHz.

    Raises `SoundError` (with the reason) when the file is missing or unreadable."""
    source = Path(path)
    if not source.is_file():
        raise SoundError(f"{source} not found")
    try:
        import av

        resampler = av.AudioResampler(format="flt", layout="stereo", rate=RATE)
        blocks: list[np.ndarray] = []
        frames = 0
        with av.open(str(source)) as container:
            if not container.streams.audio:
                raise SoundError(f"{source.name} has no sound")
            for frame in container.decode(container.streams.audio[0]):
                for out in resampler.resample(frame):
                    block = out.to_ndarray().reshape(-1, CHANNELS)
                    blocks.append(block)
                    frames += len(block)
                if frames >= MAX_SECONDS * RATE:
                    break
            for out in resampler.resample(None):
                block = out.to_ndarray().reshape(-1, CHANNELS)
                blocks.append(block)
    except SoundError:
        raise
    except Exception as error:
        raise SoundError(f"{source.name}: {error}") from error
    if not blocks:
        raise SoundError(f"{source.name} is empty")
    return np.ascontiguousarray(np.concatenate(blocks)[: MAX_SECONDS * RATE], dtype=np.float32)


def test_beep(seconds: float = 0.4, frequency: float = 880.0) -> np.ndarray:
    """A short soft beep to hear that an output works."""
    t = np.arange(int(RATE * seconds)) / RATE
    wave = 0.3 * np.sin(2 * np.pi * frequency * t) * np.minimum(1.0, (seconds - t) * 20)
    return np.repeat(wave.astype(np.float32)[:, None], CHANNELS, axis=1)


def peaks(data: np.ndarray, count: int) -> list[float]:
    """`count` loudness peaks (0..1) along the sound, for a small waveform."""
    if count <= 0 or len(data) == 0:
        return []
    mono = np.abs(data).max(axis=1)
    edges = np.linspace(0, len(mono), count + 1).astype(int)
    out = [float(mono[a:b].max()) if b > a else 0.0 for a, b in pairwise(edges)]
    top = max(out) or 1.0
    return [value / top for value in out]


def knob_level(value: int) -> float:
    """A knob's MIDI value (0-127) as a volume (0..1)."""
    return max(0, min(127, value)) / 127.0


def knob_filter(value: int) -> float:
    """A knob's MIDI value (0-127) as a filter amount: -1 (low-pass closed) .. 0 (off) .. 1 (high-pass open)."""
    amount = (max(0, min(127, value)) - 64) / 63.0
    return max(-1.0, min(1.0, amount))


ENCODER_LEVEL_STEP = 2 / 127  # an encoder step of volume: a full turn of the CMD LC-1 (about 64 steps)
ENCODER_FILTER_STEP = 1 / 32  # an encoder step of filter: 32 steps from the middle to one end


def encoder_steps(value: int) -> int:
    """The steps an encoder's message stands for, in either encoding a controller uses: offset 64 near 64
    (65 = one step right, 63 = one left, as the CMD LC-1 sends them) or two's complement near the ends (1 = one
    step right, 127 = one left: the Pioneer BROWSE knobs' lists, the Numark encoders in Mixxx's mappings, the
    Inpulse 500's). The value alone tells which as long as one message is under 32 steps (the Pioneer lists
    stop at 30; an Inpulse 500 spun very fast can send up to 63 and reads wrong then); 0 and 64 move nothing."""
    if 32 < value < 96:
        return value - 64
    return value if value <= 32 else value - 128


EQ_BANDS = ("low", "mid", "high")  # the equaliser bands a knob can turn (surface.LOW / MID / HIGH)
EQ_KNOB_CUT, EQ_KNOB_BOOST = -24.0, 6.0  # dB at the ends of an equaliser knob (left = a mixer's kill)


def band_db(amount: float) -> float:
    """An equaliser knob's amount (-1..1, as `knob_filter`) in dB: 0 in the middle (and a small dead zone)."""
    if abs(amount) < FILTER_DEAD_ZONE:
        return 0.0
    return amount * (-EQ_KNOB_CUT if amount < 0 else EQ_KNOB_BOOST)


def filter_sections(amount: float) -> np.ndarray | None:
    """The filter for an amount (`knob_filter`), as second-order sections; ``None`` = off."""
    if abs(amount) < FILTER_DEAD_ZONE:
        return None
    depth = (abs(amount) - FILTER_DEAD_ZONE) / (1.0 - FILTER_DEAD_ZONE)
    if amount < 0:  # 20 kHz down to LOW_PASS_END, evenly in octaves
        cutoff = 20_000.0 * (LOW_PASS_END / 20_000.0) ** depth
        return signal.butter(2, cutoff, btype="lowpass", fs=RATE, output="sos")
    cutoff = 20.0 * (HIGH_PASS_END / 20.0) ** depth
    return signal.butter(2, cutoff, btype="highpass", fs=RATE, output="sos")


def _stamp(path: str) -> float:
    """When the file last changed (0 when it can't be read): a new stamp = decoded again."""
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return 0.0


LIVE_ECHO_BEATS = 0.75  # the live echo's time: ¾ of a beat at the app's tempo (a dotted eighth, the DJ's favourite)
LIVE_ECHO_FEEDBACK = 0.45  # how much of each repeat comes back
LIVE_ECHO_MAX_S = 2.0  # the longest echo time (¾ beat at 23 BPM): the delay line's length


class EchoBus:
    """The live echo: what the pads send into it (`process(send, tempo)`) comes back ¾ beat later, again and
    again, quieter each time; the repeats go on after the pads stop (`active`)."""

    def __init__(self) -> None:
        self._buffer = np.zeros((int(LIVE_ECHO_MAX_S * RATE), CHANNELS), dtype=np.float32)
        self._write = 0
        self._quiet = 10**9  # frames since something was sent or rang
        self.delay = 0

    def delay_for(self, tempo: float) -> int:
        tempo = tempo if tempo > 0 else DEFAULT_TEMPO
        return max(64, min(len(self._buffer) - 1, round(LIVE_ECHO_BEATS * 60.0 / tempo * RATE)))

    def active(self) -> bool:
        """Still ringing: something was sent or heard above -60 dB within the last two repeats."""
        return self.delay > 0 and self._quiet < 2 * self.delay

    def process(self, send: np.ndarray, tempo: float) -> np.ndarray:
        self.delay = delay = self.delay_for(tempo)
        size = len(self._buffer)
        out = np.zeros_like(send)
        done = 0
        while done < len(send):
            n = min(delay, len(send) - done)  # a chunk never reads what it writes
            reads = (self._write - delay + np.arange(n)) % size
            writes = (self._write + np.arange(n)) % size
            wet = self._buffer[reads]
            out[done : done + n] = wet
            self._buffer[writes] = send[done : done + n] + wet * LIVE_ECHO_FEEDBACK
            self._write = (self._write + n) % size
            done += n
        if np.abs(send).max(initial=0.0) > 1e-3 or np.abs(out).max(initial=0.0) > 1e-3:
            self._quiet = 0
        else:
            self._quiet += len(send)
        return out

    def clear(self) -> None:
        self._buffer[:] = 0.0
        self._quiet = 10**9


def _matches(scope: tuple, key: object) -> bool:
    return isinstance(key, tuple) and key[: len(scope)] == scope


class Voice:
    """One playing sound: a position in the decoded data, a gain, maybe a fade-out."""

    def __init__(self, key: object, data: np.ndarray, gain: float, loop: bool) -> None:
        self.key = key
        self.data = data
        self.gain = gain
        self.loop = loop
        self.position = 0
        self.fade_left: int | None = None  # frames of fade-out left once stopping
        self.done = False
        self.level = 1.0  # what the knobs set, reached smoothly over a block
        self._applied_level = 1.0
        self.sections: np.ndarray | None = None  # the filter, None = off
        self.outputs: int | None = None  # its pair on the card (PadSound.outputs), None = the default one
        self._state: np.ndarray | None = None
        self._dry = 1.0  # heard (1) or cut by a held button (0), glided over a block: no click

    def glide_dry(self, target: float, frames: int) -> np.ndarray | None:
        """The dry gain over the next block (None = fully heard, nothing to do)."""
        if target == self._dry:
            return None if target == 1.0 else np.zeros((frames, 1), dtype=np.float32)
        ramp = np.linspace(self._dry, target, frames, dtype=np.float32)[:, None]
        self._dry = target
        return ramp

    def set_filter(self, sections: np.ndarray | None) -> None:
        if sections is None:
            self._state = None
        elif self._state is None or self._state.shape[0] != sections.shape[0]:
            self._state = np.zeros((sections.shape[0], 2, CHANNELS))
        self.sections = sections

    def stop(self) -> None:
        if self.fade_left is None:
            self.fade_left = FADE_FRAMES

    def render(self, frames: int) -> np.ndarray:
        out = np.zeros((frames, CHANNELS), dtype=np.float32)
        filled = 0
        total = len(self.data)
        while filled < frames and not self.done:
            take = min(frames - filled, total - self.position)
            out[filled : filled + take] = self.data[self.position : self.position + take]
            filled += take
            self.position += take
            if self.position >= total:
                if self.loop:
                    self.position = 0
                else:
                    self.done = True
        if self.sections is not None and self._state is not None:
            filtered, self._state = signal.sosfilt(self.sections, out, axis=0, zi=self._state)
            out = filtered.astype(np.float32)
        out *= self.gain
        if self._applied_level != self.level:  # a knob moved: glide over the block, no zipper noise
            out *= np.linspace(self._applied_level, self.level, frames, dtype=np.float32)[:, None]
            self._applied_level = self.level
        else:
            out *= self.level
        if self.fade_left is not None:
            n = min(filled, self.fade_left)
            ramp = np.zeros(frames, dtype=np.float32)
            ramp[:n] = np.linspace(self.fade_left / FADE_FRAMES, (self.fade_left - n) / FADE_FRAMES, n, endpoint=False)
            out *= ramp[:, None]
            self.fade_left -= n
            if self.fade_left <= 0:
                self.done = True
        return out


class Sampler:
    """The pads' voices: `press` / `release` start and stop them, `render` mixes a block.

    `loader` turns a path into decoded data (`load_sound`; tests pass a fake).
    Decoded files are kept (by path and modification time) so a second press never
    reads the disk; `preload` decodes ahead so the first press is as quick as the next."""

    def __init__(self, loader: Callable[[str | Path], np.ndarray] = load_sound) -> None:
        self._loader = loader
        self._cache: dict[tuple[str, float], np.ndarray] = {}
        self._shaped: dict[tuple, np.ndarray] = {}  # (path, stamp, trim, shape) -> the sound shaped, made once
        self._voices: list[Voice] = []
        self.master = 1.0
        self._levels: dict[tuple, float] = {}  # scope -> volume a knob set
        self._filters: dict[tuple, float] = {}  # scope -> filter amount a knob set
        self._bands: dict[str, dict[tuple, float]] = {}  # "low" / "mid" / "high" -> scope -> amount a knob set
        self.looper = Looper()  # records what plays and loops it (audio_looper.py)
        self._echoes: dict[tuple, float] = {}  # scope -> how much of it goes into the live echo (0..1)
        self._throws: set[tuple] = set()  # scopes a held button throws into the echo (all of them, at once)
        self._cuts: set[tuple] = set()  # scopes a held button silences (their echo goes on)
        self._mutes: set[tuple] = set()  # scopes a held button mutes, echo and all
        self._echo_gain = 1.0  # the echo's return: 0 while every sound of a surface is muted (glided)
        self._kills: set[tuple[tuple, str]] = set()  # (scope, band) a held kill button takes away
        self._bypasses: set[tuple] = set()  # scopes whose Filter knob a held button switches off
        self.echo = EchoBus()
        self.tempo: Callable[[], float] = lambda: DEFAULT_TEMPO  # the app's tempo (an echo in beats); MainWindow sets it

    def set_level(self, scope: tuple, level: float) -> None:
        """A knob turned the volume of the sounds whose key starts with `scope` (0..1)."""
        self._levels[scope] = max(0.0, min(1.0, level))
        for voice in self._voices:
            if _matches(scope, voice.key):
                voice.level = self.level_for(voice.key)

    def set_filter(self, scope: tuple, amount: float, job: str = "filter") -> None:
        """A knob turned the filter of the sounds whose key starts with `scope` (-1..1, 0 = off), or one band of
        their equaliser (`job` "low", "mid" or "high": -1 cuts it, 0 leaves it, 1 = +6 dB)."""
        self._amounts(job)[scope] = max(-1.0, min(1.0, amount))
        for voice in self._voices:
            if _matches(scope, voice.key):
                voice.set_filter(self._sections_for(voice.key))

    def _amounts(self, job: str) -> dict[tuple, float]:
        return self._filters if job == "filter" else self._bands.setdefault(job, {})

    def _sections_for(self, key: object) -> np.ndarray | None:
        """The filter and the equaliser the knobs set for a voice, as one chain of sections (None = none)."""
        bypassed = any(_matches(scope, key) for scope in self._bypasses)
        sections = [None if bypassed else filter_sections(self.filter_for(key))]
        bands = {band: band_db(self.filter_for(key, band)) for band in EQ_BANDS}
        for scope, band in self._kills:
            if _matches(scope, key):
                bands[band] = EQ_KNOB_CUT  # a kill button held: the band goes, whatever the knob says
        if any(bands.values()):
            sections.append(eq_sections(Shape(**bands)))
        found = [s for s in sections if s is not None]
        return np.vstack(found) if found else None

    def set_echo(self, scope: tuple, amount: float) -> None:
        """A knob turned how much of the sounds whose key starts with `scope` go into the live echo (0 = none)."""
        self._echoes[scope] = max(0.0, min(1.0, amount))

    def turn_echo(self, scope: tuple, steps: int) -> float:
        """An encoder turned the live echo of `scope` by `steps`; the new amount."""
        self.set_echo(scope, self._echoes.get(scope, 0.0) + steps * ENCODER_LEVEL_STEP)
        return self._echoes[scope]

    def throw_echo(self, scope: tuple, held: bool) -> None:
        """A button held: everything of `scope` goes into the live echo at once; let go, the repeats ring on."""
        if held:
            self._throws.add(scope)
        else:
            self._throws.discard(scope)

    def bypass_filter(self, scope: tuple, held: bool) -> None:
        """A button held: the Filter knob of `scope` does nothing (the sound comes back open); let go, it's back
        where the knob stands."""
        if held:
            self._bypasses.add(scope)
        else:
            self._bypasses.discard(scope)
        for voice in self._voices:
            if _matches(scope, voice.key):
                voice.set_filter(self._sections_for(voice.key))

    def kill_band(self, scope: tuple, band: str, held: bool) -> None:
        """A button held: one band ("low", "high") of the sounds of `scope` goes at once, as a mixer's kill; let
        go, it's back."""
        if held:
            self._kills.add((scope, band))
        else:
            self._kills.discard((scope, band))
        for voice in self._voices:
            if _matches(scope, voice.key):
                voice.set_filter(self._sections_for(voice.key))

    def cut_dry(self, scope: tuple, held: bool) -> None:
        """A button held: the sounds of `scope` go silent (they go on playing underneath, and into the echo);
        let go, they are heard again."""
        if held:
            self._cuts.add(scope)
        else:
            self._cuts.discard(scope)

    def mute(self, scope: tuple, held: bool) -> None:
        """A button held: the sounds of `scope` go silent and stop feeding the echo (muting every sound of a
        surface silences the echo's repeats too); they play on underneath, let go and they're heard again."""
        if held:
            self._mutes.add(scope)
        else:
            self._mutes.discard(scope)

    def _muted(self, key: object) -> bool:
        return any(_matches(scope, key) for scope in self._mutes)

    def dry_for(self, key: object) -> float:
        """1 = the sound is heard, 0 = cut or muted by a held button."""
        return 0.0 if any(_matches(scope, key) for scope in self._cuts) or self._muted(key) else 1.0

    def echo_for(self, key: object) -> float:
        """The live echo of the most precise scope that holds `key`, else 0 (all of it while a button throws it)."""
        if any(_matches(scope, key) for scope in self._throws):
            return 1.0
        best: tuple | None = None
        for scope in self._echoes:
            if _matches(scope, key) and (best is None or len(scope) > len(best)):
                best = scope
        return self._echoes[best] if best is not None else 0.0

    def turn_level(self, scope: tuple, steps: int) -> float:
        """An encoder turned the volume of `scope` by `steps`; the new volume."""
        level = self._levels.get(scope, 1.0) + steps * ENCODER_LEVEL_STEP
        self.set_level(scope, level)
        return self._levels[scope]

    def turn_filter(self, scope: tuple, steps: int, job: str = "filter") -> float:
        """An encoder turned the filter (or an equaliser band, `job`) of `scope` by `steps`; the new amount."""
        amount = self._amounts(job).get(scope, 0.0) + steps * ENCODER_FILTER_STEP
        if abs(amount) < ENCODER_FILTER_STEP / 2:
            amount = 0.0
        self.set_filter(scope, amount, job)
        return self._amounts(job)[scope]

    def knob_amount(self, scope: tuple, job: str) -> float:
        """Where a sound knob of `scope` stands, 0..1: its volume, or its filter (0.5 = off, in the middle)."""
        if job == "volume":
            return self._levels.get(scope, 1.0)
        if job == "echo":
            return self._echoes.get(scope, 0.0)
        return (self._amounts(job).get(scope, 0.0) + 1) / 2

    def level_for(self, key: object) -> float:
        level = 1.0
        for scope, value in self._levels.items():
            if _matches(scope, key):
                level *= value
        return level

    def filter_for(self, key: object, job: str = "filter") -> float:
        """The filter (or equaliser band `job`) of the most precise scope that holds `key`, else 0 (off)."""
        amounts = self._amounts(job)
        best: tuple | None = None
        for scope in amounts:
            if _matches(scope, key) and (best is None or len(scope) > len(best)):
                best = scope
        return amounts[best] if best is not None else 0.0

    def _voice(self, key: object, data: np.ndarray, gain: float, loop: bool) -> Voice:
        voice = Voice(key, data, gain, loop)
        voice.level = voice._applied_level = self.level_for(key)
        voice.set_filter(self._sections_for(key))
        return voice

    def data_for(self, path: str) -> np.ndarray:
        key = (path, _stamp(path))
        if key not in self._cache:
            self._cache[key] = self._loader(path)
        return self._cache[key]

    def sound_data(self, sound: PadSound) -> np.ndarray:
        """What a pad plays: the file decoded, trimmed, then shaped (worked once, then kept)."""
        data = sound.cut(self.data_for(sound.path))
        if sound.shape.plain:
            return data
        tempo = 0.0
        if sound.shape.follows_tempo:  # an echo in beats: worked again when the tempo moves (by half a BPM)
            try:
                tempo = round(float(self.tempo()) * 2) / 2
            except Exception:  # noqa: BLE001 - a tempo source gone: the usual tempo
                tempo = 0.0
            tempo = tempo if tempo > 0 else DEFAULT_TEMPO
        key = (sound.path, _stamp(sound.path), sound.start, sound.end, sound.shape, tempo)
        if key not in self._shaped:
            if len(self._shaped) >= MAX_SHAPED:
                self._shaped.pop(next(iter(self._shaped)))
            self._shaped[key] = apply_shape(data, sound.shape, tempo or DEFAULT_TEMPO)
        return self._shaped[key]

    def preload(self, sounds: list[PadSound]) -> list[str]:
        """Decode these ahead of the first press; the reasons of the files that fail."""
        problems = []
        for sound in sounds:
            try:
                self.data_for(sound.path)
            except SoundError as error:
                problems.append(str(error))
        return problems

    def playing(self, key: object | None = None) -> bool:
        """A pad sounding (`key`), else anything: a voice, or the looper waiting, recording or playing."""
        if key is not None:
            return any(v.key == key and v.fade_left is None for v in self._voices)
        return bool(self._voices) or self.looper.active() or self.echo.active()

    def playing_keys(self) -> list[object]:
        """The pads sounding now (not fading out), each once; the Preferences test beep left out."""
        keys: list[object] = []
        for voice in self._voices:
            if voice.fade_left is None and voice.key != "test" and voice.key not in keys:
                keys.append(voice.key)
        return keys

    def press(self, key: object, sound: PadSound) -> bool:
        """A pad press. ``True`` when it started a voice, ``False`` when it stopped one.

        Raises `SoundError` when the file cannot be read."""
        if sound.mode == LOOP and self.playing(key):
            self.stop(key)
            return False
        data = self.sound_data(sound)
        self.stop(key)  # a pad plays one voice at a time: again = from the start
        if len(self._voices) >= MAX_VOICES:
            self._voices.pop(0)
        voice = self._voice(key, data, sound.gain, sound.mode == LOOP)
        voice.outputs = sound.outputs
        self._voices.append(voice)
        return True

    def play_array(self, key: object, data: np.ndarray, gain: float = 1.0) -> None:
        """Play decoded data that did not come from a file (the output test beep)."""
        self.stop(key)
        self._voices.append(Voice(key, data, gain, False))

    def release(self, key: object, sound: PadSound) -> None:
        if sound.mode == HOLD:
            self.stop(key)

    def stop(self, key: object | None = None) -> None:
        for voice in self._voices:
            if key is None or voice.key == key:
                voice.stop()

    def render(self, frames: int, channels: int = CHANNELS, default_outputs: int = 0) -> np.ndarray:
        """The next `frames` of every voice, each on its pair of `channels` outputs (a pad's own pair, else
        `default_outputs`; a pair the card hasn't, the default one; the first pair on a stereo card)."""
        mix = np.zeros((frames, channels), dtype=np.float32)
        fallback = default_outputs if default_outputs + CHANNELS <= channels else 0
        played = np.zeros((frames, CHANNELS), dtype=np.float32)  # every voice on one pair: what the looper records
        send = np.zeros((frames, CHANNELS), dtype=np.float32)  # what goes into the live echo
        for voice in self._voices:
            first = voice.outputs if voice.outputs is not None else fallback
            if first + CHANNELS > channels:
                first = fallback
            sound = voice.render(frames)
            dry = voice.glide_dry(self.dry_for(voice.key) if self._cuts or self._mutes else 1.0, frames)
            heard = sound if dry is None else sound * dry
            mix[:, first : first + CHANNELS] += heard
            if voice.key != "test":
                played += heard
                amount = self.echo_for(voice.key) if self._echoes or self._throws else 0.0
                if amount > 0 and not (self._mutes and self._muted(voice.key)):
                    send += sound * amount  # what is cut still feeds the echo (what is muted doesn't)
        self._voices = [v for v in self._voices if not v.done]
        if self._echoes or self._throws or self.echo.active():
            try:
                tempo = float(self.tempo())
            except Exception:  # noqa: BLE001 - the clock went away: the echo keeps its time
                tempo = DEFAULT_TEMPO
            wet = self.echo.process(send, tempo)
            target = 0.0 if any(len(scope) == 1 for scope in self._mutes) else 1.0  # a whole surface muted
            if target != self._echo_gain or target == 0.0:
                wet = wet * np.linspace(self._echo_gain, target, frames, dtype=np.float32)[:, None]
                self._echo_gain = target
            mix[:, fallback : fallback + CHANNELS] += wet  # the echo comes out on the default pair
            played += wet
        mix *= self.master
        if self.looper.state != EMPTY:
            mix[:, fallback : fallback + CHANNELS] += self.looper.process(played * self.master)
        np.clip(mix, -1.0, 1.0, out=mix)
        return mix
