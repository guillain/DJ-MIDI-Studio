"""Sound files on the Designer's pads: drop, settings, undo, not on faders."""
from __future__ import annotations

from PySide6.QtCore import QMimeData, Qt, QUrl

from djmidi import sampler
from djmidi.atelier import surface as model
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


def test_a_button_gets_a_colour_when_pressed_and_one_press_mode_for_its_light_and_its_sound(tmp_path):
    """2026-12-19: a button's colour at rest, its colour when pressed, and how a press works."""
    designer = _canvas()
    canvas = designer.canvas
    button = canvas.add("button", (canvas.surface.panels[0].id, 0, 0))
    canvas.select(button)
    assert designer.pressed_row.isVisibleTo(designer) and designer.sound_mode.isVisibleTo(designer)  # no sound needed
    assert not designer.sound_volume.isVisibleTo(designer)
    designer.pressed_buttons[list(designer.pressed_buttons)[1]].click()  # the first colour after Unchanged
    assert button.pressed_colour and button.pressed_light is None
    designer.sound_mode.setCurrentIndex(designer.sound_mode.findData(sampler.LOOP))
    designer._set_sound_options()
    assert button.press_mode == sampler.LOOP
    canvas.drop_sound(str(tmp_path / "a.wav"), (button.panel, 0, 0))
    assert button.sound.mode == sampler.LOOP  # the sound takes the press mode already chosen
    designer.sound_mode.setCurrentIndex(designer.sound_mode.findData(sampler.HOLD))
    designer._set_sound_options()
    assert button.sound.mode == button.press_mode == sampler.HOLD
    designer.pressed_buttons[""].click()  # Unchanged
    assert button.pressed_colour == ""
    knob = canvas.add("knob", (canvas.surface.panels[0].id, 1, 0))
    canvas.select(knob)
    assert not designer.pressed_row.isVisibleTo(designer) and not designer.sound_mode.isVisibleTo(designer)


def test_a_touched_button_shows_its_colour_when_pressed_on_the_canvas(tmp_path):
    designer = _canvas()
    canvas = designer.canvas
    button = canvas.add("button", (canvas.surface.panels[0].id, 0, 0))
    button.colour, button.pressed_colour = "#4c6fff", "#ff3b5c"
    canvas.resize(canvas.sizeHint())
    rect = canvas.control_rect(button)
    centre = rect.adjusted(20, 6, -20, -36).center().toPoint()

    def colour_at_centre():
        return canvas.grab().toImage().pixelColor(centre).name()

    at_rest = colour_at_centre()
    canvas.flash(button)
    pressed = colour_at_centre()
    assert at_rest != pressed
    canvas.flash(None)
    assert colour_at_centre() == at_rest


def test_a_pad_with_a_sound_has_nothing_clipped_in_the_settings_column(tmp_path):
    designer = _canvas()
    designer.resize(1500, 900)
    designer.show()
    canvas = designer.canvas
    pad = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    canvas.drop_sound(str(tmp_path / "A fairly long name for a vocal stab.wav"), (pad.panel, 0, 0))
    designer.layout().activate()
    for _title, field in designer._fields:
        if field.isVisibleTo(designer):
            assert field.width() >= field.minimumSizeHint().width(), field
            assert field.x() + field.width() <= designer.settings_box.width(), field


def test_a_pad_chooses_the_outputs_it_plays_on_when_the_card_has_several(tmp_path):
    """2026-12-20: on the XDJ-XZ (12 outputs), one pad on channel 1, another on channel 2."""
    designer = _canvas()
    canvas = designer.canvas
    pad = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    canvas.drop_sound(str(tmp_path / "a.wav"), (pad.panel, 0, 0))
    assert not designer.sound_outputs.isVisibleTo(designer)  # a stereo card: nothing to choose
    designer.output_channels = lambda: 12
    canvas.select(None)
    canvas.select(pad)
    combo = designer.sound_outputs
    assert combo.isVisibleTo(designer) and combo.count() == 7 and combo.currentData() is None
    combo.setCurrentIndex(combo.findData(2))
    designer._set_sound_outputs()
    assert pad.sound.outputs == 2
    designer.sound_mode.setCurrentIndex(designer.sound_mode.findData(sampler.LOOP))
    designer._set_sound_options()
    assert pad.sound.outputs == 2 and pad.sound.mode == sampler.LOOP  # kept when the mode changes
    canvas.drop_sound(str(tmp_path / "b.wav"), (pad.panel, 0, 0))
    assert pad.sound.outputs == 2  # and when the file changes
    designer.output_channels = lambda: 2  # back on a stereo card: still shown, so it can be put back
    canvas.select(None)
    canvas.select(pad)
    assert combo.isVisibleTo(designer) and combo.currentData() == 2


def test_several_pads_selected_get_a_colour_a_press_mode_and_outputs_together(tmp_path):
    """2026-12-20: edit a grid of pads at once (⌘/Shift-click, or Select its pads on the matrix)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QMouseEvent

    designer = _canvas()
    canvas = designer.canvas
    panel = canvas.surface.panels[0].id
    pads = [canvas.add("pad", (panel, column, 0)) for column in range(3)]
    knob = canvas.add("knob", (panel, 3, 0))
    canvas.drop_sound(str(tmp_path / "a.wav"), (panel, 0, 0))
    canvas.drop_sound(str(tmp_path / "b.wav"), (panel, 1, 0))
    pads[1].sound = sampler.PadSound(pads[1].sound.path, sampler.ONE_SHOT, 30)
    canvas.select(pads[0])

    def click(control, modifiers):
        point = canvas.control_rect(control).center() * canvas.zoom
        event = QMouseEvent(
            QMouseEvent.Type.MouseButtonPress, QPointF(point), QPointF(point),
            Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, modifiers,
        )
        canvas.mousePressEvent(event)
        canvas.mouseReleaseEvent(event)

    click(pads[1], Qt.KeyboardModifier.ShiftModifier)
    click(pads[2], Qt.KeyboardModifier.ControlModifier)
    assert canvas.group == pads and designer.group_label.isVisibleTo(designer)
    designer._set_colour(model.COLOURS[0])
    assert all(p.colour == model.COLOURS[0] for p in pads)
    designer.choose_pressed_colour("#ffffff")
    assert all(p.pressed_colour == "#ffffff" for p in pads)
    designer.sound_mode.setCurrentIndex(designer.sound_mode.findData(sampler.LOOP))
    designer._set_sound_options()
    assert all(p.mode == sampler.LOOP for p in pads)
    assert pads[1].sound.volume == 30  # the mode changed, not the volumes
    designer.output_channels = lambda: 12
    designer.sound_outputs.clear()
    designer.sound_outputs.addItem("3-4", 2)
    designer._set_sound_outputs()
    assert pads[0].sound.outputs == pads[1].sound.outputs == 2
    click(pads[2], Qt.KeyboardModifier.ShiftModifier)  # out again
    assert canvas.group == pads[:2]
    canvas.select(pads[0])  # a plain click: one pad again
    assert canvas.group == [pads[0]] and not designer.group_label.isVisibleTo(designer)
    canvas.select_panel(canvas.surface.panel(panel))
    designer.select_matrix_pads()
    assert canvas.group == pads and knob not in canvas.group  # its pads and buttons, not its knobs
    designer._remove_sound()
    assert all(p.sound is None for p in pads)


def test_a_ready_made_sound_goes_on_the_selected_pads_and_is_written_once(tmp_path):
    designer = _canvas()
    canvas = designer.canvas
    first = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    second = canvas.add("pad", (canvas.surface.panels[0].id, 1, 0))
    canvas.select(first)
    designer._use_bank_sound("Kick")
    assert first.sound is not None and first.sound.name == "Kick"
    assert first.sound.path.endswith("Sounds/Starter/Kick.wav") and sampler.is_audio_file(first.sound.path)
    assert second.sound is None
    canvas.select_many([first, second])
    designer._use_bank_sound("Siren")
    assert first.sound.name == second.sound.name == "Siren"
    assert canvas.group == [first, second]  # they stay selected together


def test_the_ready_made_menu_lists_every_sound_by_group():
    from djmidi import sound_bank

    designer = _canvas()
    menu = designer.sound_bank_button.menu()
    titles = [action.text() for action in menu.actions()]
    assert titles == [group for group, _ in sound_bank.groups()]
    count = sum(len(action.menu().actions()) for action in menu.actions())
    assert count == len(sound_bank.SOUNDS)


def test_a_ready_made_sound_needs_a_pad_selected():
    designer = _canvas()
    designer._use_bank_sound("Kick")  # nothing selected: nothing happens, nothing written
    designer.canvas.select(None)
    designer._use_bank_sound("No such sound")


def test_several_sound_files_dropped_on_a_matrix_go_one_per_pad_along_its_rows(tmp_path):
    """2026-12-20: fill a grid of pads with a folder of samples in one drop."""
    designer = _canvas()
    canvas = designer.canvas
    panel = canvas.surface.add_panel(3, 2)
    canvas.place_below(panel)
    knob = canvas.add("knob", (panel.id, 1, 0))
    existing = canvas.add("pad", (panel.id, 2, 0))
    existing.pressed_colour, existing.press_mode = "#ff3b5c", sampler.HOLD
    mime = QMimeData()
    names = ["d.wav", "B.wav", "a.wav", "c.aiff", "notes.txt", "e.wav", "f.wav"]
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / name)) for name in names])
    files = SurfaceCanvas.audio_files_of(mime)
    assert [f.rsplit("/", 1)[1] for f in files] == ["a.wav", "B.wav", "c.aiff", "d.wav", "e.wav", "f.wav"]
    filled = canvas.drop_sounds(files, (panel.id, 0, 0))
    # 5 places (the knob is skipped), the 6th file is left out
    assert [(c.column, c.row) for c in filled] == [(0, 0), (2, 0), (0, 1), (1, 1), (2, 1)]
    assert [c.sound.name for c in filled] == ["a", "B", "c", "d", "e"]
    assert knob.sound is None and existing.sound.mode == sampler.HOLD  # its press mode kept
    assert canvas.group == filled  # selected together: ready for a colour or a mode


def test_a_rectangle_or_cmd_a_selects_several_pads():
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QKeyEvent, QKeySequence, QMouseEvent

    designer = _canvas()
    canvas = designer.canvas
    matrix = canvas.surface.add_panel(6, 4)
    canvas.place_below(matrix)
    panel = matrix.id
    pads = [canvas.add("pad", (panel, column, 0)) for column in range(3)]
    canvas.add("pad", (panel, 0, 3))  # far below: not in the rectangle

    def mouse(kind, point):
        scaled = QPointF(point) * canvas.zoom
        return QMouseEvent(kind, scaled, scaled, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)

    free = canvas.cell_rect(5, 0, panel).center()  # a free cell on the right
    corner = canvas.control_rect(pads[0]).center()
    canvas.mousePressEvent(mouse(QMouseEvent.Type.MouseButtonPress, free))
    canvas.mouseMoveEvent(mouse(QMouseEvent.Type.MouseMove, corner))
    canvas.mouseReleaseEvent(mouse(QMouseEvent.Type.MouseButtonRelease, corner))
    assert canvas.group == pads
    canvas.select(pads[0])
    key = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier, "a")
    assert key.matches(QKeySequence.StandardKey.SelectAll)
    canvas.keyPressEvent(key)
    assert len(canvas.group) == 4  # the whole matrix


def test_a_matrix_gets_its_sounds_from_its_button_and_says_what_was_left(tmp_path):
    designer = _canvas()
    canvas = designer.canvas
    panel = canvas.surface.add_panel(2, 1)
    canvas.place_below(panel)
    filled = designer.put_sounds_on_matrix([str(tmp_path / f"{n}.wav") for n in "abc"], panel)
    assert [c.sound.name for c in filled] == ["a", "b"]
    assert "2 sound(s)" in designer.touch_label.text() and "1 left out" in designer.touch_label.text()


def test_a_function_chosen_for_several_pads_numbers_the_hot_cues_in_reading_order():
    """2026-12-20: a grid of 8 pads → Hot cue 1 to 8 in one choice."""
    designer = _canvas()
    canvas = designer.canvas
    panel = canvas.surface.add_panel(4, 2)
    canvas.place_below(panel)
    pads = [canvas.add("pad", (panel.id, column, row)) for row in range(2) for column in range(4)]
    canvas.select_many(list(reversed(pads)))  # selected in any order: numbered as they are read
    combo = designer.function_combo
    combo.setCurrentIndex(combo.findData("cue_point"))
    designer._set_function()
    assert [p.function(canvas.layer, canvas.deck).slot for p in pads] == list(range(8))  # hot cues 1-8
    combo.setCurrentIndex(combo.findData("play"))
    designer._set_function()
    assert {p.function(canvas.layer, canvas.deck).tag for p in pads} == {"play"}


def test_a_sample_from_the_library_brings_its_mode_volume_and_trim_to_the_pad(tmp_path):
    import json

    designer = _canvas()
    canvas = designer.canvas
    pad = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    path = str(tmp_path / "loop.wav")
    sound = sampler.PadSound(path, sampler.LOOP, 70, start=0.5, end=2.5)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(path)])
    mime.setData(sampler.SAMPLE_MIME, json.dumps([sound.to_dict()]).encode())

    given = SurfaceCanvas.sample_sounds_of(mime)
    assert given == {path: sound}
    assert canvas.drop_sound(path, (pad.panel, 0, 0), given[path]) is pad
    assert pad.sound == sound and pad.press_mode == sampler.LOOP

    other = canvas.drop_sound(str(tmp_path / "plain.wav"), (pad.panel, 1, 0))
    assert other.sound == sampler.PadSound(str(tmp_path / "plain.wav"))  # a plain file still takes the usual way


def test_a_sample_drop_keeps_the_pads_outputs_and_ignores_a_broken_payload(tmp_path):
    designer = _canvas()
    canvas = designer.canvas
    pad = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    pad.sound = sampler.PadSound(str(tmp_path / "old.wav"), outputs=2)
    path = str(tmp_path / "new.wav")
    assert canvas.drop_sound(path, (pad.panel, 0, 0), sampler.PadSound(path, sampler.HOLD, 50, start=0.1)) is pad
    assert pad.sound.outputs == 2 and pad.sound.mode == sampler.HOLD and pad.sound.start == 0.1

    mime = QMimeData()
    mime.setData(sampler.SAMPLE_MIME, b"not json")
    assert SurfaceCanvas.sample_sounds_of(mime) == {}
