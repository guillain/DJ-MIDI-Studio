"""Ready-made sounds for the pads: a DJ with no sound files at hand picks one and the pad plays it.

The sounds are *made by the code* (a few lines of synthesis each, a fixed noise seed), so there is
nothing to license, nothing to download, and every copy of the app makes the same files. A sound is
written as a WAV into the workspace (`Sounds/Starter`) the first time it is chosen, and the pad then
points at that file like at any file the DJ dropped: they can see it, copy it, replace it.

Qt-free. Names go through `QT_TRANSLATE_NOOP("SoundBank", ...)`; a file is always named after the English
name (`Kick.wav`), which is also the name a pad shows.
"""

from __future__ import annotations

import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import signal

from djmidi import i18n, user_paths
from djmidi.i18n import QT_TRANSLATE_NOOP

RATE = 44100
PEAK = 0.89  # every sound is scaled to this, so none is louder than another by accident
FOLDER = "Starter"  # inside the workspace's Sounds folder

DRUMS = QT_TRANSLATE_NOOP("SoundBank", "Drums")
EFFECTS = QT_TRANSLATE_NOOP("SoundBank", "Effects")
BASS = QT_TRANSLATE_NOOP("SoundBank", "Bass")


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def _noise(seconds: float, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-1.0, 1.0, int(seconds * RATE))


def _highpass(data: np.ndarray, hertz: float) -> np.ndarray:
    return signal.sosfilt(signal.butter(4, hertz, "highpass", fs=RATE, output="sos"), data)


def _lowpass(data: np.ndarray, hertz: float) -> np.ndarray:
    return signal.sosfilt(signal.butter(4, hertz, "lowpass", fs=RATE, output="sos"), data)


def _sweep(t: np.ndarray, start: float, end: float, curve: float = 1.0) -> np.ndarray:
    """A sine whose pitch glides from `start` to `end` Hz over the length of `t`."""
    progress = (t / t[-1]) ** curve if len(t) > 1 else t
    frequency = start + (end - start) * progress
    return np.sin(2 * np.pi * np.cumsum(frequency) / RATE)


def _decay(t: np.ndarray, rate: float) -> np.ndarray:
    return np.exp(-rate * t)


def _finish(data: np.ndarray) -> np.ndarray:
    """A 5 ms fade at both ends (no click when it starts or stops), then the peak to `PEAK`."""
    data = np.array(data, dtype=np.float64)
    fade = min(int(0.005 * RATE), len(data) // 2)
    if fade:
        ramp = np.linspace(0.0, 1.0, fade)
        data[:fade] *= ramp
        data[-fade:] *= ramp[::-1]
    top = float(np.max(np.abs(data)))
    return data * (PEAK / top) if top > 0 else data


def _kick() -> np.ndarray:
    t = _t(0.45)
    body = _sweep(t, 160.0, 45.0, 0.35) * _decay(t, 7.0)
    click = _noise(0.45, 1) * _decay(t, 220.0) * 0.4
    return body + click


def _snare() -> np.ndarray:
    t = _t(0.3)
    tone = np.sin(2 * np.pi * 185.0 * t) * _decay(t, 28.0) * 0.6
    hiss = _highpass(_noise(0.3, 2), 1800.0) * _decay(t, 15.0)
    return tone + hiss


def _clap() -> np.ndarray:
    t = _t(0.35)
    hiss = _highpass(_noise(0.35, 3), 900.0)
    bursts = sum(np.where((t >= start) & (t < start + 0.012), 1.0, 0.0) for start in (0.0, 0.011, 0.023))
    tail = np.where(t >= 0.034, _decay(t - 0.034, 22.0), 0.0)
    return hiss * np.clip(bursts + tail, 0.0, 1.0)


def _closed_hat() -> np.ndarray:
    t = _t(0.09)
    return _highpass(_noise(0.09, 4), 6500.0) * _decay(t, 55.0)


def _open_hat() -> np.ndarray:
    t = _t(0.45)
    return _highpass(_noise(0.45, 5), 6000.0) * _decay(t, 9.0)


def _tom() -> np.ndarray:
    t = _t(0.5)
    return _sweep(t, 220.0, 95.0, 0.3) * _decay(t, 6.0)


def _siren() -> np.ndarray:
    t = _t(2.4)
    wobble = 0.5 * (1 + np.sin(2 * np.pi * 1.4 * t - np.pi / 2))  # 0..1, twice a second or so
    frequency = 620.0 + 520.0 * wobble
    wave_ = np.sin(2 * np.pi * np.cumsum(frequency) / RATE)
    return (wave_ + 0.3 * np.sin(2 * wave_ * np.pi)) * np.minimum(1.0, (2.4 - t) * 4.0)


def _laser() -> np.ndarray:
    t = _t(0.45)
    return _sweep(t, 3200.0, 180.0, 0.5) * _decay(t, 4.0)


def _riser() -> np.ndarray:
    t = _t(3.5)
    swell = (t / t[-1]) ** 2
    tone = _sweep(t, 180.0, 1800.0, 2.0) * 0.5
    hiss = _highpass(_noise(3.5, 6), 1200.0) * 0.6
    return (tone + hiss) * swell


def _horn() -> np.ndarray:
    t = _t(1.3)
    chord = sum(np.sign(np.sin(2 * np.pi * f * t)) * a for f, a in ((466.0, 1.0), (587.0, 0.8), (698.0, 0.7)))
    envelope = np.minimum(1.0, t / 0.02) * np.where(t < 1.0, 1.0, _decay(t - 1.0, 14.0))
    return _lowpass(chord, 3200.0) * envelope


def _rewind() -> np.ndarray:
    t = _t(1.2)
    hiss = _highpass(_noise(1.2, 7), 800.0)
    flutter = 0.55 + 0.45 * np.sin(2 * np.pi * np.cumsum(np.linspace(40.0, 9.0, len(t))) / RATE)
    return hiss * flutter * (1.0 - t / t[-1]) ** 0.7


def _impact() -> np.ndarray:
    t = _t(1.8)
    boom = _sweep(t, 70.0, 28.0, 0.25) * _decay(t, 2.6)
    crash = _lowpass(_noise(1.8, 8), 5000.0) * _decay(t, 5.5) * 0.7
    return boom + crash


def _bass_drop() -> np.ndarray:
    t = _t(1.6)
    return _sweep(t, 150.0, 32.0, 0.4) * np.minimum(1.0, (1.6 - t) * 3.0)


def _bass_hit() -> np.ndarray:
    t = _t(0.6)
    saw = sum(np.sin(2 * np.pi * 55.0 * k * t) / k for k in range(1, 9))
    return _lowpass(saw, 420.0) * _decay(t, 5.0)


@dataclass(frozen=True)
class BankSound:
    name: str  # English; also the file's name
    group: str
    make: Callable[[], np.ndarray]

    @property
    def filename(self) -> str:
        return f"{self.name}.wav"

    def render(self) -> np.ndarray:
        return _finish(self.make())


SOUNDS: tuple[BankSound, ...] = (
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Kick"), DRUMS, _kick),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Snare"), DRUMS, _snare),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Clap"), DRUMS, _clap),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Closed hat"), DRUMS, _closed_hat),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Open hat"), DRUMS, _open_hat),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Tom"), DRUMS, _tom),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Siren"), EFFECTS, _siren),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Laser"), EFFECTS, _laser),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Riser"), EFFECTS, _riser),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Horn"), EFFECTS, _horn),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Rewind"), EFFECTS, _rewind),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Impact"), EFFECTS, _impact),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Bass drop"), BASS, _bass_drop),
    BankSound(QT_TRANSLATE_NOOP("SoundBank", "Bass hit"), BASS, _bass_hit),
)


def groups() -> list[tuple[str, list[BankSound]]]:
    """The sounds by group, in the order they are listed."""
    order: dict[str, list[BankSound]] = {}
    for sound in SOUNDS:
        order.setdefault(sound.group, []).append(sound)
    return list(order.items())


def find(name: str) -> BankSound | None:
    return next((sound for sound in SOUNDS if sound.name == name), None)


def label(sound: BankSound, translate: i18n.Translate = i18n.untranslated) -> str:
    return translate(sound.name)


def bank_dir() -> Path:
    """Where the ready-made sounds are written: the workspace's `Sounds/Starter`."""
    return user_paths.subfolder(user_paths.SOUNDS) / FOLDER


def write(sound: BankSound, folder: Path | None = None) -> Path:
    """The sound as a 16-bit mono WAV in `folder` (the bank's folder by default). A file already
    there is kept: the DJ may have replaced it with their own."""
    folder = folder or bank_dir()
    path = folder / sound.filename
    if path.exists():
        return path
    folder.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(sound.render(), -1.0, 1.0) * 32767).astype("<i2")
    temp = path.with_suffix(".tmp")
    with wave.open(str(temp), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm.tobytes())
    temp.replace(path)
    return path


__all__ = ["BASS", "DRUMS", "EFFECTS", "SOUNDS", "BankSound", "bank_dir", "find", "groups", "label", "write"]
