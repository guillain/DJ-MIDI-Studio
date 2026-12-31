"""Where the beat comes from when the MIDI Clock is not following Ableton Link. Qt-free.

Each source here is a `ableton_link.LinkStateProvider`, so the existing
`LinkClockFollower` sends MIDI Clock from it unchanged, "Start the clock on the
next bar" included:

- `ListeningSource`: the DJ's sound, through `remote_mix.beat_clock.ListeningClock`
  (tempo and beats heard in the sound; which beat is "1" is unknown until the DJ
  says so with `mark_one`).
- `TapSource`: the DJ taps the beat; the first tap of a run is the "1".
- `AutoSource`: Link when another Link app is there, else the sound once it is
  heard clearly, else the taps.

None of them drives the DJ software or reports Play: `playing` stays False, the
clock is started with the follower's Start button, as with Serato's Link.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from statistics import median
from typing import Protocol

from djmidi.ableton_link import LinkState
from djmidi.i18n import QT_TRANSLATE_NOOP

_LOGGER = logging.getLogger(__name__)

LISTENING_CLOCK_SOURCE_NAME = "Listening to the sound (DJ MIDI Studio)"
TAP_CLOCK_SOURCE_NAME = "Tap tempo (DJ MIDI Studio)"
AUTO_CLOCK_SOURCE_NAME = "Automatic: Link, else the sound, else taps (DJ MIDI Studio)"
SET_TEMPO_CLOCK_SOURCE_NAME = "Tempo you set (DJ MIDI Studio)"
SOURCE_NAMES = (AUTO_CLOCK_SOURCE_NAME, SET_TEMPO_CLOCK_SOURCE_NAME, LISTENING_CLOCK_SOURCE_NAME, TAP_CLOCK_SOURCE_NAME)
MIN_SET_BPM, MAX_SET_BPM = 20.0, 300.0

IDLE_TEMPO = 120.0  # what a source says before it knows (the follower needs a tempo > 0)
TAP_RESET_S = 2.0  # a pause this long starts a new run of taps (its first tap is the "1")
TAP_KEEP = 8  # intervals averaged
MIN_TAP_BPM, MAX_TAP_BPM = 40.0, 250.0

# What `AutoSource.describe` says, marked for translation (context "TempoSource").
FOLLOWING_LINK = QT_TRANSLATE_NOOP("TempoSource", "Following Ableton Link ({peers} other app(s))")
FOLLOWING_SOUND = QT_TRANSLATE_NOOP("TempoSource", "Following the sound: {tempo:.1f} BPM")
FOLLOWING_TAPS = QT_TRANSLATE_NOOP("TempoSource", "Following your taps: {tempo:.1f} BPM")
KEEPING = QT_TRANSLATE_NOOP("TempoSource", "No beat source left: keeping {tempo:.1f} BPM")
WAITING = QT_TRANSLATE_NOOP("TempoSource", "Waiting for a beat: play some music or tap the tempo")
ALONE = QT_TRANSLATE_NOOP("TempoSource", "Your own tempo: {tempo:.1f} BPM (no other Link app yet)")


RAMP_SECONDS = 2.0  # a forced tempo glides there, as a pitch fader would: a jump made Serato's decks lose their phase
RAMP_STEP_SECONDS = 0.05


def tempo_ramp(start: float, end: float, seconds: float = RAMP_SECONDS, every: float = RAMP_STEP_SECONDS) -> list[float]:
    """The tempos to send one after the other, `every` seconds apart, to glide from `start` to `end`; ends on `end`."""
    steps = max(1, round(seconds / every))
    if abs(end - start) < 1e-9:
        return [end]
    return [start + (end - start) * (i / steps) for i in range(1, steps)] + [end]


class TempoSource(Protocol):
    def state_at(self, now: float) -> LinkState: ...

    def ready(self, now: float) -> bool: ...

    def close(self) -> None: ...

    def publish_transport(self, is_playing: bool) -> None: ...


class _Snapshot(Protocol):
    tempo: float
    beat: float


class ListeningSource:
    """The beat heard in the DJ's sound. `clock` is a `ListeningClock` (fed elsewhere with the audio);
    `mark_one` says the beat heard now is the first of a bar."""

    def __init__(self, clock, now: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self._now = now
        self._offset = 0.0  # added to the heard beat count so that bar lines fall on multiples of 4

    def _heard(self, now: float) -> _Snapshot | None:
        return self.clock.snapshot(now)

    def ready(self, now: float) -> bool:
        return self._heard(now) is not None

    def mark_one(self, now: float | None = None) -> bool:
        """The nearest beat to now is a "1": the bar lines move onto it. False when nothing is heard yet."""
        now = self._now() if now is None else now
        heard = self._heard(now)
        if heard is None:
            return False
        nearest = round(heard.beat)
        self._offset = -float(nearest)  # that beat becomes 0, a bar line
        return True

    def state_at(self, now: float) -> LinkState:
        heard = self._heard(now)
        if heard is None:
            return LinkState(IDLE_TEMPO, 0.0, False)
        return LinkState(heard.tempo, heard.beat + self._offset, False)

    def publish_transport(self, is_playing: bool) -> None:
        pass  # nothing to tell: the sound is the DJ software's own

    def close(self) -> None:
        pass  # the audio input belongs to whoever feeds the clock


class TapSource:
    """The beat tapped by the DJ: the tempo from the last taps, the beat on the last one, and the
    first tap after a pause is the "1"."""

    def __init__(self, now: Callable[[], float] = time.monotonic) -> None:
        self._now = now
        self._taps: list[float] = []
        self._first_count = 0  # beats counted before the kept taps (they are trimmed)

    def tap(self, now: float | None = None) -> None:
        now = self._now() if now is None else now
        if self._taps and now - self._taps[-1] > TAP_RESET_S:
            self._taps, self._first_count = [], 0
        self._taps.append(now)
        if len(self._taps) > TAP_KEEP + 1:
            self._taps.pop(0)
            self._first_count += 1

    @property
    def tempo(self) -> float | None:
        if len(self._taps) < 2:
            return None
        tempo = 60.0 / median(b - a for a, b in zip(self._taps, self._taps[1:], strict=False))
        return tempo if MIN_TAP_BPM <= tempo <= MAX_TAP_BPM else None

    def ready(self, now: float) -> bool:
        return self.tempo is not None

    def state_at(self, now: float) -> LinkState:
        tempo = self.tempo
        if tempo is None:
            return LinkState(IDLE_TEMPO, 0.0, False)
        last_beat = self._first_count + len(self._taps) - 1  # the first tap of the run is beat 0, a "1"
        return LinkState(tempo, last_beat + (now - self._taps[-1]) * tempo / 60.0, False)

    def publish_transport(self, is_playing: bool) -> None:
        pass

    def close(self) -> None:
        pass


class SetTempoSource:
    """The tempo the DJ types: the app is the clock master. A tempo change keeps the beat where it is (no jump),
    `restart_bar` makes now the 1 of a bar."""

    def __init__(self, tempo: float = IDLE_TEMPO, now: Callable[[], float] = time.monotonic) -> None:
        self._now = now
        self._tempo = min(max(float(tempo), MIN_SET_BPM), MAX_SET_BPM)
        self._anchor_time = now()
        self._anchor_beat = 0.0

    @property
    def tempo(self) -> float:
        return self._tempo

    def set_tempo(self, tempo: float, now: float | None = None) -> None:
        now = self._now() if now is None else now
        self._anchor_beat = self._beat(now)
        self._anchor_time = now
        self._tempo = min(max(float(tempo), MIN_SET_BPM), MAX_SET_BPM)

    def restart_bar(self, now: float | None = None) -> None:
        self._anchor_time = self._now() if now is None else now
        self._anchor_beat = 0.0

    def _beat(self, now: float) -> float:
        return self._anchor_beat + (now - self._anchor_time) * self._tempo / 60.0

    def ready(self, now: float) -> bool:
        return True

    def state_at(self, now: float) -> LinkState:
        return LinkState(self._tempo, self._beat(now), False)

    def publish_transport(self, is_playing: bool) -> None:
        pass

    def close(self) -> None:
        pass


class LinkSource:
    """An `AalinkStateProvider` seen as a source: ready while another Link app is in the session."""

    def __init__(self, provider) -> None:
        self.provider = provider

    def ready(self, now: float) -> bool:
        try:
            return self.provider.num_peers() > 0
        except Exception:  # noqa: BLE001 - a dead Link session is simply not ready
            return False

    def state_at(self, now: float) -> LinkState:
        return self.provider.state_at(now)

    def publish_transport(self, is_playing: bool) -> None:
        self.provider.publish_transport(is_playing)

    def close(self) -> None:
        self.provider.close()


class SharedProvider:
    """One provider used by several Clock routes: closing a route doesn't close it (its owner does).
    Each route used to open its own Link session: four Electribes meant four Link peers whose
    Start/Stop reached each other, and the machines kept restarting (seen live, 2026-12-09)."""

    def __init__(self, provider) -> None:
        self.provider = provider

    def __getattr__(self, name):
        return getattr(self.provider, name)

    def state_at(self, now: float) -> LinkState:
        return self.provider.state_at(now)

    def publish_transport(self, is_playing: bool) -> None:
        self.provider.publish_transport(is_playing)

    def close(self) -> None:
        pass


class AutoSource:
    """The first ready source in order (Link, the sound, the taps), kept while it stays ready. A switch
    moves the beat count on so the clock goes on counting instead of jumping back. When every source
    goes (Link turned off), the last tempo is kept: the machines go on instead of falling back on their own clock."""

    def __init__(self, sources: Sequence[TempoSource], names: Sequence[str] = ()) -> None:
        if not sources:
            raise ValueError("at least one tempo source is needed")
        self.sources = tuple(sources)
        self.names = tuple(names) or tuple(type(s).__name__ for s in sources)
        self.current: int | None = None
        self._offset = 0.0
        self._last_beat: float | None = None
        self._held: tuple[float, float, float, bool] | None = None  # (time, beat, tempo, playing) of the last real beat
        # Started here (Start pressed) with no source ready yet: the app's own Link session gives the beat, at the
        # tempo forced or last shared, instead of the machines waiting for a Link peer (13 s at 180 BPM, 2026-12-31).
        self._started = False

    @property
    def holding(self) -> bool:
        """True while no source is ready and the last tempo is kept."""
        return self.current is None and self._held is not None

    def _pick(self, now: float) -> int | None:
        if self.current is not None and self.sources[self.current].ready(now):
            ready = [i for i, s in enumerate(self.sources) if s.ready(now)]
            # a better source (earlier in the list) takes over as soon as it is ready
            return ready[0] if ready and ready[0] < self.current else self.current
        return next((i for i, s in enumerate(self.sources) if s.ready(now)), None)

    def _own_link(self) -> LinkSource | None:
        return next((source for source in self.sources if isinstance(source, LinkSource)), None)

    def ready(self, now: float) -> bool:
        return self._pick(now) is not None or self._held is not None or (self._started and self._own_link() is not None)

    def state_at(self, now: float) -> LinkState:
        chosen = self._pick(now)
        if chosen is None:
            if self._held is None:
                alone = self._own_link() if self._started else None
                if alone is not None:
                    state = alone.state_at(now)
                    self._last_beat = state.beat
                    return state
                return LinkState(IDLE_TEMPO, self._last_beat or 0.0, False)
            if self.current is not None:
                _LOGGER.info("Tempo source %s gone: keeping %.1f BPM", self.names[self.current], self._held[2])
                self.current = None
            held_at, held_beat, tempo, playing = self._held
            beat = held_beat + (now - held_at) * tempo / 60.0
            self._last_beat = beat
            return LinkState(tempo, beat, playing)
        state = self.sources[chosen].state_at(now)
        if chosen != self.current:
            if self.current is not None or self._last_beat is not None:
                # keep counting from where we were, on the new source's phase
                last = self._last_beat or 0.0
                if self.current is None and self._held is not None:  # back after a gap: where the kept beat is now
                    held_at, held_beat, tempo, _playing = self._held
                    last = held_beat + (now - held_at) * tempo / 60.0
                self._offset = round(last - state.beat)
            _LOGGER.info("Tempo source: %s", self.names[chosen])
            self.current = chosen
        beat = state.beat + self._offset
        self._last_beat = beat
        self._held = (now, beat, state.tempo, state.playing)
        return LinkState(state.tempo, beat, state.playing)

    def describe(self, now: float, translate: Callable[[str], str] = lambda text: text) -> str:
        chosen = self._pick(now)
        source = self.sources[chosen] if chosen is not None else None
        if isinstance(source, LinkSource):
            return translate(FOLLOWING_LINK).format(peers=source.provider.num_peers())
        if isinstance(source, ListeningSource):
            return translate(FOLLOWING_SOUND).format(tempo=source.state_at(now).tempo)
        if isinstance(source, TapSource):
            return translate(FOLLOWING_TAPS).format(tempo=source.state_at(now).tempo)
        if self._held is not None:
            return translate(KEEPING).format(tempo=self._held[2])
        alone = self._own_link() if self._started else None
        if alone is not None:
            return translate(ALONE).format(tempo=alone.state_at(now).tempo)
        return translate(WAITING)

    def publish_transport(self, is_playing: bool) -> None:
        self._started = is_playing
        for source in self.sources:
            source.publish_transport(is_playing)

    def close(self) -> None:
        for source in self.sources:
            source.close()


__all__ = [
    "AUTO_CLOCK_SOURCE_NAME",
    "LISTENING_CLOCK_SOURCE_NAME",
    "RAMP_SECONDS",
    "SET_TEMPO_CLOCK_SOURCE_NAME",
    "SOURCE_NAMES",
    "TAP_CLOCK_SOURCE_NAME",
    "AutoSource",
    "LinkSource",
    "ListeningSource",
    "SetTempoSource",
    "SharedProvider",
    "TapSource",
    "TempoSource",
    "tempo_ramp",
]
