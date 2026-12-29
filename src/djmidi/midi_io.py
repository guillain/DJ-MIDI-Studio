"""Real-time MIDI I/O for the Live Monitor tab.

Polled, not callback-based: mido/rtmidi callbacks fire on a librtmidi-owned
thread, which would need careful marshalling back to the Qt main thread.
Instead, MidiMonitor.poll() is meant to be called from a Qt QTimer on the
main thread and drains whatever arrived via mido's non-blocking
iter_pending() — simple, thread-safe by construction, and more than fast
enough for a visual monitor (no hard real-time requirement here).

MidiEvent's channel/event_type/data1 fields deliberately match the string
format of model.Control (1-indexed decimal channel, "Note On"/"Note Off"/
"Control Change", decimal data1) so a live event can be passed straight into
catalog.lookup() without any translation at the call site.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import Literal, Self

import mido

from djmidi.midi_api import MidiPortInfo

# rtmidi's own queue for a port read without a callback (python-rtmidi's default is 1024).
POLLED_QUEUE_SIZE = 8192

# One MIDI port opened, sent to or closed at a time, whatever the thread: the deck follow sends from its own thread
# while macros and syncs send from the window's, and the app crashed inside rtmidi's send when both did within a few
# milliseconds (2026-12-27, a macro to the IAC bus as the DDJ-XP2's pad went to DJ MIDI Studio Follow).
MIDI_LOCK = threading.RLock()


class PolledInput:
    """A MIDI input read with rtmidi's `get_message`, without a Python callback.

    mido's rtmidi ports always install a callback: CoreMIDI then runs Python on
    its own thread for every incoming message. Opening another port meanwhile
    (rtmidi keeps the GIL in `open_port`) waited on CoreMIDI's receiver list
    while CoreMIDI's thread, holding it, waited on the GIL: the app froze for
    good at startup with a busy port (seen 2026-12-09, `sample` of the frozen
    process). Without a callback no Python runs on CoreMIDI's threads."""

    def __init__(self, name: str, virtual: bool = False) -> None:
        import rtmidi
        from mido.backends.rtmidi import _open_port

        self._rt = rtmidi.MidiIn(queue_size_limit=POLLED_QUEUE_SIZE)
        try:
            with MIDI_LOCK:
                self.name = _open_port(self._rt, name, virtual=virtual)
        except Exception:
            self._rt.delete()
            raise
        self._rt.ignore_types(False, False, True)  # as mido: keep SysEx and clock, drop active sensing
        self._parser = mido.Parser()
        self.closed = False

    def iter_pending(self) -> Iterator[mido.Message]:
        while not self.closed:
            received = self._rt.get_message()
            if received is None:
                break
            self._parser.feed(received[0])
        while (message := self._parser.get_message()) is not None:
            yield message

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            with MIDI_LOCK:
                self._rt.close_port()
            self._rt.delete()


def open_polled_input(name: str, virtual: bool = False) -> PolledInput:
    return PolledInput(name, virtual=virtual)


class LockedOutput:
    """A MIDI output whose open, sends and close hold `MIDI_LOCK`: every output of the app is one of these
    (`open_output`; `tests/test_midi_lock.py` fails on a `mido.open_output` anywhere else), so no thread can
    send into rtmidi while another opens, sends or closes."""

    def __init__(self, name: str, virtual: bool = False) -> None:
        with MIDI_LOCK:
            self._opened = mido.open_output(name, virtual=virtual) if virtual else mido.open_output(name)
            self._port = self._opened.__enter__()  # as `with mido.open_output(...)` (a mido port returns itself)
        self.name = getattr(self._port, "name", name)

    def send(self, message: mido.Message) -> None:
        with MIDI_LOCK:
            self._port.send(message)

    def close(self) -> None:
        with MIDI_LOCK:
            self._opened.__exit__(None, None, None)

    @property
    def closed(self) -> bool:
        return bool(getattr(self._port, "closed", False))

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def __getattr__(self, name: str) -> object:  # anything else mido's port has (reset, panic…)
        return getattr(self._port, name)


# The app's own port to the DJ software (#802). Same name as the Live Monitor's virtual input, so the DJ software
# shows one device that both hears the app and sends it its lights. Unlike the IAC bus it echoes nothing back:
# Serato DJ Pro turns every virtual port on together and sends its lights to all of them, so through an IAC bus its
# lights came back as presses and jammed a DDJ-XP2 (2026-12-27). A preset doesn't name its devices: the notes
# learned over the IAC bus work the same from here.
SOFTWARE_PORT = "DJMidiStudio Monitor"
_SOFTWARE_OUTPUT: list[LockedOutput] = []


def software_port_supported() -> bool:
    """Virtual ports exist on macOS and Linux (Windows needs a loopMIDI cable, chosen by the DJ)."""
    return sys.platform != "win32" and not _midi_disabled()


class _SharedOutput:
    """The app's software port for one sender: sends go through, closing leaves it open for the next one."""

    def __init__(self, port: LockedOutput) -> None:
        self._port = port
        self.name = SOFTWARE_PORT

    def send(self, message: mido.Message) -> None:
        self._port.send(message)

    def close(self) -> None:
        pass

    @property
    def closed(self) -> bool:
        return False

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        pass

    def __getattr__(self, name: str) -> object:
        return getattr(self._port, name)


def open_software_port() -> LockedOutput:
    """The app's port to the DJ software, made once and kept for the app's life."""
    if not _SOFTWARE_OUTPUT:
        _LOGGER.info("Opening the app's virtual port to the DJ software %r", SOFTWARE_PORT)
        _SOFTWARE_OUTPUT.append(LockedOutput(SOFTWARE_PORT, virtual=True))
    return _SOFTWARE_OUTPUT[0]


def open_output(name: str, virtual: bool = False):
    """The app's one way to open a MIDI output (the software port by its name is the app's own, kept open)."""
    if name == SOFTWARE_PORT and not virtual and software_port_supported():
        return _SharedOutput(open_software_port())
    return LockedOutput(name, virtual=virtual)

Direction = Literal["in", "out", "app", "software"]  # app / software: sent by this app / by the DJ software through a relay (live set recording)
_LOGGER = logging.getLogger(__name__)


def _midi_disabled() -> bool:
    """Disable native MIDI probing for headless packaged smoke tests."""
    return os.environ.get("DJMIDI_DISABLE_MIDI") == "1"

_TYPE_TO_EVENT_TYPE = {
    "note_on": "Note On",
    "note_off": "Note Off",
    "control_change": "Control Change",
    "pitchwheel": "Pitch Bend",
}

# A pitch bend has no number: like the mapping parsers (Mixxx, Traktor,
# rekordbox), it is control "0", and its value is the 14-bit amount
# (0-16383, 8192 = centre) -- not a 7-bit value (issue #436).
PITCH_BEND = "Pitch Bend"
PITCH_BEND_CENTRE = 8192


@dataclass(frozen=True)
class MidiEvent:
    direction: Direction
    channel: str
    event_type: str
    data1: str
    data2: str
    timestamp: float
    port: str = ""


def mido_message_to_event(
    msg: mido.Message, direction: Direction, timestamp: float | None = None, port: str = ""
) -> MidiEvent | None:
    """Converts a mido Message to a MidiEvent, or None for message types this
    tool doesn't map (clock, sysex, program change, ...): notes, Control
    Change and pitch bend (data1 "0", data2 the 14-bit value 0-16383)."""
    event_type = _TYPE_TO_EVENT_TYPE.get(msg.type)
    if event_type is None:
        return None
    channel = str(msg.channel + 1)  # mido is 0-indexed; our model/catalog are 1-indexed
    if msg.type in ("note_on", "note_off"):
        data1, data2 = str(msg.note), str(msg.velocity)
    elif msg.type == "pitchwheel":  # mido's pitch is -8192..8191
        data1, data2 = "0", str(msg.pitch + PITCH_BEND_CENTRE)
    else:  # control_change
        data1, data2 = str(msg.control), str(msg.value)
    return MidiEvent(
        direction=direction,
        channel=channel,
        event_type=event_type,
        data1=data1,
        data2=data2,
        timestamp=timestamp if timestamp is not None else time.monotonic(),
        port=port,
    )


# A port list that takes longer than this (a MIDI interface whose port keeps vanishing and coming back made
# CoreMIDI take 10 s, 2026-12-26) answers with the last list: the window never waits on CoreMIDI.
PORT_LIST_WAIT_S = 0.5


class _PortLister:
    """Lists one kind of port on its own thread, one listing at a time; a caller waits PORT_LIST_WAIT_S at most."""

    def __init__(self, kind: str, read: Callable[[], list[str]]) -> None:
        self.kind = kind
        self._read = read
        self._lock = threading.Lock()
        self._running: threading.Thread | None = None
        self._result: list[str] | None = None
        self._error: Exception | None = None
        self.last: list[str] = []

    def _run(self) -> None:
        try:
            # CoreMIDI can list every port twice for a while (seen 2026-11-30
            # after re-plugging a USB hub): one entry per name.
            # and a port being plugged or unplugged can come back without a name (None, 2026-12-28): left out.
            result, error = list(dict.fromkeys(name for name in self._read() if isinstance(name, str) and name)), None
        except Exception as exc:  # noqa: BLE001 - MIDI availability is optional
            result, error = None, exc
        with self._lock:
            self._result, self._error, self._running = result, error, None

    def ports(self) -> list[str]:
        with self._lock:
            thread = self._running
            if thread is None:
                self._result = self._error = None
                thread = self._running = threading.Thread(target=self._run, name=f"midi-{self.kind}-ports", daemon=True)
                thread.start()
        thread.join(PORT_LIST_WAIT_S)
        with self._lock:
            if thread.is_alive():
                _LOGGER.warning("MIDI %s port list is slow: the last one is used meanwhile", self.kind)
                return list(self.last)
            if self._error is not None:
                _LOGGER.warning("Unable to enumerate MIDI %s ports: %s (the last list is kept)", self.kind, self._error)
                return list(self.last)  # a failed listing is not every machine gone
            self.last = list(self._result or [])
        _LOGGER.debug("Found %d MIDI %s port(s): %s", len(self.last), self.kind, self.last)
        return list(self.last)


# macOS tells an app about MIDI ports plugged in or gone only through the run loop of the thread its first MIDI
# client was made on. Since the port lists moved to short-lived threads (2026-12-26), that first client could be made
# on one of them: the app then never saw a machine switched on after launch (2026-12-27, the XDJ-XZ, DDJ-XP2,
# CMD LC-1 and MIDI4x4 plugged in after the window opened never reached the recording). The GUI makes one on its main
# thread first (`watch_port_changes`), kept for the app's life.
_PORT_WATCH: list[object] = []


def watch_port_changes() -> bool:
    """Makes the app's first MIDI client on the calling thread (the GUI's, whose run loop always turns) so the port
    lists see machines plugged in later. True when it was made here (once per process)."""
    if _PORT_WATCH or _midi_disabled():
        return False
    try:
        import rtmidi

        client = rtmidi.MidiIn()
        client.get_port_count()  # the client is made on the first call
    except Exception:  # no MIDI system: the lists stay as they are
        _LOGGER.warning("MIDI port watch not started", exc_info=True)
        return False
    _PORT_WATCH.append(client)
    return True


PROBE_TIMEOUT_S = 20.0  # a child listing slower than this gives up (the last list stays)
_PROBE_IN_CHILD: list[bool] = []  # set by the GUI (`list_ports_in_child_process`); tests list in process


def list_ports_in_child_process() -> None:
    """The port lists come from a child process from now on (the GUI calls this once): CoreMIDI slow while
    devices vanish no longer holds the app's GIL, so the window never freezes on it (8.6 s, 2026-12-29)."""
    if not _PROBE_IN_CHILD:
        _PROBE_IN_CHILD.append(True)


def _probe_command(kind: str) -> list[str] | None:
    """None in a built app: its executable is the whole GUI (a Python of its own isn't there); it lists in process."""
    if getattr(sys, "frozen", False):
        return None
    return [sys.executable, "-m", "djmidi.midi_port_probe", kind]


def _read_ports(kind: str, in_process: Callable[[], list[str]]) -> list[str]:
    command = _probe_command(kind) if _PROBE_IN_CHILD else None
    if command is None:
        return in_process()
    import json
    import subprocess

    done = subprocess.run(
        command, capture_output=True, text=True, timeout=PROBE_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False
    )
    if done.returncode != 0:
        raise RuntimeError(f"port listing failed ({done.returncode}): {done.stderr.strip()[-300:]}")
    return json.loads(done.stdout.strip().splitlines()[-1])


_INPUT_PORTS = _PortLister("input", lambda: _read_ports("input", mido.get_input_names))
_OUTPUT_PORTS = _PortLister("output", lambda: _read_ports("output", mido.get_output_names))


def list_input_ports() -> list[str]:
    if _midi_disabled():
        _LOGGER.debug("MIDI probing disabled (DJMIDI_DISABLE_MIDI=1); returning no input ports")
        return []
    ports = _INPUT_PORTS.ports()
    # The app's own port to the DJ software is an input too: never listened to, the app would hear itself.
    return [name for name in ports if name != SOFTWARE_PORT] if _SOFTWARE_OUTPUT else ports


def list_output_ports() -> list[str]:
    """The outputs, the app's own port to the DJ software first where virtual ports exist."""
    if _midi_disabled():
        _LOGGER.debug("MIDI probing disabled (DJMIDI_DISABLE_MIDI=1); returning no output ports")
        return []
    ports = [name for name in _OUTPUT_PORTS.ports() if name != SOFTWARE_PORT]
    return [SOFTWARE_PORT, *ports] if software_port_supported() else ports


def list_port_info() -> list[MidiPortInfo]:
    """Expose available mido ports using the normalized MIDI API shape."""
    inputs = [
        MidiPortInfo(id=name, name=name, type="input")
        for name in list_input_ports()
    ]
    outputs = [
        MidiPortInfo(id=name, name=name, type="output")
        for name in list_output_ports()
    ]
    return inputs + outputs


def _bounded_midi_byte(value: int, *, field_name: str) -> int:
    if not 0 <= value <= 127:
        raise ValueError(f"{field_name} must be in [0, 127], got {value}")
    return value


def _bounded_channel(channel_1_based: int) -> int:
    if not 1 <= channel_1_based <= 16:
        raise ValueError(f"channel must be in [1, 16], got {channel_1_based}")
    return channel_1_based - 1


_MESSAGE_TYPES = {
    "note on": "note_on",
    "note off": "note_off",
    "control change": "control_change",
    "cc": "control_change",
}


def midi_message_type(event_type: str) -> str | None:
    """The mido message type for an event-type alias ("Note On", "note_on",
    "cc"...), or None when it isn't a supported NOTE/CC type."""
    return _MESSAGE_TYPES.get(event_type.strip().lower().replace("-", " ").replace("_", " "))


def build_midi_message(
    *,
    event_type: str,
    channel_1_based: int,
    data1: int,
    data2: int,
) -> mido.Message:
    """Validates a NOTE/CC style message and builds the ``mido.Message``.

    Parameters follow the same 1-based channel convention used elsewhere in this
    project's model/UI. `event_type` accepts common aliases (e.g. "Note On",
    "note_on", "Control Change", "cc").
    """
    msg_type = midi_message_type(event_type)
    if msg_type is None:
        raise ValueError(f"Unsupported event_type: {event_type!r}")

    channel = _bounded_channel(channel_1_based)
    d1 = _bounded_midi_byte(data1, field_name="data1")
    d2 = _bounded_midi_byte(data2, field_name="data2")

    kwargs = {"channel": channel}
    if msg_type in ("note_on", "note_off"):
        kwargs["note"] = d1
        kwargs["velocity"] = d2
    else:
        kwargs["control"] = d1
        kwargs["value"] = d2
    return mido.Message(msg_type, **kwargs)


# Who hears what the app itself sends (the live set recording): port, raw bytes, monotonic time. Called on the
# sending thread, so an observer only queues.
SentObserver = Callable[..., None]  # (port, data, at, direction="app")
_SENT_OBSERVERS: list[SentObserver] = []


def watch_sent(observer: SentObserver) -> Callable[[], None]:
    """Calls ``observer`` for every message the app sends; returns the call that stops it."""
    _SENT_OBSERVERS.append(observer)

    def unwatch() -> None:
        if observer in _SENT_OBSERVERS:
            _SENT_OBSERVERS.remove(observer)

    return unwatch


def notify_sent(port: str, data: list[int], direction: str = "app") -> None:
    """``direction``: "app" for what the app sent, "software" for what the DJ software sent through a relay."""
    if not _SENT_OBSERVERS:
        return
    now = time.monotonic()
    for observer in _SENT_OBSERVERS:
        try:
            observer(port, list(data), now, direction)
        except Exception:
            _LOGGER.debug("A sent-message observer failed", exc_info=True)


def send_midi_message(
    *,
    output_port_name: str,
    event_type: str,
    channel_1_based: int,
    data1: int,
    data2: int,
) -> None:
    """Sends a single NOTE/CC style MIDI message to a hardware/virtual output.

    Opens and closes the port for this one message; to send several messages
    to the same port, use :func:`open_midi_output` instead (issue #297).
    """
    message = build_midi_message(
        event_type=event_type, channel_1_based=channel_1_based, data1=data1, data2=data2
    )
    _LOGGER.info("Sending MIDI %s to %r", message, output_port_name)
    try:
        with open_output(output_port_name) as output_port:
            output_port.send(message)
        notify_sent(output_port_name, message.bytes())
    except Exception:
        _LOGGER.exception("Failed to send MIDI message to %r", output_port_name)
        raise


@contextmanager
def open_midi_output(output_port_name: str) -> Iterator[Callable[..., None]]:
    """Opens ``output_port_name`` once and yields a sender for it.

    The sender takes the keyword arguments of :func:`send_midi_message`
    except ``output_port_name``; the port is closed when the block exits, so
    a burst of messages (a controller Sync set) reuses one open port rather
    than reopening it per message -- slow, and some drivers drop messages on
    reopen (issue #297). Opening or sending errors propagate to the caller.
    """
    stack = ExitStack()
    output_port = stack.enter_context(open_output(output_port_name))
    try:

        def send(*, event_type: str, channel_1_based: int, data1: int, data2: int) -> None:
            message = build_midi_message(
                event_type=event_type, channel_1_based=channel_1_based, data1=data1, data2=data2
            )
            _LOGGER.debug("Sending MIDI %s to %r", message, output_port_name)
            output_port.send(message)
            notify_sent(output_port_name, message.bytes())

        yield send
    finally:
        stack.close()


class MidiMonitor:
    """Owns zero or more open MIDI input ports (real device sources) plus an
    optional virtual destination this app creates so Serato's *output* can be
    routed to it (see README/CLAUDE.md — this requires the user to manually
    add it as an extra MIDI output in Serato, CoreMIDI doesn't let a third
    app silently see what another app sends to a hardware destination)."""

    VIRTUAL_MONITOR_NAME = "DJMidiStudio Monitor"

    def __init__(self) -> None:
        self._input_ports: dict[str, mido.ports.BaseInput] = {}
        self._virtual_port: mido.ports.BaseInput | None = None
        # (port, direction, mido type, bytes, timestamp) for every message
        # poll() doesn't convert (SysEx, clock, aftertouch, …): "record all".
        self.raw_sink: Callable[[str, str, str, list[int], float], None] | None = None

    def open_input(self, name: str) -> None:
        if name in self._input_ports:
            return
        _LOGGER.info("Opening MIDI input port %r", name)
        try:
            self._input_ports[name] = open_polled_input(name)
        except Exception:
            _LOGGER.exception("Failed to open MIDI input port %r", name)
            raise

    @property
    def input_names(self) -> list[str]:
        """Names of the input ports currently open, in opening order."""
        return list(self._input_ports)

    def close_input(self, name: str) -> None:
        port = self._input_ports.pop(name, None)
        if port is not None:
            _LOGGER.info("Closing MIDI input port %r", name)
            try:
                port.close()
            except Exception:
                _LOGGER.warning("Failed to close MIDI input port %r", name, exc_info=True)

    def open_virtual_monitor(self) -> None:
        if self._virtual_port is None:
            _LOGGER.info("Opening virtual monitor input port %r", self.VIRTUAL_MONITOR_NAME)
            try:
                self._virtual_port = open_polled_input(self.VIRTUAL_MONITOR_NAME, virtual=True)
            except Exception:
                _LOGGER.exception("Failed to open virtual monitor port %r", self.VIRTUAL_MONITOR_NAME)
                raise

    def close_virtual_monitor(self) -> None:
        if self._virtual_port is not None:
            _LOGGER.info("Closing virtual monitor input port %r", self.VIRTUAL_MONITOR_NAME)
            try:
                self._virtual_port.close()
            except Exception:
                _LOGGER.warning(
                    "Failed to close virtual monitor port %r", self.VIRTUAL_MONITOR_NAME, exc_info=True
                )
            self._virtual_port = None

    def close_all(self) -> None:
        _LOGGER.debug("Closing all MidiMonitor ports (%d input, virtual=%s)", len(self._input_ports), self._virtual_port is not None)
        for name in list(self._input_ports):
            self.close_input(name)
        self.close_virtual_monitor()

    def poll(self) -> list[MidiEvent]:
        events: list[MidiEvent] = []
        sources = [(name, port, "in") for name, port in self._input_ports.items()]
        if self._virtual_port is not None:
            sources.append((self.VIRTUAL_MONITOR_NAME, self._virtual_port, "out"))
        for name, port, direction in sources:
            for msg in port.iter_pending():
                event = mido_message_to_event(msg, direction, port=name)
                if event is not None:
                    events.append(event)
                elif self.raw_sink is not None:
                    self.raw_sink(name, direction, msg.type, msg.bytes(), time.monotonic())
        if events:
            _LOGGER.debug("MidiMonitor.poll: %d event(s) received", len(events))
        return events


__all__ = [
    "MidiEvent",
    "MidiMonitor",
    "build_midi_message",
    "list_input_ports",
    "list_output_ports",
    "list_port_info",
    "midi_message_type",
    "mido_message_to_event",
    "open_midi_output",
    "send_midi_message",
]
