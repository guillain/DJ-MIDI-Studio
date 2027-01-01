"""Inputs that send a stream of messages nobody plays, Qt-free.

On 2026-12-27 a MIDI interface's inputs (MIDI4x4 Midi In 1-3) sent notes and NRPN controls without a stop,
33,000 messages in one recording: Serato learnt one of them instead of the DJ's pad. :class:`NoiseMeter` counts
what each input sends (notes, controls, pitch bend: clock is never an event) and :meth:`NoiseMeter.noisy` names
the ports that kept a high rate over the whole window, so a test or a MIDI Learn can warn before it goes wrong.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

WINDOW_S = 30  # seconds an input must keep the rate up
THRESHOLD = 20.0  # messages a second, on average over the window (a DJ's hands rarely hold that for 30 s)


@dataclass
class NoiseMeter:
    # read when a meter is made, so an expert setting (`tunables`) counts from the next one
    window: int = field(default_factory=lambda: WINDOW_S)
    threshold: float = field(default_factory=lambda: THRESHOLD)
    _seconds: dict[str, deque[list[int]]] = field(default_factory=dict)  # port -> [second, count] oldest first
    _first: dict[str, float] = field(default_factory=dict)  # port -> when it was first heard

    def feed(self, port: str, now: float) -> None:
        second = int(now)
        buckets = self._seconds.setdefault(port, deque())
        self._first.setdefault(port, now)
        if buckets and buckets[-1][0] == second:
            buckets[-1][1] += 1
        else:
            buckets.append([second, 1])
        while buckets and buckets[0][0] <= second - self.window:
            buckets.popleft()

    def noisy(self, now: float) -> list[tuple[str, int]]:
        """(port, messages a second) for every input heard over the whole window at the threshold or more."""
        found = []
        for port, buckets in sorted(self._seconds.items()):
            if now - self._first[port] < self.window:
                continue  # not heard long enough to say
            count = sum(n for second, n in buckets if second > int(now) - self.window)
            rate = count / self.window
            if rate >= self.threshold:
                found.append((port, round(rate)))
        return found


__all__ = ["NoiseMeter"]
