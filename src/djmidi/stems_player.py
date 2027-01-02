"""The Stems player: a track's four parts (library.stems) played together, each one muted or brought back.

Qt-free and device-free: `StemMixer` holds the four parts (48 kHz stereo, kept as 16-bit to halve the
memory), a play position, and one gain per part that moves to its target over `RAMP_FRAMES` (10 ms), so a
mute never clicks. `render(frames)` gives the next block for an audio output (`gui/stems_player_dialog.py`).

A controller button toggles a part once learned: `Trigger` is what a press sends (port, channel, note or CC
number); `is_press` keeps the press and drops its release.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np

from djmidi.library import stems

RATE = 48_000
RAMP_FRAMES = 480  # 10 ms: a mute fades, it doesn't click

Load = Callable[[str], np.ndarray]
"""Decodes one file into 48 kHz stereo float32 (frames × 2)."""


def _default_load(path: str) -> np.ndarray:
    from djmidi.sampler import load_sound

    return load_sound(path)


class StemMixer:
    def __init__(self, parts: Mapping[str, np.ndarray]) -> None:
        if not parts:
            raise ValueError("no parts")
        self.names = [name for name in stems.STEMS if name in parts] + [n for n in parts if n not in stems.STEMS]
        length = max(len(array) for array in parts.values())
        self._parts: dict[str, np.ndarray] = {}
        for name in self.names:
            array = np.asarray(parts[name], dtype=np.float32).reshape(-1, 2)
            padded = np.zeros((length, 2), dtype=np.int16)
            padded[: len(array)] = np.round(np.clip(array, -1.0, 1.0) * 32767.0).astype(np.int16)
            self._parts[name] = padded
        self.length = length
        self.position = 0
        self.playing = False
        self._target = dict.fromkeys(self.names, 1.0)
        self._gain = dict.fromkeys(self.names, 1.0)

    # -- state ------------------------------------------------------------------------------------

    @property
    def duration_s(self) -> float:
        return self.length / RATE

    @property
    def position_s(self) -> float:
        return self.position / RATE

    def on(self, name: str) -> bool:
        return self._target[name] > 0.0

    def set_on(self, name: str, on: bool) -> None:
        self._target[name] = 1.0 if on else 0.0

    def toggle(self, name: str) -> bool:
        """Mute a part that plays, bring back a muted one; returns whether it plays now."""
        self.set_on(name, not self.on(name))
        return self.on(name)

    def solo(self, name: str) -> None:
        """Only this part (pressed again when already alone: every part back)."""
        alone = all(self.on(other) == (other == name) for other in self.names)
        for other in self.names:
            self.set_on(other, alone or other == name)

    def play(self) -> None:
        if self.position >= self.length:
            self.position = 0
        self.playing = True

    def pause(self) -> None:
        self.playing = False

    def seek(self, seconds: float) -> None:
        self.position = int(min(max(0.0, seconds), self.duration_s) * RATE)

    # -- sound --------------------------------------------------------------------------------------

    def render(self, frames: int) -> np.ndarray:
        """The next `frames` (frames × 2 float32); silence once paused or at the end (which pauses)."""
        out = np.zeros((frames, 2), dtype=np.float32)
        if not self.playing or frames <= 0:
            return out
        count = min(frames, self.length - self.position)
        if count <= 0:
            self.playing = False
            return out
        steps = np.arange(1, count + 1, dtype=np.float32)
        for name in self.names:
            start, target = self._gain[name], self._target[name]
            if start == target == 0.0:
                continue
            if start == target:
                gains = None
            else:
                move = np.clip(steps / RAMP_FRAMES, 0.0, 1.0)
                gains = (start + (target - start) * move)[:, None]
                self._gain[name] = target if count >= RAMP_FRAMES else float(gains[-1, 0])
            block = self._parts[name][self.position : self.position + count].astype(np.float32) / 32767.0
            out[:count] += block if gains is None else block * gains
        self.position += count
        if self.position >= self.length:
            self.playing = False
        return out


def load_mixer(stem_set: stems.StemSet, load: Load = _default_load) -> StemMixer:
    """The four parts of a split track, decoded at 48 kHz."""
    return StemMixer({name: load(str(path)) for name, path in stem_set.files.items()})


@dataclass(frozen=True)
class Trigger:
    """What a controller button sends: the port, the channel and the note or CC number."""

    port: str
    channel: str
    kind: str  # "Note" or "CC"
    number: str

    def text(self) -> str:
        return f"{self.kind} {self.number} · ch {self.channel}"

    def to_json(self) -> list[str]:
        return [self.port, self.channel, self.kind, self.number]

    @classmethod
    def from_json(cls, value: object) -> Trigger | None:
        if isinstance(value, list) and len(value) == 4 and all(isinstance(part, str) for part in value):
            return cls(*value)
        return None


def trigger_of(event: object) -> Trigger | None:
    """The trigger of a Note On / Control Change event (a `midi_io.MidiEvent`), else None."""
    kind = {"Note On": "Note", "Note Off": "Note", "Control Change": "CC"}.get(getattr(event, "event_type", ""))
    if kind is None:
        return None
    return Trigger(getattr(event, "port", ""), str(event.channel), kind, str(event.data1))  # type: ignore[attr-defined]


def is_press(event: object) -> bool:
    """A button going down: Note On with a velocity, or a CC at 64 or more (its release sends 0)."""
    kind = getattr(event, "event_type", "")
    try:
        value = int(getattr(event, "data2", "0"))
    except ValueError:
        return False
    return (kind == "Note On" and value > 0) or (kind == "Control Change" and value >= 64)


def clock_text(seconds: float) -> str:
    whole = max(0, int(seconds))
    return f"{whole // 60}:{whole % 60:02d}"


__all__ = ["RAMP_FRAMES", "RATE", "StemMixer", "Trigger", "clock_text", "is_press", "load_mixer", "trigger_of"]
