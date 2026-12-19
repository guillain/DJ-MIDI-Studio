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
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import numpy as np

from djmidi.i18n import QT_TRANSLATE_NOOP

_LOGGER = logging.getLogger(__name__)

RATE = 48_000
CHANNELS = 2
FADE_FRAMES = 240  # 5 ms at 48 kHz
MAX_SECONDS = 600  # a file longer than this is cut (10 minutes of floats = 230 MB)
MAX_VOICES = 32

ONE_SHOT = "one_shot"
LOOP = "loop"
HOLD = "hold"
MODES = (ONE_SHOT, LOOP, HOLD)
MODE_LABELS = {
    ONE_SHOT: QT_TRANSLATE_NOOP("Sampler", "Once"),
    LOOP: QT_TRANSLATE_NOOP("Sampler", "Loop"),
    HOLD: QT_TRANSLATE_NOOP("Sampler", "While held"),
}
AUDIO_SUFFIXES = (".wav", ".aif", ".aiff", ".flac", ".mp3", ".m4a", ".aac", ".ogg", ".opus")
DEFAULT_VOLUME = 100


def is_audio_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in AUDIO_SUFFIXES


@dataclass(frozen=True)
class PadSound:
    """The file a pad plays, and how."""

    path: str
    mode: str = ONE_SHOT
    volume: int = DEFAULT_VOLUME  # 0-100

    @property
    def name(self) -> str:
        return Path(self.path).stem

    @property
    def gain(self) -> float:
        return max(0, min(100, self.volume)) / 100.0

    def to_dict(self) -> dict:
        return {"path": self.path, "mode": self.mode, "volume": self.volume}

    @classmethod
    def from_dict(cls, data: object) -> PadSound | None:
        """Read back what `to_dict` wrote; ``None`` for anything unusable."""
        if not isinstance(data, dict) or not isinstance(data.get("path"), str) or not data["path"]:
            return None
        mode = data.get("mode")
        volume = data.get("volume")
        return cls(
            data["path"],
            mode if mode in MODES else ONE_SHOT,
            max(0, min(100, volume)) if isinstance(volume, int) and not isinstance(volume, bool) else DEFAULT_VOLUME,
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
        out *= self.gain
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
        self._voices: list[Voice] = []
        self.master = 1.0

    def data_for(self, path: str) -> np.ndarray:
        try:
            stamp = Path(path).stat().st_mtime
        except OSError:
            stamp = 0.0
        key = (path, stamp)
        if key not in self._cache:
            self._cache[key] = self._loader(path)
        return self._cache[key]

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
        return any(v.key == key and v.fade_left is None for v in self._voices) if key is not None else bool(self._voices)

    def press(self, key: object, sound: PadSound) -> bool:
        """A pad press. ``True`` when it started a voice, ``False`` when it stopped one.

        Raises `SoundError` when the file cannot be read."""
        if sound.mode == LOOP and self.playing(key):
            self.stop(key)
            return False
        data = self.data_for(sound.path)
        self.stop(key)  # a pad plays one voice at a time: again = from the start
        if len(self._voices) >= MAX_VOICES:
            self._voices.pop(0)
        self._voices.append(Voice(key, data, sound.gain, sound.mode == LOOP))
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

    def render(self, frames: int) -> np.ndarray:
        mix = np.zeros((frames, CHANNELS), dtype=np.float32)
        for voice in self._voices:
            mix += voice.render(frames)
        self._voices = [v for v in self._voices if not v.done]
        mix *= self.master
        np.clip(mix, -1.0, 1.0, out=mix)
        return mix
