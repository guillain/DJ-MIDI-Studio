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


def _ramp(frames: int) -> np.ndarray:
    """Frame n holds the value n / frames: which part of the sound plays can be read off the output."""
    return np.repeat((np.arange(frames, dtype=np.float32) / frames)[:, None], 2, axis=1)


def test_a_trimmed_pad_plays_only_the_chosen_part_and_a_loop_loops_over_it():
    rate = sampler.RATE
    engine = Sampler(loader=lambda _path: _ramp(rate))  # one second
    sound = PadSound("a", ONE_SHOT, 100, start=0.25, end=0.5)

    assert sound.trimmed and sound.seconds(_ramp(rate)) == pytest.approx(0.25)
    engine.press("p", sound)
    block = engine.render(rate // 4 + 100)
    assert block[0, 0] == pytest.approx(0.25, abs=1e-3)  # starts where it was cut
    assert block[rate // 4 - 1, 0] == pytest.approx(0.5, abs=1e-3)  # ends where it was cut
    assert not engine.playing("p") or block[rate // 4 + 50, 0] == 0  # then silence (a one-shot is over)

    engine = Sampler(loader=lambda _path: _ramp(rate))
    engine.press("l", PadSound("a", LOOP, 100, start=0.25, end=0.5))
    looped = engine.render(rate // 4 + 10)
    assert looped[rate // 4, 0] == pytest.approx(0.25, abs=1e-3)  # back to the start of the part, not of the file


def test_a_trim_that_leaves_nothing_plays_the_whole_sound():
    data = _ramp(1000)
    assert len(PadSound("a", start=5.0).cut(data)) == 1000
    assert len(PadSound("a", start=0.0, end=0.0001).cut(data)) == 1000 or len(PadSound("a", end=0.0).cut(data)) == 1000
    assert PadSound("a").cut(data) is data  # untrimmed: not even a copy


def test_a_trim_survives_a_round_trip_and_garbage_is_ignored():
    sound = PadSound("/a/loop.wav", LOOP, 70, start=0.5, end=2.0)
    assert PadSound.from_dict(sound.to_dict()) == sound
    assert "start" not in PadSound("/a/x.wav").to_dict() and "end" not in PadSound("/a/x.wav").to_dict()
    bad = PadSound.from_dict({"path": "x.wav", "start": -3, "end": 0.1})
    assert bad.start == 0.0 and bad.end == 0.1
    assert PadSound.from_dict({"path": "x.wav", "start": 2.0, "end": 1.0}).end is None  # end before start: dropped
    assert PadSound.from_dict({"path": "x.wav", "start": "soon", "end": True}) == PadSound("x.wav")


def test_equaliser_knobs_cut_or_lift_a_band_of_the_playing_sounds():
    from djmidi.atelier import surface

    assert {surface.LOW, surface.MID, surface.HIGH} <= set(surface.KNOB_JOBS)
    assert surface.SoundKnob.from_dict({"job": "low"}).job == "low"
    assert sampler.band_db(-1.0) == -24.0 and sampler.band_db(1.0) == 6.0 and sampler.band_db(0.01) == 0.0
    rate = sampler.RATE
    t = np.arange(rate // 2) / rate
    bass = np.repeat((0.5 * np.sin(2 * np.pi * 60 * t))[:, None], sampler.CHANNELS, axis=1).astype(np.float32)
    engine = Sampler(loader=lambda _path: bass)
    engine.press(("Pads", "A"), sampler.PadSound("/s/bass.wav"))
    flat = np.abs(engine.render(rate // 4)[rate // 8:]).max()
    engine.set_filter(("Pads",), -1.0, "low")  # the lows killed
    assert engine.filter_for(("Pads", "A"), "low") == -1.0 and engine.filter_for(("Pads", "A")) == 0.0
    engine.render(2048)
    assert np.abs(engine.render(4096)).max() < flat / 4
    assert engine.knob_amount(("Pads",), "low") == 0.0 and engine.knob_amount(("Pads",), "filter") == 0.5
    assert engine.turn_filter(("Pads",), 200, "low") == 1.0  # an encoder all the way: +6 dB
    engine.set_filter(("Pads",), 0.0, "low")
    engine.set_filter(("Pads",), 0.0)
    assert all(voice.sections is None for voice in engine._voices)  # all flat: nothing filters any more


def test_the_live_echo_repeats_a_pad_three_quarters_of_a_beat_later_and_rings_on():
    from djmidi.atelier import surface

    assert surface.SoundKnob.from_dict({"job": "echo"}).job == surface.ECHO
    click = np.zeros((200, sampler.CHANNELS), dtype=np.float32)
    click[0] = 0.8
    engine = Sampler(loader=lambda _path: click)
    engine.tempo = lambda: 120.0  # ¾ beat = 0.375 s
    delay = round(0.375 * sampler.RATE)
    assert engine.echo.delay_for(120.0) == delay
    engine.press(("Pads", "A"), sampler.PadSound("/s/click.wav"))
    dry = engine.render(delay * 3)
    assert abs(dry[delay]).max() == 0.0  # no echo knob turned: nothing comes back
    assert engine.knob_amount(("Pads",), "echo") == 0.0
    engine.set_echo(("Pads",), 1.0)
    engine.press(("Pads", "A"), sampler.PadSound("/s/click.wav"))
    wet = engine.render(delay * 3)
    assert wet[0, 0] == pytest.approx(0.8, abs=0.01)
    assert wet[delay, 0] == pytest.approx(0.8, abs=0.01)  # the first repeat
    assert wet[2 * delay, 0] == pytest.approx(0.8 * sampler.LIVE_ECHO_FEEDBACK, abs=0.01)  # quieter
    assert not engine._voices and engine.playing()  # the pad is done, the repeats ring on
    engine.set_echo(("Pads",), 0.0)
    for _block in range(16):  # as the output asks for it: block after block
        engine.render(delay)
    assert not engine.playing()  # faded away
    assert engine.turn_echo(("Pads",), 200) == 1.0 and engine.knob_amount(("Pads",), "echo") == 1.0
    engine.set_echo(("Pads", "B"), 0.0)
    assert engine.echo_for(("Pads", "A")) == 1.0 and engine.echo_for(("Pads", "B")) == 0.0
