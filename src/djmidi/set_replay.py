"""Replay a recorded set on screen (Studio phase 4, #806): the presses, knobs and jogs of the recording played back in
order, at a chosen speed, from any moment. Qt-free: :class:`SetReplay` only says which events are due; the GUI shows
them on the controllers' schematics. Nothing is ever sent to a controller or to the DJ software."""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field

from djmidi.set_analysis import CLOCK, SetEvent, controller_of

SPEEDS = (1, 2, 4, 8, 16)
# A jump in the recording (a seek, or a long pause at 16×) shows at most this many events at once.
MAX_BURST = 200


@dataclass
class SetReplay:
    events: list[SetEvent]
    position: float = 0.0  # seconds from the set's start
    speed: int = 1
    playing: bool = False
    _times: list[float] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.events = sorted((e for e in self.events if e.kind != CLOCK), key=lambda e: e.t)
        self.start_t = self.events[0].t if self.events else 0.0
        self._times = [e.t - self.start_t for e in self.events]

    @property
    def duration_s(self) -> float:
        return self._times[-1] if self._times else 0.0

    def controllers(self) -> list[str]:
        """The catalog controllers heard in the set, in the order they first play."""
        seen: list[str] = []
        for event in self.events:
            name = controller_of(event.port)
            if name and name not in seen:
                seen.append(name)
        return seen

    def seek(self, position: float) -> None:
        """Moves to ``position`` without showing what lies between."""
        self.position = min(max(position, 0.0), self.duration_s)

    def advance(self, wall_s: float) -> list[SetEvent]:
        """The events played during ``wall_s`` seconds of real time at the current speed; stops at the end."""
        if not self.playing or wall_s <= 0:
            return []
        old = self.position
        self.position = min(old + wall_s * self.speed, self.duration_s)
        if self.position >= self.duration_s:
            self.playing = False
        due = self.between(old, self.position)
        return due[-MAX_BURST:]

    def between(self, after: float, upto: float) -> list[SetEvent]:
        first = bisect.bisect_right(self._times, after) if after > 0 else 0
        last = bisect.bisect_right(self._times, upto)
        return self.events[first:last]


def clock_text(seconds: float) -> str:
    """90.5 → "1:30"; 3725 → "1:02:05"."""
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"

