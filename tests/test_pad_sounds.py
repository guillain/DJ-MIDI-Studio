"""Live pad presses play the sounds put on pads in the Designer."""
from __future__ import annotations

import numpy as np

from djmidi import pad_sounds, sampler
from djmidi.atelier import surface as model
from djmidi.midi_io import MidiEvent
from djmidi.sampler import PadSound


def _surface(controller="", mode=sampler.ONE_SHOT):
    surface = model.Surface("Mine")
    surface.controller = controller
    pad = surface.add("pad", 0, 0)
    pad.sound = PadSound("kick.wav", mode, 80)
    surface.add("pad", 1, 0)  # no sound
    fader = surface.add("fader", 0, 1)
    fader.sound = PadSound("nope.wav")  # a fader never plays
    return surface, pad


def test_a_pad_with_a_sound_is_matched_by_its_message():
    surface, pad = _surface()
    sounds = pad_sounds.PadSoundMap([surface])
    assert [e.sound.path for e in sounds.match(pad.event_type, pad.channel, pad.number)] == ["kick.wav"]
    assert sounds.match("Note On", 9, 99) == [] and len(sounds.sounds()) == 1
    assert not pad_sounds.PadSoundMap([model.Surface("Empty")])


def test_note_off_matches_the_note_of_its_pad():
    surface, pad = _surface()
    assert pad_sounds.PadSoundMap([surface]).match("Note Off", pad.channel, pad.number)


def test_a_catalog_surface_only_answers_to_its_own_port():
    surface, pad = _surface(controller="Pioneer DDJ-FLX4")
    sounds = pad_sounds.PadSoundMap([surface])
    args = (pad.event_type, pad.channel, pad.number)
    assert sounds.match(*args, port_controller="Pioneer DDJ-FLX4")
    assert sounds.match(*args, port_controller=None)  # unknown port: let it play
    assert sounds.match(*args, port_controller="Hercules Inpulse 500") == []


def test_gestures():
    assert pad_sounds.gesture("Note On", 127) == "press" and pad_sounds.gesture("Note On", 0) == "release"
    assert pad_sounds.gesture("Note Off", 0) == "release" and pad_sounds.gesture("Control Change", 5) == "press"
    assert pad_sounds.gesture("Pitch Bend", 5) is None


def test_main_window_plays_a_pressed_pad_and_stops_a_held_one_on_release(tmp_path, monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    surface, pad = _surface(mode=sampler.HOLD)
    model.save(surface, window.surface_designer.directory())
    window._pad_sound_map = None
    opened = []

    class Output:
        def free_frames(self): return 480
        def queued_frames(self): return 0
        def write(self, samples): opened.append(samples)
        def close(self): pass

    class Backend:
        unavailable = None
        def outputs(self): return []
        def open_output(self, name): return Output()

    window.sampler_output._backend = Backend()
    window.sampler_output.sampler._loader = lambda _p: np.full((5000, 2), 0.5, dtype=np.float32)

    def event(kind, value):
        return MidiEvent("in", str(pad.channel), kind, str(pad.number), str(value), 0.0, "")

    window._on_live_midi_event(event("Note On", 100))
    assert window.sampler_output.is_open() and window.sampler_output.sampler.playing()
    window.sampler_output._pump()
    assert opened
    window._on_live_midi_event(event("Note Off", 0))
    window.sampler_output._pump()
    window.sampler_output._pump()
    assert not window.sampler_output.sampler.playing()
    # an output event (Serato's LED feedback) never plays
    window._on_live_midi_event(MidiEvent("out", str(pad.channel), "Note On", str(pad.number), "127", 0.0, ""))
    assert not window.sampler_output.sampler.playing()
    window.close()


# --- lights: the pads that carry a sound show it on the real controller -------------------------


def _xp2_pad_surface(colour="", light=None):
    from djmidi.atelier.features import features_for

    feature = next(
        f for f in features_for("DDJ-XP2") if f.kind == "pad" and f.name.startswith("Deck 1 Pad 3 (PAD MODE 1)") and f.led
    )
    surface = model.Surface("Xp2")
    surface.controller = "DDJ-XP2"
    pad = surface.add("pad", 0, 0)
    pad.channel, pad.number = feature.input.channel, feature.input.number
    pad.sound = PadSound("kick.wav")
    pad.colour, pad.light = colour, light
    return surface, feature


def test_a_sound_pad_of_a_catalog_controller_lights_with_its_recorded_on_value():
    from djmidi import catalog

    catalog.set_enabled_plugin_ids(None)
    surface, feature = _xp2_pad_surface()
    [light] = pad_sounds.PadSoundMap([surface]).lights()
    assert (light.feature.id, light.value, light.colour) == (feature.id, feature.led.on_value, "")


def test_a_colour_picked_in_the_designer_wins_over_the_usual_light():
    from djmidi import catalog

    catalog.set_enabled_plugin_ids(None)
    surface, _feature = _xp2_pad_surface(colour="#2a6fdb", light=5)
    [light] = pad_sounds.PadSoundMap([surface]).lights()
    assert (light.value, light.colour) == (5, "#2a6fdb")


def test_nothing_is_lit_on_a_hand_drawn_surface_or_for_a_pad_without_a_sound():
    surface, _pad = _surface()  # drawn by hand: no controller, no LED data
    assert pad_sounds.PadSoundMap([surface]).lights() == []
    plain, _feature = _xp2_pad_surface()
    plain.controls[0].sound = None
    assert pad_sounds.PadSoundMap([plain]).lights() == []


# --- the colour when pressed: once, until pressed again, while held (2026-12-19) -------------------


def _pressed_entry(mode, sound=None):
    from djmidi import catalog

    catalog.set_enabled_plugin_ids(None)
    surface, feature = _xp2_pad_surface(colour="#2a6fdb", light=5)
    pad = surface.controls[0]
    pad.sound = sound
    pad.pressed_colour, pad.pressed_light, pad.press_mode = "#e0454a", 9, mode
    [entry] = pad_sounds.PadSoundMap([surface]).match(pad.event_type, pad.channel, pad.number, "DDJ-XP2")
    return entry, feature


def test_while_held_the_pad_shows_its_pressed_colour_then_its_colour_at_rest():
    entry, feature = _pressed_entry(sampler.HOLD)
    assert entry.sound is None  # no sound needed: it only lights
    lights = pad_sounds.PressLights()
    press = lights.change(entry, pad_sounds.PRESS)
    assert (press.feature.id, press.value, press.colour, press.back_after_ms) == (feature.id, 9, "#e0454a", None)
    release = lights.change(entry, pad_sounds.RELEASE)
    assert (release.value, release.colour) == (5, "#2a6fdb")


def test_until_pressed_again_the_pressed_colour_stays_and_once_it_flashes_or_lasts_the_sound():
    entry, _feature = _pressed_entry(sampler.LOOP)
    lights = pad_sounds.PressLights()
    assert lights.change(entry, pad_sounds.PRESS).value == 9
    assert lights.change(entry, pad_sounds.RELEASE) is None
    assert lights.change(entry, pad_sounds.PRESS).value == 5  # pressed again: back at rest
    looped, _feature = _pressed_entry(sampler.LOOP, PadSound("loop.wav", sampler.LOOP))
    assert lights.change(looped, pad_sounds.PRESS, playing=False).value == 5  # follows its sound
    once, _feature = _pressed_entry(sampler.ONE_SHOT)
    assert lights.change(once, pad_sounds.PRESS).back_after_ms == pad_sounds.FLASH_MS
    assert lights.change(once, pad_sounds.PRESS, sound_ms=1800).back_after_ms == 1800
    assert lights.change(once, pad_sounds.RELEASE) is None
    assert lights.rest(once).value == 5


def test_the_pressed_colour_and_press_mode_are_saved_with_the_surface(tmp_path):
    surface = model.Surface("Mine")
    pad = surface.add("pad", 0, 0)
    pad.pressed_colour, pad.pressed_light, pad.press_mode = "#e0454a", 9, sampler.LOOP
    plain = surface.add("pad", 1, 0)
    model.save(surface, tmp_path)
    [loaded] = model.load_all(tmp_path)
    again, still_plain = loaded.controls
    assert (again.pressed_colour, again.pressed_light, again.press_mode) == ("#e0454a", 9, sampler.LOOP)
    assert (still_plain.pressed_colour, still_plain.press_mode) == ("", sampler.HOLD)
    assert "pressed" not in plain.to_json()
    pad.sound = PadSound("kick.wav", sampler.ONE_SHOT)
    assert pad.mode == sampler.ONE_SHOT  # with a sound, the sound's mode is the one


def test_main_window_lights_a_pressed_pad_once_then_back_at_rest(monkeypatch):
    from djmidi.gui import main_window as main_window_module
    from djmidi.gui.main_window_parts import live_midi

    window = main_window_module.MainWindow()
    surface, feature = _xp2_pad_surface(colour="#2a6fdb", light=5)
    pad = surface.controls[0]
    pad.sound = None
    pad.pressed_colour, pad.pressed_light, pad.press_mode = "#e0454a", 9, sampler.ONE_SHOT
    model.save(surface, window.surface_designer.directory())
    window._pad_sound_map = None
    sent = []
    monkeypatch.setattr(window.pad_lighter, "light", lambda f, value, colour=None: sent.append((f.id, value)) or True)
    later = []
    monkeypatch.setattr(live_midi.QTimer, "singleShot", lambda ms, callback: later.append((ms, callback)))
    monkeypatch.setattr("djmidi.atelier.describe.controller_for_port", lambda port: "DDJ-XP2")
    window._on_live_midi_event(MidiEvent("in", str(pad.channel), "Note On", str(pad.number), "127", 0.0, "DDJ-XP2"))
    assert sent == [(feature.id, 9)] and later[0][0] == pad_sounds.FLASH_MS
    later[0][1]()
    assert sent[-1] == (feature.id, 5)
    window.close()


def test_try_it_in_the_designer_plays_the_pad_and_lights_it_while_held(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface, feature = _xp2_pad_surface(colour="#2a6fdb", light=5)
    pad = surface.controls[0]
    pad.sound = PadSound("kick.wav", sampler.HOLD)
    pad.pressed_colour, pad.pressed_light = "#e0454a", 9
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    pad = designer.surface.controls[0]
    designer.canvas.select(pad)
    assert designer.try_button.isVisibleTo(designer)
    sent, played = [], []
    monkeypatch.setattr(window.pad_lighter, "light", lambda f, value, colour=None: sent.append((f.id, value)) or True)
    monkeypatch.setattr(window.sampler_output, "press", lambda key, sound: played.append(("press", sound.path)) or None)
    monkeypatch.setattr(window.sampler_output, "release", lambda key, sound: played.append(("release", sound.path)))
    window._pad_sound_map = None
    designer.try_button.pressed.emit()
    designer.try_button.released.emit()
    assert played == [("press", "kick.wav"), ("release", "kick.wav")]
    assert sent == [(feature.id, 9), (feature.id, 5)]
    pad.sound, pad.pressed_colour = None, ""
    designer.canvas.select(None)
    designer.canvas.select(pad)
    assert not designer.try_button.isVisibleTo(designer)  # nothing to try
    window.close()


def test_the_lights_know_which_loop_pads_are_on_until_pressed_again():
    entry, _feature = _pressed_entry(sampler.LOOP)
    lights = pad_sounds.PressLights()
    assert not lights.is_on(entry)
    lights.change(entry, pad_sounds.PRESS)
    assert lights.is_on(entry)
    assert lights.rest(entry).value == 5 and not lights.is_on(entry)  # stopped: back at rest


def test_the_sampler_lists_the_pads_sounding_without_the_test_beep():
    import numpy as np

    player = sampler.Sampler(loader=lambda _path: np.zeros((48000, 2), dtype=np.float32))
    player.press("a", PadSound("a.wav", sampler.LOOP))
    player.press("b", PadSound("b.wav", sampler.ONE_SHOT))
    player.play_array("test", np.zeros((4800, 2), dtype=np.float32))
    assert player.playing_keys() == ["a", "b"]
    player.stop()
    assert player.playing_keys() == []  # fading out: no longer counted
