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
    _drop(canvas, gui.MOVE_MIME, str(designer.surface.controls.index(pad)).encode(), (0, 0))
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


def _recorded_set(logs, rows):
    import json

    path = logs / "live-20261202-204431.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def test_a_surface_from_a_recorded_live_set(tmp_path):
    from djmidi import set_analysis
    from djmidi.atelier import surface_from_set as from_set

    key = set_analysis.ControlKey
    analysis = set_analysis.SetAnalysis(
        ports={"XDJ-XZ (1)": 10, "XDJ-XZ (2)": 5, "DDJ-XP2": 3},
        buttons=[
            (key("XDJ-XZ (1)", "note", 7, 0), "PAD · Deck 2 Performance Pad 1 (HOT CUE mode) · ch 7", 178),
            (key("XDJ-XZ (1)", "note", 1, 1), "DECK · CUE · ch 1", 147),
            (key("DDJ-XP2", "note", 8, 68), "PAD · Deck 1 Pad 5 (PAD MODE 5) · ch 8", 56),
            (key("XDJ-XZ (2)", "note", 1, 1), "DECK · CUE · ch 1", 2),  # same message, other port: once
        ],
        continuous=[
            (key("XDJ-XZ (1)", "cc", 1, 33), "DISPLAY · Jog wheel · ch 1", 900),
            (key("XDJ-XZ (2)", "cc", 5, 17), "MIXER · CH FADER · Deck 1 · ch 5", 40),
            (key("XDJ-XZ (2)", "bend", 1, 0), "Pitch", 3),  # not a note or CC: left out
        ],
    )
    assert from_set.machines(analysis) == [("XDJ-XZ", 15), ("DDJ-XP2", 3)]
    surface = from_set.surface_from_set(analysis, "XDJ-XZ", "XZ")
    assert [(c.kind, c.name, c.uses) for c in surface.controls] == [
        ("pad", "Deck 2 Pad 1 · HOT CUE", 178),
        ("button", "CUE · ch 1", 147),
        ("encoder", "Jog wheel · ch 1", 900),
        ("fader", "CH FADER · Deck 1", 40),
    ]
    assert surface.controls[2].message() == (model.CC, 1, 33) and not surface.conflicts()
    assert model.Surface.from_json(surface.to_json()).controls[0].uses == 178
    assert from_set.short_name("Note 61 · ch 5") == "Note 61 · ch 5"
    assert from_set.set_date("live-20261202-204431.jsonl") == "2026-12-02"


def test_the_designer_makes_a_surface_from_my_live_set(tmp_path):
    from djmidi.gui import surface_designer as gui

    logs = tmp_path / "Logs"
    logs.mkdir()
    designer = gui.SurfaceDesigner(directory=lambda: tmp_path, logs=lambda: logs)
    designer._fill_live_menu()
    [empty] = designer.live_menu.actions()
    assert not empty.isEnabled() and "Record a live set" in empty.text()
    path = _recorded_set(
        logs,
        [
            {"t": 1.0, "port": "DDJ-XP2", "type": "Note On", "ch": 8, "d1": 68, "d2": 127},
            {"t": 1.5, "port": "DDJ-XP2", "type": "Note On", "ch": 8, "d1": 68, "d2": 127},
            {"t": 2.0, "port": "DDJ-XP2", "type": "Control Change", "ch": 1, "d1": 19, "d2": 64},
        ],
    )
    (logs / "live-20261202-204431.events.jsonl").write_text("", encoding="utf-8")  # a companion: not a set
    designer._fill_live_menu()
    [entry] = designer.live_menu.actions()
    assert "2026-12-02" in entry.text()
    machines = entry.menu()
    designer._fill_machines(machines, path)
    [action] = machines.actions()
    assert action.text().startswith("DDJ-XP2")
    action.trigger()
    surface = designer.surface
    assert surface.name == "DDJ-XP2 · live 2026-12-02" and designer.surface_combo.currentText() == surface.name
    assert [(c.message(), c.uses) for c in surface.controls] == [((model.NOTE, 8, 68), 2), ((model.CC, 1, 19), 1)]
    assert "2 controls placed" in designer.touch_label.text()
    assert designer.from_live_set(path, "DDJ-XP2").name == "DDJ-XP2 · live 2026-12-02 2"


def test_matrices_of_any_size_and_controls_over_several_cells():
    surface = model.Surface("Board")
    jog = surface.add("jog", 0, 0)
    assert (jog.width, jog.height) == (2, 2) and surface.at(1, 1) is jog
    xfader = surface.add("crossfader", 2, 0)
    assert (xfader.width, xfader.height) == (2, 1) and xfader.event_type == model.CC
    assert not surface.fits(1, 0, 1, 1)  # under the jog
    pads = surface.add_panel(4, 2, "Deck 1 pads")
    assert pads.id == "m1" and surface.panel("m1") is pads and len(surface.panels) == 2
    pad = surface.add("pad", 3, 1, panel="m1")
    assert surface.at(3, 1, "m1") is pad and surface.at(3, 1) is None
    assert not surface.move(pad, 0, 4)  # row 4 is outside its own 4 x 2 matrix
    assert surface.move(pad, 0, 4, model.MAIN)  # into the first matrix
    assert (pad.panel, pad.column, pad.row) == (model.MAIN, 0, 4)
    assert not surface.move(xfader, 7, 0)  # two cells wide: would stick out
    assert not surface.resize_control(jog, 3, 2)  # the crossfader is in the way
    assert surface.resize_control(jog, 2, 3) and surface.at(0, 2) is jog
    assert surface.smallest_size(model.MAIN) == (4, 5)
    assert not surface.resize_panel(model.MAIN, 3, 5) and surface.resize_panel(model.MAIN, 4, 5)
    assert not surface.remove_panel(model.MAIN)  # holds controls
    assert surface.remove_panel("m1") and len(surface.panels) == 1
    assert not surface.remove_panel(model.MAIN)  # never the last one
    surface.add_panel(2, 2)
    assert surface.first_fit(2, 2) == (model.MAIN, 2, 1)
    back = model.Surface.from_json(surface.to_json())
    assert back.to_json() == surface.to_json() and back.at(0, 2).kind == "jog"


def test_a_one_grid_surface_file_still_reads():
    old = {
        "format": "djmidi-surface/1", "name": "Old", "size": [8, 6],
        "controls": [{"kind": "pad", "at": [1, 0], "name": "Pad 1", "number": 36}],
    }
    surface = model.Surface.from_json(old)
    assert (surface.columns, surface.rows, len(surface.panels)) == (8, 6, 1)
    assert surface.at(1, 0).name == "Pad 1" and (surface.at(1, 0).width, surface.at(1, 0).height) == (1, 1)


def test_the_designer_adds_places_and_sizes_matrices(tmp_path):
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    canvas = designer.canvas
    first = designer.surface.panels[0]
    panel = designer.add_matrix(4, 2)
    assert canvas.selected_panel is panel and designer.panel_box.isVisibleTo(designer)
    assert not canvas.overlaps(panel)
    assert canvas.panel_rect(panel).top() > canvas.panel_rect(first).bottom()
    assert canvas.height() >= canvas.panel_rect(panel).bottom()
    _drop(canvas, gui.KIND_MIME, b"pad", (3, 1, panel.id))
    pad = designer.surface.at(3, 1, panel.id)
    assert pad is not None and canvas.selected is pad and not designer.panel_box.isVisibleTo(designer)
    assert canvas.move_panel(panel, first.x, first.y) == [first]  # onto the first matrix: it moves down
    assert (panel.x, panel.y) == (0, 0) and first.y == panel.height + model.GAP_UNITS and not canvas.overlaps(panel)
    canvas.move_panel(panel, 120, 0)
    assert (panel.x, panel.y) == (120, 0)
    canvas.select_panel(panel)
    designer.panel_name.setText("Deck 1 pads")
    designer._set_panel_name()
    assert designer.panel_columns.minimum() == 4 and designer.panel_remove.isEnabled()  # asks first
    designer.panel_rows.setValue(4)
    assert panel.rows == 4
    canvas.select(pad)
    designer.width_spin.setValue(2)  # no room on the right: refused, said
    assert pad.width == 1 and "doesn't fit" in designer.touch_label.text()
    [saved] = model.load_all(tmp_path)
    assert [p.name for p in saved.panels] == ["", "Deck 1 pads"] and saved.panel(panel.id).rows == 4
    jog = canvas.add("jog")
    assert (jog.width, jog.height) == (2, 2)


def test_the_cheat_sheet_draws_each_matrix_and_spans():
    from djmidi.atelier import surface_sheet

    surface = model.Surface("Board")
    surface.add("jog", 0, 0).set_function("normal", 1, model.Function("play"))
    panel = surface.add_panel(4, 1, "Pads")
    surface.add("pad", 0, 0, panel=panel.id).set_function("normal", 1, model.Function("cue_point", 0))
    page = surface_sheet.to_html(surface)
    assert "colspan='2' rowspan='2'" in page and "<h3>Pads</h3>" in page and "<h3>Matrix 1</h3>" in page


def test_the_cheat_sheet_says_what_a_pad_plays_and_its_colour_when_pressed():
    from djmidi import sampler
    from djmidi.atelier import surface_sheet

    surface = model.Surface("Sounds only")
    pad = surface.add("pad", 0, 0)
    pad.sound = sampler.PadSound("/music/air horn.wav", sampler.LOOP)
    button = surface.add("button", 1, 0)
    button.pressed_colour = "#ff3b5c"
    surface.add("pad", 2, 0)  # nothing on it
    page = surface_sheet.to_html(surface)
    assert "No function set yet" not in page  # sounds alone make a sheet worth printing
    assert "♪ air horn · Until pressed again" in page
    assert "background:#ff3b5c" in page and "When pressed · While held" in page
    assert page.count("class='press'") == 2


def test_templates_lay_out_whole_controllers_without_inventing_midi(tmp_path):
    from djmidi import function_names
    from djmidi.atelier import surface_templates as templates
    from djmidi.gui import surface_designer as gui

    canvas = gui.SurfaceCanvas()
    for key in templates.SURFACES:
        surface = templates.surface_from_template(key, key)
        canvas.set_surface(surface)
        assert not surface.conflicts() and len(surface.panels) == len(templates.SURFACES[key].layout)
        assert not any(canvas.overlaps(panel) for panel in surface.panels), key
        for control in surface.controls:
            for function in control.functions.values():
                assert function.tag in function_names.FUNCTION_NAMES  # tags from real files only
    two = templates.surface_from_template("two_decks", "Two")
    assert [p.name for p in two.panels][:4] == ["Deck 1", "Channel 1", "Channel 2", "Deck 2"]
    deck2 = two.panels[3]
    play = next(c for c in two.controls_of(deck2.id) if c.name == "Play 2")
    assert play.function("normal", 2) == model.Function("play") and play.function("normal", 1) is None
    jog = next(c for c in two.controls_of(deck2.id) if c.kind == "jog")
    assert (jog.width, jog.height) == (2, 2)


def test_the_designer_starts_from_a_template_and_adds_filled_or_custom_matrices(tmp_path):
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    surface = designer.new_surface("pad_controller")
    assert surface.name == "Pad controller" and designer.surface.name == "Pad controller"
    assert len(designer.surface.controls) == 22
    designer.deck_combo.setCurrentIndex(2)  # deck 3
    panel = designer.add_template_matrix("pads")
    assert panel.name == "Pads deck 3" and not designer.canvas.overlaps(panel)
    first = designer.surface.at(0, 0, panel.id)
    assert first.function("normal", 3) == model.Function("cue_point", 0)
    designer.ask_matrix_size = lambda: (3, 7, "Loops")
    custom = designer.add_custom_matrix()
    assert (custom.columns, custom.rows, custom.name) == (3, 7, "Loops")
    designer.ask_matrix_size = lambda: None
    assert designer.add_custom_matrix() is None
    [saved] = [s for s in model.load_all(tmp_path) if s.name == "Pad controller"]
    assert [p.name for p in saved.panels][-2:] == ["Pads deck 3", "Loops"]
    texts = [a.text() for a in designer.new_menu.actions()]
    assert "Blank surface" in texts and "2-deck controller" in texts


def test_matrices_controls_and_surfaces_duplicate_and_go(tmp_path):
    from djmidi.atelier import surface_templates as templates
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    designer.confirm = lambda _question: True
    deck = designer.add_template_matrix("deck")
    deck_count = len(designer.surface.controls_of(deck.id))
    copy = designer.duplicate_matrix(1)  # for the next deck
    assert copy.name == "Deck 2" and not designer.canvas.overlaps(copy)
    controls = designer.surface.controls_of(copy.id)
    assert len(controls) == deck_count and not designer.surface.conflicts()  # new messages
    play = next(c for c in controls if c.function("normal", 2) == model.Function("play"))
    assert play.name == "Play 2" and play.function("normal", 1) is None
    same = designer.duplicate_matrix(0)
    assert same.name == "Deck 3" and any(c.function("normal", 2) for c in designer.surface.controls_of(same.id))
    designer.canvas.select(play)
    twin = designer.duplicate_control()
    assert twin is not None and twin.panel == model.MAIN and twin.number != play.number  # its own matrix is full
    designer.canvas.select_panel(same)
    asked = []
    designer.confirm = lambda question: asked.append(question) or False
    designer._remove_panel()
    assert same in designer.surface.panels and "controls" in asked[0]  # said no
    designer.confirm = lambda _question: True
    designer._remove_panel()
    assert same not in designer.surface.panels and not designer.surface.controls_of(same.id)
    original = designer.surface.name
    duplicate = designer.duplicate_surface()
    assert duplicate.name == f"{original} 2" and designer.surface.name == duplicate.name
    assert len(designer.surface.controls) == len(model.load_all(tmp_path)[0].controls)
    assert designer.delete_surface() and duplicate.name not in [s.name for s in model.load_all(tmp_path)]
    designer.confirm = lambda _question: False
    assert not designer.delete_surface() and len(model.load_all(tmp_path)) == 1
    four = templates.surface_from_template("two_decks", "x")
    assert four.duplicate_panel(four.panels[3].id, 3).name == "Deck 1"  # deck 2 + 3 wraps to deck 1


def test_the_board_zooms_and_goes_full_screen_for_a_live(tmp_path):
    from djmidi.gui.surface_designer import (
        SIDE_WIDTH,
        ZOOM_MAX,
        ZOOM_MIN,
        SurfaceDesigner,
    )

    designer = SurfaceDesigner(directory=lambda: tmp_path, logs=lambda: tmp_path)
    canvas = designer.canvas
    pad = designer.surface.add("pad", 1, 0)
    canvas.refit()
    actual = canvas.sizeHint()
    centre = canvas.control_rect(pad).center()
    assert canvas.set_zoom(2.0) == 2.0 and designer.zoom_label.text() == "200 %"
    assert canvas.sizeHint().width() >= 2 * actual.width() - 1
    assert canvas.hit(canvas.board(centre * 2)) == (model.MAIN, 1, 0)  # a click lands on the same cell
    assert canvas.set_zoom(99) == ZOOM_MAX and canvas.set_zoom(0) == ZOOM_MIN
    canvas.set_zoom(1.0)
    assert canvas.zoom_in() > 1.0 and canvas.zoom_out() == pytest.approx(1.0)
    assert canvas.fit_zoom(actual * 3) == pytest.approx(3.0, rel=0.01)

    listened = []
    designer.listen = lambda: listened.append(True) or True
    designer.full_screen_button.setChecked(True)
    assert designer.full_screen and listened
    assert designer.canvas_scroll.window() is designer._full_screen_window
    assert designer.feed_event(_event(model.NOTE, 1, pad.number))  # the page is hidden, the board is not
    assert canvas.flashing is pad
    designer.set_full_screen(False)
    assert not designer.full_screen and not designer.full_screen_button.isChecked()
    assert designer.canvas_scroll.window() is designer.window()
    assert designer.settings_width() <= SIDE_WIDTH  # the board keeps the rest (until the DJ drags the line)


def test_matrices_sit_close_stick_together_and_make_room():
    surface = model.Surface("Board")
    first = surface.panels[0]  # 8 x 5
    second = surface.add_panel(4, 2)
    assert (second.x, second.y) == (0, first.height + model.GAP_UNITS)  # one small gap under it
    # the magnet: dropped near the first one's right side, it sticks one gap away, lined up on top
    assert surface.snap(second, first.width + 4, 2) == (first.width + model.GAP_UNITS, 0)
    assert surface.snap(second, first.width + 20, 30) == (first.width + 20, 30)  # too far: left there
    # dropped on the first one: that one goes down, and the one under it in turn
    third = surface.add_panel(2, 2)
    third.x, third.y = 0, first.height + model.GAP_UNITS  # just under the first one
    second.x, second.y = 0, 0
    assert surface.make_room(second) == [first, third]
    assert first.y == second.height + model.GAP_UNITS and third.y == first.y + first.height + model.GAP_UNITS
    assert not any(surface.covering(p) for p in surface.panels)
    # a background colour, saved; older files counted in half cells still read in place
    second.colour = model.COLOURS[4]
    again = model.Surface.from_json(surface.to_json())
    assert again.panels[1].colour == model.COLOURS[4] and (again.panels[0].x, again.panels[0].y) == (first.x, first.y)
    old = model.Panel.from_json({"id": "m1", "size": [4, 2], "at": [3, 2]})
    assert (old.x, old.y) == (3 * model.OLD_STEP_UNITS, 2 * model.OLD_STEP_UNITS) and old.colour == ""


def test_the_designer_colours_a_matrix_and_turns_the_magnet_off(tmp_path):
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    panel = designer.surface.panels[0]
    designer.canvas.select_panel(panel)
    designer.set_panel_colour(model.COLOURS[1])
    assert panel.colour == model.COLOURS[1] and gui.panel_fill(panel.colour) != gui.panel_fill("")
    assert model.load_all(tmp_path)[0].panels[0].colour == model.COLOURS[1]
    assert [b.isChecked() for b in designer.panel_colour_buttons].index(True) == 2
    other = designer.add_matrix(2, 2)
    designer.magnet_checkbox.setChecked(False)
    designer.canvas.move_panel(other, panel.width + 4, 1)
    assert (other.x, other.y) == (panel.width + 4, 1)  # no magnet: exactly there


def test_the_designer_undoes_and_redoes_changes(tmp_path):
    from PySide6.QtGui import QKeySequence
    from PySide6.QtTest import QTest

    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    assert not designer.undo_button.isEnabled() and not designer.redo_button.isEnabled()
    pad = designer.canvas.add("pad", (0, 0))
    designer.canvas.add("knob", (1, 0))
    assert len(designer.surface.controls) == 2 and designer.undo_button.isEnabled()
    assert designer.undo() and len(designer.surface.controls) == 1
    assert designer.surface.controls[0].kind == "pad" and designer.surface.controls[0] is not pad  # a copy
    [saved] = model.load_all(tmp_path)
    assert len(saved.controls) == 1  # the undone state is saved too
    assert designer.redo() and len(designer.surface.controls) == 2 and not designer.redo()
    designer.undo()
    designer.canvas.add("button", (2, 0))  # a new change drops what could be redone
    assert not designer.redo_button.isEnabled()
    # Ctrl+Z on the board, even with the Edit menu's own Undo around
    designer.show()
    designer.canvas.setFocus()
    sequence = QKeySequence(QKeySequence.StandardKey.Undo)[0]
    QTest.keyClick(designer.canvas, sequence.key(), sequence.keyboardModifiers())
    assert [c.kind for c in designer.surface.controls] == ["pad"]
    assert designer.undo() and not designer.surface.controls and not designer.undo()


def test_the_surface_history_keeps_a_limited_number_of_steps():
    surface = model.Surface("S")
    history = model.History(surface)
    assert not history.record(surface)  # nothing changed
    for n in range(model.History.LIMIT + 5):
        surface.name = f"S{n}"
        assert history.record(surface)
    steps = 0
    while history.undo() is not None:
        steps += 1
    assert steps == model.History.LIMIT and history.can_redo


def test_every_catalog_controller_gives_a_surface_with_its_own_messages(tmp_path):
    from djmidi import catalog
    from djmidi.atelier.features import features_for
    from djmidi.atelier.surface_from_catalog import (
        extra_controls,
        surface_from_controller,
    )
    from djmidi.gui import surface_designer as gui

    for controller in catalog.CONTROLLER_NAMES:
        surface = surface_from_controller(controller, controller)
        known = {(f.input.channel, f.input.number) for f in [*features_for(controller), *extra_controls(controller)]}
        sent = [(c.channel, c.number, c.event_type) for c in surface.controls]
        assert surface.controls and len(sent) == len(set(sent)), controller  # one control per message
        assert all((channel, number) in known for channel, number, _type in sent), controller  # nothing invented
        assert not any(surface.covering(p) for p in surface.panels), controller
        assert all(not c.functions for c in surface.controls), controller  # the profile says no function
    lc1 = surface_from_controller("Behringer CMD LC-1", "LC-1")
    grid = next(p for p in lc1.panels if p.name == "GRID")
    assert (grid.columns, grid.rows) == (8, 4) and len(lc1.controls_of(grid.id)) == 32

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    designer._fill_catalog_menu()
    assert "DDJ-XP2" in [a.text() for a in designer.catalog_menu.actions()]
    surface = designer.from_controller("DDJ-XP2")
    assert designer.surface.name == "DDJ-XP2" and len(surface.controls) == 79  # + SHIFT, BROWSE, 2 strips
    assert "79 controls" in designer.touch_label.text()


def test_a_catalog_template_copies_the_real_rows_and_columns():
    """The CMD LC-1 template was 8 buttons wide where the unit is 4 (2026-12-10)."""
    from djmidi.atelier.surface_from_catalog import real_cells, surface_from_controller
    from djmidi.gui.surface_designer import photo_box

    surface = surface_from_controller("Behringer CMD LC-1", "LC-1", positions=photo_box("Behringer CMD LC-1"))
    sizes = {panel.name: (panel.columns, panel.rows) for panel in surface.panels}
    assert sizes["NUMBER"] == (4, 2) and sizes["GRID"] == (4, 8) and sizes["MUTE"] == (4, 1)
    number = next(p for p in surface.panels if p.name == "NUMBER")
    five = next(c for c in surface.controls if c.panel == number.id and c.name == "Button 5")
    assert (five.column, five.row) == (0, 1)
    assert real_cells([(0.1, 0.1, 0.1, 0.1), (0.1, 0.1, 0.1, 0.1)]) is None  # two in one cell: the plain grid


def test_simple_mode_shows_the_message_in_words_and_expert_mode_the_numbers(tmp_path):
    from djmidi.gui import simple_mode
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    designer.show()
    pad = designer.canvas.add("pad")
    designer.canvas.select(pad)
    designer._show_control(pad)
    assert designer.midi_summary.isVisibleTo(designer) and not designer.number_spin.isVisibleTo(designer)
    assert designer.midi_summary.text() == f"Note {pad.number} on channel {pad.channel}"
    assert designer.learn_button.isVisibleTo(designer)  # Learn changes it, no number to type
    simple_mode.apply(True)
    try:
        assert designer.number_spin.isVisibleTo(designer) and designer.channel_spin.isVisibleTo(designer)
        assert not designer.midi_summary.isVisibleTo(designer)
    finally:
        simple_mode.apply(False)


def test_the_surface_list_is_where_its_name_is_typed(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QComboBox, QLineEdit

    from djmidi.gui import surface_designer as gui

    view = gui.SurfaceDesigner(directory=lambda: tmp_path)
    view.show()
    assert view.name_edit is view.surface_combo.lineEdit()  # one box, not the name twice
    assert view.surface_combo.insertPolicy() == QComboBox.InsertPolicy.NoInsert
    assert not [edit for edit in view.findChildren(QLineEdit)
                if edit.placeholderText() == "Name of this surface" and edit is not view.name_edit]
    view.name_edit.selectAll()
    QTest.keyClicks(view.name_edit, "Club rig")
    QTest.keyClick(view.name_edit, Qt.Key.Key_Return)
    view.name_edit.editingFinished.emit()
    assert view.surface.name == "Club rig"
    assert view.surface_combo.count() == 1 and view.surface_combo.currentText() == "Club rig"
    assert [surface.name for surface in model.load_all(tmp_path)] == ["Club rig"]


def test_the_function_list_is_grouped_by_category(tmp_path):
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    combo = designer.function_combo
    model_items = combo.model()
    headings = [
        combo.itemText(row) for row in range(combo.count())
        if model_items.item(row) is not None and combo.itemText(row) and not model_items.item(row).isEnabled()
    ]
    assert headings[:3] == ["TRANSPORT", "HOT CUES", "LOOPS"] and headings[-1] == "OTHER"
    play, loop_roll = combo.findData("play"), combo.findData("auto_loop_roll_specific_length")
    assert combo.findText("TRANSPORT") < play < combo.findText("HOT CUES") < combo.findText("LOOPS") < loop_roll
    assert combo.itemData(play, gui.Qt.ItemDataRole.ToolTipRole) == "play"
    assert combo.findData(None) == 0  # "No function" first


def test_a_catalog_template_has_shift_the_jogs_and_the_documented_faders():
    """SHIFT was left out as a SHIFT variant; jogs and faders are outside the catalog but documented."""
    from djmidi.atelier.surface_from_catalog import surface_from_controller
    from djmidi.gui.surface_designer import photo_box

    xz = surface_from_controller("XDJ-XZ", "XZ", positions=photo_box("XDJ-XZ"))
    by_name = {}
    for control in xz.controls:
        by_name.setdefault(control.name, []).append(control)
    assert "SHIFT" in by_name
    jogs = by_name["Jog wheel"]
    assert {(j.kind, j.channel, j.number) for j in jogs} == {("jog", 1, 33), ("jog", 2, 33)}
    assert by_name["CROSSFADER"][0].kind == "crossfader" and by_name["CROSSFADER"][0].channel == 5
    assert {c.channel for c in by_name["TEMPO"]} == {1, 2} and by_name["TEMPO"][0].kind == "fader"
    assert "TEMPO (fine)" not in by_name
    inpulse = surface_from_controller("Hercules DJControl Inpulse 500", "I", positions=photo_box("Hercules DJControl Inpulse 500"))
    assert {(c.channel, c.number) for c in inpulse.controls if c.kind == "jog"} == {(2, 9), (3, 9)}


def test_one_deck_per_column_of_a_pad_grid_hot_cues_again_in_each_column():
    """The CMD LC-1 case: 8 columns of pads, each column a deck (deck 1 again after 4)."""
    surface = model.Surface("LC-1")
    panel = surface.add_panel(8, 2, "Pads")
    pads = [surface.add("pad", column, row, panel=panel.id) for row in range(2) for column in range(8)]
    pads[0].set_function("normal", 3, model.Function("play"))  # an old deck: cleared, one message plays one deck
    model.assign_function(pads, [p.id for p in surface.panels], "normal", 1, "cue_point", 0, model.DECK_PER_COLUMN)
    at = surface.at
    assert at(0, 0, panel.id).functions == {"normal/1": model.Function("cue_point", 0)}
    assert at(0, 1, panel.id).function("normal", 1) == model.Function("cue_point", 1)
    assert at(1, 1, panel.id).functions == {"normal/2": model.Function("cue_point", 1)}
    assert at(3, 0, panel.id).function("normal", 4) == model.Function("cue_point", 0)
    assert at(4, 0, panel.id).function("normal", 1) == model.Function("cue_point", 0)  # column 5: deck 1 again
    model.assign_function(pads, [panel.id], "normal", 1, "play", 0, model.DECK_PER_ROW)
    assert at(5, 1, panel.id).functions == {"normal/2": model.Function("play")}


def test_the_designer_offers_one_deck_per_column_when_pads_are_selected(tmp_path):
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    designer.new_surface("pad_controller")
    designer.ask_matrix_size = lambda: (4, 2, "Grid")
    panel = designer.add_custom_matrix()
    pads = [designer.surface.add("pad", c, r, panel=panel.id) for r in range(2) for c in range(4)]
    designer.canvas.set_surface(designer.surface)
    designer.canvas.select(pads[0])
    assert designer.deck_spread.isHidden()  # one pad: no question about decks
    designer.canvas.select_many(pads)
    assert not designer.deck_spread.isHidden()
    designer.deck_spread.setCurrentIndex(designer.deck_spread.findData(model.DECK_PER_COLUMN))
    designer.function_combo.setCurrentIndex(designer.function_combo.findData("cue_point"))
    designer._set_function()
    assert pads[2].function("normal", 3) == model.Function("cue_point", 0)
    assert pads[6].function("normal", 3) == model.Function("cue_point", 1) and pads[6].function("normal", 1) is None
    assert not any(pad in designer.surface.without_function() for pad in pads)  # deck 3 only is still a function


def test_the_sends_line_is_never_cut_in_the_settings(tmp_path):
    from djmidi.atelier.surface_from_catalog import surface_from_controller
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    surface = surface_from_controller("Behringer CMD LC-1", "LC-1", positions=gui.photo_box("Behringer CMD LC-1"))
    designer.canvas.set_surface(surface)
    designer.canvas.select(min((c for c in surface.controls if c.kind == "encoder"), key=lambda c: c.number))
    designer.resize(1400, 900)
    designer.show()
    gui.QApplication.processEvents()
    summary = designer.midi_summary
    assert summary.text() == "Control Change 16 on channel 8" and not summary.isHidden()
    assert summary.width() >= summary.fontMetrics().horizontalAdvance(summary.text())  # on one line, whole
    designer.close()


def test_a_fader_can_send_pitch_bend_and_the_studio_4a_pitch_faders_do():
    """Issue #442: Pitch Bend has no number (kept as 0), one per channel."""
    surface = model.Surface("T")
    fader = surface.add("fader", 0, 0)
    surface.learn(fader, model.PITCH_BEND, 2, 55)
    assert fader.message() == (model.PITCH_BEND, 2, 0)
    assert surface.next_number(model.PITCH_BEND, 2) == 0
    again = model.Surface.from_json(surface.to_json())
    assert again.controls[0].message() == (model.PITCH_BEND, 2, 0)
    added = surface.add_touched(model.PITCH_BEND, 3, 0)
    assert added is not None and added.kind == "fader" and added.event_type == model.PITCH_BEND
    # From the catalog: the CMD Studio 4a's two pitch faders, decks 1-2.
    from djmidi.atelier.surface_from_catalog import surface_from_controller

    studio = surface_from_controller("Behringer CMD Studio 4a", "Studio")
    pitch = sorted(c.message() for c in studio.controls if c.event_type == model.PITCH_BEND)
    assert pitch == [(model.PITCH_BEND, 1, 0), (model.PITCH_BEND, 2, 0)]
    assert {c.kind for c in studio.controls if c.event_type == model.PITCH_BEND} == {"fader"}


def test_the_designer_hears_pitch_bend(tmp_path):
    from djmidi.gui import surface_designer as gui

    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    designer.show()
    canvas = designer.canvas
    fader = canvas.add("fader")
    canvas.select(fader)
    designer.listen = lambda: True
    designer.learn_button.setChecked(True)
    assert designer.feed_event(_event(model.PITCH_BEND, 1, 0, 8192))
    assert fader.message() == (model.PITCH_BEND, 1, 0)
    assert "Pitch Bend, channel 1" in designer.touch_label.text()
    assert designer.message_combo.currentData() == model.PITCH_BEND and not designer.number_spin.isEnabled()
    assert "Pitch Bend on channel 1" in designer.midi_summary.text()
