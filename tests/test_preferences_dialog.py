from PySide6.QtWidgets import QDialog

from djmidi.gui.preferences_dialog import PreferencesDialog
from djmidi.plugins import PluginPreferences


def test_preferences_dialog_saves_policy_and_dynamic_plugins():
    preferences = PluginPreferences()
    dialog = PreferencesDialog(preferences)
    dialog._detection.setCurrentIndex(1)
    dialog._routing.setChecked(True)
    dialog._log_level.setCurrentText("DEBUG")
    dialog._save()
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert preferences.detection_policy == "suggest"
    assert preferences.routing_enabled
    assert preferences.log_level == "DEBUG"
    assert "serato" in preferences.enabled


def test_disable_all_controllers_button_unchecks_only_controllers():
    from djmidi import catalog

    preferences = PluginPreferences()
    dialog = PreferencesDialog(preferences)
    dialog._set_all_controllers(False)
    dialog._save()

    controller_ids = {
        definition.plugin_id or definition.name
        for definition in catalog.all_controller_definitions()
    }
    assert controller_ids, "expected at least one built-in controller"
    assert all(preferences.is_enabled(cid) is False for cid in controller_ids)
    # Software plugins are untouched by the controller-only button.
    assert preferences.is_enabled("serato") is True


def test_enable_all_controllers_button_rechecks_them():
    from djmidi import catalog

    preferences = PluginPreferences()
    dialog = PreferencesDialog(preferences)
    dialog._set_all_controllers(False)
    dialog._set_all_controllers(True)
    dialog._save()

    controller_ids = {
        definition.plugin_id or definition.name
        for definition in catalog.all_controller_definitions()
    }
    assert all(preferences.is_enabled(cid) for cid in controller_ids)


def test_preferences_dialog_saves_theme_choice():
    preferences = PluginPreferences()
    dialog = PreferencesDialog(preferences)
    dialog._theme.setCurrentIndex(dialog._theme.findData("light"))
    dialog._save()
    assert preferences.theme == "light"


def test_preferences_dialog_reflects_and_saves_auto_start_live_monitor():
    preferences = PluginPreferences(auto_start_live_monitor=True)
    dialog = PreferencesDialog(preferences)
    assert dialog._auto_start_live_monitor.isChecked() is True
    dialog._auto_start_live_monitor.setChecked(False)
    dialog._save()
    assert preferences.auto_start_live_monitor is False


def test_controller_sync_tab_edits_port_and_removes_sets(monkeypatch):
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage
    from djmidi.gui import preferences_dialog

    monkeypatch.setattr(preferences_dialog, "list_output_ports", lambda: ["PIONEER DDJ-XP2", "XDJ-XZ"])
    preferences = PluginPreferences()
    preferences.set_sync_set(ControllerSyncSet("DDJ-XP2", "", (SyncMessage("Note On", 1, 11, 127),)))
    preferences.set_sync_set(ControllerSyncSet("XDJ-XZ", "Old port", ()))
    dialog = PreferencesDialog(preferences)

    assert dialog._sync_table.rowCount() == 2
    assert dialog._sync_table.item(0, 3).text() == "1"
    xp2_combo = dialog._sync_table.cellWidget(0, 2)
    assert xp2_combo.currentData() == ""  # auto
    xz_combo = dialog._sync_table.cellWidget(1, 2)
    assert xz_combo.currentText() == "Old port (not connected)"

    xp2_combo.setCurrentIndex(xp2_combo.findData("PIONEER DDJ-XP2"))
    dialog._sync_table.selectRow(1)
    dialog._remove_selected_sync_set()
    dialog._save()

    assert [s.controller for s in preferences.controller_sync_sets] == ["DDJ-XP2"]
    assert preferences.controller_sync_sets[0].output_port == "PIONEER DDJ-XP2"
    assert len(preferences.controller_sync_sets[0].messages) == 1


def test_preferences_dialog_reflects_and_saves_controller_setup_default_file():
    preferences = PluginPreferences(controller_setup_default_file="/a/b.json")
    dialog = PreferencesDialog(preferences)
    assert dialog._setup_file.text() == "/a/b.json"
    dialog._setup_file.setText("  /c/d.xml  ")
    dialog._save()
    assert preferences.controller_setup_default_file == "/c/d.xml"


def test_preferences_dialog_reflects_and_saves_auto_sync_on_startup():
    preferences = PluginPreferences()
    dialog = PreferencesDialog(preferences)
    assert dialog._auto_sync_on_startup.isChecked() is True
    dialog._auto_sync_on_startup.setChecked(False)
    dialog._save()
    assert preferences.auto_sync_on_startup is False


def test_preferences_dialog_reflects_and_saves_auto_sync_on_plug_in():
    preferences = PluginPreferences()
    dialog = PreferencesDialog(preferences)
    assert dialog._auto_sync_on_plug_in.isChecked() is True
    dialog._auto_sync_on_plug_in.setChecked(False)
    dialog._save()
    assert preferences.auto_sync_on_plug_in is False


def test_preferences_dialog_reflects_and_saves_sync_on_scene_switch():
    preferences = PluginPreferences()
    dialog = PreferencesDialog(preferences)
    assert dialog._sync_on_scene_switch.isChecked() is False
    dialog._sync_on_scene_switch.setChecked(True)
    dialog._save()
    assert preferences.sync_on_scene_switch is True


def test_controller_sync_tab_edits_messages_through_the_editor(monkeypatch):
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage
    from djmidi.gui import preferences_dialog, sync_set_editor

    monkeypatch.setattr(preferences_dialog, "list_output_ports", lambda: ["PIONEER DDJ-XP2"])
    preferences = PluginPreferences()
    messages = (SyncMessage("Note On", 1, 11, 127), SyncMessage("Note On", 1, 12, 127))
    preferences.set_sync_set(ControllerSyncSet("DDJ-XP2", "", messages))
    dialog = PreferencesDialog(preferences)
    dialog._sync_table.cellWidget(0, 2).setCurrentIndex(1)  # PIONEER DDJ-XP2

    seen_ports = []

    def fake_exec(editor):
        seen_ports.append(editor._test_port)
        editor.table.selectRow(0)
        editor._delete_selected()
        editor.accept()
        return editor.result()

    monkeypatch.setattr(sync_set_editor.SyncSetEditorDialog, "exec", fake_exec)
    dialog._sync_table.selectRow(0)
    dialog._edit_selected_sync_set()

    assert seen_ports == ["PIONEER DDJ-XP2"]
    assert dialog._sync_table.item(0, 3).text() == "1"
    assert preferences.controller_sync_sets[0].messages == messages  # not saved yet
    dialog._save()
    assert preferences.controller_sync_sets[0].messages == (SyncMessage("Note On", 1, 12, 127),)
    assert preferences.controller_sync_sets[0].output_port == "PIONEER DDJ-XP2"


def test_controller_sync_tab_editor_cancel_keeps_messages(monkeypatch):
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage
    from djmidi.gui import preferences_dialog, sync_set_editor

    monkeypatch.setattr(preferences_dialog, "list_output_ports", list)
    preferences = PluginPreferences()
    messages = (SyncMessage("Note On", 1, 11, 127),)
    preferences.set_sync_set(ControllerSyncSet("DDJ-XP2", "", messages))
    dialog = PreferencesDialog(preferences)
    monkeypatch.setattr(
        sync_set_editor.SyncSetEditorDialog, "exec", lambda editor: QDialog.DialogCode.Rejected
    )
    dialog._edit_sync_set(0)
    dialog._save()
    assert preferences.controller_sync_sets[0].messages == messages


def test_controller_sync_tab_shows_each_set_scene_and_keeps_it_on_save(monkeypatch):
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage
    from djmidi.gui import preferences_dialog

    monkeypatch.setattr(preferences_dialog, "list_output_ports", list)
    preferences = PluginPreferences()
    message = (SyncMessage("Note On", 1, 11, 127),)
    preferences.set_sync_set(ControllerSyncSet("DDJ-XP2", "", message))
    preferences.set_sync_set(ControllerSyncSet("DDJ-XP2", "", message, scene="Tek"))
    dialog = PreferencesDialog(preferences)

    header = dialog._sync_table.horizontalHeaderItem(1).text()
    assert header == "Scene"
    assert [dialog._sync_table.item(row, 1).text() for row in range(2)] == ["Default", "Tek"]
    dialog._save()
    assert [s.key for s in preferences.controller_sync_sets] == [("DDJ-XP2", "Default"), ("DDJ-XP2", "Tek")]


def test_preferences_dialog_reflects_and_saves_check_for_updates():
    preferences = PluginPreferences()
    dialog = PreferencesDialog(preferences)
    assert dialog._check_for_updates.isChecked() is True
    dialog._check_for_updates.setChecked(False)
    dialog._save()
    assert preferences.check_for_updates is False


def test_ticking_the_deck_follow_asks_first_and_says_what_is_lost(monkeypatch):
    """2026-12-29: with the XP2 and the follow port both enabled in Serato, stems FX pads toggled back off."""
    from PySide6.QtWidgets import QMessageBox

    from djmidi.plugins import PluginPreferences

    dialog = PreferencesDialog(PluginPreferences())
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: asked.append(args[2]) or QMessageBox.StandardButton.No)
    dialog._xp2_follows_xz.click()
    assert not dialog._xp2_follows_xz.isChecked()  # No keeps it off
    assert "untick the DDJ-XP2" in asked[0] and "twice" in asked[0]
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    dialog._xp2_follows_xz.click()
    assert dialog._xp2_follows_xz.isChecked()
    dialog._xp2_follows_xz.click()  # unticking asks nothing
    assert not dialog._xp2_follows_xz.isChecked()


def test_the_expert_tab_changes_an_inner_setting_and_resets_it():
    from djmidi import power_on

    preferences = PluginPreferences(expert_mode=True, tunables={"power_on.QUIET_S": 5.0})
    dialog = PreferencesDialog(preferences)
    assert "Expert" in [dialog.tabs.tabBar().tabData(i) for i in range(dialog.tabs.count())]
    assert dialog._tunable_spins["power_on.QUIET_S"].value() == 5.0
    dialog._tunable_spins["set_insights.GAP_MIN_S"].setValue(60)
    dialog._tunable_spins["power_on.QUIET_S"].setValue(3.0)  # the default: not kept
    dialog._save()
    assert preferences.tunables == {"set_insights.GAP_MIN_S": 60.0}
    assert power_on.QUIET_S == 3.0
    assert "Expert" not in [
        PreferencesDialog(PluginPreferences()).tabs.tabBar().tabData(i) for i in range(4)
    ]


def test_inputs_said_to_play_on_purpose_can_be_taken_back():
    preferences = PluginPreferences(instrument_ports=["MIDI4x4 Midi In 1", "MIDI4x4 Midi In 2"])
    dialog = PreferencesDialog(preferences)
    dialog._instrument_list.item(0).setSelected(True)
    dialog._instrument_remove.click()
    dialog._save()
    assert preferences.instrument_ports == ["MIDI4x4 Midi In 2"]


def test_a_small_preferences_window_scrolls_its_tabs_rather_than_squeezing_their_rows():
    from PySide6.QtWidgets import QApplication, QCheckBox

    dialog = PreferencesDialog(PluginPreferences())
    dialog.show()
    dialog.resize(640, 420)
    for index in range(dialog.tabs.count()):
        dialog.tabs.setCurrentIndex(index)
        QApplication.processEvents()
        for check in dialog.tabs.widget(index).findChildren(QCheckBox):
            if check.isVisibleTo(dialog.tabs.widget(index)):
                assert check.height() >= check.minimumSizeHint().height(), check.text()
