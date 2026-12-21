"""The live side of deck_follow: reads the leader and the follower, sends the follower's messages, moved to the
leader's decks, out of a virtual port (macOS/Linux) the DJ software listens to instead of the follower."""

from __future__ import annotations

import logging
from collections.abc import Callable

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from djmidi.deck_follow import FOLLOW_PORT_NAME, DeckFollow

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
    ) -> None:
        super().__init__(parent)
        from djmidi.midi_io import list_input_ports, open_polled_input

        self.follow = follow or DeckFollow()
        self._open_input = open_input or open_polled_input
        self._open_output = open_output or (lambda name: __import__("mido").open_output(name, virtual=True))
        self._input_names = input_names or list_input_ports
        self._inputs: list[tuple[str, object]] = []
        self._output = None
        self.forwarded = 0
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.poll)

    @property
    def running(self) -> bool:
        return self._output is not None

    def start(self) -> None:
        """Opens the virtual port, and the leader's and follower's inputs that are plugged in (again later)."""
        if self._output is None:
            self._output = self._open_output(FOLLOW_PORT_NAME)
            _LOGGER.info("Deck follow: %s follows %s through %r", self.follow.follower, self.follow.leader, FOLLOW_PORT_NAME)
        self.open_plugged()
        self._timer.start()

    def open_plugged(self) -> None:
        """Opens the leader's and follower's inputs not opened yet (a controller plugged in later)."""
        opened = {name for name, _port in self._inputs}
        for name in self._input_names():
            if name in opened or name == FOLLOW_PORT_NAME:
                continue
            if self.follow.is_leader(name) or self.follow.is_follower(name):
                try:
                    self._inputs.append((name, self._open_input(name)))
                except Exception:  # noqa: BLE001 - retried on the next plug-in
                    _LOGGER.warning("Deck follow: input %r not opened", name)

    def stop(self) -> None:
        self._timer.stop()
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

        for name, port in list(self._inputs):
            try:
                messages = list(port.iter_pending())
            except Exception:  # noqa: BLE001 - unplugged: dropped, opened again when it comes back
                _LOGGER.warning("Deck follow: input %r lost", name)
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
                    self._output.send(mido.Message.from_bytes(self.follow.rewrite(message.bytes())))
                    self.forwarded += 1
