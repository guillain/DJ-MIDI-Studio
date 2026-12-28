"""Ableton Link follower and MIDI Clock generator.

The Link transport is deliberately isolated behind ``LinkStateProvider``.  This
keeps the scheduler deterministic in tests while the desktop build uses the
native Link binding through the standard project dependency set.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from math import ceil, floor
from typing import Protocol

from djmidi.midi_api import MidiMessage
from djmidi.midi_clock import ClockStats

_LOGGER = logging.getLogger(__name__)

ABLETON_LINK_CLOCK_SOURCE_NAME = "Ableton Link (DJ MIDI Studio)"
PPQN = 24
BEATS_PER_BAR = 4
# The ticks follow the source's beat: a tick more than this far (in beats) from where the source puts
# it is moved back onto the source's grid. Link holds its phase well under it; a listening or tapped
# source moves more.
PHASE_TOLERANCE_BEATS = 0.02
# Beyond this the source jumped (a new tap run, another source): the count starts again from there.
JUMP_BEATS = 1.0


@dataclass(frozen=True)
class LinkState:
    tempo: float
    beat: float
    playing: bool


class LinkStateProvider(Protocol):
    def state_at(self, now: float) -> LinkState: ...

    def close(self) -> None: ...

    def publish_transport(self, is_playing: bool) -> None: ...


class LinkBackendUnavailable(RuntimeError):
    """Raised when the native Ableton Link binding cannot be loaded."""


class AalinkStateProvider:
    """Bridge the asyncio-based ``aalink`` package to the Qt polling thread."""

    def __init__(self, tempo: float = 120.0) -> None:
        try:
            from aalink import Link  # type: ignore[import-not-found]
        except ImportError as exc:
            _LOGGER.error("aalink package is not installed; Ableton Link is unavailable: %s", exc)
            raise LinkBackendUnavailable(
                "Ableton Link support requires the bundled 'aalink' package"
            ) from exc
        self._link_type = Link
        self._link = None
        self._error: BaseException | None = None
        self._closed = threading.Event()
        self._ready = threading.Event()
        self._thread = threading.Thread(
            target=self._run_link_loop,
            args=(tempo,),
            name="djmidi-aalink",
            daemon=True,
        )
        _LOGGER.debug("Starting aalink session thread (initial tempo=%s)", tempo)
        self._thread.start()
        if not self._ready.wait(timeout=5.0):
            _LOGGER.error("aalink initialization timed out after 5.0s")
            self.close()
            raise LinkBackendUnavailable("aalink initialization timed out")
        if self._error is not None:
            error = self._error
            _LOGGER.error("aalink initialization failed: %s", error, exc_info=error)
            self.close()
            raise LinkBackendUnavailable(f"aalink initialization failed: {error}") from error
        _LOGGER.info("Ableton Link session ready")

    def _run_link_loop(self, tempo: float) -> None:
        async def serve() -> None:
            try:
                self._link = self._link_type(tempo)
                enabled = getattr(type(self._link), "enabled", None)
                if enabled is not None or hasattr(self._link, "enabled"):
                    self._link.enabled = True
                else:
                    for method in ("enable", "start"):
                        callback = getattr(self._link, method, None)
                        if callback is not None:
                            callback()
                # Start Stop Sync is a separate per-peer opt-in on top of plain
                # Link: a peer that hasn't enabled it neither sends nor receives
                # Start/Stop over the network, even if every other peer (e.g.
                # Ableton Live with its own Start Stop Sync toggle on) does.
                # Without this, `state_at().playing` can never become True from
                # a real remote peer no matter what that peer does -- confirmed
                # on real hardware, see TODO.md.
                if hasattr(self._link, "start_stop_sync_enabled"):
                    self._link.start_stop_sync_enabled = True
                # The beat is read in bars of BEATS_PER_BAR, as Serato shares them: aalink's quantum is 1 by
                # default, and with it the beat's place in the bar is the app's own -- seen live 2026-12-18:
                # about one beat off Serato's bar, so the Electribes started their 1 on another beat.
                if hasattr(type(self._link), "quantum") or hasattr(self._link, "quantum"):
                    self._link.quantum = float(BEATS_PER_BAR)
                self._ready.set()
                await asyncio.to_thread(self._closed.wait)
            except BaseException as exc:  # noqa: BLE001 - propagate backend diagnostics
                self._error = exc
                self._ready.set()

        asyncio.run(serve())

    def state_at(self, now: float) -> LinkState:
        link = self._link
        if link is None:
            raise LinkBackendUnavailable("aalink Link session is not initialized")
        tempo = getattr(link, "tempo", None)
        beat = getattr(link, "beat", None)
        playing = getattr(link, "playing", None)
        if tempo is not None and beat is not None and playing is not None:
            return LinkState(
                tempo=float(tempo),
                beat=float(beat() if callable(beat) else beat),
                playing=bool(playing() if callable(playing) else playing),
            )
        capture = getattr(self._link, "captureSessionState", None) or getattr(
            link, "capture_session_state", None
        )
        if capture is None:
            _LOGGER.error("aalink Link object exposes neither tempo/beat nor session-state capture")
            raise LinkBackendUnavailable("aalink does not expose session-state capture")
        state = capture()
        tempo = float(state.tempo)
        is_playing = getattr(state, "isPlaying", None) or getattr(state, "is_playing", None)
        playing = bool(is_playing() if callable(is_playing) else is_playing)
        beat_at_time = getattr(state, "beatAtTime", None) or getattr(state, "beat_at_time", None)
        if beat_at_time is None:
            _LOGGER.error("aalink session state exposes no beat-at-time accessor")
            raise LinkBackendUnavailable("aalink does not expose beat-at-time")
        return LinkState(tempo=tempo, beat=float(beat_at_time(now, 4.0)), playing=playing)

    def set_tempo(self, tempo: float) -> None:
        """Propose a tempo to the Link session (the remote-mix bridge)."""
        link = self._link
        if link is None:
            raise LinkBackendUnavailable("aalink Link session is not initialized")
        link.tempo = float(tempo)

    def force_beat(self, beat: float) -> None:
        """Move the session's beat to ``beat`` now, for every peer -- only the
        remote-mix bridge does this, to put two homes on one beat."""
        link = self._link
        if link is None:
            raise LinkBackendUnavailable("aalink Link session is not initialized")
        link.force_beat(float(beat))

    def num_peers(self) -> int:
        """How many other Link apps share this session (0 when unknown)."""
        value = getattr(self._link, "num_peers", None)
        try:
            return int(value() if callable(value) else value or 0)
        except (TypeError, ValueError):
            return 0

    def publish_transport(self, is_playing: bool) -> None:
        """Publish a locally-observed transport state onto this Link session.

        Used by the Serato Clock -> Link bridge: Serato's own Link integration
        only ever publishes tempo, never Start/Stop (confirmed on real hardware
        -- see TODO.md), so this lets Start/Stop captured from Serato's MIDI
        Clock output stand in for it, making it visible to this session's own
        ``playing``/``beat`` state and to every other Link peer.
        """
        link = self._link
        if link is None:
            raise LinkBackendUnavailable("aalink Link session is not initialized")
        setter = getattr(link, "set_is_playing_and_request_beat_at_time", None)
        if setter is None:
            _LOGGER.error("aalink Link object exposes no way to publish transport state")
            raise LinkBackendUnavailable("aalink does not support publishing transport state")
        beat = getattr(link, "beat", 0.0)
        beat = beat() if callable(beat) else beat
        time_value = link.time
        time_value = time_value() if callable(time_value) else time_value
        setter(bool(is_playing), time_value, float(beat if beat is not None else 0.0))

    def close(self) -> None:
        self._closed.set()
        thread = getattr(self, "_thread", None)
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2.0)


def next_bar_of(beat: float) -> float:
    """The first bar line (a multiple of `BEATS_PER_BAR`) after `beat`."""
    return (floor(beat / BEATS_PER_BAR + 1e-9) + 1) * BEATS_PER_BAR


class LinkClockFollower:
    """Follows Link tempo/phase and emits standard MIDI Clock at 24 PPQN.

    Link remains authoritative: this class never calls a tempo setter.  The
    provider's monotonic beat position determines tick scheduling, while
    transport transitions generate Start/Continue/Stop exactly once.
    """

    def __init__(
        self,
        destination_port_ids: list[str],
        provider: LinkStateProvider,
        *,
        source_port_id: str = ABLETON_LINK_CLOCK_SOURCE_NAME,
        clock_fn=time.monotonic,
    ) -> None:
        if not destination_port_ids:
            raise ValueError("at least one Link Clock destination is required")
        if len(set(destination_port_ids)) != len(destination_port_ids):
            raise ValueError("Link Clock destinations must be unique")
        self.source_port_id = source_port_id
        self.destination_port_ids = tuple(destination_port_ids)
        self.provider = provider
        self.clock_fn = clock_fn
        self.running = False
        self.stats = ClockStats()
        self._last_playing = False
        self._next_tick: float | None = None
        self._last_tick: float | None = None
        # Our own Start/Stop (the "Start the clock" button): Serato's Link only
        # shares tempo and phase, so without this no Start ever comes unless
        # another Link app (Ableton Live) gives it.
        self._started_here = False
        self._start_at_beat: float | None = None
        # The beat the first tick after Start stands for, and the ticks sent since: tick n is due on
        # beat origin + n / PPQN of the source.
        self._origin_beat: float | None = None
        self._ticks = 0
        self.corrections = 0  # times the ticks were moved back onto the source's beat
        # Catch-up (Live dashboard): beats added to the source's for this route only, when the gear it
        # drives sits off the beat; `nudge` moves it a tick at a time.
        self.beat_offset = 0.0
        # Ticks while stopped (MIDI allows Clock without Start): the machine measures the tempo before the
        # Start, so it plays its first beat in time instead of settling on the tempo after it.
        self.clock_while_stopped = False
        self._idle_tick: int | None = None  # the last source tick sent while stopped

    @property
    def started_here(self) -> bool:
        return self._started_here

    @property
    def waiting_for_bar(self) -> bool:
        """Started here, Start not sent yet: waiting for the next downbeat."""
        return self._start_at_beat is not None

    def start_on_next_bar(self, *, now: float | None = None, at_beat: float | None = None) -> None:
        """Start the clock ourselves, on the session's next bar line, so the
        gear we drive counts its bar 1 on the DJ software's downbeat. `at_beat` = a bar line read once
        for every route (`next_bar_of`): each route reading the beat on its own made them aim at
        different bars (publishing Start moves Link's beat count by a bar)."""
        now = self.clock_fn() if now is None else now
        self._started_here = True
        if at_beat is None:
            at_beat = next_bar_of(self.provider.state_at(now).beat)
        state_beat = self.provider.state_at(now).beat
        self._start_at_beat = at_beat
        _LOGGER.info("Clock started here: Start on beat %.0f (now %.3f)", self._start_at_beat, state_beat)
        self._publish_quietly(True)

    def stop_here(self) -> None:
        """Stop the clock started with :meth:`start_on_next_bar`."""
        self._started_here = False
        self._start_at_beat = None
        _LOGGER.info("Clock stopped here")
        self._publish_quietly(False)

    def _publish_quietly(self, is_playing: bool) -> None:
        # Other Link peers with Start Stop Sync follow too; our own clock never
        # depends on it (Serato ignores transport).
        try:
            self.provider.publish_transport(is_playing)
        except Exception:  # the local clock works without it
            _LOGGER.debug("Link transport publish failed (playing=%s)", is_playing, exc_info=True)

    def nudge(self, ticks: int = 1) -> float:
        """Move this route's beat by `ticks` clock ticks (+ = the gear plays earlier); returns the offset."""
        self.beat_offset += ticks / PPQN
        _LOGGER.info("Clock to %s nudged %+d tick(s): offset %.3f beat", self.destination_port_ids, ticks, self.beat_offset)
        return self.beat_offset

    def nudge_beats(self, beats: int = 1) -> float:
        """Move this route by whole beats (+ = the gear plays earlier): a machine a beat late or early."""
        return self.nudge(beats * PPQN)

    def resync(self, *, now: float | None = None, at_beat: float | None = None) -> None:
        """Start again on the source's next bar, offset cleared: Stop now, Start on the 1."""
        self.beat_offset = 0.0
        self._last_playing = False
        self._next_tick = None
        self._origin_beat = None
        self.running = False
        self._resync_stop = True
        self.start_on_next_bar(now=now, at_beat=at_beat)

    _resync_stop = False

    def sent_position(self, *, now: float | None = None) -> tuple[float, float] | None:
        """(tempo, beat) this route's ticks stand for now, or None when it isn't sending."""
        if not self.running or self._origin_beat is None or self._last_tick is None:
            return None
        now = self.clock_fn() if now is None else now
        state = self.provider.state_at(now)
        beat_of_last = self._origin_beat + (self._ticks - 1) / PPQN
        return state.tempo, beat_of_last + (now - self._last_tick) * state.tempo / 60.0

    def poll(self, send, *, now: float | None = None) -> int:
        now = self.clock_fn() if now is None else now
        state = self.provider.state_at(now)
        if self.beat_offset:
            state = LinkState(state.tempo, state.beat + self.beat_offset, state.playing)
        if self._resync_stop:
            self._resync_stop = False
            self._emit(0xFC, now, send)
        if state.tempo <= 0:
            raise ValueError("Ableton Link tempo must be positive")
        count = 0
        playing = state.playing or self._started_here
        if self._start_at_beat is not None:
            # the bar line of the route's own beat (offset included)
            to_bar = (self._start_at_beat - state.beat) * 60.0 / state.tempo
            if to_bar > 60.0 / state.tempo / PPQN:
                playing = False  # not yet: Start goes out just before the bar
            else:
                self._start_at_beat = None
                if not self._last_playing:
                    count += self._emit(0xFA, now, send)
                    self.running = True
                    self._next_tick = now + max(0.0, to_bar)
                    self._origin_beat, self._ticks = state.beat + max(0.0, to_bar) * state.tempo / 60.0, 0
                    self._last_playing = True
        state = LinkState(tempo=state.tempo, beat=state.beat, playing=playing)
        if state.playing and not self._last_playing:
            status = 0xFA if self._next_tick is None else 0xFB
            _LOGGER.debug(
                "Link transport started (tempo=%.2f, beat=%.3f) -> emitting %s to %s",
                state.tempo,
                state.beat,
                "Start" if status == 0xFA else "Continue",
                self.destination_port_ids,
            )
            count += self._emit(status, now, send)
            self.running = True
            # Align the first tick to Link's current beat phase.  A Link beat
            # is a quarter-note by convention here, and MIDI Clock has 24
            # ticks per beat.
            beat_ticks = state.beat * PPQN
            self._next_tick = now + (ceil(beat_ticks - 1e-9) - beat_ticks) * (
                60.0 / state.tempo / PPQN
            )
            self._origin_beat, self._ticks = ceil(beat_ticks - 1e-9) / PPQN, 0
        elif not state.playing and self._last_playing:
            _LOGGER.debug("Link transport stopped -> emitting Stop to %s", self.destination_port_ids)
            count += self._emit(0xFC, now, send)
            self.running = False
            self._next_tick = None
            self._origin_beat = None
        self._last_playing = state.playing
        if not state.playing:
            if self.clock_while_stopped:
                count += self._tick_while_stopped(state, now, send)
            return count
        self._idle_tick = None

        interval = 60.0 / state.tempo / PPQN
        if self._next_tick is None:
            self._next_tick = now
        if self._origin_beat is None:
            self._origin_beat, self._ticks = state.beat + (self._next_tick - now) * state.tempo / 60.0, 0
        self._follow_phase(state, now)
        # Bound catch-up after a GUI pause; never emit a burst of stale ticks.
        if now - self._next_tick > interval * 4:
            self._next_tick = now
            self._origin_beat, self._ticks = state.beat, 0
        while self._next_tick <= now:
            count += self._emit(0xF8, self._next_tick, send)
            self._next_tick += interval
        return count

    def _tick_while_stopped(self, state: LinkState, now: float, send) -> int:
        """Clock ticks on the source's tick grid, no Start: each tick of the source passed since the last
        poll (at most four: after a pause the count starts again rather than sending a burst)."""
        tick = floor(state.beat * PPQN + 1e-9)
        if self._idle_tick is None or not 0 <= tick - self._idle_tick <= 4:
            self._idle_tick = tick - 1 if self._idle_tick is None else tick
            if self._idle_tick == tick:
                return 0
        count = 0
        while self._idle_tick < tick:
            self._idle_tick += 1
            count += self._emit(0xF8, now, send)
        return count

    def _follow_phase(self, state: LinkState, now: float) -> None:
        """Keep the next tick on the source's beat: moved when it is more than the tolerance off, the
        count started again when the source jumped."""
        if self._next_tick is None or self._origin_beat is None:
            return
        beat_of_next = self._origin_beat + self._ticks / PPQN
        due = now + (beat_of_next - state.beat) * 60.0 / state.tempo
        off_beats = (self._next_tick - due) * state.tempo / 60.0
        if abs(off_beats) <= PHASE_TOLERANCE_BEATS:
            return
        self.corrections += 1
        if abs(off_beats) > JUMP_BEATS or due < now - 4 * 60.0 / state.tempo / PPQN:
            beat_ticks = state.beat * PPQN
            self._next_tick = now + (ceil(beat_ticks - 1e-9) - beat_ticks) * 60.0 / state.tempo / PPQN
            self._origin_beat, self._ticks = ceil(beat_ticks - 1e-9) / PPQN, 0
            _LOGGER.debug("Clock source jumped %.2f beats: ticks counted again from beat %.3f", off_beats, state.beat)
            return
        self._next_tick = due  # already due: the loop below sends it now, the next ones on the grid

    def _emit(self, status: int, timestamp: float, send) -> int:
        message = MidiMessage(bytes((status,)), timestamp, self.source_port_id)
        for destination in self.destination_port_ids:
            send(destination, message)
        self.stats.forwarded += len(self.destination_port_ids)
        self.stats.last_message_time = timestamp
        self.stats.last_message_status = status
        if status == 0xF8:
            self.stats.last_clock_time = timestamp
            self._last_tick = timestamp
            self._ticks += 1
        return len(self.destination_port_ids)

    def clock_active(self, now: float, *, timeout_s: float = 0.5) -> bool:
        last = self.stats.last_clock_time
        return last is not None and now - last <= timeout_s

    def publish_transport(self, is_playing: bool) -> None:
        """Forward a bridged transport state (e.g. from Serato's own MIDI
        Clock output) to this follower's underlying Link session."""
        self.provider.publish_transport(is_playing)

    def close(self) -> None:
        _LOGGER.debug("Closing Link follower for %s", self.destination_port_ids)
        self.provider.close()

    def reset(self) -> None:
        """Reset the generated transport boundary for the next routing run."""
        self.running = False
        self._last_playing = False
        self._next_tick = None
        self._started_here = False
        self._start_at_beat = None
        self._origin_beat = None
        self._ticks = 0


class AppLinkSession:
    """The app's one Ableton Link session, shared by every module that reads the clock (MIDI Clock routes,
    click, Live Dashboard, Sync Console, Mix Together): one peer in the session, one beat read the same way
    (in bars of `BEATS_PER_BAR`). Get it with `open_app_session`; `close` releases this user only."""

    def __init__(self, provider) -> None:
        self._provider = provider
        self._open = True

    def __getattr__(self, name):
        return getattr(self._provider, name)

    def state_at(self, now: float) -> LinkState:
        return self._provider.state_at(now)

    def publish_transport(self, is_playing: bool) -> None:
        self._provider.publish_transport(is_playing)

    def close(self) -> None:
        global _APP_PROVIDER, _APP_USERS
        if not self._open:
            return
        self._open = False
        _APP_USERS -= 1
        if _APP_USERS <= 0 and _APP_PROVIDER is self._provider:
            _APP_PROVIDER, _APP_USERS = None, 0
            self._provider.close()


_APP_PROVIDER = None
_APP_USERS = 0


def open_app_session(factory: Callable[[], object] | None = None) -> AppLinkSession:
    """A handle on the app's Link session, opened on first use (`factory`, default `AalinkStateProvider`);
    raises `LinkBackendUnavailable` when Link can't start."""
    global _APP_PROVIDER, _APP_USERS
    if _APP_PROVIDER is None:
        _APP_PROVIDER = (factory or AalinkStateProvider)()
        _APP_USERS = 0
    _APP_USERS += 1
    return AppLinkSession(_APP_PROVIDER)


def reset_app_session() -> None:
    """Forget the app's session without closing it (tests: each starts with none)."""
    global _APP_PROVIDER, _APP_USERS
    _APP_PROVIDER, _APP_USERS = None, 0


__all__ = [
    "ABLETON_LINK_CLOCK_SOURCE_NAME",
    "BEATS_PER_BAR",
    "AalinkStateProvider",
    "AppLinkSession",
    "LinkBackendUnavailable",
    "LinkClockFollower",
    "LinkState",
    "LinkStateProvider",
    "next_bar_of",
    "open_app_session",
    "reset_app_session",
]
