"""The live side of deck_follow: reads the leader and the follower, sends the follower's messages, moved to the
leader's decks, out of a virtual port (macOS/Linux) the DJ software listens to instead of the follower."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

from djmidi.deck_follow import FOLLOW_PORT_NAME, DeckFollow
from djmidi.midi_io import notify_sent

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
        threaded: bool = True,
    ) -> None:
        """`threaded`: read on a thread of its own, so a busy window (a slow MIDI port list, a big file)
        never holds a pad press back; tests call `poll()` themselves."""
        super().__init__(parent)
        from djmidi.midi_io import list_input_ports, open_polled_input

        self.follow = follow or DeckFollow()
        self._open_input = open_input or open_polled_input
        self._open_output = open_output or (lambda name: __import__("mido").open_output(name, virtual=True))
        self._input_names = input_names or list_input_ports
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
            self._output = self._open_output(FOLLOW_PORT_NAME)
            _LOGGER.info("Deck follow: %s follows %s through %r", self.follow.follower, self.follow.leader, FOLLOW_PORT_NAME)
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
        for _name, port in self._inputs:
            try:
                port.close()
            except Exception:
                _LOGGER.debug("Deck follow: closing %r failed", _name, exc_info=True)
        self._inputs.clear()
        if self._output is not None:
            try:
                self._output.close()
            except Exception:
                _LOGGER.debug("Deck follow: closing the virtual port failed", exc_info=True)
            self._output = None

    def poll(self) -> None:
        import mido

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
                elif self._output is not None:
                    sent = mido.Message.from_bytes(self.follow.rewrite(message.bytes()))
                    self._output.send(sent)
                    notify_sent(FOLLOW_PORT_NAME, sent.bytes())
                    self.forwarded += 1
