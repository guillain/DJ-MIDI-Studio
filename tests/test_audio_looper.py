"""The audio looper: what the pads and samplers play, recorded for a few bars, looped, layered."""
from __future__ import annotations

import numpy as np

from djmidi import audio_looper, sampler, step_sampler
from djmidi.atelier import surface as model
from djmidi.audio_looper import Looper
from djmidi.sampler import PadSound, Sampler


def _block(value: float, frames: int) -> np.ndarray:
    return np.full((frames, 2), value, dtype=np.float32)


def test_lengths_and_the_wait_for_the_next_bar():
    assert audio_looper.RATE == sampler.RATE
    assert audio_looper.frames_for(1, 120.0) == 96_000  # 4 beats at 120 BPM = 2 s
    assert audio_looper.frames_for(8, 10.0) == audio_looper.MAX_SECONDS * audio_looper.RATE  # cut
    assert audio_looper.frames_to_bar(4.0, 120.0) == 0
    assert audio_looper.frames_to_bar(3.0, 120.0) == 24_000  # a beat left
    assert audio_looper.frames_to_bar(5.5, 120.0) == 60_000
    assert audio_looper.bars_of_run(0.5) == 1 and audio_looper.bars_of_run(2.0) == 2 and audio_looper.bars_of_run(2.25) == 3


def test_the_first_take_waits_for_the_bar_then_plays_in_a_loop():
    looper = Looper()
    looper.record(10, wait=4)
    assert looper.state == audio_looper.WAITING and looper.active()
    assert not looper.process(_block(1.0, 4)).any()  # waiting: nothing recorded, nothing played
    assert looper.state == audio_looper.RECORDING
    looper.process(_block(0.5, 6))
    assert looper.progress() == 0.6
    out = looper.process(_block(0.25, 6))  # the take ends after 4 frames, the loop starts at once
    assert looper.state == audio_looper.PLAYING and len(looper.layers) == 1
    assert list(out[:, 0]) == [0, 0, 0, 0, 0.5, 0.5]
    out = looper.process(_block(0.0, 10))
    assert list(out[:, 0]) == [0.5, 0.5, 0.5, 0.5, 0.25, 0.25, 0.25, 0.25, 0.5, 0.5]  # round and round


def test_a_layer_records_one_turn_over_the_loop_and_can_be_undone():
    looper = Looper()
    looper.record(4)
    looper.process(_block(0.5, 4))
    looper.process(_block(0.0, 2))  # plays two frames: the layer starts mid-loop
    assert looper.layer() and looper.state == audio_looper.LAYERING
    out = looper.process(_block(0.25, 4))  # what is played over the loop; the loop is not recorded again
    assert list(out[:, 0]) == [0.5] * 4
    assert looper.state == audio_looper.PLAYING and len(looper.layers) == 2
    assert list(looper.process(_block(0.0, 4))[:, 0]) == [0.5 + 0.25] * 4
    assert looper.undo() and len(looper.layers) == 1
    assert list(looper.process(_block(0.0, 4))[:, 0]) == [0.5] * 4
    assert looper.undo() and looper.state == audio_looper.EMPTY and not looper.undo()


def test_the_one_button_records_layers_ends_and_plays_again():
    looper = Looper()
    assert looper.press(4) == audio_looper.RECORDING
    looper.process(_block(0.5, 4))
    assert looper.press(4) == audio_looper.LAYERING
    looper.process(_block(0.1, 2))
    assert looper.press(4) == audio_looper.PLAYING and len(looper.layers) == 2  # half a layer kept
    looper.stop()
    assert looper.state == audio_looper.STOPPED and not looper.active()
    assert not looper.process(_block(0.0, 4)).any()
    assert looper.press(4) == audio_looper.PLAYING and looper.position == 0
    looper.record(4, wait=2)
    assert looper.press(4) == audio_looper.EMPTY  # pressed while waiting: called off


def test_the_sampler_records_its_voices_and_plays_the_loop_on_its_output():
    player = Sampler(loader=lambda path: _block(0.5, 3))
    player.press("pad", PadSound("hit.wav", sampler.ONE_SHOT))
    player.looper.record(6)
    assert player.playing()
    first = player.render(6)
    assert list(first[:, 0]) == [0.5, 0.5, 0.5, 0, 0, 0]
    assert player.looper.state == audio_looper.PLAYING and player.playing()  # no voice left: the loop keeps it on
    again = player.render(6, channels=4, default_outputs=2)  # played on the DJ's chosen pair
    assert list(again[:, 2]) == [0.5, 0.5, 0.5, 0, 0, 0] and not again[:, 0].any()
    player.play_array("test", _block(0.9, 6))  # the Preferences beep is never recorded
    player.looper.layer()
    player.render(6)
    assert not player.looper.layers[-1].any()


def test_the_runner_starts_the_loop_on_the_next_bar_when_something_keeps_time():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    class _Output:
        def __init__(self):
            self.looper = Looper()
            self.woken = 0

        def wake(self):
            self.woken += 1

        def press(self, key, sound):
            return None

    output = _Output()
    master = [None]
    runner = StepSamplerRunner(output, None, tempo=lambda: master[0])
    changes = []
    runner.loopChanged.connect(lambda: changes.append(1))
    assert runner.record_loop(1) == audio_looper.RECORDING  # nothing keeps time: at once
    assert output.looper.length == audio_looper.frames_for(1, runner.own.tempo)
    master[0] = (120.0, 3.0)
    assert runner.record_loop(2) == audio_looper.WAITING and output.looper._wait == 24_000 - 1_440  # the queue ahead
    assert output.woken == 2 and changes == [1, 1]
    runner.close()


def test_the_loop_s_length_and_button_are_saved_with_the_sampler(tmp_path):
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    surface = model.Surface("Lc1")
    panel = surface.panels[0]
    panel.columns, panel.rows = 4, 8
    for row in range(8):
        for column in range(4):
            surface.add("pad", column, row)
    other = surface.add_panel(2, 1)
    button = surface.add("button", 0, 0, panel=other.id)
    panel.sampler = model.StepGrid(loop_with=button.name)
    runner = StepSamplerRunner(None, None)
    assert runner.loop_bars(surface, panel.id) == 1  # one run of 4 beats
    panel.sampler.loop_bars = 4
    assert runner.loop_bars(surface, panel.id) == 4 and runner.loop_bars(surface, "nope") == 1
    model.save(surface, tmp_path)
    loaded = model.load_all(tmp_path)[0].panels[0].sampler
    assert (loaded.loop_bars, loaded.loop_with) == (4, button.name)
    assert model.StepGrid.from_json({"loop_bars": 3, "loop_with": 7}) == model.StepGrid()
    found = step_sampler.StepPressMap([surface]).match(*button.message())
    assert found == [step_sampler.StepPress("Lc1", panel.id, "", None, loop=True)]
    copy = surface.duplicate_panel(panel.id)
    assert copy.sampler.loop_bars == 4 and copy.sampler.loop_with == ""
    runner.close()


def test_designer_records_a_loop_and_a_live_button_layers_it(monkeypatch):
    from djmidi.gui import main_window as main_window_module
    from djmidi.midi_io import MidiEvent

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface = model.Surface("Lc1")
    panel = surface.panels[0]
    panel.columns, panel.rows = 4, 2
    for row in range(2):
        for column in range(4):
            surface.add("pad", column, row)
    other = surface.add_panel(2, 1)
    button = surface.add("button", 0, 0, panel=other.id)
    panel.sampler = model.StepGrid(loop_with=button.name)
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    designer.canvas.select_panel(designer.surface.panels[0])
    monkeypatch.setattr(window.sampler_output, "wake", lambda: None)
    looper = window.sampler_output.looper
    assert designer.loop_with.currentData() == button.name
    designer._show_looper()
    assert not designer.loop_layer.isEnabled() and "Record a loop" in designer.loop_status.text()
    designer.loop_record.click()
    assert looper.state == audio_looper.RECORDING
    looper.process(_block(0.5, looper.length))
    designer._show_looper()
    assert designer.loop_layer.isEnabled() and designer.loop_play.text() == designer.tr("Stop the loop")
    _kind, channel, number = button.message()
    window._on_live_midi_event(MidiEvent("in", str(channel), "Note On", str(number), "127", 0.0, ""))
    assert looper.state == audio_looper.LAYERING
    designer._show_looper()
    assert designer.loop_layer.text() == designer.tr("End the layer")
    designer.loop_play.click()  # stops: the half layer is kept
    assert looper.state == audio_looper.STOPPED and len(looper.layers) == 2
    designer.loop_undo.click()
    designer.loop_clear.click()
    assert looper.state == audio_looper.EMPTY
    window.close()


# --- a loop saved as a sample ----------------------------------------------------------------


def test_a_loop_is_saved_as_a_wav_named_with_its_tempo_never_over_another(tmp_path):
    import wave
    from datetime import UTC, datetime

    from djmidi.library import samples as sl

    looper = Looper()
    assert audio_looper.save(looper, tmp_path) is None  # no loop yet
    looper.record(8, tempo=124.0, bars=2)
    looper.process(_block(0.6, 8))
    looper.layer()
    looper.process(_block(0.6, 8))  # two layers: 1.2, brought back under full scale
    when = datetime(2027, 1, 1, 14, 5, 9, tzinfo=UTC)
    assert audio_looper.file_name(124.0, 2, when) == "Loop 124 bpm 2 bars 2027-01-01 14-05-09.wav"
    assert audio_looper.file_name(0.0, 1, when) == "Loop 1 bar 2027-01-01 14-05-09.wav"
    path = audio_looper.save(looper, tmp_path / "Loops", when)
    again = audio_looper.save(looper, tmp_path / "Loops", when)
    assert path.name == "Loop 124 bpm 2 bars 2027-01-01 14-05-09.wav" and again.name.endswith("(2).wav")
    with wave.open(str(path)) as read:
        assert (read.getnchannels(), read.getsampwidth(), read.getframerate(), read.getnframes()) == (2, 2, 48_000, 8)
        frames = np.frombuffer(read.readframes(8), dtype="<i2")
    assert frames.max() == 32767  # normalised, not clipped to a square
    assert sl.bpm_in_name(path.stem) == 124.0 and sl.classify(path.stem)[1] == sl.LOOP_SHAPE


def test_the_runner_notes_the_tempo_and_bars_a_loop_is_made_at():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    class _Output:
        looper = Looper()

        def wake(self):
            return None

    output = _Output()
    runner = StepSamplerRunner(output, None, tempo=lambda: (128.0, 0.0))
    runner.record_loop(4)
    assert (output.looper.tempo, output.looper.bars) == (128.0, 4)
    output.looper.clear()
    runner.loop_press(1)
    assert (output.looper.tempo, output.looper.bars) == (128.0, 1)
    runner.close()


def test_a_saved_file_joins_the_library_at_once(tmp_path):
    from djmidi.library import samples as sl
    from djmidi.library.db import LibraryDB

    db = LibraryDB(":memory:")
    looper = Looper()
    looper.record(48_000, tempo=120.0, bars=1)
    looper.process(_block(0.3, 48_000))
    path = audio_looper.save(looper, tmp_path / "Sounds" / "Loops")
    sample = sl.add_file(db, path)
    assert sample is not None and sample.bpm == 120.0 and sample.shape == sl.LOOP_SHAPE and sample.kind is not None
    assert [r.path for r in sl.SampleStore(db).list_roots()] == [str(path.parent)]
    sl.SampleStore(db).add_root(tmp_path)  # a folder above: the next file goes under the nearest one
    other = audio_looper.save(looper, tmp_path / "Sounds" / "Loops")
    assert sl.add_file(db, other).root_id == sample.root_id and sl.add_file(db, tmp_path / "gone.wav") is None


def test_designer_saves_the_loop_into_the_samples(monkeypatch):
    from djmidi import user_paths
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface = model.Surface("Lc1")
    panel = surface.panels[0]
    panel.columns, panel.rows = 4, 1
    for column in range(4):
        surface.add("pad", column, 0)
    panel.sampler = model.StepGrid()
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    designer.canvas.select_panel(designer.surface.panels[0])
    monkeypatch.setattr(window.sampler_output, "wake", lambda: None)
    designer._show_looper()
    assert not designer.loop_save.isEnabled()
    designer.loop_record.click()
    looper = window.sampler_output.looper
    looper.process(_block(0.5, looper.length))
    designer._show_looper()
    assert designer.loop_save.isEnabled()
    path = designer.save_loop()
    assert path.parent == user_paths.subfolder(user_paths.SOUNDS) / audio_looper.LOOPS_FOLDER and path.is_file()
    assert window.samples_view.sample_at(str(path)) is not None
    assert "Saved as" in designer.loop_status.text() and path.stem in designer.loop_status.text()
    designer.loop_clear.click()
    assert "Saved as" not in designer.loop_status.text()
    window.close()


# --- the looper's button lit ------------------------------------------------------------------


def _looper_surface(controller=""):
    surface = model.Surface("Lc1")
    surface.controller = controller
    panel = surface.panels[0]
    panel.columns, panel.rows = 4, 1
    for column in range(4):
        surface.add("pad", column, 0)
    other = surface.add_panel(2, 1)
    button = surface.add("button", 0, 0, panel=other.id)
    panel.sampler = model.StepGrid(loop_with=button.name)
    return surface, panel, button


def _feature(control):
    from types import SimpleNamespace

    return SimpleNamespace(id=control.name, led=SimpleNamespace(on_value=0, off_value=127))  # the LC-1: lit at 0


def test_the_looper_s_button_shows_where_the_looper_is():
    surface, _panel, button = _looper_surface()
    assert step_sampler.loop_buttons([surface]) == [(surface, button)]
    button.light, button.colour, button.pressed_light, button.pressed_colour = 1, "#3fae5a", 3, "#9147d9"

    def shown(state, seconds=0.0):
        light = step_sampler.loop_light(button, state, seconds, _feature)
        return light.value, light.colour

    assert shown(audio_looper.EMPTY) == (127, "")
    assert shown(audio_looper.RECORDING) == (3, "#9147d9")  # its colour when pressed
    assert shown(audio_looper.PLAYING) == (1, "#3fae5a")  # its colour at rest
    assert [shown(audio_looper.WAITING, t)[0] for t in (0.0, 0.25, 0.5)] == [3, 127, 3]  # fast blink
    assert [shown(audio_looper.LAYERING, t)[0] for t in (0.0, 0.25)] == [3, 1]  # pressed and rest in turn
    assert [shown(audio_looper.STOPPED, t)[0] for t in (0.0, 0.7)] == [1, 127]  # slow blink
    button.light = button.pressed_light = None
    assert shown(audio_looper.PLAYING)[0] == 0  # no colour given: its LED's on value
    assert step_sampler.loop_light(button, audio_looper.PLAYING, 0.0, lambda _c: None) is None
    duplicate = model.Surface("Lc1")
    assert step_sampler.loop_buttons([duplicate]) == []


def test_the_runner_lights_the_looper_s_button_and_sends_only_changes(monkeypatch):
    from djmidi.gui import step_sampler_runner as runner_module
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    surface, _panel, button = _looper_surface(controller="Behringer CMD LC-1")
    button.pressed_light = 3

    class _Output:
        looper = Looper()

        def wake(self):
            return None

    class _Lighter:
        def __init__(self):
            self.sent = []

        def port_for(self, _controller):
            return None

        def light(self, feature, value, colour=None, send=None):
            self.sent.append(value)

    monkeypatch.setattr(runner_module, "feature_for_message", lambda controller, *message: _feature(button))
    clock = [0.0]
    lighter = _Lighter()
    runner = StepSamplerRunner(_Output(), lighter, load=lambda: [surface], now=lambda: clock[0])
    runner.reload()
    assert lighter.sent == [127] and runner._loop_timer.isActive()  # no loop: out
    runner._light_loop_buttons()
    assert lighter.sent == [127]  # nothing changed, nothing sent
    runner.record_loop(1)
    assert lighter.sent == [127, 3]  # the press answered at once: recording
    runner.close()
    assert not runner._loop_timer.isActive()


# --- the loop kept in time with the clock ------------------------------------------------------


def _one_second_loop(anchor=0.0):
    """A bar of 4 beats lasting 1 s (240 BPM), full of 0.5, playing from its start."""
    looper = Looper()
    looper.record(48_000, tempo=240.0, bars=1, anchor=anchor)
    looper.process(_block(0.5, 48_000))
    assert looper.state == audio_looper.PLAYING and looper.position == 0
    return looper


def test_a_loop_ahead_of_the_clock_waits_where_it_starts_again():
    looper = _one_second_loop()
    looper.process(_block(0.0, 12_000))
    looper.sync(0.96)  # the clock says 11 520: the loop is 10 ms ahead
    assert round(looper.drift_ms()) == 10 and looper.position == 12_000  # nothing heard mid-loop
    looper.process(_block(0.0, 36_000))  # comes round
    out = looper.process(_block(0.0, 1_000))
    assert not out[:480].any() and out[480:].all()  # 10 ms of silence, then the loop from its start
    assert looper.position == 520 and looper.drift_ms() == 0


def test_a_loop_behind_the_clock_skips_ahead_where_it_starts_again():
    looper = _one_second_loop()
    looper.process(_block(0.0, 12_000))
    looper.sync(1.04)  # the clock says 12 480: 10 ms behind
    looper.process(_block(0.0, 36_000))
    assert looper.position == 480


def test_a_small_wobble_is_left_alone_and_a_big_jump_is_put_right_at_once():
    looper = _one_second_loop()
    looper.process(_block(0.0, 12_000))
    looper.sync(12_100 / 12_000)  # 2 ms: the output's blocks jitter that much
    looper.process(_block(0.0, 36_000))
    assert looper.position == 0
    looper.process(_block(0.0, 12_000))
    looper.sync(2.0)  # the clock says half way: a tempo jump
    assert looper.position == 24_000
    looper.stop()
    looper.sync(3.0)
    assert looper.position == 24_000  # stopped: left alone


def test_a_loop_made_without_a_clock_takes_the_clock_s_bar_when_one_comes():
    looper = _one_second_loop(anchor=None)
    looper.process(_block(0.0, 24_000))
    looper.sync(10.0)
    assert looper.anchor == 8.0  # half the loop played: it started 2 beats ago
    looper.sync(10.0)
    assert looper.drift_ms() == 0


def test_the_runner_anchors_the_loop_on_the_clock_s_next_bar_and_keeps_it_there():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    class _Output:
        looper = Looper()

        def wake(self):
            return None

    output = _Output()
    master = [(120.0, 3.0)]
    runner = StepSamplerRunner(output, None, tempo=lambda: master[0])
    runner.lookahead = 0.0  # the beat as it is (the lookahead has its own test)
    runner.record_loop(1)
    assert output.looper.anchor == 4.0 and output.looper._wait == 24_000
    master[0] = (120.0, 8.0)
    runner.record_loop(1)
    assert output.looper.anchor == 8.0 and output.looper.state == audio_looper.RECORDING  # on the line: at once
    output.looper.process(_block(0.5, output.looper.length))
    output.looper.process(_block(0.0, 24_000))  # a quarter of the way
    master[0] = (120.0, 14.0)  # the clock says a half: far off
    runner._loop_tick()
    assert output.looper.position == 48_000 and runner._loop_timer.isActive()
    master[0] = None
    runner.own.restart_bar()
    runner._loop_tick()  # no clock the DJ hears: left alone
    assert output.looper.position == 48_000
    runner.close()


def _ramp_loop(length: int = 8, tempo: float = 120.0) -> Looper:
    looper = Looper()
    looper.record(length, tempo=tempo, bars=1)
    looper.process(np.repeat(np.arange(length, dtype=np.float32)[:, None], 2, axis=1))  # frame i holds i
    return looper


def test_a_faster_tempo_plays_the_loop_faster_like_a_record():
    looper = _ramp_loop()
    looper.follow(240.0)  # double the tempo it was made at
    assert looper.rate == 2.0
    out = looper.process(_block(0.0, 4))
    assert list(out[:, 0]) == [0, 2, 4, 6] and looper.position == 0  # round in half the time
    looper.follow(60.0)
    assert list(looper.process(_block(0.0, 3))[:, 0]) == [0, 0.5, 1.0]  # half speed: read between frames
    looper.follow(0.0)
    assert looper.rate == 1.0  # no clock tempo: its own speed
    looper.follow(1000.0)
    assert looper.rate == audio_looper.MAX_RATE
    looper.tempo = 0.0
    looper.follow(130.0)
    assert looper.rate == 1.0  # a loop of unknown tempo keeps its speed


def test_back_at_its_own_tempo_it_plays_whole_frames_again():
    looper = _ramp_loop()
    looper.follow(60.0)
    looper.process(_block(0.0, 3))  # at 1.5
    looper.follow(120.0)
    assert list(looper.process(_block(0.0, 3))[:, 0]) == [1, 2, 3]


def test_a_layer_taken_at_another_tempo_lands_on_the_loop_s_own_frames():
    looper = _ramp_loop()
    looper.follow(240.0)
    assert looper.layer()
    looper.process(_block(0.25, 4))  # one turn at double speed: 4 output frames cover the 8 loop frames
    assert looper.state == audio_looper.PLAYING and len(looper.layers) == 2
    assert np.allclose(looper.layers[1][:, 0], 0.25)


def test_the_runner_makes_the_loop_follow_the_clock_s_tempo():
    from djmidi.gui.step_sampler_runner import StepSamplerRunner

    class _Output:
        looper = Looper()

        def wake(self):
            return None

    output = _Output()
    master = [(120.0, 4.0)]
    runner = StepSamplerRunner(output, None, tempo=lambda: master[0])
    runner.lookahead = 0.0
    runner.record_loop(1)
    output.looper.process(_block(0.5, output.looper.length))
    master[0] = (126.0, 8.0)
    runner._loop_tick()
    assert output.looper.rate == 126.0 / 120.0
    runner.close()


def test_the_designer_says_the_loop_follows_another_tempo(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    surface = model.Surface("Lc1")
    surface.panels[0].columns, surface.panels[0].rows = 2, 2
    for row in range(2):
        for column in range(2):
            surface.add("pad", column, row)
    surface.panels[0].sampler = model.StepGrid()
    model.save(surface, designer.directory())
    designer.reload(select=surface.name)
    designer.canvas.select_panel(designer.surface.panels[0])
    monkeypatch.setattr(window.sampler_output, "wake", lambda: None)
    monkeypatch.setattr(window.step_sampler, "keeps_time", lambda: True)
    looper = window.sampler_output.looper
    looper.record(8, tempo=120.0, bars=1)
    looper.process(_block(0.5, 8))
    looper.follow(126.0)
    designer._show_looper()
    assert "Made at 120 BPM, it follows 126.0 BPM: +5 % speed" in designer.loop_status.text()
    looper.follow(120.0)
    designer._show_looper()
    assert "it follows" not in designer.loop_status.text()
    window.close()


def _tone_loop(hertz: float = 440.0, tempo: float = 120.0) -> Looper:
    """A one-second loop of a pure tone (2 bars at 120 BPM)."""
    looper = Looper()
    looper.record(audio_looper.RATE, tempo=tempo, bars=2)
    tone = (0.5 * np.sin(2 * np.pi * hertz * np.arange(audio_looper.RATE) / audio_looper.RATE)).astype(np.float32)
    looper.process(np.repeat(tone[:, None], 2, axis=1))
    return looper


def _pitch(out: np.ndarray) -> float:
    spectrum = np.abs(np.fft.rfft(out[:, 0] * np.hanning(len(out))))
    return float(np.argmax(spectrum)) * audio_looper.RATE / len(out)


def _blocks(looper: Looper, count: int = 100) -> np.ndarray:
    return np.concatenate([looper.process(np.zeros((480, 2), dtype=np.float32)) for _ in range(count)])


def test_a_faster_tempo_keeps_the_loop_s_pitch_and_its_place_on_the_beat():
    looper = _tone_loop()
    assert looper.keep_pitch  # by default
    looper.follow(132.0)
    out = _blocks(looper)
    assert abs(_pitch(out) - 440.0) < 2  # same note
    assert abs(looper.position - 4_800) < 1e-6  # 1 s of output went 1.1 s through the loop: 10 % faster
    loudness = np.sqrt((out[:, 0] ** 2).reshape(-1, 480).mean(axis=1))
    assert loudness.min() > 0.95 * loudness.max()  # no dip where the pieces join


def test_slower_too_and_like_a_record_the_pitch_moves():
    looper = _tone_loop()
    looper.follow(96.0)  # 0.8 ×
    assert abs(_pitch(_blocks(looper)) - 440.0) < 2
    record = _tone_loop()
    record.keep_pitch = False
    record.follow(132.0)
    assert abs(_pitch(_blocks(record)) - 484.0) < 2


def test_the_beats_of_a_stretched_loop_land_on_the_new_tempo():
    looper = Looper()
    looper.record(audio_looper.RATE, tempo=120.0, bars=2)
    clicks = np.zeros((audio_looper.RATE, 2), dtype=np.float32)
    for beat in range(4):  # a beat every 0.25 s
        clicks[beat * 12_000 : beat * 12_000 + 200] = 1.0
    looper.process(clicks)
    looper.follow(150.0)  # 1.25 ×: a beat every 0.2 s
    out = _blocks(looper, 100)[:, 0]
    loud = np.abs(out) > 0.5
    starts = np.flatnonzero(loud[1:] & ~loud[:-1]) + 1
    assert all(abs(start - 9_600 * round(start / 9_600)) < audio_looper.SEEK + 200 for start in starts)
    assert len(starts) >= 4


def test_the_designer_chooses_whether_the_loop_keeps_its_pitch(monkeypatch):
    from djmidi.gui import main_window as main_window_module

    window = main_window_module.MainWindow()
    designer = window.surface_designer
    monkeypatch.setattr(window.sampler_output, "wake", lambda: None)
    monkeypatch.setattr(window.step_sampler, "keeps_time", lambda: True)
    looper = window.sampler_output.looper
    assert looper.keep_pitch and designer.loop_tempo_change.currentData() is True
    looper.record(8, tempo=120.0, bars=1)
    looper.process(_block(0.5, 8))
    looper.follow(126.0)
    designer._show_looper()
    assert "+5 % speed, same pitch." in designer.loop_status.text()
    designer.loop_tempo_change.setCurrentIndex(1)
    designer.loop_tempo_change.activated.emit(1)
    assert not looper.keep_pitch
    assert "+5 % speed, its pitch too." in designer.loop_status.text()
    window.close()
