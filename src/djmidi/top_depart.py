"""Top départ: a press on the DJ's controller starts the MIDI Clock. Qt-free.

The DJ teaches the app one or more controls (a CUE on the XDJ-XZ, on the
DDJ-XP2…) by pressing them; from then on, pressing one of them starts every
Clock route on the next bar, so the gear the clock drives starts on the DJ
software's beat. Only presses learned on the DJ's own controllers count: no
control is assumed.
"""

from __future__ import annotations

from dataclasses import dataclass

NOTE_ON = "Note On"


@dataclass(frozen=True)
class StartTrigger:
    port: str
    channel: int
    number: int

    def label(self) -> str:
        return f"{self.port} · ch {self.channel} · note {self.number}"

    def to_json(self) -> dict:
        return {"port": self.port, "channel": self.channel, "number": self.number}

    @classmethod
    def from_json(cls, data: dict) -> StartTrigger:
        return cls(str(data["port"]), int(data["channel"]), int(data["number"]))


def press_of(event) -> StartTrigger | None:
    """The trigger a live event is a press of (a Note On with a velocity, from a controller), else None."""
    if getattr(event, "direction", "in") != "in" or event.event_type != NOTE_ON:
        return None
    try:
        channel, number, velocity = int(event.channel), int(event.data1), int(event.data2)
    except (TypeError, ValueError):
        return None
    if velocity <= 0:
        return None
    return StartTrigger(getattr(event, "port", ""), channel, number)


class TopDepart:
    def __init__(self, triggers: list[StartTrigger] | None = None) -> None:
        self.triggers: list[StartTrigger] = list(triggers or [])
        self.learning = False

    def learn(self) -> None:
        """The next press is a new trigger."""
        self.learning = True

    def feed(self, event) -> str | None:
        """"learned" when the press became a trigger, "start" when it is one, else None."""
        press = press_of(event)
        if press is None:
            return None
        if self.learning:
            self.learning = False
            if press not in self.triggers:
                self.triggers.append(press)
            return "learned"
        return "start" if press in self.triggers else None

    def clear(self) -> None:
        self.triggers.clear()
        self.learning = False

    def to_json(self) -> list[dict]:
        return [t.to_json() for t in self.triggers]

    @classmethod
    def from_json(cls, data) -> TopDepart:
        triggers = []
        for item in data if isinstance(data, list) else []:
            try:
                triggers.append(StartTrigger.from_json(item))
            except (KeyError, TypeError, ValueError):
                continue
        return cls(triggers)


__all__ = ["StartTrigger", "TopDepart", "press_of"]
