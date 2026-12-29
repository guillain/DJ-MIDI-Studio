from __future__ import annotations

import time
from pathlib import Path

import pytest
from mutagen.id3 import ID3, TBPM, TCON, TIT2, TKEY, TPE1
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QInputDialog,
    QMessageBox,
)

from djmidi import taxonomy
from djmidi.gui import music_library_view as mlv
from djmidi.gui.music_library_view import (
    ALL_CATEGORIES,
    UNCATEGORIZED,
    MusicLibraryView,
)
from djmidi.gui.set_preparation import SET_TRACKS_MIME, decode_paths
from djmidi.library import organize, set_prep, workspace
from djmidi.library.db import TrackRecord
from djmidi.library.metadata import read_metadata, write_metadata
from djmidi.library.relink import (
    MATCH_EXACT,
    MATCH_NAME,
    RelinkCandidate,
    RelinkProposal,
)
from djmidi.library.serato_library import parse_crate


def _mp3(path: Path, **tags: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = bytes([0xFF, 0xFB, 0x90, 0xC4])
    path.write_bytes((frame + b"\x00" * (417 - len(frame))) * 20)
    id3 = ID3()
    frames = {"title": TIT2, "artist": TPE1, "genre": TCON, "bpm": TBPM, "key": TKEY}
    for name, value in tags.items():
        id3.add(frames[name](encoding=3, text=[value]))
    id3.save(path)
    return path


@pytest.fixture
def library(tmp_path):
    music = tmp_path / "music"
    _mp3(music / "Tek" / "Tribe" / "a.mp3", title="Alpha", artist="Zed", bpm="172", key="Am", genre="Techno")
    _mp3(music / "Tek" / "Tribe" / "b.mp3", title="Bravo", artist="Yan", bpm="175", key="Em", genre="Techno")
    _mp3(music / "misc" / "c.mp3", title="Charlie", artist="Xu", bpm="80", key="C", genre="Psytrancee")
    view = MusicLibraryView(db_path=":memory:")
    view.add_root(music)
    view.start_scan()
    view.run_pending_job()
    yield view, music, tmp_path
    view.close_db()


def test_db_opens_lazily():
    view = MusicLibraryView(db_path=":memory:")
    assert view._db is None
    view.show()
    assert view._db is not None
    view.close_db()


def test_audio_preview_stays_visible_below_the_scrolled_content(library):
    """At 1280x800 the player sat below the fold: it is pinned under the
    tab's scroll area, never inside it (the player shows once there are tracks)."""
    view, _music, _ = library
    view.resize(1200, 500)
    view.show()
    QApplication.processEvents()
    assert not view._scroll.widget().isAncestorOf(view.audio_preview)
    assert view.audio_preview.geometry().bottom() <= view.height()
    assert view._scroll.geometry().bottom() < view.audio_preview.geometry().top()
    view.close_db()


def test_scan_fills_consolidated_table(library):
    view, _music, _ = library
    assert view.is_busy() is False
    assert view.roots_list.count() == 1
    assert view.table_model.rowCount() == 3
    rows = {row.title: row for row in view.table_model.rows()}
    assert rows["Alpha"].camelot_key == "8A"
    assert rows["Alpha"].category == "Tek%%Tribe"
    assert rows["Charlie"].category is None
    assert rows["Charlie"].category_suggestion == "Tek%%PsyTrance"
    assert "Scan done: 3 new" in view.status_label.text()
    assert view.count_label.text() == "3 / 3 tracks"


def test_scan_without_roots_asks_for_a_folder():
    view = MusicLibraryView(db_path=":memory:")
    view.start_scan()
    assert view.is_busy() is False
    assert "Add a music folder" in view.status_label.text()
    view.close_db()


def test_text_and_category_filters(library):
    view, _, _ = library
    view.filter_edit.setText("bravo")
    assert [row.title for row in view.visible_rows()] == ["Bravo"]
    view.filter_edit.setText("")
    view.category_filter.setCurrentIndex(view.category_filter.findData(UNCATEGORIZED))
    assert [row.title for row in view.visible_rows()] == ["Charlie"]
    view.category_filter.setCurrentIndex(view.category_filter.findData("Tek%%Tribe"))
    assert sorted(row.title for row in view.visible_rows()) == ["Alpha", "Bravo"]
    view.category_filter.setCurrentIndex(view.category_filter.findData(ALL_CATEGORIES))
    assert len(view.visible_rows()) == 3


def test_bpm_column_sorts_numerically(library):
    view, _, _ = library
    view.table.sortByColumn(mlv._COLUMN_INDEX["bpm"], mlv.Qt.SortOrder.AscendingOrder)
    assert [row.bpm for row in view.visible_rows()] == [80, 172, 175]


def test_select_track_populates_panel(library):
    view, _, _ = library
    assert view.select_path(next(r.path for r in view.table_model.rows() if r.title == "Alpha"))
    assert view.field_edits["title"].text() == "Alpha"
    assert view.field_edits["bpm"].text() == "172"
    assert view.camelot_label.text() == "8A"
    assert view.category_value_label.text() == "Tek / Tribe"
    assert view.apply_button.isEnabled()
    assert not view.accept_suggestion_button.isEnabled()


def test_write_tags_is_undoable(library):
    view, music, _ = library
    path = str(music / "Tek" / "Tribe" / "a.mp3")
    view.select_path(path)
    view.field_edits["title"].setText("Alpha (Edit)")
    view.field_edits["bpm"].setText("172.5")
    assert view.pending_track_edits() == {"title": "Alpha (Edit)", "bpm": 172.5}
    assert view.apply_track_edits()
    assert read_metadata(path).title == "Alpha (Edit)"
    assert view.field_edits["title"].text() == "Alpha (Edit)"
    assert view.undo_button.isEnabled()
    view.undo_stack.undo()
    assert read_metadata(path).title == "Alpha"
    assert {r.title for r in view.table_model.rows()} == {"Alpha", "Bravo", "Charlie"}
    view.undo_stack.redo()
    assert read_metadata(path).title == "Alpha (Edit)"


def test_write_tags_noop_and_invalid_bpm(library, monkeypatch):
    view, music, _ = library
    view.select_path(str(music / "misc" / "c.mp3"))
    assert view.apply_track_edits() is False
    assert "No tag changes" in view.status_label.text()
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args))
    view.field_edits["bpm"].setText("fast")
    assert view.apply_track_edits() is False
    assert warnings


def test_confirm_suggestion_adds_alias(library):
    view, music, _ = library
    view.select_path(str(music / "misc" / "c.mp3"))
    assert view.accept_suggestion_button.isEnabled()
    view.confirm_category_suggestion()
    assert "Psytrancee" in taxonomy.get_category("Tek%%PsyTrance").aliases
    row = next(r for r in view.table_model.rows() if r.title == "Charlie")
    assert row.category == "Tek%%PsyTrance"
    # Persisted, so it survives a restart.
    saved, _removed = view.db.category_overrides()
    assert any(s.canonical == "Tek%%PsyTrance" and "Psytrancee" in s.aliases for s in saved)


def _select_category(view, canonical):
    for i in range(view.category_tree.topLevelItemCount()):
        family = view.category_tree.topLevelItem(i)
        for j in range(family.childCount()):
            if family.child(j).data(0, mlv.Qt.ItemDataRole.UserRole) == canonical:
                view.category_tree.setCurrentItem(family.child(j))
                return family.child(j)
    raise AssertionError(canonical)


def test_category_tree_counts_tracks(library):
    view, _, _ = library
    item = _select_category(view, "Tek%%Tribe")
    assert item.text(1) == "2"


def test_category_buttons(library, monkeypatch):
    view, _, _ = library
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: ("Dub", True))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Roots", True))
    view._on_new_category_clicked()
    assert taxonomy.get_category("Dub%%Roots")

    _select_category(view, "Dub%%Roots")
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Roots Reggae", True))
    view._on_add_alias_clicked()
    assert "Roots Reggae" in taxonomy.get_category("Dub%%Roots").aliases

    _select_category(view, "Dub%%Roots")
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("RootsDub", True))
    view._on_rename_category_clicked()
    assert "Roots" in taxonomy.get_category("Dub%%RootsDub").aliases

    _select_category(view, "Tek%%BarBass")
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: ("Tek / HardTek", True))
    view._on_merge_clicked()
    assert "BarBass" in taxonomy.get_category("Tek%%HardTek").aliases

    _select_category(view, "Dub%%RootsDub")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    view._on_delete_category_clicked()
    assert "Dub%%RootsDub" not in {c.canonical for c in taxonomy.all_categories()}
    assert "Deleted" in view.status_label.text()


def test_duplicate_category_shows_warning(library, monkeypatch):
    view, _, _ = library
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args))
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: ("Tek", True))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Tribe", True))
    view._on_new_category_clicked()
    assert warnings


def test_playlists_from_selection_generation_and_match(library, monkeypatch):
    view, music, _ = library
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("My set", True))
    view.table.selectAll()
    view._on_new_playlist_clicked()
    assert view.playlist_list.count() == 1
    assert view.playlist_tracks.count() == 3

    view._on_generate_clicked()
    generated = view.db.playlist_paths(view.selected_playlist_id())
    # Category, then BPM range, then key -- uncategorized sorts last.
    assert [Path(p).name for p in generated] == ["a.mp3", "b.mp3", "c.mp3"]

    view.select_path(str(music / "Tek" / "Tribe" / "a.mp3"))
    view._on_match_clicked()
    matched = view.db.playlist_paths(view.selected_playlist_id())
    assert [Path(p).name for p in matched] == ["a.mp3", "b.mp3"]
    assert view.playlist_list.count() == 3


def test_path_playlist_with_leftovers(library, monkeypatch):
    view, music, _ = library
    monkeypatch.setattr(mlv.MixPathDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Path", True))
    view.select_path(str(music / "Tek" / "Tribe" / "a.mp3"))
    view._on_path_clicked()
    names = {record.name: record.id for record in view.db.list_playlists()}
    assert set(names) == {"Path", "Path (leftovers)"}
    assert [Path(p).name for p in view.db.playlist_paths(names["Path"])] == ["a.mp3", "b.mp3"]
    assert [Path(p).name for p in view.db.playlist_paths(names["Path (leftovers)"])] == ["c.mp3"]
    assert view.selected_playlist_id() == names["Path"]
    assert "leftovers" in view.status_label.text()


def test_mix_path_dialog_applies_and_remembers_options(library, monkeypatch):
    view, _music, _ = library
    shown = []

    def accept(dialog):
        shown.append(dialog)
        if len(shown) == 1:
            assert dialog.tolerance_spin.value() == 6.0
            assert dialog.length_spin.text() == "No limit"
            dialog.direction_combo.setCurrentText("Falling BPM")
            dialog.tolerance_spin.setValue(2.5)
            dialog.length_spin.setValue(1)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(mlv.MixPathDialog, "exec", accept)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Short", True))
    view._on_path_clicked()
    assert "3 track(s) the current filter shows" in shown[0].note_label.text()
    names = {record.name: record.id for record in view.db.list_playlists()}
    # Falling from the fastest track, cut after one: the rest are leftovers.
    assert [Path(p).name for p in view.db.playlist_paths(names["Short"])] == ["b.mp3"]
    assert len(view.db.playlist_paths(names["Short (leftovers)"])) == 2

    # Reopening pre-fills the last values.
    view._on_path_clicked()
    second = shown[1]
    assert second.direction_combo.currentText() == "Falling BPM"
    assert second.tolerance_spin.value() == 2.5
    assert second.length_spin.value() == 1
    assert workspace.load_mix_path_options(view.db) == workspace.MixPathOptions("down", 2.5, 1)


def test_mix_path_dialog_cancel_keeps_options(library, monkeypatch):
    view, _music, _ = library
    workspace.save_mix_path_options(view.db, workspace.MixPathOptions("flat", 4.0, 10))
    monkeypatch.setattr(mlv.MixPathDialog, "exec", lambda self: QDialog.DialogCode.Rejected)
    view._on_path_clicked()
    assert view.db.list_playlists() == []
    assert workspace.load_mix_path_options(view.db) == workspace.MixPathOptions("flat", 4.0, 10)


def test_playlist_rename_delete_and_crate_export(library, monkeypatch):
    view, music, tmp_path = library
    playlist_id = view.create_playlist("Set", [str(music / "misc" / "c.mp3")])
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Renamed", True))
    view._on_rename_playlist_clicked()
    assert view.db.list_playlists()[0].name == "Renamed"

    crate = tmp_path / "out" / "Renamed.crate"
    crate.parent.mkdir()
    view.export_playlist_as_crate(playlist_id, str(crate))
    assert workspace.read_serato_crate(crate) == [str((music / "misc" / "c.mp3").resolve())]
    assert parse_crate(crate)[0].startswith(str(music.resolve()).lstrip("/"))

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    view._on_delete_playlist_clicked()
    assert view.playlist_list.count() == 0


def test_export_playlist_as_traktor_nml(library, monkeypatch):
    view, music, tmp_path = library
    track = str(music / "misc" / "c.mp3")
    view.create_playlist("Set", [track])
    view.playlist_list.setCurrentRow(0)
    nml = tmp_path / "Set.nml"
    monkeypatch.setattr(mlv.QFileDialog, "getSaveFileName", lambda *a, **k: (str(nml), ""))
    view._on_export_traktor_clicked()
    assert workspace.read_traktor_playlists(nml) == {"Set": [track]}
    assert "Set.nml" in view.status_label.text()


def test_import_serato_crate_feeds_category_hints(library, monkeypatch):
    view, music, tmp_path = library
    crate = tmp_path / "Tek%%HardTek%%Friday.crate"
    workspace.export_serato_crate(crate, [str((music / "misc" / "c.mp3").resolve())])
    monkeypatch.setattr(mlv.QFileDialog, "getOpenFileNames", lambda *a, **k: ([str(crate)], ""))
    view._on_import_serato_clicked()
    assert view.playlist_list.count() == 1
    assert "serato" in view.playlist_list.item(0).text()
    row = next(r for r in view.table_model.rows() if r.title == "Charlie")
    # The crate's resolved path matches the indexed one only if both are
    # canonical; macOS tmp dirs live behind a /private symlink.
    if row.path == str((music / "misc" / "c.mp3").resolve()):
        assert row.category == "Tek%%HardTek"


def test_import_traktor_and_bad_file(library, monkeypatch, tmp_path):
    view, _, _ = library
    nml = tmp_path / "collection.nml"
    nml.write_text(
        '<?xml version="1.0"?><NML VERSION="20"><COLLECTION ENTRIES="0"></COLLECTION>'
        '<PLAYLISTS><NODE TYPE="FOLDER" NAME="$ROOT"><SUBNODES COUNT="1">'
        '<NODE TYPE="PLAYLIST" NAME="Set"><PLAYLIST ENTRIES="1" TYPE="LIST">'
        '<ENTRY><PRIMARYKEY TYPE="TRACK" KEY="NoVol/:m/:a.mp3"/></ENTRY>'
        "</PLAYLIST></NODE></SUBNODES></NODE></PLAYLISTS></NML>",
        encoding="utf-8",
    )
    monkeypatch.setattr(mlv.QFileDialog, "getOpenFileName", lambda *a, **k: (str(nml), ""))
    view._on_import_traktor_clicked()
    assert view.playlist_list.count() == 1
    assert view.playlist_tracks.count() == 1

    bad = tmp_path / "bad.nml"
    bad.write_text("<not xml", encoding="utf-8")
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args))
    monkeypatch.setattr(mlv.QFileDialog, "getOpenFileName", lambda *a, **k: (str(bad), ""))
    view._on_import_traktor_clicked()
    assert warnings


def test_remove_root_clears_index(library, monkeypatch):
    view, _, _ = library
    view.roots_list.setCurrentRow(0)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    view._on_remove_root_clicked()
    assert view.roots_list.count() == 0
    assert view.table_model.rowCount() == 0


def test_missing_root_is_skipped(tmp_path):
    view = MusicLibraryView(db_path=":memory:")
    view.add_root(tmp_path / "gone")
    view.start_scan()
    view.run_pending_job()
    assert "Scan done: 0 new" in view.status_label.text()
    view.close_db()


def test_clean_noise_frames_flow(library, monkeypatch):
    view, music, _ = library
    from mutagen.id3 import COMM

    path = music / "misc" / "c.mp3"
    tags = ID3(path)
    tags.add(COMM(encoding=3, lang="eng", desc="ID3v1 Comment", text=["junk"]))
    tags.save(path)
    view.select_path(str(path))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    view._on_clean_clicked()
    assert not [f for f in ID3(path).getall("COMM") if f.desc == "ID3v1 Comment"]
    infos = []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: infos.append(args))
    view._on_clean_clicked()
    assert infos


def test_main_window_has_music_library_tab():
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    index = window._tab_indexes["library"]
    assert window.left_tabs.tabText(index) == "Tracks"
    assert window.left_tabs.widget(index) is window.music_library_view
    window.left_tabs.setCurrentIndex(index)
    assert not window._right_splitter.isVisible()
    window.close()


@pytest.mark.parametrize("language", ["en", "fr"])
@pytest.mark.parametrize("size", [(1280, 820), (1100, 700), (1000, 650), (900, 600), (700, 500), (320, 240)])
def test_no_button_is_squeezed_below_its_minimum(size, language):
    """Issue #19's rule for every tab: at small window sizes the Music
    Library scrolls rather than crushing its buttons into slivers. In French
    the filter row once outgrew the fixed 920 px content minimum, squeezing
    "Réinitialiser les filtres" at 900x600 (issue #327)."""
    from PySide6.QtCore import QTranslator

    from djmidi import i18n

    if language == "fr":
        translator = QTranslator()
        assert translator.load(str(i18n.translation_file("fr")))
        QApplication.instance().installTranslator(translator)
    try:
        _assert_no_button_squeezed(size)
    finally:
        if language == "fr":
            QApplication.instance().removeTranslator(translator)


def test_side_panel_scroll_asks_for_its_panel_width():
    """A plain QScrollArea asks for almost no width, so the splitter could
    leave a side panel narrower than its content (issue #19)."""
    from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

    panel = QWidget()
    wide = QPushButton("wide")
    wide.setMinimumWidth(500)
    QHBoxLayout(panel).addWidget(wide)
    area = mlv._scrolled(panel)
    needed = panel.minimumSizeHint().width() + area.verticalScrollBar().sizeHint().width()
    assert panel.minimumSizeHint().width() >= 500
    assert area.minimumSizeHint().width() >= needed
    assert area.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff


@pytest.mark.parametrize("language", ["en", "fr"])
@pytest.mark.parametrize("size", [(1280, 820), (1100, 700), (900, 600)])
def test_no_side_panel_is_wider_than_its_tab(size, language):
    """On macOS in French the Track panel's help button sat half under the
    scroll bar, and the Playlists panel's third column of buttons was off its
    right edge in every language (issue #19)."""
    from PySide6.QtCore import QTranslator

    from djmidi import i18n
    from djmidi.gui.theme import apply_theme

    app = QApplication.instance()
    if language == "fr":
        translator = QTranslator()
        assert translator.load(str(i18n.translation_file("fr")))
        app.installTranslator(translator)
    apply_theme(app)
    view = MusicLibraryView(db_path=":memory:")
    view.resize(*size)
    view.show()
    try:
        for tab in range(view.side_tabs.count()):
            view.side_tabs.setCurrentIndex(tab)
            QApplication.processEvents()
            page = view.side_tabs.widget(tab)
            assert page.widget().width() <= page.viewport().width(), (size, view.side_tabs.tabText(tab))
    finally:
        view.close_db()
        view.close()
        if language == "fr":
            app.removeTranslator(translator)


@pytest.mark.parametrize("size", [(1280, 820), (1000, 650), (900, 600)])
def test_filter_combos_show_their_whole_all_entry_in_french(size):
    """Issue #327: "Toutes les tonalités" was cut to "Toutes les tonalit"
    because the key combo was sized from 5 characters."""
    from PySide6.QtCore import QTranslator

    from djmidi import i18n
    from djmidi.gui.theme import apply_theme

    app = QApplication.instance()
    translator = QTranslator()
    assert translator.load(str(i18n.translation_file("fr")))
    app.installTranslator(translator)
    apply_theme(app)
    view = MusicLibraryView(db_path=":memory:")
    view.resize(*size)
    view.show()
    try:
        QApplication.processEvents()
        for combo in (view.genre_filter, view.key_filter, view.camelot_filter):
            text = combo.itemText(0)
            assert text.startswith("Tou"), text
            # The arrow and frame take ~30 px on top of the text.
            assert combo.width() >= combo.fontMetrics().horizontalAdvance(text) + 30, (size, text, combo.width())
    finally:
        view.close_db()
        view.close()
        app.removeTranslator(translator)


def _assert_no_button_squeezed(size):
    from PySide6.QtWidgets import QAbstractButton

    from djmidi.gui.theme import apply_theme

    # The compact "?" buttons rely on the app theme (padding 0); apply it here
    # instead of depending on an earlier test having built a MainWindow.
    apply_theme(QApplication.instance())
    view = MusicLibraryView(db_path=":memory:")
    view.resize(*size)
    view.show()
    try:
        for tab in range(view.side_tabs.count()):
            view.side_tabs.setCurrentIndex(tab)
            QApplication.processEvents()
            squeezed = [
                button.text()
                for button in view.findChildren(QAbstractButton)
                if button.isVisible()
                and (
                    button.width() < button.minimumSizeHint().width() - 1
                    or button.height() < button.minimumSizeHint().height() - 1
                )
            ]
            assert squeezed == [], (size, tab, squeezed)
    finally:
        view.close_db()
        view.close()


def _select_paths(view, paths):
    view.table.clearSelection()
    view.select_path(paths[0])
    view.select_paths(paths)


def test_write_tags_to_selection_is_one_undo_step(library):
    view, music, _ = library
    a, b = str(music / "Tek" / "Tribe" / "a.mp3"), str(music / "Tek" / "Tribe" / "b.mp3")
    _select_paths(view, [a, b])
    assert {row.path for row in view.selected_rows()} == {a, b}
    assert view.write_selection_button.isEnabled()
    assert view.write_tags_to_selection({"genre": "Tribe", "album": "Free Party"}) == 2
    for path in (a, b):
        tags = read_metadata(path)
        assert (tags.genre, tags.album) == ("Tribe", "Free Party")
    assert read_metadata(a).title == "Alpha"  # unchecked fields are untouched
    assert {row.path for row in view.selected_rows()} == {a, b}  # selection survives the reload
    assert "2 track(s)" in view.status_label.text()
    assert view.undo_stack.count() == 1
    view.undo_stack.undo()
    assert read_metadata(a).genre == "Techno" and read_metadata(b).album is None



def test_change_history_logs_tag_writes_and_reverts_after_reopen(library, monkeypatch):
    """Issue #261: bulk writes (and their undo) land in the persistent log;
    the Change history window reverts one, skipping a file edited since."""
    view, music, _ = library
    a, b = str(music / "Tek" / "Tribe" / "a.mp3"), str(music / "Tek" / "Tribe" / "b.mp3")
    _select_paths(view, [a, b])
    view.write_tags_to_selection({"genre": "Tribe"})
    [entry] = view.db.list_changes()
    assert entry.kind == "tags" and entry.item_count == 2
    # The session undo stack is gone after a restart; the log is not.
    view.undo_stack.clear()
    write_metadata(b, genre="Edited elsewhere")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    warnings: list[str] = []
    import djmidi.gui.change_history_dialog as history_mod

    monkeypatch.setattr(
        history_mod, "show_list", lambda _p, _t, _m, _h, rows: warnings.extend(cells[1] for cells, _tips in rows)
    )
    dialog = view.show_change_history()
    assert dialog.entries.topLevelItemCount() == 1
    assert dialog.items.topLevelItemCount() == 2
    assert "Genre: Techno → Tribe" in dialog.items.topLevelItem(0).text(1)
    assert dialog.revert_button.isEnabled()
    dialog.revert_button.click()
    assert read_metadata(a).genre == "Techno"
    assert read_metadata(b).genre == "Edited elsewhere"
    assert warnings and "genre changed since" in warnings[0]  # every failure, with its reason
    assert {row.path: row.metadata.genre for row in view.table_model.rows()}[a] == "Techno"
    assert dialog.entries.topLevelItemCount() == 2  # the revert is logged too
    assert view.show_change_history() is dialog
    view.close_db()
    assert view.history_dialog is None


def test_discard_is_logged_in_the_change_history(library, monkeypatch):
    view, music, tmp_path = library
    original = music / "Tek" / "Tribe" / "a.mp3"
    copy = music / "a copy.mp3"
    copy.write_bytes(original.read_bytes())
    view.start_scan()
    view.run_pending_job()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()

    def fake_trash(path: str) -> str:
        target = bin_dir / Path(path).name
        Path(path).rename(target)
        return str(target)

    monkeypatch.setattr(mlv, "trash_file", fake_trash)
    monkeypatch.setattr(mlv, "confirm_trash", lambda *a: True)
    monkeypatch.setattr(mlv, "confirm_list", lambda *a, **k: True)
    monkeypatch.setattr(mlv, "pick_rows", lambda *args, **kwargs: [i for i, c in enumerate(args[5]) if c])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    view.find_duplicates()
    view.run_pending_job()
    view.duplicates_dialog.set_checked(str(copy), True)
    view.duplicates_dialog.trash_button.click()
    [entry] = view.db.list_changes()
    assert entry.kind == "trash"
    dialog = view.show_change_history()
    dialog.revert(entry.id)
    assert copy.is_file()
    assert view.db.get_track_by_path(copy).missing is False

def test_write_tags_to_selection_shows_progress_and_stops_on_cancel(library, monkeypatch):
    """Writing tags to thousands of files is long: every pass gets a progress
    window, and Cancel keeps what's already written (undoable)."""
    view, music, _ = library
    a, b = str(music / "Tek" / "Tribe" / "a.mp3"), str(music / "Tek" / "Tribe" / "b.mp3")
    labels = []

    def fake_progress(label, total, cancellable=True):
        labels.append((label, total, cancellable))
        return lambda done, total, text=None: done < 1 if label == "Writing tags…" else True

    monkeypatch.setattr(view, "_tag_write_progress", fake_progress)
    _select_paths(view, [a, b])
    assert view.write_tags_to_selection({"genre": "Tribe"}) == 1
    assert labels[0] == ("Writing tags…", 2, True)
    assert "Stopped: tags written to 1 of 2" in view.status_label.text()
    assert [read_metadata(p).genre for p in (a, b)].count("Tribe") == 1
    view.undo_stack.undo()
    assert labels[-1][0] == "Restoring tags…"
    assert read_metadata(a).genre == read_metadata(b).genre == "Techno"



def test_reselecting_many_tracks_is_a_single_selection_change(library):
    """After a bulk write the rewritten tracks are re-selected in one
    select() call: row by row, each selection refreshed the Track panel and
    froze the window for minutes on a long list."""
    view, _music, _ = library
    paths = [row.path for row in view.table_model.rows()]
    changes = []
    view.table.selectionModel().selectionChanged.connect(lambda *_: changes.append(1))
    view.select_paths(paths)
    assert len(changes) == 1
    assert {row.path for row in view.selected_rows()} == set(paths)


def test_progress_window_stays_up_while_the_table_reloads(library, monkeypatch):
    view, music, _ = library
    a, b = str(music / "Tek" / "Tribe" / "a.mp3"), str(music / "Tek" / "Tribe" / "b.mp3")
    reported = []

    def fake_progress(label, total, cancellable=True):
        def report(done, total, text=None):
            reported.append((label, done, total, text))
            return True

        return report

    monkeypatch.setattr(view, "_tag_write_progress", fake_progress)
    _select_paths(view, [a, b])
    view.write_tags_to_selection({"genre": "Tribe"})
    read_back = [r for r in reported if r[0] == "Reading tags back…"]
    assert ("Reading tags back…", 2, 3, "Refreshing the table…") in read_back
    assert read_back[-1][1:3] == (3, 3)

def test_tag_write_progress_dialog_counts_files(library):
    view, _music, _ = library
    report = view._tag_write_progress("Writing tags…", 3)
    assert report(1, 3) is True
    from PySide6.QtWidgets import QProgressDialog

    dialog = view.findChildren(QProgressDialog)[-1]
    assert dialog.labelText() == "Writing tags… 1/3" and dialog.value() == 1
    dialog.cancel()
    assert report(2, 3) is False

def test_write_tags_to_selection_skips_unchanged_and_reports_failures(library, monkeypatch):
    view, music, _ = library
    a, c = str(music / "Tek" / "Tribe" / "a.mp3"), str(music / "misc" / "c.mp3")
    _select_paths(view, [a, c])
    assert view.write_tags_to_selection({"genre": "Techno"}) == 1  # a already has it
    assert read_metadata(c).genre == "Techno"
    assert view.write_tags_to_selection({"genre": "Techno"}) == 0
    assert "already have" in view.status_label.text()

    Path(c).write_bytes(b"not audio")
    reports = []
    monkeypatch.setattr(mlv, "show_list", lambda *args, **kwargs: reports.append(args))
    assert view.write_tags_to_selection({"bpm": 140.0}) == 1
    assert reports and "1 failed" in reports[0][2] and reports[0][4][0][0][0] == Path(c).name
    assert read_metadata(a).bpm == 140.0


def test_bulk_tag_dialog_values(library):
    view, music, _ = library
    view.select_path(str(music / "Tek" / "Tribe" / "a.mp3"))
    view.field_edits["genre"].setText("Tribe")
    values = {name: edit.text() for name, edit in view.field_edits.items()}
    dialog = mlv.BulkTagDialog(values, 3, set(view.pending_track_edits()))
    ok = dialog.buttons.button(mlv.QDialogButtonBox.StandardButton.Ok)
    assert dialog.checked_fields() == ["genre"] and ok.isEnabled()
    assert "3 track" in ok.text()
    assert not dialog.edits["title"].isEnabled()
    dialog.checks["comment"].setChecked(True)
    dialog.edits["comment"].setText("")
    assert dialog.values() == {"genre": "Tribe", "comment": None}
    dialog.checks["genre"].setChecked(False)
    dialog.checks["comment"].setChecked(False)
    assert not ok.isEnabled()
    dialog.checks["bpm"].setChecked(True)
    dialog.edits["bpm"].setText("fast")
    with pytest.raises(ValueError):
        dialog.values()


def test_write_selection_button_disabled_without_selection(library):
    view, _, _ = library
    view.table.clearSelection()
    assert not view.write_selection_button.isEnabled()


def _titles(view):
    return sorted(row.title for row in view.visible_rows())


def test_genre_and_key_filters_list_the_library_values(library):
    view, _, _ = library
    genres = [view.genre_filter.itemText(i) for i in range(view.genre_filter.count())]
    keys = [view.key_filter.itemText(i) for i in range(view.key_filter.count())]
    assert genres == [mlv.ALL_GENRES, "Psytrancee", "Techno"]
    assert keys == [mlv.ALL_KEYS, "Am", "C", "Em"]
    view.genre_filter.setCurrentIndex(view.genre_filter.findData("Techno"))
    assert _titles(view) == ["Alpha", "Bravo"]
    view.key_filter.setCurrentIndex(view.key_filter.findData("Em"))
    assert _titles(view) == ["Bravo"]
    assert view.count_label.text() == "1 / 3 tracks"


def test_bpm_range_filter_is_inclusive_and_open_ended(library):
    view, _, _ = library
    view.bpm_min_filter.setValue(172)
    assert _titles(view) == ["Alpha", "Bravo"]
    view.bpm_max_filter.setValue(172)
    assert _titles(view) == ["Alpha"]
    view.bpm_min_filter.setValue(0)
    view.bpm_max_filter.setValue(100)
    assert _titles(view) == ["Charlie"]


def test_camelot_filter_with_and_without_compatible_keys(library):
    view, _, _ = library
    # Alpha Am = 8A, Bravo Em = 9A, Charlie C = 8B.
    view.camelot_filter.setCurrentIndex(view.camelot_filter.findData("8A"))
    assert _titles(view) == ["Alpha"]
    view.camelot_compatible_check.setChecked(True)
    assert _titles(view) == ["Alpha", "Bravo", "Charlie"]
    view.camelot_filter.setCurrentIndex(view.camelot_filter.findData("10A"))
    assert _titles(view) == ["Bravo"]


def test_filters_combine_and_reset(library):
    view, _, _ = library
    view.filter_edit.setText("a")
    view.genre_filter.setCurrentIndex(view.genre_filter.findData("Techno"))
    view.bpm_min_filter.setValue(173)
    assert _titles(view) == ["Bravo"]
    assert view.proxy.has_track_filters()
    view.reset_filters()
    assert _titles(view) == ["Alpha", "Bravo", "Charlie"]
    assert view.filter_edit.text() == "" and view.genre_filter.currentIndex() == 0
    assert view.bpm_min_filter.value() == 0 and not view.proxy.has_track_filters()


def test_value_filters_survive_a_reload(library):
    view, _, _ = library
    view.genre_filter.setCurrentIndex(view.genre_filter.findData("Techno"))
    view.reload()
    assert view.genre_filter.currentData() == "Techno"
    assert _titles(view) == ["Alpha", "Bravo"]


def test_confirm_all_suggestions_records_every_visible_pair(library, monkeypatch):
    """One click confirms every suggested category among the shown tracks
    (each genre becomes an alias), after listing them."""
    view, _music, _ = library
    assert view.pending_suggestions() == {"Psytrancee": "Tek%%PsyTrance"}
    assert view.accept_all_suggestions_button.isEnabled()
    assert view.accept_all_suggestions_button.text() == "Confirm all suggestions (1)"
    # The app offers them at the top too (golden rule audit), not only in the Track panel.
    assert not view._suggestions_row.isHidden()
    assert "1 genre(s)" in view.suggestions_label.text()
    asked = []
    import djmidi.gui.music_library_view as module

    monkeypatch.setattr(module, "confirm_list", lambda _parent, _title, _message, _headers, rows, **_kw: asked.append(rows) or True)
    view.review_suggestions_button.click()
    assert asked[0][0][0] == "Psytrancee"
    rows = {row.title: row for row in view.table_model.rows()}
    assert rows["Charlie"].category == "Tek%%PsyTrance" and rows["Charlie"].category_suggestion is None
    assert view.pending_suggestions() == {} and not view.accept_all_suggestions_button.isEnabled()
    assert view._suggestions_row.isHidden()


def test_confirm_all_suggestions_only_covers_the_filtered_tracks(library):
    view, _music, _ = library
    view.filter_edit.setText("Alpha")
    assert view.pending_suggestions() == {}
    assert view.confirm_all_suggestions() == 0


def test_relink_missing_tracks_flow(library, monkeypatch):
    view, music, _ = library
    old = music / "misc" / "c.mp3"
    new = music / "moved" / "c.mp3"
    new.parent.mkdir()
    old.rename(new)
    playlist = view.db.create_playlist("Set", [str(old)])
    view.start_scan()
    view.run_pending_job()

    reviewed = []
    monkeypatch.setattr(mlv.RelinkDialog, "exec", lambda self: reviewed.append(self) or QDialog.DialogCode.Accepted)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    view.start_relink_search()
    assert view.relink_button.isEnabled() is False
    view.run_pending_job()
    QApplication.processEvents()

    [dialog] = reviewed
    assert [(m.path, c.path) for m, c in dialog.choices()] == [(str(old), str(new))]
    assert view.db.get_track_by_path(old) is None
    assert view.db.playlist_paths(playlist) == [str(new)]
    assert view.table_model.rowCount() == 3
    assert "Relinked 1 track" in view.status_label.text()


def test_relink_with_nothing_missing(library):
    view, _music, _ = library
    view.start_relink_search()
    view.run_pending_job()
    assert view.status_label.text() == "No missing tracks to relink."


def test_relink_dialog_choices():
    def candidate(path, match, indexed=True):
        return RelinkCandidate(path, 1, 1, 1.0, match, indexed=indexed)

    proposals = [
        RelinkProposal(TrackRecord(1, 1, "/old/a.mp3", 1, 1.0, True), [candidate("/new/a.mp3", MATCH_EXACT)], True),
        RelinkProposal(
            TrackRecord(2, 1, "/old/b.mp3", 1, 1.0, True),
            [candidate("/x/b.mp3", MATCH_NAME), candidate("/y/b.mp3", MATCH_NAME, indexed=False)],
        ),
        RelinkProposal(TrackRecord(3, 1, "/old/c.mp3", 1, 1.0, True), []),
    ]
    dialog = mlv.RelinkDialog(proposals)
    ok = dialog.buttons.button(mlv.QDialogButtonBox.StandardButton.Ok)
    assert [c.path for _m, c in dialog.choices()] == ["/new/a.mp3"]
    dialog.set_choice(0, False)
    assert ok.isEnabled() is False
    dialog.set_choice(1, True, candidate_index=1)
    assert [(m.id, c.path) for m, c in dialog.choices()] == [(2, "/y/b.mp3")]
    assert dialog.tree.topLevelItem(1).text(2) == "Same name, other size (not scanned yet)"
    assert dialog.tree.topLevelItem(2).text(1) == "No matching file found"


def test_find_duplicates_without_scan_asks_for_one():
    view = MusicLibraryView(db_path=":memory:")
    view.find_duplicates()
    assert view.duplicates_dialog is None
    assert "Scan" in view.status_label.text()
    view.close_db()


def test_find_duplicates_opens_read_only_dialog(library, monkeypatch):
    """Issue #184: exact copies and same-artist+title tracks are listed,
    revealable in Finder, and no file is touched."""
    from djmidi.gui import duplicates_dialog

    view, music, _ = library
    original = music / "Tek" / "Tribe" / "a.mp3"
    copy = music / "copies" / "a copy.mp3"
    copy.parent.mkdir()
    copy.write_bytes(original.read_bytes())
    _mp3(music / "misc" / "alpha2.mp3", title="Alpha (Original Mix)", artist="ZED")
    view.start_scan()
    view.run_pending_job()
    before = {p: p.read_bytes() for p in music.rglob("*.mp3")}

    view.find_duplicates()
    assert view.is_busy()
    assert not view.duplicates_button.isEnabled()
    view.run_pending_job()
    assert view.duplicates_button.isEnabled()
    dialog = view.duplicates_dialog
    assert dialog is not None and dialog.isVisible()
    exact = [g for g in dialog.groups if g.tier == "exact"]
    by_meta = [g for g in dialog.groups if g.tier == "metadata"]
    assert [g.paths for g in exact] == [tuple(sorted((str(original), str(copy))))]
    assert [len(g.paths) for g in by_meta] == [3]
    assert "1 group(s) of identical files" in view.status_label.text()

    items = dialog.file_items()
    assert len(items) == 5
    assert {item.text(1) for item in items} == {"MP3"}
    group_item = items[0].parent()
    group_item.setExpanded(True)
    assert all(group_item.child(i).text(3) != "…" for i in range(group_item.childCount()))

    revealed: list[str] = []
    monkeypatch.setattr(duplicates_dialog, "reveal_in_file_manager", revealed.append)
    assert not dialog.reveal_button.isEnabled()
    dialog.tree.setCurrentItem(items[0])
    assert dialog.reveal_button.isEnabled()
    dialog.reveal_button.click()
    assert revealed == [items[0].data(0, duplicates_dialog.PATH_ROLE)]
    # Read-only: every file is still there, byte for byte.
    assert {p: p.read_bytes() for p in music.rglob("*.mp3")} == before

    view.find_duplicates()
    view.run_pending_job()
    assert view.duplicates_dialog is not dialog


def test_find_duplicates_lists_other_versions_as_suggestions(library, monkeypatch):
    """Issue #257: radio edit / extended versions of one song are listed in
    their own section, with their titles, and can never be ticked."""
    from PySide6.QtCore import Qt

    from djmidi.gui import duplicates_dialog

    view, music, _ = library
    radio = _mp3(music / "misc" / "alpha radio.mp3", title="Alpha (Radio Edit)", artist="Zed")
    extended = _mp3(music / "misc" / "alpha ext.mp3", title="Alpha [Extended Mix]", artist="ZED")
    view.start_scan()
    view.run_pending_job()

    view.find_duplicates()
    view.run_pending_job()
    dialog = view.duplicates_dialog
    versions = [g for g in dialog.groups if g.tier == "versions"]
    assert len(versions) == 1
    assert set(versions[0].paths) == {str(music / "Tek" / "Tribe" / "a.mp3"), str(radio), str(extended)}
    assert "1 song(s) with other versions" in view.status_label.text()
    assert "1 song(s) with several versions" in dialog.summary_label.text()

    version_items = [item for item in dialog.file_items() if "—" in item.text(0)]
    assert {item.text(0).split(" — ")[0] for item in version_items} == {
        "Alpha",
        "Alpha (Radio Edit)",
        "Alpha [Extended Mix]",
    }
    assert not any(item.flags() & Qt.ItemFlag.ItemIsUserCheckable for item in version_items)
    dialog.set_checked(str(radio), True)
    assert dialog.checked_paths() == []
    assert not dialog.trash_button.isEnabled()

    revealed: list[str] = []
    monkeypatch.setattr(duplicates_dialog, "reveal_in_file_manager", revealed.append)
    dialog._reveal(version_items[0])
    assert revealed == [version_items[0].data(0, duplicates_dialog.PATH_ROLE)]

    # A version moved away elsewhere leaves a two-version group; a second one
    # removes the suggestion.
    dialog.remove_paths([str(radio)])
    assert [len(g.paths) for g in dialog.groups if g.tier == "versions"] == [2]
    dialog.remove_paths([str(extended)])
    assert not [g for g in dialog.groups if g.tier == "versions"]


def test_discard_duplicates_moves_ticked_copies_to_trash(library, monkeypatch):
    """Issue #208: ticked copies go to the (here fake, tmp_path) Trash after
    a confirmation, a group keeping no copy is refused, moved rows turn
    missing and playlists can follow the kept copy."""
    from PySide6.QtCore import Qt

    view, music, tmp_path = library
    original = music / "Tek" / "Tribe" / "a.mp3"
    copy = music / "copies" / "a copy.mp3"
    copy.parent.mkdir()
    copy.write_bytes(original.read_bytes())
    view.start_scan()
    view.run_pending_job()
    playlist = view.db.create_playlist("Friday", [str(copy), str(music / "misc" / "c.mp3")])

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()

    def fake_trash(path: str) -> bool:
        Path(path).rename(bin_dir / Path(path).name)
        return True

    monkeypatch.setattr(mlv, "trash_file", fake_trash)
    questions: list[str] = []
    warnings: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda _p, _t, text, *a, **k: questions.append(text) or QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, _t, text, *a, **k: warnings.append(text))
    confirmations: list[list[tuple[str, str]]] = []
    monkeypatch.setattr(mlv, "confirm_trash", lambda _p, discards: confirmations.append(list(discards)) or True)
    reports: list[tuple] = []
    monkeypatch.setattr(mlv, "show_list", lambda *args, **kwargs: reports.append(args))
    lists: list[tuple] = []
    monkeypatch.setattr(mlv, "confirm_list", lambda *args, **kwargs: lists.append(args) or True)
    monkeypatch.setattr(
        mlv, "pick_rows", lambda *args, **kwargs: lists.append(args) or [i for i, c in enumerate(args[5]) if c]
    )

    view.find_duplicates()
    view.run_pending_job()
    dialog = view.duplicates_dialog
    assert not dialog.trash_button.isEnabled()

    # Ticking every copy of the exact group is refused; nothing moves.
    dialog.set_checked(str(original), True)
    dialog.set_checked(str(copy), True)
    assert dialog.trash_button.isEnabled()
    dialog.trash_button.click()
    assert reports and "untick at least one" in reports[0][2]
    assert confirmations == [] and lists == []
    assert original.is_file() and copy.is_file()

    dialog.set_checked(str(original), False)
    assert dialog.checked_paths() == [str(copy)]
    dialog.trash_button.click()
    assert confirmations == [[(str(copy), str(original))]]
    assert lists == []  # this app's playlists follow the kept copy without a question
    assert not copy.exists() and (bin_dir / "a copy.mp3").is_file()
    assert original.is_file()
    assert view.db.playlist_paths(playlist) == [str(original), str(music / "misc" / "c.mp3")]
    assert view.db.get_track_by_path(copy) is None
    assert "Moved 1 duplicate(s) to the Trash." in view.status_label.text()
    assert all(item.data(0, Qt.ItemDataRole.UserRole + 1) != str(copy) for item in dialog.file_items())
    assert [g for g in dialog.groups if g.tier == "exact"] == []


def test_discard_duplicates_cancelled_or_without_playlists(library, monkeypatch):
    view, music, _ = library
    original = music / "Tek" / "Tribe" / "a.mp3"
    copy = music / "a copy.mp3"
    copy.write_bytes(original.read_bytes())
    view.start_scan()
    view.run_pending_job()
    moved: list[str] = []
    monkeypatch.setattr(mlv, "trash_file", lambda path: moved.append(path) or Path(path).unlink() is None)
    answers = [False]
    monkeypatch.setattr(mlv, "confirm_trash", lambda *a: answers.pop(0))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    view.find_duplicates()
    view.run_pending_job()
    view.duplicates_dialog.set_checked(str(copy), True)
    view.duplicates_dialog.trash_button.click()
    assert moved == [] and copy.is_file()

    answers.append(True)
    view.duplicates_dialog.trash_button.click()
    # No playlist lists the copy: no second question; the row stays, missing.
    assert moved == [str(copy)] and answers == []
    assert view.db.get_track_by_path(copy).missing is True


def test_format_size():
    from djmidi.gui.duplicates_dialog import format_size

    assert format_size(None) == ""
    assert format_size(512) == "512 B"
    assert format_size(2048) == "2.0 KB"
    assert format_size(5 * 1024**3) == "5.0 GB"


def test_compare_playlist_with_serato_crate(library, monkeypatch):
    view, music, tmp_path = library
    a, b, c = (str(p) for p in (music / "Tek/Tribe/a.mp3", music / "Tek/Tribe/b.mp3", music / "misc/c.mp3"))
    crate = tmp_path / "Friday.crate"
    workspace.export_serato_crate(crate, [c, a])
    # A crate's paths resolve through the volume root (macOS tmp dirs live
    # behind a /private symlink), so build the app playlist from what the
    # crate reads back plus one track it doesn't list.
    c_crate, a_crate = workspace.read_serato_crate(crate)
    view.create_playlist("Set", [a_crate, b, c_crate])
    view.playlist_list.setCurrentRow(0)
    before = crate.read_bytes()
    shown = []
    monkeypatch.setattr(mlv.QFileDialog, "getOpenFileName", lambda *a, **k: (str(crate), ""))
    monkeypatch.setattr(mlv.PlaylistCompareDialog, "exec", lambda self: shown.append(self) or 0)
    view._on_compare_serato_clicked()
    dialog = shown[0]
    assert "Friday" in dialog.summary_label.text()
    assert crate.read_bytes() == before  # read-only
    assert dialog.only_app_list.count() == 1 and "b.mp3" in dialog.only_app_list.item(0).toolTip()
    assert dialog.moved_list.count() == 1 and "#1 → #2" in dialog.moved_list.item(0).text()
    assert not dialog.only_other_list.isEnabled()
    assert "1 moved" in view.status_label.text()


def test_compare_playlist_with_traktor_playlist(library, monkeypatch, tmp_path):
    view, music, _ = library
    track = str(music / "misc" / "c.mp3")
    view.create_playlist("Set", [track])
    view.playlist_list.setCurrentRow(0)
    nml = tmp_path / "Set.nml"
    workspace.export_traktor_playlist(nml, "Set", [track])
    monkeypatch.setattr(mlv.QFileDialog, "getOpenFileName", lambda *a, **k: (str(nml), ""))
    shown = []
    monkeypatch.setattr(mlv.PlaylistCompareDialog, "exec", lambda self: shown.append(self) or 0)
    view._on_compare_traktor_clicked()
    assert "same 1 track" in shown[0].summary_label.text()
    assert "Charlie" in shown[0].summary_label.text() or "matches" in view.status_label.text()


def test_compare_traktor_picks_among_several_playlists(library, monkeypatch):
    view, music, _ = library
    a, c = str(music / "Tek/Tribe/a.mp3"), str(music / "misc/c.mp3")
    playlist_id = view.create_playlist("Two", [a, c])
    view.playlist_list.setCurrentRow(0)
    monkeypatch.setattr(mlv.QFileDialog, "getOpenFileName", lambda *a, **k: ("x.nml", ""))
    monkeypatch.setattr(workspace, "read_traktor_playlists", lambda path: {"One": [a], "Two": [c, a]})
    asked = []

    def get_item(_parent, _title, _label, names, start, _editable):
        asked.append(names[start])
        return "Two", True

    monkeypatch.setattr(QInputDialog, "getItem", get_item)
    results = []
    monkeypatch.setattr(view, "compare_playlist", lambda *args: results.append(args))
    view._on_compare_traktor_clicked()
    assert asked == ["Two"]  # the same-name playlist is preselected
    assert results == [(playlist_id, "Traktor “Two”", [c, a])]


def test_compare_without_selection_or_on_bad_file(library, monkeypatch):
    view, _, tmp_path = library
    view._on_compare_serato_clicked()
    assert "Select a playlist" in view.status_label.text()
    view.create_playlist("Set", [])
    view.playlist_list.setCurrentRow(0)
    bad = tmp_path / "bad.nml"
    bad.write_text("not xml")
    warned = []
    monkeypatch.setattr(mlv.QFileDialog, "getOpenFileName", lambda *a, **k: (str(bad), ""))
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a))
    view._on_compare_traktor_clicked()
    assert warned
def test_history_panel_lists_sessions_and_never_played(library):
    """Issue #227: Serato history read-only, never-played tracks selectable."""
    import struct

    from djmidi.library import history
    from djmidi.library.serato_library import write_chunks

    view, music, tmp_path = library
    played = str(music / "Tek" / "Tribe" / "a.mp3")

    def field(field_id: int, value: bytes) -> bytes:
        return struct.pack(">II", field_id, len(value)) + value

    row = b"".join(
        [
            field(2, (played + "\0").encode("utf-16-be")),
            field(6, "Alpha\0".encode("utf-16-be")),
            field(28, struct.pack(">Q", 1_700_000_000)),
            field(31, struct.pack(">I", 1)),
            field(50, b"\x01"),
        ]
    )
    sessions = tmp_path / "Sessions"
    sessions.mkdir()
    session_file = sessions / "1.session"
    session_file.write_bytes(write_chunks([("vrsn", b""), ("oent", write_chunks([("adat", row)]))]))
    before = session_file.read_bytes()

    assert view.load_history({history.SOURCE_SERATO: sessions}) == 1
    assert session_file.read_bytes() == before
    assert view.side_tabs.tabText(view.side_tabs.currentIndex()) == "History"
    assert view.history_tree.topLevelItemCount() == 1
    child = view.history_tree.topLevelItem(0).child(0)
    assert child.data(0, mlv.Qt.ItemDataRole.UserRole) == played
    assert "1 play(s) of 1 track(s)" in view.history_summary.text()
    assert "2 of 3 indexed track(s) never played" in view.history_summary.text()

    assert view.select_never_played() == 2
    assert {row.title for row in view.selected_rows()} == {"Bravo", "Charlie"}

    view._on_history_item_activated(child, 0)
    assert view._current_row().title == "Alpha"


def test_gig_journal_add_edit_and_delete(library):
    view, _music, _ = library

    view.journal_text.setPlainText("   ")
    view._on_journal_save_clicked()
    assert view.journal_list.count() == 0
    assert "Write something" in view.status_label.text()

    view.journal_text.setPlainText("Great crowd, long intro on track 3")
    view._on_journal_save_clicked()
    assert view.journal_list.count() == 1
    assert "Great crowd" in view.journal_list.item(0).text()
    assert view.journal_text.toPlainText() == ""  # cleared after adding
    assert view.journal_save_button.text() == "Add journal entry"

    view._on_journal_entry_activated(view.journal_list.item(0))
    assert view.journal_text.toPlainText() == "Great crowd, long intro on track 3"
    assert view.journal_save_button.text() == "Save changes"
    view.journal_text.setPlainText("Great crowd, long intro on track 3 -- fix next time")
    view._on_journal_save_clicked()
    assert view.journal_list.count() == 1
    assert "fix next time" in view.journal_list.item(0).text()
    assert view.journal_save_button.text() == "Add journal entry"

    view.journal_list.item(0).setSelected(True)
    view._on_journal_delete_clicked()
    assert view.journal_list.count() == 0
    assert "1 journal entry(ies) deleted" in view.status_label.text()


def test_gig_journal_delete_without_selection_asks_first(library):
    view, _music, _ = library
    view._on_journal_delete_clicked()
    assert "Select a journal entry" in view.status_label.text()


def test_gig_journal_survives_closing_and_reopening_the_tab(tmp_path):
    from djmidi.library import gig_journal

    db_path = tmp_path / "library.sqlite3"
    view = mlv.MusicLibraryView(db_path=db_path)
    view.ensure_open()
    view.journal_text.setPlainText("Remember the opener")
    view._on_journal_save_clicked()
    view.close_db()

    reopened = mlv.MusicLibraryView(db_path=db_path)
    try:
        reopened.ensure_open()
        assert [entry.note for entry in gig_journal.list_entries(reopened._db)] == ["Remember the opener"]
        assert reopened.journal_list.count() == 1
    finally:
        reopened.close_db()
        reopened.deleteLater()


def test_organize_files_button_enabled_only_with_a_confirmed_category(library):
    view, _music, _ = library
    by_title = _paths_by_title(view)
    view.select_path(by_title["Alpha"])  # "Tek%%Tribe", a confirmed match
    assert view.organize_files_button.isEnabled()
    view.table.clearSelection()
    view.select_path(by_title["Charlie"])  # only a fuzzy suggestion
    assert not view.organize_files_button.isEnabled()


def test_organize_files_moves_a_misfiled_track_and_undo_restores(tmp_path):
    music = tmp_path / "music"
    # Folder hint only reads the first two segments, so this still resolves
    # "Tek%%Tribe" even though the file itself sits one level too deep.
    misfiled = _mp3(music / "Tek" / "Tribe" / "Old" / "d.mp3", title="Delta", artist="W", bpm="140", key="G")
    view = mlv.MusicLibraryView(db_path=":memory:")
    view.add_root(music)
    view.start_scan()
    view.run_pending_job()
    try:
        row = next(r for r in view.table_model.rows() if r.title == "Delta")
        assert row.category == "Tek%%Tribe"
        view.select_path(row.path)
        playlist = view.db.create_playlist("Friday", [str(misfiled)])

        plan = organize.plan_from_rows(view.db, [row])
        target = str(music / "Tek" / "Tribe" / "d.mp3")
        assert plan.moves == [(str(misfiled), target)]

        moved = view.organize_files(plan.moves)
        assert moved == [(str(misfiled), target)]
        assert Path(target).is_file() and not misfiled.exists()
        assert "Moved 1 file(s)" in view.status_label.text()
        assert view.db.playlist_paths(playlist) == [target]
        assert [r.path for r in view.table_model.rows()] == [target]

        view.undo_stack.undo()
        assert misfiled.is_file() and not Path(target).exists()
        assert view.db.playlist_paths(playlist) == [str(misfiled)]
    finally:
        view.close_db()
        view.deleteLater()


def test_organize_files_dialog_previews_before_accepting(tmp_path):
    from djmidi.gui.organize_files_dialog import OrganizeFilesDialog

    music = tmp_path / "music"
    misfiled = _mp3(music / "Tek" / "Tribe" / "Old" / "d.mp3", title="Delta", artist="W", bpm="140", key="G")
    view = mlv.MusicLibraryView(db_path=":memory:")
    view.add_root(music)
    view.start_scan()
    view.run_pending_job()
    try:
        row = next(r for r in view.table_model.rows() if r.title == "Delta")
        dialog = OrganizeFilesDialog(lambda: organize.plan_from_rows(view.db, [row]))
        assert dialog.moves() == [(str(misfiled), str(music / "Tek" / "Tribe" / "d.mp3"))]
        assert dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled()
        # File name and folders in their own columns, so the part that
        # changes is readable (a full path showed only its common prefix).
        first = dialog.tree.topLevelItem(0)
        assert first.text(0) == "Move"
        assert first.text(1) == "d.mp3"
        assert first.text(2) == str(misfiled.parent)
        assert first.text(3) == str(music / "Tek" / "Tribe")
        assert dialog.tree.textElideMode() == Qt.TextElideMode.ElideLeft
        dialog.close()
    finally:
        view.close_db()
        view.deleteLater()


def test_history_without_default_folders_explains(library, monkeypatch):
    from djmidi.library import history

    view, _music, _ = library
    monkeypatch.setattr(history, "default_history_dirs", dict)
    view._on_load_history_clicked()
    assert "Load from folder" in view.history_summary.text()
    assert not view.select_never_played_button.isEnabled()
def test_health_report_without_scan_asks_for_one():
    view = MusicLibraryView(db_path=":memory:")
    view.start_health_report()
    assert view.health_dialog is None
    assert "Scan" in view.status_label.text()
    view.close_db()


def test_health_report_lists_filters_and_exports(library, monkeypatch, tmp_path):
    """Issue #225: a read-only report of problem files, filterable by issue
    kind and text, exportable to CSV, and linked back to the table."""
    import csv

    from djmidi.gui import health_report_dialog
    from djmidi.library import health

    view, music, _ = library
    empty = music / "misc" / "empty.mp3"
    empty.write_bytes(b"")
    corrupt = music / "misc" / "corrupt.mp3"
    corrupt.write_bytes(b"not audio" * 50)
    view.start_scan()
    view.run_pending_job()
    before = {p: p.read_bytes() for p in music.rglob("*.mp3")}

    view.start_health_report()
    assert view.is_busy() and not view.health_button.isEnabled()
    view.run_pending_job()
    assert view.health_button.isEnabled()
    dialog = view.health_dialog
    assert dialog is not None and dialog.isVisible()
    report = dialog.report
    assert report.checked == 5
    by_path: dict[str, list[str]] = {}
    for issue in report.issues:
        by_path.setdefault(issue.path, []).append(issue.kind)
    assert by_path[str(empty)] == [health.ISSUE_ZERO_LENGTH]
    assert by_path[str(corrupt)] == [health.ISSUE_UNREADABLE]
    # The fixture's MP3s are 128 kbps and tagged, without a cover.
    assert sorted(by_path[str(music / "misc" / "c.mp3")]) == sorted(
        [health.ISSUE_NO_ARTWORK, health.ISSUE_LOW_BITRATE]
    )
    assert "5 of 5 file(s) with at least one issue" in view.status_label.text()
    assert {p: p.read_bytes() for p in music.rglob("*.mp3")} == before

    assert dialog.model.rowCount() == len(report.issues)
    for kind, checkbox in dialog.kind_checkboxes.items():
        checkbox.setChecked(kind == health.ISSUE_ZERO_LENGTH)
    assert [i.path for i in dialog.visible_issues()] == [str(empty)]
    for checkbox in dialog.kind_checkboxes.values():
        checkbox.setChecked(True)
    dialog.filter_edit.setText("tribe")
    assert {i.path for i in dialog.visible_issues()} == {
        str(music / "Tek" / "Tribe" / "a.mp3"),
        str(music / "Tek" / "Tribe" / "b.mp3"),
    }
    assert not dialog.kind_checkboxes[health.ISSUE_EMPTY_TITLE].isEnabled()

    target = tmp_path / "health.csv"
    assert dialog.export_to(str(target)) == 4
    with open(target, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["path", "issue", "detail"] and len(rows) == 5

    monkeypatch.setattr(
        health_report_dialog.QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path / "ui.csv"), "")
    )
    dialog.export_button.click()
    assert (tmp_path / "ui.csv").exists()

    revealed: list[str] = []
    monkeypatch.setattr(health_report_dialog, "reveal_in_file_manager", revealed.append)
    assert not dialog.show_button.isEnabled()
    dialog.table.setCurrentIndex(dialog.model.index(0, 0))
    assert dialog.show_button.isEnabled()
    target_path = dialog.current_issue().path
    dialog.reveal_button.click()
    assert revealed == [target_path]
    # A table filter hiding the track is cleared to show it.
    view.filter_edit.setText("charlie")
    dialog.show_button.click()
    assert view._current_row().path == target_path
    assert view.filter_edit.text() == ""

    view.start_health_report()
    view.run_pending_job()
    assert view.health_dialog is not dialog
# --- background BPM/key analysis (issue #224) ----------------------------


@pytest.fixture
def untagged_library(tmp_path):
    music = tmp_path / "music"
    _mp3(music / "tagged.mp3", title="Tagged", bpm="172", key="Am")
    _mp3(music / "bare.mp3", title="Bare")
    view = MusicLibraryView(db_path=":memory:")
    view.add_root(music)
    view.start_scan()
    view.run_pending_job()
    yield view, music
    view.close_db()


def test_analyse_button_explains_when_librosa_is_missing(monkeypatch):
    monkeypatch.setattr(mlv, "analysis_available", lambda: False)
    view = MusicLibraryView(db_path=":memory:")
    assert not view.analyse_button.isEnabled()
    assert "analysis" in view.analyse_button.toolTip()
    view.start_analysis()
    assert not view.is_busy()
    view.close_db()


def test_analysis_job_stores_suggestions_without_writing_files(untagged_library):
    view, music = untagged_library
    bare = str(music / "bare.mp3")
    view.start_analysis(analyser=lambda path, want_bpm, want_key: (140.0, "Dm"))
    assert view.is_analysing()
    assert view.analyse_button.text() == "Stop analysis"
    view.run_pending_job()
    assert not view.is_busy()
    assert view.analyse_button.text() == "Analyse BPM/key"
    assert "estimates for 1 of 1" in view.status_label.text()
    row = next(row for row in view.table_model.rows() if row.path == bare)
    assert (row.bpm_suggestion, row.key_suggestion) == (140.0, "Dm")
    assert read_metadata(bare).bpm is None
    # Shown as "? value" in the BPM / Key / Camelot cells, amber.
    source_row = view.table_model.rows().index(row)
    cell = view.table_model.index(source_row, mlv._COLUMN_INDEX["bpm"])
    assert cell.data() == "? 140"
    assert view.table_model.index(source_row, mlv._COLUMN_INDEX["camelot"]).data() == "? 7A"
    # Nothing left to analyse on a second run.
    view.start_analysis(analyser=lambda *args: pytest.fail("should not re-analyse"))
    assert not view.is_busy()


def test_stopping_the_analysis_keeps_what_was_found(untagged_library):
    view, music = untagged_library
    _mp3(music / "bare2.mp3", title="Bare 2")
    view.start_scan()
    view.run_pending_job()
    view.start_analysis(analyser=lambda path, want_bpm, want_key: (140.0, None))
    view._job_timer.stop()  # step by hand: a whole slice would finish both
    while not view.db.analysis_suggestions():  # until the first track is recorded
        next(view._job)
    view.stop_analysis()
    assert not view.is_busy()
    assert "stopped" in view.status_label.text()
    assert sum(row.bpm_suggestion is not None for row in view.table_model.rows()) == 1


def test_apply_analysis_suggestions_is_one_undoable_write(untagged_library):
    view, music = untagged_library
    bare, tagged = str(music / "bare.mp3"), str(music / "tagged.mp3")
    view.start_analysis(analyser=lambda path, want_bpm, want_key: (140.0, "Dm"))
    view.run_pending_job()
    _select_paths(view, [bare, tagged])
    assert view.apply_analysis_button.isEnabled()
    assert view.apply_analysis_suggestions() == 1
    tags = read_metadata(bare)
    assert (tags.bpm, tags.key) == (140.0, "Dm")
    assert read_metadata(tagged).bpm == 172.0  # tagged tracks are never overwritten
    row = next(row for row in view.table_model.rows() if row.path == bare)
    assert not row.has_analysis_suggestion  # the tag now holds the value
    view.undo_stack.undo()
    tags = read_metadata(bare)
    assert (tags.bpm, tags.key) == (None, None)
    # The estimate survives this app's own tag writes, so undo brings it back.
    row = next(row for row in view.table_model.rows() if row.path == bare)
    assert (row.bpm_suggestion, row.key_suggestion) == (140.0, "Dm")
# --- Set panel (issue #221) ----------------------------------------------


def _paths_by_title(view) -> dict[str, str]:
    return {row.title: row.path for row in view.table_model.rows()}


def test_set_panel_flags_incompatible_transitions(library):
    view, _music, _ = library
    panel = view.set_panel
    by_title = _paths_by_title(view)
    panel.insert_paths([by_title["Alpha"], by_title["Bravo"], by_title["Charlie"]])
    assert [t.status for t in panel.transitions] == ["ok", "incompatible"]
    assert panel.list.count() == 3
    assert panel.list.item(1).text().startswith("2. Yan — Bravo")
    assert panel.list.item(2).text().startswith("⚠ 3. Xu — Charlie")
    assert "BPM jump" in panel.list.item(2).toolTip()
    assert "1 incompatible transition(s)" in panel.summary_label.text()
    assert len(panel.curve.tracks) == 3
    # Dropping Charlie first leaves only compatible transitions.
    panel.list.item(2).setSelected(True)
    panel.move_selected(-5)
    assert panel.paths()[0] == by_title["Charlie"]
    assert panel.list.item(0).isSelected()
    assert [t.status for t in panel.transitions] == ["incompatible", "ok"]


def test_set_panel_drag_payload_and_internal_reorder(library):
    view, _music, _ = library
    panel = view.set_panel
    indexes = [view.table_model.index(row, 0) for row in range(view.table_model.rowCount())]
    mime = view.table_model.mimeData(indexes)
    paths = decode_paths(mime.data(SET_TRACKS_MIME).data())
    assert paths == [row.path for row in view.table_model.rows()]
    assert view.table_model.flags(indexes[0]) & Qt.ItemFlag.ItemIsDragEnabled
    panel.list.pathsDropped.emit(paths[:2], 0)
    panel.list.pathsDropped.emit([paths[2], paths[0]], 1)
    assert panel.paths() == [paths[0], paths[2], paths[1]]
    # An internal drag reorders the widget; the panel follows its order.
    item = panel.list.takeItem(0)
    panel.list.insertItem(2, item)
    panel.list.orderChanged.emit()
    assert panel.paths() == [paths[2], paths[1], paths[0]]


def test_set_draft_survives_reopen_and_saves_as_playlist(tmp_path, monkeypatch):
    music = tmp_path / "music"
    a = _mp3(music / "a.mp3", title="Alpha", bpm="140", key="Am")
    b = _mp3(music / "b.mp3", title="Bravo", bpm="141", key="Em")
    db_path = tmp_path / "library.sqlite3"
    view = MusicLibraryView(db_path=db_path)
    view.add_root(music)
    view.start_scan()
    view.run_pending_job()
    view.set_panel.insert_paths([str(b), str(a)])
    view.set_panel.tolerance_spin.setValue(3.0)
    view.close_db()

    reopened = MusicLibraryView(db_path=db_path)
    reopened.ensure_open()
    panel = reopened.set_panel
    assert panel.paths() == [str(b), str(a)]
    assert panel.tolerance_spin.value() == 3.0
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Friday", True))
    panel.save_button.click()
    record = next(p for p in reopened.db.list_playlists() if p.name == "Friday")
    assert record.source == "set"
    assert reopened.db.playlist_paths(record.id) == [str(b), str(a)]
    # Loading a playlist replaces the draft.
    panel.clear()
    assert panel.paths() == []
    panel.load_button.click()
    assert panel.paths() == [str(b), str(a)]
    crate = tmp_path / "out.crate"
    panel.export_crate(str(crate))
    assert [Path(p).name for p in parse_crate(crate)] == ["b.mp3", "a.mp3"]
    reopened.close_db()


# --- Rename files… (issue #260): every file renamed lives under tmp_path ---


def test_rename_files_flow_with_undo_and_csv(library, monkeypatch):
    view, music, tmp_path = library
    tribe = music / "Tek" / "Tribe"
    playlist = view.db.create_playlist("Friday", [str(tribe / "a.mp3")])
    view.select_paths([str(tribe / "a.mp3"), str(tribe / "b.mp3")])
    assert view.rename_files_button.isEnabled()

    shown = []

    def accept(dialog):
        shown.append(dialog)
        dialog.template_edit.setText("{artist} - {title} ({camelot})")
        return QDialog.DialogCode.Accepted

    csv_path = tmp_path / "renamed.csv"
    monkeypatch.setattr(mlv.RenameFilesDialog, "exec", accept)
    monkeypatch.setattr(mlv.QFileDialog, "getSaveFileName", lambda *a, **k: (str(csv_path), ""))
    view._on_rename_files_clicked()

    [dialog] = shown
    assert dialog.tree.topLevelItemCount() == 2
    new_a, new_b = tribe / "Zed - Alpha (8A).mp3", tribe / "Yan - Bravo (9A).mp3"
    assert new_a.is_file() and new_b.is_file()
    assert not (tribe / "a.mp3").exists()
    paths = {row.path for row in view.table_model.rows()}
    assert {str(new_a), str(new_b)} <= paths and str(tribe / "a.mp3") not in paths
    assert {row.path for row in view.selected_rows()} == {str(new_a), str(new_b)}
    assert view.db.playlist_paths(playlist) == [str(new_a)]
    assert f"{tribe / 'a.mp3'},{new_a}" in csv_path.read_text(encoding="utf-8-sig").splitlines()
    assert view.db.get_setting("rename_template") == "{artist} - {title} ({camelot})"

    view.undo_stack.undo()
    assert (tribe / "a.mp3").is_file() and (tribe / "b.mp3").is_file()
    assert not new_a.exists()
    assert view.db.playlist_paths(playlist) == [str(tribe / "a.mp3")]
    view.undo_stack.redo()
    assert new_a.is_file()

    # Issue #279: each pass is in the change history, and reverting the
    # latest one from there moves the files back and relinks playlists.
    changes = view.db.list_changes()
    assert [c.summary for c in changes] == ["Rename 2 file(s)", "Undo: Rename 2 file(s)", "Rename 2 file(s)"]
    assert all(c.kind == "rename" for c in changes)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    view.show_change_history().revert(changes[0].id)
    assert (tribe / "a.mp3").is_file() and not new_a.exists()
    assert view.db.playlist_paths(playlist) == [str(tribe / "a.mp3")]


def test_rename_files_reports_failures_and_skips_empty_batches(library, monkeypatch):
    view, music, _tmp = library
    warnings = []
    # The failures are listed in full (gui/list_dialog): message, then each row.
    monkeypatch.setattr(
        mlv, "show_list", lambda _p, _t, message, _h, rows, *a, **k: warnings.append(message + " " + str(rows))
    )
    assert view.rename_files([]) == []
    gone = music / "misc" / "gone.mp3"
    assert view.rename_files([(str(gone), str(music / "misc" / "x.mp3"))]) == []
    assert "file not found" in warnings[0]
    assert view.undo_stack.count() == 0
    assert view.db.list_changes() == []


def test_rename_dialog_preview_and_template_errors(library):
    view, music, _tmp = library
    paths = [str(music / "Tek" / "Tribe" / "a.mp3"), str(music / "misc" / "c.mp3")]
    dialog = mlv.RenameFilesDialog(lambda text: mlv.rename.plan_from_db(view.db, paths, text), "{artist} - {album}")
    ok = dialog.buttons.button(mlv.QDialogButtonBox.StandardButton.Ok)
    assert ok.isEnabled() is False
    assert dialog.tree.topLevelItem(0).text(2) == "Skipped: no album tag"
    dialog.template_edit.setText("{artist} - {title}")
    assert ok.isEnabled() and ok.text() == "Rename 2 file(s)"
    assert dialog.tree.topLevelItem(1).text(1) == "Xu - Charlie.mp3"
    dialog.template_edit.setText("{artist}/{title}")
    assert ok.isEnabled() is False
    assert "/" in dialog.summary_label.text()
    assert dialog.renames() == []
def _png_file(path: Path) -> Path:
    from PySide6.QtGui import QImage

    image = QImage(4, 4, QImage.Format.Format_RGB32)
    image.fill(0xFF3366)
    assert image.save(str(path), "PNG")
    return path


def test_cover_art_set_remove_and_undo(library, monkeypatch):
    from djmidi.library.cover_art import read_cover_art

    view, music, tmp_path = library
    path = str(music / "Tek" / "Tribe" / "a.mp3")
    view.select_path(path)
    assert view.cover_label.text() == "No cover"
    assert view.set_cover_button.isEnabled()
    assert not view.remove_cover_button.isEnabled()

    image = _png_file(tmp_path / "cover.png")
    assert view.set_cover_from_file(str(image))
    assert read_cover_art(path).data == image.read_bytes()
    assert not view.cover_label.pixmap().isNull()
    assert view.remove_cover_button.isEnabled()
    assert read_metadata(path).title == "Alpha"

    assert view.remove_cover()
    assert read_cover_art(path) is None
    view.undo_stack.undo()
    assert read_cover_art(path).data == image.read_bytes()
    view.undo_stack.undo()
    assert read_cover_art(path) is None
    assert view.cover_label.text() == "No cover"
    view.undo_stack.redo()
    assert read_cover_art(path).data == image.read_bytes()

    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args))
    bad = tmp_path / "cover.gif"
    bad.write_bytes(b"GIF89a" + b"\x00" * 10)
    assert not view.set_cover_from_file(str(bad))
    assert warnings


def test_cover_writes_are_logged_and_revertible_from_the_history(library, monkeypatch):
    """Issue #279: set, remove and every undo/redo pass land in the change
    history; reverting restores the previous cover from the log."""
    from djmidi.library.cover_art import read_cover_art

    view, music, tmp_path = library
    path = str(music / "Tek" / "Tribe" / "a.mp3")
    view.select_path(path)
    image = _png_file(tmp_path / "cover.png")
    assert view.set_cover_from_file(str(image))
    assert view.remove_cover()
    view.undo_stack.undo()
    assert [c.summary for c in view.db.list_changes()] == [
        "Undo: Remove cover of a.mp3",
        "Remove cover of a.mp3",
        "Set cover of a.mp3",
    ]
    assert all(c.kind == "cover" for c in view.db.list_changes())

    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    dialog = view.show_change_history()
    assert dialog.items.topLevelItem(0).text(1).startswith("front cover: (none) → image/png, ")
    first = view.db.list_changes()[-1]
    result = dialog.revert(first.id)
    assert result.reverted == [path] and read_cover_art(path) is None
    assert view.cover_label.text() == "No cover"
    assert read_metadata(path).title == "Alpha"


def test_cover_buttons_disabled_without_a_track():
    view = MusicLibraryView(db_path=":memory:")
    view.show()
    assert not view.set_cover_button.isEnabled()
    assert not view.remove_cover_button.isEnabled()
    assert not view.remove_cover()
    view.close_db()


def test_the_audio_is_analysed_off_the_gui_thread(untagged_library):
    import threading

    view, _music = untagged_library
    release = threading.Event()
    threads = []

    def slow_analyser(path, want_bpm, want_key):
        threads.append(threading.current_thread())
        assert release.wait(5)
        return 128.0, "Am"

    view.start_analysis(analyser=slow_analyser)
    view._job_timer.stop()
    for _ in range(5):  # the GUI side keeps stepping while the worker is busy
        next(view._job)
    assert view.is_analysing() and not view.db.analysis_suggestions()
    release.set()
    view.run_pending_job()
    assert threads and threads[0] is not threading.main_thread()
    assert any(row.bpm_suggestion == 128.0 for row in view.table_model.rows())


def test_stopping_mid_track_never_records_that_track(untagged_library):
    import threading

    view, _music = untagged_library
    started, release = threading.Event(), threading.Event()

    def blocked(path, want_bpm, want_key):
        started.set()
        release.wait(5)
        return 99.0, None

    view.start_analysis(analyser=blocked)
    view._job_timer.stop()
    while not started.is_set():
        next(view._job)
    view.stop_analysis()
    release.set()
    assert not view.is_busy()
    assert all(row.bpm_suggestion is None for row in view.table_model.rows())


def test_set_panel_applies_a_proposed_order_only_when_accepted(library, monkeypatch):
    from djmidi.gui.set_order_dialog import SetOrderDialog

    view, _music, _ = library
    panel = view.set_panel
    by_title = _paths_by_title(view)
    panel.insert_paths([by_title["Charlie"], by_title["Bravo"], by_title["Alpha"]])
    original = panel.paths()
    dialog = SetOrderDialog(panel.tracks, panel.tolerance_spin.value())
    dialog.keep_opener.setChecked(False)
    assert set(dialog.order()[:2]) == {by_title["Alpha"], by_title["Bravo"]}
    assert dialog.order()[2] == by_title["Charlie"]  # 80 BPM chains with neither
    # Charlie (80 BPM) clashes wherever it goes: one clash either way, so
    # the dialog honestly says the proposal isn't better.
    assert "isn't better" in dialog.verdict.text()
    dialog.close()

    class _Refused:
        def __init__(self, *args):
            pass

        def exec(self):
            return QDialog.DialogCode.Rejected

        def order(self):
            return ["unused"]

    panel.order_dialog_factory = _Refused
    assert not panel.propose_order() and panel.paths() == original

    proposed = [by_title["Alpha"], by_title["Bravo"], by_title["Charlie"]]

    class _Accepted(_Refused):
        def exec(self):
            return QDialog.DialogCode.Accepted

        def order(self):
            return list(proposed)

    panel.order_dialog_factory = _Accepted
    assert panel.propose_order() and panel.paths() == proposed
    assert panel.undo_order_button.isEnabled()
    panel.restore_previous_order()
    assert panel.paths() == original and not panel.undo_order_button.isEnabled()


def test_set_panel_builds_a_set_from_the_library_only_when_accepted(library):
    view, _music, _ = library
    panel = view.set_panel
    by_title = _paths_by_title(view)
    panel.insert_paths([by_title["Alpha"]])
    original = panel.paths()

    class _Refused:
        def __init__(self, *args):
            pass

        def exec(self):
            return QDialog.DialogCode.Rejected

        def tracks(self):
            return ["unused"]

    panel.generate_dialog_factory = _Refused
    assert not panel.generate_set_from_library() and panel.paths() == original

    generated = [by_title["Bravo"], by_title["Charlie"]]

    class _Accepted(_Refused):
        def exec(self):
            return QDialog.DialogCode.Accepted

        def tracks(self):
            return list(generated)

    panel.generate_dialog_factory = _Accepted
    assert panel.generate_set_from_library() and panel.paths() == generated

    panel._rows = {}
    assert not panel.generate_set_from_library()


def test_generate_set_dialog_previews_before_accepting(library):
    from djmidi.gui.generate_set_dialog import GenerateSetDialog

    view, _music, _ = library
    candidates = [set_prep.set_track_from_row(row) for row in view.table_model.rows()]
    dialog = GenerateSetDialog(candidates, (), tolerance=6.0)
    assert not dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled()

    # "down" starts from the fastest track (Bravo, 175 BPM) -- it can reach
    # Alpha (172 BPM, one step down within tolerance); Charlie (80 BPM) is
    # too far from either to chain.
    dialog.direction_combo.setCurrentIndex(dialog.direction_combo.findData("down"))
    dialog.generate()

    by_title = {row.title: row.path for row in view.table_model.rows()}
    assert dialog.preview_list.count() == 2
    assert dialog.tracks() == [by_title["Bravo"], by_title["Alpha"]]
    assert dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled()
    assert "2 track(s)" in dialog.summary_label.text()
    dialog.close()


def test_the_set_builder_filters_by_style_and_words_in_the_comments():
    from PySide6.QtCore import Qt

    from djmidi.gui.generate_set_dialog import GenerateSetDialog

    tracks = [
        set_prep.SetTrack("/m/a.mp3", "A", bpm=174.0, camelot_key="8A", genre="Drum & Bass", comment="warm-up vocal"),
        set_prep.SetTrack("/m/b.mp3", "B", bpm=175.0, camelot_key="8A", genre="drum & bass", comment="peak"),
        set_prep.SetTrack("/m/c.mp3", "C", bpm=80.0, camelot_key="9A", genre="Dub", category="Reggae%%Dub"),
        set_prep.SetTrack("/m/d.mp3", "D (Remix)", bpm=140.0, camelot_key="8A", genre="Dubstep"),
    ]
    assert set_prep.style_counts(tracks) == [("Drum & Bass", 2), ("Dub", 1), ("Dubstep", 1)]
    assert [t.title for t in set_prep.filter_tracks(tracks, set_prep.SetFilter(frozenset({"drum & bass"})))] == [
        "A", "B",
    ]
    assert [t.title for t in set_prep.filter_tracks(tracks, set_prep.SetFilter(contains="VOCAL warm"))] == ["A"]
    assert [t.title for t in set_prep.filter_tracks(tracks, set_prep.SetFilter(leave_out="remix peak"))] == ["A", "C"]

    dialog = GenerateSetDialog(tracks, (), tolerance=6.0)
    assert dialog.match_label.text() == "4 of 4 tracks match"
    dialog.style_list.item(0).setCheckState(Qt.CheckState.Checked)  # Drum & Bass
    assert dialog.match_label.text() == "2 of 4 tracks match"
    dialog.contains_edit.setText("dubplate")
    assert dialog.match_label.text() == "0 of 4 tracks match" and not dialog.generate_button.isEnabled()
    dialog.contains_edit.clear()
    dialog.generate()
    assert set(dialog.tracks()) <= {"/m/a.mp3", "/m/b.mp3"} and dialog.tracks()
    dialog.close()


def test_the_set_builder_keeps_a_bpm_range_half_or_double_and_remembers_its_filters():
    from PySide6.QtCore import Qt

    from djmidi.gui.generate_set_dialog import GenerateSetDialog

    tracks = [
        set_prep.SetTrack("/m/a.mp3", "Tek", bpm=145.0, camelot_key="8A", genre="Tekno"),
        set_prep.SetTrack("/m/b.mp3", "Dub", bpm=72.0, camelot_key="8A", genre="Dub"),
        set_prep.SetTrack("/m/c.mp3", "House", bpm=124.0, camelot_key="8A", genre="House"),
        set_prep.SetTrack("/m/d.mp3", "No BPM", camelot_key="8A", genre="Dub"),
    ]
    in_range = set_prep.SetFilter(bpm_min=140, bpm_max=150)
    assert [t.title for t in set_prep.filter_tracks(tracks, in_range)] == ["Tek"]
    with_half = set_prep.SetFilter(bpm_min=140, bpm_max=150, half_double=True)
    assert [t.title for t in set_prep.filter_tracks(tracks, with_half)] == ["Tek", "Dub"]
    assert [t.title for t in set_prep.filter_tracks(tracks, set_prep.SetFilter(bpm_max=130))] == ["Dub", "House"]
    assert len(set_prep.filter_tracks(tracks, set_prep.SetFilter())) == 4  # no limit: a track without BPM stays

    class Settings(dict):
        def value(self, key, default=None):
            return self.get(key, default)

        def setValue(self, key, value):
            self[key] = value

    settings = Settings()
    dialog = GenerateSetDialog(tracks, (), tolerance=6.0, settings=settings)
    dialog.bpm_min_spin.setValue(140)
    dialog.bpm_max_spin.setValue(150)
    assert dialog.match_label.text() == "1 of 4 tracks match"
    dialog.half_double_check.setChecked(True)
    assert dialog.match_label.text() == "2 of 4 tracks match"
    dialog.style_list.item(0).setCheckState(Qt.CheckState.Checked)
    remembered_style = dialog.style_list.item(0).data(Qt.ItemDataRole.UserRole)
    dialog.leave_out_edit.setText("remix")
    dialog.generate()
    dialog.close()
    again = GenerateSetDialog(tracks, (), tolerance=6.0, settings=settings)
    assert again.current_filter() == set_prep.SetFilter(frozenset({remembered_style}), "", "remix", 140, 150, True)
    again.close()


def test_a_stage_note_is_saved_in_the_index_and_reaches_the_stage(library):
    from djmidi.library.workspace import consolidate
    from djmidi.stage import stage_set_view

    view, _music, _ = library
    by_title = _paths_by_title(view)
    assert view.select_path(by_title["Alpha"])
    assert view.note_edit.text() == "" and view.note_edit.isEnabled()
    view.note_edit.setText("  long intro, mix out on the break ")
    assert view.save_track_note()
    assert not view.save_track_note()  # unchanged: nothing written
    note = "long intro, mix out on the break"
    assert [row.note for row in consolidate(view.db) if row.path == by_title["Alpha"]] == [note]
    assert view._current_row().note == note
    view.set_panel.insert_paths([by_title["Alpha"], by_title["Bravo"]])
    first = stage_set_view(view.set_panel.tracks, view.set_panel.transitions, 0)
    assert first.current_note == note and first.next_note == ""
    view.select_path(by_title["Bravo"])
    view.save_track_note("check the key")
    second = stage_set_view(view.set_panel.tracks, view.set_panel.transitions, 0)
    assert second.next_note == "check the key"
    view.select_path(by_title["Alpha"])
    assert view.note_edit.text() == note
    view.save_track_note("")
    assert list(view.db.track_notes().values()) == ["check the key"]


def test_a_note_follows_a_relinked_track(tmp_path):
    from djmidi.library.db import LibraryDB

    db = LibraryDB(":memory:")
    root = db.add_root(tmp_path)
    db.upsert_track(root.id, tmp_path / "old.mp3", 10, 1.0)
    db.upsert_track(root.id, tmp_path / "new.mp3", 10, 2.0)
    old, new = (db.get_track_by_path(tmp_path / name) for name in ("old.mp3", "new.mp3"))
    db.set_track_note(old.id, "keep me")
    db.mark_paths_missing([str(tmp_path / "old.mp3")])
    db.relink_tracks([(old.id, str(tmp_path / "new.mp3"), root.id, 10, 2.0)])
    assert db.track_notes() == {new.id: "keep me"}
    db.close()


def test_repair_dj_playlists_points_a_serato_crate_at_the_moved_file(library, monkeypatch, tmp_path):
    from djmidi.library import serato_library

    view, music, _ = library
    crates = tmp_path / "dj" / "Music" / "_Serato_" / "Subcrates"
    crates.mkdir(parents=True)
    crate = crates / "Friday.crate"
    root = Path(crate.resolve().anchor)
    moved = (music / "Tek" / "Tribe" / "b.mp3").resolve()
    gone = (tmp_path / "old place" / "b.mp3").resolve()
    serato_library.write_crate_file(crate, [str(gone.relative_to(root))])
    view.dj_home = tmp_path / "dj"
    lists: list[tuple] = []
    monkeypatch.setattr(mlv, "confirm_list", lambda *args, **kwargs: lists.append(args) or True)
    monkeypatch.setattr(
        mlv, "pick_rows", lambda *args, **kwargs: lists.append(args) or [i for i, c in enumerate(args[5]) if c]
    )
    infos: list[str] = []
    monkeypatch.setattr(QMessageBox, "information", lambda _p, _t, text, *a, **k: infos.append(text))
    view.dj_running = lambda: ["Serato DJ Pro"]
    status = view.status_label.text()
    assert view.repair_dj_playlists(backup_root=tmp_path / "snap") == 0 and "is running" in infos[0]
    assert lists == []  # said before the list, not after the DJ confirmed it
    assert view.status_label.text() == status  # nothing claimed as repaired or backed up
    assert serato_library.parse_crate(crate) == [str(gone.relative_to(root))]  # untouched while Serato runs
    view.dj_running = list
    assert view.repair_dj_playlists(backup_root=tmp_path / "snap") == 1
    assert lists[-1][4][0][:2] == ("Serato", "Friday")
    assert serato_library.parse_crate(crate) == [str(moved.relative_to(root))]
    backups = list((tmp_path / "snap").glob("serato-playlists-*/Friday.crate"))
    assert backups
    assert "Repaired 1 playlist entry(ies)" in view.status_label.text()
    change = view.db.get_change(view.db.list_changes()[0].id)
    assert change.summary == "Serato DJ Pro: 1 missing track(s) found again"  # English, translated when shown
    assert [(item.before, item.after) for item in change.items] == [({"backup": str(backups[0])}, {"entries": 1})]


def _dj_crate(tmp_path, paths):
    from djmidi.library import serato_library

    crates = tmp_path / "dj" / "Music" / "_Serato_" / "Subcrates"
    crates.mkdir(parents=True)
    crate = crates / "Friday.crate"
    root = Path(crate.resolve().anchor)
    serato_library.write_crate_file(crate, [str(Path(path).resolve().relative_to(root)) for path in paths])
    return crate


def test_discarding_a_copy_repairs_the_serato_crate_listing_it(library, monkeypatch):
    """The trashed copy's crate entry follows the kept copy (from the change
    history), asked in the Duplicate tracks window the DJ works in."""
    from djmidi.library import serato_library

    view, music, tmp_path = library
    original = music / "Tek" / "Tribe" / "a.mp3"
    copy = music / "copies" / "a copy.mp3"
    copy.parent.mkdir()
    copy.write_bytes(original.read_bytes())
    view.start_scan()
    view.run_pending_job()
    crate = _dj_crate(tmp_path, [copy])
    view.dj_home = tmp_path / "dj"
    view.dj_running = list
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    monkeypatch.setattr(mlv, "trash_file", lambda path: Path(path).rename(bin_dir / Path(path).name))
    monkeypatch.setattr(mlv, "confirm_trash", lambda *_args: True)
    lists: list[tuple] = []
    monkeypatch.setattr(mlv, "confirm_list", lambda *args, **kwargs: lists.append(args) or True)
    monkeypatch.setattr(
        mlv, "pick_rows", lambda *args, **kwargs: lists.append(args) or [i for i, c in enumerate(args[5]) if c]
    )
    view.find_duplicates()
    view.run_pending_job()
    view.duplicates_dialog.set_checked(str(copy), True)
    view.duplicates_dialog.trash_button.click()
    assert lists[0][0] is view.duplicates_dialog
    assert lists[0][4] == [("Serato", "Friday", str(copy), str(original), "replaced in this app")]
    assert serato_library.parse_crate(crate) == [str(original.relative_to(Path(crate.resolve().anchor)))]
    assert "1 Serato/Traktor entry(ies) now use the kept copy." in view.status_label.text()


def test_the_repair_button_opens_the_repair(library, monkeypatch, tmp_path):
    """clicked(checked) used to land in only_paths: a TypeError, or nothing."""
    view, _music, _ = library
    _dj_crate(tmp_path, [tmp_path / "old place" / "b.mp3"])
    view.dj_home = tmp_path / "dj"
    view.dj_running = list
    lists: list[tuple] = []
    monkeypatch.setattr(mlv, "confirm_list", lambda *args, **kwargs: lists.append(args) or False)
    monkeypatch.setattr(mlv, "pick_rows", lambda *args, **kwargs: lists.append(args) and None)
    view.repair_dj_button.click()
    assert [row[:2] for row in lists[0][4]] == [("Serato", "Friday")]


def test_repair_dj_playlists_says_when_traktors_collection_cannot_be_read(library, monkeypatch, tmp_path):
    view, _music, _ = library
    native = tmp_path / "dj" / "Documents" / "Native Instruments" / "Traktor 4.0.1"
    native.mkdir(parents=True)
    (native / "collection.nml").write_text("<NML><COLLECTION><ENTRY", encoding="utf-8")  # Traktor mid-save
    view.dj_home = tmp_path / "dj"
    warnings: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, _t, text, *a, **k: warnings.append(text))
    assert view.repair_dj_playlists() == 0
    assert len(warnings) == 1 and "Could not read" in warnings[0]


def test_repair_dj_playlists_lists_what_the_writer_leaves_alone(library, monkeypatch, tmp_path):
    """A file found for a Traktor entry but missing from Traktor's collection
    is left alone by the writer: the window says so before anything happens."""
    view, _music, _ = library
    native = tmp_path / "dj" / "Documents" / "Native Instruments" / "Traktor 4.0.1"
    native.mkdir(parents=True)
    gone = (tmp_path / "old place" / "b.mp3").resolve()
    volume, directory, filename = workspace.traktor_location(str(gone))
    (native / "collection.nml").write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="no" ?>\n<NML VERSION="19"><COLLECTION ENTRIES="0">'
        '</COLLECTION><PLAYLISTS><NODE TYPE="FOLDER" NAME="$ROOT"><SUBNODES COUNT="1"><NODE TYPE="PLAYLIST" '
        'NAME="Friday"><PLAYLIST ENTRIES="1" TYPE="LIST" UUID="u"><ENTRY><PRIMARYKEY TYPE="TRACK" '
        f'KEY="{volume}{directory}{filename}"/></ENTRY></PLAYLIST></NODE></SUBNODES></NODE></PLAYLISTS></NML>',
        encoding="utf-8",
    )
    view.dj_home = tmp_path / "dj"
    view.dj_running = list
    reports: list[tuple] = []
    monkeypatch.setattr(mlv, "show_list", lambda *args, **kwargs: reports.append(args))
    monkeypatch.setattr(mlv, "confirm_list", lambda *args, **kwargs: pytest.fail("nothing can be written"))
    monkeypatch.setattr(mlv, "pick_rows", lambda *args, **kwargs: pytest.fail("nothing can be written"))
    assert view.repair_dj_playlists(backup_root=tmp_path / "snap") == 0
    (row,) = reports[0][4]
    assert row[:3] == ("Traktor", "Friday", str(gone)) and "not in Traktor's collection" in row[4]


def test_export_a_playlist_to_a_drive_copies_the_music_and_a_traktor_playlist(library, monkeypatch, tmp_path):
    from djmidi.library import traktor_library

    view, music, _ = library
    a, c = music / "Tek" / "Tribe" / "a.mp3", music / "misc" / "c.mp3"
    playlist = view.db.create_playlist("Friday", [str(a), str(c), str(music / "gone.mp3")])
    drive = tmp_path / "USB"
    drive.mkdir()
    lists: list[tuple] = []
    monkeypatch.setattr(mlv, "confirm_list", lambda *args, **kwargs: lists.append((args, kwargs)) or True)
    assert view.export_playlist_to_drive(playlist, str(drive), "Friday") == 2
    folder = drive / "DJ MIDI Studio" / "Friday"
    assert (folder / "a.mp3").read_bytes() == a.read_bytes() and a.is_file()  # copied, not moved
    statuses = [row[0][1] for row in lists[0][0][4]]
    assert statuses == ["to copy", "to copy", "missing, not copied"]
    assert (folder / "Friday.m3u").read_text(encoding="utf-8").splitlines() == ["#EXTM3U", "a.mp3", "c.mp3"]
    keys = traktor_library.parse_playlists(folder / "Friday.nml")["Friday"]
    assert [k.rsplit("/:", 1)[-1] for k in keys] == ["a.mp3", "c.mp3"]
    # A rekordbox XML playlist of the same copies, next to it (Bridge / Imported Library).
    from xml.etree import ElementTree as ET

    from djmidi.library.rekordbox_xml import location_uri

    xml = ET.parse(folder / "Friday.xml").getroot()
    assert [t.get("Location") for t in xml.iter("TRACK") if t.get("Location")] == [
        location_uri(str(folder / "a.mp3")), location_uri(str(folder / "c.mp3"))
    ]
    assert [n.get("Name") for n in xml.iter("NODE")] == ["ROOT", "Friday"]
    assert "rekordbox" in lists[0][1]["note"]
    assert "Copied 2 file(s)" in view.status_label.text()
    # Again: everything already there, nothing copied twice.
    assert view.export_playlist_to_drive(playlist, str(drive), "Friday") == 0
    assert [row[0][1] for row in lists[1][0][4]][:2] == ["already on the drive"] * 2


def test_the_library_offers_the_folders_played_from_outside_it(library, tmp_path_factory):
    from djmidi.library.history import HistorySession, PlayedEntry

    view, music, tmp_path = library
    beside = _mp3(tmp_path / "zic Bass" / "x.mp3", title="Xray", artist="W", bpm="174", genre="DnB")
    elsewhere = _mp3(tmp_path_factory.mktemp("far") / "Samples" / "s.mp3", title="Sample")
    entries = [PlayedEntry(str(path), None, "serato", "s") for path in (beside, elsewhere, music / "misc" / "c.mp3")]
    view._show_history([HistorySession("serato", "s", entries)])
    assert not view._played_folders_row.isHidden()
    assert view.outside_label.text() == (
        "You played 2 track(s) from folder(s) the library doesn't scan: Samples (1), zic Bass (1)."
    )
    asked = []

    def pick(*args, ticked=None, **_kwargs):
        asked.append((args[4], ticked))
        return [index for index, on in enumerate(ticked) if on]  # the DJ keeps the proposal

    view.pick_rows = pick
    assert view.add_played_folders() == 1
    rows, ticked = asked[0]
    # Beside the music folder: ticked; the samples folder elsewhere: not.
    assert dict(zip([row[0] for row in rows], ticked, strict=True)) == {
        str(elsewhere.parent): False,
        str(tmp_path / "zic Bass"): True,
    }
    view.run_pending_job()
    assert str(beside) in [row.path for row in view.table_model.rows()]
    # The unticked folder isn't offered again.
    assert view.played_folders() == [] and view._played_folders_row.isHidden()


def test_history_is_read_in_the_background_without_switching_tabs(library, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from djmidi.library import history
    from djmidi.library.history import HistorySession, PlayedEntry

    view, _music, tmp_path = library
    played = _mp3(tmp_path / "Reggae" / "r.mp3", title="Roots")
    monkeypatch.setattr(history, "default_history_dirs", lambda: {"serato": tmp_path})
    monkeypatch.setattr(
        history, "read_history", lambda _dirs: [HistorySession("serato", "s", [PlayedEntry(str(played), None, "serato", "s")])]
    )
    tab = view.side_tabs.currentIndex()
    future = view.check_history_in_background()
    future.result(timeout=5)
    for _ in range(40):
        QApplication.processEvents()
        if view._history_sessions:
            break
        time.sleep(0.05)
    assert view._history_sessions and view.side_tabs.currentIndex() == tab
    assert "Reggae (1)" in view.outside_label.text()
    assert view.check_history_in_background() is None  # already loaded


def test_an_alias_that_contradicts_the_genre_tags_is_noticed_and_removed(tmp_path):
    from djmidi import taxonomy
    from djmidi.library import workspace

    music = tmp_path / "music"
    for n in range(10):
        _mp3(music / "Big" / f"p{n}.mp3", title=f"P{n}", artist="A", bpm="145", genre="PsyTrance")
    _mp3(music / "Big" / "d.mp3", title="D", artist="A", bpm="72", genre="Dub")  # agrees: not counted
    view = MusicLibraryView(db_path=":memory:")
    try:
        view.add_root(music)
        view.start_scan()
        view.run_pending_job()
        assert view._alias_row.isHidden()
        workspace.add_category_alias(view.db, "Electro%%Dub", "Big")  # the folder name, as a careless alias
        view.reload()
        assert not view._alias_row.isHidden()
        assert view.alias_label.text() == (
            "The alias “Big” (folder) files 10 track(s) under Electro / Dub while their genre tags say Tek / PsyTrance."
        )
        [conflict] = workspace.alias_conflicts(view.db)
        assert (conflict.canonical, conflict.alias, conflict.tracks) == ("Electro%%Dub", "Big", 10)
        view.pick_rows = lambda *args, **kwargs: [0]
        assert view.review_alias_conflicts() == 1
        assert "Big" not in taxonomy.get_category("Electro%%Dub").aliases
        assert view._alias_row.isHidden()
        assert {row.category for row in view.table_model.rows() if row.metadata.genre == "PsyTrance"} == {
            "Tek%%PsyTrance"
        }
        # Kept on purpose: not offered again.
        workspace.add_category_alias(view.db, "Electro%%Dub", "Big")
        view.pick_rows = lambda *args, **kwargs: []
        view.reload()
        assert view.review_alias_conflicts() == 0 and view.alias_conflicts() == []
        view._update_alias_check(force=True)
        assert view._alias_row.isHidden()
    finally:
        view.close_db()


def test_an_alias_is_removed_from_the_categories_panel(library, monkeypatch):
    from djmidi import taxonomy
    from djmidi.library import workspace

    view, _music, _tmp = library
    workspace.add_category_alias(view.db, "Electro%%Dub", "Oops")
    view.reload()
    item = next(
        view.category_tree.topLevelItem(i).child(j)
        for i in range(view.category_tree.topLevelItemCount())
        for j in range(view.category_tree.topLevelItem(i).childCount())
        if view.category_tree.topLevelItem(i).child(j).data(0, Qt.ItemDataRole.UserRole) == "Electro%%Dub"
    )
    view.category_tree.setCurrentItem(item)
    monkeypatch.setattr(mlv.QInputDialog, "getItem", lambda *args, **kwargs: ("Oops", True))
    view._on_remove_alias_clicked()
    assert "Oops" not in taxonomy.get_category("Electro%%Dub").aliases
    assert view.status_label.text() == "Alias “Oops” removed."


def test_mix_styles_opens_from_the_playlists_panel_into_the_set(library):
    view, _music, _tmp = library
    opened = []

    class Accepting:
        def __init__(self, rows, tolerance, parent, **_kwargs):
            opened.append(len(rows))

        def exec(self):
            return QDialog.DialogCode.Accepted

        def tracks(self):
            return [row.path for row in rows]

    rows = view.table_model.rows()[:2]
    view.set_panel.style_blend_dialog_factory = Accepting
    view.side_tabs.setCurrentIndex(view._playlists_tab)
    view.mix_styles_button.click()
    assert opened == [3]
    assert view.side_tabs.currentIndex() == view._set_tab
    assert [track.path for track in view.set_panel.tracks] == [row.path for row in rows]


def _virtualdj_home(monkeypatch, tmp_path, songs: str):
    """A VirtualDJ home folder holding a database.xml shaped like a real one."""
    home = tmp_path / "vdj-home"
    folder = home / "Library" / "Application Support" / "VirtualDJ"
    folder.mkdir(parents=True)
    (folder / "database.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<VirtualDJ_Database Version="2026">\n' + songs + "</VirtualDJ_Database>\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DJMIDI_DJ_HOME", str(home))


def test_virtualdjs_own_analysis_fills_missing_bpm_and_key_before_any_audio(untagged_library, monkeypatch, tmp_path):
    view, music = untagged_library
    bare = str(music / "bare.mp3")
    _virtualdj_home(
        monkeypatch,
        tmp_path,
        f' <Song FilePath="{bare}" FileSize="1">\n  <Tags Title="Bare" Bpm="0.434783" Key="Gm" />\n </Song>\n',
    )
    view.start_analysis(analyser=lambda *args: pytest.fail("VirtualDJ already analysed it"))
    assert not view.is_busy()
    assert "VirtualDJ had already analysed 1 track(s)" in view.status_label.text()
    row = next(row for row in view.table_model.rows() if row.path == bare)
    assert (row.bpm_suggestion, row.key_suggestion) == (138.0, "Gm")
    assert read_metadata(bare).bpm is None  # a suggestion, no file written


def test_virtualdj_alone_makes_the_analyse_button_work_without_librosa(untagged_library, monkeypatch, tmp_path):
    view, music = untagged_library
    bare = str(music / "bare.mp3")
    _virtualdj_home(monkeypatch, tmp_path, f' <Song FilePath="{bare}">\n  <Tags Bpm="0.5" />\n </Song>\n')
    monkeypatch.setattr(mlv, "analysis_available", lambda: False)
    fresh = MusicLibraryView(db_path=":memory:")
    assert fresh.analyse_button.isEnabled()
    assert "VirtualDJ" in fresh.analyse_button.toolTip()
    fresh.close_db()
    view.start_analysis()
    row = next(row for row in view.table_model.rows() if row.path == bare)
    assert (row.bpm_suggestion, row.key_suggestion) == (120.0, None)


def test_tags_are_read_off_the_window_thread(tmp_path, monkeypatch):
    """Reported 2026-12-24 (the app froze while scanning): a slow file never blocks the window, the tags
    are read on a background thread and stored by the window."""
    import threading

    threads = []
    real_read = workspace.read_track_tags

    def recording_read(record):
        threads.append(threading.current_thread())
        return real_read(record)

    monkeypatch.setattr(workspace, "read_track_tags", recording_read)
    music = tmp_path / "music"
    _mp3(music / "a.mp3", title="Alpha", artist="Zed", bpm="172", key="Am", genre="Techno")
    view = MusicLibraryView(db_path=":memory:")
    view.add_root(music)
    view.start_scan()
    view.run_pending_job()
    assert threads and all(thread is not threading.main_thread() for thread in threads)
    assert [row.title for row in view.table_model.rows()] == ["Alpha"]
    view.close_db()
