import pytest

from djmidi import catalog
from djmidi.catalog import make_sequential_pad_lookup
from djmidi.catalog._registry import ControllerDefinition, register


def test_builtin_controllers_are_registered_at_import():
    assert "DDJ-XP2" in catalog.CONTROLLER_NAMES
    assert "XDJ-XZ" in catalog.CONTROLLER_NAMES
    assert "DDJ-1000" in catalog.CONTROLLER_NAMES
    assert "DDJ-FLX4" in catalog.CONTROLLER_NAMES
    assert "DDJ-REV1" in catalog.CONTROLLER_NAMES
    assert "DDJ-FLX10" in catalog.CONTROLLER_NAMES
    assert "Numark Mixtrack Pro FX" in catalog.CONTROLLER_NAMES
    assert "Hercules DJControl Inpulse 500" in catalog.CONTROLLER_NAMES
    assert "DDJ-REV5" in catalog.CONTROLLER_NAMES
    assert "DDJ-800" in catalog.CONTROLLER_NAMES
    assert "Behringer CMD LC-1" in catalog.CONTROLLER_NAMES
    assert "Korg nanoPAD2" in catalog.CONTROLLER_NAMES
    assert "Behringer CMD Micro" in catalog.CONTROLLER_NAMES
    assert "Behringer CMD Studio 4a" in catalog.CONTROLLER_NAMES
    assert catalog.PAD_COUNTS == {
        "DDJ-XP2": 16,
        "XDJ-XZ": 8,
        "DDJ-1000": 8,
        "DDJ-FLX4": 8,
        "DDJ-S1": 0,
        "DDJ-REV1": 8,
        "DDJ-FLX10": 8,
        "Numark Mixtrack Pro FX": 8,
        "Numark Mixtrack (Pro) 3": 8,
        "Hercules DJControl Inpulse 500": 8,
        "DDJ-REV5": 8,
        "DDJ-800": 8,
        "Behringer CMD LC-1": 0,
        "Korg nanoPAD2": 16,
        "Behringer CMD Micro": 0,
        "Behringer CMD Studio 4a": 0,
    }


def test_builtin_controller_plugins_expose_metadata():
    definitions = {definition.name: definition for definition in catalog.all_controller_definitions()}
    assert definitions["DDJ-XP2"].plugin_id == "pioneer.ddj-xp2"
    assert definitions["DDJ-XP2"].manufacturer == "Pioneer DJ"
    assert definitions["DDJ-XP2"].supported_software == ("serato",)
    # Every controller now names its clean "<slug>/reference.png" render,
    # one subdirectory per controller under controllers/ (see
    # controllers/README.md). The ones with gui/geometry.CONTROL_GEOMETRY
    # were re-measured against it one at a time: DDJ-XP2 (v0.47.54), XDJ-XZ
    # (v0.47.55), DDJ-1000 (v0.47.57), and DDJ-FLX10 / DDJ-REV1 / Numark
    # (v0.47.58). The geometry-free DDJ-FLX4 and Hercules already pointed
    # there.
    assert definitions["DDJ-XP2"].reference_image == "hardware/pioneer/DDJ-XP2/reference.png"
    assert definitions["XDJ-XZ"].reference_image == "hardware/pioneer/XDJ-XZ/reference.png"
    assert definitions["DDJ-1000"].reference_image == "hardware/pioneer/DDJ-1000/reference.png"
    assert definitions["DDJ-FLX10"].reference_image == "hardware/pioneer/DDJ-FLX10/reference.png"
    assert definitions["DDJ-FLX4"].reference_image == "hardware/pioneer/DDJ-FLX4/reference.png"
    assert definitions["DDJ-REV1"].reference_image == "hardware/pioneer/DDJ-REV1/reference.png"
    assert definitions["Numark Mixtrack Pro FX"].reference_image == "hardware/numark/Mixtrack-Pro-FX/reference.png"
    assert definitions["Hercules DJControl Inpulse 500"].reference_image == "hardware/hercules/DJControl-Inpulse-500/reference.png"
    assert definitions["Numark Mixtrack Pro FX"].manufacturer == "Numark"
    assert definitions["Hercules DJControl Inpulse 500"].manufacturer == "Hercules"
    assert definitions["DDJ-FLX10"].plugin_id == "pioneer.ddj-flx10"
    assert definitions["DDJ-FLX10"].supported_software == ("rekordbox", "serato")
    assert definitions["DDJ-REV5"].reference_image == "hardware/pioneer/DDJ-REV5/reference.png"
    assert definitions["DDJ-REV5"].plugin_id == "pioneer.ddj-rev5"
    assert definitions["DDJ-REV5"].manufacturer == "Pioneer DJ"
    assert definitions["DDJ-REV5"].supported_software == ("serato",)
    assert definitions["DDJ-800"].reference_image == "hardware/pioneer/DDJ-800/reference.png"
    assert definitions["DDJ-800"].plugin_id == "pioneer.ddj-800"
    assert definitions["DDJ-800"].manufacturer == "Pioneer DJ"
    assert definitions["DDJ-800"].supported_software == ("serato",)


def test_ddj_flx10_resolves_transport_and_pad_controls():
    transport_hits = catalog.lookup("3", "Note On", "11")
    assert any(hit.controller == "DDJ-FLX10" and hit.name == "PLAY/PAUSE" for hit in transport_hits)

    pad_hits = catalog.lookup("9", "Note On", "31")
    assert any(
        hit.controller == "DDJ-FLX10" and hit.name == "Deck 1 Pad 8 (PAD FX 1, PAGE 2) (+SHIFT)"
        for hit in pad_hits
    )


def test_ddj_flx4_resolves_two_deck_transport_and_pad_controls():
    # Values from the official MIDI Message List (issue #338): PLAY/PAUSE is
    # note 11 on the deck channel, pads are on channels 8/9 (deck 1) and
    # 10/11 (deck 2, +SHIFT on the odd one), note = 16 * mode + pad - 1.
    transport_hits = catalog.lookup("2", "Note On", "11")
    assert any(hit.controller == "DDJ-FLX4" and hit.name == "PLAY/PAUSE" for hit in transport_hits)
    assert not any(hit.controller == "DDJ-FLX4" for hit in catalog.lookup("2", "Note On", "0"))

    pad_hits = catalog.lookup("10", "Note On", "23")
    assert any(hit.controller == "DDJ-FLX4" and hit.name == "Deck 2 Pad 8 (PAD FX 1)" for hit in pad_hits)
    shifted = catalog.lookup("9", "Note On", "119")
    assert any(hit.controller == "DDJ-FLX4" and hit.name == "Deck 1 Pad 8 (KEY SHIFT) (+SHIFT)" for hit in shifted)
    assert not any(hit.controller == "DDJ-FLX4" for hit in catalog.lookup("6", "Note On", "0"))


def test_ddj_flx4_carries_only_buttons_the_hardware_has():
    names = {entry.name for entry in catalog.static_entries("DDJ-FLX4")}
    assert {"PLAY/PAUSE", "CUE", "SHIFT", "IN", "OUT", "4 BEAT/EXIT", "BEAT SYNC"} <= names
    assert not names & {"KEYLOCK", "SLIP", "REVERSE", "QUANTIZE", "MASTER TEMPO", "TEMPO RANGE"}


def test_ddj_rev1_resolves_serato_transport_and_shifted_pad_controls():
    transport_hits = catalog.lookup("3", "Note On", "11")
    assert any(hit.controller == "DDJ-REV1" and hit.name == "PLAY/PAUSE" for hit in transport_hits)

    pad_hits = catalog.lookup("9", "Note On", "23")
    assert any(hit.controller == "DDJ-REV1" and hit.name == "Deck 1 Pad 8 (PAD MODE 2) (+SHIFT)" for hit in pad_hits)


@pytest.mark.parametrize(
    ("controller", "channel", "note"),
    [
        ("DDJ-XP2", "8", 12),
        ("XDJ-XZ", "6", 0),
        ("DDJ-REV1", "8", 0),
    ],
)
def test_pioneer_pad_grids_resolve_all_eight_modes(controller, channel, note):
    """Every Pioneer profile with pad banks must decode modes 1 through 8."""
    xdj_mode_names = (
        "HOT CUE mode",
        "BEAT LOOP mode",
        "SLIP LOOP mode",
        "BEAT JUMP mode",
        "EXTENSION1 mode",
        "EXTENSION2 mode",
        "EXTENSION3 mode",
        "EXTENSION4 mode",
    )
    for mode in range(1, 9):
        hits = catalog.lookup(channel, "Note On", str(note + (mode - 1) * 16))
        matching = [hit for hit in hits if hit.controller == controller]
        assert matching, (controller, mode)
        if controller == "XDJ-XZ":
            assert xdj_mode_names[mode - 1] in matching[0].name
        else:
            assert f"PAD MODE {mode}" in matching[0].name


def test_ddj_1000_pad_grid_resolves_all_sixteen_real_pad_mode_banks():
    """DDJ-1000's pad grid has 16 real pad-mode banks (8 named modes x 2
    pages each), each occupying its own 8-note block -- not the generic 8
    modes/16-note-block shape the other Pioneer profiles share (see
    catalog/ddj_1000.py's docstring for the transcription history)."""
    expected_modes = (
        "HOT CUE, PAGE 1",
        "HOT CUE, PAGE 2",
        "PAD FX 1, PAGE 1",
        "PAD FX 1, PAGE 2",
        "BEAT JUMP, PAGE 1",
        "BEAT JUMP, PAGE 2",
        "SAMPLER, PAGE 1",
        "SAMPLER, PAGE 2",
        "KEYBOARD, PAGE 1",
        "KEYBOARD, PAGE 2",
        "PAD FX 2, PAGE 1",
        "PAD FX 2, PAGE 2",
        "BEAT LOOP, PAGE 1",
        "BEAT LOOP, PAGE 2",
        "KEY SHIFT, PAGE 1",
        "KEY SHIFT, PAGE 2",
    )
    for mode_index, mode_name in enumerate(expected_modes):
        hits = catalog.lookup("8", "Note On", str(mode_index * 8))  # deck 1, pad 1
        matching = [hit for hit in hits if hit.controller == "DDJ-1000"]
        assert matching, mode_index
        assert matching[0].name == f"Deck 1 Pad 1 ({mode_name})"


def test_ddj_1000_pad_grid_shift_channel_uses_the_same_note_range():
    """The +SHIFT state is carried by the channel (9/11/13/15), not a
    different Data1 range -- verified against the PDF, where the +SHIFT row
    for a given pad/mode repeats the same Data1 value as the plain row."""
    hits = catalog.lookup("9", "Note On", "0")  # deck 1 +SHIFT, pad 1, HOT CUE page 1
    matching = [hit for hit in hits if hit.controller == "DDJ-1000"]
    assert matching
    assert matching[0].name == "Deck 1 Pad 1 (HOT CUE, PAGE 1) (+SHIFT)"


def test_ddj_flx10_pad_grid_resolves_all_sixteen_real_pad_mode_banks():
    """DDJ-FLX10's pad grid shares DDJ-1000's 16-real-pad-mode-bank shape
    (verified independently against DDJ-FLX10's own PDF, not assumed)."""
    expected_modes = (
        "HOT CUE, PAGE 1",
        "HOT CUE, PAGE 2",
        "PAD FX 1, PAGE 1",
        "PAD FX 1, PAGE 2",
        "BEAT JUMP, PAGE 1",
        "BEAT JUMP, PAGE 2",
        "SAMPLER, PAGE 1",
        "SAMPLER, PAGE 2",
        "KEYBOARD, PAGE 1",
        "KEYBOARD, PAGE 2",
        "PAD FX 2, PAGE 1",
        "PAD FX 2, PAGE 2",
        "BEAT LOOP, PAGE 1",
        "BEAT LOOP, PAGE 2",
        "KEY SHIFT, PAGE 1",
        "KEY SHIFT, PAGE 2",
    )
    for mode_index, mode_name in enumerate(expected_modes):
        hits = catalog.lookup("8", "Note On", str(mode_index * 8))  # deck 1, pad 1
        matching = [hit for hit in hits if hit.controller == "DDJ-FLX10"]
        assert matching, mode_index
        assert matching[0].name == f"Deck 1 Pad 1 ({mode_name})"


def test_ddj_flx10_deck_section_covers_controls_ddj_1000_does_not_have():
    """DDJ-FLX10 is a materially different, richer controller than
    DDJ-1000 -- these controls (rekordbox stem control, mix point tools,
    4 beat jump) have no DDJ-1000 equivalent at all."""
    for data1, name in (
        ("13", "ACTIVE PART DRUMS"),
        ("89", "MIX POINT SELECT <"),
        ("94", "4 BEAT JUMP <"),
    ):
        hits = catalog.lookup("2", "Note On", data1)
        assert any(hit.controller == "DDJ-FLX10" and hit.name == name for hit in hits)


def test_non_pioneer_controller_plugins_resolve_pad_controls():
    numark_hits = catalog.lookup("5", "Note On", "20")
    assert any(hit.controller == "Numark Mixtrack Pro FX" and hit.name == "Deck 1 Pad 1" for hit in numark_hits)

    hercules_hits = catalog.lookup("8", "Note On", "7")
    assert any(
        hit.controller == "Hercules DJControl Inpulse 500" and hit.name == "Deck 2 Pad 8 (PAD MODE 1)"
        for hit in hercules_hits
    )


def test_controller_detection_ranks_matching_port_name():
    matches = catalog.detect_controller("USB DDJ-XP2 MIDI 1")
    assert matches
    assert matches[0].controller.name == "DDJ-XP2"
    assert matches[0].score == 100


def test_disabled_controller_is_removed_from_active_lookup_and_detection():
    catalog.set_enabled_plugin_ids({"pioneer.ddj-xp2"})
    try:
        assert catalog.CONTROLLER_NAMES == ["DDJ-XP2"]
        assert catalog.lookup("1", "Note On", "36") == []
        assert catalog.detect_controller("Numark Mixtrack Pro FX") == []
    finally:
        catalog.set_enabled_plugin_ids(None)


def test_detect_controller_include_disabled_still_ranks_switched_off_plugins():
    catalog.set_enabled_plugin_ids({"pioneer.ddj-xp2"})
    try:
        assert catalog.detect_controller("Numark Mixtrack Pro FX") == []
        matches = catalog.detect_controller("Numark Mixtrack Pro FX", include_disabled=True)
        assert (matches[0].controller.name, matches[0].score) == ("Numark Mixtrack Pro FX", 100)
        assert all(m.score < 100 for m in matches[1:])  # the Mixtrack (Pro) 3 only resembles it
    finally:
        catalog.set_enabled_plugin_ids(None)


def test_builtin_controller_plugins_are_discovered_without_central_import_list():
    catalog.discover_plugins()
    assert set(catalog.CONTROLLER_NAMES) >= {"DDJ-XP2", "XDJ-XZ", "DDJ-1000"}


def test_registering_twice_raises():
    definition = ControllerDefinition(name="__DuplicateTest__")
    register(definition)
    try:
        with pytest.raises(ValueError, match="already registered"):
            register(definition)
    finally:
        # Registry is process-global; don't leak this test's controller into others.
        del catalog._registry._REGISTRY["__DuplicateTest__"]


def test_register_replace_true_overwrites_existing():
    first = ControllerDefinition(name="__ReplaceTest__", static_entries=[catalog.ControlInfo("__ReplaceTest__", "DECK", "PLAY", "NOTE", ("1",), "0")])
    second = ControllerDefinition(name="__ReplaceTest__", static_entries=[catalog.ControlInfo("__ReplaceTest__", "DECK", "CUE", "NOTE", ("1",), "1")])
    register(first)
    try:
        register(second, replace=True)
        assert catalog.get_definition("__ReplaceTest__") is second
        hits = catalog.lookup("1", "Note On", "1")
        assert any(h.name == "CUE" for h in hits)
    finally:
        del catalog._registry._REGISTRY["__ReplaceTest__"]


def test_unknown_controller_raises():
    with pytest.raises(ValueError, match="Unknown controller"):
        catalog.get_definition("__NoSuchController__")


def test_registering_a_new_controller_is_picked_up_everywhere_without_touching_gui_code():
    """The whole point of the registry: adding a controller is `register(...)`
    plus (normally) one import line in catalog/__init__.py — nothing else."""
    static = [catalog.ControlInfo("__TestPad__", "DECK", "PLAY", "NOTE", ("1",), "10")]
    pad_lookup = make_sequential_pad_lookup("__TestPad__", {"2": 1}, pad_count=4, mode_names=["DEFAULT"])
    definition = ControllerDefinition(
        name="__TestPad__",
        static_entries=static,
        pad_lookup=pad_lookup,
        pad_count=4,
        pad_columns=2,
        section_order=("DECK",),
    )
    register(definition)
    try:
        assert "__TestPad__" in catalog.CONTROLLER_NAMES
        assert catalog.PAD_COUNTS["__TestPad__"] == 4

        hits = catalog.lookup("1", "Note On", "10")
        assert any(h.controller == "__TestPad__" and h.name == "PLAY" for h in hits)

        pad_hits = catalog.lookup("2", "Note On", "1")
        assert any(h.controller == "__TestPad__" and "Pad 2" in h.name for h in pad_hits)

        from djmidi.gui import layout as layout_mod

        cells = layout_mod.build_layout("__TestPad__")
        pad_cells = [c for c in cells if c.section == "PAD"]
        assert len(pad_cells) == 4
        assert {c.col for c in pad_cells} == {0, 1}  # pad_columns=2
    finally:
        del catalog._registry._REGISTRY["__TestPad__"]


def test_make_sequential_pad_lookup_out_of_range_returns_none():
    pad_lookup = make_sequential_pad_lookup("X", {"1": 1}, pad_count=4, mode_names=["A", "B"])
    assert pad_lookup("1", "NOTE", "3") is not None  # pad 4, mode A
    assert pad_lookup("1", "NOTE", "4") is None  # pad index 4 >= pad_count
    assert pad_lookup("1", "NOTE", "32") is None  # mode_index 2 >= len(modes)
    assert pad_lookup("9", "NOTE", "0") is None  # unknown channel
    assert pad_lookup("1", "CC", "0") is None  # wrong kind


def test_numark_mixtrack_pro_fx_follows_mixxx_mapping():
    """Issue #372: values from Mixxx's maintained mapping for this device
    (no vendor MIDI list exists). The old community values are gone."""

    def names(channel, note):
        return {
            hit.name for hit in catalog.lookup(channel, "Note On", str(note)) if hit.controller == "Numark Mixtrack Pro FX"
        }

    assert names("1", 0) == {"PLAY/PAUSE"} and names("2", 4) == {"PLAY/PAUSE +SHIFT"}
    assert names("1", 3) == {"SYNC +SHIFT"}  # was a "LOOP" button before
    assert names("1", 43) == {"PITCH BEND UP +SHIFT"}  # was "Pad 8"
    assert names("1", 36) == set()  # no pad on the deck channels
    assert names("5", 64) == {"LOOP"} and names("6", 53) == {"LOOP DOUBLE"}
    assert names("5", 13) == {"AUTO LOOP"}
    assert names("16", 3) == {"LOAD DECK 2"}
    assert names("5", 27) == {"Deck 1 Pad 8"} and names("6", 35) == {"Deck 2 Pad 8 +SHIFT"}
    assert names("5", 36) == set()
