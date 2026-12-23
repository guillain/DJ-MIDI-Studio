"""gui/live_values.py -- live faders and knobs on screen (issue #442), Qt-free."""

from djmidi.gui import live_values
from djmidi.gui.geometry import CONTROL_GEOMETRY

STUDIO = "Behringer CMD Studio 4a"


def test_the_studio_4a_pitch_faders_move_from_their_pitch_bend():
    # Traktor export: Ch01-Ch04 PitchBend, FaderOrKnob / Direct; Mixxx: "Pitch Slider".
    assert live_values.value_keys_for_event([STUDIO], "1", "Pitch Bend", "0", "16383") == [
        ((STUDIO, "DISPLAY", "PITCH FADER · Deck 1"), 127)
    ]
    assert live_values.value_keys_for_event([STUDIO], "2", "Pitch Bend", "0", "8192") == [
        ((STUDIO, "DISPLAY", "PITCH FADER · Deck 2"), 64)
    ]
    # Deck C plays on the left side's fader, deck D on the right one's.
    assert live_values.value_keys_for_event([STUDIO], "3", "Pitch Bend", "0", "0")[0][0][2] == "PITCH FADER · Deck 1"
    assert live_values.value_keys_for_event([STUDIO], "4", "Pitch Bend", "0", "0")[0][0][2] == "PITCH FADER · Deck 2"
    for deck in (1, 2):
        assert CONTROL_GEOMETRY[STUDIO][f"PITCH FADER · Deck {deck}"].shape == "rect"


def test_a_documented_control_change_moves_its_marker():
    # CMD Studio 4a VOLUME deck A: CC 112 on channel 1 (continuous_controls).
    assert live_values.value_keys_for_event([STUDIO], "1", "Control Change", "112", "100") == [
        ((STUDIO, "DISPLAY", "VOLUME · Deck 1"), 100)
    ]


def test_unknown_messages_and_other_controllers_move_nothing():
    assert live_values.value_keys_for_event([STUDIO], "1", "Control Change", "3", "10") == []
    assert live_values.value_keys_for_event(["DDJ-XP2"], "1", "Pitch Bend", "0", "100") == []
    assert live_values.value_keys_for_event([STUDIO], "1", "Note On", "44", "127") == []
    assert live_values.value_keys_for_event([STUDIO], None, "Pitch Bend", "0", "1") == []


def test_a_fine_lsb_message_is_skipped():
    from djmidi import continuous_controls

    fine = next(
        (channel, number)
        for (channel, number), (_section, name) in continuous_controls.table("DDJ-1000").items()
        if "(fine)" in name
    )
    assert live_values.value_keys_for_event(["DDJ-1000"], str(fine[0]), "Control Change", str(fine[1]), "5") == []
