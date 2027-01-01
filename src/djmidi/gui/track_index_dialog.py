"""My tracks: every track played across the recorded sets (`set_insights.track_index`), how often and
when last, what usually came after the selected one, and the other tracks of those sets that fit after it by
BPM and key (`set_insights.also_fits`, from the library index). Read-only."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from djmidi import set_insights
from djmidi.gui import help_texts
from djmidi.gui.empty_state import EmptyState
from djmidi.gui.help_button import help_button
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_tab_titles_whole,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.library.set_prep import BPM_TOLERANCE_RANGE
from djmidi.search_text import normalize, tokenize
from djmidi.set_insights import Facts, SetPlays, TrackStat, no_facts


class TrackIndexDialog(QDialog):
    def __init__(
        self,
        sets: Sequence[SetPlays],
        facts: Facts = no_facts,
        parent: QWidget | None = None,
        tolerance_pct: float = set_insights.FITS_TOLERANCE_PCT,
    ) -> None:
        super().__init__(parent)
        self._facts = facts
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

        self.next_tabs = QTabWidget()
        self.followed_box = QWidget()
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
        self.next_tabs.addTab(self.followed_box, self.tr("Often played after the selected track"))

        self.fits_box = QWidget()
        fits_inner = QVBoxLayout(self.fits_box)
        self.fits_table = QTableWidget(0, 3)
        self.fits_table.setHorizontalHeaderLabels([self.tr("Track"), self.tr("BPM"), self.tr("Key")])
        self.fits_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.fits_table.verticalHeader().setVisible(False)
        fits_header = self.fits_table.horizontalHeader()
        fits_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2):
            fits_header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        usable_minimum(self.fits_table, 360, 110)
        self.fits_label = QLabel()
        self.fits_label.setWordWrap(True)
        # The BPM gap a mix may bridge: the Set preparation's, changeable here for this window.
        self.tolerance_spin = QDoubleSpinBox()
        self.tolerance_spin.setRange(*BPM_TOLERANCE_RANGE)
        self.tolerance_spin.setSingleStep(0.5)
        self.tolerance_spin.setPrefix(self.tr("BPM gap up to ± "))
        self.tolerance_spin.setSuffix(" %")
        self.tolerance_spin.setValue(tolerance_pct)
        self.tolerance_spin.setToolTip(
            self.tr("How far two tempos may be apart and still mix (Set preparation's value when the window opened)")
        )
        self.tolerance_spin.valueChanged.connect(lambda _value: self._show_followed())
        fits_top = QHBoxLayout()  # on the label's line: no extra height in a small window
        fits_top.addWidget(self.fits_label, 1)
        fits_top.addWidget(self.tolerance_spin, 0, Qt.AlignmentFlag.AlignTop)
        fits_inner.addLayout(fits_top)
        fits_inner.addWidget(self.fits_table)
        self.next_tabs.addTab(self.fits_box, self.tr("Would also fit after it (BPM and key)"))
        keep_tab_titles_whole(self.next_tabs, scroll=False)
        box.addWidget(self.next_tabs)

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
        self._show_fits(stat, {key for key, _count in self._followed_keys(stat)})
        if stat is None:
            self.followed_label.setText(self.tr("Select a track."))
        elif not rows:
            self.followed_label.setText(self.tr("Nothing was ever played after this one (it ended a set, or was played once, last)."))
        else:
            self.followed_label.setText(self.tr("In your past sets, after {track}:").format(track=stat.label))

    def _followed_keys(self, stat: TrackStat | None) -> list[tuple[str, int]]:
        if stat is None:
            return []
        return [(after, count) for (before, after), count in self._pairs.items() if before == stat.key]

    def _bpm_known(self, stat: TrackStat) -> bool:
        known = self._facts(stat.path) if stat.path else None
        return known is not None and bool(known.bpm)

    def _show_fits(self, stat: TrackStat | None, followed: set[str]) -> None:
        fits = (
            set_insights.also_fits(
                stat.key, self._stats, self._facts, followed, tolerance_pct=self.tolerance_spin.value()
            )
            if stat is not None
            else []
        )
        self.fits_table.setRowCount(len(fits))
        for row, fit in enumerate(fits):
            tempo = f"{fit.bpm:.0f}"
            if fit.ratio == 2.0:
                tempo = self.tr("{bpm} (double time)").format(bpm=tempo)
            elif fit.ratio == 0.5:
                tempo = self.tr("{bpm} (half time)").format(bpm=tempo)
            values = [fit.label, tempo, fit.camelot or "—"]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 1:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.fits_table.setItem(row, column, item)
        if stat is None:
            self.fits_label.setText(self.tr("Select a track."))
        elif not self._bpm_known(stat):
            self.fits_label.setText(
                self.tr("This track's BPM isn't known: scan its folder in Music to compare it with the others.")
            )
        elif not fits:
            self.fits_label.setText(self.tr("No other track of your sets is close enough in BPM and key."))
        else:
            self.fits_label.setText(
                self.tr("Tracks from your sets that mix after {track}, closest first:").format(track=stat.label)
            )


__all__ = ["TrackIndexDialog"]
