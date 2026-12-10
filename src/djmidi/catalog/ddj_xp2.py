"""DDJ-XP2 controller definition, transcribed from Pioneer's official MIDI
Message List PDF (linked in README.md). See catalog/__init__.py for scope
notes (discrete press/toggle controls only) shared across all controllers.
"""

from __future__ import annotations

from djmidi.catalog._registry import (
    ControlInfo,
    ControllerDefinition,
    NoteOrCC,
    _parse_midi_note,
    register,
)

# MIDI channel assignment (decimal): 1-4 = DECK 1-4, 5/6 = SLIDE FX 1/2,
# 7 = BROWSER, 8/10/12/14 = DECK 1-4 PAD (no shift), 9/11/13/15 = same +SHIFT,
# 16 = MIDI-OUT illumination.

_DECK_CH = ("1", "2", "3", "4")
_FX_CH = ("5", "6")
_BROWSE_CH = ("7",)
_OUT_CH = ("16",)
_PAD_CH_TO_DECK = {"8": 1, "10": 2, "12": 3, "14": 4, "9": 1, "11": 2, "13": 3, "15": 4}
_PAD_SHIFT_CHANNELS = {"9", "11", "13", "15"}

_STATIC: list[ControlInfo] = [
    ControlInfo("DDJ-XP2", "DECK", "4 BEAT LOOP", "NOTE", _DECK_CH, "20"),
    ControlInfo("DDJ-XP2", "DECK", "4 BEAT LOOP (+SHIFT)", "NOTE", _DECK_CH, "80"),
    # 1/2X and 2X: a real DDJ-XP2 sends 18 / 19 while Serato drives it (as
    # rekordbox's bundled mapping says) and 16 / 17 (the official PDF's) with
    # no DJ software running -- captured 2026-11-10, deck 1, four runs (#356).
    # Serato also switches the pad notes (modes 5-8 exist only under it).
    ControlInfo("DDJ-XP2", "DECK", "1/2X", "NOTE", _DECK_CH, "18"),
    ControlInfo("DDJ-XP2", "DECK", "1/2X (+SHIFT)", "NOTE", _DECK_CH, "76"),
    ControlInfo("DDJ-XP2", "DECK", "2X", "NOTE", _DECK_CH, "19"),
    ControlInfo("DDJ-XP2", "DECK", "2X (+SHIFT)", "NOTE", _DECK_CH, "77"),
    ControlInfo("DDJ-XP2", "DECK", "QUANTIZE", "NOTE", _DECK_CH, "53"),
    ControlInfo("DDJ-XP2", "DECK", "QUANTIZE (+SHIFT)", "NOTE", _DECK_CH, "57"),
    ControlInfo("DDJ-XP2", "DECK", "BEAT SYNC", "NOTE", _DECK_CH, "88"),
    ControlInfo("DDJ-XP2", "DECK", "BEAT SYNC (+SHIFT)", "NOTE", _DECK_CH, "92"),
    ControlInfo("DDJ-XP2", "DECK", "SILENT CUE", "NOTE", _DECK_CH, "104"),
    ControlInfo("DDJ-XP2", "DECK", "SILENT CUE (+SHIFT)", "NOTE", _DECK_CH, "120"),
    ControlInfo("DDJ-XP2", "DECK", "KEY -", "NOTE", _DECK_CH, "10"),
    ControlInfo("DDJ-XP2", "DECK", "KEY - (+SHIFT)", "NOTE", _DECK_CH, "101"),
    ControlInfo("DDJ-XP2", "DECK", "KEY +", "NOTE", _DECK_CH, "121"),
    ControlInfo("DDJ-XP2", "DECK", "KEY + (+SHIFT)", "NOTE", _DECK_CH, "100"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 1", "NOTE", _DECK_CH, "27"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 1 (+SHIFT)", "NOTE", _DECK_CH, "105"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 2", "NOTE", _DECK_CH, "30"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 2 (+SHIFT)", "NOTE", _DECK_CH, "107"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 3", "NOTE", _DECK_CH, "32"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 3 (+SHIFT)", "NOTE", _DECK_CH, "109"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 4", "NOTE", _DECK_CH, "34"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 4 (+SHIFT)", "NOTE", _DECK_CH, "111"),
    # The second physical click is emitted as a distinct NOTE (27->28,
    # 30->31, 32->33, 34->35), not as a repeated first click -- only while
    # Serato drives the XP2: with no DJ software running, a second click
    # resends the first note (guided check, 2026-11-25).
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 5", "NOTE", _DECK_CH, "28"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 5 (+SHIFT)", "NOTE", _DECK_CH, "106"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 6", "NOTE", _DECK_CH, "31"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 6 (+SHIFT)", "NOTE", _DECK_CH, "108"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 7", "NOTE", _DECK_CH, "33"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 7 (+SHIFT)", "NOTE", _DECK_CH, "110"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 8", "NOTE", _DECK_CH, "35"),
    ControlInfo("DDJ-XP2", "PAD MODE", "PAD MODE 8 (+SHIFT)", "NOTE", _DECK_CH, "112"),
    ControlInfo("DDJ-XP2", "EFFECT", "EFFECT 1", "NOTE", _FX_CH, "112"),
    ControlInfo("DDJ-XP2", "EFFECT", "EFFECT 1 (+SHIFT)", "NOTE", _FX_CH, "115"),
    ControlInfo("DDJ-XP2", "EFFECT", "EFFECT 2", "NOTE", _FX_CH, "113"),
    ControlInfo("DDJ-XP2", "EFFECT", "EFFECT 2 (+SHIFT)", "NOTE", _FX_CH, "116"),
    ControlInfo("DDJ-XP2", "EFFECT", "EFFECT 3", "NOTE", _FX_CH, "114"),
    ControlInfo("DDJ-XP2", "EFFECT", "EFFECT 3 (+SHIFT)", "NOTE", _FX_CH, "117"),
    ControlInfo("DDJ-XP2", "EFFECT", "TOUCH STRIP HOLD", "NOTE", _FX_CH, "118"),
    ControlInfo("DDJ-XP2", "BROWSE", "Rotary Selector (press)", "NOTE", _BROWSE_CH, "65"),
    ControlInfo("DDJ-XP2", "BROWSE", "Rotary Selector (+SHIFT press)", "NOTE", _BROWSE_CH, "66"),
    ControlInfo("DDJ-XP2", "BROWSE", "LOAD DECK 1", "NOTE", _BROWSE_CH, "70"),
    ControlInfo("DDJ-XP2", "BROWSE", "LOAD DECK 2", "NOTE", _BROWSE_CH, "71"),
    ControlInfo("DDJ-XP2", "BROWSE", "LOAD DECK 3", "NOTE", _BROWSE_CH, "72"),
    ControlInfo("DDJ-XP2", "BROWSE", "LOAD DECK 4", "NOTE", _BROWSE_CH, "73"),
    ControlInfo("DDJ-XP2", "OTHER", "SHIFT", "NOTE", _BROWSE_CH, "64"),
    ControlInfo("DDJ-XP2", "MIDI-OUT", "Loaded (Deck 1)", "NOTE", _OUT_CH, "0"),
    ControlInfo("DDJ-XP2", "MIDI-OUT", "Loaded (Deck 2)", "NOTE", _OUT_CH, "1"),
    ControlInfo("DDJ-XP2", "MIDI-OUT", "Loaded (Deck 3)", "NOTE", _OUT_CH, "2"),
    ControlInfo("DDJ-XP2", "MIDI-OUT", "Loaded (Deck 4)", "NOTE", _OUT_CH, "3"),
]


def _pad_lookup(channel: str, kind: NoteOrCC, data1: str) -> ControlInfo | None:
    """16 pads x 8 modes, MIDI note = base(pad) + (mode-1)*16, where
    base(pad) walks each group of 4 pads top row to bottom: pad1-4 -> 0-3,
    pad5-8 -> 4-7, pad9-12 -> 8-11, pad13-16 -> 12-15 (verified against real
    hardware over the Live Monitor tab -- see the `control-layout-geometry`
    project memory; an earlier reading of the PDF had this inverted, which
    the maintainer caught as "pad rows read 4->1 top to bottom instead of
    1->4" against their real DDJ-XP2). Not a case for
    make_sequential_pad_lookup() — the note order isn't linear."""
    if kind != "NOTE" or channel not in _PAD_CH_TO_DECK:
        return None
    note = _parse_midi_note(data1)
    if note is None:
        return None
    mode = note // 16 + 1
    base = note % 16
    group, pos = divmod(base, 4)
    pad = group * 4 + pos + 1
    deck = _PAD_CH_TO_DECK[channel]
    shift_suffix = " +SHIFT" if channel in _PAD_SHIFT_CHANNELS else ""
    name = f"Deck {deck} Pad {pad} (PAD MODE {mode}){shift_suffix}"
    return ControlInfo("DDJ-XP2", "PAD", name, "NOTE", (channel,), data1)


register(
    ControllerDefinition(
        name="DDJ-XP2",
        plugin_id="pioneer.ddj-xp2",
        manufacturer="Pioneer DJ",
        supported_software=("serato",),
        reference_image="hardware/pioneer/DDJ-XP2/reference.png",
        display_order=10,
        static_entries=_STATIC,
        pad_lookup=_pad_lookup,
        pad_count=16,
        pad_columns=4,
        # Measured 2026-12-10: with no DJ software the top-left pad sends note 12 and note 0 lights the
        # bottom-left pad; with Serato running the top-left pad sends note 0.
        pad_rows_from_bottom_with=("none",),
        section_order=("DECK", "PAD MODE", "EFFECT", "BROWSE", "OTHER", "MIDI-OUT"),
    )
)
