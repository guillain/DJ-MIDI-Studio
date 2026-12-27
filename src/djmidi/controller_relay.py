"""The app between the DJ software and a controller, Qt-free (live test 2026-12-26).

A relayed controller is ticked off in the DJ software, which plays a virtual port of the app instead ("DJ MIDI
Studio Follow" for the DDJ-XP2, the port the deck follow already used). Both ways go through the app:

- what the controller sends goes on to the software, moved to the deck its leader is on when it follows one
  (`deck_follow`);
- what the software sends back (its lights: an effect on, MASTER, hot cues) goes on to the controller, moved back
  to the controller's own layer; lights of a deck the controller doesn't show are kept, and shown again when it
  switches to that deck. Every light the software sent is known, so a sync can press only what is off.

Only lights the controller has go on: an address (kind, channel, number) its catalog profile knows as one of its
controls. Anything else the software sends to the port (echoes of the app's own triggers on channel 16, another
preset's outputs, noise) is dropped, never stored and never replayed: a new kind of echo can't light the
controller wrong (2026-12-27: Serato's channel 3 CC 99 and channel 16 SYNC echoes reached the DDJ-XP2).

macOS never lets an app hear what another app sends to a device: this is the only way to record the software's
side, and it is why a sync used to light a button without the software doing anything (it lit the controller,
the software never heard the press).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache

from djmidi.deck_follow import DECK_CHANNELS, FOLLOW_PORT_NAME, DeckFollow
from djmidi.deck_layers import side_of

RELAY_PREFIX = "DJ MIDI Studio"
SOFTWARE_ONLY_CHANNEL = 16  # `serato_sync_presses.CHANNEL`: Serato echoes their SYNC state there (2026-12-27)


def relay_port_name(controller: str) -> str:
    """The virtual port the DJ software plays instead of ``controller``. The DDJ-XP2 keeps the deck follow's port,
    already set up in Serato."""
    return FOLLOW_PORT_NAME if controller == "DDJ-XP2" else f"{RELAY_PREFIX} {controller}"


def is_relay_port(port: str) -> bool:
    return (port or "").strip().startswith(RELAY_PREFIX)


Key = tuple[int, int, int]  # status kind (0x90, 0xB0…), channel 1-16, note or controller


def _key(data: list[int]) -> Key | None:
    if len(data) < 3 or not 0x80 <= data[0] <= 0xEF:
        return None
    kind = data[0] & 0xF0
    if kind == 0x80:  # a note off lights like a note on at 0
        kind = 0x90
    return kind, (data[0] & 0x0F) + 1, data[1]


@cache
def catalog_knows(controller: str, key: Key) -> bool:
    """Whether ``controller``'s catalog profile has a control at this address (its light answers there)."""
    from djmidi import catalog

    kind, channel, number = key
    event_type = "Note On" if kind == 0x90 else "Control Change" if kind == 0xB0 else ""
    if not event_type:
        return False
    return any(hit.controller == controller for hit in catalog.lookup(str(channel), event_type, str(number)))


@dataclass
class ControllerRelay:
    controller: str
    follow: DeckFollow | None = None  # set when this controller plays its leader's decks
    lights: dict[Key, int] = field(default_factory=dict)  # the software's last value per address
    knows: Callable[[str, Key], bool] = catalog_knows  # tests pass their own
    dropped: dict[Key, int] = field(default_factory=dict)  # addresses the controller hasn't: how often

    # -- the controller's side -----------------------------------------------------------------------------------

    def to_software(self, data: list[int]) -> list[int]:
        """A message of the controller, as the software must hear it."""
        if self.follow is not None and self.follow.follower == self.controller:
            return self.follow.rewrite(data)
        return list(data)

    # -- the software's side -------------------------------------------------------------------------------------

    def _own_channel(self, channel: int) -> int | None:
        """The controller's own channel showing ``channel`` now; None when that deck isn't shown."""
        if self.follow is None or self.follow.follower != self.controller:
            return channel
        decks = DECK_CHANNELS.get(self.controller, {})
        for deck, channels in decks.items():
            if channel in channels:
                side = side_of(deck)
                own = self.follow.own.get(side, 1 if side_of(1) == side else 2)  # the layer the controller shows
                if self.follow.decks.get(side, own) != deck:
                    return None
                return decks[own][channels.index(channel)]
        return channel  # not a deck channel: the same for every deck

    def from_software(self, data: list[int]) -> list[int] | None:
        """A message of the software (a light): kept, and the bytes to send the controller, or None when it is for
        a deck the controller doesn't show now."""
        key = _key(data)
        if key is None:
            return None  # SysEx, clock: a preset's outputs are notes and controls only
        if key[1] == SOFTWARE_ONLY_CHANNEL or not self.knows(self.controller, self._own_key(key)):
            self.dropped[key] = self.dropped.get(key, 0) + 1  # an echo, another preset's output, noise
            return None
        self.lights[key] = data[2] if (data[0] & 0xF0) != 0x80 else 0
        own = self._own_channel(key[1])
        if own is None:
            return None
        return [(data[0] & 0xF0) | (own - 1), *data[1:]]

    def _own_key(self, key: Key) -> Key:
        """The address on the controller's own layer (a deck 3 light answers on the deck 1 pad's channel)."""
        decks = DECK_CHANNELS.get(self.controller, {})
        for deck, channels in decks.items():
            if key[1] in channels:
                own = 1 if side_of(deck) == side_of(1) else 2
                return key[0], decks[own][channels.index(key[1])], key[2]
        return key

    def shown_again(self) -> list[list[int]]:
        """After a deck switch: the lights the software last sent for every deck now shown, on the controller's own
        channels."""
        out = []
        for (kind, channel, number), value in sorted(self.lights.items()):
            own = self._own_channel(channel)
            if own is not None:
                out.append([kind | (own - 1), number, value])
        return out

    def is_lit(self, data: list[int]) -> bool:
        """Whether the software lit the control this press is for (on the deck it goes to)."""
        key = _key(self.to_software(data))
        return key is not None and self.lights.get(key, 0) > 0

    def presses_for(self, messages: list[list[int]]) -> list[list[int]]:
        """A sync's messages as the software must hear them: each button press as a press and its release (a sync
        set may hold presses only, kept lit), left out when the software already shows that control lit, so a sync
        never turns an effect off; knobs and faders (Control Change) as they are."""
        out: list[list[int]] = []
        for data in messages:
            key = _key(data)
            if key is None:
                continue
            if key[0] == 0x90:
                if data[0] & 0xF0 == 0x80 or data[2] == 0 or self.is_lit(data):
                    continue  # releases are made here, after each press
                press = self.to_software(data)
                out += [press, [press[0], press[1], 0]]
            else:
                out.append(self.to_software(data))
        return out


__all__ = ["RELAY_PREFIX", "ControllerRelay", "is_relay_port", "relay_port_name"]
