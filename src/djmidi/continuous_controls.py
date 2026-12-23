"""Names of continuous controls (faders, knobs) that the catalog leaves out.

The catalog only holds discrete press/toggle controls. Set analysis still wants
to say "EQ LOW · Deck 1" rather than "CC 4 · ch 5", so this table names the
continuous controls, transcribed only from official documents or, for a
controller without one, from real captures:

- XDJ-XZ: Pioneer's MIDI Message List (controllers/hardware/pioneer/XDJ-XZ/
  xdj-xz-midi-message-list-e3.pdf), sections "2, EFFECT" and "3, MIXER"
  (channel 5) and the deck TEMPO slider (channels 1-4, CC 0 MSB / 32 LSB).

- DDJ-XP2: Pioneer's MIDI Message List (controllers/hardware/pioneer/DDJ-XP2/
  ddj-xp2-midi-message-list-e1.pdf): TOUCH STRIP slide (channels 5/6, CC 2-4
  MSB / 34-36 LSB) and the BROWSE encoder (channel 7, CC 64, relative: up from
  0x01 clockwise, down from 0x7F).

- DDJ-FLX4, DDJ-REV1, DDJ-800, DDJ-1000, DDJ-FLX10, DDJ-REV5: Pioneer's MIDI
  Message Lists (controllers/hardware/pioneer/<model>/*.pdf), read on 150 dpi
  renders of the deck, mixer and effect pages (2026-12-20): every "rotate" /
  "slide" row sending a CC, MSB and LSB, each checked against its hex column.
  Decks on channels 1-4 (1-2 on the FLX4), the rest as printed. Rows whose
  decimal and hex columns disagree are left out (DDJ-REV5 AUX LEVEL), unless
  rekordbox's own mapping of the unit settles it (DDJ-REV5 FILTER CH3/CH4: the
  hex column); jogs (gui/jog.py), selectors and the BROWSE encoders (another
  encoding) are not here, but for the browse knob (BROWSER B1 rotate,
  channel 7 CC 64 on each, relative: up from 0x01, down from 0x7F; a unit with
  two sends the same message from both).

- DDJ-S1 (its MIDI list is no longer online): the real capture of a real unit
  in data/controllers/ddj_s1.json (each row backed by its recorded Control
  Changes), named as printed on the panel: TEMPO (channels 1/2, CC 0 MSB /
  32 LSB), NEEDLE SEARCH (CC 3), the mixer on channel 5 (TRIM 0/1, HI 2/3,
  MID 4/5, LOW 6/7, channel faders 8/9, crossfader 10) and each FX unit's
  LEVEL/DEPTH (CC 3, channels 3/4). Left out: the relative encoders
  (PARAMETER, EFFECT SELECT, AUTO LOOP, BROWSE), the selectors and switches,
  and VINYL SPEED ADJUST (its recorded values don't show the encoding).

- Behringer CMD LC-1 (no official MIDI list): its 8 encoders, CC 16-23 on
  channel 8 (the unit's factory channel), as captured from the maintainer's
  unit (catalog/behringer_cmd_lc_1.py, the live sets in Logs: values 65 / 63,
  one step right / left, relative) and bound the same in their real Traktor
  4.4.1 settings (data/traktor/traktor-settings-4.4.1.tsi.zip).

- Numark Mixtrack Pro FX (Numark publishes no MIDI list): the Mixxx project's
  maintained mapping for it (Mixxx 2.5 res/controllers/"Numark Mixtrack Pro
  FX.midi.xml" and its scripts, the source of catalog/numark_mixtrack_pro_fx.py),
  named as printed on the panel or, where nothing is printed, as the user guide
  (controllers/hardware/numark/Mixtrack-Pro-FX/*.pdf) calls them: per deck on
  channels 1/2 LEVEL 22, TREBLE 23, MID 24, BASS 25, FILTER 26, Channel Fader
  28, Pitch Fader 9 MSB / 41 LSB; on channel 16 the CROSSFADER 8 and the
  BROWSE encoder 0, on channel 15 (status 0xBE) MASTER 35, CUE MIX 39 and CUE
  GAIN 47 (the BROWSE encoder is relative, as Mixxx reads
  it: 1 up, 127 down); the FX DRY/WET knob (channel 9 CC 4), the BEATS encoder
  (Mixxx's "FX param knob", the panel's other FX knob: channel 9 CC 5,
  relative) and each deck's FX On/Off toggle (channel 9 / 10 CC 3: 0 middle,
  1 up, 2 down). Left out: the jogs (CC 6), the SHIFT layer of BROWSE (CC 1)
  and channel 2 CC 8, which only the second deck's "fader cuts" pads send.

- Numark Mixtrack (Pro) 3 (no MIDI list either): Mixxx's mapping
  (Numark-Mixtrack-3.midi.xml and its scripts, the source of
  catalog/numark_mixtrack_pro_3.py), named as printed on the panel. Per deck on
  channels 2/3: TREBLE 1, MID 2, BASS 3 (the script's "4 - control" EQ
  parameter: 3 = high, 1 = low), FILTER 4, Channel Fader 5, Pitch Fader 24 MSB
  / 56 LSB, the BEATS encoder 19 (relative: 1 up, anything else down) and the
  TOUCH STRIP (CC 26 and 27, both bound to the same strip by Mixxx); on
  channel 1 the CROSSFADER 7, CUE GAIN 8, CUE MIX 9, MASTER GAIN 10 and the
  BROWSE encoder 23 (relative: 1 up, 127 down). The jogs (CC 17) stay out.

- Hercules DJControl Inpulse 500: its official "MIDI COMMANDS" sheet
  (controllers/hardware/hercules/DJControl-Inpulse-500/*.pdf, read on page
  renders; its Channel column is 0-based, as catalog/hercules_inpulse_500.py
  explains), named as printed on the panel. Per deck on channels 2/3: vol
  (CC 0), Filter 1, Low 2, Mid 3, Hi 4, Gain 5, Tempo Fader 8, each MSB with
  its LSB 32 higher, and the Autoloop encoder 14 (relative: 01-3F clockwise,
  7F-40 counterclockwise); on channel 1 the Xfader 0, its curve switch 11
  (00 mix / 7F scratch), Master vol 3, Headphones vol 4, Cue-Master 5, Mic vol
  6, Mic hi 7, Mic low 8, Aux vol 9, Aux Filter 10 and the Browse encoder 1.
  Deck 1 vol's LSB, which the sheet prints as CC 0 again, is CC 32 as Mixxx's
  maintained mapping binds it (deckA.volume.inputLSB, status 0xB1). Left out:
  the SHIFT layer, the jogs and Browse +Assistant (CC 2).

- Hercules DJControl Inpulse 300: no MIDI sheet from Hercules; the Mixxx
  project's maintained mapping (Hercules_DJControl_Inpulse_300.midi.xml,
  Mixxx 2.5), named after its descriptions. Per deck on channels 2/3: Volume
  (CC 0), Filter 1, EQ Low 2, EQ Mid 3, EQ High 4, Gain 5, Tempo 8 (+ its
  LSB 40); on channel 1 the Crossfader 0 and the Browser knob 1 (relative,
  Mixxx's selectknob), and each deck's FX / DRY/WET knobs (CC 6 / 7, which
  Mixxx binds to an effect's level and to its unit's dry/wet; the panel prints
  FX and DRY/WET above each deck, seen on Hercules' top-down photo). Left out:
  the SHIFT layer and the jogs.
- Hercules DJControl Inpulse 200: the same, from Mixxx's
  Hercules_DJControl_Inpulse_200.midi.xml (Mixxx 2.5): no EQ Mid, no CC 6/7;
  CC 12 (a pad's scratch in FX mode) left out.

- Korg nanoKONTROL2: Korg's own documents give no factory CC table; the Mixxx
  project's maintained mapping (Korg nanoKONTROL 2.midi.xml) binds, on
  channel 1, the eight faders to CC 0-7 (Mixxx volumes) and the eight knobs
  above them to CC 16-23 (its script's NK2.knob), strips numbered 1-8 left to
  right as on the panel. Its S / M / R and transport buttons are in the
  library profile (catalog.library.MIXXX_SCRIPT_BUTTONS).

- Behringer CMD Studio 4a: no MIDI list from Behringer; the maintainer's own
  Traktor export (data/traktor/cmd-studio-4a.tsi.zip) binds each of these as
  a knob/fader or a relative encoder, Mixxx's mapping agrees on every number,
  and the names are the panel's (the Quick Start Guide for the front panel's
  PHONES MIX / VOLUME). Like its buttons, a side only changes channel with its
  deck layer: left channel 1 (deck A) / 3 (deck C), right 2 (B) / 4 (D). The
  four FX knobs of a side send the CC numbers of the FX buttons under them.
  Left out: the pitch faders (Pitch Bend, not a CC; Mixxx's "Pitch Slider"). The
  jogs (CC 26 / 58) turn on screen through gui/jog.py.
- Behringer CMD Micro: no MIDI list from Behringer; the maintainer's own
  Traktor export (data/traktor/cmd-studio-4a.tsi.zip, device "CMD MICRO
  Mixer") binds each of these as a knob/fader or a relative encoder, Mixxx's
  mapping agrees on every number, and the names are those of Behringer's
  Traktor map (controllers/hardware/behringer/CMD-micro/) and the panel. All
  on channel 1: PITCH FADER 16/32, TRACK VOLUME 18/34, MAIN LEVEL 48, CUE
  LEVEL 49, BROWSE 50 (relative), CROSSFADER 64. The jogs (17/33) turn on screen
  through gui/jog.py.

Rows the document leaves ambiguous (the deck CC 28 printed between LOAD and
NEEDLE POSITION) are not named.
"""

from __future__ import annotations

# (section, name) per (channel, CC number), per controller name.
_XDJ_XZ: dict[tuple[int, int], tuple[str, str]] = {}


def _decks(section: str, name: str, numbers: tuple[int, int, int, int], channel: int = 5) -> None:
    for deck, number in enumerate(numbers, start=1):
        _XDJ_XZ[(channel, number)] = (section, f"{name} · Deck {deck}")


_decks("MIXER", "CH FADER", (17, 18, 19, 20))
_decks("MIXER", "TRIM", (1, 6, 12, 80))
_decks("MIXER", "EQ HIGH", (2, 7, 14, 81))
_decks("MIXER", "EQ MID", (3, 8, 15, 92))
_decks("MIXER", "EQ LOW", (4, 9, 21, 82))
_decks("MIXER", "CROSSFADER ASSIGN", (65, 66, 67, 68))
_decks("MIXER", "CH CUE (Headphone)", (70, 71, 72, 73))
_decks("EFFECT", "COLOR", (5, 10, 22, 83))
_XDJ_XZ.update({
    # VINYL SPEED ADJUST: 0-127 on each deck's channel; X-PAD: CC 116 in Slider Mode, 117 in Beat Mode.
    # Left out: TIME (CC 13/45 in one mode, CC 45 as a relative count in the other) and the EFFECT / CH
    # SELECT rotary selectors (one CC per position).
    **{(deck, 30): ("DECK", "VINYL SPEED ADJUST") for deck in (1, 2, 3, 4)},
    (5, 116): ("EFFECT", "X-PAD"),
    (5, 117): ("EFFECT", "X-PAD"),
    (5, 30): ("MIC", "MIC 1 EQ HI"),
    (5, 98): ("MIC", "MIC 1 EQ MID"),
    (5, 31): ("MIC", "MIC 1 EQ LOW"),
    (5, 96): ("MIC", "MIC 2 EQ HI"),
    (5, 99): ("MIC", "MIC 2 EQ MID"),
    (5, 97): ("MIC", "MIC 2 EQ LOW"),
    (5, 122): ("MIXER", "AUX TRIM"),
    (1, 79): ("BROWSER", "ROTARY SELECTOR (rotate)"),  # relative: 1-30 clockwise, 127-98 counterclockwise
    (5, 11): ("MIXER", "CROSSFADER"),
    (5, 24): ("MIXER", "MASTER LEVEL"),
    (5, 25): ("MIXER", "BOOTH MONITOR LEVEL"),
    (5, 26): ("MIXER", "HEADPHONES LEVEL"),
    (5, 27): ("MIXER", "HEADPHONES MIXING"),
    (5, 47): ("MIXER", "MASTER EQ HI"),
    (5, 48): ("MIXER", "MASTER EQ MID"),
    (5, 49): ("MIXER", "MASTER EQ LOW"),
    (5, 74): ("MIXER", "MASTER CUE (Headphone)"),
    (5, 91): ("EFFECT", "LEVEL DEPTH"),
    (5, 108): ("EFFECT", "PARAMETER"),
})
for _deck in (1, 2, 3, 4):
    _XDJ_XZ[(_deck, 0)] = ("DECK", "TEMPO")
    _XDJ_XZ[(_deck, 32)] = ("DECK", "TEMPO (fine)")

_DDJ_XP2: dict[tuple[int, int], tuple[str, str]] = {(7, 64): ("BROWSE", "BROWSE rotate")}
for _channel in (5, 6):
    for _msb in (2, 3, 4):
        _DDJ_XP2[(_channel, _msb)] = ("EFFECT", "TOUCH STRIP")
        _DDJ_XP2[(_channel, _msb + 32)] = ("EFFECT", "TOUCH STRIP (fine)")

Table = dict[tuple[int, int], tuple[str, str]]


def _pioneer(decks: int, per_deck: list[tuple[str, str, int]], others: list[tuple[int, str, str, int]]) -> Table:
    """A Pioneer list's table: `per_deck` = (section, name, MSB) on each deck's channel (1..`decks`),
    `others` = (channel, section, name, MSB); the LSB (MSB + 32) is named "(fine)"."""
    table: Table = {}

    def put(channel: int, section: str, name: str, msb: int) -> None:
        table[(channel, msb)] = (section, name)
        table[(channel, msb + 32)] = (section, f"{name} (fine)")

    for deck in range(1, decks + 1):
        for section, name, msb in per_deck:
            put(deck, section, name if section == "DECK" else f"{name} · Deck {deck}", msb)
    for channel, section, name, msb in others:
        put(channel, section, name, msb)
    return table


def _per_deck_on(channel: int, section: str, name: str, first: int, decks: int) -> list[tuple[int, str, str, int]]:
    """One knob per mixer channel, all on `channel`: CC `first` for deck 1, then the next ones."""
    return [(channel, section, f"{name} · Deck {deck}", first + deck - 1) for deck in range(1, decks + 1)]


_MIXER = [("MIXER", "EQ HI", 7), ("MIXER", "EQ MID", 11), ("MIXER", "EQ LOW", 15), ("MIXER", "CH FADER", 19)]

_DDJ_FLX4 = _pioneer(
    2,
    [("DECK", "TEMPO", 0), ("MIXER", "TRIM", 4), *_MIXER],
    [
        (7, "MIXER", "MASTER LEVEL", 8), (7, "MIXER", "CROSSFADER", 31), (7, "MIXER", "MIC LEVEL", 5),
        (7, "MIXER", "HEADPHONE MIX", 12), (7, "MIXER", "HEADPHONE LEVEL", 13),
        # LEVEL/DEPTH: one knob, on channel 5 or 6 as FX ON/OFF's CH1 / CH2 rows; the list's channel
        # column prints 6, its status byte B4 (channel 5), and rekordbox's own DDJ-FLX4 mapping binds both
        # (FX1-1 B402, FX2-1 B502)
        *_per_deck_on(7, "MIXER", "CFX", 23, 2), (5, "EFFECT", "LEVEL/DEPTH", 2), (6, "EFFECT", "LEVEL/DEPTH", 2),
    ],
)
_DDJ_REV1 = _pioneer(
    4,
    [("DECK", "Tempo", 0), ("MIXER", "GAIN (TRIM)", 4), *_MIXER],
    [
        (7, "MIXER", "CROSSFADER", 31), (7, "MIXER", "MASTER LEVEL", 8), (7, "MIXER", "HEADPHONES LEVEL", 13),
        *_per_deck_on(7, "EFFECT", "FILTER", 23, 4),
        # one knob per FX unit; its CC follows the slot that is on (2, 4 or 6)
        *((channel, "EFFECT", "LEVEL/DEPTH", msb) for channel in (5, 6) for msb in (2, 4, 6)),
    ],
)
_FOUR_DECK_MIXER = [
    (7, "MIXER", "CROSSFADER", 31), (7, "MIXER", "MASTER LEVEL", 8), (7, "MIXER", "BOOTH LEVEL", 9),
    (7, "MIXER", "HEADPHONES LEVEL", 13), (7, "MIXER", "MIC EQ HI", 7), (7, "MIXER", "MIC EQ LOW", 15),
    (7, "MIXER", "SAMPLER VOL", 3), (5, "EFFECT", "LEVEL/DEPTH", 2),
]
_DDJ_800 = _pioneer(
    4,
    [("DECK", "Tempo", 0), ("MIXER", "GAIN (TRIM)", 4), *_MIXER],
    [
        *_FOUR_DECK_MIXER, (7, "MIXER", "HEADPHONES MIXING", 12), (7, "MIXER", "MIC1 LEVEL", 5),
        (7, "MIXER", "MIC2 LEVEL", 6), *_per_deck_on(7, "EFFECT", "COLOR FX Parameter", 23, 4),
    ],
)
_DDJ_1000 = _pioneer(
    4,
    [("DECK", "Tempo", 0), ("MIXER", "GAIN (TRIM)", 4), *_MIXER],
    [*_FOUR_DECK_MIXER, (7, "MIXER", "HEADPHONES MIXING", 12), *_per_deck_on(7, "EFFECT", "COLOR FX Parameter", 23, 4)],
)
_DDJ_FLX10 = _pioneer(
    4,
    [("DECK", "TEMPO", 0), ("MIXER", "TRIM", 4), *_MIXER],
    [*_FOUR_DECK_MIXER, (7, "MIXER", "HEADPHONES MIX", 12), *_per_deck_on(7, "EFFECT", "COLOR", 23, 4)],
)
_DDJ_REV5 = _pioneer(
    4,
    [("DECK", "TEMPO", 0), ("MIXER", "TRIM", 4), *_MIXER],
    [
        (7, "MIXER", "MASTER LEVEL", 8), (7, "MIXER", "BOOTH LEVEL", 9), (7, "MIXER", "SAMPLER LEVEL", 3),
        (7, "MIXER", "CROSSFADER", 31), (7, "MIXER", "MIC 1 LEVEL", 5), (7, "MIXER", "MIC 2 LEVEL", 6),
        (7, "MIXER", "MIC EQ LOW", 15), (7, "MIXER", "MIC EQ HI", 14), (7, "MIXER", "CROSSFADER CURVE", 11),
        (7, "MIXER", "HEADPHONES LEVEL", 13), (7, "MIXER", "HEADPHONES MIX", 12),
        # FILTER CH3 / CH4: the list's decimal column prints 24 twice, its hex column 19 / 1A (25 / 26), as
        # rekordbox's own DDJ-REV5 mapping (CFX Parameter CH3 B619, CH4 B61A)
        *_per_deck_on(7, "MIXER", "FILTER", 23, 4),
        # E11 LEVEL/DEPTH: one knob per FX unit; its CC follows the slot that is on (2, 4 or 6)
        *((channel, "EFFECT", "LEVEL/DEPTH", msb) for channel in (5, 6) for msb in (2, 4, 6)),
    ],
)

# The browse knob, BROWSER B1 "rotate" in each list: one relative message, channel 7 CC 64 (up from 0x01, down
# from 0x7F), named as the list's UI column; a unit with two knobs (DDJ-1000, FLX10, REV5) gets this one message for both.
for _table, _name in ((_DDJ_FLX4, "BROWSE"), (_DDJ_REV1, "Rotary Selector"), (_DDJ_800, "Rotary Selector"),
                      (_DDJ_1000, "Rotary Selector"), (_DDJ_FLX10, "BROWSE"), (_DDJ_REV5, "BROWSE")):
    _table[(7, 64)] = ("BROWSER", f"{_name} (rotate)")

_CMD_LC_1: dict[tuple[int, int], tuple[str, str]] = {(8, 16 + i): ("ENCODER", f"Encoder {i + 1}") for i in range(8)}

_DDJ_S1: Table = {
    **{(deck, 0): ("DECK", "TEMPO") for deck in (1, 2)},
    **{(deck, 32): ("DECK", "TEMPO (fine)") for deck in (1, 2)},
    **{(deck, 3): ("DECK", "NEEDLE SEARCH") for deck in (1, 2)},
    **{
        (5, first + deck - 1): ("MIXER", f"{name} · Deck {deck}")
        for name, first in (("TRIM", 0), ("EQ HI", 2), ("EQ MID", 4), ("EQ LOW", 6), ("CH FADER", 8))
        for deck in (1, 2)
    },
    (5, 10): ("MIXER", "CROSSFADER"),
    (3, 3): ("EFFECT", "FX1 LEVEL/DEPTH"),
    (4, 3): ("EFFECT", "FX2 LEVEL/DEPTH"),
    # The rest of the capture (rows learned as "A-Speed-Vinyl", "A-SizeLoop", "FX1-FxSelectDeck",
    # "FX1-SelectFX", "FX1-FxParam", "Browse-Select", "A-FaderStart", "M-CrossFaderRev",
    # "M-CrossFaderCurve"), named as printed on the panel; the values heard tell the kind (`_KINDS`).
    **{(deck, 4): ("DECK", f"VINYL SPEED ADJUST · Deck {deck}") for deck in (1, 2)},
    **{(deck, 19): ("DECK", f"AUTO LOOP (rotate) · Deck {deck}") for deck in (1, 2)},
    **{(5, 95 + deck): ("MIXER", f"FADER START · Deck {deck}") for deck in (1, 2)},
    **{(2 + unit, 0): ("EFFECT", f"FX{unit} CH SELECT") for unit in (1, 2)},
    **{(2 + unit, 1): ("EFFECT", f"FX{unit} EFFECT SELECT") for unit in (1, 2)},
    **{(2 + unit, 2): ("EFFECT", f"FX{unit} PARAMETER") for unit in (1, 2)},
    (5, 64): ("BROWSE", "BROWSE (rotate)"),
    (5, 100): ("MIXER", "CROSSFADER CURVE"),
    (5, 101): ("MIXER", "C.F.REV"),
}

_MIXTRACK_PRO_FX: Table = {
    **{(deck, 9): ("DECK", "Pitch Fader") for deck in (1, 2)},
    **{(deck, 41): ("DECK", "Pitch Fader (fine)") for deck in (1, 2)},
    **{
        (deck, number): ("MIXER", f"{name} · Deck {deck}")
        for name, number in (("LEVEL", 22), ("TREBLE", 23), ("MID", 24), ("BASS", 25), ("FILTER", 26),
                             ("Channel Fader", 28))
        for deck in (1, 2)
    },
    (16, 8): ("MIXER", "CROSSFADER"),
    (15, 35): ("MIXER", "MASTER"),
    (15, 39): ("MIXER", "CUE MIX"),
    (15, 47): ("MIXER", "CUE GAIN"),
    (16, 0): ("BROWSE", "BROWSE (rotate)"),
    (9, 4): ("EFFECT", "DRY/WET"),
    (9, 5): ("EFFECT", "BEATS"),
    (9, 3): ("EFFECT", "FX On/Off · Deck 1"),
    (10, 3): ("EFFECT", "FX On/Off · Deck 2"),
}

_MIXTRACK_3: Table = {
    **{
        (channel, number): (section, f"{name} · Deck {deck}")
        for deck, channel in ((1, 2), (2, 3))
        for section, name, number in (
            ("MIXER", "TREBLE", 1), ("MIXER", "MID", 2), ("MIXER", "BASS", 3), ("MIXER", "FILTER", 4),
            ("MIXER", "Channel Fader", 5), ("DECK", "Pitch Fader", 24), ("DECK", "Pitch Fader (fine)", 56),
            ("EFFECT", "BEATS", 19), ("EFFECT", "TOUCH STRIP", 26), ("EFFECT", "TOUCH STRIP", 27),
        )
    },
    (1, 7): ("MIXER", "CROSSFADER"),
    (1, 8): ("MIXER", "CUE GAIN"),
    (1, 9): ("MIXER", "CUE MIX"),
    (1, 10): ("MIXER", "MASTER GAIN"),
    (1, 23): ("BROWSE", "BROWSE (rotate)"),
}

def _inpulse_500() -> Table:
    table: Table = {}

    def put(channel: int, section: str, name: str, msb: int, fine: bool = True) -> None:
        table[(channel, msb)] = (section, name)
        if fine:
            table[(channel, msb + 32)] = (section, f"{name} (fine)")

    for deck, channel in ((1, 2), (2, 3)):
        # deck 1's LSB: the sheet prints CC 0 again; Mixxx's maintained mapping binds CC 32 (volume.inputLSB)
        put(channel, "MIXER", f"VOL · Deck {deck}", 0)
        for name, msb in (("FILTER", 1), ("LOW", 2), ("MID", 3), ("HIGH", 4), ("GAIN", 5)):
            put(channel, "MIXER", f"{name} · Deck {deck}", msb)
        put(channel, "DECK", f"TEMPO · Deck {deck}", 8)
        table[(channel, 14)] = ("DECK", f"AUTOLOOP (rotate) · Deck {deck}")
    for name, msb in (("XFADER", 0), ("MASTER VOL", 3), ("HEADPHONES VOL", 4), ("CUE/MASTER", 5), ("MIC VOL", 6),
                      ("MIC HIGH", 7), ("MIC LOW", 8), ("AUX VOL", 9), ("AUX FILTER", 10)):
        put(1, "MIXER", name, msb)
    table[(1, 11)] = ("MIXER", "XFADER CURVE")
    table[(1, 1)] = ("BROWSE", "BROWSE (rotate)")
    return table


_INPULSE_500 = _inpulse_500()

_CMD_MICRO: Table = {
    **{(1, 16 * deck): ("DECK", f"PITCH FADER · Deck {deck}") for deck in (1, 2)},
    **{(1, 16 * deck + 2): ("MIXER", f"TRACK VOLUME · Deck {deck}") for deck in (1, 2)},
    (1, 48): ("MIXER", "MAIN LEVEL"),
    (1, 49): ("MIXER", "CUE LEVEL"),
    (1, 50): ("BROWSE", "BROWSE (rotate)"),
    (1, 64): ("MIXER", "CROSSFADER"),
}


def _cmd_studio_4a() -> Table:
    table: Table = {}
    for unit, decks, fx, eq, volume in ((1, ((1, 1), (3, 3)), 16, 96, 112), (2, ((2, 2), (4, 4)), 48, 99, 113)):
        for deck, channel in decks:
            for knob in range(4):
                table[(channel, fx + knob)] = ("FX", f"FX {unit} KNOB {knob + 1} · Deck {deck}")
            for offset, band in enumerate(("HIGH", "MID", "LOW")):
                table[(channel, eq + offset)] = ("MIXER", f"{band} · Deck {deck}")
            table[(channel, volume)] = ("MIXER", f"VOLUME · Deck {deck}")
    table[(1, 1)] = ("BROWSE", "BROWSE (rotate)")
    table[(1, 47)] = ("MIXER", "MAIN")
    table[(1, 114)] = ("MIXER", "CROSSFADER")
    table[(1, 122)] = ("MIXER", "PHONES MIX")
    table[(1, 123)] = ("MIXER", "PHONES VOLUME")
    return table


_CMD_STUDIO_4A = _cmd_studio_4a()


def _inpulse_300(eq_mid: bool = True) -> Table:
    table: Table = {}
    knobs = (("Volume", 0), ("Filter", 1), ("EQ Low", 2), ("EQ Mid", 3), ("EQ High", 4), ("Gain", 5))
    for deck, channel in ((1, 2), (2, 3)):
        for name, cc in knobs:
            if name == "EQ Mid" and not eq_mid:
                continue
            table[(channel, cc)] = ("MIXER", f"{name} · Deck {deck}")
        table[(channel, 8)] = ("DECK", f"Tempo · Deck {deck}")
        table[(channel, 40)] = ("DECK", f"Tempo · Deck {deck} (fine)")
        if eq_mid:  # the 300's FX and DRY/WET knobs: Mixxx binds CC 6 to an effect's level, CC 7 to its dry/wet
            table[(channel, 6)] = ("EFFECT", f"FX · Deck {deck}")
            table[(channel, 7)] = ("EFFECT", f"DRY/WET · Deck {deck}")
    table[(1, 0)] = ("MIXER", "Crossfader")
    table[(1, 1)] = ("BROWSE", "Browser knob (rotate)")
    return table


_INPULSE_300 = _inpulse_300()
_INPULSE_200 = _inpulse_300(eq_mid=False)  # the same messages, one EQ knob fewer

_NANOKONTROL2: Table = {
    **{(1, strip): ("STRIP", f"Fader {strip + 1}") for strip in range(8)},
    **{(1, 16 + strip): ("STRIP", f"Knob {strip + 1}") for strip in range(8)},
}

# Kinds a name alone doesn't tell (`surface_from_catalog` reads the rest from the name).
_KINDS: dict[str, dict[str, str]] = {
    "XDJ-XZ": {"X-PAD": "strip"},
    "Behringer CMD Studio 4a": {f"VOLUME · Deck {deck}": "fader" for deck in (1, 2, 3, 4)},
    "Behringer CMD Micro": {f"TRACK VOLUME · Deck {deck}": "fader" for deck in (1, 2)},
    "DDJ-S1": {
        # relative (1-3 one way, 124-127 the other)
        "AUTO LOOP (rotate) · Deck 1": "encoder",
        "AUTO LOOP (rotate) · Deck 2": "encoder",
        "FX1 EFFECT SELECT": "encoder",
        "FX2 EFFECT SELECT": "encoder",
        "FX1 PARAMETER": "encoder",
        "FX2 PARAMETER": "encoder",
        # a few set positions (0-3, 0/1, 0/2)
        "FX1 CH SELECT": "switch",
        "FX2 CH SELECT": "switch",
        "FADER START · Deck 1": "switch",
        "FADER START · Deck 2": "switch",
        "CROSSFADER CURVE": "switch",
        "C.F.REV": "switch",
    },
    **{
        name: {"Volume · Deck 1": "fader", "Volume · Deck 2": "fader", "Browser knob (rotate)": "encoder"}
        for name in ("Hercules DJControl Inpulse 200", "Hercules DJControl Inpulse 300")
    },
    "Hercules DJControl Inpulse 500": {
        "XFADER": "crossfader",
        "XFADER CURVE": "switch",  # 00 = mix / 7F = scratch
        "VOL · Deck 1": "fader",
        "VOL · Deck 2": "fader",
        "AUTOLOOP (rotate) · Deck 1": "encoder",
        "AUTOLOOP (rotate) · Deck 2": "encoder",
    },
}


def kind(controller: str | None, name: str) -> str | None:
    """The Designer kind of a documented control when its name doesn't tell it, else None."""
    known = _KINDS.get(controller or "", {}).get(name)
    if known is not None or (controller or "") in _TABLES:
        return known
    return next((row[4] for row in _generated(controller) if row[3] == name), None)


def _generated(controller: str | None) -> list:
    """The rows `catalog.library_continuous` read from rekordbox's or Mixxx's
    mapping, for a controller without a list of its own here."""
    from djmidi.catalog.library_continuous import rows_for

    return rows_for(controller)


_TABLES: dict[str, dict[tuple[int, int], tuple[str, str]]] = {
    "DDJ-S1": _DDJ_S1,
    "Numark Mixtrack Pro FX": _MIXTRACK_PRO_FX,
    "Numark Mixtrack (Pro) 3": _MIXTRACK_3,
    "Hercules DJControl Inpulse 500": _INPULSE_500,
    "Behringer CMD Studio 4a": _CMD_STUDIO_4A,
    "Behringer CMD Micro": _CMD_MICRO,
    "Hercules DJControl Inpulse 300": _INPULSE_300,
    "Hercules DJControl Inpulse 200": _INPULSE_200,
    "Korg nanoKONTROL2": _NANOKONTROL2,
    "XDJ-XZ": _XDJ_XZ,
    "DDJ-XP2": _DDJ_XP2,
    "Behringer CMD LC-1": _CMD_LC_1,
    "DDJ-FLX4": _DDJ_FLX4,
    "DDJ-REV1": _DDJ_REV1,
    "DDJ-800": _DDJ_800,
    "DDJ-1000": _DDJ_1000,
    "DDJ-FLX10": _DDJ_FLX10,
    "DDJ-REV5": _DDJ_REV5,
}


# Pitch Bend messages (14-bit, no data1) a controller sends from a fader: channel -> (section, name).
# Behringer CMD Studio 4a (issue #442): the maintainer's own Traktor export binds Ch01-Ch04 PitchBend as
# FaderOrKnob / Direct on decks A-D, and Mixxx's maintained mapping (Behringer CMDStudio4a.midi.xml,
# status 0xE0-0xE3) names each one the deck's "Pitch Slider". Left side decks A/C, right side B/D.
_PITCH_BEND: dict[str, dict[int, tuple[str, str]]] = {
    "Behringer CMD Studio 4a": {deck: ("DECK", f"PITCH FADER · Deck {deck}") for deck in (1, 2, 3, 4)},
}


def pitch_bend_name(controller: str | None, channel: int) -> tuple[str, str] | None:
    """(section, name) of the fader sending Pitch Bend on `channel`, or None."""
    return _PITCH_BEND.get(controller or "", {}).get(channel)


def continuous_name(controller: str | None, channel: int, number: int) -> tuple[str, str] | None:
    """(section, name) of a documented continuous control, or None."""
    return table(controller).get((channel, number))


def table(controller: str | None) -> dict[tuple[int, int], tuple[str, str]]:
    """Every documented continuous control of `controller`: (channel, CC) → (section, name).
    A controller without a list here gets the one generated from rekordbox's or Mixxx's mapping."""
    if (controller or "") in _TABLES:
        return dict(_TABLES[controller or ""])
    return {(row[0], row[1]): (row[2], row[3]) for row in _generated(controller)}


__all__ = ["continuous_name", "kind", "table"]
