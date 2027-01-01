"""Shaping a pad's sound: equaliser, filter, pitch, reverse, echo, reverb (the file never changes)."""
from __future__ import annotations

import numpy as np

from djmidi import sampler, sound_shape
from djmidi.atelier import surface as model
from djmidi.sampler import PadSound, Sampler
from djmidi.sound_shape import Shape


def _sine(frequency: float, seconds: float = 0.5) -> np.ndarray:
    t = np.arange(int(sound_shape.RATE * seconds)) / sound_shape.RATE
    wave = (0.5 * np.sin(2 * np.pi * frequency * t)).astype(np.float32)
    return np.stack([wave, wave], axis=1)


def _level(data: np.ndarray) -> float:
    middle = data[len(data) // 4 : 3 * len(data) // 4]
    return float(np.sqrt(np.mean(middle**2)))


def test_a_shape_is_saved_with_the_sound_and_odd_values_are_left_plain():
    shape = Shape(low=-24.0, high=3.0, filter=-0.5, pitch=2, reverse=True, echo=0.4, echo_ms=250, reverb=0.3)
    sound = PadSound("kick.wav", sampler.LOOP, shape=shape)
    assert PadSound.from_dict(sound.to_dict()) == sound
    assert "shape" not in PadSound("kick.wav").to_dict() and PadSound.from_dict({"path": "a.wav"}).shape.plain
    odd = Shape.from_dict({"low": 99, "pitch": 40, "echo_ms": 333, "reverse": "yes", "reverb": float("nan"), "mid": True})
    assert odd == Shape(low=sound_shape.EQ_MAX, pitch=sound_shape.PITCH_RANGE)
    assert Shape(echo_ms=125).plain and not Shape(reverb=0.1).plain
    assert shape.summary() == "EQ, filter, pitch +2, reversed, echo, reverb" and Shape().summary() == ""


def test_plain_plays_the_file_as_it_is_and_reverse_plays_it_backwards():
    data = _sine(440.0)
    assert sound_shape.apply(data, Shape()) is data
    ramp = np.linspace(0, 0.5, 100, dtype=np.float32)[:, None].repeat(2, axis=1)
    assert np.allclose(sound_shape.apply(ramp, Shape(reverse=True)), ramp[::-1])


def test_pitch_changes_the_speed_like_a_record():
    data = _sine(440.0, 1.0)
    assert len(sound_shape.apply(data, Shape(pitch=12))) == len(data) // 2
    assert len(sound_shape.apply(data, Shape(pitch=-12))) == len(data) * 2


def test_the_equaliser_and_the_filter_take_the_part_they_should():
    bass, treble = _sine(80.0), _sine(8_000.0)
    assert _level(sound_shape.apply(bass, Shape(low=-24.0))) < _level(bass) * 0.15  # the kill
    assert _level(sound_shape.apply(treble, Shape(low=-24.0))) > _level(treble) * 0.9  # the rest untouched
    assert _level(sound_shape.apply(treble, Shape(high=-24.0))) < _level(treble) * 0.15
    assert _level(sound_shape.apply(bass, Shape(low=6.0))) > _level(bass) * 1.5
    assert _level(sound_shape.apply(_sine(1_000.0), Shape(mid=-12.0))) < _level(_sine(1_000.0)) * 0.4
    assert _level(sound_shape.apply(treble, Shape(filter=-0.9))) < _level(treble) * 0.1  # low-pass closed
    assert _level(sound_shape.apply(bass, Shape(filter=0.9))) < _level(bass) * 0.1  # high-pass open


def test_echo_and_reverb_ring_on_after_the_sound_never_past_full_scale():
    hit = np.zeros((4_800, 2), dtype=np.float32)
    hit[:480] = 0.9
    echoed = sound_shape.apply(hit, Shape(echo=1.0, echo_ms=250))
    assert len(echoed) > len(hit) and np.abs(echoed[12_000:12_480]).max() > 0.1  # a repeat 250 ms later
    assert len(echoed) <= len(hit) + sound_shape.MAX_TAIL_SECONDS * sound_shape.RATE + 12_000
    reverb = sound_shape.apply(hit, Shape(reverb=0.5))
    assert len(reverb) > len(hit) and np.abs(reverb[6_000:]).max() > 0.001
    assert np.abs(echoed).max() <= 1.0 and np.abs(reverb).max() <= 1.0 and echoed.dtype == np.float32


def test_the_sampler_plays_the_sound_shaped_and_shapes_it_once(monkeypatch):
    player = Sampler(loader=lambda path: _sine(440.0, 0.1))
    calls = []
    real = sampler.apply_shape
    monkeypatch.setattr(sampler, "apply_shape", lambda data, shape, *rest: calls.append(shape) or real(data, shape, *rest))
    sound = PadSound("a.wav", shape=Shape(reverse=True, pitch=12))
    player.press("pad", sound)
    player.press("pad", sound)
    assert len(calls) == 1
    assert len(player.sound_data(sound)) == len(_sine(440.0, 0.1)) // 2
    assert player.sound_data(PadSound("a.wav")) is player.data_for("a.wav")


def test_the_dialog_gives_the_shape_set_and_flat_puts_it_back():
    from djmidi.gui.sound_shape_dialog import SoundShapeDialog

    heard = []
    dialog = SoundShapeDialog(PadSound("kick.wav", shape=Shape(mid=-6.0)), listen=heard.append, stop=lambda: heard.append(None))
    assert dialog.mid.value() == -6 and dialog.mid_label.text() == "-6 dB"
    dialog.low.setValue(-24)
    dialog.filter.setValue(-50)
    dialog.pitch.setValue(3)
    dialog.echo.setValue(40)
    assert dialog.low_label.text() == "cut" and dialog.filter_label.text() == "Low-pass 50%"
    assert dialog.shape() == Shape(low=-24.0, mid=-6.0, filter=-0.5, pitch=3, echo=0.4, echo_beats=0.75)  # in time
    assert dialog.summary.text() == "Changed: EQ, filter, pitch +3, echo."
    dialog.listen_button.pressed.emit()
    dialog.listen_button.released.emit()
    assert heard[0].shape == dialog.shape() and heard[0].path == "kick.wav" and heard[1] is None
    dialog.flat()
    assert dialog.shape().plain and dialog.summary.text() == "Nothing changed: it plays as the file is."
    dialog.close()


def test_designer_shapes_the_selected_pads_and_shows_it(monkeypatch):
    from djmidi.gui.surface_designer import SurfaceDesigner

    designer = SurfaceDesigner()
    surface = model.Surface("Pads")
    surface.panels[0].columns, surface.panels[0].rows = 2, 1
    first, second = surface.add("pad", 0, 0), surface.add("pad", 1, 0)
    first.sound, second.sound = PadSound("kick.wav"), PadSound("snare.wav")
    model.save(surface, designer.directory())
    designer.reload(select="Pads")
    pads = designer.surface.controls
    designer.canvas.select(pads[0])
    assert designer.sound_shape_button.isVisibleTo(designer)

    def answer(dialog):
        dialog.reverse.setChecked(True)
        dialog.reverb.setValue(30)
        return True

    monkeypatch.setattr(designer, "_run_shape_dialog", answer)
    assert designer.shape_sound()
    assert pads[0].sound.shape == Shape(reverse=True, reverb=0.3) and pads[1].sound.shape.plain
    assert designer.sound_label.text() == "kick · reversed, reverb"
    saved = model.load_all(designer.directory())[0]
    assert saved.controls[0].sound.shape == Shape(reverse=True, reverb=0.3)
    monkeypatch.setattr(designer, "_run_shape_dialog", lambda dialog: False)
    assert not designer.shape_sound()
    designer.close()


def test_an_echo_in_beats_follows_the_app_s_tempo():
    shape = Shape(echo=0.5, echo_beats=0.75)
    assert shape.follows_tempo and not Shape(echo=0.5).follows_tempo and not Shape(echo_beats=0.75).follows_tempo
    assert shape.echo_time_ms(120.0) == 375 and shape.echo_time_ms(90.0) == 500 and Shape(echo_ms=250).echo_time_ms(90.0) == 250
    assert Shape.from_dict(shape.to_dict()) == shape and Shape.from_dict({"echo": 0.5, "echo_beats": 0.6}).echo_beats == 0.0
    hit = np.zeros((4_800, 2), dtype=np.float32)
    hit[:100] = 0.9
    at_120 = sound_shape.apply(hit, shape, 120.0)
    assert np.abs(at_120[18_000:18_100]).max() > 0.1  # the first repeat 375 ms later
    assert np.abs(sound_shape.apply(hit, shape, 90.0)[24_000:24_100]).max() > 0.1  # 500 ms at 90 BPM


def test_the_sampler_works_an_echo_in_beats_again_when_the_tempo_moves(monkeypatch):
    player = Sampler(loader=lambda path: _sine(440.0, 0.1))
    tempo = [120.0]
    player.tempo = lambda: tempo[0]
    calls = []
    real = sampler.apply_shape
    monkeypatch.setattr(sampler, "apply_shape", lambda data, shape, *rest: calls.append(rest) or real(data, shape, *rest))
    sound = PadSound("a.wav", shape=Shape(echo=0.5, echo_beats=1.0))
    player.sound_data(sound)
    tempo[0] = 120.2  # less than half a BPM: the same
    player.sound_data(sound)
    tempo[0] = 124.0
    player.sound_data(sound)
    assert calls == [(120.0,), (124.0,)]
    player.tempo = lambda: (_ for _ in ()).throw(RuntimeError("gone"))
    assert len(player.sound_data(sound)) == len(player._shaped[next(iter(player._shaped))])  # the usual 120: kept
    assert len(calls) == 2


def test_the_dialog_keeps_an_echo_in_ms_and_offers_beats_for_a_new_one():
    from djmidi.gui.sound_shape_dialog import SoundShapeDialog

    old = SoundShapeDialog(PadSound("a.wav", shape=Shape(echo=0.3, echo_ms=250)))
    assert old.shape() == Shape(echo=0.3, echo_ms=250)
    new = SoundShapeDialog(PadSound("a.wav"))
    assert new.echo_time.currentText() == "¾ beat" and new.shape().plain  # no echo yet: beats not saved
    new.echo.setValue(50)
    new.echo_time.setCurrentIndex(new.echo_time.findData("beats:1.5"))
    assert new.shape() == Shape(echo=0.5, echo_beats=1.5)
    old.close()
    new.close()
