"""My tracks: every track played across the recorded sets (`set_insights.track_index`), how often and
when last, and what usually came after the selected one. Read-only."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi import set_insights
from djmidi.gui import help_texts
from djmidi.gui.empty_state import EmptyState
from djmidi.gui.help_button import help_button
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.search_text import normalize, tokenize
from djmidi.set_insights import SetPlays, TrackStat


class TrackIndexDialog(QDialog):
    def __init__(self, sets: Sequence[SetPlays], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("My tracks"))
        fit_to_screen(self, 900, 620)
        self._sets_total = len(sets)
        self._stats = set_insights.track_index(sets)
        self._pairs = set_insights.transitions(sets)
        self._labels = {stat.key: stat.label for stat in self._stats}
        self._shown: list[TrackStat] = []
        box = QVBoxLayout(self)

        top = QHBoxLayout()
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        top.addWidget(self.summary_label, 1)
        top.addWidget(help_button(self, *help_texts.TRACK_INDEX), 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.tr("Search a title or an artist…"))
        self.search.setClearButtonEnabled(True)
        self.once_box = QCheckBox(self.tr("Only the tracks played once"))
        self.once_box.setToolTip(self.tr("The tracks you never played a second time."))
        filters.addWidget(self.search, 1)
        filters.addWidget(self.once_box)
        box.addLayout(filters)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            [self.tr("Track"), self.tr("Plays"), self.tr("Sets"), self.tr("First played"), self.tr("Last played")]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        for column in range(5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(False)
        usable_minimum(self.table, 420, 160)
        self.empty = EmptyState(
            self.table,
            "♪",
            self.tr("No track to show"),
            self.tr("The tracks of your recorded sets are listed here once a set has a tracklist."),
        )
        box.addWidget(self.table, 1)

        self.followed_box = QGroupBox(self.tr("Often played after the selected track"))
        inner = QVBoxLayout(self.followed_box)
        self.followed_table = QTableWidget(0, 2)
        self.followed_table.setHorizontalHeaderLabels([self.tr("Track"), self.tr("Times")])
        self.followed_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.followed_table.verticalHeader().setVisible(False)
        follow_header = self.followed_table.horizontalHeader()
        follow_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        follow_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        usable_minimum(self.followed_table, 360, 110)
        self.followed_label = QLabel()
        self.followed_label.setWordWrap(True)
        inner.addWidget(self.followed_label)
        inner.addWidget(self.followed_table)
        box.addWidget(self.followed_box)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

        self.search.textChanged.connect(self._refill)
        self.once_box.toggled.connect(self._refill)
        self.table.itemSelectionChanged.connect(self._show_followed)
        self._refill()
        keep_wrapped_text_visible(self)

    def _refill(self, *_ignored: object) -> None:
        words = tokenize(self.search.text())
        self._shown = [
            stat
            for stat in self._stats
            if (not self.once_box.isChecked() or stat.plays == 1)
            and all(word in normalize(stat.label) for word in words)
        ]
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._shown))
        for row, stat in enumerate(self._shown):
            values = [
                stat.label,
                str(stat.plays),
                str(stat.sets),
                stat.first.strftime("%Y-%m-%d") if stat.first else "—",
                stat.last.strftime("%Y-%m-%d") if stat.last else "—",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (1, 2):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(row, column, item)
        self.table.blockSignals(False)
        once = sum(1 for stat in self._stats if stat.plays == 1)
        self.summary_label.setText(
            self.tr("{tracks} track(s) played in {sets} set(s) · {once} played only once").format(
                tracks=len(self._stats), sets=self._sets_total, once=once
            )
        )
        self.empty.refresh()
        if self._shown:
            self.table.selectRow(0)
        self._show_followed()

    def selected_stat(self) -> TrackStat | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows or rows[0].row() >= len(self._shown):
            return None
        return self._shown[rows[0].row()]

    def _show_followed(self) -> None:
        stat = self.selected_stat()
        rows = set_insights.followed_by(stat.key, self._pairs, self._labels) if stat is not None else []
        self.followed_table.setRowCount(len(rows))
        for row, (label, count) in enumerate(rows):
            self.followed_table.setItem(row, 0, QTableWidgetItem(label))
            times = QTableWidgetItem(str(count))
            times.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.followed_table.setItem(row, 1, times)
        if stat is None:
            self.followed_label.setText(self.tr("Select a track."))
        elif not rows:
            self.followed_label.setText(self.tr("Nothing was ever played after this one (it ended a set, or was played once, last)."))
        else:
            self.followed_label.setText(self.tr("In your past sets, after {track}:").format(track=stat.label))


__all__ = ["TrackIndexDialog"]
