"""Is everything on the same beat? Measures for the Sync console. Qt-free.

The reference is the beat the MIDI Clock routes follow (Link, the sound, taps:
any `ableton_link.LinkStateProvider`). Against it:

- `ClockMeter`: a MIDI Clock heard on an input (gear that sends one, or sends
  ours back): its tempo, how even its ticks are, and how far its ticks sit from
  the reference's 1/24-beat grid.
- `beat_offset_ms`: where a beat heard in a machine's sound (`ListeningClock`)
  falls against the reference's beat.
- `verdict`: ok / check / off from those numbers, with the thresholds below.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from itertools import pairwise

from djmidi.ableton_link import PPQN
from djmidi.i18n import QT_TRANSLATE_NOOP

OK, CHECK, OFF, NONE = "ok", "check", "off", "none"
TEMPO_OK_BPM = 0.1  # a clock this close in tempo follows the reference
TEMPO_CHECK_BPM = 1.0
OFFSET_OK_MS = 5.0  # a beat this close is together for the ear
OFFSET_CHECK_MS = 15.0
JITTER_CHECK_MS = 3.0
KEEP_TICKS = PPQN * 16  # four bars of ticks measured

VERDICT_TEXT = {
    OK: QT_TRANSLATE_NOOP("SyncCheck", "Aligned"),
    CHECK: QT_TRANSLATE_NOOP("SyncCheck", "Close: check by ear"),
    OFF: QT_TRANSLATE_NOOP("SyncCheck", "Not aligned"),
    NONE: QT_TRANSLATE_NOOP("SyncCheck", "Nothing measured yet"),
}


@dataclass(frozen=True)
class ClockReading:
    tempo: float
    jitter_ms: float  # standard deviation of the tick intervals
    grid_ms: float  # mean distance of the ticks from the reference's tick grid (+ = late)
    ticks: int


class ClockMeter:
    """Feed it the times of the clock ticks heard on one input (`tick`), with the reference's beat at
    each; `reading` once there are enough."""

    def __init__(self) -> None:
        self._ticks: list[tuple[float, float, float]] = []  # (time, reference beat, reference tempo)
        self.last_tick = float("-inf")

    def tick(self, at: float, reference_beat: float | None = None, reference_tempo: float | None = None) -> None:
        self.last_tick = at
        self._ticks.append((at, reference_beat if reference_beat is not None else float("nan"), reference_tempo or 0.0))
        if len(self._ticks) > KEEP_TICKS:
            del self._ticks[0]

    def reading(self) -> ClockReading | None:
        if len(self._ticks) < PPQN * 2:
            return None
        times = [t for t, _b, _tp in self._ticks]
        gaps = [b - a for a, b in pairwise(times)]
        mean_gap = statistics.fmean(gaps)
        offsets = []
        for _t, beat, tempo in self._ticks:
            if tempo > 0 and not math.isnan(beat):  # a reference was given
                frac = (beat * PPQN) % 1.0
                # the reference passed the grid `frac` ticks ago: the tick came that late
                offsets.append((frac if frac <= 0.5 else frac - 1.0) * 60.0 / tempo / PPQN * 1000.0)
        return ClockReading(
            tempo=60.0 / (mean_gap * PPQN),
            jitter_ms=statistics.pstdev(gaps) * 1000.0,
            grid_ms=statistics.fmean(offsets) if offsets else float("nan"),
            ticks=len(self._ticks),
        )


def beat_offset_ms(heard_beat: float, reference_beat: float, tempo: float) -> float:
    """How late (+) a beat heard at the same instant as the reference's `reference_beat` is, in ms,
    within half a beat either way."""
    gap = (reference_beat - heard_beat) % 1.0
    if gap > 0.5:
        gap -= 1.0
    return gap * 60.0 / tempo * 1000.0


def verdict(*, tempo: float | None = None, reference_tempo: float | None = None, offset_ms: float | None = None,
            jitter_ms: float | None = None) -> str:
    """ok / check / off from whatever was measured; `none` when nothing was."""
    worst = NONE
    order = {NONE: 0, OK: 1, CHECK: 2, OFF: 3}

    def worse(level: str) -> None:
        nonlocal worst
        if order[level] > order[worst]:
            worst = level

    if tempo is not None and reference_tempo:
        gap = abs(tempo - reference_tempo)
        worse(OK if gap <= TEMPO_OK_BPM else CHECK if gap <= TEMPO_CHECK_BPM else OFF)
    if offset_ms is not None and not math.isnan(offset_ms):
        size = abs(offset_ms)
        worse(OK if size <= OFFSET_OK_MS else CHECK if size <= OFFSET_CHECK_MS else OFF)
    if jitter_ms is not None:
        worse(OK if jitter_ms <= JITTER_CHECK_MS else CHECK)
    return worst


__all__ = [
    "CHECK",
    "NONE",
    "OFF",
    "OK",
    "VERDICT_TEXT",
    "ClockMeter",
    "ClockReading",
    "beat_offset_ms",
    "verdict",
]
