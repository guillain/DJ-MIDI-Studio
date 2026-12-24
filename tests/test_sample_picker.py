"""Choosing a library sample for a Designer pad."""

from __future__ import annotations

from djmidi import sampler
from djmidi.gui import sample_picker
from djmidi.gui.surface_designer import SurfaceDesigner
from djmidi.library import samples as sl


def _sample(name, kind="kick", shape=sl.ONE_SHOT_SHAPE, **more):
    facts = {"bpm": None, "key": None, "duration": 0.5, "pack": "Dub Pack", "tags": "", "favourite": False, "mode": "",
             "volume": 100, **more}
    return sl.Sample(id=len(name), root_id=1, path=f"/s/{name}.wav", size=1, mtime=0.0, missing=False, kind=kind, shape=shape,
                     **facts)


def _library():
    return [_sample("Kick 01"), _sample("Snare Rim", "snare"), _sample("Bass Loop", "bass", sl.LOOP_SHAPE, loop_beats=4, bpm=140.0)]


def test_the_picker_lists_filters_and_returns_the_chosen_sample():
    picker = sample_picker.SamplePicker(_library())
    assert picker.table.rowCount() == 3
    picker.search.setText("snare")
    assert picker.table.rowCount() == 1 and picker.selected.name == "Snare Rim"
    picker.search.setText("")
    picker.kind_box.setCurrentIndex(picker.kind_box.findData("bass"))
    assert picker.table.rowCount() == 1
    picker.use_button.click()
    assert picker.chosen is not None and picker.chosen.name == "Bass Loop"


def test_the_picker_plays_a_sample_and_stops_on_close():
    heard, stops = [], []
    picker = sample_picker.SamplePicker(_library(), heard.append, lambda: stops.append(1))
    picker.play_button.click()
    assert [s.name for s in heard] == ["Kick 01"]
    picker.reject()
    assert stops


def test_an_empty_library_says_how_to_fill_it_and_can_open_the_samples_page():
    opened = []
    picker = sample_picker.SamplePicker([], open_library=lambda: opened.append(1))
    assert not picker.use_button.isEnabled()
    picker.empty.button.click()
    assert picker.wants_library and picker.chosen is None


def test_a_missing_sample_is_not_offered():
    gone = _sample("Gone")
    gone.missing = True
    picker = sample_picker.SamplePicker([gone, _sample("Kick 01")])
    assert picker.table.rowCount() == 1


def test_choosing_a_sample_for_pads_brings_its_mode_volume_and_trim(monkeypatch):
    designer = SurfaceDesigner()
    canvas = designer.canvas
    first = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    second = canvas.add("pad", (canvas.surface.panels[0].id, 1, 0))
    canvas.select_many([first, second])
    loop = _library()[2]
    loop.start = 0.25
    designer.sample_library = lambda: [loop]

    class Fake(sample_picker.SamplePicker):
        def exec(self):
            self.table.selectRow(0)
            self._use()
            return 1

    monkeypatch.setattr(sample_picker, "SamplePicker", Fake)
    designer._choose_sample()
    for pad in (first, second):
        assert pad.sound.path == loop.path and pad.sound.start == 0.25
        assert pad.sound.mode == loop.pad_sound().mode
    assert pad.sound.end == loop.play_end
    assert isinstance(pad.sound, sampler.PadSound)


def test_the_several_picker_returns_the_picked_samples_in_table_order():
    picker = sample_picker.SamplePicker(_library(), several=True)
    assert picker.table.rowCount() == 3 and picker.selected_all == []  # nothing picked until the DJ picks
    picker.table.selectAll()
    picker.use_button.click()
    assert [s.name for s in picker.chosen_many] == [s.name for s in picker._shown]
    assert picker.use_button.text() != sample_picker.SamplePicker(_library()).use_button.text()


def test_samples_go_one_per_pad_along_a_matrix_with_their_own_settings():
    designer = SurfaceDesigner()
    designer.canvas.surface.name = ""
    canvas = designer.canvas
    panel = canvas.surface.panels[0]
    kick, snare, loop = _library()
    loop.start = 0.5
    filled = designer.put_samples_on_matrix([kick, snare, loop], panel)
    assert [c.sound.path for c in filled] == [kick.path, snare.path, loop.path]
    assert filled[2].sound.start == 0.5 and filled[2].sound.mode == loop.pad_sound().mode
    assert "3" in designer.touch_label.text()
    assert designer.put_samples_on_matrix([], panel) == []


def test_a_pad_follows_the_library_only_when_asked():
    designer = SurfaceDesigner()
    designer.canvas.surface.name = ""
    canvas = designer.canvas
    pad = canvas.add("pad", (canvas.surface.panels[0].id, 0, 0))
    sample = _library()[2]  # a loop
    library = {sample.path: sample}
    designer.sample_at = library.get
    canvas.drop_sound(sample.path, (pad.panel, 0, 0), given=sample.pad_sound())
    canvas.select(pad)
    assert not designer.sound_refresh.isVisibleTo(designer)  # the same as the library
    pad.sound = __import__("dataclasses").replace(pad.sound, outputs=2)
    canvas.select(None)
    canvas.select(pad)
    assert not designer.sound_refresh.isVisibleTo(designer)  # its own outputs are not the library's business
    sample.volume = 40  # the DJ turns the sample down in the library
    sample.start = 0.3
    canvas.select(None)
    canvas.select(pad)
    assert designer.sound_refresh.isVisibleTo(designer)
    designer.sound_refresh.click()
    assert pad.sound.volume == 40 and pad.sound.start == 0.3 and pad.sound.outputs == 2
    assert not designer.sound_refresh.isVisibleTo(designer)
    other = canvas.add("pad", (pad.panel, 1, 0))
    canvas.drop_sound("/elsewhere/file.wav", (pad.panel, 1, 0))
    assert designer._library_version(other) is None  # a file that is not a library sample
