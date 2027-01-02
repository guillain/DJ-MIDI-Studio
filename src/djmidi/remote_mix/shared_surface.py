"""A Designer surface shared by the DJs of Mix Together (Qt-free).

One DJ shares a surface drawn in the Designer: its layout travels to every other DJ on the
control line, and each DJ sees the same controller. A control played there — clicked on the
board, or touched on the DJ's own controller when it sends that control's message — goes to
every DJ: each computer sends the control's MIDI message to its own DJ software (the port the
DJ picks), so the same Play or hot cue happens everywhere (**in sync**), unless the DJ turns
the others' moves off.

Wire messages, relayed by the host like the shared mixer's:

- ``{"k": "srf", "id": layout id, "v": version, "from": dj, "i": part, "of": parts, "d": data}``:
  the layout, as zlib-compressed JSON cut in parts (a UDP packet stays small); sent again every
  few seconds since a packet can be lost. The highest (version, sender) wins: the last share.
- ``{"k": "ctl", "id": layout id, "c": control index, "v": value 0-127, "from": dj, "n": serial}``:
  one move of a control, sent twice; each computer plays it once (``from`` + ``n``). A button's
  press is value 127 and its release value 0, so a held SHIFT stays held everywhere.

The layout carries the look the surface wears when it is the sharer's own (``"look"``, a
``djmidi-look/1`` object next to the surface's keys): the others see it with the same colours.

Nothing here invents MIDI: a control sends the message the surface gives it.
"""

from __future__ import annotations

import base64
import hashlib
import json
import zlib
from collections import deque
from dataclasses import dataclass

from djmidi import looks
from djmidi.atelier import surface as model

LAYOUT_KIND = "srf"
MOVE_KIND = "ctl"
KINDS = (LAYOUT_KIND, MOVE_KIND)
PART_BYTES = 900  # base64 characters per layout part
REPEATS = 2  # each move is sent this many times
RESEND_EVERY = 20  # control-line ticks (250 ms each) between two sendings of the layout


@dataclass(frozen=True)
class Move:
    """A control played by a DJ (`sender`), and the MIDI it sends."""

    control: model.SurfaceControl
    value: int
    sender: int

    def midi(self) -> tuple[str, int, int, int]:
        return midi_for(self.control, self.value)


def midi_for(control: model.SurfaceControl, value: int) -> tuple[str, int, int, int]:
    """(event type, channel, number, value) for the DJ software: a button's release is a Note Off."""
    value = max(0, min(127, int(value)))
    event_type = control.event_type
    if event_type == model.NOTE and value == 0:
        event_type = "Note Off"
    return event_type, control.channel, control.number, value


def layout_id(surface: model.Surface) -> str:
    text = json.dumps(surface.to_json(), sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(text.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]  # a name, not a secret


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class SharedSurface:
    """This computer's side of the shared controller."""

    def __init__(self, me: int) -> None:
        self.me = me
        self.surface: model.Surface | None = None
        self.look: looks.CustomLook | None = None  # the sharer's own look the surface wears, if any
        self.id = ""
        self.version = 0
        self.owner: int | None = None  # who shared the surface shown
        self._serial = 0
        self._seen: deque[tuple[int, int]] = deque(maxlen=512)
        self._parts: dict[tuple[str, int, int], dict[int, str]] = {}

    # --- the layout ------------------------------------------------------------------

    def share(self, surface: model.Surface, look: looks.CustomLook | None = None) -> list[dict]:
        """`surface` becomes everyone's (wearing `look`, this DJ's own, if given); returns its layout messages."""
        self.version += 1
        self._take(surface, self.version, self.me, look)
        return self.layout_messages()

    def _take(self, surface: model.Surface, version: int, owner: int, look: looks.CustomLook | None) -> None:
        self.surface, self.version, self.owner, self.look = surface, version, owner, look
        self.id = layout_id(surface)

    def layout_messages(self) -> list[dict]:
        """The surface shown, in parts (sent again now and then); none before a share."""
        if self.surface is None:
            return []
        payload = self.surface.to_json()
        if self.look is not None:
            payload["look"] = self.look.to_json()
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        data = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
        parts = [data[i : i + PART_BYTES] for i in range(0, len(data), PART_BYTES)] or [""]
        return [
            {"k": LAYOUT_KIND, "id": self.id, "v": self.version, "from": self.owner, "i": index, "of": len(parts), "d": part}
            for index, part in enumerate(parts)
        ]

    def _receive_layout(self, message: dict) -> model.Surface | None:
        key = (message.get("id"), message.get("v"), message.get("from"))
        index, count, data = message.get("i"), message.get("of"), message.get("d")
        if not (isinstance(key[0], str) and _is_int(key[1]) and _is_int(key[2]) and _is_int(index) and _is_int(count)):
            return None
        if not isinstance(data, str) or not 0 <= index < count <= 256:
            return None
        if (key[1], key[2]) <= (self.version, self.owner if self.owner is not None else -1):
            return None  # this one or an older share
        parts = self._parts.setdefault(key, {})
        parts[index] = data
        if len(parts) < count:
            return None
        del self._parts[key]
        try:
            raw = zlib.decompress(base64.b64decode("".join(parts[i] for i in range(count))))
            payload = json.loads(raw.decode("utf-8"))
            surface = model.Surface.from_json(payload)
        except (ValueError, KeyError, TypeError, AttributeError, zlib.error):
            return None
        look = looks.CustomLook.from_json(payload.get("look")) if isinstance(payload, dict) else None
        self._take(surface, key[1], key[2], look)
        self._parts = {k: v for k, v in self._parts.items() if (k[1], k[2]) > (self.version, self.owner)}
        return surface

    # --- moves -----------------------------------------------------------------------

    def play(self, control: model.SurfaceControl, value: int) -> list[dict]:
        """The messages telling the others that this DJ played `control`."""
        if self.surface is None or control not in self.surface.controls:
            return []
        self._serial += 1
        message = {
            "k": MOVE_KIND,
            "id": self.id,
            "c": self.surface.controls.index(control),
            "v": max(0, min(127, int(value))),
            "from": self.me,
            "n": self._serial,
        }
        return [message] * REPEATS

    def control_for(self, event_type: str, channel: int, number: int) -> model.SurfaceControl | None:
        """The control sending this message (a Note Off is its button released)."""
        if self.surface is None:
            return None
        return self.surface.find(model.NOTE if event_type == "Note Off" else event_type, channel, number)

    def _receive_move(self, message: dict) -> Move | None:
        index, value, sender, serial = message.get("c"), message.get("v"), message.get("from"), message.get("n")
        if self.surface is None or message.get("id") != self.id:
            return None  # another layout: ours comes with the next layout parts
        if not all(_is_int(x) for x in (index, value, sender, serial)) or sender == self.me:
            return None
        if not 0 <= index < len(self.surface.controls) or (sender, serial) in self._seen:
            return None
        self._seen.append((sender, serial))
        return Move(self.surface.controls[index], max(0, min(127, value)), sender)

    def receive(self, message: dict) -> model.Surface | Move | None:
        """A new shared layout, another DJ's move (once), or None."""
        kind = message.get("k")
        if kind == LAYOUT_KIND:
            return self._receive_layout(message)
        if kind == MOVE_KIND:
            return self._receive_move(message)
        return None


__all__ = ["KINDS", "LAYOUT_KIND", "MOVE_KIND", "Move", "SharedSurface", "layout_id", "midi_for"]
