"""Which deck each side of each controller is on (decks 1/3 left, 2/4 right), Qt-free.

A DJ with two controllers on four decks switches each one on its own: the
controller keeps its deck layer itself and Serato follows the channel it
sends on. Nothing tells the DJ when one controller is on deck 3 and the
other still on deck 1. :class:`DeckLayers` reads the messages each
controller sends when it switches and :meth:`DeckLayers.summary` says where
they stand and when they differ.

The messages, never guessed:

- **XDJ-XZ**: SHIFT pressed twice sends CC 102 on the deck channel (official
  MIDI Message List). A real switch, with Serato running (2026-11-27), sent
  CC 102 = 127 on the new deck's channel and 0 on the old one's.
- **DDJ-XP2**: a real switch from deck 1 to 3 and back, with Serato running
  (2026-11-27), sent Note 60 = 127 on the new deck's channel and 0 on the old
  one's; the right side (2/4) does the same on channels 2 and 4 (2026-11-28).

Nothing is sent: neither controller switched when sent its own messages back
(test of 2026-11-28, #550), so the app warns instead (:meth:`DeckLayers.alert`).

A controller the app makes follow another (`deck_follow`) plays the leader's deck, but Serato DJ Pro still
lights it (hot cue colours, pad modes, deck 3/4 LEDs) for the deck it switched to itself: those switches are
kept apart (``lights``) and the app warns while its lights show another deck than its pads play
(2026-12-27, DDJ-XP2 SHIFT + INT captured with the XDJ-XZ on deck 3).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

LEFT, RIGHT = "left", "right"

# controller -> (event type, number): the message whose value 127 on deck
# channel n says "this side is on deck n".
SWITCH_MESSAGES: dict[str, tuple[str, int]] = {
    "XDJ-XZ": ("Control Change", 102),
    "DDJ-XP2": ("Note On", 60),
}

# The light that shows a controller's deck 3/4 on a side: (event type, number), on channel 3 (left) or 4 (right),
# 127 lit, 0 off. DDJ-XP2: its INT button, captured on the maintainer's unit on 2026-12-30 with the LED probe
# (ch 3 / ch 4 note 114 lit DECK 3 / DECK 4; ch 1 / ch 3 note 60 lit nothing); Serato DJ Pro left it alone and
# the XP2 kept playing its own deck (issue #356).
DECK_LIGHTS: dict[str, tuple[str, int]] = {
    "DDJ-XP2": ("Note On", 114),
}

_SIDE_NAMES = {
    LEFT: QT_TRANSLATE_NOOP("DeckLayers", "left"),
    RIGHT: QT_TRANSLATE_NOOP("DeckLayers", "right"),
}
_LINE = QT_TRANSLATE_NOOP("DeckLayers", "Decks: {controllers}")
_UNSEEN = QT_TRANSLATE_NOOP(
    "DeckLayers", "{first} is on deck {deck} ({side} side): is {second} on deck {deck} too? It hasn't switched since the app started."
)
_ALERT = QT_TRANSLATE_NOOP("DeckLayers", "⚠ {first} on deck {a} · {second} on deck {b}")
_ALERT_UNSEEN = QT_TRANSLATE_NOOP("DeckLayers", "⚠ {first} on deck {a} · {second} too?")
_FIX = QT_TRANSLATE_NOOP("DeckLayers", "→ switch {lagging} to deck {deck}")
_ALERT_LIGHTS = QT_TRANSLATE_NOOP("DeckLayers", "⚠ {follower} plays deck {played} · its lights show deck {lit}")
_LIGHTS = QT_TRANSLATE_NOOP(
    "DeckLayers",
    "⚠ {side} side: {follower}'s pads play deck {played}, but its lights (hot cue colours, pad modes) show deck {lit}: switch {follower} to deck {played} too.",
)
_DIFFER = QT_TRANSLATE_NOOP(
    "DeckLayers", "⚠ {side} side: {first} is on deck {a}, {second} on deck {b}: switch one so both play the same deck."
)


def side_of(deck: int) -> str:
    return LEFT if deck % 2 else RIGHT


def controller_for_port(port: str) -> str:
    """The controller (of SWITCH_MESSAGES) a port name belongs to, "" if none."""
    haystack = (port or "").casefold()
    return next((name for name in SWITCH_MESSAGES if name.casefold() in haystack), "")


@dataclass
class DeckLayers:
    # controller -> side -> deck; a side is absent until its controller switched.
    decks: dict[str, dict[str, int]] = field(default_factory=dict)
    # controllers (of SWITCH_MESSAGES) heard at all
    present: set[str] = field(default_factory=set)
    # the controller that switched last: the other one has to follow it
    last_switched: str = ""
    # controllers the app makes play the other's decks (deck_follow): never compared, never warned about
    following: set[str] = field(default_factory=set)
    # following controller -> side -> the deck it switched to itself: the deck its lights show
    lights: dict[str, dict[str, int]] = field(default_factory=dict)

    def set_following(self, controllers: set[str]) -> None:
        self.following = set(controllers)
        for name in self.following:
            if name in self.decks:
                self.lights[name] = self.decks.pop(name)
            self.present.discard(name)
        for name in list(self.lights):
            if name not in self.following:
                self.decks[name] = self.lights.pop(name)
                self.present.add(name)

    def feed(self, port: str, direction: str, event_type: str, channel: str, data1: str, data2: str) -> bool:
        """Reads one live event; True when a deck layer changed."""
        controller = controller_for_port(port)
        if not controller or direction != "in":
            return False
        following = controller in self.following
        if not following and controller not in self.present:
            self.present.add(controller)
        if (event_type, _int(data1)) != SWITCH_MESSAGES[controller] or _int(data2) != 127:
            return False
        deck = _int(channel)
        if deck not in (1, 2, 3, 4):
            return False
        sides = (self.lights if following else self.decks).setdefault(controller, {})
        if sides.get(side_of(deck)) == deck:
            return False
        sides[side_of(deck)] = deck
        if not following:
            self.last_switched = controller
        return True

    def lights_elsewhere(self) -> list[tuple[str, str, int, int]]:
        """(side, following controller, deck its lights show, deck its pads play) where they differ."""
        found = []
        for name in sorted(self.lights):
            for side, lit in sorted(self.lights[name].items()):
                played = next((self.decks[other][side] for other in sorted(self.decks) if side in self.decks[other]), None)
                if played is not None and played != lit:
                    found.append((side, name, lit, played))
        return found

    def differences(self) -> list[tuple[str, str, int, str, int]]:
        """(side, controller, deck, other controller, its deck) where two
        controllers that both switched say different decks."""
        found = []
        names = sorted(self.decks)
        for side in (LEFT, RIGHT):
            seen = [(name, self.decks[name][side]) for name in names if side in self.decks[name]]
            for (first, a), (second, b) in pairwise(seen):
                if a != b:
                    found.append((side, first, a, second, b))
        return found

    def unseen(self) -> list[tuple[str, str, int, str]]:
        """(side, controller, deck, other controller): a side moved to deck
        3/4 while another controller heard never switched that side."""
        found = []
        for side in (LEFT, RIGHT):
            for name in sorted(self.decks):
                deck = self.decks[name].get(side)
                if deck not in (3, 4):
                    continue
                for other in sorted(self.present - {name}):
                    if side not in self.decks.get(other, {}):
                        found.append((side, name, deck, other))
        return found

    def light_cues(self) -> dict[tuple[str, str], tuple[int, int]]:
        """(controller with a deck light, side) -> (deck it is on, deck it should be on), for each side where
        that controller is not on the deck the other one switched to: its deck light then blinks
        (`deck_light_messages`). A side it never switched counts as its deck 1 / 2."""
        cues: dict[tuple[str, str], tuple[int, int]] = {}
        for side, first, a, second, b in self.differences():
            lagging, deck = (first, b) if second == self.last_switched else (second, a)
            if lagging in DECK_LIGHTS:
                own = self.decks[lagging][side]
                cues[(lagging, side)] = (own, deck)
        for side, _name, deck, other in self.unseen():
            if other in DECK_LIGHTS:
                cues.setdefault((other, side), (1 if side == LEFT else 2, deck))
        return cues

    def alert(self, translate: Translate = untranslated) -> str:
        """One short line for a big warning (Stage Mode, over other apps):
        the first side where two controllers differ, "" when none does."""
        for _side, first, a, second, b in self.differences():
            line = translate(_ALERT).format(first=first, a=a, second=second, b=b)
            lagging, deck = (first, b) if second == self.last_switched else (second, a)
            return f"{line}\n{translate(_FIX).format(lagging=lagging, deck=deck)}"
        for _side, first, deck, second in self.unseen():
            line = translate(_ALERT_UNSEEN).format(first=first, a=deck, second=second)
            return f"{line}\n{translate(_FIX).format(lagging=second, deck=deck)}"
        for _side, name, lit, played in self.lights_elsewhere():
            line = translate(_ALERT_LIGHTS).format(follower=name, lit=lit, played=played)
            return f"{line}\n{translate(_FIX).format(lagging=name, deck=played)}"
        return ""

    def summary(self, translate: Translate = untranslated) -> str:
        """One line per state: "" until a controller switched."""
        if not self.decks and not self.lights:
            return ""
        parts = []
        for name in sorted(self.decks):
            sides = self.decks[name]
            parts.append(f"{name} {sides.get(LEFT, '?')} | {sides.get(RIGHT, '?')}")
        lines = [translate(_LINE).format(controllers=" · ".join(parts))]
        for side, first, a, second, b in self.differences():
            lines.append(
                translate(_DIFFER).format(side=translate(_SIDE_NAMES[side]), first=first, a=a, second=second, b=b)
            )
        for side, first, deck, second in self.unseen():
            lines.append(translate(_UNSEEN).format(side=translate(_SIDE_NAMES[side]), first=first, deck=deck, second=second))
        for side, name, lit, played in self.lights_elsewhere():
            lines.append(
                translate(_LIGHTS).format(side=translate(_SIDE_NAMES[side]), follower=name, lit=lit, played=played)
            )
        return "\n".join(lines)


def _int(text: object) -> int:
    try:
        return int(str(text))
    except ValueError:
        return -1




def deck_light_messages(controller: str, side: str, lit: bool) -> list[tuple[str, int, int, int]]:
    """(event type, channel, number, value) that light (or turn off) `controller`'s deck 3/4 light on `side`;
    [] for a controller whose deck light isn't known."""
    if controller not in DECK_LIGHTS:
        return []
    event_type, number = DECK_LIGHTS[controller]
    return [(event_type, 3 if side == LEFT else 4, number, 127 if lit else 0)]


__all__ = [
    "DECK_LIGHTS",
    "LEFT",
    "RIGHT",
    "SWITCH_MESSAGES",
    "DeckLayers",
    "controller_for_port",
    "deck_light_messages",
    "side_of",
]
