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


def _lc1_rings():
    """The CMD LC-1's rings as Rings of LEDs… saved them on the maintainer's unit (15 LEDs, CC 16-23 on channel 8)."""
    from djmidi.atelier import led_data

    for index in range(8):
        record = led_data.LedRecord(
            f"ring.encoder-{index + 1}@8", 8, 16 + index, 8, 0, source="ring finder", kind=led_data.RING_LED, positions=15
        )
        led_data.save_led_record("Behringer CMD LC-1", record)


def test_a_ring_shows_the_knob_amount_from_its_first_to_its_last_led():
    from djmidi.atelier.led_data import RING_LED, LedRecord

    ring = LedRecord("ring.encoder-1@8", 8, 16, 8, 0, kind=RING_LED, positions=15)
    assert [pad_sounds.ring_led(ring, amount) for amount in (0.0, 0.5, 1.0, 2.0)] == [1, 8, 15, 15]


def test_the_lc_1_rings_light_at_rest_and_follow_a_sound_knob_as_it_turns():
    from djmidi.atelier.surface_from_catalog import surface_from_controller
    from djmidi.gui import main_window as main_window_module
    from djmidi.gui.surface_designer import photo_box

    _lc1_rings()
    surface = surface_from_controller("Behringer CMD LC-1", "LC-1", positions=photo_box("Behringer CMD LC-1"))
    encoders = sorted((c for c in surface.controls if c.kind == "encoder"), key=lambda c: c.number)
    next(c for c in surface.controls if c.lit).sound = PadSound("kick.wav")
    encoders[0].sound_knob = model.SoundKnob(model.FILTER)
    encoders[1].ring_led = 3
    encoders[2].ring_led = 0  # off
    window = main_window_module.MainWindow()
    model.save(surface, window.surface_designer.directory())
    window._pad_sound_map = None
    window.sampler_output.sampler._loader = _loud
    sent = []
    window.pad_lighter.port_for = lambda controller: "CMD LC-1"
    window.pad_lighter._sender = lambda **message: sent.append(
        (message["event_type"], message["channel_1_based"], message["data1"], message["data2"])
    )
    window.light_sound_pads()
    rings = [message for message in sent if message[0] == "Control Change"]
    assert rings == [("Control Change", 8, 16, 8), ("Control Change", 8, 17, 3), ("Control Change", 8, 18, 0)]
    sent.clear()
    for _ in range(3):  # three steps to the left: the filter closes a little, the ring goes down one LED
        window._on_live_midi_event(MidiEvent("in", "8", "Control Change", "16", "63", 0.0, "CMD LC-1"))
    assert sent == [("Control Change", 8, 16, 7)]  # once per LED, not once per step
    window.close()


def test_the_designer_offers_the_led_at_rest_of_a_knob_with_a_ring(tmp_path):
    from djmidi.atelier import led_data
    from djmidi.atelier.surface_from_catalog import surface_from_controller
    from djmidi.gui.surface_designer import photo_box

    designer = SurfaceDesigner(directory=lambda: tmp_path)
    led_data.save_led_record(
        "Behringer CMD LC-1",
        led_data.LedRecord("ring.encoder-1@8", 8, 16, 8, 0, kind=led_data.RING_LED, positions=15),
        tmp_path,
    )
    surface = surface_from_controller("Behringer CMD LC-1", "LC-1", positions=photo_box("Behringer CMD LC-1"))
    designer.canvas.set_surface(surface)
    first, second = sorted((c for c in surface.controls if c.kind == "encoder"), key=lambda c: c.number)[:2]
    designer.canvas.select(second)
    assert designer.ring_combo.isHidden()  # no ring recorded for it: nothing offered
    designer.canvas.select(first)
    assert not designer.ring_combo.isHidden()
    assert designer.ring_combo.itemText(0) == "Not lit by the app" and designer.ring_combo.count() == 17
    designer.ring_combo.setCurrentIndex(designer.ring_combo.findData(8))
    designer._set_ring()
    assert first.ring_led == 8 and model.SurfaceControl.from_json(first.to_json()).ring_led == 8
    designer.knob_job.setCurrentIndex(designer.knob_job.findData(model.FILTER))
    designer._set_knob()
    assert designer.ring_combo.itemText(0) == "Where its sound stands"


def test_an_encoder_without_a_ring_recorded_offers_to_find_it_and_ring_at_rest_follows(monkeypatch):
    from djmidi.atelier import led_data
    from djmidi.atelier.surface_from_catalog import surface_from_controller
    from djmidi.gui import main_window as main_window_module
    from djmidi.gui import profile_check_dialog
    from djmidi.gui.surface_designer import photo_box

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface = surface_from_controller("Behringer CMD LC-1", "LC-1", positions=photo_box("Behringer CMD LC-1"))
    designer.canvas.set_surface(surface)
    first = min((c for c in surface.controls if c.kind == "encoder"), key=lambda c: c.number)
    designer.canvas.select(first)
    assert not designer.find_ring_button.isHidden() and designer.ring_combo.isHidden()
    opened = []
    monkeypatch.setattr(profile_check_dialog.ProfileCheckDialog, "open_ring_finder", lambda self: opened.append(self) or True)
    designer.find_ring_button.click()
    dialog = window._profile_check_dialog
    assert dialog is not None and dialog.controller == "Behringer CMD LC-1" and dialog.tabs.currentIndex() == 1
    main_window_module.QApplication.processEvents()
    assert opened == [dialog]  # Rings of LEDs… opens on its own
    led_data.save_led_record(
        "Behringer CMD LC-1", led_data.LedRecord("ring.encoder-1@8", 8, 16, 8, 0, kind=led_data.RING_LED, positions=15)
    )
    dialog.libraryChanged.emit("Behringer CMD LC-1")
    assert designer.find_ring_button.isHidden() and not designer.ring_combo.isHidden()
    dialog.close()
    window.close()


def test_the_board_draws_a_knob_ring_with_its_led_at_rest(tmp_path):
    from djmidi.atelier import led_data
    from djmidi.atelier.surface_from_catalog import surface_from_controller
    from djmidi.gui import surface_designer as gui

    led_data.save_led_record(
        "Behringer CMD LC-1",
        led_data.LedRecord("ring.encoder-1@8", 8, 16, 8, 0, kind=led_data.RING_LED, positions=15),
        tmp_path,
    )
    designer = SurfaceDesigner(directory=lambda: tmp_path)
    surface = surface_from_controller("Behringer CMD LC-1", "LC-1", positions=gui.photo_box("Behringer CMD LC-1"))
    first = min((c for c in surface.controls if c.kind == "encoder"), key=lambda c: c.number)
    first.ring_led = 15
    model.save(surface, tmp_path)
    designer.reload()
    assert designer.canvas.rings == {(8, 16): 15}
    image = gui.QPixmap(60, 60)
    image.fill(gui.QColor("black"))
    painter = gui.QPainter(image)
    gui.draw_ring(painter, gui.QRectF(10, 10, 40, 40), 15, 15, gui.QColor("#ff0000"))
    painter.end()
    picture = image.toImage()
    reds = [(x, y) for x in range(60) for y in range(60) if picture.pixelColor(x, y).red() > 200]
    assert reds and all(x > 30 and y > 30 for x, y in reds)  # LED 15: lower right


def test_a_button_held_throws_everything_into_the_echo_and_the_repeats_ring_on(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    surface = model.Surface("Mine")
    pad = surface.add("pad", 0, 0)
    pad.sound = PadSound("kick.wav")
    button = surface.add("button", 1, 0)
    button.sound_knob = model.SoundKnob(model.ECHO_THROW)
    assert button.presses_sounds and not pad.presses_sounds
    model.save(surface, window.surface_designer.directory())
    again = next(s for s in model.load_all(window.surface_designer.directory()) if s.name == "Mine")
    assert again.controls[1].sound_knob == model.SoundKnob(model.ECHO_THROW)
    [throw] = pad_sounds.PadSoundMap([again]).throws(*button.message())
    assert throw.scope == ("Mine",)
    window._pad_sound_map = None
    player = window.sampler_output.sampler
    player._loader = _loud
    key = ("Mine", pad.name, "kick.wav")
    assert player.echo_for(key) == 0.0
    event_type = "Note On" if button.event_type == model.NOTE else "Control Change"
    window._on_live_midi_event(MidiEvent("in", str(button.channel), event_type, str(button.number), "127", 0.0, ""))
    assert player.echo_for(key) == 1.0  # held: all of it goes into the echo
    assert not player.playing()  # throwing the echo never plays a sound by itself
    window._on_live_midi_event(MidiEvent("in", str(button.channel), event_type, str(button.number), "0", 0.0, ""))
    assert player.echo_for(key) == 0.0
    window.close()


def test_a_held_throw_sends_the_playing_sound_into_the_echo():
    player = Sampler(_loud)
    player.tempo = lambda: 120.0
    player.press(("Mine", "Pad 1", "a.wav"), PadSound("a.wav"))
    player.throw_echo(("Mine",), True)
    delay = player.echo.delay_for(120.0)
    block = player.render(delay + 256)
    assert np.allclose(block[delay + 10:], 1.0)  # the sound and its first repeat (clipped at full scale)
    player.throw_echo(("Mine",), False)
    player.stop()
    for _ in range(4):
        player.render(256)
    assert player.playing() and not player._voices  # the pad is gone, the repeats ring on


def test_the_designer_offers_throw_an_echo_on_a_button_without_a_sound():
    designer = SurfaceDesigner()
    designer.canvas.surface.name = ""
    canvas = designer.canvas
    panel = canvas.surface.panels[0].id
    button = canvas.add("button", (panel, 0, 0))
    canvas.select(button)
    assert designer.press_job.isVisibleTo(designer) and not designer.knob_job.isVisibleTo(designer)
    designer.press_job.setCurrentIndex(designer.press_job.findData(model.ECHO_THROW))
    designer._set_knob()
    assert button.sound_knob == model.SoundKnob(model.ECHO_THROW)
    assert designer.knob_pad.isVisibleTo(designer) and designer.knob_pad.currentData() == ""  # Every sound
    knob = canvas.add("knob", (panel, 1, 0))
    canvas.select(knob)
    assert not designer.press_job.isVisibleTo(designer)
    assert designer.knob_job.findData(model.ECHO_THROW) < 0  # a knob isn't offered a button's job
    designer.close()


def test_a_button_held_cuts_the_dry_sound_and_its_echo_goes_on():
    player = Sampler(_loud)
    player.tempo = lambda: 120.0
    key = ("Mine", "Pad 1", "a.wav")
    player.press(key, PadSound("a.wav"))
    assert np.allclose(player.render(256), 0.5)
    player.cut_dry(("Mine",), True)
    assert player.dry_for(key) == 0.0
    glide = player.render(256)
    assert glide[0, 0] > 0.4 and glide[-1, 0] < 0.01  # faded out over the block: no click
    assert np.allclose(player.render(256), 0.0)  # silent, still playing underneath
    assert player.playing(key)
    player.throw_echo(("Mine",), True)  # echo out: cut + throw
    delay = player.echo.delay_for(120.0)
    block = player.render(delay + 256)
    assert np.allclose(block[:delay], 0.0) and np.allclose(block[delay + 10:], 0.5)  # only the repeats
    player.throw_echo(("Mine",), False)
    player.cut_dry(("Mine",), False)
    player.render(256)
    assert player.dry_for(key) == 1.0


def test_the_designer_offers_cut_the_dry_sound():
    designer = SurfaceDesigner()
    designer.canvas.surface.name = ""
    canvas = designer.canvas
    button = canvas.add("button", (canvas.surface.panels[0].id, 0, 0))
    canvas.select(button)
    designer.press_job.setCurrentIndex(designer.press_job.findData(model.DRY_CUT))
    designer._set_knob()
    assert button.sound_knob == model.SoundKnob(model.DRY_CUT)
    assert pad_sounds.PadSoundMap([canvas.surface]).throws(*button.message())[0].job == model.DRY_CUT
    designer.close()


def test_a_button_held_cuts_the_lows_at_once_and_gives_them_back():
    rate = sampler.RATE
    t = np.arange(rate) / rate
    bass = np.repeat((0.5 * np.sin(2 * np.pi * 60 * t))[:, None], 2, axis=1).astype(np.float32)
    player = Sampler(lambda _path: bass)
    key = ("Mine", "Pad 1", "a.wav")
    player.press(key, PadSound("a.wav"))
    full = np.abs(player.render(4096)).max()
    player.kill_band(("Mine",), "low", True)
    player.render(4096)
    assert np.abs(player.render(4096)).max() < full / 4  # the bass is gone
    player.kill_band(("Mine",), "low", False)
    player.render(4096)
    assert np.abs(player.render(4096)).max() > full * 0.9  # back
    assert all(voice.sections is None for voice in player._voices)
    player.set_filter(("Mine",), 1.0, "low")
    player.kill_band(("Mine", "Pad 1"), "low", True)  # the kill wins over the knob
    assert player._sections_for(key) is not None
    designer = SurfaceDesigner()
    designer.canvas.surface.name = ""
    button = designer.canvas.add("button", (designer.canvas.surface.panels[0].id, 0, 0))
    designer.canvas.select(button)
    designer.press_job.setCurrentIndex(designer.press_job.findData(model.LOW_KILL))
    designer._set_knob()
    assert button.sound_knob == model.SoundKnob(model.LOW_KILL)
    designer.close()


def test_a_button_held_cuts_the_highs_and_not_the_lows():
    rate = sampler.RATE
    t = np.arange(rate) / rate

    def tone(hz):
        return np.repeat((0.5 * np.sin(2 * np.pi * hz * t))[:, None], 2, axis=1).astype(np.float32)

    for hz, kept in ((12_000, False), (60, True)):
        player = Sampler(lambda _path, hz=hz: tone(hz))
        player.press(("Mine", "Pad 1", "a.wav"), PadSound("a.wav"))
        full = np.abs(player.render(4096)).max()
        player.kill_band(("Mine",), model.KILLS[model.HIGH_KILL], True)
        player.render(4096)
        assert (np.abs(player.render(4096)).max() > full * 0.9) == kept
    assert model.SoundKnob.from_dict({"job": "high_kill"}).job == model.HIGH_KILL


def test_a_button_held_cuts_the_mids_and_not_the_lows():
    rate = sampler.RATE
    t = np.arange(rate) / rate

    def tone(hz):
        return np.repeat((0.5 * np.sin(2 * np.pi * hz * t))[:, None], 2, axis=1).astype(np.float32)

    for hz, kept in ((1_000, False), (40, True)):
        player = Sampler(lambda _path, hz=hz: tone(hz))
        player.press(("Mine", "Pad 1", "a.wav"), PadSound("a.wav"))
        full = np.abs(player.render(4096)).max()
        player.kill_band(("Mine",), model.KILLS[model.MID_KILL], True)
        player.render(4096)
        assert (np.abs(player.render(4096)).max() > full * 0.9) == kept
    assert model.SoundKnob.from_dict({"job": "mid_kill"}).job == model.MID_KILL


def test_a_button_held_switches_the_filter_off_and_the_knob_comes_back():
    player = Sampler(_noise)
    key = ("Mine", "Pad 1", "a.wav")
    player.set_filter(("Mine",), -1.0)  # the knob all the way left: muffled
    player.press(key, PadSound("a.wav"))
    muffled = float(np.abs(player.render(4096)).mean())
    player.bypass_filter(("Mine",), True)
    assert player._sections_for(key) is None
    player.render(1024)
    assert float(np.abs(player.render(4096)).mean()) > muffled * 3  # open again
    player.bypass_filter(("Mine",), False)
    assert player._sections_for(key) is not None and player.filter_for(key) == -1.0  # where the knob stands
    assert model.SoundKnob.from_dict({"job": "filter_off"}).job == model.FILTER_OFF


def test_a_button_held_mutes_the_sounds_and_their_echo():
    player = Sampler(_loud)
    player.tempo = lambda: 120.0
    key = ("Mine", "Pad 1", "a.wav")
    player.set_echo(("Mine",), 1.0)
    player.press(key, PadSound("a.wav"))
    delay = player.echo.delay_for(120.0)
    assert np.abs(player.render(delay + 256)).max() > 0.4
    player.mute(("Mine",), True)
    player.render(256)  # the glide down
    assert np.allclose(player.render(delay), 0.0)  # no sound, no repeats
    assert player.playing(key)  # still playing underneath
    player.mute(("Mine",), False)
    player.render(256)
    assert np.abs(player.render(256)).max() > 0.4  # back
    player.mute(("Mine", "Pad 1"), True)  # one pad: the echo of the others goes on, its own stops feeding it
    assert player.dry_for(key) == 0.0 and player.dry_for(("Mine", "Pad 2", "b.wav")) == 1.0
    assert model.SoundKnob.from_dict({"job": "mute"}).job == model.MUTE


def test_a_cell_label_wraps_at_whole_words_and_keeps_the_pad_on_its_own_line():
    from PySide6.QtGui import QFont, QFontMetrics

    from djmidi.gui.surface_designer import _fit_lines

    font = QFont()
    font.setPointSizeF(8)
    metrics = QFontMetrics(font)
    width = metrics.horizontalAdvance("Couper le") + 4
    lines = _fit_lines(metrics, ["♪ Couper le volume", "Pad 1"], width)
    assert lines[-1] == "Pad 1" and len(lines) == 3  # the action on two lines, the pad on the third
    assert " ".join(lines[:-1]) == "♪\u00a0Couper le volume"  # whole words, nothing cut
    assert _fit_lines(metrics, ["♪ Mute"], 200) == ["♪ Mute"]
    long = _fit_lines(metrics, ["♪ Supercalifragilistic"], 30)
    assert len(long) == 1 and long[0].endswith("…")  # a word wider than the cell: cut with "…", never silently
