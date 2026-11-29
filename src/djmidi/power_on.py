"""What each machine sends when it is switched on, machine after machine, Qt-free.

The DJ turns the controllers on one at a time while a live set is recorded.
:class:`PowerOnSession` sees each new MIDI input and every message it sends
(SysEx included), and calls a machine *settled* once it has been silent for
:data:`QUIET_S` seconds: the DJ can turn on the next one. Each machine gets a
:class:`MachineInit` summary (message counts, SysEx headers) written in the
recording's events, so the power-on sequences stay apart from the mix that
follows.

Nothing here decodes a message: the SysEx headers are kept as bytes, their
meaning stays unknown until a manual or a capture says what they are.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

QUIET_S = 3.0  # seconds without a message: the machine has finished starting
# A machine that has sent nothing yet may still be opening its ports: an
# XDJ-XZ showed its two inputs 10 s apart (2026-11-29), silent both times.
SILENT_START_S = 15.0
SYSEX_HEADER_BYTES = 6  # F0, manufacturer id, model: enough to tell messages apart
_PORT_INDEX = re.compile(r"\s*\(\d+\)$")
_SKIPPED = ("iac driver", "djmidi")  # virtual buses: not machines


def machine_of(port: str) -> str:
    """The machine a port belongs to: "XDJ-XZ (1)" and "XDJ-XZ (2)" are one."""
    return _PORT_INDEX.sub("", port or "").strip()


def is_machine_port(port: str) -> bool:
    lowered = (port or "").casefold()
    return bool(lowered) and not any(skip in lowered for skip in _SKIPPED)


@dataclass
class MachineInit:
    machine: str
    ports: list[str] = field(default_factory=list)
    appeared: float = 0.0  # monotonic time its first port showed up
    port_added: float = 0.0  # its latest port
    last: float | None = None  # last message
    kinds: Counter = field(default_factory=Counter)
    sysex_headers: Counter = field(default_factory=Counter)

    @property
    def messages(self) -> int:
        return sum(self.kinds.values())

    def settled(self, now: float) -> bool:
        if self.last is None:
            return now - self.port_added >= SILENT_START_S
        return now - max(self.last, self.port_added) >= QUIET_S

    def duration(self) -> float:
        return 0.0 if self.last is None else max(0.0, self.last - self.appeared)

    def summary(self) -> dict[str, object]:
        """Plain values for the recording's events."""
        return {
            "machine": self.machine,
            "ports": list(self.ports),
            "messages": self.messages,
            "seconds": round(self.duration(), 3),
            "kinds": dict(self.kinds),
            "sysex_headers": dict(self.sysex_headers),
        }


@dataclass
class PowerOnSession:
    machines: dict[str, MachineInit] = field(default_factory=dict)  # in the order they appeared
    reported: set[str] = field(default_factory=set)

    def port_seen(self, port: str, now: float) -> MachineInit | None:
        """A MIDI input appeared; its machine, None for a virtual bus."""
        if not is_machine_port(port):
            return None
        name = machine_of(port)
        machine = self.machines.get(name)
        if machine is None:
            machine = self.machines[name] = MachineInit(name, appeared=now)
        if port not in machine.ports:
            machine.ports.append(port)
            machine.port_added = now
            self.reported.discard(name)  # listened to again, reported again
        return machine

    def feed(self, port: str, kind: str, data: bytes | list[int] | None, now: float) -> None:
        """One message from an input; only machines that appeared count."""
        machine = self.machines.get(machine_of(port))
        if machine is None or port not in machine.ports:
            return
        machine.kinds[kind] += 1
        machine.last = now
        if kind == "sysex" and data:
            machine.sysex_headers[" ".join(f"{b:02X}" for b in list(data)[:SYSEX_HEADER_BYTES])] += 1

    def newly_settled(self, now: float) -> list[MachineInit]:
        """Machines that just finished starting, each once."""
        found = [m for name, m in self.machines.items() if name not in self.reported and m.settled(now)]
        self.reported.update(m.machine for m in found)
        return found

    def listening(self, now: float) -> list[MachineInit]:
        return [m for m in self.machines.values() if not m.settled(now)]


__all__ = ["QUIET_S", "SILENT_START_S", "MachineInit", "PowerOnSession", "is_machine_port", "machine_of"]
