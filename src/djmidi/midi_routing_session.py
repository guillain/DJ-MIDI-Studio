"""Controlled physical execution for configured MIDI routes."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable
from typing import Any

import mido

from djmidi import midi_io
from djmidi.ableton_link import LinkClockFollower
from djmidi.midi_api import MidiMessage
from djmidi.midi_clock import MidiClockMirror
from djmidi.midi_io import notify_sent
from djmidi.midi_router import MidiRouter

_LOGGER = logging.getLogger(__name__)
CLOCK_TICK = 0xF8

InputOpener = Callable[[str], Any]
OutputOpener = Callable[[str], Any]
SERATO_CLOCK_INPUT_NAME = "DJ MIDI Studio Serato Clock In"

_REALTIME_START = 0xFA
_REALTIME_CONTINUE = 0xFB
_REALTIME_STOP = 0xFC
_REALTIME_CLOCK = 0xF8


class MidiRoutingSession:
    """Poll open MIDI inputs and forward messages through a :class:`MidiRouter`.

    The openers are injectable so routing behavior can be tested without MIDI
    hardware. Physical routing is deliberately opt-in and this class never
    opens a port until :meth:`start` is called.
    """

    def __init__(
        self,
        router: MidiRouter,
        *,
        input_opener: InputOpener = mido.open_input,
        output_opener: OutputOpener = midi_io.open_output,
        clock_mirror: MidiClockMirror | None = None,
        clock_mirrors: Iterable[MidiClockMirror] | None = None,
        virtual_input_ids: Iterable[str] = (),
        virtual_input_opener: InputOpener | None = None,
        link_followers: Iterable[LinkClockFollower] = (),
        virtual_output_ids: Iterable[str] = (),
        virtual_output_opener: OutputOpener | None = None,
    ) -> None:
        self.router = router
        self._input_opener = input_opener
        self._output_opener = output_opener
        self._virtual_input_opener = virtual_input_opener or (
            lambda name: mido.open_input(name, virtual=True)
        )
        self._virtual_input_ids = frozenset(virtual_input_ids)
        # Outputs this app creates (the remapper's port the DJ software reads, issue #368).
        self._virtual_output_opener = virtual_output_opener or (
            lambda name: midi_io.open_output(name, virtual=True)
        )
        self._virtual_output_ids = frozenset(virtual_output_ids)
        if clock_mirror is not None and clock_mirrors is not None:
            raise ValueError("use clock_mirror or clock_mirrors, not both")
        self._clock_mirrors = tuple(clock_mirrors or ((clock_mirror,) if clock_mirror else ()))
        self._link_followers = tuple(link_followers)
        self._inputs: dict[str, Any] = {}
        self._outputs: dict[str, Any] = {}
        self.running = False
        # Serato Clock -> Link transport bridge: last-known `.running` per Clock
        # mirror sourced from SERATO_CLOCK_INPUT_NAME, so a real Start/Continue/Stop
        # transition (not every poll tick) is what triggers a Link publish. Serato's
        # own Link integration only ever publishes tempo, never transport (confirmed
        # on hardware, see TODO.md), so this stands in for it.
        self._bridge_running_state: dict[int, bool] = {}

    @property
    def input_port_ids(self) -> tuple[str, ...]:
        return tuple(self._inputs)

    @property
    def output_port_ids(self) -> tuple[str, ...]:
        return tuple(self._outputs)

    def set_clock_mirror(self, clock_mirror: MidiClockMirror | None) -> None:
        self.set_clock_mirrors(() if clock_mirror is None else (clock_mirror,))

    def set_clock_mirrors(self, clock_mirrors: Iterable[MidiClockMirror]) -> None:
        if self.running:
            raise RuntimeError("stop the routing session before changing the Clock policy")
        self._clock_mirrors = tuple(clock_mirrors)

    def set_link_followers(self, followers: Iterable[LinkClockFollower]) -> None:
        if self.running:
            raise RuntimeError("stop the routing session before changing the Link policy")
        self._link_followers = tuple(followers)

    def set_virtual_output_ids(self, output_ids: Iterable[str]) -> None:
        if self.running:
            raise RuntimeError("stop the routing session before changing virtual MIDI outputs")
        self._virtual_output_ids = frozenset(output_ids)

    def set_virtual_input_ids(self, input_ids: Iterable[str]) -> None:
        if self.running:
            raise RuntimeError("stop the routing session before changing virtual MIDI inputs")
        self._virtual_input_ids = frozenset(input_ids)

    def start(self) -> None:
        routes = tuple(route for route in self.router.routes if route.enabled)
        if not routes and not self._clock_mirrors and not self._link_followers:
            raise ValueError("at least one enabled MIDI route or Clock policy is required")
        self._validate_topology(routes)
        self.stop()
        input_ids = {route.source_port_id for route in routes}
        output_ids = {route.destination_port_id for route in routes}
        for clock_mirror in self._clock_mirrors:
            input_ids.add(clock_mirror.source_port_id)
            output_ids.update(clock_mirror.destination_port_ids)
        for follower in self._link_followers:
            output_ids.update(follower.destination_port_ids)
        try:
            for port_id in sorted(input_ids):
                opener = (
                    self._virtual_input_opener
                    if port_id in self._virtual_input_ids
                    else self._input_opener
                )
                self._inputs[port_id] = opener(port_id)
            for port_id in sorted(output_ids):
                opener = (
                    self._virtual_output_opener
                    if port_id in self._virtual_output_ids
                    else self._output_opener
                )
                self._outputs[port_id] = opener(port_id)
        except Exception:
            _LOGGER.exception("Failed to open MIDI ports for routing (inputs=%s, outputs=%s)", input_ids, output_ids)
            self.stop()
            raise
        self.running = True
        _LOGGER.info(
            "MIDI routing started: %d input(s), %d output(s), %d Clock mirror(s), %d Link follower(s)",
            len(self._inputs),
            len(self._outputs),
            len(self._clock_mirrors),
            len(self._link_followers),
        )

    def stop(self) -> None:
        if self.running:
            _LOGGER.info("Stopping MIDI routing")
        self.running = False
        # Always attempt every close: a broken MIDI endpoint must not leak the
        # remaining endpoints or mask the original start/poll failure.
        for port in (*self._inputs.values(), *self._outputs.values()):
            close = getattr(port, "close", None)
            if close is not None:
                try:
                    close()
                except Exception:
                    _LOGGER.warning("Failed to close MIDI port %r during stop", port, exc_info=True)
        self._inputs.clear()
        self._outputs.clear()
        for clock_mirror in self._clock_mirrors:
            clock_mirror.reset()
        for follower in self._link_followers:
            follower.reset()
        self._bridge_running_state.clear()

    def poll(self) -> int:
        """Drain each input once and return the number of forwarded messages."""
        if not self.running:
            return 0
        forwarded = 0
        for source_id, port in self._inputs.items():
            for message in self._pending(port):
                normalized = MidiMessage(
                    data=bytes(message.bytes()),
                    received_time=time.monotonic(),
                    port_id=source_id,
                )
                forwarded += self.router.route_message(source_id, normalized, self._send)
                for clock_mirror in self._clock_mirrors:
                    forwarded += clock_mirror.forward(normalized, self._send)
                    self._bridge_serato_transport(clock_mirror, normalized)
        for follower in self._link_followers:
            forwarded += follower.poll(self._send)
        return forwarded

    def _bridge_serato_transport(self, clock_mirror: MidiClockMirror, message: MidiMessage) -> None:
        """Republish Serato's real transport state onto every configured Link
        follower's session as it changes (see ``_bridge_running_state``).

        A bare Clock tick (0xF8) counts as "playing" too, not just an explicit
        Start/Continue (0xFA/0xFB): joining an already-running stream (e.g.
        DJ MIDI Studio's routing session starts after Serato/its bridge was
        already playing) never sends a fresh Start byte, only ticks -- relying
        on `MidiClockMirror.running` alone would then never detect it.
        """
        if (
            clock_mirror.source_port_id != SERATO_CLOCK_INPUT_NAME
            or not self._link_followers
            or message.port_id != clock_mirror.source_port_id
        ):
            return
        if message.status in (_REALTIME_START, _REALTIME_CONTINUE, _REALTIME_CLOCK):
            is_playing = True
        elif message.status == _REALTIME_STOP:
            is_playing = False
        else:
            return
        previous = self._bridge_running_state.get(id(clock_mirror))
        if previous == is_playing:
            return
        self._bridge_running_state[id(clock_mirror)] = is_playing
        for follower in self._link_followers:
            try:
                follower.publish_transport(is_playing)
            except Exception:
                _LOGGER.exception(
                    "Failed to publish Serato transport (playing=%s) to Link follower %s",
                    is_playing,
                    follower.destination_port_ids,
                )

    @staticmethod
    def _pending(port: Any) -> Iterable[Any]:
        return port.iter_pending()

    def _send(self, destination_id: str, message: MidiMessage) -> None:
        data = list(message.data)
        self._outputs[destination_id].send(mido.Message.from_bytes(data))
        if data and data[0] != CLOCK_TICK:
            # Start / Stop / Continue and routed messages join a live set recording; ticks (24 a beat per machine) don't
            notify_sent(destination_id, data)

    def _validate_topology(self, routes: tuple) -> None:
        """Reject cycles formed by regular routes and Clock routes together.

        Clock edges are physical connections too. Treating them separately
        from ``MidiRouter`` would allow A -> B through a regular route and
        B -> A through Clock, which can create an uncontrolled feedback loop.
        """
        graph: dict[str, set[str]] = {}
        for route in routes:
            graph.setdefault(route.source_port_id, set()).add(route.destination_port_id)
        for mirror in self._clock_mirrors:
            for destination in mirror.destination_port_ids:
                graph.setdefault(mirror.source_port_id, set()).add(destination)
        for follower in self._link_followers:
            for destination in follower.destination_port_ids:
                graph.setdefault(follower.source_port_id, set()).add(destination)

        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(node: str) -> bool:
            if node in visiting:
                return True
            if node in visited:
                return False
            visiting.add(node)
            if any(visit(child) for child in graph.get(node, ())):
                return True
            visiting.remove(node)
            visited.add(node)
            return False

        if any(visit(node) for node in graph if node not in visited):
            raise ValueError("combined MIDI and Clock routes would create a feedback loop")


__all__ = ["SERATO_CLOCK_INPUT_NAME", "MidiRoutingSession"]
