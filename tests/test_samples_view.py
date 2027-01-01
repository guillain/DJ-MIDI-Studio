"""The Samples page of the Music tab."""

import json
import wave
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData
from PySide6.QtWidgets import QApplication

from djmidi import sampler
from djmidi.gui.main_window import MainWindow
from djmidi.gui.samples_view import MIME_SAMPLE, SamplesView
from djmidi.library import LibraryDB
from djmidi.library import samples as sl


def _wav(path: Path, seconds: float = 0.4) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(b"\x00\x00" * int(8000 * seconds))
    return path


class _Output:
    """Stands for SamplerOutput: remembers what was played."""

    def __init__(self):
        self.pressed = []
        self.sampler = self
        self.stopped = []

    def press(self, key, sound):
        self.pressed.append((key, sound))

    def stop(self, key):
        self.stopped.append(key)


def _folder(tmp_path):
    root = tmp_path / "Samples"
    _wav(root / "Dub Pack" / "Kick 01.wav")
    _wav(root / "Dub Pack" / "Vocal Shout.wav", 0.8)
    _wav(root / "Tek Pack" / "Bass Loop 140 bpm Cm.wav", 2.0)
    return root


def _view(tmp_path, output=None):
    db = LibraryDB()
    view = SamplesView(lambda: db, sampler_output=(lambda: output) if output else None)
    view.show()
    view.add_folder(str(_folder(tmp_path)))
    view.finish_scan()
    return view, db


def _names(view):
    return [view.table.item(row, 1).text() for row in range(view.table.rowCount())]


def test_building_the_page_opens_no_database():
    opened = []
    view = SamplesView(lambda: opened.append(1))  # the database opens on first show, not at build
    assert opened == []
    assert view.table.rowCount() == 0
    view.deleteLater()


def test_scanning_a_folder_fills_the_table_with_types_shapes_and_facts(tmp_path):
    view, _ = _view(tmp_path)

    assert sorted(_names(view)) == ["Bass Loop 140 bpm Cm", "Kick 01", "Vocal Shout"]
    rows = {view.table.item(r, 1).text(): r for r in range(view.table.rowCount())}
    loop = rows["Bass Loop 140 bpm Cm"]
    assert view.table.item(loop, 2).text() == "Bass"
    assert view.table.item(loop, 3).text() == "Loop"
    assert view.table.item(loop, 4).text() == "140"
    assert view.table.item(loop, 5).text() == "5A"  # Cm in Camelot
    assert view.table.item(rows["Kick 01"], 7).text() == "Dub Pack"
    assert "3 samples" in view.summary.text()
    view.deleteLater()


def test_the_filters_narrow_the_table(tmp_path):
    view, _ = _view(tmp_path)

    view.kind_filter.setCurrentIndex(view.kind_filter.findData("kick"))
    assert _names(view) == ["Kick 01"]
    view.kind_filter.setCurrentIndex(0)
    view.shape_filter.setCurrentIndex(view.shape_filter.findData(sl.LOOP_SHAPE))
    assert _names(view) == ["Bass Loop 140 bpm Cm"]
    view.shape_filter.setCurrentIndex(0)
    view.pack_filter.setCurrentIndex(view.pack_filter.findData("Dub Pack"))
    assert sorted(_names(view)) == ["Kick 01", "Vocal Shout"]
    view.pack_filter.setCurrentIndex(0)
    view.search.setText("shout")
    assert _names(view) == ["Vocal Shout"]
    view.deleteLater()


def test_what_the_dj_sets_is_saved_and_survives_a_reload(tmp_path):
    view, db = _view(tmp_path)
    view.search.setText("kick")
    view.table.selectRow(0)
    sample = view._selected
    assert sample.name == "Kick 01" and view.mode_box.currentData() == ""

    view.favourite_box.setChecked(True)
    view.tags_edit.setText("Dub, heavy")
    view.tags_edit.editingFinished.emit()
    view.mode_box.setCurrentIndex(view.mode_box.findData(sampler.HOLD))
    view.mode_box.activated.emit(view.mode_box.currentIndex())
    view.volume_slider.setValue(60)

    saved = sl.SampleStore(db).get(sample.id)
    assert saved.favourite and saved.tags == "dub heavy"
    assert saved.mode == sampler.HOLD and saved.volume == 60
    assert saved.kind == "kick" and not saved.locked  # nothing guessed was changed: still free to be re-guessed

    view.reload()
    view.search.setText("kick")
    assert view.table.item(0, 0).text() == "★"
    view.deleteLater()


def test_correcting_a_type_locks_it_against_a_rescan(tmp_path):
    view, db = _view(tmp_path)
    view.search.setText("shout")
    view.table.selectRow(0)
    view.kind_box.setCurrentIndex(view.kind_box.findData("fx"))
    view.kind_box.activated.emit(view.kind_box.currentIndex())

    view.scan_all()
    view.finish_scan()

    saved = sl.SampleStore(db).get_by_path(view._selected.path)
    assert saved.kind == "fx" and saved.locked
    view.deleteLater()


def test_play_sends_the_sample_as_a_pad_sound_to_the_pad_output(tmp_path):
    output = _Output()
    view, _ = _view(tmp_path, output)
    view.search.setText("loop")
    view.table.selectRow(0)

    view.audition()
    view.stop_audition()

    key, sound = output.pressed[0]
    assert key == ("samples", "audition")
    assert sound.path.endswith("Bass Loop 140 bpm Cm.wav") and sound.mode == sampler.LOOP
    assert output.stopped == [key]
    view.deleteLater()


def test_a_dragged_sample_carries_its_file_and_its_id(tmp_path):
    view, _ = _view(tmp_path)
    view.search.setText("kick")
    view.table.selectAll()

    mime = view.table.mimeData(view.table.selectedItems())

    assert isinstance(mime, QMimeData)
    assert [url.toLocalFile().endswith("Kick 01.wav") for url in mime.urls()] == [True]
    carried = json.loads(bytes(mime.data(MIME_SAMPLE)).decode())
    assert [item["path"].endswith("Kick 01.wav") for item in carried] == [True]
    assert view.table.dragEnabled()
    view.deleteLater()


def test_removing_a_folder_forgets_its_samples_but_keeps_the_files(tmp_path):
    view, _ = _view(tmp_path)
    kick = tmp_path / "Samples" / "Dub Pack" / "Kick 01.wav"
    view.roots_list.setCurrentRow(0)
    view.remove_selected_folder()

    assert view.table.rowCount() == 0 and kick.exists()
    assert view.empty.isVisible() or view.table.rowCount() == 0
    view.deleteLater()


def test_an_empty_page_invites_to_add_a_folder():
    view = SamplesView(lambda: LibraryDB())
    view.show()
    QApplication.processEvents()
    assert view.table.rowCount() == 0
    assert view.add_button.isEnabled() and not view.scan_button.isEnabled()
    view.deleteLater()


def test_the_music_tab_holds_tracks_and_samples_pages():
    window = MainWindow()
    tabs = window.left_tabs
    assert tabs.tabText(window._tab_indexes["library"]) == "Tracks"
    assert tabs.tabText(window._tab_indexes["samples"]) == "Samples"
    assert tabs.widget(window._tab_indexes["samples"]) is window.samples_view
    top = tabs.top
    assert "Music" in [top.tabText(i) for i in range(top.count())]
    window.close()


def test_a_drag_carries_how_each_sample_plays_trim_included(tmp_path):
    view, _ = _view(tmp_path)
    view.search.setText("loop")
    view.table.selectRow(0)
    view.mode_box.setCurrentIndex(view.mode_box.findData(sampler.HOLD))
    view.mode_box.activated.emit(view.mode_box.currentIndex())
    view.start_spin.setValue(0.5)
    view.start_spin.editingFinished.emit()
    view.loop_box.setCurrentIndex(view.loop_box.findData(2))
    view.loop_box.activated.emit(view.loop_box.currentIndex())
    view.table.selectAll()

    mime = view.table.mimeData(view.table.selectedItems())

    (item,) = json.loads(bytes(mime.data(MIME_SAMPLE)).decode())
    assert item["mode"] == sampler.HOLD and item["start"] == 0.5
    assert item["end"] == 0.5 + 2 * 60 / 140  # two beats at the 140 bpm of its name
    view.deleteLater()


def test_dragging_the_handles_sets_the_trim_and_clears_a_loop_length(tmp_path):
    view, db = _view(tmp_path)
    view.search.setText("loop")
    view.table.selectRow(0)
    sample = view._selected
    view.loop_box.setCurrentIndex(view.loop_box.findData(4))
    view.loop_box.activated.emit(view.loop_box.currentIndex())
    assert sl.SampleStore(db).get(sample.id).loop_beats == 4
    assert view.trim_bar._duration == pytest.approx(2.0, abs=0.05) and view.trim_bar.isEnabled()

    view.trim_bar.trimChanged.emit(0.4, 1.2)

    saved = sl.SampleStore(db).get(sample.id)
    assert (saved.start, saved.end, saved.loop_beats) == (0.4, 1.2, None)
    assert view.loop_box.currentData() is None
    assert saved.pad_sound().start == 0.4 and saved.pad_sound().end == 1.2

    view.end_spin.setValue(0)
    view.end_spin.editingFinished.emit()
    assert sl.SampleStore(db).get(sample.id).end is None  # back to the end of the file
    view.deleteLater()


def test_the_loop_length_needs_a_tempo(tmp_path):
    view, _ = _view(tmp_path)
    view.search.setText("kick")
    view.table.selectRow(0)
    assert not view.loop_box.isEnabled()
    view.search.setText("loop")
    view.table.selectRow(0)
    assert view.loop_box.isEnabled()
    view.deleteLater()


def test_a_slow_disk_never_freezes_the_window_and_the_scan_shows_how_far_it_is(tmp_path, monkeypatch):
    """Reported 2026-12-24: the app froze while scanning samples. Files are read on a background thread:
    adding a folder returns at once, a bar shows n / total, and the window stores what was read."""
    import threading
    import time

    gate = threading.Event()
    real_read = sl._read_facts

    def slow_read(path, root):  # a file on a slow drive: blocks until the test lets it go
        gate.wait(5)
        return real_read(path, root)

    monkeypatch.setattr(sl, "_read_facts", slow_read)
    db = LibraryDB()
    view = SamplesView(lambda: db)
    view.show()
    started = time.monotonic()
    view.add_folder(str(_folder(tmp_path)))
    assert time.monotonic() - started < 1  # the window got its hands back
    assert view.scan_progress_row.isVisibleTo(view)
    assert view.roots_list.count() == 1  # the folder shows while it is scanned
    view._scan_steps.wait(0.2)  # still blocked on the first file
    deadline = time.monotonic() + 2
    while view._scan_steps.total is None and time.monotonic() < deadline:
        time.sleep(0.01)
    view._scan_tick()
    assert view.summary.text() == "Scanning Samples… 0 / 3 files"
    gate.set()
    view.finish_scan()
    assert not view.scan_progress_row.isVisibleTo(view)
    assert len(_names(view)) == 3
    view.shutdown()


def test_stop_keeps_what_was_read_and_scan_reads_the_rest(tmp_path, monkeypatch):
    import threading

    gate = threading.Event()
    real_read = sl._read_facts
    calls = []

    def one_then_wait(path, root):
        calls.append(path)
        if len(calls) > 1:
            gate.wait(5)
        return real_read(path, root)

    monkeypatch.setattr(sl, "_read_facts", one_then_wait)
    db = LibraryDB()
    view = SamplesView(lambda: db)
    view.show()
    view.add_folder(str(_folder(tmp_path)))
    reader = view._scan_steps
    view.stop_scan()
    gate.set()
    view.finish_scan()
    assert reader.stopped
    assert view.summary.text().startswith("Scan stopped:")
    assert len(sl.SampleStore(db).list()) < 3  # the files after Stop were not read
    assert not any(s.missing for s in sl.SampleStore(db).list())  # a stopped scan flags nothing as gone
    monkeypatch.setattr(sl, "_read_facts", real_read)
    view.scan_all()
    view.finish_scan()
    assert len(_names(view)) == 3
    view.shutdown()


def test_the_page_follows_the_library_opened_again_after_a_restore():
    """A restored backup closes the library and opens it again: the page must not keep the closed one."""
    dbs = [LibraryDB()]
    view = SamplesView(lambda: dbs[-1])
    first = view.store
    dbs[-1].close()
    dbs.append(LibraryDB())
    assert view.store is not first and view.store.list() == []


def test_a_sample_is_shaped_in_the_library_and_a_pad_gets_it(tmp_path, monkeypatch):
    from djmidi.sound_shape import Shape

    output = _Output()
    view, _db = _view(tmp_path, output)
    view._select_id(view.store.get_by_path(str(tmp_path / "Samples" / "Dub Pack" / "Kick 01.wav")).id)
    heard = []

    def answer(dialog):
        dialog.low.setValue(-24)
        dialog.listen()
        heard.append(output.pressed[-1][1])
        return True

    monkeypatch.setattr(view, "_run_shape_dialog", answer)
    assert view.shape_sound()
    assert heard[0].mode == sampler.HOLD and heard[0].shape == Shape(low=-24.0)  # Listen: held, shaped
    kick = view.store.get_by_path(str(tmp_path / "Samples" / "Dub Pack" / "Kick 01.wav"))
    assert kick.sound == Shape(low=-24.0) and kick.pad_sound().shape == Shape(low=-24.0)
    assert "Kick 01 · EQ" in view.name_label.text()
    monkeypatch.setattr(view, "_run_shape_dialog", lambda dialog: True)  # OK with nothing changed
    assert not view.shape_sound()
    view.store.update(kick.id, sound=Shape())
    assert view.store.get(kick.id).sound.plain
    view.close()


def test_an_older_library_gets_the_sound_column(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.execute(
            "CREATE TABLE samples (id INTEGER PRIMARY KEY, root_id INTEGER NOT NULL, path TEXT NOT NULL UNIQUE, "
            "size INTEGER NOT NULL, mtime REAL NOT NULL, missing INTEGER NOT NULL DEFAULT 0, kind TEXT NOT NULL DEFAULT 'other', "
            "shape TEXT NOT NULL DEFAULT 'one-shot', bpm REAL, key TEXT, duration REAL, pack TEXT NOT NULL DEFAULT '', "
            "tags TEXT NOT NULL DEFAULT '', favourite INTEGER NOT NULL DEFAULT 0, mode TEXT NOT NULL DEFAULT '', "
            "volume INTEGER NOT NULL DEFAULT 100, start_s REAL NOT NULL DEFAULT 0, end_s REAL, loop_beats INTEGER, "
            "locked INTEGER NOT NULL DEFAULT 0)"
        )
        conn.execute("INSERT INTO samples (root_id, path, size, mtime) VALUES (1, '/s/a.wav', 1, 0)")
    db = LibraryDB(path)
    sample = sl.SampleStore(db).list()[0]
    assert sample.sound.plain and sample.pad_sound().shape.plain
    db.close()


def test_a_pad_takes_its_sample_s_shape_from_the_library_but_keeps_its_own_otherwise(tmp_path):
    from djmidi.atelier import surface as model
    from djmidi.gui.surface_designer import SurfaceDesigner
    from djmidi.sound_shape import Shape

    designer = SurfaceDesigner()
    surface = model.Surface("Pads")
    pad = surface.add("pad", 0, 0)
    pad.sound = sampler.PadSound("/s/a.wav", shape=Shape(reverse=True))
    plain = sl.Sample(id=1, root_id=1, path="/s/a.wav")
    designer.sample_at = lambda path: plain
    assert designer._library_version(pad) is None  # the library has no shape: the pad's own stays
    shaped = sl.Sample(id=1, root_id=1, path="/s/a.wav", sound=Shape(reverb=0.4))
    designer.sample_at = lambda path: shaped
    assert designer._library_version(pad).shape == Shape(reverb=0.4)
    designer.close()
