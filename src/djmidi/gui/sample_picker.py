"""Pick a sample from the library for a pad (Designer → Choose a sample…).

A small window over the Samples page's data: search, a type filter, a table, a Play button
on the pads' own output, and **Use on the pad**. The sample brings its mode, volume and
trim along, as when it is dragged onto the pad. An empty library says where to add a folder.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi.gui import window_size
from djmidi.gui.empty_state import EmptyState
from djmidi.gui.samples_view import format_length, label
from djmidi.library import samples as sl


class SamplePicker(QDialog):
    def __init__(
        self,
        samples: list[sl.Sample],
        audition: Callable[[sl.Sample], None] | None = None,
        stop: Callable[[], None] | None = None,
        open_library: Callable[[], None] | None = None,
        parent: QWidget | None = None,
        several: bool = False,
    ) -> None:
        """`several`: pick many (Shift/Ctrl-click, or Ctrl-A for what the filters show): one per pad, in table order."""
        super().__init__(parent)
        self._several = several
        self.setWindowTitle(self.tr("Choose the samples of this matrix") if several else self.tr("Choose a sample"))
        self._samples = [s for s in samples if not s.missing]
        self._shown: list[sl.Sample] = []
        self._audition, self._stop = audition, stop
        self.chosen: sl.Sample | None = None
        self.chosen_many: list[sl.Sample] = []
        layout = QVBoxLayout(self)
        intro = QLabel(
            self.tr("Samples from your library, one per pad, in the order shown (Shift or Ctrl-click to pick several, Ctrl-A for all)."
                    " Each keeps the way you set it to play.")
            if several
            else self.tr("A sample from your library: it keeps the way you set it to play (mode, volume, trim).")
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.tr("Search samples…"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._refill)
        self.kind_box = QComboBox()
        self.kind_box.addItem(self.tr("All types"), "")
        for kind in sl.KIND_ORDER:
            if any(s.kind == kind for s in self._samples):
                self.kind_box.addItem(label(sl.KIND_LABELS[kind]), kind)
        self.kind_box.currentIndexChanged.connect(self._refill)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.kind_box)
        layout.addLayout(filters)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            [self.tr("Name"), self.tr("Type"), self.tr("Shape"), self.tr("BPM"), self.tr("Length"), self.tr("Pack")]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection if several else QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.itemDoubleClicked.connect(lambda _item: self._use())
        window_size.usable_minimum(self.table, 560, 260)
        layout.addWidget(self.table, 1)
        self.empty = EmptyState(
            self.table,
            "♪",
            self.tr("No samples yet"),
            self.tr("Add a folder of samples in Music › Samples: they show up here."),
            (self.tr("Open Samples"), self._open_library) if open_library else None,
            is_empty=lambda: not self._samples,
        )
        self._open_library_page = open_library
        self.wants_library = False
        row = QHBoxLayout()
        self.play_button = QPushButton(self.tr("Play"))
        self.play_button.clicked.connect(self._play)
        self.stop_button = QPushButton(self.tr("Stop"))
        self.stop_button.clicked.connect(self._stop_playing)
        row.addWidget(self.play_button)
        row.addWidget(self.stop_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.use_button = self.buttons.addButton(
            self.tr("Use on the pads") if several else self.tr("Use on the pad"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.use_button.setDefault(True)
        self.buttons.accepted.connect(self._use)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        window_size.fit_to_screen(self, 720, 520)
        self._refill()

    # ---- list --------------------------------------------------------------
    def _refill(self, *_args) -> None:
        criteria = sl.SampleFilter(text=self.search.text(), kind=self.kind_box.currentData() or "")
        self._shown = sl.filter_samples(self._samples, criteria)
        self.table.setRowCount(len(self._shown))
        for row, sample in enumerate(self._shown):
            cells = (
                sample.name,
                label(sl.KIND_LABELS.get(sample.kind, sl.KIND_LABELS[sl.OTHER])),
                label(sl.SHAPE_LABELS[sample.shape]),
                f"{sample.bpm:.0f}" if sample.bpm else "",
                format_length(sample.duration),
                sample.pack,
            )
            for column, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setToolTip(sample.path)
                self.table.setItem(row, column, item)
        self.table.horizontalHeader().setSectionResizeMode(0, self.table.horizontalHeader().ResizeMode.Stretch)
        if self._shown and not self._several:
            self.table.selectRow(0)
        self._update_buttons()

    @property
    def selected(self) -> sl.Sample | None:
        picked = self.selected_all
        return picked[0] if picked else None

    @property
    def selected_all(self) -> list[sl.Sample]:
        rows = sorted(index.row() for index in self.table.selectionModel().selectedRows()) if self.table.selectionModel() else []
        return [self._shown[row] for row in rows if row < len(self._shown)]

    def _update_buttons(self) -> None:
        have = self.selected is not None
        self.use_button.setEnabled(have)
        self.play_button.setEnabled(have and self._audition is not None)
        self.stop_button.setEnabled(self._stop is not None)

    # ---- actions -----------------------------------------------------------
    def _play(self) -> None:
        sample = self.selected
        if sample is not None and self._audition is not None:
            self._audition(sample)

    def _stop_playing(self) -> None:
        if self._stop is not None:
            self._stop()

    def _use(self) -> None:
        sample = self.selected
        if sample is None:
            return
        self._stop_playing()
        self.chosen = sample
        self.chosen_many = self.selected_all
        self.accept()

    def _open_library(self) -> None:
        self.wants_library = True
        self.reject()

    def done(self, result: int) -> None:
        self._stop_playing()
        super().done(result)
