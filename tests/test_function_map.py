"""What one control does, from the controller, the DJ's Serato mapping and this app (#804)."""

from djmidi.atelier import function_map as fm
from djmidi.atelier.features import features_for
from djmidi.midi_macros import MacroTrigger, MidiMacro

# Shaped like the maintainer's Serato 5.1 file (data/xdj_xz-ddj_xp2-4decks.xml): a pad, a SHIFT case, an output.
MAPPING = """<midi app=" 5.1.0.25">
    <control channel="8" event_type="Note On" control="64">
        <userio event="click">
            <codfather_st deck_set="Default" deck_id="0" slot_id="0">
                <translation action_on="any" behaviour="explicit"/>
            </codfather_st>
        </userio>
        <userio event="output">
            <codfather_fx deck_set="Default" deck_id="0" slot_id="0">
                <translation action_on="any"/>
            </codfather_fx>
        </userio>
        <case>
            <condition><modifier_1 operator="equal" cmp_value="on"/></condition>
            <userio event="click">
                <cue_point deck_set="Default" deck_id="1" slot_id="2">
                    <translation action_on="any" behaviour="explicit"/>
                </cue_point>
            </userio>
        </case>
    </control>
</midi>
"""


def _feature(controller, channel, number):
    return next(f for f in features_for(controller) if (f.input.channel, f.input.number) == (channel, number) and f.input.kind == "NOTE")


def test_a_pad_gets_its_serato_functions_and_its_macro(tmp_path, monkeypatch):
    mapping = tmp_path / "xdj-xz ddj-xp2 - 4 decks.xml"
    mapping.write_text(MAPPING)
    pad = _feature("DDJ-XP2", 8, 64)
    macro = MidiMacro(name="Siren", triggers=(MacroTrigger("Note On", 8, 64, "DDJ-XP2"),))
    elsewhere = MidiMacro(name="Other", triggers=(MacroTrigger("Note On", 8, 64, "XDJ-XZ (1)"),))
    roles = fm.roles(pad, mapping=mapping, macros=[macro, elsewhere], ports=["DDJ-XP2"])
    assert roles.software == ["Codfather ST · slot 0", "Hot cue 3 · deck 1 (with modifier_1 = on)"]
    assert roles.software_file == "xdj-xz ddj-xp2 - 4 decks"
    assert roles.app == ["Fires the macro Siren"] and not roles.free
    other = fm.roles(_feature("DDJ-XP2", 8, 65), mapping=mapping)
    # Serato drives the DDJ-XP2 with its own support too: never called free, and said so.
    assert not other.free and other.built_in
    assert other.software == ["Not in your mapping file; Serato's own support for the DDJ-XP2 may still use it (not readable)."]


def test_the_shift_button_says_what_it_does_on_the_unit():
    shift = next(f for f in features_for("DDJ-XP2") if f.name == "SHIFT")
    assert fm.controller_roles(shift) == ["Held: the other controls send their SHIFT layer"]


def test_the_mapping_serato_has_loaded_comes_first(tmp_path):
    (tmp_path / "mine.xml").write_text(MAPPING)
    named = tmp_path / "ddj-xp2.xml"
    named.write_text(MAPPING)
    assert fm.loaded_mapping(tmp_path, "mine", "DDJ-XP2", [named]) == tmp_path / "mine.xml"
    assert fm.loaded_mapping(tmp_path, "gone", "DDJ-XP2", [named]) == named
    assert fm.loaded_mapping(tmp_path, None, "XDJ-XZ", [named]) is None


def test_the_studio_card_shows_the_three_roles(tmp_path):
    from djmidi.gui.feature_card import FeatureCard

    mapping = tmp_path / "set.xml"
    mapping.write_text(MAPPING)
    card = FeatureCard()
    card.roles_provider = lambda feature: fm.roles(feature, mapping=mapping)
    card.set_feature(_feature("DDJ-XP2", 8, 64))
    assert card.software_role_label.text().startswith("Codfather ST · slot 0")
    assert card.app_role_label.text() == "nothing known" and card.free_label.isHidden()
    card.set_feature(_feature("DDJ-XP2", 8, 65))
    assert card.free_label.isHidden() and "Serato's own support" in card.software_role_label.text()


def test_a_control_of_a_controller_serato_doesnt_drive_itself_can_be_free(tmp_path, monkeypatch):
    mapping = tmp_path / "set.xml"
    mapping.write_text(MAPPING)
    monkeypatch.setattr(fm, "_supported_software", lambda _controller: ())
    assert fm.roles(_feature("DDJ-XP2", 8, 65), mapping=mapping).free
