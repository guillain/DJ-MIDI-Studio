"""My sets: the catalogue of the live sets recorded in Logs/ (`set_catalogue`). Find a set, give it a title,
tags and a note, open its analysis. Only the DJ's notes are written (Datasets/catalogue.json); the
recordings are never touched."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi import set_catalogue
from djmidi.gui import help_texts
from djmidi.gui.action_groups import FlowLayout
from djmidi.gui.empty_state import EmptyState
from djmidi.gui.help_button import help_button
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.set_catalogue import SetEntry, SetNote

_PATH_ROLE = Qt.ItemDataRole.UserRole


def _length(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    minutes = round(seconds / 60)
    return f"{minutes // 60} h {minutes % 60:02d}" if minutes >= 60 else f"{minutes} min"


class SetCatalogueDialog(QDialog):
    def __init__(
        self,
        logs: Path,
        datasets: Path,
        analyse: Callable[[Path], object] | None = None,
        insights: Callable[[SetEntry, list[SetEntry]], object] | None = None,
        tracks: Callable[[list[SetEntry]], object] | None = None,
        suggest: Callable[[SetEntry], list[str]] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("My sets"))
        fit_to_screen(self, 980, 640)
        self._logs, self._datasets, self._analyse = logs, datasets, analyse
        self._insights, self._tracks, self._suggest = insights, tracks, suggest
        self._all: list[SetEntry] = []
        self._shown: list[SetEntry] = []
        box = QVBoxLayout(self)

        top = QHBoxLayout()
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        top.addWidget(self.summary_label, 1)
        top.addWidget(help_button(self, *help_texts.SET_CATALOGUE), 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.tr("Search a title, a tag, a note, a controller…"))
        self.search.setClearButtonEnabled(True)
        self.tag_filter = QComboBox()
        self.tag_filter.setToolTip(self.tr("Show only the sets with this tag."))
        self.show_tests = QCheckBox(self.tr("Show the short test recordings too"))
        self.show_tests.setToolTip(
            self.tr("A recording under 10 minutes is taken for a test and hidden, unless you called it a set.")
        )
        filters.addWidget(self.search, 1)
        filters.addWidget(self.tag_filter)
        filters.addWidget(self.show_tests)
        self.tracks_button = QPushButton(self.tr("My tracks…"))
        self.tracks_button.setToolTip(self.tr("Every track played across all your sets, and what usually follows it."))
        filters.addWidget(self.tracks_button)
        box.addLayout(filters)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [self.tr("Date"), self.tr("Title"), self.tr("Length"), self.tr("Tracks"), self.tr("Plugged in"),
             self.tr("Tags"), self.tr("Dataset")]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        for column in range(7):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(4, 260)
        header.setStretchLastSection(False)
        usable_minimum(self.table, 420, 120)
        self.empty = EmptyState(
            self.table,
            "♪",
            self.tr("No set to show"),
            self.tr("Tests → Record a Live Set (or Preferences → Record every live set from launch) keeps every "
                    "set here, ready to analyse."),
        )
        box.addWidget(self.table, 1)

        self.detail = QGroupBox(self.tr("The selected set"))
        form = QVBoxLayout(self.detail)
        self.detail_label = QLabel()
        self.detail_label.setWordWrap(True)
        self.detail_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addWidget(self.detail_label)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText(self.tr("A title, for instance “Dub night at Léa's”"))
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText(self.tr("Tags, separated by commas: dub, tek, home…"))
        self.note_edit = QPlainTextEdit()
        self.note_edit.setPlaceholderText(self.tr("What you want to remember about this set"))
        self.note_edit.setFixedHeight(64)
        self.is_set_box = QCheckBox(self.tr("This is a real set, not a test"))
        for widget in (self.title_edit, self.tags_edit, self.note_edit, self.is_set_box):
            form.addWidget(widget)
        row = FlowLayout()
        self.save_button = QPushButton(self.tr("Save notes"))
        self.analyse_button = QPushButton(self.tr("Analyse this set"))
        self.analyse_button.setObjectName("primaryAction")
        self.insights_button = QPushButton(self.tr("Insights…"))
        self.insights_button.setToolTip(
            self.tr("Styles, timeline with its gaps, every track, what to check, the audio file, a comparison and a report.")
        )
        self.suggest_button = QPushButton(self.tr("Suggest tags"))
        self.suggest_button.setToolTip(self.tr("Adds the styles that fill this set to the tags. Save notes keeps them."))
        self.folder_button = QPushButton(self.tr("Open the folder"))
        for button in (self.analyse_button, self.insights_button, self.suggest_button, self.save_button,
                       self.folder_button):
            row.addWidget(button)
        form.addLayout(row)
        box.addWidget(self.detail)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

        self.search.textChanged.connect(self._refill)
        self.tag_filter.currentIndexChanged.connect(self._refill)
        self.show_tests.toggled.connect(self._refill)
        self.table.itemSelectionChanged.connect(self._show_selected)
        self.save_button.clicked.connect(self.save_notes)
        self.analyse_button.clicked.connect(self.analyse_selected)
        self.insights_button.clicked.connect(self.insights_selected)
        self.suggest_button.clicked.connect(self.suggest_tags)
        self.tracks_button.clicked.connect(self.open_tracks)
        self.folder_button.clicked.connect(self.open_folder)
        self.reload()
        keep_wrapped_text_visible(self)

    # --- content ---------------------------------------------------------------

    def reload(self, keep: str | None = None) -> None:
        """Reads Logs/ and the notes again; ``keep`` is the name of the set to leave selected."""
        self._all = set_catalogue.scan(self._logs, self._datasets)
        current = self.tag_filter.currentData()
        self.tag_filter.blockSignals(True)
        self.tag_filter.clear()
        self.tag_filter.addItem(self.tr("All tags"), "")
        for tag in set_catalogue.all_tags(self._all):
            self.tag_filter.addItem(tag, tag)
        index = self.tag_filter.findData(current)
        self.tag_filter.setCurrentIndex(max(index, 0))
        self.tag_filter.blockSignals(False)
        self._refill(keep=keep)

    def _refill(self, *_ignored: object, keep: str | None = None) -> None:
        if keep is None and (entry := self.selected_entry()) is not None:
            keep = entry.name
        self._shown = set_catalogue.filtered(
            self._all, self.search.text(), only_sets=not self.show_tests.isChecked(), tag=self.tag_filter.currentData() or ""
        )
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._shown))
        for row, entry in enumerate(self._shown):
            values = [
                entry.started.strftime("%Y-%m-%d %H:%M") if entry.started else "—",
                entry.title,
                _length(entry.duration_s),
                "—" if entry.tracks is None else str(entry.tracks),
                ", ".join(entry.devices) or "—",
                ", ".join(entry.note.tags),
                "✓" if entry.in_dataset else "",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (2, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                item.setData(_PATH_ROLE, entry.name)
                self.table.setItem(row, column, item)
        self.table.blockSignals(False)
        total = set_catalogue.totals(self._shown)
        self.summary_label.setText(
            self.tr("{sets} set(s) · {hours} h played · {tracks} track(s)").format(
                sets=total.sets, hours=f"{total.hours:.1f}", tracks=total.tracks
            )
        )
        hidden = len(self._all) - len(self._shown)
        if hidden > 0 and not self.show_tests.isChecked() and not self.search.text() and not self.tag_filter.currentData():
            self.summary_label.setText(
                self.summary_label.text() + " · " + self.tr("{count} short recording(s) hidden").format(count=hidden)
            )
        self.empty.refresh()
        row = next((i for i, entry in enumerate(self._shown) if entry.name == keep), 0 if self._shown else -1)
        if row >= 0:
            self.table.selectRow(row)
        self._show_selected()

    def selected_entry(self) -> SetEntry | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows or rows[0].row() >= len(self._shown):
            return None
        return self._shown[rows[0].row()]

    def _show_selected(self) -> None:
        entry = self.selected_entry()
        for widget in (self.title_edit, self.tags_edit, self.note_edit, self.is_set_box, self.save_button,
                       self.analyse_button, self.folder_button, self.insights_button, self.suggest_button):
            widget.setEnabled(entry is not None)
        if entry is None:
            self.detail_label.setText(self.tr("Select a set to see it, write about it and analyse it."))
            for edit in (self.title_edit, self.tags_edit):
                edit.clear()
            self.note_edit.clear()
            self.is_set_box.setChecked(False)
            return
        facts = [entry.name, self.tr("{size} MB").format(size=f"{entry.size / 1_000_000:.1f}")]
        if entry.events is not None:
            facts.append(self.tr("{count} MIDI event(s)").format(count=entry.events))
        if entry.scene:
            facts.append(self.tr("scene {scene}").format(scene=entry.scene))
        if entry.app_version:
            facts.append(self.tr("app {version}").format(version=entry.app_version))
        facts.append(
            self.tr("what the DJ software sent was recorded")
            if entry.output_recorded
            else self.tr("what the DJ software sent was not recorded")
        )
        self.detail_label.setText(" · ".join(facts))
        self.title_edit.setText(entry.note.title)
        self.tags_edit.setText(", ".join(entry.note.tags))
        self.note_edit.setPlainText(entry.note.note)
        self.is_set_box.setChecked(entry.is_set)

    # --- actions ---------------------------------------------------------------

    def save_notes(self) -> None:
        entry = self.selected_entry()
        if entry is None:
            return
        wanted = self.is_set_box.isChecked()
        note = SetNote(
            title=self.title_edit.text(),
            tags=set_catalogue.parse_tags(self.tags_edit.text()),
            note=self.note_edit.toPlainText(),
            # Only the DJ's own change is kept: the checkbox as the length shows it is no decision.
            is_set=wanted if wanted != _length_says_set(entry) else None,
        )
        try:
            set_catalogue.save_note(self._datasets, entry.name, note)
        except OSError as exc:
            self.detail_label.setText(self.tr("Couldn't save the notes: {error}").format(error=exc))
            return
        self.reload(keep=entry.name)

    def analyse_selected(self) -> None:
        entry = self.selected_entry()
        if entry is not None and self._analyse is not None:
            self._analyse(entry.path)

    def insights_selected(self) -> None:
        entry = self.selected_entry()
        if entry is not None and self._insights is not None:
            self._insights(entry, self._all)

    def open_tracks(self) -> None:
        if self._tracks is not None:
            self._tracks(self._all)

    def suggest_tags(self) -> None:
        """Puts the styles that fill the set into the tags box (the DJ saves them, or not)."""
        entry = self.selected_entry()
        if entry is None or self._suggest is None:
            return
        wanted = self._suggest(entry)
        if not wanted:
            self.detail_label.setText(self.tr("No style stood out in this set: no tag to suggest."))
            return
        self.tags_edit.setText(", ".join(set_catalogue.parse_tags(", ".join([self.tags_edit.text(), *wanted]))))

    def open_folder(self) -> None:
        entry = self.selected_entry()
        if entry is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(entry.path.parent)))


def _length_says_set(entry: SetEntry) -> bool:
    return entry.duration_s is None or entry.duration_s >= set_catalogue.SHORT_SET_S


__all__ = ["SetCatalogueDialog"]
