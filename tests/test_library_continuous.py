"""Knobs and faders generated from rekordbox's and Mixxx's mappings (catalog.library_continuous)."""

from djmidi import continuous_controls
from djmidi.atelier.surface_from_catalog import extra_controls
from djmidi.catalog import library_continuous

_MIXXX = """<?xml version="1.0"?>
<MixxxControllerPreset><info><name>Test Vendor Box</name></info><controller><controls>
<control><group>[Channel1]</group><key>volume</key><status>0xB0</status><midino>0x07</midino><options><normal/></options></control>
<control><group>[Channel1]</group><key>rate</key><status>0xB0</status><midino>0x08</midino><options><fourteen-bit-msb/></options></control>
<control><group>[Channel1]</group><key>rate</key><status>0xB0</status><midino>0x28</midino><options><fourteen-bit-lsb/></options></control>
<control><group>[Library]</group><key>MoveVertical</key><status>0xB0</status><midino>0x01</midino><options><selectknob/></options></control>
<control><group>[Channel1]</group><key>Box.jog</key><status>0xB0</status><midino>0x0A</midino><options><script-binding/></options></control>
<control><group>[Channel1]</group><key>play</key><status>0xB0</status><midino>0x0B</midino></control>
<control><group>[EqualizerRack1_[Channel2]_Effect1]</group><key>parameter3</key><status>0xB1</status><midino>0x04</midino></control>
</controls></controller></MixxxControllerPreset>"""


def test_mixxx_rows_keep_only_controls_a_knob_or_fader_drives():
    name, rows = library_continuous.mixxx_rows(_MIXXX)
    assert name == "Test Vendor Box"
    assert rows == [
        (1, 7, "MIXER", "VOLUME · Deck 1", "fader"),
        (1, 8, "DECK", "TEMPO · Deck 1", "fader"),
        (1, 1, "BROWSE", "BROWSE (rotate)", "encoder"),
        (2, 4, "MIXER", "EQ HIGH · Deck 2", "knob"),
    ]  # no LSB half, no script binding, no button


def test_build_matches_a_device_with_or_without_its_vendor():
    document = library_continuous.build(["Vendor Box"], mixxx_texts=[_MIXXX])
    assert list(document["controllers"]) == ["Vendor Box"]
    assert document["controllers"]["Vendor Box"]["source"] == "mixxx"


def test_the_generated_file_gives_library_profiles_their_faders():
    # DDJ-400: rekordbox's own mapping, ChannelFader on CC 19 of each deck's channel.
    assert continuous_controls.continuous_name("DDJ-400", 1, 19) == ("Mixer", "Channel Fader · Deck 1")
    assert continuous_controls.kind("DDJ-400", "Cross Fader") == "crossfader"
    assert continuous_controls.kind("DDJ-400", "Browse") == "encoder"
    assert library_continuous.source_of("DDJ-400") == "rekordbox"
    # A hand-checked list wins over the generated one.
    assert continuous_controls.continuous_name("Hercules DJControl Inpulse 300", 1, 1) == ("BROWSE", "Browser knob (rotate)")


def test_no_layer_row_from_rekordbox():
    for name in ("DDJ-400", "DJM-S9", "DDJ-FLX6"):
        assert not [row for row in library_continuous.rows_for(name) if "+" in row[3]], name


def test_the_cmd_micro_and_studio_4a_get_their_knobs_on_their_photos():
    from djmidi.gui.surface_designer import photo_box

    micro = {f.name: f for f in extra_controls("Behringer CMD Micro")}
    assert micro["CROSSFADER"].kind == "crossfader" and micro["BROWSE (rotate)"].kind == "encoder"
    assert micro["TRACK VOLUME · Deck 2"].kind == "fader" and micro["PITCH FADER · Deck 1"].kind == "fader"
    assert set(micro) >= {"MAIN LEVEL", "CUE LEVEL"}  # its own list (its Traktor export), named as printed
    assert library_continuous.rows_for("Behringer CMD Micro") == []
    box = photo_box("Behringer CMD Micro")
    assert all(box(f) is not None for f in micro.values())
    studio = {f.name: f for f in extra_controls("Behringer CMD Studio 4a")}
    box = photo_box("Behringer CMD Studio 4a")
    for name in ("HIGH · Deck 1", "LOW · Deck 2", "VOLUME · Deck 2", "CROSSFADER", "MAIN", "FX 2 KNOB 4 · Deck 2"):
        assert box(studio[name]) is not None, name
    assert library_continuous.rows_for("Behringer CMD Studio 4a") == []  # its own list (its Traktor export) wins
