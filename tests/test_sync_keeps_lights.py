"""⟳ Sync leaves recorded presses lit, and says when Serato drives those lights (2026-12-18)."""

from contextlib import contextmanager
from functools import partial

from djmidi.atelier.actions import lights_left_on
from djmidi.atelier.scene import Scene
from djmidi.controller_sync import ControllerSyncSet, SyncMessage
from djmidi.dj_software import FoundSoftware
from djmidi.gui import main_window as main_window_module
from djmidi.gui.main_window import MainWindow
from djmidi.plugins import PluginPreferences


def _tap(channel, note):
    return [SyncMessage("Note On", channel, note, 127), SyncMessage("Note On", channel, note, 0)]


# The DDJ-XP2 part of the maintainer's "Setup 1.0" scene, recorded with ● Rec:
# LOAD DECK 1 (no LED), PAD MODE 1 then PAD MODE 5 on deck 1, QUANTIZE.
RECORDED = [*_tap(7, 70), *_tap(1, 27), *_tap(1, 28), *_tap(1, 53)]


def test_a_recorded_press_leaves_its_light_on_and_one_pad_mode_per_deck():
    sent = lights_left_on("DDJ-XP2", RECORDED)
    assert [(m.channel, m.data1, m.data2) for m in sent if m.channel == 1] == [
        (1, 27, 127),  # PAD MODE 1 lit…
        (1, 27, 0), (1, 28, 127),  # …then out when PAD MODE 5 lights
        (1, 53, 127),  # QUANTIZE stays lit
    ]
    lit = Scene.from_messages("DDJ-XP2", RECORDED).lit  # the Studio shows what Sync leaves
    assert lit["pad-mode.pad-mode-5@1"] == 127 and lit["pad-mode.pad-mode-1@1"] == 0
    assert lit["deck.quantize@1"] == 127


def test_a_second_port_uses_its_controller_and_an_unknown_one_is_left_alone():
    assert lights_left_on("XDJ-XZ (2)", [SyncMessage("Control Change", 5, 87, 0)]) == (
        SyncMessage("Control Change", 5, 87, 0),
    )
    assert lights_left_on("Mystery box", RECORDED) == tuple(RECORDED)
    designed = [SyncMessage("Note On", 1, 53, 0)]  # a light the Studio turned off stays off
    assert lights_left_on("DDJ-XP2", designed) == tuple(designed)


def _window(tmp_path, monkeypatch, running):
    window = MainWindow()
    window.preferences = PluginPreferences()
    window.preferences_path = tmp_path / "preferences.json"
    window.preferences.set_sync_set(ControllerSyncSet("DDJ-XP2", "DDJ-XP2", tuple(RECORDED)))
    sent = []

    @contextmanager
    def fake_open(port):
        yield partial(lambda **kwargs: sent.append(kwargs), output_port_name=port)

    monkeypatch.setattr("djmidi.midi_io.open_midi_output", fake_open)
    monkeypatch.setattr(main_window_module, "list_output_ports", lambda: ["DDJ-XP2"])
    monkeypatch.setattr(window, "_find_dj_software", lambda: [FoundSoftware("serato", "Serato DJ", running)])
    return window, sent


def test_sync_sends_the_lights_on_and_says_serato_drives_them(tmp_path, monkeypatch):
    window, sent = _window(tmp_path, monkeypatch, running=True)
    window._on_sync_controllers()
    assert (sent[-1]["data1"], sent[-1]["data2"]) == (53, 127)  # QUANTIZE left lit
    assert not any(m["data1"] == 53 and m["data2"] == 0 for m in sent)
    message = window.statusBar().currentMessage()
    assert "Serato DJ is running: it lights DDJ-XP2 from its own state" in message


def test_no_warning_when_serato_is_not_running(tmp_path, monkeypatch):
    window, _sent = _window(tmp_path, monkeypatch, running=False)
    window._on_sync_controllers()
    assert "is running" not in window.statusBar().currentMessage()
