"""The analysis of a recorded live set (`set_analysis`), in tabs: the tracks played (when known),
buttons, continuous controls, sequences and activity. Read-only."""

from __future__ import annotations

import html
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from djmidi import set_analysis
from djmidi.gui import help_texts
from djmidi.gui.help_button import help_button
from djmidi.gui.translation import translator
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_tab_titles_whole,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.live_dataset import (
    CLOCK_HEADERS,
    DECKS_HEADERS,
    MACHINE_HEADERS,
    USB_HEADERS,
    LiveDataset,
    clock_row,
    clocks_line,
    decks_row,
    decks_total_line,
    machine_row,
    parts_line,
    usb_row,
    warning_lines,
)
from djmidi.set_analysis import (
    ACTIVITY_SLICE_S,
    TRACKS_FROM_HISTORY,
    SetAnalysis,
    SetEvent,
)
from djmidi.set_audio import DROP_DB, SLICE_S, AudioCrossing

_BAR_WIDTH = 40


def _table(headers: list[str], rows: list[list[object]]) -> QTableWidget:
    table = QTableWidget(len(rows), len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.verticalHeader().setVisible(False)
    for row, values in enumerate(rows):
        for column, value in enumerate(values):
            item = QTableWidgetItem()
            if isinstance(value, int):
                item.setData(Qt.ItemDataRole.DisplayRole, value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            else:
                item.setText(str(value))
            table.setItem(row, column, item)
    header = table.horizontalHeader()
    for column in range(len(headers)):
        header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
    header.setStretchLastSection(True)
    usable_minimum(table, 360, 160)
    return table


class SetAnalysisDialog(QDialog):
    def __init__(
        self,
        analysis: SetAnalysis,
        path: Path | None = None,
        parent: QWidget | None = None,
        dataset: LiveDataset | None = None,
        save_dataset: Callable[[], Path] | None = None,
        audio: AudioCrossing | None = None,
        events: list[SetEvent] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Set analysis"))
        fit_to_screen(self, 900, 600)
        self.analysis = analysis
        self._events = events or []
        self._path = path
        self.replay_dialog = None
        box = QVBoxLayout(self)

        header = QHBoxLayout()
        minutes = analysis.duration_s / 60
        summary = self.tr(
            "{minutes} min · {events} MIDI event(s) · {presses} button press(es), {unnamed} of them on no known control"
        ).format(minutes=f"{minutes:.0f}", events=analysis.events, presses=analysis.presses, unnamed=analysis.unnamed_presses)
        if analysis.tracks:
            summary += " · " + (
                self.tr("{count} track(s), from the DJ software's history")
                if analysis.tracks_source == TRACKS_FROM_HISTORY
                else self.tr("{count} track(s)")
            ).format(count=len(analysis.tracks))
        if analysis.tracks_tried:
            summary += " " + self.tr("(+{count} loaded and replaced within 30 s, left out)").format(
                count=analysis.tracks_tried
            )
        if analysis.parts:
            summary += "<br>" + html.escape(parts_line(analysis.parts, translator("LiveDataset")))
        if analysis.clocks:
            summary += "<br>" + html.escape(clocks_line(analysis.clocks, translator("LiveDataset")))
        if analysis.instruments:
            summary += "<br>" + self.tr("Notes played by instruments, not counted as presses: {inputs}").format(
                inputs=", ".join(f"{port} ({count})" for port, count in analysis.instruments.most_common())
            )
        self.audio = audio
        if audio is not None:
            summary += "<br>" + html.escape(self._audio_line(audio))
        ports = ", ".join(f"{port} ({count})" for port, count in analysis.ports.most_common())
        self.summary_label = QLabel(
            (f"<b>{path.name}</b><br>" if path is not None else "")
            + summary
            + ("<br>" + self.tr("Ports: {ports}").format(ports=ports) if ports else "")
        )
        self.summary_label.setWordWrap(True)
        self.summary_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        header.addWidget(self.summary_label, 1)
        header.addWidget(help_button(self, *help_texts.SET_ANALYSIS), 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(header)
        self.dataset = dataset
        texts = translator("LiveDataset")
        warnings = warning_lines(dataset, texts) if dataset is not None else []
        self.tempo_warning = QLabel("<br>".join(html.escape(line) for line in warnings))
        self.tempo_warning.setObjectName("setTempoWarning")
        self.tempo_warning.setWordWrap(True)
        self.tempo_warning.setVisible(bool(warnings))
        box.addWidget(self.tempo_warning)

        self.tabs = QTabWidget()
        keep_tab_titles_whole(self.tabs, scroll=False)
        self.tracks_table = None
        self.audio_table = None
        if analysis.tracks:
            self.tracks_table = _table(
                [self.tr("At (min)"), self.tr("Deck"), self.tr("Track"), self.tr("Presses")],
                [
                    [
                        f"{(play.t - analysis.start_t) / 60:.1f}",
                        "" if play.deck is None else str(play.deck),
                        f"{play.title} — {play.artist}" if play.artist else play.title,
                        presses,
                    ]
                    for play, presses in analysis.tracks
                ],
            )
            self.tracks_table.setToolTip(self.tr("Presses: buttons pressed from this track to the next one."))
            self.tabs.addTab(self.tracks_table, self.tr("Tracks"))
        self.machines_table = self.clocks_table = self.usb_table = None
        if dataset is not None and dataset.machines:
            self.machines_table = _table(
                [texts(text) for text in MACHINE_HEADERS], [machine_row(machine) for machine in dataset.machines]
            )
            self.machines_table.setToolTip(
                self.tr("Every MIDI input, in the order it appeared: when it was plugged in, when it had started "
                        "(Machines Power-On), its first message, what it sent. Times from the start of the recording.")
            )
            self.tabs.addTab(self.machines_table, self.tr("Machines"))
        if dataset is not None and dataset.usb:
            self.usb_table = _table(
                [texts(text) for text in USB_HEADERS], [usb_row(at, event, texts) for at, event in dataset.usb]
            )
            self.usb_table.setToolTip(
                self.tr("What macOS logged while recording: each USB device arriving (with its speed) or "
                        "leaving (with the reason). A machine reaches the Mac here before its MIDI port opens.")
            )
            self.tabs.addTab(self.usb_table, self.tr("USB"))
        if dataset is not None and dataset.clocks:
            self.clocks_table = _table([texts(text) for text in CLOCK_HEADERS], [clock_row(run) for run in dataset.clocks])
            self.clocks_table.setToolTip(
                self.tr("Each MIDI Clock heard, from when to when, and its tempo counted over the whole run.")
            )
            self.tabs.addTab(self.clocks_table, self.tr("Clocks"))
        if audio is not None and audio.slices:
            drops = set(audio.drops())
            self.audio_table = _table(
                [self.tr("At (min)"), self.tr("Level (dB)"), self.tr("Peak (dB)"), self.tr("Track"), ""],
                [
                    [
                        f"{part.start / 60:.1f}",
                        f"{part.rms_db:.1f}",
                        f"{part.peak_db:.1f}",
                        self._track_at(part.start),
                        ("▼ " + self.tr("drop") if part in drops else "")
                        + (" " + self.tr("clipped") if part.clipped else ""),
                    ]
                    for part in audio.slices
                ],
            )
            self.audio_table.setToolTip(
                self.tr("The DJ software's recording, every {seconds} s: its level, its loudest sample, the last "
                        "track loaded (in a transition, the other deck may be the one heard). A drop is {db} dB below "
                        "the set's usual level: a gap in a transition, or a wanted cut.")
                .format(seconds=f"{SLICE_S:.0f}", db=f"{DROP_DB:.0f}")
            )
            self.tabs.addTab(self.audio_table, self.tr("Audio"))
        self.decks_table = None
        if dataset is not None and dataset.decks_apart:
            self.decks_table = _table(
                [texts(text) for text in DECKS_HEADERS],
                [decks_row(apart, dataset.end, texts) for apart in dataset.decks_apart],
            )
            self.decks_table.setToolTip(decks_total_line(dataset, texts))
            self.tabs.addTab(self.decks_table, self.tr("Decks"))
        self.buttons_table = _table(
            [self.tr("Control"), self.tr("Port"), self.tr("Presses")],
            [[name, key.port, count] for key, name, count in analysis.buttons],
        )
        self.tabs.addTab(self.buttons_table, self.tr("Buttons"))
        self.continuous_table = _table(
            [self.tr("Control"), self.tr("Port"), self.tr("Messages")],
            [[name, key.port, count] for key, name, count in analysis.continuous],
        )
        self.tabs.addTab(self.continuous_table, self.tr("Jogs, knobs and faders"))
        self.sequences_table = _table(
            [self.tr("First"), self.tr("Then"), self.tr("Times")],
            [[first, then, count] for first, then, count in analysis.sequences],
        )
        self.sequences_table.setToolTip(
            self.tr("Two different buttons pressed within {seconds} s of each other.").format(seconds=set_analysis.SEQUENCE_GAP_S)
        )
        self.tabs.addTab(self.sequences_table, self.tr("Sequences"))
        busiest = max(analysis.activity, default=0) or 1
        slice_minutes = ACTIVITY_SLICE_S // 60
        self.activity_table = _table(
            [self.tr("From (min)"), self.tr("Presses"), ""],
            [
                [index * slice_minutes, count, "█" * round(_BAR_WIDTH * count / busiest)]
                for index, count in enumerate(analysis.activity)
            ],
        )
        self.tabs.addTab(self.activity_table, self.tr("Activity"))
        box.addWidget(self.tabs, 1)

        self._save_dataset = save_dataset
        self.dataset_label = QLabel()
        self.dataset_label.setWordWrap(True)
        self.dataset_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.dataset_label.hide()
        box.addWidget(self.dataset_label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        self.replay_button = None
        if self._events:
            self.replay_button = QPushButton(self.tr("Replay on screen"))
            self.replay_button.setToolTip(
                self.tr("Plays the set again on your controllers' pictures: every press, knob and jog at its moment.")
            )
            self.replay_button.clicked.connect(self.open_replay)
            buttons.addButton(self.replay_button, QDialogButtonBox.ButtonRole.ActionRole)
        self.dataset_button = None
        if save_dataset is not None:
            self.dataset_button = QPushButton(self.tr("Save as a dataset"))
            self.dataset_button.setToolTip(
                self.tr("Copies the recording, your sync scenes and this analysis, written out, "
                        "into one folder of Datasets in your workspace.")
            )
            self.dataset_button.clicked.connect(self.save)
            buttons.addButton(self.dataset_button, QDialogButtonBox.ButtonRole.ActionRole)
        box.addWidget(buttons)
        keep_wrapped_text_visible(self)

    def open_replay(self):
        from djmidi.gui.set_replay_dialog import SetReplayDialog

        if self.replay_dialog is None:
            self.replay_dialog = SetReplayDialog(
                self._events,
                tracks=[play for play, _presses in self.analysis.tracks],
                parent=self,
                title=self._path.stem if self._path else "",
            )
        self.replay_dialog.show()
        self.replay_dialog.raise_()
        return self.replay_dialog

    def _track_at(self, at: float) -> str:
        """The newest track loaded at ``at`` seconds from the set's start."""
        current = ""
        for play, _presses in self.analysis.tracks:
            if play.t - self.analysis.start_t > at:
                break
            current = f"{play.artist} – {play.title}" if play.artist else play.title
        return current

    def _audio_line(self, audio: AudioCrossing) -> str:
        line = self.tr("Audio: {file}, from {start} to {end} min · level {level} dB, peaks {peak} dB").format(
            file=audio.path.name,
            start=f"{max(audio.start, 0) / 60:.0f}",
            end=f"{(audio.start + audio.duration_s) / 60:.0f}",
            level=f"{audio.level_db:.0f}",
            peak=f"{audio.peak_db:.0f}",
        )
        line += " · " + (
            self.tr("{count} clipped sample(s)").format(count=audio.clipped) if audio.clipped else self.tr("no clipping")
        )
        drops = audio.drops()
        if drops:
            line += " · " + self.tr("drop(s) at {minutes} min").format(
                minutes=", ".join(f"{part.start / 60:.0f}" for part in drops)
            )
        return line

    def save(self) -> Path | None:
        if self._save_dataset is None:
            return None
        try:
            folder = self._save_dataset()
        except OSError as exc:
            self.dataset_label.setText(self.tr("Couldn't save the dataset: {error}").format(error=exc))
            self.dataset_label.show()
            return None
        self.dataset_label.setText(self.tr("Dataset saved in {folder}").format(folder=str(folder)))
        self.dataset_label.show()
        return folder


__all__ = ["SetAnalysisDialog"]
