"""Stems: a track split into vocals, drums, bass and melody, with a fake model (no PyTorch needed)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from djmidi.library import stems


def _fake_separate(calls: list[Path]):
    def separate(source: Path, progress):
        calls.append(source)
        progress(0.5)
        return 44100, {name: f"{name} of {source.name}" for name in stems.STEMS}

    return separate


def _fake_save(wav, path: Path, samplerate: int) -> None:
    path.write_text(f"{wav} @ {samplerate}", encoding="utf-8")


@pytest.fixture
def track(tmp_path: Path) -> Path:
    path = tmp_path / "music" / "Artist - Tune (Dub).mp3"
    path.parent.mkdir()
    path.write_bytes(b"audio")
    return path


def test_a_track_becomes_four_named_files_and_a_manifest(track: Path, tmp_path: Path) -> None:
    calls: list[Path] = []
    seen: list[float] = []
    result = stems.split(track, seen.append, separate=_fake_separate(calls), save=_fake_save, root=tmp_path / "Stems")
    assert [Path(path).name for path in result.paths] == [
        "Artist - Tune (Dub) (Vocals).wav",
        "Artist - Tune (Dub) (Drums).wav",
        "Artist - Tune (Dub) (Bass).wav",
        "Artist - Tune (Dub) (Melody).wav",
    ]
    assert result.files["bass"].read_text() == "bass of Artist - Tune (Dub).mp3 @ 44100"
    manifest = json.loads((result.folder / stems.MANIFEST).read_text())
    assert manifest["source"] == str(track) and manifest["model"] == "htdemucs"
    assert seen[0] == 0.0 and 0.5 in seen and seen[-1] == 1.0
    assert track.read_bytes() == b"audio"  # the track is only read
    assert not list((tmp_path / "Stems").glob("*.part"))


def test_a_track_already_split_is_not_split_again(track: Path, tmp_path: Path) -> None:
    calls: list[Path] = []
    root = tmp_path / "Stems"
    first = stems.split(track, separate=_fake_separate(calls), save=_fake_save, root=root)
    again = stems.split(track, separate=_fake_separate(calls), save=_fake_save, root=root)
    assert len(calls) == 1 and again == first
    assert stems.all_sets(root) == [first]


def test_a_changed_track_or_a_lost_file_is_split_again(track: Path, tmp_path: Path) -> None:
    calls: list[Path] = []
    root = tmp_path / "Stems"
    first = stems.split(track, separate=_fake_separate(calls), save=_fake_save, root=root)
    first.files["drums"].unlink()
    assert stems.existing(track, root) is None
    stems.split(track, separate=_fake_separate(calls), save=_fake_save, root=root)
    track.write_bytes(b"new audio")
    os.utime(track, (1_000_000, 1_000_000))
    assert stems.existing(track, root) is None
    stems.split(track, separate=_fake_separate(calls), save=_fake_save, root=root)
    assert len(calls) == 3


def test_a_failed_split_leaves_nothing_behind(track: Path, tmp_path: Path) -> None:
    root = tmp_path / "Stems"

    def broken_save(wav, path: Path, samplerate: int) -> None:
        if "Bass" in path.name:
            raise OSError("disk full")
        _fake_save(wav, path, samplerate)

    with pytest.raises(OSError):
        stems.split(track, separate=_fake_separate([]), save=broken_save, root=root)
    assert not any(root.iterdir())
    with pytest.raises(FileNotFoundError):
        stems.split(track.with_name("gone.mp3"), separate=_fake_separate([]), save=_fake_save, root=root)


def test_two_tracks_of_one_name_get_their_own_folder(tmp_path: Path) -> None:
    one, two = tmp_path / "a" / "Tune.mp3", tmp_path / "b" / "Tune.mp3"
    assert stems.folder_for(one, tmp_path) != stems.folder_for(two, tmp_path)
    assert stems.folder_for(one, tmp_path) == stems.folder_for(one, tmp_path)
    assert stems.folder_for(tmp_path / "a:?*.mp3", tmp_path).name.split(" ")[0] == "a"


def test_without_the_engine_nothing_is_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stems.importlib.util, "find_spec", lambda name: None)
    assert not stems.engine_installed() and not stems.model_ready()


def test_the_self_check_runs_the_real_engine_without_a_download() -> None:
    pytest.importorskip("demucs")
    assert stems.self_check() is None


def test_the_self_check_says_when_the_engine_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stems.importlib.util, "find_spec", lambda name: None)
    assert stems.self_check() == "demucs is not installed"
