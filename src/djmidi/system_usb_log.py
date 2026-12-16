"""macOS's own record of USB devices and MIDI drivers, kept beside a live set recording.

While a live set records, `/usr/bin/log stream` (macOS's unified log, no admin rights needed) writes
the kernel's USB lines and the MIDI server's lines to a ``.system.log`` companion. `parse` reads back
when each USB device was enumerated (name, vendor/product ids, speed) or destroyed (and why), which
says when a machine reached the Mac, before its MIDI port opened. Qt-free; reads only.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

LOG_TOOL = Path("/usr/bin/log")
SYSTEM_LOG_SUFFIX = ".system.log"
PREDICATE = (
    'process == "MIDIServer" OR (process == "kernel" AND eventMessage CONTAINS[c] "usb") '
    'OR subsystem CONTAINS[c] "coremidi"'
)

_PLUGGED = re.compile(
    r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d+)?)\s.*enumerateDeviceComplete\w*: enumerated "
    r"0x(\w+)/(\w+)/\w+ \((.+?) / \d+\) at (\d+) Mbps"
)
_UNPLUGGED = re.compile(
    r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d+)?)\s.*terminateDevice: destroying 0x(\w+)/(\w+)/\w+ \((.+?)\): (.*)$"
)


@dataclass(frozen=True)
class UsbEvent:
    wall: float  # Unix time
    plugged: bool  # True: enumerated, False: destroyed
    name: str
    vendor: str  # hex, as the log writes it
    product: str
    detail: str  # "480 Mbps" when plugged, the reason when unplugged


def available(platform: str = sys.platform) -> bool:
    return platform == "darwin" and LOG_TOOL.is_file()


def stream_arguments() -> list[str]:
    """The arguments of `/usr/bin/log` for the capture."""
    return ["stream", "--style", "compact", "--level", "info", "--predicate", PREDICATE]


def _wall(text: str) -> float:
    pattern = "%Y-%m-%d %H:%M:%S.%f" if "." in text else "%Y-%m-%d %H:%M:%S"
    return datetime.strptime(text, pattern).astimezone().timestamp()  # the Mac's local time


def parse(lines: Iterable[str]) -> list[UsbEvent]:
    events = []
    for line in lines:
        if (match := _PLUGGED.match(line)) is not None:
            at, vendor, product, name, speed = match.groups()
            events.append(UsbEvent(_wall(at), True, name, vendor, product, f"{speed} Mbps"))
        elif (match := _UNPLUGGED.match(line)) is not None:
            at, vendor, product, name, reason = match.groups()
            events.append(UsbEvent(_wall(at), False, name, vendor, product, reason.strip()))
    return events


def read(path: str | Path) -> list[UsbEvent]:
    """The USB events of a ``.system.log`` file, [] when there is none."""
    path = Path(path)
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", errors="replace") as handle:
        return parse(handle)


def matches_port(event: UsbEvent, port: str) -> bool:
    """A MIDI port of that USB device: same name, or the device's name then a port name
    ("MIDI4x4" → "MIDI4x4 Midi In 1")."""
    return port == event.name or port.startswith(event.name + " ")


__all__ = [
    "PREDICATE",
    "SYSTEM_LOG_SUFFIX",
    "UsbEvent",
    "available",
    "matches_port",
    "parse",
    "read",
    "stream_arguments",
]
