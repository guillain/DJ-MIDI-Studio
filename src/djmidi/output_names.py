"""Where a sound card's stereo pair arrives on the mixer, for the pairs a DJ heard on real hardware.

Only confirmed pairs are named: the maintainer's XDJ-XZ (2026-12-20, Preferences → Sound → Test the sound):
outputs 1-2 on channel 1, 3-4 on channel 2, 5-6 on channel 3, 7-8 on channel 4, 9-10 on the master, 11-12 on the headphones.
Other pairs and other cards keep their plain numbers.
"""

from __future__ import annotations

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

MASTER = "master"  # the pair goes straight to the master output, past the channels
HEADPHONES = "headphones"  # the pair goes to the headphones (cue)

# device name (as the sound system shows it, matched inside the name) → first output of a pair → mixer channel, MASTER or HEADPHONES
HEARD: dict[str, dict[int, int | str]] = {
    "XDJ-XZ": {0: 1, 2: 2, 4: 3, 6: 4, 8: MASTER, 10: HEADPHONES},
}

_CHANNEL = QT_TRANSLATE_NOOP("OutputNames", "mixer channel {channel}")
_MASTER = QT_TRANSLATE_NOOP("OutputNames", "master")
_HEADPHONES = QT_TRANSLATE_NOOP("OutputNames", "headphones")


def heard(device: str, first: int) -> int | str | None:
    """Where the pair starting at output `first` (0-based) arrives, when it was heard; else None."""
    for name, pairs in HEARD.items():
        if name.casefold() in (device or "").casefold():
            return pairs.get(first)
    return None


def mixer_channel(device: str, first: int) -> int | None:
    """The mixer channel the pair reaches, when it was heard on one; else None."""
    place = heard(device, first)
    return place if isinstance(place, int) else None


def place(device: str, first: int, translate: Translate = untranslated) -> str | None:
    """Words for where the pair arrives ("mixer channel 3", "master", "headphones"), when it was heard; else None."""
    where = heard(device, first)
    if where is None:
        return None
    if where == MASTER:
        return translate(_MASTER)
    if where == HEADPHONES:
        return translate(_HEADPHONES)
    return translate(_CHANNEL).format(channel=where)
