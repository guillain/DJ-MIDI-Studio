"""A controller used without DJ software: the pads that carry a sound light up by themselves."""

from __future__ import annotations

import pytest

from djmidi import catalog
from djmidi.atelier import surface as model
from djmidi.atelier.features import features_for
from djmidi.gui import main_window as main_window_module
from djmidi.gui.main_window import MainWindow
from djmidi.plugins import PluginPreferences
from djmidi.sampler import PadSound


@pytest.fixture(autouse=True)
def _every_controller_enabled():
    catalog.set_enabled_plugin_ids(None)


def _window(tmp_path, monkeypatch, ports):
    window = MainWindow()
    window.preferences = PluginPreferences()
    window.preferences_path = tmp_path / "preferences.json"
    sent: list[dict] = []
    monkeypatch.setattr(main_window_module, "list_output_ports", lambda: list(ports))
    window.pad_lighter._ports = lambda: list(ports)
    window.pad_lighter._sender = lambda **message: sent.append(message)
    return window, sent


def _save_sound_pad(window, name="Pad 3", sound=True):
    feature = next(
        f for f in features_for("DDJ-XP2") if f.kind == "pad" and f.name.startswith(f"Deck 1 {name} (PAD MODE 1)") and f.led
    )
    surface = model.Surface("Xp2")
    surface.controller = "DDJ-XP2"
    pad = surface.add("pad", 0, 0)
    pad.channel, pad.number = feature.input.channel, feature.input.number
    pad.sound = PadSound("kick.wav") if sound else None
    model.save(surface, window.surface_designer.directory())
    window._pad_sound_map = None
    return feature


def test_the_pad_with_a_sound_is_lit_on_the_real_controller(tmp_path, monkeypatch):
    window, sent = _window(tmp_path, monkeypatch, ["PIONEER DDJ-XP2"])
    feature = _save_sound_pad(window)
    assert window.light_sound_pads() == 1
    assert sent == [
        {"output_port_name": "PIONEER DDJ-XP2", "event_type": "Note On", "channel_1_based": feature.led.channel,
         "data1": feature.led.note, "data2": feature.led.on_value}
    ]
    window.close()


def test_a_removed_sound_puts_its_pad_out(tmp_path, monkeypatch):
    window, sent = _window(tmp_path, monkeypatch, ["PIONEER DDJ-XP2"])
    feature = _save_sound_pad(window)
    window.light_sound_pads()
    _save_sound_pad(window, sound=False)
    sent.clear()
    assert window.light_sound_pads() == 0
    assert [(m["data1"], m["data2"]) for m in sent] == [(feature.led.note, feature.led.off_value)]
    window.close()


def test_nothing_is_sent_when_the_controller_is_not_plugged_in(tmp_path, monkeypatch):
    window, sent = _window(tmp_path, monkeypatch, ["IAC Driver Bus 1"])
    _save_sound_pad(window)
    window.light_sound_pads()
    assert sent == []
    window.close()


def test_plugging_the_controller_in_lights_its_pads_again(tmp_path, monkeypatch):
    ports: list[str] = []
    window, sent = _window(tmp_path, monkeypatch, ports)
    window.preferences.auto_sync_on_plug_in = False  # no sync wanted, the lights still follow the plug-in
    _save_sound_pad(window)
    window._update_plug_in_watch()
    assert window._plug_in_timer.isActive()
    window._poll_plugged_controllers()
    assert sent == []
    ports.append("PIONEER DDJ-XP2")
    window._poll_plugged_controllers()
    assert len(sent) == 1
    window._poll_plugged_controllers()
    assert len(sent) == 1  # once per plug-in
    window.close()


def test_the_sounds_offer_opens_the_designer_on_the_controllers_surface(tmp_path, monkeypatch):
    from djmidi import startup_check

    window, _sent = _window(tmp_path, monkeypatch, ["PIONEER DDJ-XP2"])
    item = startup_check.StartupItem("sounds:DDJ-XP2", "DDJ-XP2", startup_check.TODO, "sounds", startup_check.SOUNDS, "DDJ-XP2")
    window._on_startup_action(item)
    assert window.left_tabs.currentIndex() == window._tab_indexes["designer"]
    assert window.surface_designer.surface.controller == "DDJ-XP2"
    name = window.surface_designer.surface.name
    window._on_startup_action(item)  # a second click reuses the surface, never piles up copies
    assert window.surface_designer.surface.name == name
    assert len([s for s in model.load_all(window.surface_designer.directory()) if s.controller == "DDJ-XP2"]) == 1
    window.close()


def test_the_offer_goes_once_a_pad_carries_a_sound(tmp_path, monkeypatch):
    window, _sent = _window(tmp_path, monkeypatch, ["PIONEER DDJ-XP2"])
    assert not window._controller_has_pad_sounds("DDJ-XP2")
    _save_sound_pad(window)
    assert window._controller_has_pad_sounds("DDJ-XP2")
    window.close()
