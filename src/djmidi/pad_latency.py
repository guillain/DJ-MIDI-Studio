"""How long from a pad press to its sound (Qt-free): what the app itself adds, in milliseconds.

A press goes through: the controller's USB (about 1 ms, not ours), the app reading MIDI every
`POLL_MS` (`FAST_POLL_MS` while pads carry sounds), the sound card taking the first block
(`first_ms`, measured) and, after a silence, the card being opened again (`open_ms`, measured).
The card's own driver and whatever it feeds (speakers, a mixer) come on top and cannot be measured
from the app. `Delay` turns the two measured numbers and the read interval into one sentence.
"""

from __future__ import annotations

from dataclasses import dataclass

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

POLL_MS = 30  # the Live Monitor reads MIDI this often
FAST_POLL_MS = 10  # ... and this often while a pad carries a sound
GREAT_MS = 20.0
OK_MS = 40.0


@dataclass(frozen=True)
class Delay:
    poll_ms: float  # how often the app reads MIDI
    open_ms: float  # opening the sound card (after a silence)
    first_ms: float  # from the first block written to the card taking it

    @property
    def typical_ms(self) -> float:
        """A press while the card is open: half a read interval on average, then the card."""
        return self.poll_ms / 2 + self.first_ms

    @property
    def worst_ms(self) -> float:
        """The first press after a silence, caught just after a read."""
        return self.poll_ms + self.open_ms + self.first_ms

    def verdict(self) -> str:
        if self.typical_ms <= GREAT_MS:
            return "great"
        return "ok" if self.typical_ms <= OK_MS else "slow"

    def text(self, translate: Translate = untranslated) -> str:
        return translate(_VERDICTS[self.verdict()]).format(
            typical=round(self.typical_ms), worst=round(self.worst_ms), open=round(self.open_ms)
        )


_VERDICTS = {
    "great": QT_TRANSLATE_NOOP(
        "PadLatency",
        "✓ About {typical} ms from your press to the sound inside the app ({worst} ms at worst). "
        "Your controller's cable and your sound card add a little.",
    ),
    "ok": QT_TRANSLATE_NOOP(
        "PadLatency",
        "About {typical} ms from your press to the sound inside the app ({worst} ms at worst): "
        "fine for pads, you may feel it on fast rolls.",
    ),
    "slow": QT_TRANSLATE_NOOP(
        "PadLatency",
        "About {typical} ms from your press to the sound inside the app ({worst} ms at worst): "
        "you will feel it. Try another sound output, ideally the one of an audio interface.",
    ),
}
