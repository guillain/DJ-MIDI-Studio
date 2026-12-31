"""The Live dashboard's picture of the rig at one instant. Qt-free.

`overview(...)` gathers, from what the app already runs, who keeps time and who
follows:

- the **master**: the beat the MIDI Clock routes follow (Ableton Link and how
  many apps share it, the sound heard, or taps), its tempo and where it is in
  the bar;
- each **Clock route** (a machine the app drives): sending or not, started or
  waiting for its bar, the beat its ticks stand for, its catch-up offset;
- each **MIDI Clock heard** on an input: a machine keeping its own time, i.e. a
  second master unless it follows the same tempo and beat;
- each **controller** heard lately.

`status` says it in one word for the whole rig, with the reason.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from djmidi import sync_check
from djmidi.ableton_link import BEATS_PER_BAR
from djmidi.i18n import QT_TRANSLATE_NOOP

ACTIVE_S = 3.0  # a controller heard within this is "playing"

ALL_SYNC = QT_TRANSLATE_NOOP("LiveOverview", "Everything follows the master")
NO_MASTER = QT_TRANSLATE_NOOP("LiveOverview", "No master: add a Clock route in MIDI Clock")
NO_BEAT = QT_TRANSLATE_NOOP(
    "LiveOverview", "No beat to follow: turn Link on in Serato, play music to the sound listened to, or tap the tempo"
)
LINK_STILL_AT_START = QT_TRANSLATE_NOOP(
    "LiveOverview",
    "Link is still at 120 BPM, the tempo this app opened it with: if your track isn't at 120, "
    "check that your DJ software shares its tempo through Link",
)
LINK_START_TEMPO = 120.0  # ableton_link opens its session at this tempo
NOT_STARTED = QT_TRANSLATE_NOOP("LiveOverview", "Ready: start the clock (button, or your top départ control)")
ROUTE_SILENT = QT_TRANSLATE_NOOP("LiveOverview", "{name} gets no clock")
SECOND_MASTER = QT_TRANSLATE_NOOP("LiveOverview", "{name} keeps its own time at {tempo:.1f} BPM")
OFF_BEAT = QT_TRANSLATE_NOOP("LiveOverview", "{name} is {ms:+.0f} ms off the beat")
SOUNDS_LATE = QT_TRANSLATE_NOOP("LiveOverview", "{name} sounds {ms:.0f} ms late: press ▶ (one tick) {count} time(s)")
SOUNDS_EARLY = QT_TRANSLATE_NOOP("LiveOverview", "{name} sounds {ms:.0f} ms early: press ◀ (one tick) {count} time(s)")


def bar_of(beat: float) -> int:
    """The bar a beat count falls in, from 1."""
    return int(beat // BEATS_PER_BAR) + 1


@dataclass(frozen=True)
class Master:
    name: str
    tempo: float
    beat: float
    peers: int | None = None  # Link apps in the session, when the master is Link
    ready: bool = True  # False: no source gives a beat (no Link app, no sound, no taps), the clock can't start

    @property
    def beat_in_bar(self) -> int:
        """1 to 4."""
        return int(self.beat % BEATS_PER_BAR) + 1

    @property
    def bar(self) -> int:
        return bar_of(self.beat)


@dataclass(frozen=True)
class RouteLine:
    name: str  # where the clock goes
    sending: bool
    started: bool
    waiting: bool
    beat: float | None  # the beat its ticks stand for
    offset_ticks: int
    corrections: int
    heard_ms: float | None = None  # its sound against the master's beat (+ = late), while listened to

    @property
    def heard_state(self) -> str:
        return sync_check.NONE if self.heard_ms is None else sync_check.verdict(offset_ms=self.heard_ms)

    @property
    def beat_in_bar(self) -> int | None:
        return None if self.beat is None else int(self.beat % BEATS_PER_BAR) + 1


@dataclass(frozen=True)
class HeardClock:
    port: str
    tempo: float
    offset_ms: float
    state: str  # sync_check verdict against the master


@dataclass(frozen=True)
class ControllerLine:
    port: str
    seconds_ago: float
    last_message: str = ""  # "Note On · ch 1 · 12 · 127"
    channels: tuple[int, ...] = ()  # every MIDI channel heard from it
    decks: tuple[int | None, int | None] | None = None  # (left, right) deck layer, when it says

    @property
    def active(self) -> bool:
        return self.seconds_ago <= ACTIVE_S


@dataclass(frozen=True)
class VirtualControllerLine:
    """A controller shared in Mix Together: a Designer surface every DJ plays."""

    name: str
    shared_by: str  # the DJ sharing it, "" = you
    controls: int
    djs: tuple[str, ...] = ()  # the other DJs connected
    port: str = ""  # where its moves play here ("" = nowhere)
    plays_others: bool = False  # the others' moves play in my DJ software too
    last_move: str = ""  # "PLAY · 127 · DJ 2"
    seconds_ago: float = math.inf

    @property
    def active(self) -> bool:
        return self.seconds_ago <= ACTIVE_S


@dataclass
class Overview:
    master: Master | None
    routes: list[RouteLine] = field(default_factory=list)
    clocks: list[HeardClock] = field(default_factory=list)
    controllers: list[ControllerLine] = field(default_factory=list)
    virtual: list[VirtualControllerLine] = field(default_factory=list)


def ticks_to_fix(offset_ms: float, tempo: float) -> int:
    """How many clock ticks bring a sound `offset_ms` late (+) back on the beat (at least 1)."""
    tick_ms = 60_000.0 / tempo / 24
    return max(1, round(abs(offset_ms) / tick_ms))


class AutoCatchUp:
    """Corrects the machine listened to by itself: after `SETTLE_S` of readings (none in the `COOLDOWN_S`
    after a correction, while the listener hears the change), the median offset beyond the ok verdict gives
    the ticks to move it by. At most `MAX_TICKS` at once: more is a whole beat off, which the sound can't
    tell from the next beat (◀◀ / ▶▶, one beat)."""

    SETTLE_S = 2.0
    COOLDOWN_S = 3.0
    MAX_TICKS = 6

    def __init__(self) -> None:
        self._readings: list[tuple[float, float]] = []
        self._quiet_until = 0.0

    def reset(self) -> None:
        self._readings.clear()
        self._quiet_until = 0.0

    def feed(self, now: float, heard_ms: float | None, tempo: float | None) -> int:
        """Ticks to nudge the route by now (+ = earlier, for a late machine), 0 for none."""
        if heard_ms is None or not tempo or now < self._quiet_until:
            return 0
        self._readings.append((now, heard_ms))
        if now - self._readings[0][0] < self.SETTLE_S:
            return 0
        values = sorted(ms for _t, ms in self._readings)
        median = values[len(values) // 2]
        self._readings.clear()
        if sync_check.verdict(offset_ms=median) == sync_check.OK:
            return 0
        ticks = min(self.MAX_TICKS, ticks_to_fix(median, tempo))
        self._quiet_until = now + self.COOLDOWN_S
        return ticks if median > 0 else -ticks


def route_line(follower, now: float, heard_ms: float | None = None) -> RouteLine:
    position = follower.sent_position(now=now) if hasattr(follower, "sent_position") else None
    return RouteLine(
        name=", ".join(follower.destination_port_ids),
        sending=follower.clock_active(now),
        started=bool(getattr(follower, "started_here", False)) or bool(getattr(follower, "running", False)),
        waiting=bool(getattr(follower, "waiting_for_bar", False)),
        beat=position[1] if position else None,
        offset_ticks=round(getattr(follower, "beat_offset", 0.0) * 24),
        corrections=getattr(follower, "corrections", 0),
        heard_ms=heard_ms,
    )


def heard_clock(port: str, reading: sync_check.ClockReading, master: Master | None) -> HeardClock:
    state = sync_check.verdict(
        tempo=reading.tempo,
        reference_tempo=master.tempo if master else None,
        offset_ms=reading.grid_ms,
        jitter_ms=reading.jitter_ms,
    )
    return HeardClock(port, reading.tempo, reading.grid_ms, state)


def status(view: Overview, translate=lambda text: text) -> tuple[str, str]:
    """(sync_check verdict, reason) for the whole rig: the worst thing first."""
    if view.master is None:
        return sync_check.NONE, translate(NO_MASTER)
    if not view.master.ready and view.routes:
        return sync_check.OFF, translate(NO_BEAT)
    for clock in view.clocks:
        if clock.state == sync_check.OFF:
            return sync_check.OFF, translate(SECOND_MASTER).format(name=clock.port, tempo=clock.tempo)
    started = [route for route in view.routes if route.started or route.waiting]
    if view.routes and not started:
        return sync_check.CHECK, translate(NOT_STARTED)
    for route in started:
        if not route.sending and not route.waiting:
            return sync_check.OFF, translate(ROUTE_SILENT).format(name=route.name)
    for route in started:
        if route.heard_ms is not None and route.heard_state in (sync_check.CHECK, sync_check.OFF):
            text = SOUNDS_LATE if route.heard_ms > 0 else SOUNDS_EARLY
            count = ticks_to_fix(route.heard_ms, view.master.tempo)
            return route.heard_state, translate(text).format(name=route.name, ms=abs(route.heard_ms), count=count)
    for clock in view.clocks:
        if clock.state == sync_check.CHECK:
            return sync_check.CHECK, translate(OFF_BEAT).format(name=clock.port, ms=clock.offset_ms)
    master = view.master
    if started and master.peers and abs(master.tempo - LINK_START_TEMPO) < 0.01:
        return sync_check.CHECK, translate(LINK_STILL_AT_START)
    return sync_check.OK, translate(ALL_SYNC)


__all__ = [
    "AutoCatchUp",
    "ControllerLine",
    "HeardClock",
    "Master",
    "Overview",
    "RouteLine",
    "VirtualControllerLine",
    "bar_of",
    "heard_clock",
    "route_line",
    "status",
    "ticks_to_fix",
]
