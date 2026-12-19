"""Knobs and faders turn the volume or a filter of the pads' sounds."""
from __future__ import annotations

import numpy as np

from djmidi import pad_sounds, sampler
from djmidi.atelier import surface as model
from djmidi.gui.surface_designer import SurfaceDesigner
from djmidi.midi_io import MidiEvent
from djmidi.sampler import PadSound, Sampler


def _loud(_path):
    return np.full((48_000, 2), 0.5, dtype=np.float32)


def _noise(_path):
    return np.random.default_rng(1).uniform(-0.5, 0.5, (48_000, 2)).astype(np.float32)


def test_knob_values_become_a_volume_and_a_filter_with_a_dead_middle():
    assert sampler.knob_level(0) == 0 and sampler.knob_level(127) == 1
    assert sampler.knob_filter(64) == 0 and sampler.knob_filter(0) == -1 and sampler.knob_filter(127) == 1
    assert sampler.filter_sections(0.0) is None and sampler.filter_sections(0.02) is None
    assert sampler.filter_sections(-0.5) is not None and sampler.filter_sections(0.5) is not None


def test_a_volume_knob_turns_its_pad_and_one_for_every_sound_turns_them_all():
    player = Sampler(_loud)
    player.press(("Mine", "Pad 1", "a.wav"), PadSound("a.wav"))
    player.press(("Mine", "Pad 2", "b.wav"), PadSound("b.wav"))
    player.render(256)
    player.set_level(("Mine", "Pad 1"), 0.0)
    player.render(256)  # the glide down
    assert np.allclose(player.render(256), 0.5)  # only Pad 2 is left
    player.set_level(("Mine",), 0.5)
    player.render(256)
    assert np.allclose(player.render(256), 0.25)
    # a pad pressed again keeps what its knob says
    player.press(("Mine", "Pad 1", "a.wav"), PadSound("a.wav"))
    assert np.allclose(player.render(256), 0.25)


def test_the_filter_knob_takes_the_highs_off_to_the_left_and_the_lows_to_the_right():
    def energy(amount):
        player = Sampler(_noise)
        player.set_filter(("Mine",), amount)
        player.press(("Mine", "Pad 1", "a.wav"), PadSound("a.wav"))
        return float(np.abs(player.render(4096)).mean())

    open_ = energy(0.0)
    assert energy(-1.0) < open_ * 0.2  # a low-pass at 120 Hz keeps little of white noise
    assert energy(1.0) < open_  # a high-pass at 6 kHz takes the lows off
    # the pad's own knob wins over the one for every sound
    player = Sampler(_noise)
    player.set_filter(("Mine",), -1.0)
    player.set_filter(("Mine", "Pad 1"), 0.0)
    assert player.filter_for(("Mine", "Pad 1", "a.wav")) == 0.0 and player.filter_for(("Mine", "Pad 2", "b")) == -1.0


def _surface():
    surface = model.Surface("Mine")
    pad = surface.add("pad", 0, 0)
    pad.sound = PadSound("kick.wav")
    knob = surface.add("knob", 1, 0)
    knob.sound_knob = model.SoundKnob(model.FILTER, pad.name)
    fader = surface.add("fader", 2, 0)
    fader.sound_knob = model.SoundKnob(model.VOLUME)
    return surface, pad, knob, fader


def test_sound_knobs_are_saved_and_found_by_their_control_change(tmp_path):
    surface, pad, knob, fader = _surface()
    model.save(surface, tmp_path)
    again = next(s for s in model.load_all(tmp_path) if s.name == "Mine")
    assert [c.sound_knob for c in again.controls] == [None, knob.sound_knob, fader.sound_knob]
    sounds = pad_sounds.PadSoundMap([again])
    [found] = sounds.knobs(model.CC, knob.channel, knob.number)
    assert found.job == model.FILTER and found.scope == ("Mine", pad.name)
    assert sounds.knobs(model.CC, fader.channel, fader.number)[0].scope == ("Mine",)
    assert sounds.knobs(model.NOTE, knob.channel, knob.number) == []
    assert model.SoundKnob.from_dict({"job": "explode"}) is None


def test_a_turned_knob_reaches_the_sampler_from_the_live_midi(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    surface, pad, knob, fader = _surface()
    model.save(surface, window.surface_designer.directory())
    window._pad_sound_map = None
    window.sampler_output.sampler._loader = _loud
    window._on_live_midi_event(MidiEvent("in", str(fader.channel), "Control Change", str(fader.number), "0", 0.0, ""))
    window._on_live_midi_event(MidiEvent("in", str(knob.channel), "Control Change", str(knob.number), "0", 0.0, ""))
    player = window.sampler_output.sampler
    assert player.level_for(("Mine", pad.name, "kick.wav")) == 0.0
    assert player.filter_for(("Mine", pad.name, "kick.wav")) == -1.0
    assert not player.playing()  # turning a knob never plays a sound
    window.close()


def test_the_designer_gives_a_knob_its_job_and_its_pad_and_follows_a_renamed_pad():
    designer = SurfaceDesigner()
    designer.canvas.surface.name = ""
    canvas = designer.canvas
    panel = canvas.surface.panels[0].id
    pad = canvas.add("pad", (panel, 0, 0))
    pad.sound = PadSound("kick.wav")
    knob = canvas.add("knob", (panel, 1, 0))
    canvas.select(knob)
    assert designer.knob_job.isVisibleTo(designer) and not designer.knob_pad.isVisibleTo(designer)
    designer.knob_job.setCurrentIndex(designer.knob_job.findData(model.VOLUME))
    designer._set_knob()
    assert knob.sound_knob == model.SoundKnob(model.VOLUME, "")
    assert designer.knob_pad.isVisibleTo(designer)
    designer.knob_pad.setCurrentIndex(designer.knob_pad.findData(pad.name))
    designer._set_knob()
    assert knob.sound_knob == model.SoundKnob(model.VOLUME, pad.name)
    canvas.select(pad)
    assert not designer.knob_job.isVisibleTo(designer)
    designer.control_name.setText("Kick")
    designer._set_name()
    assert knob.sound_knob.pad == "Kick"
    canvas.select(knob)
    designer.knob_job.setCurrentIndex(0)
    designer._set_knob()
    assert knob.sound_knob is None
