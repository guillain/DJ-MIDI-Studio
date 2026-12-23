"""gui/jog.py -- live jog-wheel turn resolution (Qt-free)."""

from djmidi.gui import jog
from djmidi.gui.geometry import CONTROL_GEOMETRY


def test_decode_jog_delta_is_signed_around_0x40():
    assert jog.decode_jog_delta(0x41) == 1
    assert jog.decode_jog_delta(0x45) == 5
    assert jog.decode_jog_delta(0x3F) == -1
    assert jog.decode_jog_delta(0x3B) == -5
    assert jog.decode_jog_delta(0x40) == 0


def test_decode_jog_delta_clamps_and_tolerates_garbage():
    assert jog.decode_jog_delta(0x7F) == 63
    assert jog.decode_jog_delta(0x00) == -63
    assert jog.decode_jog_delta(None) == 0
    assert jog.decode_jog_delta("not a number") == 0


def test_jog_keys_resolve_xdj_xz_platter_and_wheel_side_by_deck_channel():
    # XDJ-XZ is the only controller with two physical jogs: left decks (1, 3)
    # -> "Jog wheel", right-tray decks (2, 4) -> "Jog wheel (R)". Every
    # XDJ-XZ jog data1 also collides with DDJ-FLX10's (both 2-deck Pioneer
    # gear on the deck channel), so check membership + the correct side,
    # never an exact one-element list.
    for data1 in ("34", "41"):  # platter 0x22 / 0x29
        for left in ("1", "3"):
            keys = jog.jog_cell_keys_for_event(left, "Control Change", data1)
            assert ("XDJ-XZ", "DISPLAY", "Jog wheel") in keys
            assert ("XDJ-XZ", "DISPLAY", "Jog wheel (R)") not in keys
        for right in ("2", "4"):
            keys = jog.jog_cell_keys_for_event(right, "Control Change", data1)
            assert ("XDJ-XZ", "DISPLAY", "Jog wheel (R)") in keys
            assert ("XDJ-XZ", "DISPLAY", "Jog wheel") not in keys


def test_jog_keys_empty_for_non_jog_events():
    # A Note (the jog *touch*, not the turn) is never a jog turn.
    assert jog.jog_cell_keys_for_event("1", "Note On", "34") == []
    # A CC number that isn't a jog-turn data1.
    assert jog.jog_cell_keys_for_event("1", "Control Change", "7") == []
    # A channel with no jog mapping (XDJ-XZ mixer/FX is channel 5).
    assert jog.jog_cell_keys_for_event("5", "Control Change", "34") == []
    assert jog.jog_cell_keys_for_event(None, None, None) == []


def test_ddj_1000_platter_resolves_on_every_deck_channel():
    # DDJ-1000's schematic draws only the left deck, so any of channels
    # 1-4 spins its single "Jog wheel". Plain 0x21, +SEARCH 0x29, +SHIFT 0x1F.
    for ch in ("1", "2", "3", "4"):
        assert ("DDJ-1000", "DISPLAY", "Jog wheel") in jog.jog_cell_keys_for_event(
            ch, "Control Change", "33"
        )


def test_ddj_flx10_platter_and_wheel_side_resolve_on_every_deck_channel():
    # Vinyl-on 0x22, vinyl-off 0x23, +4-beat-jump 0x29, +SHIFT 0x1F platter;
    # 0x21 / 0x26 wheel-side. Single left-deck marker on any deck channel.
    for data1 in ("34", "35", "41", "31", "33", "38"):
        for ch in ("1", "2", "3", "4"):
            assert ("DDJ-FLX10", "DISPLAY", "Jog wheel") in jog.jog_cell_keys_for_event(
                ch, "Control Change", data1
            )
    # 0x29 ("41", +4 BEAT JUMP) is FLX10's alone among the vinyl-style jogs
    # -- DDJ-REV1 has no such variant.
    assert jog.jog_cell_keys_for_event("1", "Control Change", "41") == [
        ("XDJ-XZ", "DISPLAY", "Jog wheel"),
        ("DDJ-800", "DISPLAY", "Jog wheel"),
        ("DDJ-1000", "DISPLAY", "Jog wheel"),
        ("DDJ-FLX10", "DISPLAY", "Jog wheel"),
        ("DDJ-FLX4", "DISPLAY", "Jog wheel"),
    ]


def test_ddj_flx4_and_ddj_800_jogs_resolve_side_aware_by_deck_channel():
    # FLX4 (Fig. 1-4): 0x22/0x23/0x29 platter, 0x21 wheel side; deck 2 is
    # the right jog. DDJ-800 (Fig. D3) adds 0x1F/0x26; decks 2/4 are right.
    for data1 in ("33", "34", "35", "41"):
        assert ("DDJ-FLX4", "DISPLAY", "Jog wheel") in jog.jog_cell_keys_for_event("1", "Control Change", data1)
        assert ("DDJ-FLX4", "DISPLAY", "Jog wheel (R)") in jog.jog_cell_keys_for_event("2", "Control Change", data1)
    for data1 in ("31", "38"):
        assert not any(k[0] == "DDJ-FLX4" for k in jog.jog_cell_keys_for_event("1", "Control Change", data1))
    # The FLX4 has only two deck channels.
    assert not any(k[0] == "DDJ-FLX4" for k in jog.jog_cell_keys_for_event("3", "Control Change", "34"))
    for data1 in ("31", "33", "34", "35", "38", "41"):
        for ch, label in (("1", "Jog wheel"), ("3", "Jog wheel"), ("2", "Jog wheel (R)"), ("4", "Jog wheel (R)")):
            assert ("DDJ-800", "DISPLAY", label) in jog.jog_cell_keys_for_event(ch, "Control Change", data1)


def test_ddj_rev1_platter_and_wheel_side_resolve_on_every_deck_channel():
    # Same jog CCs as DDJ-FLX10 minus 0x29 (no +4 BEAT JUMP variant).
    for data1 in ("34", "35", "31", "33", "38"):
        for ch in ("1", "2", "3", "4"):
            assert ("DDJ-REV1", "DISPLAY", "Jog wheel") in jog.jog_cell_keys_for_event(
                ch, "Control Change", data1
            )
    assert ("DDJ-REV1", "DISPLAY", "Jog wheel") not in jog.jog_cell_keys_for_event(
        "1", "Control Change", "41"
    )


def test_shared_jog_cc_returns_every_controllers_marker():
    # data1 0x21 ("33") is a jog CC for XDJ-XZ (wheel-side), DDJ-1000
    # (platter), DDJ-FLX10 and DDJ-REV1 (wheel-side), all on the deck
    # channel, and the CMD Micro's right jog -- each view spins only its own.
    keys = set(jog.jog_cell_keys_for_event("1", "Control Change", "33"))
    assert keys == {
        ("XDJ-XZ", "DISPLAY", "Jog wheel"),
        ("DDJ-1000", "DISPLAY", "Jog wheel"),
        ("DDJ-FLX10", "DISPLAY", "Jog wheel"),
        ("DDJ-REV1", "DISPLAY", "Jog wheel"),
        ("DDJ-FLX4", "DISPLAY", "Jog wheel"),
        ("DDJ-800", "DISPLAY", "Jog wheel"),
        ("DDJ-REV5", "DISPLAY", "Jog wheel"),
        ("Behringer CMD Micro", "DISPLAY", "Jog wheel (R)"),  # its right jog, channel 1 CC 33
    }


def test_ddj_rev5_jogs_resolve_side_aware_by_deck_channel():
    # Its MIDI Message List (D3): platter 0x22/0x23 (vinyl on/off), 0x1F
    # (+SHIFT), wheel-side 0x21/0x26; decks 1/3 left, 2/4 right.
    for data1 in ("34", "35", "31", "33", "38"):
        for left in ("1", "3"):
            keys = jog.jog_cell_keys_for_event(left, "Control Change", data1)
            assert ("DDJ-REV5", "DISPLAY", "Jog wheel") in keys
            assert ("DDJ-REV5", "DISPLAY", "Jog wheel (R)") not in keys
        for right in ("2", "4"):
            keys = jog.jog_cell_keys_for_event(right, "Control Change", data1)
            assert ("DDJ-REV5", "DISPLAY", "Jog wheel (R)") in keys
            assert ("DDJ-REV5", "DISPLAY", "Jog wheel") not in keys
    assert not any(
        key[0] == "DDJ-REV5" for key in jog.jog_cell_keys_for_event("1", "Control Change", "41")
    )


def test_twos_complement_decoder_matches_the_inpulse_500_sheet():
    # MIDI COMMANDS sheet, D1-16 / D2-16: "01 > 3F: CC Slow->Fast",
    # "7F > 40: CCW Slow->Fast".
    assert jog.decode_twos_complement_delta(0x01) == 1
    assert jog.decode_twos_complement_delta(0x3F) == 63
    assert jog.decode_twos_complement_delta(0x7F) == -1
    assert jog.decode_twos_complement_delta(0x40) == -64
    assert jog.decode_twos_complement_delta(0) == 0
    assert jog.decode_twos_complement_delta(None) == 0
    assert jog.decode_twos_complement_delta(200) == 0


def test_inpulse_500_jogs_resolve_by_deck_and_shift_channel():
    # Status B1/B4 (deck 1, +Shift) and B2/B5 (deck 2), CC 0x09 / 0x0A.
    left = ("Hercules DJControl Inpulse 500", "DISPLAY", "Jog wheel")
    right = ("Hercules DJControl Inpulse 500", "DISPLAY", "Jog wheel (R)")
    for data1 in ("9", "10"):
        for channel in ("2", "5"):
            keys = jog.jog_cell_keys_for_event(channel, "Control Change", data1)
            assert left in keys and right not in keys
        for channel in ("3", "6"):
            keys = jog.jog_cell_keys_for_event(channel, "Control Change", data1)
            assert right in keys and left not in keys
    # Jog touch (CC 0x08) and deck-1 channel 1 aren't turns.
    assert jog.jog_cell_keys_for_event("2", "Control Change", "8") == []
    assert jog.jog_cell_keys_for_event("1", "Control Change", "9") == []


def test_decode_jog_delta_for_key_uses_each_controllers_encoding():
    inpulse = ("Hercules DJControl Inpulse 500", "DISPLAY", "Jog wheel")
    xdj = ("XDJ-XZ", "DISPLAY", "Jog wheel")
    assert jog.decode_jog_delta_for_key(inpulse, 0x7F) == -1
    assert jog.decode_jog_delta_for_key(inpulse, 0x02) == 2
    assert jog.decode_jog_delta_for_key(xdj, 0x7F) == 63
    assert jog.decode_jog_delta_for_key(xdj, 0x42) == 2


def test_cmd_studio_4a_jogs_turn_from_the_maintainers_traktor_export_and_mixxx():
    """Issue #442: CC 26 on channels 1/3 is the left jog, CC 58 on 2/4 the right
    one (Traktor export: Encoder / Relative; Mixxx: value - 64)."""
    left = ("Behringer CMD Studio 4a", "DISPLAY", "Jog wheel")
    right = ("Behringer CMD Studio 4a", "DISPLAY", "Jog wheel (R)")
    for channel in ("1", "3"):
        assert left in jog.jog_cell_keys_for_event(channel, "Control Change", "26")
        assert right not in jog.jog_cell_keys_for_event(channel, "Control Change", "26")
    for channel in ("2", "4"):
        assert right in jog.jog_cell_keys_for_event(channel, "Control Change", "58")
    assert left not in jog.jog_cell_keys_for_event("1", "Note On", "26")  # the touch, not a turn
    assert jog.jog_turn_messages("Behringer CMD Studio 4a") == [(1, 1, 26), (2, 2, 58)]
    assert jog.decode_jog_delta_for_key(left, 65) == 1
    assert jog.decode_jog_delta_for_key(right, 63) == -1
    geometry = CONTROL_GEOMETRY["Behringer CMD Studio 4a"]
    assert geometry["Jog wheel"].shape == geometry["Jog wheel (R)"].shape == "circle"


def test_cmd_micro_jogs_are_cc_17_and_33_on_channel_1():
    """Traktor export ("CMD MICRO Mixer": Encoder / Relative, decks 1 / 2) and Mixxx agree."""
    left = ("Behringer CMD Micro", "DISPLAY", "Jog wheel")
    right = ("Behringer CMD Micro", "DISPLAY", "Jog wheel (R)")
    assert left in jog.jog_cell_keys_for_event("1", "Control Change", "17")
    assert right in jog.jog_cell_keys_for_event("1", "Control Change", "33")
    assert left not in jog.jog_cell_keys_for_event("2", "Control Change", "17")
    assert jog.jog_turn_messages("Behringer CMD Micro") == [(1, 1, 17), (2, 1, 33)]
    assert {"Jog wheel", "Jog wheel (R)"} <= set(CONTROL_GEOMETRY["Behringer CMD Micro"])
