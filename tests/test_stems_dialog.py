"""Split into stems: the window over library.stems, with a fake splitter (no PyTorch)."""

from __future__ import annotations

from pathlib import Path

from djmidi.gui.stems_dialog import StemsDialog
from djmidi.library import stems


def _fake_set(source: str, folder: Path) -> stems.StemSet:
    files = {}
    for name in stems.STEMS:
        files[name] = folder / f"{name}.wav"
        files[name].parent.mkdir(parents=True, exist_ok=True)
        files[name].write_bytes(b"wav")
    return stems.StemSet(source, folder, files)


def test_the_selected_tracks_are_split_one_after_the_other(tmp_path: Path) -> None:
    done: list[str] = []

    def splitter(source: str, progress) -> stems.StemSet:
        progress(0.5)
        if "broken" in source:
            raise ValueError("cannot read")
        done.append(source)
        return _fake_set(source, tmp_path / Path(source).stem)

    dialog = StemsDialog(["/m/one.mp3", "/m/broken.mp3", "/m/two.mp3"], splitter=splitter,
                         engine_installed=True, model_ready=True)
    assert dialog.split_button.text() == "Split 3 track(s)" and dialog.split_button.isEnabled()
    assert not dialog.copy_button.isEnabled() and not dialog.how_to.isVisible()
    dialog.split_button.click()
    dialog.wait()
    assert done == ["/m/one.mp3", "/m/two.mp3"]
    assert [dialog.table.item(row, 1).text() for row in range(3)] == ["Ready", "Failed: cannot read", "Ready"]
    assert dialog.split_button.text() == "Split 1 track(s)"  # the failed one can be tried again
    assert dialog.copy_button.isEnabled() and not dialog.running


def test_copy_to_a_drive_hands_over_the_four_parts(tmp_path: Path) -> None:
    dialog = StemsDialog(["/m/Tune.mp3"], splitter=lambda s, p: _fake_set(s, tmp_path / "Tune"),
                         engine_installed=True, model_ready=True)
    dialog.start()
    dialog.wait()
    asked: list[tuple[str, list]] = []
    dialog.copy_requested.connect(lambda name, paths: asked.append((name, paths)))
    dialog.copy_button.click()
    assert asked == [("Stems - Tune", [str(tmp_path / "Tune" / f"{n}.wav") for n in stems.STEMS])]


def test_without_the_engine_the_window_says_why_and_splits_nothing() -> None:
    dialog = StemsDialog(["/m/Tune.mp3"], engine_installed=False, model_ready=False)
    assert not dialog.split_button.isEnabled()
    assert "stems engine" in dialog.note.text()


def test_the_first_split_warns_about_the_download() -> None:
    dialog = StemsDialog(["/m/Tune.mp3"], engine_installed=True, model_ready=False)
    assert "80 MB" in dialog.note.text() and dialog.split_button.isEnabled()


def test_the_library_button_follows_the_selection() -> None:
    from djmidi.gui.music_library_view import MusicLibraryView

    view = MusicLibraryView()
    assert not view.stems_button.isEnabled()  # nothing selected
    assert view.stems_button.toolTip()
