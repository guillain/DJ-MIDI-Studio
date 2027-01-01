"""The Samples page of the Music tab: short sounds for pads, kept apart from the tracks.

Folders of samples are scanned into the library's own tables (`library.samples`): each
sample gets a type (kick, snare, vocal, effect…), a shape (one-shot or loop), a tempo and
a key when its name or tags say so, and the pack (folder) it comes from. The DJ finds
them with filters, corrects what was guessed, adds tags, stars favourites, sets how a
sample plays by default (one-shot / loop / hold, volume) and listens to it on the pads'
own output. A sample is dragged from the table onto a pad of the Designer.

Nothing here touches the files: the index and the DJ's notes live in the library database.
"""

from __future__ import annotations

import dataclasses
import json
import weakref
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QMimeData,
    QPointF,
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi import sampler
from djmidi.gui import help_texts
from djmidi.gui.action_groups import action_section
from djmidi.gui.empty_state import EmptyState
from djmidi.gui.help_button import help_button
from djmidi.gui.translation import translator
from djmidi.gui.window_size import ResponsiveRow
from djmidi.library import samples as sl
from djmidi.library.db import LibraryDB

AUDITION_KEY = ("samples", "audition")
WAVE_BARS = 160
WAVE_MAX_SECONDS = 120  # a longer file is not decoded just to draw it
SCAN_SLICE_MS = 25  # how long one timer tick stores read files before handing the window back
SCAN_POLL_MS = 30  # how often the window takes what the scan thread has read
MIME_SAMPLE = sampler.SAMPLE_MIME  # the Designer reads how a sample plays from it

FAVOURITE, NAME, KIND, SHAPE, BPM, KEY, LENGTH, PACK, TAGS = range(9)


class _SortItem(QTableWidgetItem):
    """A cell that sorts by a number, not by its text."""

    def __lt__(self, other: QTableWidgetItem) -> bool:
        mine, theirs = self.data(Qt.ItemDataRole.UserRole + 1), other.data(Qt.ItemDataRole.UserRole + 1)
        if mine is None or theirs is None:
            return (mine is None) and (theirs is not None)
        return mine < theirs


class _SampleTable(QTableWidget):
    """The sample table: a row is dragged out as its file (a pad accepts it) and as how it plays."""

    sounds_of = None  # set by the page: sample ids -> the pad sounds (mode, volume, trim) they stand for

    def mimeData(self, items):
        rows = sorted({item.row() for item in items})
        mime = QMimeData()
        paths = [self.item(row, NAME).data(Qt.ItemDataRole.UserRole) for row in rows]
        mime.setUrls([QUrl.fromLocalFile(path) for path in paths])
        if self.sounds_of is not None:
            ids = [self.item(row, NAME).data(Qt.ItemDataRole.UserRole + 2) for row in rows]
            mime.setData(MIME_SAMPLE, json.dumps([sound.to_dict() for sound in self.sounds_of(ids)]).encode())
        return mime


class TrimBar(QWidget):
    """A sample's waveform with two handles: drag them to choose the part that plays (the file is never changed)."""

    trimChanged = Signal(float, object)  # start in seconds, end in seconds or None for "to the end"
    HANDLE_GRAB_PX = 8

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(64)
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        self.setToolTip(self.tr("Drag the two ends to choose the part of the sample that plays."))
        self.setAccessibleName(self.tr("Waveform with the start and end of the sample"))
        self._peaks: list[float] = []
        self._duration = 0.0
        self._start = 0.0
        self._end: float | None = None
        self._dragging: str | None = None

    def sizeHint(self) -> QSize:
        return QSize(200, 64)

    def set_data(self, peaks: list[float], duration: float, start: float, end: float | None) -> None:
        self._peaks, self._duration, self._start, self._end = peaks, duration, start, end
        self.setEnabled(duration > 0)
        self.update()

    def clear(self) -> None:
        self.set_data([], 0.0, 0.0, None)

    def _x(self, seconds: float) -> float:
        return seconds / self._duration * self.width() if self._duration else 0.0

    def _seconds(self, x: float) -> float:
        return max(0.0, min(self._duration, x / max(1, self.width()) * self._duration))

    def _end_seconds(self) -> float:
        return self._duration if self._end is None else min(self._end, self._duration)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        palette = self.palette()
        painter.fillRect(self.rect(), palette.color(QPalette.ColorRole.Base))
        if not self._duration or not self._peaks:
            return
        inside = palette.color(QPalette.ColorRole.Highlight)
        outside = QColor(palette.color(QPalette.ColorRole.Mid))
        middle = self.height() / 2
        start_x, end_x = self._x(self._start), self._x(self._end_seconds())
        step = self.width() / len(self._peaks)
        for index, peak in enumerate(self._peaks):
            x = index * step
            painter.setPen(QPen(inside if start_x <= x <= end_x else outside, max(1.0, step - 1)))
            half = max(1.0, peak * (middle - 3))
            painter.drawLine(QPointF(x + step / 2, middle - half), QPointF(x + step / 2, middle + half))
        painter.setPen(QPen(palette.color(QPalette.ColorRole.Text), 2))
        for x in (start_x, end_x):
            painter.drawLine(QPointF(x, 0), QPointF(x, self.height()))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._duration:
            return
        x = event.position().x()
        near_start = abs(x - self._x(self._start))
        near_end = abs(x - self._x(self._end_seconds()))
        self._dragging = "start" if near_start <= near_end else "end"
        self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging is None or not self._duration:
            return
        seconds = self._seconds(event.position().x())
        minimum = 0.01
        if self._dragging == "start":
            self._start = min(seconds, self._end_seconds() - minimum)
        else:
            self._end = max(seconds, self._start + minimum)
            if self._end >= self._duration - 0.001:
                self._end = None
        self.update()

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        if self._dragging is not None:
            self._dragging = None
            self.trimChanged.emit(self._start, self._end)


def label(text: str) -> str:
    """A kind or shape name (marked in `library.samples`) in the interface language."""
    return QCoreApplication.translate("Samples", text)


def format_length(seconds: float | None) -> str:
    if not seconds:
        return ""
    return f"{seconds:.2f} s" if seconds < 10 else f"{int(seconds // 60)}:{int(seconds % 60):02d}"


class SamplesView(QWidget):
    changed = Signal()  # the library of samples was scanned or a sample edited

    def __init__(
        self,
        db: Callable[[], LibraryDB],
        sampler_output: Callable[[], object] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._db = db
        self._sampler_output = sampler_output
        self._store: sl.SampleStore | None = None
        self._samples: list[sl.Sample] = []
        self._roots: list[sl.SampleRoot] = []
        self._waves: dict[tuple[str, float], tuple[list[float], float]] = {}
        self._loaded = False  # the database opens when the page is first shown, not when the window is built
        self._selected: sl.Sample | None = None
        self._loading = False
        # The files are read on a background thread (`SampleFolderReader`); this timer stores what it read.
        self._scan_steps: sl.SampleFolderReader | None = None
        self._scan_root: sl.SampleRoot | None = None
        self._scan_seen: list[str] = []
        self._scan_counts = {"added": 0, "updated": 0, "unchanged": 0}
        self._scan_queue: list[str] = []
        self._scan_timer = QTimer(self, interval=SCAN_POLL_MS, timeout=self._scan_tick)
        self.status_text = ""

        # The page scrolls when the window is short: nothing is squeezed (issue #19).
        body = QWidget()
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(body)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(area)
        layout = QVBoxLayout(body)
        layout.addWidget(self._build_folders())
        layout.addWidget(self._build_filters())
        layout.addWidget(ResponsiveRow([(self._build_table(), 3), (self._build_editor(), 1)], spacing=10), 1)
        self._refresh_all()
        self._show_selected()  # nothing picked yet: the editor is greyed, not showing "Kick" as if a sample were open

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._loaded:
            self.reload()

    # ---- building ----------------------------------------------------------
    def _build_folders(self) -> QGroupBox:
        group = QGroupBox(self.tr("Sample folders"))
        box = QVBoxLayout(group)
        top = QHBoxLayout()
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        top.addWidget(self.summary, 1)
        top.addWidget(help_button(self, *help_texts.SAMPLE_LIBRARY))
        box.addLayout(top)
        self.roots_list = QListWidget()
        self.roots_list.setMaximumHeight(72)
        self.roots_list.setToolTip(self.tr("Folders this app indexes as samples. Scanning never modifies your files."))
        box.addWidget(self.roots_list)
        self.add_button = QPushButton(self.tr("Add folder…"))
        self.add_button.setToolTip(self.tr("Pick a folder of samples (a pack, or all your packs): it is scanned, no file is touched."))
        self.add_button.clicked.connect(self.add_folder)
        self.scan_button = QPushButton(self.tr("Scan"))
        self.scan_button.setToolTip(self.tr("Read the folders again: new files are added, changed ones refreshed."))
        self.scan_button.clicked.connect(self.scan_all)
        self.remove_button = QPushButton(self.tr("Remove folder"))
        self.remove_button.setToolTip(self.tr("Forget the selected folder and what you noted on its samples. The files stay."))
        self.remove_button.clicked.connect(self.remove_selected_folder)
        box.addWidget(action_section(self.tr("Folders"), [(self.add_button, "add"), (self.scan_button, "scan"), (self.remove_button, "remove")]))
        # While a scan runs: how far it is, and a way to stop it (the window keeps answering meanwhile).
        self.scan_progress_row = QWidget()
        progress_row = QHBoxLayout(self.scan_progress_row)
        progress_row.setContentsMargins(0, 0, 0, 0)
        self.scan_progress = QProgressBar()
        self.scan_progress.setTextVisible(False)
        self.scan_progress.setMaximumHeight(10)
        self.stop_scan_button = QPushButton(self.tr("Stop"))
        self.stop_scan_button.setToolTip(self.tr("Stop the scan: what is read so far is kept, Scan goes on later."))
        self.stop_scan_button.clicked.connect(self.stop_scan)
        progress_row.addWidget(self.scan_progress, 1)
        progress_row.addWidget(self.stop_scan_button)
        self.scan_progress_row.setVisible(False)
        box.addWidget(self.scan_progress_row)
        self.roots_list.itemSelectionChanged.connect(self._update_buttons)
        return group

    def _build_filters(self) -> QWidget:
        from djmidi.gui.action_groups import FlowLayout

        holder = QWidget()
        flow = FlowLayout(holder)
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.tr("Search samples…"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(160)
        self.kind_filter = QComboBox()
        self.kind_filter.addItem(self.tr("All types"), "")
        for kind in sl.KIND_ORDER:
            self.kind_filter.addItem(label(sl.KIND_LABELS[kind]), kind)
        self.shape_filter = QComboBox()
        self.shape_filter.addItem(self.tr("One-shots and loops"), "")
        for shape in sl.SHAPES:
            self.shape_filter.addItem(label(sl.SHAPE_LABELS[shape]), shape)
        self.pack_filter = QComboBox()
        self.tag_filter = QComboBox()
        self.key_filter = QLineEdit()
        self.key_filter.setPlaceholderText(self.tr("Goes with key…"))
        self.key_filter.setToolTip(self.tr("A key (Am, 8A): shows the samples in that key, its relative and its neighbours on the wheel."))
        self.key_filter.setMaximumWidth(130)
        self.favourites_only = QCheckBox(self.tr("Favourites"))
        for widget in (self.search, self.kind_filter, self.shape_filter, self.pack_filter, self.tag_filter, self.key_filter, self.favourites_only):
            flow.addWidget(widget)
        self.search.textChanged.connect(self._apply_filters)
        self.key_filter.textChanged.connect(self._apply_filters)
        for combo in (self.kind_filter, self.shape_filter, self.pack_filter, self.tag_filter):
            combo.currentIndexChanged.connect(self._apply_filters)
        self.favourites_only.toggled.connect(self._apply_filters)
        return holder

    def _build_table(self) -> QWidget:
        self.table = _SampleTable(0, 9)
        self.table.setHorizontalHeaderLabels(
            ["★", self.tr("Name"), self.tr("Type"), self.tr("Shape"), self.tr("BPM"), self.tr("Key"), self.tr("Length"), self.tr("Pack"), self.tr("Tags")]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.setSortingEnabled(True)
        self.table.setDragEnabled(True)
        self.table.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        for column in (FAVOURITE, KIND, SHAPE, BPM, KEY, LENGTH, PACK):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(NAME, QHeaderView.ResizeMode.Stretch)
        self.table.sortByColumn(NAME, Qt.SortOrder.AscendingOrder)
        self.table.setMinimumHeight(260)
        view_ref = weakref.ref(self)  # a weak link: the table must not keep its page alive (a reference cycle)
        self.table.sounds_of = lambda ids: view._pad_sounds_of(ids) if (view := view_ref()) is not None else []
        self.table.itemSelectionChanged.connect(self._on_selection)
        self.table.cellDoubleClicked.connect(lambda *_: self.audition())
        self.table.horizontalHeader().setToolTip(self.tr("Click a title to sort. Drag a sample onto a pad in the Designer."))
        self.empty = EmptyState(
            self.table,
            "♪",
            self.tr("No samples yet"),
            self.tr("Add the folder that holds your samples (kicks, loops, vocal shots…) and scan it: nothing in your files changes."),
            (self.tr("Add folder…"), self.add_folder),
            is_empty=lambda: self.table.rowCount() == 0,
            top=True,  # the page scrolls: centred, its Add folder… button fell under the window's edge
        )
        return self.table

    def _build_editor(self) -> QWidget:
        group = QGroupBox(self.tr("Selected sample"))
        box = QVBoxLayout(group)
        self.name_label = QLabel(self.tr("Pick a sample to listen to it and set how it plays."))
        self.name_label.setWordWrap(True)
        box.addWidget(self.name_label)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.favourite_box = QCheckBox(self.tr("Favourite"))
        form.addRow(self.favourite_box)
        self.kind_box = QComboBox()
        for kind in sl.KIND_ORDER:
            self.kind_box.addItem(label(sl.KIND_LABELS[kind]), kind)
        form.addRow(self.tr("Type"), self.kind_box)
        self.shape_box = QComboBox()
        for shape in sl.SHAPES:
            self.shape_box.addItem(label(sl.SHAPE_LABELS[shape]), shape)
        form.addRow(self.tr("Shape"), self.shape_box)
        self.bpm_spin = QDoubleSpinBox()
        self.bpm_spin.setRange(0, 250)
        self.bpm_spin.setDecimals(1)
        self.bpm_spin.setSpecialValueText("—")
        form.addRow(self.tr("BPM"), self.bpm_spin)
        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText(self.tr("Am or 8A"))
        form.addRow(self.tr("Key"), self.key_edit)
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText(self.tr("reggae, dub, tek…"))
        form.addRow(self.tr("Tags"), self.tags_edit)
        self.mode_box = QComboBox()
        self.mode_box.addItem(self.tr("As its shape"), "")
        self.mode_box.addItem(self.tr("One-shot (punch)"), sampler.ONE_SHOT)
        self.mode_box.addItem(self.tr("Loop"), sampler.LOOP)
        self.mode_box.addItem(self.tr("Hold (while pressed)"), sampler.HOLD)
        self.mode_box.setToolTip(self.tr("How a pad plays it: once, in a loop, or only while the pad is held."))
        form.addRow(self.tr("Plays as"), self.mode_box)
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(sampler.DEFAULT_VOLUME)
        form.addRow(self.tr("Volume"), self.volume_slider)
        self.trim_bar = TrimBar()
        form.addRow(self.trim_bar)
        self.start_spin = QDoubleSpinBox()
        self.start_spin.setRange(0, 3600)
        self.start_spin.setDecimals(3)
        self.start_spin.setSuffix(self.tr(" s"))
        self.start_spin.setToolTip(self.tr("Where the sample starts, in seconds. The file itself is never cut."))
        form.addRow(self.tr("Starts at"), self.start_spin)
        self.end_spin = QDoubleSpinBox()
        self.end_spin.setRange(0, 3600)
        self.end_spin.setDecimals(3)
        self.end_spin.setSuffix(self.tr(" s"))
        self.end_spin.setSpecialValueText(self.tr("End of file"))
        self.end_spin.setToolTip(self.tr("Where the sample stops, in seconds."))
        form.addRow(self.tr("Ends at"), self.end_spin)
        self.loop_box = QComboBox()
        self.loop_box.addItem(self.tr("Whole sample"), None)
        for beats in sl.LOOP_BEAT_CHOICES:
            self.loop_box.addItem(self.tr("{count} beat(s)").format(count=beats), beats)
        self.loop_box.setToolTip(
            self.tr("Cut a loop to a whole number of beats at its tempo, so it repeats cleanly. Needs a BPM.")
        )
        form.addRow(self.tr("Loop length"), self.loop_box)
        box.addLayout(form)
        self.play_button = QPushButton(self.tr("Play"))
        self.play_button.setToolTip(self.tr("Listen to it on the output you chose for the pads (Preferences → Sound)."))
        self.play_button.clicked.connect(self.audition)
        self.stop_button = QPushButton(self.tr("Stop"))
        self.stop_button.clicked.connect(self.stop_audition)
        self.shape_button = QPushButton(self.tr("Shape the sound…"))
        self.shape_button.setToolTip(
            self.tr("Equaliser, filter, pitch, backwards, echo and reverb: every pad it goes on plays it this way "
                    "(your file is not changed)")
        )
        self.shape_button.clicked.connect(self.shape_sound)
        box.addWidget(action_section(
            self.tr("Listen and shape"), [(self.play_button, "play"), (self.stop_button, "stop"), (self.shape_button, "edit")]
        ))
        self.hint_label = QLabel(self.tr("Drag a sample onto a pad in the Designer: it brings the way you set it to play."))
        self.hint_label.setWordWrap(True)
        self.hint_label.setProperty("hint", True)
        box.addWidget(self.hint_label)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        box.addWidget(self.status_label)
        box.addStretch(1)
        for widget, signal in (
            (self.favourite_box, self.favourite_box.toggled),
            (self.kind_box, self.kind_box.activated),
            (self.shape_box, self.shape_box.activated),
            (self.bpm_spin, self.bpm_spin.editingFinished),
            (self.key_edit, self.key_edit.editingFinished),
            (self.tags_edit, self.tags_edit.editingFinished),
            (self.mode_box, self.mode_box.activated),
            (self.volume_slider, self.volume_slider.sliderReleased),
        ):
            signal.connect(self._save_edits)
        self.start_spin.editingFinished.connect(self._on_trim_typed)
        self.end_spin.editingFinished.connect(self._on_end_typed)
        self.loop_box.activated.connect(self._on_loop_chosen)
        self.trim_bar.trimChanged.connect(self._on_trim_dragged)
        self.volume_slider.valueChanged.connect(lambda _v: self._save_edits() if not self.volume_slider.isSliderDown() else None)
        self._editor_widgets = [self.favourite_box, self.kind_box, self.shape_box, self.bpm_spin, self.key_edit, self.tags_edit,
                                self.mode_box, self.volume_slider, self.trim_bar, self.start_spin, self.end_spin, self.loop_box,
                                self.play_button, self.stop_button, self.shape_button]
        return group

    # ---- data --------------------------------------------------------------
    @property
    def store(self) -> sl.SampleStore:
        db = self._db()
        # The library may have been closed and opened again (a backup restored): never keep the closed one.
        if self._store is None or self._store._db is not db:
            self._store = sl.SampleStore(db)
        return self._store

    def reload(self) -> None:
        self._loaded = True
        self._samples = self.store.list()
        self._roots = self.store.list_roots()
        self._refresh_all()

    def _refresh_all(self) -> None:
        self._loading = True
        try:
            self._refresh_roots()
            self._refresh_filter_choices()
        finally:
            self._loading = False
        self._apply_filters()

    def _refresh_roots(self) -> None:
        self.roots_list.clear()
        for root in self._roots:
            self.roots_list.addItem(root.path)
        present = [s for s in self._samples if not s.missing]
        if self._roots:
            self.summary.setText(self.tr("{count} samples in {folders} folder(s).").format(count=len(present), folders=len(self._roots)))
        else:
            self.summary.setText(self.tr("Short sounds for your pads, apart from your tracks: add a folder to begin."))
        self._update_buttons()

    def _refresh_filter_choices(self) -> None:
        for combo, first, values in (
            (self.pack_filter, self.tr("All packs"), sl.packs_of(self._samples)),
            (self.tag_filter, self.tr("All tags"), sl.tags_of(self._samples)),
        ):
            keep = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(first, "")
            for value in values:
                combo.addItem(value, value)
            index = combo.findData(keep) if keep else 0
            combo.setCurrentIndex(max(index, 0))
            combo.blockSignals(False)

    def criteria(self) -> sl.SampleFilter:
        return sl.SampleFilter(
            text=self.search.text(),
            kind=self.kind_filter.currentData() or "",
            shape=self.shape_filter.currentData() or "",
            pack=self.pack_filter.currentData() or "",
            tag=self.tag_filter.currentData() or "",
            key=self.key_filter.text().strip(),
            favourites=self.favourites_only.isChecked(),
        )

    def _apply_filters(self) -> None:
        if self._loading:
            return
        shown = sl.filter_samples(self._samples, self.criteria())
        selected_id = self._selected.id if self._selected else None
        self.table.clearSelection()  # a row left highlighted by the rebuild would not reach the editor
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(shown))
        for row, sample in enumerate(shown):
            self._fill_row(row, sample)
        self.table.setSortingEnabled(True)
        if selected_id is not None:
            self._select_id(selected_id)

    def _fill_row(self, row: int, sample: sl.Sample) -> None:
        def text_item(value: str, sort: object = None) -> QTableWidgetItem:
            item = _SortItem(value)
            item.setData(Qt.ItemDataRole.UserRole + 1, sort if sort is not None else value.lower())
            return item

        cells = {
            FAVOURITE: text_item("★" if sample.favourite else "", 0 if sample.favourite else 1),
            NAME: text_item(sample.name),
            KIND: text_item(label(sl.KIND_LABELS.get(sample.kind, sl.KIND_LABELS[sl.OTHER]))),
            SHAPE: text_item(label(sl.SHAPE_LABELS.get(sample.shape, sample.shape))),
            BPM: text_item(f"{sample.bpm:g}" if sample.bpm else "", sample.bpm or 0.0),
            KEY: text_item(sample.camelot or sample.key or ""),
            LENGTH: text_item(format_length(sample.duration), sample.duration or 0.0),
            PACK: text_item(sample.pack),
            TAGS: text_item(sample.tags),
        }
        for column, item in cells.items():
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if sample.missing:
                item.setForeground(self.palette().color(self.palette().ColorRole.PlaceholderText))
            self.table.setItem(row, column, item)
        name = self.table.item(row, NAME)
        name.setData(Qt.ItemDataRole.UserRole, sample.path)
        name.setData(Qt.ItemDataRole.UserRole + 2, sample.id)
        name.setToolTip(sample.path + (self.tr("\n(file not found)") if sample.missing else ""))

    # ---- selection and editing ---------------------------------------------
    def _select_id(self, sample_id: int) -> None:
        for row in range(self.table.rowCount()):
            if self.table.item(row, NAME).data(Qt.ItemDataRole.UserRole + 2) == sample_id:
                self.table.selectRow(row)
                return
        self._selected = None
        self._show_selected()

    def selected_ids(self) -> list[int]:
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        return [self.table.item(row, NAME).data(Qt.ItemDataRole.UserRole + 2) for row in rows]

    def _on_selection(self) -> None:
        ids = self.selected_ids()
        by_id = {s.id: s for s in self._samples}
        self._selected = by_id.get(ids[0]) if len(ids) == 1 else None
        self._show_selected(multiple=len(ids) > 1)

    def _show_selected(self, multiple: bool = False) -> None:
        sample = self._selected
        self._loading = True
        try:
            for widget in self._editor_widgets:
                widget.setEnabled(sample is not None)
            if sample is None:
                self.trim_bar.clear()
                self.name_label.setText(
                    self.tr("Several samples selected: drag them onto pads together.") if multiple else self.tr("Pick a sample to listen to it and set how it plays.")
                )
                return
            shaped = sample.sound.summary(translator("SoundShape"))
            name = self.tr("{name} · {shape}").format(name=sample.name, shape=shaped) if shaped else sample.name
            self.name_label.setText(f"<b>{name}</b><br>{sample.path}" + (f"<br>{self.tr('File not found')}" if sample.missing else ""))
            self.favourite_box.setChecked(sample.favourite)
            self.kind_box.setCurrentIndex(max(self.kind_box.findData(sample.kind), 0))
            self.shape_box.setCurrentIndex(max(self.shape_box.findData(sample.shape), 0))
            self.bpm_spin.setValue(sample.bpm or 0.0)
            self.key_edit.setText(sample.key or "")
            self.tags_edit.setText(sample.tags)
            self.mode_box.setCurrentIndex(max(self.mode_box.findData(sample.mode), 0))
            self.volume_slider.setValue(sample.volume)
            self.start_spin.setValue(sample.start)
            self.end_spin.setValue(sample.end or 0.0)
            self.loop_box.setCurrentIndex(max(self.loop_box.findData(sample.loop_beats), 0))
            self.loop_box.setEnabled(bool(sample.bpm))
            self._show_wave(sample)
        finally:
            self._loading = False

    def _save_edits(self, *_args: object) -> None:
        sample = self._selected
        if self._loading or sample is None:
            return
        key = self.key_edit.text().strip()
        changes: dict[str, object] = {
            "favourite": self.favourite_box.isChecked(),
            "kind": self.kind_box.currentData(),
            "shape": self.shape_box.currentData(),
            "bpm": self.bpm_spin.value() or None,
            "key": key or None,
            "tags": self.tags_edit.text(),
            "mode": self.mode_box.currentData() or "",
            "volume": self.volume_slider.value(),
            "start_s": self.start_spin.value(),
            "end_s": self.end_spin.value() or None,
            "loop_beats": self.loop_box.currentData(),
        }
        # Only what the DJ really changed locks a guessed fact against a rescan.
        current = {"favourite": sample.favourite, "kind": sample.kind, "shape": sample.shape, "bpm": sample.bpm,
                   "key": sample.key, "tags": " ".join(sl.split_tags(sample.tags)), "mode": sample.mode, "volume": sample.volume,
                   "start_s": sample.start, "end_s": sample.end, "loop_beats": sample.loop_beats}
        changes["tags"] = " ".join(sl.split_tags(str(changes["tags"])))
        changes = {name: value for name, value in changes.items() if value != current[name]}
        if not changes:
            return
        self.store.update(sample.id, **changes)
        self._reload_keeping_selection(sample.id)
        self.changed.emit()

    def _show_wave(self, sample: sl.Sample) -> None:
        """Draw the sample's waveform with its start and end (short files only: it is decoded to draw it)."""
        if sample.missing or (sample.duration or 0) > WAVE_MAX_SECONDS:
            self.trim_bar.clear()
            return
        key = (sample.path, sample.mtime)
        if key not in self._waves:
            try:
                data = sampler.load_sound(sample.path)
            except sampler.SoundError:
                self.trim_bar.clear()
                return
            self._waves[key] = (sampler.peaks(data, WAVE_BARS), len(data) / sampler.RATE)
        peaks, duration = self._waves[key]
        self.trim_bar.set_data(peaks, duration, sample.start, sample.play_end)

    def _on_trim_dragged(self, start: float, end: object) -> None:
        """A handle was dragged: the explicit trim replaces a loop length in beats."""
        self._loading = True
        try:
            self.start_spin.setValue(start)
            self.end_spin.setValue(end or 0.0)
            self.loop_box.setCurrentIndex(0)
        finally:
            self._loading = False
        self._save_edits()

    def _on_trim_typed(self) -> None:
        self._save_edits()

    def _on_end_typed(self) -> None:
        if self.end_spin.value() > 0:
            self.loop_box.setCurrentIndex(0)  # an end typed in seconds replaces a length in beats
        self._save_edits()

    def _on_loop_chosen(self, _index: int) -> None:
        if self.loop_box.currentData():
            self.end_spin.setValue(0.0)  # the length in beats decides where it stops
        self._save_edits()

    def _reload_keeping_selection(self, sample_id: int) -> None:
        self._samples = self.store.list()
        self._selected = next((s for s in self._samples if s.id == sample_id), None)
        self._loading = True
        try:
            self._refresh_filter_choices()
        finally:
            self._loading = False
        self._apply_filters()
        self._show_selected()

    def _pad_sounds_of(self, ids: list[int]) -> list[sampler.PadSound]:
        return [sample.pad_sound() for sample_id in ids if (sample := self.sample(sample_id)) is not None]

    def sample(self, sample_id: int) -> sl.Sample | None:
        return next((s for s in self._samples if s.id == sample_id), None)

    def select_sample(self, sample_id: int) -> None:
        self._select_id(sample_id)

    # ---- listening ---------------------------------------------------------
    def audition(self) -> None:
        sample = self._selected
        if sample is None or self._sampler_output is None:
            return
        output = self._sampler_output()
        problem = output.press(AUDITION_KEY, sample.pad_sound())
        self.status_label.setText(problem or "")

    def shape_sound(self) -> bool:
        """Shape the sound…: the selected sample's equaliser, filter, pitch, echo… kept in the library (pads it
        goes on later play it shaped). True when it changed."""
        from djmidi.gui.sound_shape_dialog import SoundShapeDialog

        sample = self._selected
        if sample is None:
            return False
        output = self._sampler_output() if self._sampler_output is not None else None

        def listen(sound: sampler.PadSound) -> None:
            if output is not None:
                output.press(AUDITION_KEY, dataclasses.replace(sound, mode=sampler.HOLD))

        dialog = SoundShapeDialog(sample.pad_sound(), listen if output is not None else None, self.stop_audition, self)
        accepted = self._run_shape_dialog(dialog)
        self.stop_audition()
        if not accepted or dialog.shape() == sample.sound:
            return False
        self.store.update(sample.id, sound=dialog.shape())
        self._reload_keeping_selection(sample.id)
        self.changed.emit()
        return True

    def _run_shape_dialog(self, dialog) -> bool:  # tests answer it
        return dialog.exec() == QDialog.DialogCode.Accepted

    def library(self) -> list[sl.Sample]:
        """Every sample of the library (the Designer's picker): read from the database, whether or not the page was shown."""
        return self.store.list()

    def sample_at(self, path: str) -> sl.Sample | None:
        """The library's sample for a file, if it is one (the Designer asks to keep a pad's settings in step)."""
        return self.store.get_by_path(path)

    def play_sample(self, sample: sl.Sample) -> None:
        """Listen to a sample on the pads' output without selecting it here (the Designer's picker)."""
        if self._sampler_output is not None:
            self._sampler_output().press(AUDITION_KEY, sample.pad_sound())

    def stop_audition(self) -> None:
        if self._sampler_output is not None:
            self._sampler_output().sampler.stop(AUDITION_KEY)

    # ---- folders and scanning ----------------------------------------------
    def _update_buttons(self) -> None:
        busy = self._scan_steps is not None
        self.add_button.setEnabled(not busy)
        self.scan_button.setEnabled(bool(self.roots_list.count()) and not busy)
        self.remove_button.setEnabled(bool(self.roots_list.selectedItems()) and not busy)

    def add_file(self, path: str) -> sl.Sample | None:
        """A file the app just made (a loop saved from the looper) goes into the library at once."""
        sample = sl.add_file(self._db(), path)
        self.reload()
        self.changed.emit()
        return sample

    def add_folder(self, folder: str | None = None) -> None:
        if not isinstance(folder, str) or not folder:
            folder = QFileDialog.getExistingDirectory(self, self.tr("Choose a folder of samples"))
        if not folder:
            return
        self.store.add_root(folder)
        self._queue_scan([folder])

    def scan_all(self) -> None:
        self._queue_scan([root.path for root in self.store.list_roots()])

    def _queue_scan(self, paths: list[str]) -> None:
        self._scan_queue.extend(paths)
        if self._scan_steps is None:
            self._next_scan()

    def _next_scan(self) -> None:
        if not self._scan_queue:
            self._scan_steps = None
            self._scan_timer.stop()
            self.scan_progress_row.setVisible(False)
            self.reload()
            self.changed.emit()
            return
        path = self._scan_queue.pop(0)
        self._scan_root = self.store.add_root(path)
        self._roots = self.store.list_roots()
        self._refresh_roots()  # the folder shows in the list as soon as its scan starts
        known = {s.path: (s.size, s.mtime) for s in self.store.list(self._scan_root.id) if not s.missing}
        self._scan_seen = []
        self._scan_counts = {"added": 0, "updated": 0, "unchanged": 0}
        self._scan_steps = sl.SampleFolderReader(path, known)
        self._scan_steps.start()
        self.status_text = self.tr("Scanning…")
        self.summary.setText(self.status_text)
        self.scan_progress.setRange(0, 0)  # counting the files first: a busy bar
        self.scan_progress_row.setVisible(True)
        self._scan_timer.start()
        self._update_buttons()

    def _scan_tick(self) -> None:
        import queue
        import time

        reader = self._scan_steps
        if reader is None:
            return
        deadline = time.monotonic() + SCAN_SLICE_MS / 1000
        store = self.store
        while time.monotonic() < deadline:
            try:
                item = reader.results.get_nowait()
            except queue.Empty:
                break
            self._scan_seen.append(item.path)
            if item.facts is None:
                self._scan_counts["unchanged"] += 1
                continue
            existing = store.get_by_path(item.path)
            self._scan_counts["updated" if existing else "added"] += 1
            store.upsert(self._scan_root.id, item.path, item.size, item.mtime, item.facts, existing)
        folder = Path(reader.root_path).name or str(reader.root_path)
        if reader.done and reader.results.empty():
            self._end_folder(reader)
            return
        if reader.total is None:
            self.summary.setText(
                self.tr("Looking for audio files in {folder}… {count} found").format(folder=folder, count=reader.found)
            )
        else:
            self.scan_progress.setRange(0, max(reader.total, 1))
            self.scan_progress.setValue(len(self._scan_seen))
            self.summary.setText(
                self.tr("Scanning {folder}… {done} / {total} files").format(
                    folder=folder, done=len(self._scan_seen), total=reader.total
                )
            )

    def _end_folder(self, reader: sl.SampleFolderReader) -> None:
        """One folder read: keep what was stored; a folder read to its end also flags the files now gone."""
        self._db().commit()
        if not reader.stopped and reader.error is None and self._scan_root is not None:
            self.store.mark_missing_except(self._scan_root.id, self._scan_seen)
        if reader.error is not None:
            self._scan_queue.clear()
        self._next_scan()
        if reader.error is not None:
            self.summary.setText(self.tr("The scan stopped: {error}").format(error=reader.error))
        elif reader.stopped:
            self.summary.setText(
                self.tr("Scan stopped: {count} files read and kept. Scan reads the rest.").format(count=len(self._scan_seen))
            )

    def stop_scan(self) -> None:
        """Stop button: the folders still queued are dropped, the files read so far are kept."""
        self._scan_queue.clear()
        if self._scan_steps is not None:
            self._scan_steps.stop()

    def finish_scan(self) -> None:
        """Run a started scan to its end now (what the timer does, without waiting): tests, scripted use."""
        while self._scan_steps is not None:
            self._scan_steps.wait(5)
            self._scan_tick()

    def remove_selected_folder(self) -> None:
        items = self.roots_list.selectedItems()
        if not items:
            return
        path = items[0].text()
        for root in self.store.list_roots():
            if root.path == path:
                self.store.remove_root(root.id)
        self._selected = None
        self.reload()
        self.changed.emit()

    def shutdown(self) -> None:
        self._scan_timer.stop()
        if self._scan_steps is not None:
            self._scan_steps.stop()
        self._scan_steps = None
        self.stop_audition()
        self._store = None

