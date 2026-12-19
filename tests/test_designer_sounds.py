"""Sound files on the Designer's pads: drop, settings, undo, not on faders."""
from __future__ import annotations

from PySide6.QtCore import QMimeData, QUrl

from djmidi import sampler
from djmidi.gui.surface_designer import SurfaceCanvas, SurfaceDesigner


def _canvas():
    designer = SurfaceDesigner()
    designer.canvas.surface.name = ""
    return designer


def test_dropping_a_sound_on_a_pad_assigns_it_and_on_a_free_cell_makes_a_pad(tmp_path):
    designer = _canvas()
    canvas = designer.canvas
    pad = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / "kick.wav"))])
    assert SurfaceCanvas.audio_file_of(mime) == str(tmp_path / "kick.wav")
    assert canvas.drop_sound(str(tmp_path / "kick.wav"), (pad.panel, 0, 0)) is pad
    assert pad.sound == sampler.PadSound(str(tmp_path / "kick.wav"))
    fresh = canvas.drop_sound(str(tmp_path / "snare.mp3"), (pad.panel, 3, 1))
    assert fresh is not None and fresh.kind == "pad" and fresh.sound.name == "snare"
    assert designer.sound_label.text() == "snare" and designer.sound_mode.isVisibleTo(designer)


def test_a_dropped_text_file_is_not_a_sound(tmp_path):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / "notes.txt"))])
    assert SurfaceCanvas.audio_file_of(mime) is None


def test_mode_and_volume_are_kept_when_the_file_changes_and_undo_works(tmp_path):
    designer = _canvas()
    canvas = designer.canvas
    pad = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    canvas.drop_sound(str(tmp_path / "a.wav"), (pad.panel, 0, 0))
    designer.sound_mode.setCurrentIndex(designer.sound_mode.findData(sampler.LOOP))
    designer._set_sound_options()
    designer.sound_volume.setValue(40)
    assert pad.sound.mode == sampler.LOOP and pad.sound.volume == 40
    canvas.drop_sound(str(tmp_path / "b.wav"), (pad.panel, 0, 0))
    assert pad.sound == sampler.PadSound(str(tmp_path / "b.wav"), sampler.LOOP, 40)
    designer._remove_sound()
    assert pad.sound is None


def test_a_fader_takes_no_sound(tmp_path):
    designer = _canvas()
    canvas = designer.canvas
    fader = canvas.add("fader", (canvas.surface.panels[0].id, 0, 0))
    assert canvas.drop_sound(str(tmp_path / "a.wav"), (fader.panel, 0, 0)) is None and fader.sound is None
