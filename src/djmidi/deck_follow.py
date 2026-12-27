"""One controller follows another's decks (the DDJ-XP2 plays the deck the XDJ-XZ is on), Qt-free.

Neither controller can be switched from outside (tests of 2026-11-28 and 2026-12-21: their own deck-switch
messages sent back changed nothing). So the follower stays on its own layer and the app rewrites the channel of
what it sends to the leader's deck on that side, then passes it on through a virtual port the DJ software
listens to instead of the follower. Prototype played hot cues on decks 3 and 4 in Serato DJ Pro (2026-11-30).
Lights come back through the same port, moved to the follower's own layer (`controller_relay`).

The follower's own deck is tracked too (``own``, from its own switch message: DDJ-XP2 SHIFT + INT, Note 60,
captured 2026-12-27): the lights go to the layer it really shows, and when it is on the leader's deck already
nothing is moved at all (its native support and the follow agree).

The DDJ-XP2's deck channels, from the maintainer's real 4-deck Serato file (`data/xdj_xz-ddj_xp2-4decks.xml`)
and the prototype: deck n buttons on channel n, its pads on 8/10/12/14 (deck 1-4) and the SHIFT pads one higher.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from djmidi.deck_layers import (
    LEFT,
    RIGHT,
    SWITCH_MESSAGES,
    controller_for_port,
    side_of,
)

FOLLOW_PORT_NAME = "DJ MIDI Studio Follow"  # the virtual port the DJ software listens to instead of the follower

# controller -> deck -> its channels, in the same order for every deck (buttons, pads, SHIFT pads)
DECK_CHANNELS: dict[str, dict[int, tuple[int, ...]]] = {
    "DDJ-XP2": {1: (1, 8, 9), 2: (2, 10, 11), 3: (3, 12, 13), 4: (4, 14, 15)},
}


@dataclass
class DeckFollow:
    """`follower`'s messages go to the deck `leader` is on, side by side (1/3 left, 2/4 right)."""

    leader: str = "XDJ-XZ"
    follower: str = "DDJ-XP2"
    decks: dict[str, int] = field(default_factory=lambda: {LEFT: 1, RIGHT: 2})  # the leader's decks
    own: dict[str, int] = field(default_factory=lambda: {LEFT: 1, RIGHT: 2})  # the follower's own decks

    def feed_leader(self, event_type: str, channel: int, number: int, value: int) -> bool:
        """A message from the leader; True when it switched a side to another deck."""
        if (event_type, number) != SWITCH_MESSAGES.get(self.leader) or value != 127 or channel not in (1, 2, 3, 4):
            return False
        side = side_of(channel)
        if self.decks.get(side) == channel:
            return False
        self.decks[side] = channel
        return True

    def feed_follower(self, event_type: str, channel: int, number: int, value: int) -> bool:
        """A message from the follower; True when it switched one of its own sides to another deck."""
        if (event_type, number) != SWITCH_MESSAGES.get(self.follower) or value != 127 or channel not in (1, 2, 3, 4):
            return False
        side = side_of(channel)
        if self.own.get(side) == channel:
            return False
        self.own[side] = channel
        return True

    def in_step(self, side: str) -> bool:
        """Whether the follower is on the leader's deck on that side: nothing to move."""
        return self.own.get(side) == self.decks.get(side)

    def channel_for(self, channel: int) -> int:
        """The channel (1-16) a follower message on `channel` goes out on: the same role on the leader's deck."""
        for deck, channels in DECK_CHANNELS.get(self.follower, {}).items():
            if channel in channels:
                aim = self.decks.get(side_of(deck), deck)
                return DECK_CHANNELS[self.follower][aim][channels.index(channel)]
        return channel  # not a deck channel (mixer, browse, SysEx…): unchanged

    def rewrite(self, data: list[int]) -> list[int]:
        """A follower message as bytes, its channel moved to the leader's deck (other messages unchanged)."""
        if not data or not 0x80 <= data[0] <= 0xEF:
            return list(data)
        channel = (data[0] & 0x0F) + 1
        return [(data[0] & 0xF0) | (self.channel_for(channel) - 1), *data[1:]]

    def is_leader(self, port: str) -> bool:
        return controller_for_port(port) == self.leader

    def is_follower(self, port: str) -> bool:
        return controller_for_port(port) == self.follower
