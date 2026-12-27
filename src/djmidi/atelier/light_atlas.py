"""How far a controller's lights are known (Studio phase 1, #803), Qt-free.

The lights worth asking about (`light_candidates`, the guided light check's own list) against what the DJ has
recorded (`led_data`): seen lit, saved as having no light, or not tried yet. Read-only.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from djmidi import catalog
from djmidi.atelier.features import features_for
from djmidi.atelier.led_data import load_led_data


@dataclass(frozen=True)
class LightCoverage:
    total: int
    lit: int  # seen lit on the DJ's unit
    none: int  # tried: no light there
    untried: int

    @property
    def checked(self) -> int:
        return self.lit + self.none


def light_candidates(features, upper_decks: bool = False) -> list:
    """The LEDs worth asking about: one per address, plain layer only (a
    SHIFT variant lights the same lamp), the first pad bank only (the pads
    are the same lamps in every mode), decks 3 and 4 only when asked (they
    are layers on the decks 1 and 2 buttons)."""
    first_bank: dict[str, str] = {}
    seen: set[tuple[int, int]] = set()
    chosen = []
    for feature in features:
        if feature.led is None or feature.shift:
            continue
        if feature.deck is not None and feature.deck > 2 and not upper_decks:
            continue
        if feature.bank is not None:
            bank = first_bank.setdefault(feature.section, feature.bank)
            if feature.bank != bank:
                continue
        address = (feature.led.channel, feature.led.note)
        if address in seen:
            continue
        seen.add(address)
        chosen.append(feature)
    return chosen


def coverage(controller: str, folder: Path | None = None) -> LightCoverage | None:
    """The lights of a catalog controller and how many the DJ has checked; None for an unknown one."""
    if controller not in catalog.CONTROLLER_NAMES:
        return None
    candidates = light_candidates(list(features_for(controller)))
    records = load_led_data(controller, folder)
    lit = none = 0
    for feature in candidates:
        record = records.get(feature.id)
        if record is None or record.unfound:
            continue
        if record.dark:
            none += 1
        else:
            lit += 1
    return LightCoverage(len(candidates), lit, none, len(candidates) - lit - none)
