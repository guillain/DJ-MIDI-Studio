"""The startup check: connected devices vs what the app knows, each gap
with the action that closes it (golden rule: features become obvious)."""

from types import SimpleNamespace

from djmidi import startup_check as sc
from djmidi.gui.startup_check_dialog import StartupCheckDialog


def _macro(name, port):
    return SimpleNamespace(name=name, output_port=port)


def test_a_known_controller_lists_each_missing_step():
    report = sc.check_startup(["DDJ-XP2"], ["DDJ-XP2"])
    assert report.devices == ["DDJ-XP2"]
    assert [(i.action, i.status) for i in report.items] == [
        (sc.CHECK, sc.TODO),
        (sc.LEDS, sc.TODO),
        (sc.SCENE, sc.TODO),
    ]


def test_a_finished_controller_is_ready_and_needs_nothing():
    report = sc.check_startup(
        ["DDJ-XP2"],
        [],
        sync_controllers={"DDJ-XP2"},
        has_captures=lambda c: True,
        has_leds=lambda c: True,
    )
    assert [i.status for i in report.items] == [
        sc.OK
    ] and not report.needing_attention()


def test_two_ports_of_one_controller_make_one_card_and_own_ports_are_skipped():
    report = sc.check_startup(
        ["XDJ-XZ (1)", "XDJ-XZ (2)", "IAC Driver Bus 1", "DJMidiStudio Monitor"], []
    )
    assert report.devices == ["XDJ-XZ"]


def test_an_unknown_device_is_offered_learning():
    item = sc.check_startup(["MIDI4x4 Midi In 1"], []).items[0]
    assert (item.device, item.action, item.id) == (
        "MIDI4x4 Midi In 1",
        sc.LEARN,
        "unknown:MIDI4x4 Midi In 1",
    )


def test_an_offline_iac_bus_blocks_the_macros_that_use_it_first():
    macros = [
        _macro("CUE → PLAY deck 1", "IAC Driver Bus 1"),
        _macro("Pad", "IAC Driver Bus 1"),
    ]
    report = sc.check_startup(["DDJ-XP2"], ["DDJ-XP2"], macros)
    first = report.items[0]
    assert (first.status, first.action) == (sc.BLOCKING, sc.IAC)
    assert "2 macro(s)" in first.text() and "CUE → PLAY deck 1" in first.text()


def test_a_macro_on_an_unplugged_controller_only_asks_to_plug_it_in():
    report = sc.check_startup([], [], [_macro("Deck 3", "DDJ-XP2")])
    statuses = {(i.id, i.status, i.action) for i in report.items}
    assert ("unplugged:DDJ-XP2", sc.TODO, None) in statuses
    assert ("nothing-plugged", sc.TODO, None) in statuses


def test_a_macro_on_a_missing_unknown_port_blocks():
    item = sc.check_startup([], [], [_macro("X", "Some Synth")]).items[0]
    assert (item.status, item.action) == (sc.BLOCKING, sc.MACROS)


def test_dismissed_items_need_no_attention():
    report = sc.check_startup(["DDJ-XP2"], [])
    assert report.needing_attention({i.id for i in report.items}) == []


def test_the_window_groups_by_device_and_emits_actions_and_dismissals():
    report = sc.check_startup(
        ["DDJ-XP2", "MIDI4x4 Midi In 1"], [], [_macro("M", "IAC Driver Bus 1")]
    )
    dialog = StartupCheckDialog(report)
    assert dialog.card_titles() == ["IAC Driver Bus 1", "DDJ-XP2", "MIDI4x4 Midi In 1"]
    assert "won't work" in dialog.headline.text()
    actions, hidden = [], []
    dialog.actionRequested.connect(actions.append)
    dialog.dismissed.connect(hidden.append)
    buttons = [
        b
        for b in dialog.findChildren(type(dialog.recheck_button))
        if b.text() == "Teach it"
    ]
    buttons[0].click()
    assert actions[0].action == sc.LEARN
    dialog.dismiss("iac:IAC Driver Bus 1")
    assert (
        hidden == ["iac:IAC Driver Bus 1"]
        and "IAC Driver Bus 1" not in dialog.card_titles()
    )
    assert "Almost ready" in dialog.headline.text()


def test_everything_ready_says_so():
    report = sc.check_startup(
        ["DDJ-XP2"], [], sync_controllers={"DDJ-XP2"}, has_captures=bool, has_leds=bool
    )
    assert "All set" in StartupCheckDialog(report).headline.text()


def test_main_window_routes_actions_to_the_tools(monkeypatch):
    from djmidi.gui import main_window as mw

    monkeypatch.setattr(mw, "list_input_ports", lambda: ["DDJ-XP2"])
    monkeypatch.setattr(mw, "list_output_ports", list)
    window = mw.MainWindow()
    dialog = window.open_startup_check()
    assert dialog.card_titles() == ["DDJ-XP2"]
    scene = next(i for i in dialog.report.items if i.action == sc.SCENE)
    dialog.actionRequested.emit(scene)
    # The check steps aside: left above the main window, it hid the tool its
    # button had just opened (the DJ saw "nothing happens").
    assert not dialog.isVisible()
    assert "See what's missing" in window.statusBar().currentMessage()
    assert window.left_tabs.currentIndex() == window._tab_indexes["atelier"]
    assert window.atelier_view.controller_combo.currentText() == "DDJ-XP2"
    learn = sc.StartupItem("unknown:X", "X", sc.TODO, "unknown", sc.LEARN)
    dialog.actionRequested.emit(learn)
    assert window.left_tabs.currentIndex() == window._tab_indexes["setup"]
    dialog.dismiss(scene.id)
    assert scene.id in window._startup_check_dismissed()
    assert window.open_startup_check() is dialog



def test_check_it_brings_the_check_window_in_front(monkeypatch):
    from djmidi.gui import main_window as mw

    monkeypatch.setattr(mw, "list_input_ports", lambda: ["DDJ-XP2"])
    monkeypatch.setattr(mw, "list_output_ports", list)
    window = mw.MainWindow()
    raised = []
    monkeypatch.setattr(window, "raise_", lambda: raised.append("main"))
    opened = window.open_profile_check("DDJ-XP2")
    monkeypatch.setattr(opened, "raise_", lambda: raised.append("check"))
    check = sc.StartupItem("check:DDJ-XP2", "DDJ-XP2", sc.TODO, "never_checked", sc.CHECK, "DDJ-XP2")
    window._on_startup_action(check)
    # Raised last: the main window raised after it hid it ("nothing happens").
    assert raised[-1] == "check" and opened.isVisible()


# -- step 2: macro triggers that the DJ's Serato mapping uses too ---------------

_SERATO = """<midi app=" 4.0.9.3040">
    <control channel="8" event_type="Note On" control="{note}">
        <userio event="click">
            <codfather_st deck_set="Default" deck_id="0" slot_id="0">
                <translation action_on="press" behaviour="toggle"/>
            </codfather_st>
        </userio>
    </control>
</midi>
"""


def _serato(tmp_path, name, note):
    path = tmp_path / name
    path.write_text(_SERATO.format(note=note))
    return path


def _trigger_macro(name, channel, note, port="DDJ-XP2"):
    from djmidi.midi_macros import MacroTrigger

    return SimpleNamespace(
        name=name,
        output_port="",
        triggers=(MacroTrigger.create("Note On", channel, note, port),),
    )


def test_a_trigger_serato_uses_is_offered_the_first_free_pad_of_its_mode(tmp_path):
    files = [_serato(tmp_path, "ddj-xp2-custom.xml", 80)]
    macros = [
        _trigger_macro("CUE → PLAY deck 1", 8, 80),
        _trigger_macro("Other", 8, 81),
    ]
    item = next(
        i
        for i in sc.check_startup(["DDJ-XP2"], [], macros, serato_files=files).items
        if i.id.startswith("serato")
    )
    params = dict(item.params)
    assert (item.status, item.action, item.device) == (
        sc.BLOCKING,
        sc.MOVE_TRIGGER,
        "DDJ-XP2",
    )
    assert (
        params["trigger"] == "Deck 1 Pad 1 (PAD MODE 6)"
        and params["file"] == "ddj-xp2-custom.xml"
    )
    # pad 2 (note 81) is another macro's trigger: the next free pad is pad 3
    assert (params["pad"], params["note"]) == ("Deck 1 Pad 3 (PAD MODE 6)", "82")


def test_another_devices_serato_file_is_ignored(tmp_path):
    files = [_serato(tmp_path, "CMD-LC1.xml", 80)]
    report = sc.check_startup(
        ["DDJ-XP2"], [], [_trigger_macro("M", 8, 80)], serato_files=files
    )
    assert not [i for i in report.items if i.id.startswith("serato")]


def test_no_free_pad_points_to_the_macros(tmp_path):
    from pathlib import Path

    fixture = Path(__file__).resolve().parents[1] / "data" / "xdj_xz-ddj_xp2-4decks.xml"
    copy = tmp_path / "xdj-xz ddj-xp2.xml"
    copy.write_bytes(fixture.read_bytes())  # binds every PAD MODE 5 pad of deck 1
    report = sc.check_startup(
        ["DDJ-XP2"], [], [_trigger_macro("M", 8, 64)], serato_files=[copy]
    )
    item = next(i for i in report.items if i.id.startswith("serato"))
    assert (item.text_key, item.action) == ("trigger_in_serato_no_free", sc.MACROS)


def test_the_window_offers_the_move_and_main_window_applies_it(monkeypatch, tmp_path):
    from djmidi import midi_macros
    from djmidi.gui import main_window as mw

    monkeypatch.setattr(mw, "list_input_ports", lambda: ["DDJ-XP2"])
    monkeypatch.setattr(mw, "list_output_ports", list)
    files = [_serato(tmp_path, "ddj-xp2-custom.xml", 80)]
    window = mw.MainWindow()
    monkeypatch.setattr(window, "_serato_mapping_files", lambda: files)
    window.macros = [
        midi_macros.MidiMacro(
            "CUE", "", (), triggers=_trigger_macro("CUE", 8, 80).triggers
        )
    ]
    dialog = window.open_startup_check()
    move = [
        b
        for b in dialog.findChildren(type(dialog.recheck_button))
        if b.text().startswith("Move to")
    ]
    assert [b.text() for b in move] == ["Move to Deck 1 Pad 2 (PAD MODE 6)"]
    move[0].click()
    assert [(t.channel, t.data1, t.port) for t in window.macros[0].triggers] == [
        (8, 81, "DDJ-XP2")
    ]
    assert [m.name for m in midi_macros.load_macros(mw.user_paths.macros_dir())] == [
        "CUE"
    ]
    assert not [i for i in dialog.report.items if i.id.startswith("serato")]


# -- step 3: a device plugged in later -----------------------------------------


def test_a_device_plugged_in_later_opens_the_check_once(monkeypatch):
    from djmidi.gui import main_window as mw

    ports = []
    monkeypatch.setattr(mw, "list_input_ports", lambda: list(ports))
    monkeypatch.setattr(mw, "list_output_ports", list)
    window = mw.MainWindow()
    window.preferences.expert_mode = True  # simple mode lists it on the Dashboard instead
    assert window.watch_plugged_devices() is None  # learns the current ports
    ports.append("DDJ-XP2")
    dialog = window.watch_plugged_devices()
    assert dialog is not None and dialog.card_titles() == ["DDJ-XP2"]
    dialog.close()
    _process_events()
    ports.remove("DDJ-XP2")
    assert window.watch_plugged_devices() is None  # unplugged: nothing
    ports.append("DDJ-XP2")
    assert window.watch_plugged_devices() is None  # same items, already shown


def _process_events():
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()


def test_simple_mode_never_pops_the_check_up_on_plug_in(monkeypatch):
    from djmidi.gui import main_window as mw

    ports = []
    monkeypatch.setattr(mw, "list_input_ports", lambda: list(ports))
    monkeypatch.setattr(mw, "list_output_ports", list)
    window = mw.MainWindow()
    window.watch_plugged_devices()
    ports.append("DDJ-XP2")
    assert window.watch_plugged_devices() is None
    assert "DDJ-XP2" in window.introduction_view.setup_devices.text()


def test_probe_its_lights_opens_the_light_check_of_that_controller(monkeypatch):
    from djmidi.gui import main_window as mw

    monkeypatch.setattr(mw, "list_input_ports", lambda: ["DDJ-XP2"])
    monkeypatch.setattr(mw, "list_output_ports", lambda: ["DDJ-XP2"])
    window = mw.MainWindow()
    leds = sc.StartupItem("leds:DDJ-XP2", "DDJ-XP2", sc.TODO, "leds", sc.LEDS, "DDJ-XP2")
    window._on_startup_action(leds)
    dialog = window._profile_check_dialog
    assert dialog is not None and dialog.controller == "DDJ-XP2" and dialog.tabs.currentIndex() == 1
    dialog.close()


def test_each_plugged_controller_has_a_journey_with_its_next_step():
    from djmidi.startup_check import OK, TODO, StartupItem, StartupReport, journeys

    report = StartupReport(
        [
            StartupItem("leds:DDJ-XP2", "DDJ-XP2", TODO, "leds", "leds", "DDJ-XP2"),
            StartupItem("scene:DDJ-XP2", "DDJ-XP2", TODO, "no_scene", "scene", "DDJ-XP2"),
            StartupItem("ready:CMD LC-1", "CMD LC-1", OK, "ready", None, "CMD LC-1"),
            StartupItem("unknown:Mystery", "Mystery", TODO, "unknown", "learn"),
        ],
        ["DDJ-XP2", "CMD LC-1", "Mystery"],
    )
    xp2, lc1, mystery = journeys(report)
    assert (xp2.done, xp2.total, xp2.next_item.text_key) == (2, 4, "leds")  # known + checked: lights next
    assert lc1.ready and lc1.next_item is None
    assert mystery.done == 0 and mystery.next_item.text_key == "unknown"


def test_the_home_page_shows_each_journey():
    from PySide6.QtWidgets import QPushButton

    from djmidi.gui.introduction_view import IntroductionView
    from djmidi.startup_check import TODO, Journey, StartupItem

    view = IntroductionView()
    item = StartupItem("leds:DDJ-XP2", "DDJ-XP2", TODO, "leds", "leds", "DDJ-XP2")
    asked = []
    view.setupActionRequested.connect(asked.append)
    view.set_journeys([Journey("DDJ-XP2", 2, item), Journey("CMD LC-1", 4, None)])
    assert "●●○○ 2/4 · next: find its lights" in view.journey_rows["DDJ-XP2"].text()
    assert "ready for the live" in view.journey_rows["CMD LC-1"].text()
    buttons = [view.setup_journeys.itemAt(i).widget().findChildren(QPushButton) for i in range(view.setup_journeys.count())]
    buttons[0][0].click()
    assert asked == [item]


# --- pads that can play the DJ's own sounds when no DJ software runs ------------------------------


def test_a_controller_without_dj_software_is_offered_its_own_sounds():
    from djmidi import startup_check

    report = startup_check.check_startup(
        ["DDJ-XP2"], ["DDJ-XP2"], has_captures=lambda _c: True, has_leds=lambda _c: True,
        sync_controllers=["DDJ-XP2"], without_software=True,
    )
    [item] = [i for i in report.items if i.text_key == "sounds"]
    assert (item.id, item.status, item.action, item.controller) == (
        "sounds:DDJ-XP2", startup_check.TODO, startup_check.SOUNDS, "DDJ-XP2")
    assert "No DJ software is running" in item.text()


def test_the_sounds_offer_stays_quiet_when_software_runs_or_sounds_exist_or_there_are_no_pads():
    from djmidi import startup_check

    common = {"has_captures": lambda _c: True, "has_leds": lambda _c: True, "sync_controllers": ["DDJ-XP2"]}

    def texts(**extra):
        return [i.text_key for i in startup_check.check_startup(["DDJ-XP2"], ["DDJ-XP2"], **common, **extra).items]

    assert "sounds" not in texts()  # software assumed running: nothing offered
    assert "sounds" not in texts(without_software=True, has_sounds=lambda _c: True)
    assert "sounds" not in texts(without_software=True, has_pads=lambda _c: False)


def test_a_controller_nobody_on_the_project_has_asks_its_dj_to_send_the_check():
    ours = sc.check_startup(["DDJ-XP2"], []).items[0]
    theirs = sc.check_startup(["DDJ-FLX4"], []).items[0]
    assert ours.text_key == theirs.text_key == "never_checked"  # the same journey step
    assert "send the report" not in ours.text()
    assert "send the report to the project" in theirs.text()


def test_a_midi_interface_is_one_line_left_aside_not_four_unknown_controllers():
    ports = [f"MIDI4x4 Midi In {n}" for n in range(1, 5)] + ["DDJ-XP2", "Port 1"]
    report = sc.check_startup(ports, [])
    box = [item for item in report.items if item.device == "MIDI4x4"]
    assert [(item.id, item.status, item.text_key) for item in box] == [
        ("interface:MIDI4x4", sc.OK, "midi_interface")
    ]
    assert "MIDI4x4 Midi In 4" in box[0].text()  # said, not hidden
    assert not any(item.id.startswith("unknown:MIDI4x4") for item in report.items)
    assert "unknown:Port 1" in {item.id for item in report.items}  # one numbered port alone stays unknown
    assert box[0] not in report.needing_attention()  # the window doesn't open for it
    assert "MIDI4x4" not in [journey.device for journey in sc.journeys(report)]
    assert sc.midi_interfaces(["DJControl Inpulse 200 MK2", "loopMIDI Port 1", "loopMIDI Port 2"]) == {
        "loopMIDI": ["loopMIDI Port 1", "loopMIDI Port 2"]
    }


def test_serato_lighting_on_is_blocking_and_says_where_to_untick(tmp_path):
    """The maintainer's rule (2026-12-27): with Enable Output Lighting on, nothing works right."""
    import plistlib

    preferences = tmp_path / "com.serato.seratodj.plist"
    preferences.write_bytes(
        plistlib.dumps({"midi_output_lighting_enabled": 1, "midi_preset_loaded_id": "xdj-xz ddj-xp2 - 4 decks"})
    )
    on = sc.serato_output_lighting(preferences)
    assert on == (True, "xdj-xz ddj-xp2 - 4 decks")
    report = sc.check_startup([], [], serato_lighting=on, serato_iac_loop=True)
    item = next(item for item in report.items if item.id == "serato-lighting")
    assert item.status == sc.BLOCKING
    assert "untick Enable Output Lighting" in item.text() and "xdj-xz ddj-xp2 - 4 decks" in item.text()
    assert "serato-iac-loop" not in {item.id for item in report.items}  # the same fix ends the loop

    preferences.write_bytes(plistlib.dumps({"midi_output_lighting_enabled": 0, "midi_preset_loaded_id": "mine"}))
    off = sc.serato_output_lighting(preferences)
    assert off == (False, "mine")
    assert "serato-lighting" not in {item.id for item in sc.check_startup([], [], serato_lighting=off).items}
    preferences.write_bytes(plistlib.dumps({"midi_output_lighting_enabled": 0}))  # no mapping loaded
    assert sc.serato_output_lighting(preferences) is None
    assert sc.serato_output_lighting(tmp_path / "missing.plist") is None


def test_a_sync_set_serato_cannot_hear_offers_to_let_the_app_press_sync():
    item = next(
        item
        for item in sc.check_startup([], [], serato_presses_missing="mine").items
        if item.id == "serato-presses"
    )
    assert (item.status, item.action) == (sc.TODO, sc.SERATO_PRESSES)
    assert "mine" in item.text()
    assert "serato-presses" not in {item.id for item in sc.check_startup([], []).items}


def test_serato_lighting_the_iac_bus_it_listens_to_is_a_loop(tmp_path):
    import plistlib

    from djmidi.startup_check import (
        BLOCKING,
        check_startup,
        serato_iac_loop,
        serato_virtual_ports_on,
    )

    path = tmp_path / "com.serato.seratodj.plist"
    path.write_bytes(plistlib.dumps({"midi_device_disabled": "v1accp1a0b", "midi_output_lighting_enabled": 1}))
    assert serato_virtual_ports_on(path) is True
    path.write_bytes(plistlib.dumps({"midi_device_disabled": "v1accp1a0bv0000p0000"}))  # 2026-12-27, IAC unticked
    assert serato_virtual_ports_on(path) is False
    assert serato_virtual_ports_on(tmp_path / "missing.plist") is None

    ports = ["IAC Driver Bus 1", "DDJ-XP2"]
    assert serato_iac_loop((True, "xdj-xz ddj-xp2 - 4 decks"), ports, True)
    assert not serato_iac_loop((False, "x"), ports, True)  # no lights sent
    assert not serato_iac_loop((True, "x"), ports, False)  # Serato doesn't listen to it
    assert not serato_iac_loop((True, "x"), ["DDJ-XP2"], True)  # no IAC bus
    report = check_startup([], [], [], set(), serato_iac_loop=True)
    [item] = [item for item in report.items if item.id == "serato-iac-loop"]
    assert item.status == BLOCKING and "untick Device is online" in item.text()


def test_macros_on_an_iac_bus_are_offered_the_apps_own_port():
    """#802: an IAC bus echoes Serato's lights back as presses; the app's own port echoes nothing."""
    from types import SimpleNamespace

    from djmidi.startup_check import BLOCKING, TO_APP_PORT, TODO, check_startup

    macros = [SimpleNamespace(name=name, output_port="IAC Driver Bus 1", triggers=()) for name in ("Drop", "Siren")]
    online = check_startup([], ["IAC Driver Bus 1"], macros, set(), app_port=True)
    [item] = [item for item in online.items if item.action == TO_APP_PORT]
    assert item.status == TODO and dict(item.params)["macros"] == "Drop, Siren"
    offline = check_startup([], [], macros, set(), app_port=True)
    [item] = [item for item in offline.items if item.id.startswith("iac")]
    assert item.status == BLOCKING and item.action == TO_APP_PORT  # not also "offline"
    without = check_startup([], ["IAC Driver Bus 1"], macros, set(), app_port=False)  # Windows: the bus stays
    assert not [item for item in without.items if item.action == TO_APP_PORT]


def test_moving_iac_macros_to_the_apps_port_saves_them(monkeypatch):
    from djmidi import midi_io, midi_macros
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window.macros = [
        midi_macros.MidiMacro(name="Drop", output_port="IAC Driver Bus 1"),
        midi_macros.MidiMacro(name="Pad", output_port="DDJ-XP2"),
    ]
    saved = []
    monkeypatch.setattr(midi_macros, "save_macros", lambda _folder, macros: saved.append(list(macros)))
    assert window.move_macros_to_app_port("IAC Driver Bus 1") == 1
    assert [macro.output_port for macro in window.macros] == [midi_io.SOFTWARE_PORT, "DDJ-XP2"]
    assert saved and saved[-1][0].output_port == midi_io.SOFTWARE_PORT
