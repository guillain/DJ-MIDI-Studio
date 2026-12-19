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
