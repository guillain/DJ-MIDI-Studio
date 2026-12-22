"""My sets: the catalogue window over Logs/ and the DJ's notes in Datasets/."""

import json

from djmidi import set_catalogue, user_paths
from djmidi.gui.set_catalogue_dialog import SetCatalogueDialog


def _logs(*items):
    logs = user_paths.subfolder(user_paths.LOGS)
    logs.mkdir(parents=True, exist_ok=True)
    for name, seconds in items:
        (logs / f"{name}.jsonl").write_text("{}", encoding="utf-8")
        manifest = {"started": 0.0, "stopped": seconds, "tracks": 12, "inputs": ["XDJ-XZ"]}
        (logs / f"{name}.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return logs


def _dialog(analyse=None):
    return SetCatalogueDialog(
        user_paths.subfolder(user_paths.LOGS), user_paths.subfolder(user_paths.DATASETS), analyse=analyse
    )


def test_short_recordings_are_hidden_until_asked():
    _logs(("live-20261220-140637", 7200.0), ("live-20261207-193322", 90.0))
    dialog = _dialog()
    assert dialog.table.rowCount() == 1 and "1 set(s)" in dialog.summary_label.text()
    assert "1 short recording(s) hidden" in dialog.summary_label.text()
    dialog.show_tests.setChecked(True)
    assert dialog.table.rowCount() == 2


def test_search_narrows_the_list_and_an_empty_list_says_so():
    _logs(("live-20261220-140637", 7200.0), ("live-20261216-130931", 7200.0))
    dialog = _dialog()
    assert dialog.table.rowCount() == 2
    dialog.search.setText("20261216")
    assert dialog.table.rowCount() == 1 and dialog.selected_entry().name == "live-20261216-130931"
    dialog.search.setText("nothing like it")
    assert dialog.table.rowCount() == 0 and dialog.selected_entry() is None
    assert not dialog.save_button.isEnabled() and not dialog.analyse_button.isEnabled()


def test_notes_are_saved_for_the_selected_set_and_found_again(tmp_path):
    _logs(("live-20261220-140637", 7200.0))
    dialog = _dialog()
    dialog.title_edit.setText("Dub night")
    dialog.tags_edit.setText("dub, home")
    dialog.note_edit.setPlainText("long")
    dialog.save_notes()
    note = set_catalogue.load_notes(user_paths.subfolder(user_paths.DATASETS))["live-20261220-140637"]
    assert (note.title, note.tags, note.note, note.is_set) == ("Dub night", ("dub", "home"), "long", None)
    assert dialog.table.item(0, 1).text() == "Dub night" and dialog.table.item(0, 5).text() == "dub, home"
    assert dialog.tag_filter.findData("home") >= 0
    dialog.tag_filter.setCurrentIndex(dialog.tag_filter.findData("home"))
    assert dialog.table.rowCount() == 1


def test_calling_a_short_recording_a_set_keeps_it_in_the_list():
    _logs(("live-20261207-193322", 90.0))
    dialog = _dialog()
    dialog.show_tests.setChecked(True)
    assert not dialog.is_set_box.isChecked()
    dialog.is_set_box.setChecked(True)
    dialog.save_notes()
    dialog.show_tests.setChecked(False)
    assert dialog.table.rowCount() == 1
    # Ticking what the length already says is no decision: nothing is stored for it.
    _logs(("live-20261220-140637", 7200.0))
    dialog.reload()
    dialog.is_set_box.setChecked(True)
    dialog.save_notes()
    assert "live-20261220-140637" not in set_catalogue.load_notes(user_paths.subfolder(user_paths.DATASETS))


def test_analyse_hands_the_recording_over():
    _logs(("live-20261220-140637", 7200.0))
    opened = []
    dialog = _dialog(analyse=opened.append)
    dialog.analyse_selected()
    assert [path.name for path in opened] == ["live-20261220-140637.jsonl"]
