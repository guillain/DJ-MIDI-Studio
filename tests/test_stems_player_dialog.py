"""The Stems player window: four part buttons, keys, learned controller buttons, the sound card."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PySide6.QtCore import QSettings

from djmidi.gui.stems_player_dialog import StemsPlayerDialog
from djmidi.library import stems
from djmidi.stems_player import StemMixer


class _Output:
    def __init__(self) -> None:
        self.blocks: list[np.ndarray] = []

    def free_frames(self) -> int:
        return 4800

    def queued_frames(self) -> int:
        return 0

    def write(self, block: np.ndarray) -> None:
        self.blocks.append(block)

    def close(self) -> None:
        pass


class _Backend:
    def __init__(self, channels: int = 2) -> None:
        self.output, self.channels = _Output(), channels

    def output_channels(self, name: str) -> int:
        return self.channels

    def open_output(self, name: str, channels: int = 2) -> _Output:
        return self.output


def _set(tmp_path: Path, name: str = "Tune") -> stems.StemSet:
    return stems.StemSet(f"/m/{name}.mp3", tmp_path, {s: tmp_path / f"{s}.wav" for s in stems.STEMS})


def _loader(stem_set: stems.StemSet) -> StemMixer:
    return StemMixer({name: np.full((48_000, 2), 0.1, dtype=np.float32) for name in stems.STEMS})


def _dialog(tmp_path: Path, backend: _Backend, **kwargs) -> StemsPlayerDialog:
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    dialog = StemsPlayerDialog([_set(tmp_path)], backend_factory=lambda: backend, loader=_loader,
                               settings=settings, **kwargs)
    dialog.wait_loaded()
    return dialog


def test_play_sends_the_four_parts_to_the_output_and_a_click_mutes_one(tmp_path: Path) -> None:
    backend = _Backend()
    dialog = _dialog(tmp_path, backend)
    assert dialog.mixer is not None and dialog.play_button.isEnabled()
    dialog.play_button.click()
    assert dialog.play_button.text() == "Pause"
    assert abs(float(backend.output.blocks[0][0, 0]) - 0.4) < 1e-3
    dialog.part_buttons[0].click()
    assert not dialog.part_buttons[0].isChecked() and not dialog.mixer.on("vocals")
    dialog.toggle(0)
    assert dialog.part_buttons[0].isChecked()


def test_a_learned_controller_button_toggles_its_part_for_good(tmp_path: Path) -> None:
    dialog = _dialog(tmp_path, _Backend())
    dialog.learn_buttons[2].click()
    assert dialog.learn_buttons[2].text() == "Press a controller button…"
    press = SimpleNamespace(event_type="Note On", data1="54", data2="127", port="XDJ-XZ", channel="7")
    release = SimpleNamespace(event_type="Note On", data1="54", data2="0", port="XDJ-XZ", channel="7")
    dialog.handle_event(press)
    assert dialog.learn_buttons[2].text() == "Learned: Note 54 · ch 7"
    dialog.handle_event(release)
    dialog.handle_event(press)
    assert not dialog.mixer.on("bass")
    again = _dialog(tmp_path, _Backend())  # kept in the settings
    again.handle_event(press)
    assert not again.mixer.on("bass")


def test_a_dj_mixer_card_gets_the_parts_on_its_chosen_pair(tmp_path: Path) -> None:
    backend = _Backend(channels=6)
    dialog = _dialog(tmp_path, backend, first_channel=2)
    dialog.play()
    block = backend.output.blocks[0]
    assert block.shape[1] == 6 and block[0, 2] > 0 and block[0, 0] == 0


def test_no_split_track_says_where_to_split(tmp_path: Path) -> None:
    dialog = StemsPlayerDialog([], backend_factory=_Backend, loader=_loader,
                               settings=QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat))
    assert "Split into stems" in dialog.status.text() and not dialog.play_button.isEnabled()


def test_the_main_window_opens_the_player_on_the_library_request(monkeypatch, tmp_path: Path) -> None:
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    monkeypatch.setattr(window.live_monitor_view, "ensure_monitoring_started", lambda: None)
    window.music_library_view.stemsPlayerRequested.emit("/m/Tune.mp3")
    player = window._stems_player
    assert player is not None and player.windowTitle() == "Stems player"
    player.close()
    window.close()
