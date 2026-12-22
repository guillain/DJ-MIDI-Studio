"""Knobs and faders named from Pioneer's MIDI lists (and the CMD LC-1's captured encoders)."""
from __future__ import annotations

import pytest

from djmidi import catalog, continuous_controls
from djmidi.atelier.surface_from_catalog import extra_controls

PIONEER = ("DDJ-FLX4", "DDJ-REV1", "DDJ-800", "DDJ-1000", "DDJ-FLX10", "DDJ-REV5")


@pytest.mark.parametrize("controller", PIONEER)
def test_every_pioneer_knob_has_its_fine_half_and_no_catalog_message(controller):
    table = continuous_controls.table(controller)
    assert table
    for (channel, number), (_section, name) in table.items():
        if name.endswith(" (rotate)"):  # the browse encoder: one relative message, no fine half
            continue
        if name.endswith(" (fine)"):
            assert table[(channel, number - 32)][1] == name.removesuffix(" (fine)")
        else:
            assert table[(channel, number + 32)][1] == f"{name} (fine)"
    catalog_ccs = {
        (int(channel), int(entry.data1))
        for entry in catalog.static_entries(controller)
        if entry.note_or_cc == "CC" and entry.data1.isdigit()
        for channel in entry.channels
        if channel.isdigit()
    }
    assert not catalog_ccs & set(table)


def test_values_read_on_the_lists():
    assert continuous_controls.continuous_name("DDJ-FLX4", 7, 23) == ("MIXER", "CFX · Deck 1")
    assert continuous_controls.continuous_name("DDJ-1000", 3, 4) == ("MIXER", "GAIN (TRIM) · Deck 3")
    assert continuous_controls.continuous_name("DDJ-800", 7, 26) == ("EFFECT", "COLOR FX Parameter · Deck 4")
    assert continuous_controls.continuous_name("DDJ-REV5", 7, 14) == ("MIXER", "MIC EQ HI")
    assert continuous_controls.continuous_name("DDJ-REV1", 6, 4) == ("EFFECT", "LEVEL/DEPTH")
    # rows whose decimal and hex columns disagree are left out, unless rekordbox's own mapping settles them
    assert continuous_controls.continuous_name("DDJ-REV5", 7, 7) is None  # AUX LEVEL
    assert continuous_controls.continuous_name("DDJ-REV5", 7, 12) == ("MIXER", "HEADPHONES MIX")


def test_the_designer_gets_the_mixer_knobs_of_decks_1_and_2():
    kinds = {feature.name: feature.kind for feature in extra_controls("DDJ-REV5")}
    assert kinds["EQ HI · Deck 1"] == "knob" and kinds["CH FADER · Deck 2"] == "fader"
    assert kinds["CROSSFADER"] == "crossfader" and kinds["CROSSFADER CURVE"] == "knob"
    assert "EQ HI · Deck 3" not in kinds


FRONT_PANEL = {"MIC 1 LEVEL", "MIC 2 LEVEL", "CROSSFADER CURVE", "HEADPHONES MIX", "HEADPHONES LEVEL", "MIC EQ HI", "MIC EQ LOW"}


@pytest.mark.parametrize("controller", PIONEER)
def test_every_pioneer_knob_has_its_place_on_the_photo(controller):
    from djmidi.gui.surface_designer import photo_box

    box = photo_box(controller)
    unplaced = {f.name for f in extra_controls(controller) if f.kind != "jog" and box(f) is None}
    assert unplaced == (FRONT_PANEL if controller == "DDJ-REV5" else set())  # the REV5's are on its front panel


def test_a_deck_2_mixer_knob_takes_its_own_marker_not_a_right_side_one():
    from djmidi.gui.geometry import CONTROL_GEOMETRY
    from djmidi.gui.surface_designer import photo_box

    trim = next(f for f in extra_controls("DDJ-FLX4") if f.name == "TRIM · Deck 2")
    marker = CONTROL_GEOMETRY["DDJ-FLX4"]["TRIM · Deck 2"]
    assert photo_box("DDJ-FLX4")(trim) == (marker.x, marker.y, marker.w, marker.h)


def test_the_ddj_s1_knobs_come_from_its_capture_and_sit_on_its_photo():
    import json
    from pathlib import Path

    from djmidi.gui.surface_designer import photo_box

    capture = json.loads(Path("data/controllers/ddj_s1.json").read_text())
    recorded = {(int(e["channel"]), int(e["data1"])) for e in capture["recorded_events"] if e["event_type"] == "Control Change"}
    assert set(continuous_controls.table("DDJ-S1")) <= recorded  # nothing the unit wasn't heard sending
    kinds = {f.name: f.kind for f in extra_controls("DDJ-S1")}
    assert kinds["NEEDLE SEARCH"] == "strip" and kinds["EQ LOW · Deck 2"] == "knob" and kinds["CROSSFADER"] == "crossfader"
    box = photo_box("DDJ-S1")
    assert all(box(f) is not None for f in extra_controls("DDJ-S1"))


def test_xdj_xz_and_ddj_xp2_controls_take_the_kind_their_lists_print():
    from djmidi.gui.surface_designer import photo_box

    xz = {f.name: f.kind for f in extra_controls("XDJ-XZ")}
    assert xz["CH CUE (Headphone) · Deck 1"] == "button" and xz["MASTER CUE (Headphone)"] == "button"  # press, ON/OFF
    assert xz["CROSSFADER ASSIGN · Deck 2"] == "switch"  # A 0 / THRU 64 / B 127
    assert xz["CROSSFADER"] == "crossfader" and xz["EQ LOW · Deck 1"] == "knob"
    assert {f.name: f.kind for f in extra_controls("DDJ-XP2")}["BROWSE rotate"] == "encoder"  # relative
    for controller in ("XDJ-XZ", "DDJ-XP2"):
        box = photo_box(controller)
        assert all(box(f) is not None for f in extra_controls(controller))


@pytest.mark.parametrize("controller", PIONEER)
def test_every_pioneer_browse_knob_is_an_encoder_on_its_photo(controller):
    from djmidi.gui.surface_designer import photo_box

    section, name = continuous_controls.continuous_name(controller, 7, 64)
    assert section == "BROWSER" and name in ("BROWSE (rotate)", "Rotary Selector (rotate)")
    browse = next(f for f in extra_controls(controller) if f.name == name)
    assert browse.kind == "encoder" and photo_box(controller)(browse) is not None


def test_the_mixtrack_pro_fx_knobs_come_from_mixxx_and_sit_on_its_photo():
    from djmidi.gui.surface_designer import photo_box

    kinds = {f.name: f.kind for f in extra_controls("Numark Mixtrack Pro FX")}
    assert kinds["BASS · Deck 2"] == "knob" and kinds["Channel Fader · Deck 1"] == "fader"
    assert kinds["Pitch Fader"] == "fader" and kinds["CROSSFADER"] == "crossfader"
    assert kinds["CUE MIX"] == "knob" and kinds["CUE GAIN"] == "knob"  # not CUE buttons
    assert kinds["BROWSE (rotate)"] == "encoder" and kinds["BEATS"] == "encoder"
    assert kinds["FX On/Off · Deck 2"] == "switch"
    box = photo_box("Numark Mixtrack Pro FX")
    assert all(box(f) is not None for f in extra_controls("Numark Mixtrack Pro FX"))


def test_the_mixtrack_pro_3_has_its_controls_from_mixxx_on_its_photo():
    from djmidi.atelier.surface_from_catalog import catalog_controls
    from djmidi.gui.surface_designer import photo_box

    controller = "Numark Mixtrack (Pro) 3"
    hits = {hit.name for hit in catalog.lookup("3", "Note On", "1") if hit.controller == controller}
    assert hits == {"PLAY/PAUSE"}  # deck 2 on channel 3
    kinds = {f.name: f.kind for f in extra_controls(controller)}
    assert kinds["TREBLE · Deck 1"] == "knob" and kinds["Channel Fader · Deck 2"] == "fader"
    assert kinds["Pitch Fader · Deck 2"] == "fader" and kinds["TOUCH STRIP · Deck 1"] == "strip"
    assert kinds["BEATS · Deck 1"] == "encoder" and kinds["BROWSE (rotate)"] == "encoder"
    assert kinds["CROSSFADER"] == "crossfader" and kinds["CUE MIX"] == "knob"
    box = photo_box(controller)
    assert all(box(f) is not None for f in catalog_controls(controller) + extra_controls(controller))


def test_the_inpulse_500_knobs_come_from_its_sheet_and_sit_on_its_photo():
    from djmidi.gui.surface_designer import photo_box

    controller = "Hercules DJControl Inpulse 500"
    assert continuous_controls.continuous_name(controller, 2, 4) == ("MIXER", "HIGH · Deck 1")  # B1 04
    assert continuous_controls.continuous_name(controller, 3, 32) == ("MIXER", "VOL · Deck 2 (fine)")
    kinds = {f.name: f.kind for f in extra_controls(controller)}
    assert kinds["XFADER"] == "crossfader" and kinds["XFADER CURVE"] == "switch"
    assert kinds["VOL · Deck 1"] == "fader" and kinds["TEMPO · Deck 2"] == "fader"
    assert kinds["AUTOLOOP (rotate) · Deck 2"] == "encoder" and kinds["BROWSE (rotate)"] == "encoder"
    assert kinds["CUE/MASTER"] == "knob" and kinds["MIC VOL"] == "knob"
    box = photo_box(controller)
    assert all(box(f) is not None for f in extra_controls(controller))


def test_the_inpulse_300_knobs_come_from_mixxx():
    controller = "Hercules DJControl Inpulse 300"
    assert continuous_controls.continuous_name(controller, 3, 4) == ("MIXER", "EQ High · Deck 2")
    assert continuous_controls.continuous_name(controller, 2, 6) == ("EFFECT", "FX · Deck 1")  # the panel's FX knob
    kinds = {f.name: f.kind for f in extra_controls(controller)}
    assert kinds["Crossfader"] == "crossfader" and kinds["Browser knob (rotate)"] == "encoder"
    assert kinds["Volume · Deck 1"] == "fader" and kinds["Tempo · Deck 2"] == "fader"
    assert kinds["Gain · Deck 1"] == "knob" and "Tempo · Deck 1 (fine)" not in kinds


def test_the_inpulse_200_knobs_come_from_mixxx_without_an_eq_mid():
    controller = "Hercules DJControl Inpulse 200"
    assert continuous_controls.continuous_name(controller, 2, 4) == ("MIXER", "EQ High · Deck 1")
    assert continuous_controls.continuous_name(controller, 2, 3) is None
    kinds = {f.name: f.kind for f in extra_controls(controller)}
    assert kinds["Crossfader"] == "crossfader" and kinds["Browser knob (rotate)"] == "encoder"
    assert kinds["Volume · Deck 2"] == "fader" and kinds["Filter · Deck 1"] == "knob"


def test_the_cmd_studio_4a_knobs_follow_its_traktor_export_on_both_deck_layers():
    controller = "Behringer CMD Studio 4a"
    # The FX knobs send the CC numbers of the FX buttons under them; deck C is deck A on channel 3.
    assert continuous_controls.continuous_name(controller, 1, 16) == ("FX", "FX 1 KNOB 1 · Deck 1")
    assert continuous_controls.continuous_name(controller, 3, 16) == ("FX", "FX 1 KNOB 1 · Deck 3")
    assert continuous_controls.continuous_name(controller, 4, 101) == ("MIXER", "LOW · Deck 4")
    kinds = {f.name: f.kind for f in extra_controls(controller)}
    assert kinds["VOLUME · Deck 2"] == "fader" and kinds["BROWSE (rotate)"] == "encoder"
    assert "FX 1 KNOB 1 · Deck 3" not in kinds  # decks 1-2 in the Designer


def test_the_ddj_s1_capture_gives_its_encoders_and_switches_too():
    from djmidi.gui.surface_designer import photo_box

    kinds = {f.name: f.kind for f in extra_controls("DDJ-S1")}
    assert kinds["AUTO LOOP (rotate) · Deck 2"] == "encoder"  # learned "B-SizeLoop", heard 127 = one step
    assert kinds["FX1 PARAMETER"] == "encoder" and kinds["BROWSE (rotate)"] == "encoder"
    assert kinds["FX2 CH SELECT"] == "switch" and kinds["C.F.REV"] == "switch"
    assert kinds["FADER START · Deck 1"] == "switch" and kinds["VINYL SPEED ADJUST · Deck 1"] == "knob"
    box = photo_box("DDJ-S1")
    assert all(box(f) is not None for f in extra_controls("DDJ-S1"))


def test_pioneer_lists_agree_with_rekordbox_s_own_mappings_on_the_effect_knobs():
    # DDJ-FLX4: one knob on CH1's or CH2's channel; rekordbox's DDJ-FLX4 mapping binds B402 and B502.
    assert continuous_controls.continuous_name("DDJ-FLX4", 5, 2) == ("EFFECT", "LEVEL/DEPTH")
    assert continuous_controls.continuous_name("DDJ-FLX4", 6, 2) == ("EFFECT", "LEVEL/DEPTH")
    # DDJ-REV5 FILTER CH3 / CH4: the list's hex column, as rekordbox's own mapping.
    assert continuous_controls.continuous_name("DDJ-REV5", 7, 25) == ("MIXER", "FILTER · Deck 3")
    assert continuous_controls.continuous_name("DDJ-REV5", 7, 58) == ("MIXER", "FILTER · Deck 4 (fine)")
    # DDJ-REV5 E11 LEVEL/DEPTH: one knob, its CC follows the FX slot that is on.
    for channel in (5, 6):
        for msb in (2, 4, 6):
            assert continuous_controls.continuous_name("DDJ-REV5", channel, msb) == ("EFFECT", "LEVEL/DEPTH")


def test_the_xdj_xz_vinyl_speed_knobs_and_x_pad_from_its_list():
    from djmidi.gui.surface_designer import photo_box

    assert continuous_controls.continuous_name("XDJ-XZ", 3, 30) == ("DECK", "VINYL SPEED ADJUST")
    assert continuous_controls.continuous_name("XDJ-XZ", 5, 117) == ("EFFECT", "X-PAD")  # Beat Mode
    assert continuous_controls.continuous_name("XDJ-XZ", 5, 45) is None  # TIME: two meanings, left out
    found = [f for f in extra_controls("XDJ-XZ") if f.name in ("VINYL SPEED ADJUST", "X-PAD")]
    assert sorted((f.name, f.kind) for f in found) == [
        ("VINYL SPEED ADJUST", "knob"), ("VINYL SPEED ADJUST", "knob"), ("X-PAD", "strip"),
    ]  # fmt: skip
    box = photo_box("XDJ-XZ")
    assert all(box(f) is not None for f in found)


def test_the_mixtrack_pro_fx_master_and_cue_knobs_on_channel_15_as_mixxx_binds_them():
    # Mixxx's mapping: mainGain / cueMix / cueGain on status 0xBE (channel 15), the crossfader on 0xBF.
    for number, name in ((35, "MASTER"), (39, "CUE MIX"), (47, "CUE GAIN")):
        assert continuous_controls.continuous_name("Numark Mixtrack Pro FX", 15, number) == ("MIXER", name)
        assert continuous_controls.continuous_name("Numark Mixtrack Pro FX", 16, number) is None
    assert continuous_controls.continuous_name("Numark Mixtrack Pro FX", 16, 8) == ("MIXER", "CROSSFADER")


def test_the_xdj_xz_mic_eq_aux_trim_and_rotary_selector_from_its_list_on_its_photo():
    from djmidi.gui.surface_designer import photo_box

    assert continuous_controls.continuous_name("XDJ-XZ", 5, 97) == ("MIC", "MIC 2 EQ LOW")
    assert continuous_controls.continuous_name("XDJ-XZ", 5, 122) == ("MIXER", "AUX TRIM")
    names = {"MIC 1 EQ HI", "MIC 2 EQ MID", "AUX TRIM", "ROTARY SELECTOR (rotate)"}
    found = {f.name: f for f in extra_controls("XDJ-XZ") if f.name in names}
    assert set(found) == names and found["ROTARY SELECTOR (rotate)"].kind == "encoder"
    box = photo_box("XDJ-XZ")
    assert all(box(f) is not None for f in found.values())
    flx4 = [f for f in extra_controls("DDJ-FLX4") if f.name.startswith("LEVEL/DEPTH")]
    assert len(flx4) == 2 and all(photo_box("DDJ-FLX4")(f) is not None for f in flx4)


def test_the_inpulse_200_and_300_knobs_sit_on_hercules_official_photo(tmp_path):
    from djmidi import catalog
    from djmidi.catalog.library import (
        LIBRARY_DIR,
        install_library_profile,
        list_library_profiles,
    )
    from djmidi.gui.controller_image_view import _resolve_image_path
    from djmidi.gui.surface_designer import photo_box

    for profile in list_library_profiles(LIBRARY_DIR):
        if profile.name in ("Hercules DJControl Inpulse 200", "Hercules DJControl Inpulse 300"):
            install_library_profile(profile, tmp_path)
    assert continuous_controls.continuous_name("Hercules DJControl Inpulse 300", 3, 7) == ("EFFECT", "DRY/WET · Deck 2")
    assert continuous_controls.continuous_name("Hercules DJControl Inpulse 200", 2, 6) is None  # no FX knobs
    for controller in ("Hercules DJControl Inpulse 200", "Hercules DJControl Inpulse 300"):
        assert _resolve_image_path(catalog.get_definition(controller).reference_image).exists()
        box = photo_box(controller)
        assert all(box(found) is not None for found in extra_controls(controller))


def test_the_inpulse_500_deck_1_vol_fine_half_as_mixxx_binds_it():
    # The sheet prints deck 1 vol's LSB as CC 0 again; Mixxx binds deckA.volume.inputLSB to 0xB1 0x20.
    assert continuous_controls.continuous_name("Hercules DJControl Inpulse 500", 2, 32) == ("MIXER", "VOL · Deck 1 (fine)")
    assert continuous_controls.continuous_name("Hercules DJControl Inpulse 500", 3, 32) == ("MIXER", "VOL · Deck 2 (fine)")


def test_the_nanokontrol2_comes_from_mixxx_and_sits_on_korg_official_photo(tmp_path):
    from djmidi import catalog
    from djmidi.atelier.surface_from_catalog import catalog_controls
    from djmidi.catalog.library import (
        LIBRARY_DIR,
        install_library_profile,
        list_library_profiles,
    )
    from djmidi.gui.controller_image_view import _resolve_image_path
    from djmidi.gui.surface_designer import photo_box

    name = "Korg nanoKONTROL2"
    for profile in list_library_profiles(LIBRARY_DIR):
        if profile.name == name:
            install_library_profile(profile, tmp_path)
    # Mixxx's Korg nanoKONTROL 2.midi.xml: faders CC 0-7, knobs CC 16-23, S/M/R rows CC 32/48/64 +, PLAY CC 41.
    assert continuous_controls.continuous_name(name, 1, 0) == ("STRIP", "Fader 1")
    assert continuous_controls.continuous_name(name, 1, 23) == ("STRIP", "Knob 8")
    buttons = {(entry.name, entry.data1) for entry in catalog.get_definition(name).static_entries}
    assert {("S 1", "32"), ("M 8", "55"), ("R 1", "64"), ("PLAY", "41"), ("MARKER SET", "60")} <= buttons
    assert len(buttons) == 35
    assert _resolve_image_path(catalog.get_definition(name).reference_image).exists()
    box = photo_box(name)
    features = catalog_controls(name) + extra_controls(name)
    assert len(features) == 51
    assert all(box(found) is not None for found in features)
