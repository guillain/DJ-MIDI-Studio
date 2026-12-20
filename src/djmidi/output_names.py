"""Which mixer channel a sound card's stereo pair reaches, for the pairs a DJ heard on real hardware.

Only confirmed pairs are named: the maintainer's XDJ-XZ (2026-12-20, Preferences → Sound → Test the sound):
outputs 1-2 on channel 1, outputs 3-4 on channel 2. Other pairs and other cards keep their plain numbers.
"""

from __future__ import annotations

# device name (as the sound system shows it, matched inside the name) → first output of a pair → mixer channel
HEARD: dict[str, dict[int, int]] = {
    "XDJ-XZ": {0: 1, 2: 2},
}


def mixer_channel(device: str, first: int) -> int | None:
    """The mixer channel the pair starting at output `first` (0-based) reaches, when it was heard; else None."""
    for name, pairs in HEARD.items():
        if name.casefold() in (device or "").casefold():
            return pairs.get(first)
    return None
