"""Numark Mixtrack (Pro) 3 MIDI profile.

Numark publishes no MIDI message list for this controller. The values below
come from the Mixxx project's maintained mapping for it (Mixxx 2.5
``res/controllers/Numark-Mixtrack-3.midi.xml`` and
``Numark-Mixtrack-3-scripts.js``, "Numark Mixtrack (Pro) 3 MIDI preset
v2.3"): a working, community-maintained mapping -- not vendor documentation,
and not checked on a unit here. The Mixtrack 3 and the Mixtrack Pro 3 are the
same controller (the Pro has a sound card), hence Mixxx's name. It replaces the
library profile generated from the same mapping
(``controllers/library/mixxx/numark-mixtrack-pro-3.json``), so the controller
can carry its photo.

- Deck buttons on channel 2 (deck 1) / 3 (deck 2), named as printed on the
  panel: PLAY/PAUSE 1, SYNC 2, CUE 3, PITCH BEND - 4 / + 5, the WHEEL button
  6 (Mixxx's ``toggleJogMode``: scratch mode, hence "SCRATCH MODE" -- a name
  holding "wheel" would be drawn as a jog), FX1-FX3 7-9, TAP 10, SHIFT 11
  (SHIFT is kept by the software: no button sends another note with it),
  PAD MODE 13.
- The 4 x 2 pads on the deck's channel. The top row sends other notes in
  each pad mode: MANUAL LOOP 19-22 (Mixxx: loop in, loop out, reloop/exit,
  loop halve), AUTO LOOP 23-26, SAMPLER 32-35; the bottom row is CUE 1-4,
  27-30 in every mode, so its names carry no mode ("Deck 1 Pad 5" = CUE 1).
- On channel 1: each deck's headphone cue (PFL) 14 / 15, LOAD 16 / 17 and the
  BROWSE knob's push 18.

Continuous controls (faders, knobs, the BEATS and BROWSE encoders, the touch
strips) are named in ``continuous_controls.py``; the jogs (CC 17) and the jog
touch (note 12) stay out.
"""

from __future__ import annotations

from djmidi.catalog._registry import ControlInfo, ControllerDefinition, register

_NAME = "Numark Mixtrack (Pro) 3"
_DECK_CHANNELS = ("2", "3")
_TOP_ROW = {"MANUAL LOOP": 19, "AUTO LOOP": 23, "SAMPLER": 32}  # first note of the 4 top pads in each mode
_CUE_PADS = 27  # bottom row, CUE 1-4


def _entries(section: str, channels: tuple[str, ...], rows: tuple[tuple[str, int], ...]) -> list[ControlInfo]:
    return [ControlInfo(_NAME, section, name, "NOTE", channels, str(note)) for name, note in rows]


def _pads() -> list[ControlInfo]:
    pads: list[ControlInfo] = []
    for deck, channel in enumerate(_DECK_CHANNELS, start=1):
        for mode, first in _TOP_ROW.items():
            pads += [
                ControlInfo(_NAME, "PAD", f"Deck {deck} Pad {n} ({mode})", "NOTE", (channel,), str(first + n - 1))
                for n in range(1, 5)
            ]
        pads += [
            ControlInfo(_NAME, "PAD", f"Deck {deck} Pad {n + 4}", "NOTE", (channel,), str(_CUE_PADS + n - 1))
            for n in range(1, 5)
        ]
    return pads


_STATIC = [
    *_entries(
        "DECK",
        _DECK_CHANNELS,
        (
            ("PLAY/PAUSE", 1),
            ("SYNC", 2),
            ("CUE", 3),
            ("PITCH BEND -", 4),
            ("PITCH BEND +", 5),
            ("SCRATCH MODE", 6),
            ("FX1", 7),
            ("FX2", 8),
            ("FX3", 9),
            ("TAP", 10),
            ("SHIFT", 11),
            ("PAD MODE", 13),
        ),
    ),
    *_entries(
        "MIXER",
        ("1",),
        (("PFL · Deck 1", 14), ("PFL · Deck 2", 15), ("LOAD DECK 1", 16), ("LOAD DECK 2", 17)),
    ),
    *_entries("BROWSE", ("1",), (("BROWSE (press)", 18),)),
    *_pads(),
]


register(
    ControllerDefinition(
        name=_NAME,
        plugin_id="numark.mixtrack-pro-3",
        manufacturer="Numark",
        supported_software=("serato",),  # Serato DJ Lite, its logo on the panel
        reference_image="hardware/numark/Mixtrack-Pro-3/reference.png",
        static_entries=_STATIC,
        pad_count=8,
        pad_columns=4,
        section_order=("DECK", "PAD", "MIXER", "BROWSE"),
        display_order=41,
    )
)
