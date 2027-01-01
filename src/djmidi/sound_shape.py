"""Shaping a pad's sound: an equaliser, a filter, the pitch, reversed, an echo and a reverb.

`Shape` is saved with the pad's sound (`sampler.PadSound.shape`); `apply` works the decoded sound once, when
the pad is first pressed (the `Sampler` keeps the result), so shaping costs nothing while it plays. The file
itself is never changed. The live knobs (volume, filter) still act on top.

Order: pitch and reverse first (they move the samples), then the equaliser and the filter, then the echo and
the reverb, whose tails make the sound longer. A result louder than full scale is brought back under it.
Qt-free.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields
from fractions import Fraction

import numpy as np
from scipy import signal

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

RATE = 48_000
EQ_MIN, EQ_MAX = -24.0, 12.0  # dB: all the way down is as good as a DJ mixer's kill
LOW_HZ, MID_HZ, HIGH_HZ = 250.0, 1_000.0, 4_000.0
PITCH_RANGE = 12  # semitones either way (the speed changes with it, like a record)
ECHO_TIMES = (125, 250, 375, 500, 750)  # ms: at 120 BPM a sixteenth, an eighth, a dotted eighth, a beat, 1.5 beats
DEFAULT_ECHO_MS = 375
ECHO_BEATS = (0.25, 0.5, 0.75, 1.0, 1.5)  # in time with the app's tempo: a sixteenth .. a beat and a half
DEFAULT_TEMPO = 120.0  # when nothing gives one
MAX_TAIL_SECONDS = 6.0


@dataclass(frozen=True)
class Shape:
    low: float = 0.0  # dB
    mid: float = 0.0
    high: float = 0.0
    filter: float = 0.0  # -1 low-pass closed .. 0 off .. 1 high-pass open (as `sampler.knob_filter`)
    pitch: int = 0  # semitones
    reverse: bool = False
    echo: float = 0.0  # 0..1
    echo_ms: int = DEFAULT_ECHO_MS
    echo_beats: float = 0.0  # > 0: the time between repeats in beats of the app's tempo (wins over echo_ms)
    reverb: float = 0.0  # 0..1

    @property
    def plain(self) -> bool:
        """Nothing changed: the sound plays as the file is."""
        return self == Shape(echo_ms=self.echo_ms, echo_beats=self.echo_beats)

    @property
    def follows_tempo(self) -> bool:
        """Its sound depends on the app's tempo (an echo set in beats)."""
        return self.echo > 0 and self.echo_beats > 0

    def echo_time_ms(self, tempo: float) -> int:
        """The time between the echo's repeats at `tempo` BPM."""
        if self.echo_beats > 0:
            return max(20, round(self.echo_beats * 60_000 / max(tempo, 1.0)))
        return self.echo_ms

    def to_dict(self) -> dict:
        """Only what differs from a plain sound."""
        plain = Shape()
        return {k: v for k, v in asdict(self).items() if v != getattr(plain, k)}

    @classmethod
    def from_dict(cls, data: object) -> Shape:
        """Read back what `to_dict` wrote; anything odd is left plain."""
        if not isinstance(data, dict):
            return cls()

        def number(key: str, low: float, high: float) -> float:
            value = data.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                return float(max(low, min(high, value)))
            return 0.0

        pitch = data.get("pitch", 0)
        echo_ms = data.get("echo_ms", DEFAULT_ECHO_MS)
        echo_beats = data.get("echo_beats", 0.0)
        return cls(
            low=number("low", EQ_MIN, EQ_MAX),
            mid=number("mid", EQ_MIN, EQ_MAX),
            high=number("high", EQ_MIN, EQ_MAX),
            filter=number("filter", -1.0, 1.0),
            pitch=max(-PITCH_RANGE, min(PITCH_RANGE, pitch)) if isinstance(pitch, int) and not isinstance(pitch, bool) else 0,
            reverse=data.get("reverse") is True,
            echo=number("echo", 0.0, 1.0),
            echo_ms=echo_ms if echo_ms in ECHO_TIMES else DEFAULT_ECHO_MS,
            echo_beats=float(echo_beats) if echo_beats in ECHO_BEATS else 0.0,
            reverb=number("reverb", 0.0, 1.0),
        )

    def summary(self, translate: Translate = untranslated) -> str:
        """What is changed, in a few words ("" when plain): "EQ, pitch +2, echo"."""
        parts = []
        if self.low or self.mid or self.high:
            parts.append(translate(QT_TRANSLATE_NOOP("SoundShape", "EQ")))
        if abs(self.filter) >= 0.04:
            parts.append(translate(QT_TRANSLATE_NOOP("SoundShape", "filter")))
        if self.pitch:
            parts.append(translate(QT_TRANSLATE_NOOP("SoundShape", "pitch {pitch:+d}")).format(pitch=self.pitch))
        if self.reverse:
            parts.append(translate(QT_TRANSLATE_NOOP("SoundShape", "reversed")))
        if self.echo:
            parts.append(translate(QT_TRANSLATE_NOOP("SoundShape", "echo")))
        if self.reverb:
            parts.append(translate(QT_TRANSLATE_NOOP("SoundShape", "reverb")))
        return ", ".join(parts)


SHAPE_KEYS = tuple(f.name for f in fields(Shape))


# -- the equaliser (RBJ cookbook biquads) ---------------------------------------
def _shelf(frequency: float, gain_db: float, high: bool) -> np.ndarray:
    a = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * frequency / RATE
    cos, alpha = math.cos(w0), math.sin(w0) / 2 * math.sqrt(2)
    root = 2 * math.sqrt(a) * alpha
    sign = -1 if high else 1
    b0 = a * ((a + 1) - sign * (a - 1) * cos + root)
    b1 = sign * 2 * a * ((a - 1) - sign * (a + 1) * cos)
    b2 = a * ((a + 1) - sign * (a - 1) * cos - root)
    a0 = (a + 1) + sign * (a - 1) * cos + root
    a1 = -sign * 2 * ((a - 1) + sign * (a + 1) * cos)
    a2 = (a + 1) + sign * (a - 1) * cos - root
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]])


def _peak(frequency: float, gain_db: float, q: float = 0.7) -> np.ndarray:
    a = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * frequency / RATE
    alpha = math.sin(w0) / (2 * q)
    cos = math.cos(w0)
    a0 = 1 + alpha / a
    return np.array([[(1 + alpha * a) / a0, -2 * cos / a0, (1 - alpha * a) / a0, 1.0, -2 * cos / a0, (1 - alpha / a) / a0]])


def eq_sections(shape: Shape) -> np.ndarray | None:
    sections = []
    if shape.low:
        sections.append(_shelf(LOW_HZ, shape.low, high=False))
    if shape.mid:
        sections.append(_peak(MID_HZ, shape.mid))
    if shape.high:
        sections.append(_shelf(HIGH_HZ, shape.high, high=True))
    return np.vstack(sections) if sections else None


# -- the rest ---------------------------------------------------------------------
def _pitched(data: np.ndarray, semitones: int) -> np.ndarray:
    """Played faster (up) or slower (down), like a record: shorter or longer."""
    ratio = Fraction(2 ** (semitones / 12)).limit_denominator(64)
    return signal.resample_poly(data, ratio.denominator, ratio.numerator, axis=0).astype(np.float32)


def _echo(data: np.ndarray, amount: float, ms: int) -> np.ndarray:
    delay = max(1, int(RATE * ms / 1000))
    feedback = 0.25 + 0.5 * amount
    repeats = min(int(math.log(0.01) / math.log(feedback)) + 1, int(MAX_TAIL_SECONDS * RATE / delay))
    out = np.zeros((len(data) + delay * repeats, data.shape[1]), dtype=np.float32)
    out[: len(data)] = data
    gain = amount
    for n in range(1, repeats + 1):
        out[n * delay : n * delay + len(data)] += data * gain
        gain *= feedback
    return out


def _reverb(data: np.ndarray, amount: float) -> np.ndarray:
    seconds = 0.4 + 2.2 * amount
    frames = int(seconds * RATE)
    noise = np.random.default_rng(7).standard_normal((frames, data.shape[1])).astype(np.float32)
    decay = np.exp(-6.9 * np.arange(frames) / frames, dtype=np.float32)[:, None]  # -60 dB at the end
    response = noise * decay
    response /= np.sqrt(np.sum(response**2, axis=0, keepdims=True))
    wet = np.stack([signal.fftconvolve(data[:, c], response[:, c]) for c in range(data.shape[1])], axis=1)
    out = np.zeros_like(wet, dtype=np.float32)
    out[: len(data)] = data * (1 - 0.3 * amount)
    out += wet.astype(np.float32) * (0.6 * amount)
    return out


def apply(data: np.ndarray, shape: Shape, tempo: float = DEFAULT_TEMPO) -> np.ndarray:
    """The decoded sound `data` (frames × 2, float32) shaped; `data` itself when the shape is plain. `tempo`: the
    app's, for an echo set in beats."""
    if shape.plain or len(data) == 0:
        return data
    out = np.asarray(data, dtype=np.float32)
    if shape.pitch:
        out = _pitched(out, shape.pitch)
    if shape.reverse:
        out = out[::-1]
    sections = eq_sections(shape)
    if sections is not None:
        out = signal.sosfilt(sections, out, axis=0).astype(np.float32)
    from djmidi.sampler import filter_sections  # the live knob's filter, fixed here

    filtered = filter_sections(shape.filter)
    if filtered is not None:
        out = signal.sosfilt(filtered, out, axis=0).astype(np.float32)
    if shape.echo:
        out = _echo(out, shape.echo, shape.echo_time_ms(tempo))
    if shape.reverb:
        out = _reverb(out, shape.reverb)
    peak = float(np.max(np.abs(out))) if len(out) else 0.0
    if peak > 1.0:
        out = out / peak
    return np.ascontiguousarray(out, dtype=np.float32)
