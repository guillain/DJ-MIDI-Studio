"""The ready-made pad sounds (sound_bank.py)."""

from __future__ import annotations

import wave

import numpy as np
import pytest

from djmidi import sampler, sound_bank, user_paths


def test_every_sound_is_audible_finite_and_not_too_long() -> None:
    for sound in sound_bank.SOUNDS:
        data = sound.render()
        assert np.all(np.isfinite(data)), sound.name
        assert 0.8 <= float(np.max(np.abs(data))) <= 0.9, sound.name
        assert 0.05 < len(data) / sound_bank.RATE < 4.0, sound.name
        assert abs(data[0]) < 0.05 and abs(data[-1]) < 0.05, sound.name  # no click at either end


def test_the_sounds_are_always_the_same() -> None:
    first = sound_bank.find("Clap").render()
    assert np.array_equal(first, sound_bank.find("Clap").render())


def test_names_are_unique_and_grouped() -> None:
    names = [sound.name for sound in sound_bank.SOUNDS]
    assert len(names) == len(set(names))
    assert [group for group, _ in sound_bank.groups()] == [sound_bank.DRUMS, sound_bank.EFFECTS, sound_bank.BASS]
    assert sum(len(sounds) for _, sounds in sound_bank.groups()) == len(names)


def test_a_sound_is_written_as_a_wav_the_sampler_can_play(tmp_path) -> None:
    path = sound_bank.write(sound_bank.find("Kick"), tmp_path)
    assert path == tmp_path / "Kick.wav"
    with wave.open(str(path)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, sound_bank.RATE)
    assert sampler.is_audio_file(path)
    assert len(sampler.load_sound(path)) > 1000
    assert not list(tmp_path.glob("*.tmp"))


def test_a_file_the_dj_replaced_is_kept(tmp_path) -> None:
    (tmp_path / "Kick.wav").write_bytes(b"mine")
    sound_bank.write(sound_bank.find("Kick"), tmp_path)
    assert (tmp_path / "Kick.wav").read_bytes() == b"mine"


def test_the_bank_lives_in_the_workspace_sounds_folder() -> None:
    assert sound_bank.bank_dir() == user_paths.subfolder("Sounds") / "Starter"
    user_paths.ensure_workspace()
    assert (user_paths.workspace_dir() / "Sounds").is_dir()


@pytest.mark.parametrize("name", ["Kick", "Siren", "Bass hit"])
def test_labels_are_translatable(name) -> None:
    assert sound_bank.label(sound_bank.find(name), lambda text: text.upper()) == name.upper()
