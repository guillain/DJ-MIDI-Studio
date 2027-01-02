"""Split into stems: the selected tracks split into vocals, drums, bass and melody (library.stems).

The splitting runs on a worker thread, one track after the other; the window polls its queue. Stop
waits for the track being split (Demucs can't be interrupted) and skips the others."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from djmidi.gui import help_texts
from djmidi.gui.action_groups import FlowLayout
from djmidi.gui.file_reveal import reveal_in_file_manager
from djmidi.gui.help_button import help_button
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible
from djmidi.library import stems

Splitter = Callable[[str, Callable[[float], None]], stems.StemSet]


def _default_splitter(source: str, progress: Callable[[float], None]) -> stems.StemSet:
    return stems.split(source, progress)


class StemsDialog(QDialog):
    copy_requested = Signal(str, list)
    """(playlist name, stem paths): the library copies them to a drive as it does a playlist."""
    play_requested = Signal(str)
    """A track's source path: open it in the Stems player."""

    def __init__(
        self,
        sources: list[str],
        parent=None,
        *,
        splitter: Splitter | None = None,
        engine_installed: bool | None = None,
        model_ready: bool | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Split into stems"))
        self.sources = list(dict.fromkeys(sources))
        self._splitter = splitter or _default_splitter
        installed = stems.engine_installed() if engine_installed is None else engine_installed
        ready = stems.model_ready() if model_ready is None else model_ready
        self._installed = installed
        self.results: dict[str, stems.StemSet] = {}
        self._events: queue.SimpleQueue[tuple[str, str, object]] = queue.SimpleQueue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        fit_to_screen(self, 760, 520)

        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        intro = QLabel(
            self.tr(
                "Each track is split on this computer into four files: vocals, drums, bass and melody (synths, "
                "keys and the rest). Your tracks are only read."
            )
        )
        intro.setWordWrap(True)
        header.addWidget(intro, 1)
        header.addWidget(help_button(self, *help_texts.STEMS), 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        self.note = QLabel()
        self.note.setWordWrap(True)
        if not installed:
            self.note.setText(
                self.tr(
                    "Splitting needs the stems engine (Demucs), which this copy of the app doesn't have yet."
                )
            )
        elif not ready:
            self.note.setText(
                self.tr("The first split downloads the separation model once (about {size} MB).").format(
                    size=stems.MODEL_SIZE_MB
                )
            )
        self.note.setVisible(bool(self.note.text()))
        layout.addWidget(self.note)

        self.table = QTableWidget(len(self.sources), 2)
        self.table.setHorizontalHeaderLabels([self.tr("Track"), self.tr("Stems")])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        for row, source in enumerate(self.sources):
            self.table.setItem(row, 0, QTableWidgetItem(Path(source).name))
            done = stems.existing(source)
            if done is not None:
                self.results[source] = done
            self.table.setItem(row, 1, QTableWidgetItem(self.tr("Ready") if done else self.tr("To split")))
        self.table.setMinimumHeight(120)  # a few rows stay visible in a small window
        self.table.itemSelectionChanged.connect(self._update_buttons)
        layout.addWidget(self.table, 1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.how_to = QLabel(
            self.tr(
                "On a standalone player: copy the parts to your USB stick, load each part on its own deck, start "
                "them together, and bring a part in or out with its channel fader."
            )
        )
        self.how_to.setWordWrap(True)
        layout.addWidget(self.how_to)

        buttons = FlowLayout()
        self.split_button = QPushButton()
        self.split_button.setDefault(True)
        self.split_button.clicked.connect(self._on_split_clicked)
        self.play_button = QPushButton(self.tr("Play in the Stems player"))
        self.play_button.setToolTip(self.tr("Plays the selected track's parts here, with one mute per part."))
        self.play_button.clicked.connect(self._on_play_clicked)
        self.play_button.setVisible(False)  # shown by offer_player() once a Stems player listens
        self.copy_button = QPushButton(self.tr("Copy to a drive…"))
        self.copy_button.setToolTip(self.tr("Copies the selected track's parts to a USB stick, with a playlist."))
        self.copy_button.clicked.connect(self._on_copy_clicked)
        self.reveal_button = QPushButton(self.tr("Show in Finder"))
        self.reveal_button.setToolTip(self.tr("Opens the folder of the selected track's parts."))
        self.reveal_button.clicked.connect(self._on_reveal_clicked)
        close_button = QPushButton(self.tr("Close"))
        close_button.clicked.connect(self.close)
        for button in (self.split_button, self.play_button, self.copy_button, self.reveal_button, close_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._poll)
        if self.sources:
            self.table.selectRow(0)
        self._update_buttons()
        keep_wrapped_text_visible(self)

    # -- state ---------------------------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._thread is not None

    def to_split(self) -> list[str]:
        return [source for source in self.sources if source not in self.results]

    def selected_set(self) -> stems.StemSet | None:
        rows = {index.row() for index in self.table.selectionModel().selectedRows()}
        for row in sorted(rows):
            found = self.results.get(self.sources[row])
            if found is not None:
                return found
        return None

    def _update_buttons(self) -> None:
        left = len(self.to_split())
        if self.running and self._stop.is_set():
            self.split_button.setText(self.tr("Stopping after this track…"))
        elif self.running:
            self.split_button.setText(self.tr("Stop"))
        elif left:
            self.split_button.setText(self.tr("Split {count} track(s)").format(count=left))
        else:
            self.split_button.setText(self.tr("All split"))
        self.split_button.setEnabled(
            (self.running and not self._stop.is_set()) or (not self.running and self._installed and bool(left))
        )
        chosen = self.selected_set() is not None
        for button in (self.play_button, self.copy_button, self.reveal_button):
            button.setEnabled(chosen)
        self.how_to.setVisible(bool(self.results))

    # -- splitting -----------------------------------------------------------------------------

    def _on_split_clicked(self) -> None:
        if self.running:
            self._stop.set()
            self._update_buttons()
            return
        self.start()

    def start(self) -> None:
        queue_ = self.to_split()
        if not queue_ or self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._work, args=(queue_,), name="stems-split", daemon=True)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self._thread.start()
        self._timer.start()
        self._update_buttons()

    def _work(self, sources: list[str]) -> None:
        for source in sources:
            if self._stop.is_set():
                break
            self._events.put((source, "progress", 0.0))
            try:
                found = self._splitter(source, lambda fraction, s=source: self._events.put((s, "progress", fraction)))
            except Exception as exc:  # noqa: BLE001 - shown on the track's row, the others go on
                self._events.put((source, "failed", str(exc) or type(exc).__name__))
            else:
                self._events.put((source, "done", found))
        self._events.put(("", "finished", None))

    def _row_of(self, source: str) -> int:
        return self.sources.index(source)

    def _poll(self) -> None:
        while True:
            try:
                source, kind, value = self._events.get_nowait()
            except queue.Empty:
                return
            if kind == "finished":
                self._finish()
                return
            row = self._row_of(source)
            if kind == "progress":
                percent = round(float(value) * 100)  # type: ignore[arg-type]
                self.table.item(row, 1).setText(self.tr("Splitting… {percent}%").format(percent=percent))
                done = len(self.sources) - len(self.to_split())
                total = max(1, len(self.sources))
                self.progress.setValue(round(1000 * (done + float(value)) / total))  # type: ignore[arg-type]
            elif kind == "done":
                self.results[source] = value  # type: ignore[assignment]
                self.table.item(row, 1).setText(self.tr("Ready"))
                if self.selected_set() is None:
                    self.table.selectRow(row)
                self._update_buttons()
            elif kind == "failed":
                self.table.item(row, 1).setText(self.tr("Failed: {reason}").format(reason=value))

    def _finish(self) -> None:
        self._timer.stop()
        if self._thread is not None:
            self._thread.join(timeout=1)
        self._thread = None
        self.progress.setVisible(False)
        self._update_buttons()

    def wait(self, timeout: float = 10.0) -> None:
        """Tests: let the worker finish and take its results."""
        if self._thread is not None:
            self._thread.join(timeout)
        self._poll()

    def closeEvent(self, event) -> None:
        self._stop.set()
        super().closeEvent(event)

    # -- actions -------------------------------------------------------------------------------

    def offer_player(self) -> None:
        self.play_button.setVisible(True)

    def _on_play_clicked(self) -> None:
        found = self.selected_set()
        if found is not None:
            self.play_requested.emit(found.source)

    def _on_copy_clicked(self) -> None:
        found = self.selected_set()
        if found is not None:
            name = self.tr("Stems - {track}").format(track=Path(found.source).stem)
            self.copy_requested.emit(name, found.paths)

    def _on_reveal_clicked(self) -> None:
        found = self.selected_set()
        if found is not None:
            reveal_in_file_manager(str(found.paths[0]))
