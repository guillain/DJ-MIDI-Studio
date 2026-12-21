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


def test_an_encoder_turns_the_sounds_a_step_at_a_time():
    assert sampler.encoder_steps(65) == 1 and sampler.encoder_steps(63) == -1 and sampler.encoder_steps(67) == 3
    # two's complement (Pioneer BROWSE, Numark encoders): 1 = one step right, 127 = one left
    assert sampler.encoder_steps(1) == 1 and sampler.encoder_steps(127) == -1 and sampler.encoder_steps(98) == -30
    assert sampler.encoder_steps(0) == 0 and sampler.encoder_steps(64) == 0
    player = Sampler(_loud)
    assert player.turn_level(("Mine",), -1) == 1.0 - sampler.ENCODER_LEVEL_STEP
    assert player.turn_level(("Mine",), 500) == 1.0  # never past the ends
    assert player.turn_filter(("Mine",), -32) == -1.0
    assert player.turn_filter(("Mine",), 32) == 0.0  # back in the middle: off


def test_the_cmd_lc_1_surface_has_its_8_encoders_on_their_photo_places_and_they_turn_sounds(monkeypatch):
    from djmidi.atelier.surface_from_catalog import surface_from_controller
    from djmidi.gui import main_window as main_window_module
    from djmidi.gui.surface_designer import photo_box

    surface = surface_from_controller("Behringer CMD LC-1", "LC-1", positions=photo_box("Behringer CMD LC-1"))
    encoders = [c for c in surface.controls if c.kind == "encoder"]
    assert [(c.channel, c.number) for c in sorted(encoders, key=lambda c: c.number)] == [(8, 16 + i) for i in range(8)]
    assert all(c.turns_sounds for c in encoders)
    first = min(encoders, key=lambda c: c.number)
    pad = next(c for c in surface.controls if c.lit)
    pad.sound = PadSound("kick.wav")
    first.sound_knob = model.SoundKnob(model.VOLUME)

    window = main_window_module.MainWindow()
    model.save(surface, window.surface_designer.directory())
    window._pad_sound_map = None
    window.sampler_output.sampler._loader = _loud
    for _ in range(3):
        window._on_live_midi_event(MidiEvent("in", "8", "Control Change", str(first.number), "63", 0.0, "CMD LC-1"))
    level = window.sampler_output.sampler.level_for((surface.name, pad.name, "kick.wav"))
    assert abs(level - (1 - 3 * sampler.ENCODER_LEVEL_STEP)) < 1e-9
    window.close()


def test_a_cmd_lc_1_surface_made_before_the_encoders_is_offered_them(tmp_path):
    from djmidi.atelier.surface_from_catalog import surface_from_controller

    old = surface_from_controller("Behringer CMD LC-1", "My LC-1")
    old.controls = [c for c in old.controls if c.kind != "encoder"]
    old.panels = [p for p in old.panels if any(c.panel == p.id for c in old.controls)]
    pad = next(c for c in old.controls if c.lit)
    pad.sound = PadSound("kick.wav")
    designer = SurfaceDesigner()
    model.save(old, designer.directory())
    designer.reload(select="My LC-1")
    assert designer.add_missing_action.isVisible() and "8" in designer.add_missing_action.text()
    assert "not here yet" in designer.status_label.text()
    assert designer.add_missing_controls() == 8
    again = next(s for s in model.load_all(designer.directory()) if s.name == "My LC-1")
    assert sum(c.kind == "encoder" for c in again.controls) == 8
    assert next(c for c in again.controls if c.name == pad.name).sound == PadSound("kick.wav")  # the rest kept
    designer.reload(select="My LC-1")
    assert not designer.add_missing_action.isVisible()
