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


def _event(event_type, channel, number, value=127, direction="in"):
    from djmidi.midi_io import MidiEvent

    return MidiEvent(direction, str(channel), event_type, str(number), str(value), 0.0, "Controller")


def test_learn_and_touch_find_and_type_changes():
    surface = model.Surface("T")
    pad = surface.add("pad", 0, 0)
    surface.learn(pad, model.CC, 2, 40)  # a pad that sends a control change
    assert pad.message() == (model.CC, 2, 40) and pad.message_type == model.CC
    assert surface.find(model.CC, 2, 40) is pad and surface.find(model.NOTE, 2, 40) is None
    surface.set_kind(pad, "knob")  # a knob's usual message: no override left
    assert pad.message_type == "" and pad.event_type == model.CC
    added = surface.add_touched(model.NOTE, 1, 60)
    assert added.kind == "pad" and added.message() == (model.NOTE, 1, 60)
    assert surface.add_touched(model.NOTE, 1, 60) is None  # already there
    back = model.Surface.from_json(surface.to_json())
    assert [c.message() for c in back.controls] == [c.message() for c in surface.controls]


def test_the_real_controller_selects_learns_and_adds(tmp_path):
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    designer.show()
    canvas = designer.canvas
    pad = canvas.add("pad")
    knob = canvas.add("knob")
    assert designer.feed_event(_event(model.NOTE, 1, pad.number)) and canvas.selected is pad
    assert not designer.feed_event(_event(model.NOTE, 1, pad.number, value=0))  # a release
    assert not designer.feed_event(_event(model.NOTE, 1, pad.number, direction="out"))
    # Learn without an open input: refused, said
    canvas.select(knob)
    designer.learn_button.setChecked(True)
    assert not designer.learn_button.isChecked() and "No MIDI input" in designer.touch_label.text()
    designer.listen = lambda: True
    designer.learn_button.setChecked(True)
    assert "Listening" in designer.learn_button.text()
    assert designer.feed_event(_event(model.CC, 3, 21, 64))
    assert knob.message() == (model.CC, 3, 21) and not designer.learn_button.isChecked()
    assert "Learn" in designer.learn_button.text() and canvas.flashing is knob
    assert designer.number_spin.value() == 21 and "border" in designer.number_spin.styleSheet()
    canvas._flash_timer.timeout.emit()
    assert canvas.flashing is None
    assert "CC 21, channel 3" in designer.touch_label.text()
    # unknown message: a hint, then added once the box is ticked
    assert not designer.feed_event(_event(model.NOTE, 1, 90))
    assert "no control sends it" in designer.touch_label.text()
    designer.touch_checkbox.setChecked(True)
    assert designer.feed_event(_event(model.NOTE, 1, 90))
    assert canvas.selected.message() == (model.NOTE, 1, 90)
    [saved] = model.load_all(tmp_path)
    assert len(saved.controls) == 3
    # the panel's type and message
    designer.kind_combo.setCurrentIndex(designer.kind_combo.findData("button"))
    designer._set_kind()
    assert canvas.selected.kind == "button"
    designer.hide()
    assert not designer.feed_event(_event(model.NOTE, 1, 90))  # not on screen: left to the others


def test_main_window_feeds_live_events_to_the_designer(monkeypatch):
    from djmidi.gui import main_window as mw

    window = mw.MainWindow()
    seen = []
    monkeypatch.setattr(window.surface_designer, "feed_event", lambda event: seen.append(event) or True)
    window._on_live_midi_event(_event(model.NOTE, 1, 36))
    assert len(seen) == 1
