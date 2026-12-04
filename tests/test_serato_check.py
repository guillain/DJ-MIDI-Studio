"""Tests → Check a Serato Export: the test preset and the guided sequence."""

import json
import xml.etree.ElementTree as ET

from djmidi import serato_check
from djmidi.atelier import serato_export


def test_the_test_preset_exports_every_check_from_real_bindings():
    root = ET.fromstring(serato_check.preset_xml())
    controls = root.findall("control")
    assert len(controls) == serato_export.COPIES * len(serato_check.CHECKS)
    first = controls[: len(serato_check.CHECKS)]
    assert [(c.get("channel"), c.get("event_type"), c.get("control")) for c in first] == [
        ("16", "Note On", "0"), ("16", "Note On", "1"), ("16", "Note On", "2"), ("16", "Note On", "3"),
        ("16", "Control Change", "20"),
    ]
    assert [c.find("userio[@event='click']")[0].tag for c in first] == [
        "cue_point", "cue_point", "play", "sync", "effect_level_1_slot_parameter_1"
    ]
    assert serato_check.sweep_values()[:3] == [0, 2, 4] and max(serato_check.sweep_values()) == 127


def test_the_preset_goes_only_where_the_dj_asks_and_only_as_our_file(tmp_path):
    other = tmp_path / "mine.xml"
    other.write_text("<midi/>", encoding="utf-8")
    path = serato_check.install_preset(tmp_path)
    assert path == tmp_path / "djmidi-check.xml" and other.read_text(encoding="utf-8") == "<midi/>"
    assert serato_check.serato_midi_folder(tmp_path).parts[-4:] == ("Music", "_Serato_", "MIDI", "Xml")


def test_the_dialog_counts_down_sends_and_records_the_answers(tmp_path):
    from djmidi.gui.serato_check_dialog import SeratoCheckDialog

    serato = tmp_path / "Xml"
    serato.mkdir()
    sent = []
    dialog = SeratoCheckDialog(
        ["Network", "IAC Driver Bus 1"], send=lambda **kw: sent.append(kw), serato_folder=serato,
        results_folder=lambda: tmp_path,
    )
    assert dialog.port_combo.currentText() == "IAC Driver Bus 1"
    assert not sent and not (serato / "djmidi-check.xml").exists()  # nothing before the DJ asks
    dialog.install()
    assert (serato / "djmidi-check.xml").is_file() and "✓" in dialog.install_status.text()
    assert not dialog.yes_button.isEnabled()
    dialog.start_countdown()
    for _ in range(serato_check.COUNTDOWN_S):
        dialog._tick()
    assert sent[0] == {"output_port_name": "IAC Driver Bus 1", "channel_1_based": 16, "event_type": "Note On",
                       "data1": 0, "data2": 127}
    assert dialog.yes_button.isEnabled()
    dialog.answer(serato_check.YES)
    assert dialog.index == 1 and dialog.check_list.item(0).text().startswith("✓")
    saved = json.loads(dialog.results_path.read_text(encoding="utf-8"))
    assert saved["checks"]["hot_cue_1"] == "works" and saved["checks"]["sync"] == "not checked"
    dialog.select(4)  # the FX knob: a sweep of control changes
    sent.clear()
    dialog.send_now()
    while dialog._sweep_timer.isActive():
        dialog._sweep_step()
    assert len(sent) == len(serato_check.sweep_values())
    assert {m["event_type"] for m in sent} == {"Control Change"} and {m["data1"] for m in sent} == {20}
    dialog.answer(serato_check.NO)
    assert "1 of 5 checks work" in dialog.summary.text() and "Last check done" in dialog.status.text()
    dialog.close()


def test_the_tests_menu_opens_it(qapp=None):
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    assert "Serato" in window._serato_check_action.text()
    window.close()
