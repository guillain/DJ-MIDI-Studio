"""Controller → Designer: a surface drawn by drag and drop, a function per control."""

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt
from PySide6.QtGui import QDropEvent

from djmidi.atelier import surface as model
from djmidi.catalog.profile import is_sidecar_file


def test_controls_get_free_messages_and_conflicts_are_found():
    surface = model.Surface("Test")
    pad = surface.add("pad", 0, 0)
    knob = surface.add("knob", 1, 0)
    pad2 = surface.add("pad", 2, 0)
    assert (pad.event_type, pad.number) == (model.NOTE, 36)
    assert (knob.event_type, knob.number) == (model.CC, 16)
    assert pad2.number == 37 and pad2.name == "Pad 2"
    with pytest.raises(ValueError):
        surface.add("pad", 0, 0)  # taken
    assert surface.conflicts() == []
    pad2.number = 36
    assert surface.conflicts() == [pad, pad2]
    pad2.channel = 2  # another channel: another message
    assert surface.conflicts() == []
    assert surface.status()[0][0] == "todo"  # no function yet


def test_move_swaps_and_functions_are_per_layer_and_deck(tmp_path):
    surface = model.Surface("My controller")
    pad = surface.add("pad", 0, 0)
    fader = surface.add("fader", 1, 0)
    surface.move(pad, 1, 0)
    assert (pad.column, fader.column) == (1, 0)
    pad.set_function("normal", 1, model.Function("cue_point", 2))
    pad.set_function("shift", 3, model.Function("auto_loop_roll_specific_length", 1))
    fader.set_function("normal", 1, model.Function("play"))
    pad.colour = model.COLOURS[0]
    assert surface.status() == [("ok", "2 controls, no conflict, each one has a function.")]
    path = model.save(surface, tmp_path)
    assert path.name == "my-controller.surface.json" and is_sidecar_file(path)
    [back] = model.load_all(tmp_path)
    assert back.to_json() == surface.to_json()
    assert back.at(1, 0).function("shift", 3) == model.Function("auto_loop_roll_specific_length", 1)
    assert back.at(1, 0).function("normal", 2) is None


def _drop(canvas, mime_type, payload, cell):
    mime = QMimeData()
    mime.setData(mime_type, payload)
    centre = canvas.cell_rect(*cell).center()
    event = QDropEvent(QPointF(centre), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    canvas.dropEvent(event)


def test_the_designer_adds_by_drop_and_saves_each_change(tmp_path):
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    assert designer.surface.name == "My controller" and not list(tmp_path.iterdir())
    canvas = designer.canvas
    _drop(canvas, gui.KIND_MIME, b"pad", (2, 1))
    pad = designer.surface.at(2, 1)
    assert pad is not None and canvas.selected is pad
    assert designer.function_combo.isVisibleTo(designer) and designer.colour_row.isVisibleTo(designer)
    designer.function_combo.setCurrentIndex(designer.function_combo.findData("cue_point"))
    designer._set_function()
    designer.colour_buttons[3].click()
    assert pad.function("normal", 1) == model.Function("cue_point", 0) and pad.colour == model.COLOURS[3]
    [saved] = model.load_all(tmp_path)
    assert saved.at(2, 1).colour == model.COLOURS[3]
    _drop(canvas, gui.MOVE_MIME, b"2,1", (0, 0))
    assert designer.surface.at(0, 0) is pad
    designer.palette_buttons[2].click()  # knob, first free cell
    knob = designer.surface.at(1, 0)
    assert knob.kind == "knob" and not designer.colour_row.isVisibleTo(designer)
    designer.layer_group.button(1).click()  # SHIFT: nothing set there yet
    canvas.select(pad)
    assert designer.function_combo.currentData() is None
    designer.surface_combo.setCurrentIndex(0)
    designer.new_surface()
    assert designer.surface.name == "My controller 2" and len(model.load_all(tmp_path)) == 2
    assert canvas.cell_at(QPoint(1, 1)) is None


def test_main_window_has_the_designer_page():
    from djmidi.gui import main_window as mw

    window = mw.MainWindow()
    assert window.left_tabs.widget(window._tab_indexes["designer"]) is window.surface_designer
