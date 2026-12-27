"""The live side of deck_follow and controller_relay: reads the leader and the follower, sends the follower's
messages, moved to the leader's decks, out of a virtual port (macOS/Linux) the DJ software plays instead of the
follower, and sends what the software sends back to that port (its lights) on to the follower, moved back to
its own layer."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

from djmidi.controller_relay import ControllerRelay
from djmidi.deck_follow import FOLLOW_PORT_NAME, DeckFollow
from djmidi.midi_io import MIDI_LOCK, notify_sent
from djmidi.midi_io import open_output as midi_open_output

_LOGGER = logging.getLogger(__name__)
POLL_MS = 2  # a pad press waits at most this long here


class DeckFollower(QObject):
    decksChanged = Signal(dict)  # the leader's decks: {"left": 3, "right": 2}

    def __init__(
        self,
        follow: DeckFollow | None = None,
        open_input: Callable[[str], object] | None = None,
        open_output: Callable[[str], object] | None = None,
        input_names: Callable[[], list[str]] | None = None,
        parent: QObject | None = None,
        open_software_input: Callable[[str], object] | None = None,
        output_names: Callable[[], list[str]] | None = None,
        open_controller_output: Callable[[str], object] | None = None,
        threaded: bool = True,
    ) -> None:
        """`threaded`: read on a thread of its own, so a busy window (a slow MIDI port list, a big file)
        never holds a pad press back; tests call `poll()` themselves."""
        super().__init__(parent)
        from djmidi.midi_io import list_input_ports, open_polled_input

        self.follow = follow or DeckFollow()
        self._open_input = open_input or open_polled_input
        self._open_output = open_output or (lambda name: midi_open_output(name, virtual=True))
        self._input_names = input_names or list_input_ports
        from djmidi.midi_io import list_output_ports

        self._output_names = output_names or list_output_ports
        self._open_software_input = open_software_input or (lambda name: open_polled_input(name, virtual=True))
        self._open_controller_output = open_controller_output or midi_open_output
        self.relay = ControllerRelay(self.follow.follower, self.follow)
        self._software_input = None  # what the DJ software sends to our port: its lights
        self._controller_output: tuple[str, object] | None = None  # the follower's own output, for those lights
        self._send_lock = MIDI_LOCK  # one MIDI open/send/close at a time in the whole app
        self._inputs: list[tuple[str, object]] = []
        self._output = None
        self.forwarded = 0
        self._threaded = threaded
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    @property
    def running(self) -> bool:
        return self._output is not None

    def start(self) -> None:
        """Opens the virtual port, and the leader's and follower's inputs that are plugged in (again later)."""
        if self._output is None:
            with MIDI_LOCK:
                self._output = self._open_output(FOLLOW_PORT_NAME)
            _LOGGER.info("Deck follow: %s follows %s through %r", self.follow.follower, self.follow.leader, FOLLOW_PORT_NAME)
        if self._software_input is None:
            try:
                self._software_input = self._open_software_input(FOLLOW_PORT_NAME)
            except Exception:  # noqa: BLE001 - the pads still follow; only the lights stay on the XP2's own deck
                _LOGGER.warning("Deck follow: the DJ software's lights can't come back through %r", FOLLOW_PORT_NAME)
        self.open_plugged()
        if self._threaded and self._thread is None:
            self._stopping.clear()
            self._thread = threading.Thread(target=self._run, name="deck-follow", daemon=True)
            self._thread.start()

    def _run(self) -> None:
        while not self._stopping.is_set():
            try:
                self.poll()
            except Exception:  # one bad message never stops the follow
                _LOGGER.exception("Deck follow: a message could not be passed on")
            time.sleep(POLL_MS / 1000)

    def open_plugged(self) -> None:
        """Opens the leader's and follower's inputs not opened yet (a controller plugged in later)."""
        if self._controller_output is None:
            for name in self._output_names():
                if name != FOLLOW_PORT_NAME and self.follow.is_follower(name):
                    try:
                        with MIDI_LOCK:
                            self._controller_output = (name, self._open_controller_output(name))
                    except Exception:  # noqa: BLE001 - tried again on the next plug-in
                        _LOGGER.warning("Deck follow: output %r not opened", name)
                    break
        with self._lock:
            opened = {name for name, _port in self._inputs}
        for name in self._input_names():
            if name in opened or name == FOLLOW_PORT_NAME:
                continue
            if self.follow.is_leader(name) or self.follow.is_follower(name):
                try:
                    port = self._open_input(name)
                    with self._lock:
                        self._inputs.append((name, port))
                except Exception:  # noqa: BLE001 - retried on the next plug-in
                    _LOGGER.warning("Deck follow: input %r not opened", name)

    def stop(self) -> None:
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(1)
            self._thread = None
        with MIDI_LOCK:
            for _name, port in self._inputs:
                try:
                    port.close()
                except Exception:
                    _LOGGER.debug("Deck follow: closing %r failed", _name, exc_info=True)
            self._inputs.clear()
            for port in (self._software_input, self._controller_output[1] if self._controller_output else None):
                if port is not None:
                    try:
                        port.close()
                    except Exception:
                        _LOGGER.debug("Deck follow: closing a relay port failed", exc_info=True)
            self._software_input = None
            self._controller_output = None
            if self._output is not None:
                try:
                    self._output.close()
                except Exception:
                    _LOGGER.debug("Deck follow: closing the virtual port failed", exc_info=True)
                self._output = None

    def poll(self) -> None:

        with self._lock:
            inputs = list(self._inputs)
        for name, port in inputs:
            try:
                messages = list(port.iter_pending())
            except Exception:  # noqa: BLE001 - unplugged: dropped, opened again when it comes back
                _LOGGER.warning("Deck follow: input %r lost", name)
                with self._lock:
                    self._inputs.remove((name, port))
                continue
            for message in messages:
                if message.type == "clock":
                    continue
                if self.follow.is_leader(name):
                    if message.type == "control_change" and self.follow.feed_leader(
                        "Control Change", message.channel + 1, message.control, message.value
                    ):
                        self.decksChanged.emit(dict(self.follow.decks))
                        for data in self.relay.shown_again():  # the lights the software sent for the decks now shown
                            self._to_controller(data)
                elif self._output is not None:
                    if message.type == "note_on" and self.follow.feed_follower(
                        "Note On", message.channel + 1, message.note, message.velocity
                    ):
                        for data in self.relay.shown_again():  # its own layer changed: the lights go there now
                            self._to_controller(data)
                    self._to_software(self.relay.to_software(message.bytes()))
                    self.forwarded += 1
        software = self._software_input
        if software is not None:
            try:
                lights = list(software.iter_pending())
            except Exception:  # noqa: BLE001 - the port went away: the pads still follow
                _LOGGER.warning("Deck follow: the DJ software's port was lost")
                self._software_input = None
                lights = []
            for message in lights:
                if message.type == "clock":
                    continue
                notify_sent(FOLLOW_PORT_NAME, message.bytes(), "software")
                known = len(self.relay.dropped)
                data = self.relay.from_software(message.bytes())
                if data is not None:
                    self._to_controller(data)
                elif len(self.relay.dropped) > known:  # once per address: what Serato sends that isn't a light
                    _LOGGER.info("Deck follow: not a %s light, dropped: %s", self.relay.controller, message)

    def send_to_software(self, messages: list[list[int]]) -> int:
        """Messages for the DJ software itself (presses Serato must make, `serato_sync_presses`)."""
        for data in messages:
            self._to_software(list(data))
        return len(messages)

    def _to_software(self, data: list[int]) -> None:
        import mido

        if self._output is None:
            return
        message = mido.Message.from_bytes(data)
        with self._send_lock:
            self._output.send(message)
        notify_sent(FOLLOW_PORT_NAME, message.bytes())

    def _to_controller(self, data: list[int]) -> None:
        import mido

        if self._controller_output is None:
            return
        name, port = self._controller_output
        message = mido.Message.from_bytes(data)
        with self._send_lock:
            port.send(message)
        notify_sent(name, message.bytes())

    def press_in_software(self, messages: list[list[int]]) -> int:
        """A sync for the follower: its presses go to the DJ software (which then lights the controller), only for
        controls the software doesn't already show lit. The number of messages sent."""
        presses = self.relay.presses_for(messages)
        for data in presses:
            self._to_software(data)
        return len(presses)
