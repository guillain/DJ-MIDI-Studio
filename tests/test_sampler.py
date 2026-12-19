"""The pad sampler engine: modes, fades, decoding, file round trip."""
from __future__ import annotations

import numpy as np
import pytest

from djmidi import sampler
from djmidi.sampler import (
    FADE_FRAMES,
    HOLD,
    LOOP,
    ONE_SHOT,
    PadSound,
    Sampler,
    SoundError,
)


def _tone(frames: int = 1000, value: float = 0.5) -> np.ndarray:
    return np.full((frames, 2), value, dtype=np.float32)


def _sampler(frames: int = 1000) -> Sampler:
    return Sampler(loader=lambda _path: _tone(frames))


def test_pad_sound_round_trips_and_ignores_garbage():
    sound = PadSound("/a/kick.wav", LOOP, 40)
    assert PadSound.from_dict(sound.to_dict()) == sound
    assert PadSound.from_dict({"path": "x.wav", "mode": "nope", "volume": 900}) == PadSound("x.wav", ONE_SHOT, 100)
    assert PadSound.from_dict({"path": ""}) is None and PadSound.from_dict("x") is None
    assert PadSound("/a/kick.wav").name == "kick" and sampler.is_audio_file("A.MP3")


def test_one_shot_plays_to_the_end_then_is_silent():
    engine = _sampler(600)
    assert engine.press("p", PadSound("a", ONE_SHOT)) is True
    first = engine.render(400)
    assert first[0, 0] == pytest.approx(0.5) and engine.playing("p")
    engine.render(400)
    assert not engine.playing()
    assert not engine.render(100).any()


def test_one_shot_again_restarts_and_release_changes_nothing():
    engine = _sampler(1000)
    sound = PadSound("a", ONE_SHOT, 50)
    engine.press("p", sound)
    engine.render(500)
    engine.press("p", sound)
    engine.release("p", sound)
    out = engine.render(FADE_FRAMES * 2)
    assert out[-1, 0] == pytest.approx(0.25)  # the restarted voice, at half volume


def test_loop_toggles_and_wraps():
    engine = _sampler(300)
    sound = PadSound("a", LOOP)
    assert engine.press("p", sound) is True
    assert engine.render(1000).all()  # wrapped three times, never silent
    assert engine.press("p", sound) is False
    engine.render(FADE_FRAMES * 2)
    assert not engine.playing()


def test_hold_stops_on_release_with_a_fade():
    engine = _sampler(10_000)
    sound = PadSound("a", HOLD)
    engine.press("p", sound)
    engine.render(100)
    engine.release("p", sound)
    out = engine.render(FADE_FRAMES + 10)
    assert out[0, 0] > out[FADE_FRAMES - 1, 0] > 0  # ramping down, no click
    assert out[FADE_FRAMES + 5, 0] == 0
    assert not engine.playing()


def test_voices_mix_and_clip():
    engine = Sampler(loader=lambda _path: _tone(100, 0.8))
    engine.press("a", PadSound("x", ONE_SHOT))
    engine.press("b", PadSound("x", ONE_SHOT))
    assert engine.render(50).max() == 1.0


def test_cache_decodes_once_and_preload_reports_bad_files(tmp_path):
    calls = []

    def loader(path):
        calls.append(path)
        if path.endswith("bad.wav"):
            raise SoundError("bad.wav: broken")
        return _tone()

    engine = Sampler(loader=loader)
    engine.press("p", PadSound("good.wav"))
    engine.press("p", PadSound("good.wav"))
    assert calls == ["good.wav"]
    assert engine.preload([PadSound("bad.wav")]) == ["bad.wav: broken"]
    with pytest.raises(SoundError):
        engine.press("q", PadSound("bad.wav"))


def test_load_sound_reads_a_real_file_at_48k_stereo(tmp_path):
    import wave

    path = tmp_path / "tone.wav"
    rate, frames = 24_000, 24_000  # one second at half the engine's rate
    samples = (np.sin(np.arange(frames) * 0.1) * 12_000).astype("<i2")
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(samples.tobytes())
    data = sampler.load_sound(path)
    assert data.shape[1] == 2 and abs(len(data) - sampler.RATE) < 2000 and data.dtype == np.float32
    assert np.abs(data).max() > 0.2
    assert len(sampler.peaks(data, 20)) == 20 and max(sampler.peaks(data, 20)) == 1.0


def test_load_sound_reports_missing_and_unreadable_files(tmp_path):
    with pytest.raises(SoundError):
        sampler.load_sound(tmp_path / "nope.wav")
    junk = tmp_path / "junk.wav"
    junk.write_bytes(b"not a sound")
    with pytest.raises(SoundError):
        sampler.load_sound(junk)


def test_a_surface_control_keeps_its_sound_through_save_and_copy():
    from djmidi.atelier import surface as model

    surface = model.Surface("t")
    control = surface.add("pad", 0, 0)
    control.sound = PadSound("/a/kick.wav", LOOP, 60)
    again = model.SurfaceControl.from_json(control.to_json())
    assert again.sound == control.sound
    copy = surface.duplicate_control(control)
    assert copy.sound == control.sound
    plain = surface.add("pad", 5, 1)
    assert "sound" not in plain.to_json() and model.SurfaceControl.from_json(plain.to_json()).sound is None
