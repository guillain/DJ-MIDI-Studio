"""Issue #451: categories, resume, SHIFT and multi-press judging in the guided
check; the captures store; the controller library and its audit."""

from djmidi import catalog
from djmidi.atelier import captures as cap
from djmidi.atelier import library as lib
from djmidi.catalog._registry import ControlInfo, ControllerDefinition, register
from djmidi.gui.profile_check import (
    MISMATCH,
    ODD,
    OK,
    ProfileCheck,
    check_items,
    check_sections,
)

NAME = "Library Test"


def _register():
    entries = [
        ControlInfo(NAME, "Deck", "Sync", "NOTE", ("1", "2"), "88"),
        ControlInfo(NAME, "Deck", "Sync +SHIFT", "NOTE", ("1", "2"), "92"),
        ControlInfo(NAME, "Deck", "Cue", "NOTE", ("1", "2"), "12"),
        ControlInfo(NAME, "Deck", "Loop (long press)", "NOTE", ("1",), "40"),
        ControlInfo(NAME, "Browse", "SHIFT", "NOTE", ("7",), "64"),
        ControlInfo(NAME, "Browse", "Load", "NOTE", ("7",), "70"),
    ]
    register(
        ControllerDefinition(name=NAME, static_entries=entries, section_order=("Deck", "Browse")), replace=True
    )


def test_a_check_can_be_limited_to_categories_and_resumed():
    _register()
    assert check_sections(NAME) == ["Deck", "Browse"]
    assert {item.section for item in check_items(NAME, {"Browse"})} == {"Browse"}
    everything = check_items(NAME)
    keys = [item.key for item in everything]
    assert len(set(keys)) == len(keys) and "Deck/Sync/shift" in keys
    resumed = ProfileCheck.start(NAME, only={"Browse/Load/plain"})
    assert [item.title for item in resumed.items] == ["Load"]
    assert next(item for item in everything if "Loop" in item.label).long_press


def test_a_held_shift_is_never_the_control_asked():
    _register()
    check = ProfileCheck.start(NAME, only={"Deck/Sync/shift", "Browse/SHIFT/plain"})
    assert check.current.title == "SHIFT + Sync"
    assert check.judge([("7", "NOTE", "64")]) is None  # SHIFT alone: still waiting
    assert check.judge([("7", "NOTE", "64"), ("1", "NOTE", "92")]).status == OK
    assert check.current.label == "SHIFT"
    assert check.judge([("7", "NOTE", "64")]).status == OK  # asked for SHIFT itself


def test_any_press_of_one_attempt_can_be_the_right_one_and_odd_flags_it():
    _register()
    check = ProfileCheck.start(NAME, only={"Deck/Cue/plain", "Browse/Load/plain"})
    assert check.judge([("3", "NOTE", "114"), ("1", "NOTE", "12")]).got == ("1", "NOTE", "12")
    assert check.mark_odd() and check.results[0].status == ODD
    wrong = check.judge([("7", "NOTE", "71")])
    assert wrong.status == MISMATCH and check.counts()[ODD] == 1


def test_captures_round_trip_and_unknown_software_is_kept_as_other(tmp_path):
    record = cap.CaptureRecord(
        "Deck/Cue/plain", cap.OK, ("1", "NOTE", "12"), (("1", "NOTE", "12"),), "serato", "2026-11-11"
    )
    cap.record_capture(NAME, record, tmp_path)
    cap.record_capture(NAME, cap.CaptureRecord("Deck/Cue/plain", cap.MISMATCH, ("1", "NOTE", "13")), tmp_path)
    loaded = cap.load_captures(NAME, tmp_path)
    assert loaded.records["Deck/Cue/plain|serato"] == record and len(loaded.records) == 2  # one per software
    assert cap.checked_items(loaded, "serato") == {"Deck/Cue/plain": cap.OK}
    raw = cap.captures_file(NAME, tmp_path)
    raw.write_text(raw.read_text().replace('"serato"', '"virtualdj"'))
    assert cap.load_captures(NAME, tmp_path).records["Deck/Cue/plain|other"].software == "other"
    cap.forget_captures(NAME, {"Deck/Cue/plain"}, tmp_path)
    assert cap.load_captures(NAME, tmp_path).records == {}
    raw.write_text("{not json")
    assert cap.load_captures(NAME, tmp_path).records == {}


def test_the_library_maps_captures_onto_atelier_features_and_audits_them():
    _register()
    store = cap.CaptureStore(NAME)
    for record in (
        cap.CaptureRecord("Deck/Sync/plain", cap.OK, ("1", "NOTE", "88"), software="serato"),
        # without software the same button sent something else: not a profile error
        cap.CaptureRecord("Deck/Sync/plain", cap.MISMATCH, ("1", "NOTE", "86")),
        cap.CaptureRecord("Deck/Cue/plain", cap.MISMATCH, ("1", "NOTE", "13")),
    ):
        store.records[record.key] = record
    knowledge = lib.knowledge_for(NAME, store)
    by_id = {entry.feature.id: entry for entry in knowledge}
    assert by_id["deck.sync@1"].status == lib.VERIFIED and by_id["deck.sync@1"].software == "serato"
    assert dict(by_id["deck.sync@1"].per_software) == {"none": lib.MISMATCH, "serato": lib.VERIFIED}
    assert by_id["deck.sync@2"].status == lib.CONTROL_VERIFIED
    assert by_id["deck.cue@1"].status == lib.MISMATCH and by_id["deck.cue@1"].got == ("1", "NOTE", "13")
    assert by_id["browse.load@7"].status == lib.UNTESTED
    assert by_id["deck.sync@1"].source == "documented" and by_id["deck.sync@1"].led == lib.LED_ASSUMED
    rows = {row.item: row for row in lib.audit_controls(NAME, store)}
    assert rows["Deck/Cue/plain"].status == lib.MISMATCH and rows["Deck/Cue/plain"].messages == 2  # one control
    assert rows["Deck/Sync/plain"].status == lib.VERIFIED and rows["Browse/Load/plain"].status == lib.UNTESTED
    counts = lib.audit_counts(list(rows.values()))
    assert counts[lib.VERIFIED] == 1 and counts[lib.MISMATCH] == 1 and counts["total"] == len(rows)
    text = lib.audit_text(NAME, list(rows.values()), "1.2.3")
    assert "## Controller audit: Library Test" in text
    assert text.index("mismatch (got Note 13 ch 1)") < text.index("| Sync | Deck | verified |")
    assert "No DJ software running: mismatch · Serato DJ Pro: verified" in text


def _press(data1, channel="1", data2="127"):
    from djmidi.midi_io import MidiEvent

    return MidiEvent("in", channel, "Note On", str(data1), data2, 0.0, "TEST")


def test_the_dialog_checks_by_category_keeps_verdicts_and_resumes():
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    dialog = ProfileCheckDialog([NAME], ["TEST"], ensure_listening=lambda: True, initial=NAME)
    dialog.software_combo.setCurrentIndex(dialog.software_combo.findData("serato"))
    for section, box in dialog.section_checks.items():
        box.setChecked(section == "Browse")
    assert dialog.start() and dialog.prompt.text().startswith("Press SHIFT")
    assert dialog.feed_event(_press(64, "7"))
    assert dialog.check.current.label == "Load"
    assert dialog.feed_event(_press(71, "7"))  # wrong one
    assert dialog.check.done and "Done!" in dialog.prompt.text()
    store = cap.load_captures(NAME)
    assert store.records["Browse/Load/plain|serato"].status == cap.MISMATCH
    assert store.records["Browse/SHIFT/plain|serato"].software == "serato"
    dialog.scope_combo.setCurrentIndex(dialog.scope_combo.findData("to-redo"))
    assert dialog.start() and [item.label for item in dialog.check.items] == ["Load"]
    dialog.feed_event(_press(70, "7"))
    assert "Bravo" in dialog.prompt.text()
    dialog.tabs.setCurrentIndex(2)
    assert "0 to look at" in dialog.audit_summary.text() and "2 verified" in dialog.audit_summary.text()
    dialog.close()


def test_a_held_shift_waits_and_a_double_press_is_judged_on_the_window():
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    dialog = ProfileCheckDialog([NAME], ["TEST"], ensure_listening=lambda: True, initial=NAME, judge_delay_ms=500)
    dialog.start()
    assert dialog.check.current.title == "Sync"
    dialog.feed_event(_press(12))  # Cue's note first...
    dialog.feed_event(_press(88))  # ...then Sync's, in the same attempt
    assert dialog.check.index == 0  # still waiting for the window to close
    dialog.judge_now()
    assert dialog.check.results[0].status == OK
    dialog.feed_event(_press(64, "7"))  # SHIFT held for SHIFT + Sync: ignored
    dialog.judge_now()
    assert dialog.check.index == 1
    dialog.close()


def test_the_lights_tab_records_what_lit_and_plays_the_show():
    from djmidi.atelier.led_data import load_led_data
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    sent = []
    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message)
    )
    assert dialog.light_next() and sent[-1]["data2"] == 127
    first = dialog._light_features[0]
    dialog.lit_here()
    assert load_led_data(NAME)[first.id].note == first.led.note
    other_index = dialog.lit_other_combo.findData("browse.load@7")
    dialog.lit_other_combo.setCurrentIndex(other_index)
    second = dialog._light_features[1]
    dialog.lit_other()  # the second LED lit Load instead
    assert load_led_data(NAME)["browse.load@7"].note == second.led.note
    dialog.play_light_show()
    for _ in range(len(dialog._light_features) + 1):
        dialog._light_show_step()
    assert dialog.show_yes_button.isEnabled()
    dialog._light_show_answer(True)
    assert "Bravo" in dialog.light_prompt.text()
    dialog.close()


def test_lights_skip_shift_layers_other_pad_banks_and_upper_decks():
    from djmidi.atelier.features import Feature, FeatureInput, LedOutput
    from djmidi.gui.profile_check_dialog import light_candidates

    def feature(name, deck, channel, note, shift=False, bank=None):
        return Feature(name, NAME, "PAD" if bank else "Deck", name, "pad", deck, shift, bank,
                       FeatureInput("NOTE", channel, note), LedOutput(channel, note))

    features = [
        feature("a", 1, 1, 10), feature("a shift", 1, 1, 70, shift=True), feature("a deck 3", 3, 3, 10),
        feature("pad", 1, 8, 0, bank="PAD MODE 1"), feature("pad m2", 1, 8, 16, bank="PAD MODE 2"),
        feature("same lamp", 1, 1, 10),
    ]
    assert [f.name for f in light_candidates(features)] == ["a", "pad"]
    assert [f.name for f in light_candidates(features, upper_decks=True)] == ["a", "a deck 3", "pad"]


def test_captures_and_led_files_are_not_taken_for_profiles(tmp_path):
    from djmidi.catalog.profile import load_user_profiles

    cap.record_capture(NAME, cap.CaptureRecord("Deck/Cue/plain", cap.OK, ("1", "NOTE", "12")), tmp_path)
    (tmp_path / "library-test.leds.json").write_text('{"format": "djmidi-leds/1", "leds": []}')
    assert load_user_profiles(tmp_path) == ([], {})


def test_a_light_gets_its_colours_or_its_channel_from_the_probe():
    from PySide6.QtWidgets import QDialog

    from djmidi.atelier.led_data import load_led_data
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    sent = []

    def probe(dialog):
        # Every value tried, stopped on 5 (red), then on 9 (blue); the light kept.
        dialog.sweep("value")
        for _ in range(4):
            dialog._sweep_step()
        dialog.sweep("value")  # stop: I see it
        assert dialog.value_spin.value() == 5 and not dialog.sweeping
        dialog.colour_edit.setText("red")
        dialog.name_button.click()
        dialog.value_spin.setValue(9)
        dialog.colour_edit.setText("blue")
        dialog.name_button.click()
        # Every channel: each one goes dark before the next lights; stopped on channel 3.
        dialog.sweep("channel")
        dialog._sweep_step()
        dialog._sweep_step()
        dialog.stop_sweep()
        assert dialog.channel_spin.value() == 3
        assert [m["channel_1_based"] for m in sent[-5:]] == [1, 1, 2, 2, 3]
        assert [m["data2"] for m in sent[-5:]] == [127, 0, 127, 0, 127]
        return QDialog.DialogCode.Accepted

    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message),
        open_probe=probe,
    )
    assert not dialog.probe_light_button.isEnabled()
    assert dialog.light_next() and dialog.probe_light_button.isEnabled()
    first = dialog._light_features[0]
    assert dialog.probe_light()
    record = load_led_data(NAME)[first.id]
    assert record.channel == 3 and record.colours == {5: "red", 9: "blue"}
    assert dialog._light_index == 1  # on to the next light
    dialog.close()


def test_a_sweep_stops_at_the_end_and_when_the_probe_closes():
    from djmidi.atelier import feature_by_id
    from djmidi.gui.led_probe_dialog import LedProbeDialog

    catalog.set_enabled_plugin_ids(None)
    sent = []
    probe = LedProbeDialog(feature_by_id("DDJ-XP2", "deck.beat-sync@1"), ["OUT"], sender=lambda **m: sent.append(m))
    probe.sweep("channel")
    for _ in range(16):
        probe._sweep_step()
    assert not probe.sweeping and sent[-1]["data2"] == 0  # the last channel goes dark too
    assert "nothing kept" in probe.status_label.text()
    probe.sweep("value")
    probe.reject()
    assert not probe.sweeping and not probe._sweep_timer.isActive()


def test_the_light_show_plays_each_light_then_each_colour_named():
    from djmidi.atelier.led_data import LedRecord, save_led_record
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    sent = []
    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message)
    )
    lights = dialog._light_features
    first, second = lights[:2]
    # colours named after the list was built: the show reads them as saved now; "red" twice counts once
    one, two = first.led, second.led
    save_led_record(NAME, LedRecord(first.id, one.channel, one.note, colours={5: "red", 6: "red", 9: "blue"}))
    save_led_record(NAME, LedRecord(second.id, two.channel, two.note, colours={9: "blue"}))
    dialog.play_light_show()
    assert "each colour named" in dialog.light_prompt.text()
    steps = dialog._show_steps
    assert len(steps) == len(lights) + 2  # each light alone, then red, then blue
    assert [(light.key, light.value) for light in steps[-2]] == [(first.id, 5)]
    assert [(light.key, light.value) for light in steps[-1]] == [(first.id, 9), (second.id, 9)]
    for _ in range(len(steps) + 1):
        dialog._light_show_step()
    lit = [(m["channel_1_based"], m["data1"], m["data2"]) for m in sent]
    assert lit[:3] == [(one.channel, one.note, 127), (one.channel, one.note, 0), (two.channel, two.note, 127)]
    # red then blue: the first light stays lit from one colour to the next, then everything goes dark
    assert lit[-5:] == [(one.channel, one.note, 5), (one.channel, one.note, 9), (two.channel, two.note, 9),
                        (one.channel, one.note, 0), (two.channel, two.note, 0)]
    assert dialog.show_yes_button.isEnabled()
    dialog.close()


def test_the_colour_chart_names_many_colours_at_once():
    from PySide6.QtWidgets import QDialog

    from djmidi.atelier.features import features_for
    from djmidi.atelier.led_data import load_led_data
    from djmidi.gui.colour_chart_dialog import page_count, page_values
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    assert page_count(32) == 4 and page_count(0) == 0 and page_count(50) == 3
    assert page_values(3, 32)[-1] == 127 and page_values(2, 50)[28:] == [None] * 22

    catalog.set_enabled_plugin_ids(None)
    lc1 = "Behringer CMD LC-1"
    grid = [f for f in features_for(lc1) if f.section == "GRID"]
    sent = []

    def chart(dialog):
        assert len(dialog.features) == 32 and dialog.page_label.text().startswith("Values 0-31")
        # page 1: each pad on its own value, at once
        assert [(m["data1"], m["data2"]) for m in sent[-32:]] == [(f.led.note, n) for n, f in enumerate(grid)]
        dialog.boxes[1].setText("red")
        dialog.boxes[5].setText("green")
        dialog.next_button.click()
        assert sent[-1]["data2"] == 63 and dialog.boxes[1].text() == ""
        dialog.boxes[0].setText("dim red")
        dialog.previous_button.click()
        assert dialog.boxes[1].text() == "red"  # what was typed stays
        dialog.boxes[5].clear()  # not sure after all
        dialog.page = 3
        dialog.show_page(3)
        assert dialog.boxes[-1].placeholderText() == "value 127"
        dialog.on_spin.setValue(0)  # this unit lights on 0 and goes dark on 127
        dialog.off_spin.setValue(127)
        assert dialog.save() == 32
        return QDialog.DialogCode.Accepted

    dialog = ProfileCheckDialog(
        [lc1], ["TEST"], initial=lc1, output_ports=["CMD LC-1"], sender=lambda **m: sent.append(m), open_probe=chart,
    )
    assert dialog.chart_features() == [f for f in dialog._light_features if f.section == "GRID"]
    assert dialog.open_colour_chart()
    leds = load_led_data(lc1)
    assert len(leds) == 32 and leds[grid[7].id].colours == {1: "red", 32: "dim red"}
    assert leds[grid[0].id].channel == grid[0].led.channel and leds[grid[0].id].source.startswith("colour chart")
    assert (leds[grid[0].id].on_value, leds[grid[0].id].off_value) == (0, 127)
    assert [m["data2"] for m in sent[-32:]] == [127] * 32  # closing turns the grid off, with its off value
    assert "2 colours saved for 32 lights" in dialog.status.text()
    dialog.close()

    from djmidi.gui.colour_chart_dialog import ColourChartDialog

    again = ColourChartDialog(lc1, grid, ["CMD LC-1"], sender=lambda **m: sent.append(m))
    assert again.names == {1: "red", 32: "dim red"} and (again.on_spin.value(), again.off_spin.value()) == (0, 127)
    again.show_page(0)
    assert again.boxes[1].text() == "red"  # named before: back in its box
    again.reject()


def test_the_chart_picks_the_controller_port_and_switches_controller():
    from PySide6.QtWidgets import QDialog

    from djmidi.gui.profile_check_dialog import ProfileCheckDialog, controller_output

    catalog.set_enabled_plugin_ids(None)
    lc1 = "Behringer CMD LC-1"
    ports = ["IAC Driver Bus 1", "PIONEER DDJ-XP2", "CMD LC-1"]
    assert controller_output(lc1, ports) == "CMD LC-1" and controller_output("DDJ-XP2", ports) == "PIONEER DDJ-XP2"
    sent = []
    seen = {}

    def chart(dialog):
        # opened on the DDJ-XP2 by mistake: the DJ picks the LC-1 in the chart itself
        seen["first"] = (dialog.controller, dialog.port_combo.currentText())
        dialog.controller_combo.setCurrentText(lc1)
        seen["then"] = (dialog.controller, dialog.port_combo.currentText(), len(dialog.boxes))
        assert sent[-1]["output_port_name"] == "CMD LC-1"
        return QDialog.DialogCode.Rejected

    dialog = ProfileCheckDialog(
        ["DDJ-XP2", lc1], ["TEST"], initial="DDJ-XP2", output_ports=ports,
        sender=lambda **m: sent.append(m), open_probe=chart,
    )
    assert dialog.output_combo.currentText() == "PIONEER DDJ-XP2"  # not the IAC bus listed first
    dialog.open_colour_chart()
    assert seen["first"] == ("DDJ-XP2", "PIONEER DDJ-XP2")
    assert seen["then"] == (lc1, "CMD LC-1", 32)
    dialog.controller_combo.setCurrentText(lc1)
    assert dialog.output_combo.currentText() == "CMD LC-1"
    dialog.close()


def test_nothing_lit_is_saved_and_the_light_show_leaves_it_out():
    from djmidi.atelier.features import features_for
    from djmidi.atelier.led_data import LedRecord, load_led_data
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    assert LedRecord.from_dict(LedRecord("a", 1, 2, dark=True).to_dict()).dark
    sent = []
    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message)
    )
    count = len(dialog._light_features)
    assert dialog.light_next()
    first = dialog._light_features[0]
    dialog.no_light()
    assert load_led_data(NAME)[first.id].dark and "has no light" in dialog.status.text()
    assert next(f for f in features_for(NAME) if f.id == first.id).led is None
    dialog.play_light_show()
    assert first.id not in {light.key for step in dialog._show_steps for light in step}
    dialog._reset_lights()
    assert len(dialog._light_features) == count - 1  # not asked again
    row = next(r for r in lib.audit_controls(NAME) if r.dark)
    assert row.leds == 1  # the same control on deck 2 still has its light
    dialog.close()


def test_a_hidden_light_is_looked_for_on_every_note_and_dark_ones_can_be_asked_again():
    from djmidi.atelier import feature_by_id
    from djmidi.gui.led_probe_dialog import LedProbeDialog
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    catalog.set_enabled_plugin_ids(None)
    sent = []
    probe = LedProbeDialog(feature_by_id("DDJ-XP2", "deck.beat-sync@1"), ["OUT"], sender=lambda **m: sent.append(m))
    probe.on_spin.setValue(0)
    probe.off_spin.setValue(127)
    probe.sweep("note")
    assert not probe.sweep_values_button.isEnabled() and sent[-1]["data1"] == 0 and sent[-1]["data2"] == 0
    probe._sweep_step()
    probe._sweep_step()
    # each note goes dark (127 on this unit) before the next lights
    assert [(m["data1"], m["data2"]) for m in sent[-4:]] == [(0, 127), (1, 0), (1, 127), (2, 0)]
    probe.sweep("note")  # stop: I see it
    assert probe.note_spin.value() == 2 and "note 2" in probe.status_label.text()
    assert probe.record().note == 2
    probe.sweep("note")
    for _ in range(128):  # notes 1 to 127, then the end
        probe._sweep_step()
    assert not probe.sweeping and "Every note tried" in probe.status_label.text()
    probe.reject()

    _register()
    dialog = ProfileCheckDialog([NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **m: None)
    count = len(dialog._light_features)
    dialog.light_next()
    first = dialog._light_features[0]
    dialog.no_light()
    dialog._reset_lights()
    assert len(dialog._light_features) == count - 1
    dialog.dark_box.setChecked(True)  # look for its light again
    again = next(f for f in dialog._light_features if f.id == first.id)
    assert (again.led.channel, again.led.note) == (first.led.channel, first.led.note)
    dialog.close()


def test_the_chart_takes_the_category_picked_with_its_dark_lights():
    from PySide6.QtWidgets import QDialog

    from djmidi.atelier.led_data import load_led_data
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    catalog.set_enabled_plugin_ids(None)
    lc1 = "Behringer CMD LC-1"
    sent = []
    dialog = ProfileCheckDialog(
        [lc1], ["TEST"], initial=lc1, output_ports=["CMD LC-1"], sender=lambda **m: sent.append(m),
        open_probe=lambda chart: QDialog.DialogCode.Rejected,
    )
    assert {f.section for f in dialog.chart_features()} == {"GRID"}  # all categories: the pad grid
    dialog.light_section_combo.setCurrentIndex(dialog.light_section_combo.findData("NUMBER"))
    dialog.light_next()
    dialog.no_light()  # button 1 marked dark first
    assert load_led_data(lc1)
    numbers = dialog.chart_features()
    assert len(numbers) == 8 and {f.section for f in numbers} == {"NUMBER"}  # button 1 is back
    assert dialog.open_colour_chart() is False
    assert [(m["data1"], m["data2"]) for m in sent[-8:]] == [(16 + n, n) for n in range(8)]  # page 1 at once
    dialog.close()


def test_rings_of_leds_are_kept_and_go_round_in_the_light_show():
    from djmidi.atelier.led_data import (
        RING_LED,
        LedRecord,
        load_led_data,
        ring_id,
        rings,
        save_led_record,
    )
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    assert ring_id("Encoder 1", 8) == "ring.encoder-1@8"
    ring = LedRecord(ring_id("Encoder 1", 8), 8, 16, on_value=8, off_value=0, kind=RING_LED, positions=3)
    assert LedRecord.from_dict(ring.to_dict()) == ring
    save_led_record(NAME, ring)
    save_led_record(NAME, LedRecord(ring_id("Encoder 2", 8), 8, 17, kind=RING_LED, positions=3))
    assert [r.note for r in rings(NAME)] == [16, 17] and len(load_led_data(NAME)) == 2
    sent = []
    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message)
    )
    dialog.play_light_show()
    steps = dialog._show_steps
    assert [[(light.number, light.value) for light in step] for step in steps[-3:]] == [
        [(16, 1), (17, 1)], [(16, 2), (17, 2)], [(16, 3), (17, 3)]
    ]  # one LED going round both rings
    for _ in range(len(steps) + 1):
        dialog._light_show_step()
    ring_sends = [(m["data1"], m["data2"]) for m in sent if m["event_type"] == "Control Change"]
    assert ring_sends[:2] == [(16, 1), (17, 1)] and ring_sends[-2:] == [(16, 0), (17, 0)]  # then cleared
    dialog.close()


def test_many_lights_at_once_go_out_paced_and_once_more():
    from PySide6.QtTest import QTest

    from djmidi.gui.profile_check_dialog import (
        SHOW_CHUNK,
        ProfileCheckDialog,
        ShowLight,
    )

    _register()
    sent = []
    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message)
    )
    lights = [ShowLight(f"pad{n}", "", 8, 32 + n, 5, 127) for n in range(10)]
    dialog._show_steps = [lights]
    dialog._show_index = -1
    dialog._light_show_step()
    assert len(sent) == SHOW_CHUNK  # the first chunk at once, the rest a moment later
    QTest.qWait(60)
    assert [m["data1"] for m in sent[:10]] == list(range(32, 42))
    QTest.qWait(250)
    assert [m["data1"] for m in sent] == list(range(32, 42)) * 2  # the whole step once more
    dialog._show_timer.stop()
    dialog.close()


def test_nothing_lit_tries_other_values_before_saving_no_light():
    from djmidi.atelier.led_data import load_led_data
    from djmidi.gui.profile_check_dialog import LOOK_VALUES, ProfileCheckDialog

    _register()
    sent = []
    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message)
    )
    dialog.light_next()
    first = dialog._light_features[0]
    assert sent[-1]["data2"] == 127 and dialog.no_light_button.isHidden()
    dialog.nothing_lit()  # dark on 127: the app tries 0, as the CMD LC-1 pads want
    assert sent[-1]["data2"] == 0 and not load_led_data(NAME)
    assert "Now value 0" in dialog.light_prompt.text() and not dialog.no_light_button.isHidden()
    dialog.lit_here()
    record = load_led_data(NAME)[first.id]
    assert (record.on_value, record.off_value, record.dark) == (0, 127, False)
    assert sent[-2]["data2"] == 127  # it went out on 127 before the next light

    second = dialog._light_features[dialog._light_index]
    assert second.section == first.section
    assert sent[-1]["data2"] == 0 and "Value 0 sent first" in dialog.status.text()  # the category's value first
    for _ in range(len(LOOK_VALUES)):
        dialog.nothing_lit()
    assert [m["data2"] for m in sent[-len(LOOK_VALUES):]] == [127, *(v for v in LOOK_VALUES if v != 0)]
    dialog.nothing_lit()  # every value tried: no light
    assert load_led_data(NAME)[second.id].dark

    dialog._reset_lights()  # the next session starts from what this unit answered
    assert dialog._learned == {first.section: (0, 127)}
    dialog.close()


def test_a_light_not_found_is_kept_to_ask_again_and_never_counted_dark_or_verified():
    from djmidi.atelier.features import features_for
    from djmidi.atelier.led_data import LedRecord, load_led_data
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    assert LedRecord.from_dict(LedRecord("a", 1, 2, unfound=True).to_dict()).unfound
    assert not LedRecord.from_dict(LedRecord("a", 1, 2).to_dict()).unfound
    sent = []
    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message)
    )
    count = len(dialog._light_features)
    assert dialog.light_next()
    assert dialog.unfound_button.isHidden()  # offered once other values were tried, like "No light at all"
    first = dialog._light_features[0]
    dialog.nothing_lit()
    assert not dialog.unfound_button.isHidden()
    dialog.unfound()
    record = load_led_data(NAME)[first.id]
    assert record.unfound and not record.dark and "wasn't found" in dialog.status.text()
    feature = next(f for f in features_for(NAME) if f.id == first.id)
    assert feature.led is not None and not feature.led.verified  # not dark, not verified
    assert dialog.light_tally() == (0, 0)

    dialog.play_light_show()
    assert first.id not in {light.key for step in dialog._show_steps for light in step}
    dialog._reset_lights()
    assert len(dialog._light_features) == count  # still asked
    dialog.unanswered_box.setChecked(True)  # only what has no answer, and what was left as not found
    assert first.id in {f.id for f in dialog._light_features}
    dialog.light_next()
    dialog.lit_here()  # found later: the record becomes a normal one
    assert not load_led_data(NAME)[first.id].unfound
    dialog._reset_lights()
    assert first.id not in {f.id for f in dialog._light_features} and len(dialog._light_features) < count
    dialog._show_timer.stop()
    dialog.close()


def test_a_knob_turned_finds_its_ring_and_the_knobs_next_to_it():
    from PySide6.QtWidgets import QDialog

    from djmidi.atelier.led_data import RING_LED, rings
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog
    from djmidi.midi_io import MidiEvent

    _register()
    sent = []

    def finder_session(finder):
        assert dialog._ring_finder is finder
        knob = MidiEvent("in", "8", "Control Change", "16", "65", 0.0, "CMD LC-1")
        assert dialog.feed_event(knob)  # the dialog is not running a check: the finder takes it
        assert (finder.channel_spin.value(), finder.cc_spin.value()) == (8, 16) and "CC 16" in finder.prompt.text()
        finder.knobs_spin.setValue(8)
        finder.positions_spin.setValue(3)
        finder.name_edit.setText("Encoder")
        finder.go_round()
        finder._round_step()
        finder._round_step()
        finder._round_step()  # past the last LED: stops
        assert not finder._timer.isActive() and "go round" in finder.status_label.text()
        ring = [(m["data1"], m["data2"]) for m in sent if m["event_type"] == "Control Change"]
        assert ring[:8] == [(16 + k, 1) for k in range(8)] and ring[-1] == (23, 3)
        finder.off_spin.setValue(127)  # this unit's rings stay lit on 0
        finder.clear()
        assert [m["data2"] for m in sent[-8:]] == [127] * 8 and "go dark" in finder.status_label.text()
        return QDialog.DialogCode.Accepted

    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **m: sent.append(m),
        open_probe=finder_session,
    )
    assert dialog.open_ring_finder() and dialog._ring_finder is None
    found = rings(NAME)
    assert [(r.feature_id, r.channel, r.note, r.positions, r.kind) for r in found[:2]] == [
        ("ring.encoder-1@8", 8, 16, 3, RING_LED),
        ("ring.encoder-2@8", 8, 17, 3, RING_LED),
    ]
    assert len(found) == 8 and "8 rings" in dialog.status.text()
    assert {r.off_value for r in found} == {127}
    dialog.close()


def test_a_right_deck_light_is_framed_on_the_right_deck():
    """Deck 2's light was framed on deck 1's button (DDJ-XP2, 2026-12-09)."""
    from djmidi.atelier.features import features_for
    from djmidi.gui.geometry import CONTROL_GEOMETRY
    from djmidi.gui.profile_check_dialog import ShowLight, photo_names

    markers = CONTROL_GEOMETRY["DDJ-XP2"]
    sync = {f.input.channel: f for f in features_for("DDJ-XP2") if f.name == "BEAT SYNC" and f.led}
    assert photo_names(sync[1]) == ("BEAT SYNC",)
    assert photo_names(sync[2])[0] == "BEAT SYNC (R)" and "BEAT SYNC (R)" in markers
    assert ShowLight.of(sync[2], 127).name == "BEAT SYNC (R)"
    pad = next(f for f in features_for("DDJ-XP2") if f.name.startswith("Deck 2 Pad 1 ") and f.led)
    assert photo_names(pad)[0] in markers and photo_names(pad)[0].endswith(" (R)") and "(R) (R)" not in photo_names(pad)[0]


def test_xp2_pads_are_framed_where_they_light_with_no_software():
    """With no DJ software a DDJ-XP2's note 0 lights the bottom-left pad (top-left = note 12); with Serato the
    top-left pad sends note 0 (measured 2026-12-10)."""
    from djmidi.atelier.features import features_for
    from djmidi.gui.profile_check_dialog import ShowLight, photo_names

    pads = {f.name: f for f in features_for("DDJ-XP2") if f.section == "PAD" and f.led}
    left_1, left_4 = pads["Deck 1 Pad 1 (PAD MODE 1)"], pads["Deck 1 Pad 4 (PAD MODE 1)"]
    assert photo_names(left_1) == ("Pad 13",)
    assert photo_names(left_4) == ("Pad 16",)
    assert photo_names(pads["Deck 1 Pad 13 (PAD MODE 1)"]) == ("Pad 1",)
    assert photo_names(left_1, "serato") == (left_1.name,)
    assert photo_names(pads["Deck 2 Pad 1 (PAD MODE 1)"])[0] == "Pad 13 (R)"
    assert ShowLight.of(left_1, 127).name == "Pad 13"


def test_previous_goes_back_to_the_light_before_and_lights_it_again():
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    sent = []
    dialog = ProfileCheckDialog(
        [NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **message: sent.append(message)
    )
    assert not dialog.light_previous_button.isEnabled()  # nothing asked yet
    dialog.light_next()
    first, second = dialog._light_features[0], dialog._light_features[1]
    dialog.lit_here()  # ✓ asks the next one by itself
    assert dialog._light_index == 1 and dialog.light_previous_button.isEnabled()
    sent.clear()
    assert dialog.light_previous()
    assert dialog._light_index == 0
    assert sent[0]["data1"] == second.led.note and sent[0]["data2"] == second.led.off_value  # the second one goes out
    assert sent[-1]["data1"] == first.led.note and sent[-1]["data2"] == first.led.on_value  # the first one lit again
    assert not dialog.light_previous()  # nothing before the first
    while dialog.light_next():
        pass
    assert dialog.light_previous_button.isEnabled()  # all asked: back to the last one
    assert dialog.light_previous() and dialog._light_index == len(dialog._light_features) - 1
    dialog.close()


def test_the_light_check_fills_a_bar_and_cheers_with_the_tally():
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    dialog = ProfileCheckDialog([NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **_m: None)
    total = len(dialog._light_features)
    assert dialog.light_progress.maximum() == total and dialog.light_progress.value() == 0
    dialog.light_next()
    dialog.lit_here()  # the first one lit, then the second one is asked
    assert dialog.light_progress.value() == 1
    dialog.no_light()  # the second one: no light
    while dialog._light_index >= 0:
        dialog.lit_here()
    assert dialog.light_progress.value() == total
    assert dialog.light_prompt.text().startswith(f"🎉 Done! {total - 1} light(s) found, 1 with no light")
    dialog.close()


def test_the_dj_sets_by_hand_whether_a_control_has_a_light_and_its_verdict():
    """2026-12-28: the audit shows whether each control has a light and lets the DJ correct it and the status."""
    from djmidi.atelier.features import feature_by_id

    _register()
    rows = {row.item: row for row in lib.audit_controls(NAME)}
    assert rows["Deck/Sync/plain"].light == lib.LIGHT_UNKNOWN
    # A light check that took it for dark switched the light off everywhere; the DJ says it has one after all.
    assert lib.set_light_by_hand(NAME, "Deck/Sync/plain", lib.LIGHT_NONE, day="2026-12-28") == 2
    assert feature_by_id(NAME, "deck.sync@1").led is None
    assert {row.item: row for row in lib.audit_controls(NAME)}["Deck/Sync/plain"].light == lib.LIGHT_NONE
    lib.set_light_by_hand(NAME, "Deck/Sync/plain", lib.LIGHT_SEEN, day="2026-12-28")
    led = feature_by_id(NAME, "deck.sync@1").led
    assert led is not None and led.verified and (led.channel, led.note) == (1, 88)  # the address it had
    assert {row.item: row for row in lib.audit_controls(NAME)}["Deck/Sync/plain"].light == lib.LIGHT_SEEN
    lib.set_light_by_hand(NAME, "Deck/Sync/plain", lib.LIGHT_UNFOUND)
    assert {row.item: row for row in lib.audit_controls(NAME)}["Deck/Sync/plain"].light == lib.LIGHT_UNFOUND
    lib.set_light_by_hand(NAME, "Deck/Sync/plain", lib.LIGHT_UNKNOWN)
    assert {row.item: row for row in lib.audit_controls(NAME)}["Deck/Sync/plain"].light == lib.LIGHT_UNKNOWN

    lib.set_status_by_hand(NAME, "Deck/Cue/plain", lib.VERIFIED, "serato")
    row = {row.item: row for row in lib.audit_controls(NAME)}["Deck/Cue/plain"]
    assert row.status == lib.VERIFIED and dict(row.per_software) == {"serato": lib.VERIFIED}
    assert cap.load_captures(NAME).records["Deck/Cue/plain|serato"].note == "set by hand"
    lib.set_status_by_hand(NAME, "Deck/Cue/plain", lib.UNTESTED, "serato")
    assert {row.item: row for row in lib.audit_controls(NAME)}["Deck/Cue/plain"].status == lib.UNTESTED


def test_the_audit_tab_sets_a_light_and_a_status_by_hand():
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    dialog = ProfileCheckDialog([NAME], ["TEST"], ensure_listening=lambda: True, initial=NAME)
    dialog.software_combo.setCurrentIndex(dialog.software_combo.findData("serato"))
    changed = []
    dialog.libraryChanged.connect(changed.append)
    rows = dialog.refresh_audit()
    index = next(i for i, row in enumerate(rows) if row.item == "Deck/Sync/plain")
    assert dialog.audit_table.horizontalHeaderItem(3).text() == "Light"
    light = dialog.audit_table.cellWidget(index, 3)
    assert light.currentData() == lib.LIGHT_UNKNOWN
    light.setCurrentIndex(light.findData(lib.LIGHT_NONE))
    assert changed == [NAME]
    assert {row.item: row for row in lib.audit_controls(NAME)}["Deck/Sync/plain"].light == lib.LIGHT_NONE
    status = dialog.audit_table.cellWidget(index, 2)
    status.setCurrentIndex(status.findData(lib.VERIFIED))
    row = {row.item: row for row in lib.audit_controls(NAME)}["Deck/Sync/plain"]
    assert row.status == lib.VERIFIED and dict(row.per_software) == {"serato": lib.VERIFIED}
    dialog.refresh_audit()
    assert dialog.audit_table.cellWidget(index, 3).currentData() == lib.LIGHT_NONE


def test_a_control_that_shows_on_the_dj_software_is_kept_apart_from_a_light():
    """2026-12-28: a button with no light whose effect shows on Serato's screen gets its own answer."""
    from djmidi.atelier.features import feature_by_id
    from djmidi.atelier.led_data import load_led_data
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    _register()
    dialog = ProfileCheckDialog([NAME], ["TEST"], initial=NAME, output_ports=["OUT"], sender=lambda **_message: None)
    assert dialog.light_next() and dialog.display_button.isEnabled()
    first = dialog._light_features[0]
    dialog.shows_on_software()
    record = load_led_data(NAME)[first.id]
    assert record.dark and record.display and feature_by_id(NAME, first.id).led is None  # never lit
    assert "shows on the DJ software" in dialog.status.text()
    dialog.close()
    lib.set_light_by_hand(NAME, "Browse/Load/plain", lib.LIGHT_DISPLAY)
    row = {row.item: row for row in lib.audit_controls(NAME)}["Browse/Load/plain"]
    assert row.light == lib.LIGHT_DISPLAY and row.dark
    lib.set_light_by_hand(NAME, "Browse/Load/plain", lib.LIGHT_NONE)
    assert {row.item: row for row in lib.audit_controls(NAME)}["Browse/Load/plain"].light == lib.LIGHT_NONE
