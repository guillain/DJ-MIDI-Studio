"""A pad matrix played as a sampler: steps switched by the pads, a light running along them in time."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from djmidi import pad_sounds, sampler, step_sampler
from djmidi.atelier import surface as model
from djmidi.midi_io import MidiEvent
from djmidi.sampler import PadSound


def _grid(columns=4, rows=8, controller="", direction=model.DOWN):
    """A CMD LC-1-like grid: 4 pads across, 8 down, its steps turned to run down; the first pad of each
    column carries a sound."""
    surface = model.Surface("Lc1")
    surface.controller = controller
    panel = surface.panels[0]
    panel.columns, panel.rows = columns, rows
    for row in range(rows):
        for column in range(columns):
            surface.add("pad", column, row)
    for column in range(columns):
        surface.at(column, 0).sound = PadSound(f"sound{column}.wav", sampler.LOOP)
    panel.sampler = model.StepGrid(direction=direction)
    return surface, panel


def test_each_row_is_a_sound_unless_the_steps_are_turned():
    _surface, panel = _grid(direction="")
    assert step_sampler.direction(panel) == model.ACROSS  # one sample per row, steps left to right
    assert (step_sampler.lane_count(panel), step_sampler.step_count(panel)) == (8, 4)
    assert step_sampler.per_beat(panel) == 1  # 4 steps = a bar of beats
    panel.sampler.direction = model.DOWN
    assert step_sampler.direction(panel) == model.DOWN
    assert (step_sampler.lane_count(panel), step_sampler.step_count(panel)) == (4, 8)
    assert step_sampler.per_beat(panel) == 2 and step_sampler.bars(panel) == 1  # 8 eighths = a bar
    assert step_sampler.cell(panel, 1, 5) == (1, 5)
    panel.sampler.direction = model.ACROSS
    assert (step_sampler.lane_count(panel), step_sampler.step_count(panel)) == (8, 4)
    assert step_sampler.cell(panel, 1, 3) == (3, 1) and step_sampler.lane_and_step(panel, 3, 1) == (1, 3)
    panel.sampler.per_beat = 4
    assert step_sampler.per_beat(panel) == 4


def test_the_step_follows_the_beat_from_the_bar_s_one():
    assert [step_sampler.step_at(b, 8, 2) for b in (0, 0.49, 0.5, 3.99, 4.0, 5.2)] == [0, 0, 1, 7, 0, 2]


def test_a_step_plays_the_sounds_of_the_lanes_switched_on_once_each():
    surface, panel = _grid()
    assert step_sampler.toggle(panel, 0, 0) and step_sampler.toggle(panel, 2, 0) and step_sampler.toggle(panel, 1, 1)
    assert not step_sampler.toggle(panel, 2, 0)  # pressed again: off
    player = step_sampler.StepPlayer(surface, panel)
    hits = player.advance(0.0)
    assert [(h.sound.path, h.sound.mode) for h in hits] == [("sound0.wav", sampler.ONE_SHOT)]  # a hit, not a loop
    assert hits[0].key == ("Lc1", surface.at(0, 0).name, "sound0.wav")  # the pad's knobs turn it
    assert player.advance(0.2) is None  # still on that step
    assert [h.sound.path for h in player.advance(0.5)] == ["sound1.wav"]
    assert player.advance(1.0) == []  # a step with nothing on
    assert player.advance(3.6) == [] and player.step == 7  # a jump plays the step it lands on only


def test_a_lane_without_a_sound_stays_silent_and_a_cell_outside_never_switches():
    surface, panel = _grid()
    surface.at(3, 0).sound = None
    step_sampler.toggle(panel, 3, 0)
    assert step_sampler.StepPlayer(surface, panel).hits(0) == []
    assert not step_sampler.toggle(panel, 9, 0)
    assert step_sampler.StepPlayer(surface, panel).lane_hit(3, 4) is None
    assert step_sampler.StepPlayer(surface, panel).lane_hit(0, 4).sound.path == "sound0.wav"


def test_the_grid_is_saved_with_the_surface_and_shrinks_with_its_matrix(tmp_path):
    surface, panel = _grid()
    panel.sampler.on = {(0, 0), (3, 7)}
    panel.sampler.per_beat, panel.sampler.start_stop = 3, "Shift"
    model.save(surface, tmp_path)
    loaded = model.load_all(tmp_path)[0].panels[0]
    assert loaded.sampler == model.StepGrid({(0, 0), (3, 7)}, 3, model.DOWN, "Shift")
    assert model.Panel.from_json({"id": "m", "sampler": {"on": [[1, "x"]], "per_beat": 7, "direction": "sideways"}}).sampler == model.StepGrid()
    assert model.Panel.from_json({"id": "m"}).sampler is None
    for control in [c for c in surface.controls if c.row == 7]:
        surface.remove(control)
    assert surface.resize_panel(panel.id, 4, 7) and panel.sampler.on == {(0, 0)}
    copy = surface.duplicate_panel(panel.id)
    assert copy.sampler.on == {(0, 0)} and copy.sampler is not panel.sampler and copy.sampler.start_stop == ""
    assert copy.sampler.direction == model.DOWN


def test_a_sampler_s_pads_switch_steps_instead_of_playing_their_sound():
    surface, panel = _grid()
    pad = surface.at(0, 0)
    assert pad_sounds.PadSoundMap([surface]).match(*pad.message()) == []
    presses = step_sampler.StepPressMap([surface])
    assert presses.match(*pad.message()) == [step_sampler.StepPress("Lc1", panel.id, "", (0, 0))]
    panel.sampler = None
    assert pad_sounds.PadSoundMap([surface]).match(*pad.message())
    assert not step_sampler.StepPressMap([surface])


def test_a_button_outside_the_matrix_starts_and_stops_it():
    surface, panel = _grid()
    other = surface.add_panel(2, 1)
    button = surface.add("button", 0, 0, panel=other.id)
    panel.sampler.start_stop = button.name
    found = step_sampler.StepPressMap([surface]).match(*button.message())
    assert found == [step_sampler.StepPress("Lc1", panel.id, "", None)]
    surface.controller = "Behringer CMD LC-1"
    presses = step_sampler.StepPressMap([surface])
    assert presses.match(*button.message(), port_controller="DDJ-XP2") == []


def _led(feature_id, on=127, off=0):
    return SimpleNamespace(id=feature_id, led=SimpleNamespace(on_value=on, off_value=off))


def test_the_pads_show_steps_on_and_the_light_running_along():
    surface, panel = _grid(columns=2, rows=4)
    panel.sampler.on = {(0, 0), (1, 1)}
    surface.at(0, 0).light, surface.at(0, 0).colour = 3, "#9147d9"  # violet on the LC-1
    surface.at(1, 1).pressed_light = 1

    def feature_of(control):
        return _led(control.name, on=0, off=127)  # the LC-1 lights at 0, goes out at 127

    def lights(step):
        return {(c.feature.id): c.value for c in step_sampler.step_lights(surface, panel, step, feature_of)}

    names = {(c.column, c.row): c.name for c in surface.controls}
    at_rest = lights(None)
    assert at_rest[names[0, 0]] == 3 and at_rest[names[1, 1]] == 0 and at_rest[names[0, 2]] == 127
    running = lights(2)  # the light on the third row: both pads of that row lit
    assert running[names[0, 2]] == 0 and running[names[1, 2]] == 0
    on_its_step = lights(1)
    assert on_its_step[names[1, 1]] == 1  # its colour when pressed
    assert lights(0)[names[0, 0]] == 0  # violet step reached: lit as pressed (on value)
    surface.at(1, 1).pressed_light = None
    assert lights(1)[names[1, 1]] == 127  # would look the same: goes out for that step, so the light is seen


def test_only_the_leds_that_changed_are_sent():
    board = step_sampler.LightBoard()
    a, b = _led("a"), _led("b")
    first = [pad_sounds.LightChange(a, 1, ""), pad_sounds.LightChange(b, 0, "")]
    assert len(board.changes(first)) == 2
    assert [c.feature.id for c in board.changes([pad_sounds.LightChange(a, 1, ""), pad_sounds.LightChange(b, 5, "")])] == ["b"]
    board.forget()
    assert len(board.changes(first)) == 2


# --- the runner (GUI side) ---------------------------------------------------------------------


class _Output:
    def __init__(self):
        self.pressed = []

    def press(self, key, sound):
        self.pressed.append(sound.path)


class _Lighter:
    def __init__(self):
        self.sent = []

    def port_for(self, _controller):
        return None

    def light(self, feature, value, colour=None, send=None):
        self.sent.append((feature.id, value))
        return False


def test_the_runner_plays_each_step_on_the_app_s_beat():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    surface, panel = _grid()
    panel.sampler.on = {(0, 0), (1, 1)}
    beat = [0.0]
    output = _Output()
    runner = StepSamplerRunner(output, _Lighter(), load=lambda: [surface], tempo=lambda: (128.0, beat[0]))
    steps = []
    runner.stepped.connect(lambda s, p, step: steps.append(step))
    assert runner.start(surface, panel.id) and runner.running("Lc1", panel.id)
    assert output.pressed == ["sound0.wav"] and steps == [0]
    beat[0] = 0.5
    runner._tick()
    assert output.pressed == ["sound0.wav", "sound1.wav"] and runner.step_of("Lc1", panel.id) == 1
    assert runner.beat() == (128.0, 0.5, True)
    runner.stop("Lc1", panel.id)
    assert not runner.running() and steps[-1] == -1
    runner.close()


def test_the_runner_keeps_its_own_tempo_without_a_master_and_starts_on_the_one():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    surface, panel = _grid()
    panel.sampler.on = {(0, 0)}
    clock = [100.0]
    output = _Output()
    runner = StepSamplerRunner(output, _Lighter(), load=lambda: [surface], now=lambda: clock[0])
    runner.set_tempo(120.0)  # a beat = 0.5 s, a step (eighth) = 0.25 s
    runner.start(surface, panel.id)
    assert output.pressed == ["sound0.wav"]
    clock[0] += 0.26
    runner._tick()
    assert runner.step_of("Lc1", panel.id) == 1 and runner.beat()[2] is False
    clock[0] += 1.75  # back on the bar's 1
    runner._tick()
    assert output.pressed == ["sound0.wav", "sound0.wav"]
    runner.close()


def test_the_runner_stops_a_matrix_that_is_no_longer_a_sampler():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    surface, panel = _grid()
    surfaces = [surface]
    runner = StepSamplerRunner(_Output(), _Lighter(), load=lambda: surfaces, tempo=lambda: (120.0, 0.0))
    runner.start(surface, panel.id)
    panel.sampler = None
    runner.reload()
    assert not runner.running()
    runner.close()


# --- in the app ------------------------------------------------------------------------------


def test_designer_makes_a_matrix_a_sampler_and_a_live_press_switches_its_step(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface, panel = _grid()
    panel.sampler = None
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    panel = designer.surface.panels[0]
    designer.canvas.select_panel(panel)
    assert not designer.sampler_shown
    designer.sampler_check.setChecked(True)
    assert panel.sampler is not None and designer.sampler_shown
    assert "8 sounds × 4 steps" in designer.sampler_hint.text()  # one sample per row
    assert "7 without a sound yet" in designer.sampler_hint.text()  # the sounds of this grid sit in row 1
    designer.sampler_direction.setCurrentIndex(designer.sampler_direction.findData(model.DOWN))
    assert panel.sampler.direction == model.DOWN and "4 sounds × 8 steps" in designer.sampler_hint.text()
    played = []
    monkeypatch.setattr(window.sampler_output, "press", lambda key, sound: played.append(sound.path) or None)
    pad = designer.surface.at(2, 3)
    press = MidiEvent("in", str(pad.channel), "Note On", str(pad.number), "127", 0.0, "")
    window._on_live_midi_event(press)
    assert designer.surface.panels[0].sampler.on == {(2, 3)}
    assert played == ["sound2.wav"]  # switched on while stopped: heard once
    assert model.load_all(designer.directory())[0].panels[0].sampler.on == {(2, 3)}  # saved
    window._on_live_midi_event(MidiEvent("in", str(pad.channel), "Note On", str(pad.number), "0", 0.0, ""))
    assert designer.surface.panels[0].sampler.on == {(2, 3)}  # the release does nothing
    window._on_live_midi_event(press)
    assert designer.surface.panels[0].sampler.on == set() and played == ["sound2.wav"]
    assert designer.undo() and designer.surface.panels[0].sampler.on == {(2, 3)}
    window.close()


def test_designer_play_runs_the_light_and_the_board_shows_its_step(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface, panel = _grid()
    panel.sampler.on = {(0, 0)}
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    designer.canvas.select_panel(designer.surface.panels[0])
    monkeypatch.setattr(window.sampler_output, "press", lambda key, sound: None)
    window.step_sampler.tempo = lambda: (120.0, 0.0)
    assert designer.toggle_sampler()
    assert designer.sampler_play.text() == designer.tr("Stop")
    assert designer.canvas.steps_now == {designer.surface.panels[0].id: 0}
    designer.canvas.grab()  # paints the steps and the light
    window.stop_pad_sounds()  # the ♪ Stop lamp stops the samplers too
    assert not window.step_sampler.running() and designer.canvas.steps_now == {}
    window.close()


# --- live loops: hits recorded on the nearest step ---------------------------------------------


def test_a_hit_goes_on_the_nearest_step_and_never_sounds_twice():
    assert [step_sampler.nearest_step(b, 8, 2) for b in (0.2, 0.3, 0.74, 0.76, 3.9)] == [0, 1, 1, 2, 0]
    surface, panel = _grid()
    player = step_sampler.StepPlayer(surface, panel)
    player.advance(0.4)  # on step 0
    target, hit = player.record(0.45, 1, 6)  # any pad of the snare's column, just before step 1
    assert target == (1, 1) and hit.sound.path == "sound1.wav"
    step_sampler.toggle(panel, *target)
    assert player.advance(0.5) == []  # heard live already
    player.advance(2.0)
    assert [h.sound.path for h in player.advance(4.5)] == ["sound1.wav"]  # the next pass plays it
    target, _hit = player.record(4.6, 0, 3)  # just after the step: on it, already passed
    assert target == (0, 1)


def test_the_runner_records_only_while_rec_is_on_and_running():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    surface, panel = _grid()
    output = _Output()
    beat = [0.0]
    runner = StepSamplerRunner(output, _Lighter(), load=lambda: [surface], tempo=lambda: (120.0, beat[0]))
    assert runner.record("Lc1", panel.id, 2, 0) is None
    runner.start(surface, panel.id)
    assert runner.record("Lc1", panel.id, 2, 0) is None  # playing, not recording
    runner.set_recording("Lc1", panel.id, True)
    beat[0] = 1.05
    assert runner.record("Lc1", panel.id, 2, 7) == (2, 2) and output.pressed == ["sound2.wav"]
    runner.stop("Lc1", panel.id)
    assert not runner.recording("Lc1", panel.id)
    runner.close()


def test_rec_in_the_designer_starts_it_and_live_hits_build_the_loop(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface, panel = _grid()
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    designer.canvas.select_panel(designer.surface.panels[0])
    played = []
    monkeypatch.setattr(window.sampler_output, "press", lambda key, sound: played.append(sound.path) or None)
    beat = [0.0]
    window.step_sampler.tempo = lambda: (120.0, beat[0])
    designer.sampler_rec.setChecked(True)
    assert window.step_sampler.running(surface.name, panel.id) and window.step_sampler.recording(surface.name, panel.id)
    beat[0] = 2.0  # step 4
    pad = designer.surface.at(3, 0)
    hit = MidiEvent("in", str(pad.channel), "Note On", str(pad.number), "127", 0.0, "")
    window._on_live_midi_event(hit)
    assert designer.surface.panels[0].sampler.on == {(3, 4)} and played == ["sound3.wav"]
    window._on_live_midi_event(hit)  # again on the same step: stays on (a loop only grows while recording)
    assert designer.surface.panels[0].sampler.on == {(3, 4)}
    designer.sampler_rec.setChecked(False)
    window._on_live_midi_event(hit)  # not recording: a press switches its own step again
    assert designer.surface.panels[0].sampler.on == {(3, 4), (3, 0)}
    window.close()


def test_the_sounds_go_ahead_of_the_beat_by_the_output_s_queue_and_the_light_stays_on_it():
    from djmidi.gui.step_sampler_runner import LOOKAHEAD_S, StepSamplerRunner

    surface, panel = _grid()
    panel.sampler.on = {(0, 0), (1, 1)}
    beat = [0.0]
    output = _Output()
    runner = StepSamplerRunner(output, _Lighter(), load=lambda: [surface], tempo=lambda: (120.0, beat[0]))
    steps = []
    runner.stepped.connect(lambda s, p, step: steps.append(step))
    assert LOOKAHEAD_S == 0.03 and runner.sound_beat() == (120.0, pytest.approx(0.06))
    runner.start(surface, panel.id)
    beat[0] = 0.45  # 30 ms before the second step: its sound goes now, the light waits for the beat
    runner._tick()
    assert output.pressed == ["sound0.wav", "sound1.wav"] and steps == [0] and runner.step_of("Lc1", panel.id) == 0
    beat[0] = 0.5
    runner._tick()
    assert output.pressed == ["sound0.wav", "sound1.wav"] and steps == [0, 1]  # heard once, lit on the beat
    runner.close()


def test_swing_makes_every_second_step_late_and_live_hits_follow_it(tmp_path):
    assert [step_sampler.step_at(b, 8, 2, 66) for b in (0.0, 0.6, 0.66, 1.0, 1.6, 1.66)] == [0, 0, 1, 2, 2, 3]
    assert [step_sampler.step_at(b, 8, 2, 50) for b in (0.5, 0.6)] == [1, 1]  # straight: as before
    assert [step_sampler.nearest_step(b, 8, 2, 66) for b in (0.32, 0.34, 0.9, 3.95)] == [0, 1, 2, 0]
    assert [step_sampler.nearest_step(b, 8, 2) for b in (0.2, 0.3, 0.74, 0.76, 3.9)] == [0, 1, 1, 2, 0]
    surface, panel = _grid()
    panel.sampler.swing = 66
    panel.sampler.on = {(1, 1)}
    player = step_sampler.StepPlayer(surface, panel)
    assert player.advance(0.0) == [] and player.advance(0.6) is None  # the second step waits for 0.66
    assert [h.sound.path for h in player.advance(0.66)] == ["sound1.wav"]
    model.save(surface, tmp_path)
    assert model.load_all(tmp_path)[0].panels[0].sampler.swing == 66
    assert model.StepGrid.from_json({"swing": 70}).swing == 50 and model.StepGrid().to_json() == {"on": []}
    assert surface.duplicate_panel(panel.id).sampler.swing == 66


def test_designer_sets_the_swing():
    from djmidi.gui.surface_designer import SurfaceDesigner

    designer = SurfaceDesigner()
    surface, _panel = _grid()
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    designer.canvas.select_panel(designer.surface.panels[0])
    assert designer.sampler_swing.currentData() == 50
    designer.sampler_swing.setCurrentIndex(designer.sampler_swing.findData(66))
    assert designer.surface.panels[0].sampler.swing == 66
    designer.close()


def _chart(on: int = 0, off: int = 127):
    from djmidi.atelier.features import LedOutput

    return LedOutput(channel=8, note=32, on_value=on, off_value=off, colours=((0, "red"), (1, "green"), (3, "violet")))


def test_a_grid_offers_the_colours_every_pad_has_in_its_chart():
    from djmidi.atelier.features import LedOutput

    one, other = _chart(), LedOutput(channel=8, note=33, colours=((0, "red"), (1, "green")))
    assert step_sampler.grid_palette([one, other]) == ["red", "green"]
    assert step_sampler.grid_palette([]) == []


def test_a_fresh_sampler_shows_its_steps_apart_from_the_running_light():
    # steps in the first colour that is not the usual lit one, the light as usually lit
    assert step_sampler.default_colours(_chart()) == ("green", "red")
    from djmidi.atelier.features import LedOutput

    assert step_sampler.default_colours(LedOutput(channel=1, note=1)) == ("", "")  # no chart: lit as usual


def _record_lc1_grid_chart():
    from djmidi.atelier.led_data import LedRecord, save_led_record

    for note in range(32, 64):
        row, column = divmod(note - 32, 4)
        feature = f"grid.row-{row + 1}-button-{column + 1}@8"
        save_led_record("Behringer CMD LC-1", LedRecord(feature, 8, note, 0, 127, {0: "red", 1: "green", 3: "violet"}))


def test_the_sampler_button_colours_the_lc1_grid_from_its_recorded_chart():
    from djmidi import catalog
    from djmidi.gui.surface_designer import SurfaceDesigner

    if "Behringer CMD LC-1" not in catalog.CONTROLLER_NAMES:
        pytest.skip("no CMD LC-1 in the catalog")
    _record_lc1_grid_chart()
    designer = SurfaceDesigner()
    panel = designer.open_sampler("Behringer CMD LC-1")
    pads = list(designer.surface.controls_of(panel.id))
    assert {(p.light, p.pressed_light) for p in pads} == {(1, 0)}  # steps green, the running light red
    assert designer.sampler_step_colour.currentText() == "green"
    assert designer.sampler_light_colour.currentText() == "red"
    panel.sampler.on = {(0, 0)}
    lights = step_sampler.step_lights(designer.surface, panel, 0, designer.feature_of)
    values = {light.feature.input.number: light.value for light in lights}
    assert (values[32], values[33], values[36]) == (0, 127, 0)  # the light over a step, off, the light alone
    assert step_sampler.step_lights(designer.surface, panel, 1, designer.feature_of)[0].value == 1  # a step on
    designer.sampler_step_colour.setCurrentIndex(designer.sampler_step_colour.findText("violet"))
    designer.sampler_step_colour.activated.emit(designer.sampler_step_colour.currentIndex())
    assert {p.light for p in designer.surface.controls_of(panel.id)} == {3}
    designer.close()


def test_pads_coloured_one_by_one_are_kept_until_a_colour_is_picked_for_all():
    from djmidi import catalog
    from djmidi.gui.surface_designer import SurfaceDesigner

    if "Behringer CMD LC-1" not in catalog.CONTROLLER_NAMES:
        pytest.skip("no CMD LC-1 in the catalog")
    _record_lc1_grid_chart()
    designer = SurfaceDesigner()
    panel = designer.open_sampler("Behringer CMD LC-1")
    pads = list(designer.surface.controls_of(panel.id))
    pads[0].colour, pads[0].light = "#9147d9", 3  # one pad drawn violet by hand
    designer.canvas.select_panel(panel)
    designer._show_sampler_colours(panel)
    assert designer.sampler_step_colour.currentText() == "As drawn on each pad"
    designer._set_sampler_colours(panel)  # the light list changed, the steps kept
    assert pads[0].light == 3 and pads[1].light == 1
    designer.close()


def test_a_sampler_keeps_four_patterns_and_the_playing_one_is_its_steps():
    grid = model.StepGrid(on={(0, 0)})
    assert step_sampler.copy_pattern(grid, 1) and step_sampler.switch_pattern(grid, 1)
    grid.on.add((1, 0))  # a variation
    assert (grid.pattern, grid.on, grid.patterns) == (1, {(0, 0), (1, 0)}, {0: {(0, 0)}})
    back = model.StepGrid.from_json(grid.to_json())
    assert (back.pattern, back.on, back.patterns) == (1, {(0, 0), (1, 0)}, {0: {(0, 0)}})
    assert not step_sampler.switch_pattern(grid, 1) and not step_sampler.switch_pattern(grid, model.PATTERNS)
    assert model.StepGrid.from_json({"on": [], "pattern": 9, "patterns": {"x": [[0, 0]]}}).pattern == 0


def test_the_next_pattern_button_never_lands_on_an_empty_pattern():
    grid = model.StepGrid(on={(0, 0)})
    assert step_sampler.next_pattern(grid) == 0  # alone: stays
    grid.patterns[2] = {(1, 1)}
    assert step_sampler.next_pattern(grid) == 2  # pattern 2 (index 1) is empty: skipped
    step_sampler.switch_pattern(grid, 2)
    assert step_sampler.next_pattern(grid) == 0  # back to the first


def test_a_pattern_asked_for_while_playing_starts_on_the_next_pass():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    surface, panel = _grid()  # 8 steps of eighths: a pass = 4 beats
    panel.sampler.on = {(0, 0)}
    panel.sampler.patterns[1] = {(1, 0)}
    beat = [0.0]
    output = _Output()
    runner = StepSamplerRunner(output, _Lighter(), load=lambda: [surface], tempo=lambda: (120.0, beat[0]))
    runner.lookahead = 0.0
    switched = []
    runner.patternSwitched.connect(lambda s, p, i: switched.append(i))
    runner.start(surface, panel.id)
    assert output.pressed == ["sound0.wav"]
    assert runner.queue_pattern("Lc1", panel.id, 1) and runner.queued_pattern("Lc1", panel.id) == 1
    for at in (0.5, 1.0, 3.5):
        beat[0] = at
        runner._tick()
    assert panel.sampler.pattern == 0 and switched == []  # the pass goes on with its pattern
    beat[0] = 4.0
    runner._tick()
    assert panel.sampler.pattern == 1 and switched == [1] and output.pressed[-1] == "sound1.wav"
    assert runner.queued_pattern("Lc1", panel.id) is None
    assert not runner.queue_pattern("Other", panel.id, 0)  # not running: the caller switches at once
    runner.close()


def test_the_designer_makes_a_variation_and_a_controller_button_moves_to_it(monkeypatch):
    from djmidi.gui.surface_designer import SurfaceDesigner

    designer = SurfaceDesigner()
    designer.new_surface()
    surface = designer.surface
    panel = surface.panels[0]
    panel.columns, panel.rows = 4, 2
    for row in range(2):
        for column in range(4):
            surface.add("pad", column, row)
    button = surface.add("button", 0, 0, panel=surface.add_panel(1, 1, "Buttons").id)
    surface.name = surface.name or "Grid"
    panel.sampler = model.StepGrid(on={(0, 0)}, next_with=button.name)
    designer.canvas.select_panel(panel)
    designer._show_sampler(panel)
    assert [b.text() for b in designer.pattern_buttons] == ["1", "2 +", "3 +", "4 +"]
    designer.pattern_buttons[1].click()  # an empty one: a copy of pattern 1, playing now (stopped)
    assert panel.sampler.pattern == 1 and panel.sampler.on == {(0, 0)}
    panel.sampler.on.add((1, 0))
    assert [b.text() for b in designer.pattern_buttons][:2] == ["1", "2"] and designer.pattern_buttons[1].isChecked()
    designer.next_pattern(surface.name, panel.id)
    assert panel.sampler.pattern == 0 and panel.sampler.on == {(0, 0)}
    presses = step_sampler.StepPressMap([surface]).match("Note On", button.channel, button.number)
    assert [p.next_pattern for p in presses] == [True]
    designer.close()


def test_an_accented_step_stands_out_and_follows_its_pattern():
    surface, panel = _grid()
    grid = panel.sampler
    step_sampler.toggle(panel, 0, 0)
    step_sampler.toggle(panel, 0, 1)
    player = step_sampler.StepPlayer(surface, panel)
    assert [h.sound.volume for h in player.hits(0) + player.hits(1)] == [100, 100]  # no accent: as before
    assert step_sampler.toggle(panel, 0, 1, accent=True) and grid.accents == {(0, 1)}
    assert [h.sound.volume for h in player.hits(0)] == [70] and [h.sound.volume for h in player.hits(1)] == [100]
    assert step_sampler.toggle(panel, 1, 3, accent=True) and (1, 3) in grid.on  # off → on, accented
    step_sampler.toggle(panel, 0, 1, accent=True)
    assert grid.accents == {(1, 3)} and (0, 1) in grid.on  # the accent off, the step stays
    step_sampler.toggle(panel, 1, 3)
    assert (1, 3) not in grid.on and not grid.accents  # switched off: its accent goes with it
    step_sampler.toggle(panel, 0, 1, accent=True)
    step_sampler.copy_pattern(grid, 1)
    step_sampler.switch_pattern(grid, 1)
    assert grid.accents == {(0, 1)}
    grid.accents.clear()
    step_sampler.switch_pattern(grid, 0)
    assert grid.accents == {(0, 1)}
    back = model.StepGrid.from_json(grid.to_json())
    assert (back.accents, back.pattern_accents) == ({(0, 1)}, {})  # pattern 2 has none


def test_the_accent_button_makes_a_controller_press_accent_its_step():
    from djmidi.gui.surface_designer import SurfaceDesigner

    designer = SurfaceDesigner()
    designer.new_surface()
    surface = designer.surface
    panel = surface.panels[0]
    panel.columns, panel.rows = 4, 1
    for column in range(4):
        surface.add("pad", column, 0)
    panel.sampler = model.StepGrid()
    designer.canvas.select_panel(panel)
    designer.toggle_step(surface.name, panel.id, 0, 0)
    assert panel.sampler.on == {(0, 0)} and not panel.sampler.accents
    designer.sampler_accent.setChecked(True)
    assert "Accent is down" in designer.sampler_hint.text()
    designer.toggle_step(surface.name, panel.id, 0, 0)
    assert panel.sampler.accents == {(0, 0)}
    designer.sampler_clear.click()
    assert not panel.sampler.on and not panel.sampler.accents
    designer.close()


def _with_mute_buttons(surface, panel, count):
    """A row of `count` buttons in their own matrix, beside the sampler."""
    buttons = surface.add_panel(count, 1, "Mutes")
    for column in range(count):
        surface.add("button", column, 0, panel=buttons.id)
    panel.sampler.mute_with = buttons.id
    return buttons, [surface.at(column, 0, buttons.id) for column in range(count)]


def test_a_muted_sound_stays_silent_its_steps_kept_and_saved():
    surface, panel = _grid()
    panel.sampler.on = {(0, 0), (1, 0), (1, 3)}
    player = step_sampler.StepPlayer(surface, panel)
    assert step_sampler.toggle_mute(panel, 1)
    assert [h.sound.path for h in player.hits(0)] == ["sound0.wav"]  # column 2's sound muted
    assert player.hits(3) == [] and (1, 3) in panel.sampler.on  # its steps kept
    assert player.lane_hit(1, 5) is None and player.record(0.0, 1, 2)[1] is None  # its pads silent too
    assert not step_sampler.toggle_mute(panel, 9) and panel.sampler.muted == {1}  # no such lane
    back = model.StepGrid.from_json(panel.sampler.to_json())
    assert back.muted == {1}
    assert not step_sampler.toggle_mute(panel, 1)
    assert [h.sound.path for h in player.hits(3)] == ["sound1.wav"]  # back
    assert "muted" not in panel.sampler.to_json()
    assert model.StepGrid.from_json({"on": [], "muted": [1, "x", True, -2]}).muted == {1}


def test_a_muted_lane_goes_dark_and_the_mute_buttons_show_which_sounds_play():
    surface, panel = _grid(columns=2, rows=4)
    panel.sampler.on = {(0, 0), (1, 0)}
    _buttons, mutes = _with_mute_buttons(surface, panel, 3)
    assert step_sampler.mute_buttons(surface, panel) == mutes[:2]  # one button per sound (2 columns)

    def feature_of(control):
        return _led(control.name, on=0, off=127)

    def lights():
        return {c.feature.id: c.value for c in step_sampler.step_lights(surface, panel, None, feature_of)}

    assert [lights()[m.name] for m in mutes[:2]] == [0, 0] and mutes[2].name not in lights()
    step_sampler.toggle_mute(panel, 1)
    shown = lights()
    assert shown[surface.at(1, 0).name] == 127 and shown[surface.at(0, 0).name] == 0  # its step out, kept
    assert [shown[m.name] for m in mutes[:2]] == [0, 127]


def test_a_mute_button_pressed_on_the_controller_mutes_its_sound():
    surface, panel = _grid()
    _buttons, mutes = _with_mute_buttons(surface, panel, 4)
    presses = step_sampler.StepPressMap([surface]).match("Note On", *mutes[2].message()[1:])
    assert [(p.cell, p.mute_lane) for p in presses] == [(None, 2)]


def test_the_designer_s_sound_chips_mute_and_bring_back_each_sound():
    from djmidi.gui.surface_designer import SurfaceDesigner

    designer = SurfaceDesigner()
    designer.new_surface()
    surface = designer.surface
    panel = surface.panels[0]
    panel.columns, panel.rows = 4, 2
    for row in range(2):
        for column in range(4):
            surface.add("pad", column, row)
    surface.at(0, 0).sound = PadSound("Kick 909.wav", sampler.ONE_SHOT)
    surface.at(0, 1).sound = PadSound("A very long snare name.wav", sampler.ONE_SHOT)
    panel.sampler = model.StepGrid()
    buttons, _mutes = _with_mute_buttons(surface, panel, 2)
    designer.canvas.select_panel(panel)
    assert [b.text() for b in designer.sound_buttons] == ["1 · Kick 909", "2 · A very long s…"]
    assert all(b.isChecked() for b in designer.sound_buttons)
    designer.sound_buttons[0].click()
    assert panel.sampler.muted == {0} and not designer.sound_buttons[0].isChecked()
    assert designer.sound_buttons[0].text() == "1 · Kick 909 (muted)"
    assert "click to bring it back" in designer.sound_buttons[0].toolTip()
    designer.mute_lane(surface.name, panel.id, 0)  # as its controller button does
    assert not panel.sampler.muted and designer.sound_buttons[0].isChecked()
    assert designer.sampler_mute_with.currentData() == buttons.id
    designer.sampler_mute_with.setCurrentIndex(0)
    designer.sampler_mute_with.activated.emit(0)
    assert panel.sampler.mute_with == ""
    designer.close()


def test_a_roll_repeats_the_last_steps_and_lets_go_back_in_time():
    surface, panel = _grid(columns=8, rows=1, direction="")  # one sound, 8 steps, 2 a beat
    panel.sampler.on = {(0, 0), (1, 0), (3, 0)}
    player = step_sampler.StepPlayer(surface, panel)
    player.advance(0.0)
    player.advance(0.5)  # step 1
    player.start_roll()  # a beat = 2 steps from step 1
    assert player.rolling == (1, 2)
    heard = []
    for beat in (1.0, 1.5, 2.0, 2.5):  # the time's steps 2..5
        hits = player.advance(beat)
        heard.append((player.shown(player.step), len(hits)))
    assert heard == [(2, 0), (1, 1), (2, 0), (1, 1)]  # 2 1 2 1 instead of 2 3 4 5 (step 1 is on)
    assert [h.sound.path for h in player.hits(player.shown(3))] == ["sound0.wav"]  # time step 3 plays step 1
    player.end_roll()
    assert player.shown(player.step) == 5 and player.advance(3.0) == []  # back where the time is: step 6
    panel.sampler.roll = 8
    player.start_roll()
    assert player.rolling == (6, 4)
    back = model.StepGrid.from_json({"on": [], "roll": 8, "roll_with": "Shift"})
    assert (back.roll, back.roll_with) == (8, "Shift")
    assert model.StepGrid.from_json({"on": [], "roll": 5}).roll == 4


def test_a_roll_button_answers_its_press_and_its_release():
    surface, panel = _grid()
    buttons = surface.add_panel(1, 1, "Roll")
    button = surface.add("button", 0, 0, panel=buttons.id)
    panel.sampler.roll_with = button.name
    presses = step_sampler.StepPressMap([surface]).match("Note On", *button.message()[1:])
    assert [(p.roll, p.cell) for p in presses] == [(True, None)]


def test_the_designer_s_roll_chip_rolls_while_held(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface = model.Surface("Lc1")
    surface.panels[0].columns, surface.panels[0].rows = 4, 1
    for column in range(4):
        surface.add("pad", column, 0)
    surface.panels[0].sampler = model.StepGrid()
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    panel = designer.surface.panels[0]
    designer.canvas.select_panel(panel)
    assert not designer.sampler_roll.isEnabled()  # nothing to roll while it is stopped
    monkeypatch.setattr(window.sampler_output, "wake", lambda: None)
    designer.sampler_play.click()
    assert designer.sampler_roll.isEnabled()
    designer.sampler_roll.pressed.emit()
    assert window.step_sampler.rolling(surface.name, panel.id)
    assert designer.sampler_roll.text() == "Rolling…"
    designer.sampler_roll.released.emit()
    assert not window.step_sampler.rolling(surface.name, panel.id) and designer.sampler_roll.text() == "Roll"
    designer.sampler_roll_length.setCurrentIndex(2)
    designer.sampler_roll_length.activated.emit(2)
    assert designer.surface.panels[0].sampler.roll == 8
    window.step_sampler.stop_all()
    window.close()


def test_a_song_plays_its_patterns_one_pass_each_then_starts_again():
    surface, panel = _grid()  # 8 steps of eighths: a pass = 4 beats
    grid = panel.sampler
    grid.on = {(0, 0)}
    grid.patterns[1] = {(1, 0)}
    grid.song, grid.song_on = [0, 0, 1], True
    back = model.StepGrid.from_json(grid.to_json())
    assert (back.song, back.song_on) == ([0, 0, 1], True)
    assert model.StepGrid.from_json({"on": [], "song": [0, 7, True, 2], "song_on": True}).song == [0, 2]
    assert not model.StepGrid.from_json({"on": [], "song_on": True}).song_on  # no song: nothing to play
    player = step_sampler.StepPlayer(surface, panel)
    heard = []
    for bar in range(5):
        if bar:
            player.advance(bar * 4.0 - 0.5)  # the last step of the pass before
        hits = player.advance(bar * 4.0)
        heard.append((grid.pattern, [h.sound.path for h in hits], player.link))
    assert heard == [
        (0, ["sound0.wav"], 0), (0, ["sound0.wav"], 1), (1, ["sound1.wav"], 2), (0, ["sound0.wav"], 0), (0, ["sound0.wav"], 1)
    ]
    grid.song_on = False
    player.advance(23.5)
    player.advance(24.0)
    assert grid.pattern == 0  # off: the pattern stays


def test_a_sound_with_its_own_swing_comes_late_while_the_others_stay_straight():
    surface, panel = _grid()  # eighths: step 1 is at beat 0.5 straight
    grid = panel.sampler
    grid.on = {(0, 1), (1, 1)}
    grid.lane_swing = {1: 75}  # the second sound heavy, the sampler straight
    back = model.StepGrid.from_json(grid.to_json())
    assert back.lane_swing == {1: 75}
    assert model.StepGrid.from_json({"on": [], "lane_swing": {"1": 61, "x": 75}}).lane_swing == {}
    assert step_sampler.lane_swing(panel, 1) == 75 and step_sampler.lane_swing(panel, 0) == 50
    player = step_sampler.StepPlayer(surface, panel)
    assert player.advance(0.0) == []
    assert [h.sound.path for h in player.advance(0.5)] == ["sound0.wav"]  # straight: on time
    assert player.advance(0.6) is None
    assert [h.sound.path for h in player.advance(0.75)] == ["sound1.wav"]  # 75 %: a quarter beat later
    assert player.advance(0.8) is None  # each once


def test_the_designer_builds_a_song_and_sets_a_sound_s_swing(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface, panel = _grid()
    panel.sampler.on = {(0, 0)}
    panel.sampler.patterns[1] = {(1, 0)}
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    panel = designer.surface.panels[0]
    designer.canvas.select_panel(panel)
    assert designer.song_add_buttons[1].isEnabled() and not designer.song_add_buttons[2].isEnabled()  # pattern 3 empty
    assert not designer.song_play.isEnabled()
    for index in (0, 0, 1):
        designer.add_to_song(index)
    assert panel.sampler.song == [0, 0, 1] and designer.song_label.text() == "1 → 1 → 2"
    designer.song_play.setChecked(True)
    assert panel.sampler.song_on
    designer.remove_from_song()
    assert panel.sampler.song == [0, 0]
    assert designer.swing_sound.count() == 4
    designer.swing_sound.setCurrentIndex(2)
    designer.swing_of_sound.setCurrentIndex(designer.swing_of_sound.findData(66))
    designer.set_lane_swing()
    assert panel.sampler.lane_swing == {2: 66}
    designer.swing_of_sound.setCurrentIndex(0)  # like the sampler again
    designer.set_lane_swing()
    assert panel.sampler.lane_swing == {}


def test_a_song_button_on_the_controller_plays_the_song_and_stays_lit_while_it_does():
    surface, panel = _grid()
    grid = panel.sampler
    _buttons, (song,) = _with_mute_buttons(surface, panel, 1)
    grid.mute_with = ""
    grid.song_with = song.name
    assert model.StepGrid.from_json(grid.to_json()).song_with == song.name
    assert step_sampler.song_button(surface, panel) is song
    presses = step_sampler.StepPressMap([surface]).match("Note On", *song.message()[1:])
    assert [(p.cell, p.song) for p in presses] == [(None, True)]
    assert not step_sampler.toggle_song(grid)  # no song yet: nothing to play
    grid.song = [0, 1]
    assert step_sampler.toggle_song(grid) and grid.song_on

    def lit():
        changes = step_sampler.step_lights(surface, panel, None, lambda c: _led(c.name, on=127, off=0))
        return next(c.value for c in changes if c.feature.id == song.name)

    assert lit() == 127
    assert step_sampler.toggle_song(grid) and not grid.song_on and lit() == 0


def test_the_designer_shows_which_pass_of_the_song_plays():
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface, panel = _grid()
    panel.sampler.on = {(0, 0)}
    panel.sampler.patterns[1] = {(1, 0)}
    panel.sampler.song, panel.sampler.song_on = [0, 0, 1], True
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    panel = designer.surface.panels[0]
    designer.canvas.select_panel(panel)
    assert designer.song_label.text() == "1 → 1 → 2"  # stopped: no pass marked
    designer.step_sampler.running = lambda *_a: True
    designer.step_sampler.song_link = lambda *_a: 1
    designer._show_song_line(panel)
    assert designer.song_label.text() == "1 → [1] → 2"
