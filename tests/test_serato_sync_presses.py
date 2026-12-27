from djmidi import serato_sync_presses as presses

PRESET = """<midi app=" 5.1.0.25">
    <control channel="8" event_type="Note On" control="64">
    </control>
</midi>
"""


def test_the_xz_sync_set_presses_sync_in_serato_and_leaves_the_rest_to_the_controller():
    recorded = [
        ("Note On", 1, 14, 127),  # TIME MODE: not a Serato press
        ("Note On", 1, 14, 0),
        ("Note On", 1, 31, 127),  # SYNC deck 1
        ("Note On", 1, 31, 0),  # its release
        ("Note On", 2, 31, 127),  # SYNC deck 2
    ]
    assert presses.serato_presses("XDJ-XZ", recorded) == [(16, 96, 127), (16, 97, 127)]
    assert presses.serato_presses("Behringer CMD LC-1", [("Note On", 8, 16, 1)]) == []


def test_the_copy_adds_sync_for_four_decks_once_and_keeps_the_djs_mapping_as_it_is(tmp_path):
    source = tmp_path / "mine.xml"
    source.write_text(PRESET, encoding="utf-8")
    copy = presses.write_copy(tmp_path, "mine")
    assert copy.name == "mine + DJ MIDI Studio.xml"
    assert source.read_text(encoding="utf-8") == PRESET  # untouched
    text = copy.read_text(encoding="utf-8")
    assert text.startswith(PRESET[: PRESET.rindex("</midi>")]) and text.endswith("</midi>\n")
    for deck in (1, 2, 3, 4):
        assert f'<control channel="16" event_type="Note On" control="{95 + deck}">' in text
        assert f'<sync deck_set="Default" deck_id="{deck - 1}" slot_id="0">' in text
    assert 'behaviour="explicit"' in text  # a press sets SYNC on, never toggles it off
    assert presses.has_presses(text) and presses.with_presses(text) == text


def test_a_sync_set_named_after_a_port_or_unknown_never_crashes():
    from djmidi.serato_sync_presses import serato_presses

    assert serato_presses("Nothing We Know", [("Note On", 1, 1, 127)]) == []
    assert serato_presses("XDJ-XZ (2)", [("Note On", 1, 1, 127)]) == serato_presses("XDJ-XZ", [("Note On", 1, 1, 127)])
