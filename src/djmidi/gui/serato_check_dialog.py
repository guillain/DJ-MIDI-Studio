"""Tests → Check a Serato Export…: Export for Serato tried in Serato, one function at a time
(Qt-free checks in ``serato_check.py``).

1. **Put the test preset in Serato** writes ``djmidi-check.xml`` into Serato's MIDI folder (only
   that file, and only on this click); the DJ loads it in Serato's Setup → MIDI.
2. For each check: what to prepare, **Start** (a countdown to look at Serato), the message leaves
   on the virtual bus, then **It worked** / **It didn't** — saved as the DJ answers in the Logs folder.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from djmidi import midi_io, serato_check, user_paths
from djmidi.atelier import surface as model
from djmidi.gui.help_button import help_button
from djmidi.gui.help_texts import SERATO_CHECK
from djmidi.gui.translation import translator
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.serato_learn import default_port

Sender = Callable[..., None]  # midi_io.send_midi_message's keyword arguments
_LOGGER = logging.getLogger(__name__)
_translate = translator("SeratoCheck")


class SeratoCheckDialog(QDialog):
    def __init__(
        self,
        outputs: list[str],
        parent=None,
        send: Sender | None = None,
        serato_folder: Path | None = None,
        results_folder: Callable[[], Path] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Check a Serato Export"))
        self._send = send or midi_io.send_midi_message
        self.serato_folder = serato_folder if serato_folder is not None else serato_check.serato_midi_folder()
        self._results_folder = results_folder or (lambda: user_paths.subfolder(user_paths.LOGS))
        self.started = datetime.now().astimezone()
        self.results_path: Path | None = None
        self.answers: dict[str, str] = {}
        self.index = 0
        self.remaining = 0
        self._sweep: list[int] = []

        intro = QLabel(
            self.tr(
                "Tries what Export for Serato writes in Serato itself, one function at a time. "
                "Save your own MIDI preset in Serato first: loading the test preset replaces Serato's MIDI "
                "settings until you load yours again."
            )
        )
        intro.setWordWrap(True)
        self.install_button = QPushButton(self.tr("Put the test preset in Serato"))
        self.install_button.setToolTip(
            self.tr("Writes {file} into Serato's MIDI folder; nothing else there is touched").format(
                file=serato_check.PRESET_NAME
            )
        )
        self.install_button.clicked.connect(self.install)
        self.install_status = QLabel(
            self.tr("Then in Serato: Setup → MIDI, enable the bus below and load the preset {name}.").format(
                name=serato_check.PRESET_LABEL
            )
        )
        self.install_status.setWordWrap(True)
        self.install_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.port_combo = QComboBox()
        self.port_combo.addItems(outputs)
        if port := default_port(outputs):
            self.port_combo.setCurrentText(port)
        port_row = QHBoxLayout()
        port_row.addWidget(self.install_button)
        port_row.addWidget(QLabel(self.tr("Bus:")))
        port_row.addWidget(self.port_combo, 1)

        self.check_list = QListWidget()
        usable_minimum(self.check_list, 200, 180)
        self.check_list.currentRowChanged.connect(self._on_row_changed)
        self.title = QLabel("")
        font = self.title.font()
        font.setPointSize(font.pointSize() + 3)
        font.setBold(True)
        self.title.setFont(font)
        self.title.setWordWrap(True)
        self.prepare = QLabel("")
        self.prepare.setWordWrap(True)
        self.expect = QLabel("")
        self.expect.setWordWrap(True)
        self.status = QLabel("")
        self.status.setWordWrap(True)

        self.start_button = QPushButton(self.tr("Start"))
        self.start_button.setDefault(True)
        self.start_button.setToolTip(self.tr("Starts the countdown, then sends this check to Serato on the bus"))
        self.start_button.clicked.connect(self.start_countdown)
        self.yes_button = QPushButton(self.tr("It worked"))
        self.yes_button.clicked.connect(lambda: self.answer(serato_check.YES))
        self.no_button = QPushButton(self.tr("It didn't"))
        self.no_button.clicked.connect(lambda: self.answer(serato_check.NO))
        for button in (self.yes_button, self.no_button):
            button.setAutoDefault(False)
        buttons = QHBoxLayout()
        buttons.addWidget(self.start_button)
        buttons.addWidget(self.yes_button)
        buttons.addWidget(self.no_button)
        buttons.addStretch(1)

        detail = QVBoxLayout()
        detail.addWidget(self.title)
        detail.addWidget(self.prepare)
        detail.addWidget(self.expect)
        detail.addLayout(buttons)
        detail.addWidget(self.status)
        detail.addStretch(1)
        body = QHBoxLayout()
        body.addWidget(self.check_list)
        body.addLayout(detail, 1)

        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        close_button = QPushButton(self.tr("Close"))
        close_button.setAutoDefault(False)
        close_button.clicked.connect(self.reject)
        bottom = QHBoxLayout()
        bottom.addWidget(help_button(self, *SERATO_CHECK))
        bottom.addWidget(self.summary, 1)
        bottom.addWidget(close_button)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(port_row)
        layout.addWidget(self.install_status)
        layout.addLayout(body, 1)
        layout.addLayout(bottom)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._sweep_timer = QTimer(self)
        self._sweep_timer.setInterval(serato_check.SWEEP_STEP_MS)
        self._sweep_timer.timeout.connect(self._sweep_step)

        self._refresh_marks()
        self.select(0)
        fit_to_screen(self, 780, 540)
        keep_wrapped_text_visible(self)

    # --- the preset ---------------------------------------------------------------

    def install(self) -> Path | None:
        try:
            path = serato_check.install_preset(self.serato_folder)
        except OSError as error:
            self.install_status.setText(
                self.tr("Could not write into {folder}: {error}. Is Serato DJ Pro installed?").format(
                    folder=self.serato_folder, error=error
                )
            )
            return None
        self.install_status.setText(
            self.tr("✓ {file} is in Serato's MIDI folder. In Serato: Setup → MIDI, enable the bus {port} and "
                    "load the preset {name}, then start the first check.").format(
                file=path.name, port=self.port_combo.currentText() or "IAC", name=serato_check.PRESET_LABEL
            )
        )
        return path

    # --- checks -------------------------------------------------------------------

    @property
    def check(self) -> serato_check.Check:
        return serato_check.CHECKS[self.index]

    def select(self, index: int) -> None:
        index = max(0, min(index, len(serato_check.CHECKS) - 1))
        if self.check_list.currentRow() != index:
            self.check_list.setCurrentRow(index)  # → _on_row_changed
        else:
            self._on_row_changed(index)

    def _on_row_changed(self, row: int) -> None:
        if row < 0:
            return
        self._cancel()
        self.index = row
        check = self.check
        self.title.setText(self.tr("Check {number} of {count}: {name}").format(
            number=row + 1, count=len(serato_check.CHECKS), name=_translate(check.name)))
        self.prepare.setText(self.tr("Prepare in Serato: {text}").format(text=_translate(check.prepare)))
        self.expect.setText(self.tr("Expected: {text}").format(text=_translate(check.expect)))
        has_port = bool(self.port_combo.currentText())
        self.start_button.setEnabled(has_port)
        self.yes_button.setEnabled(False)
        self.no_button.setEnabled(False)
        self.status.setText(
            "" if has_port else self.tr("No MIDI output: turn the IAC bus on in Audio MIDI Setup, then reopen.")
        )

    def _refresh_marks(self) -> None:
        marks = {serato_check.YES: "✓ ", serato_check.NO: "✗ "}
        if self.check_list.count() == 0:
            for check in serato_check.CHECKS:
                self.check_list.addItem(_translate(check.name))
        for row, check in enumerate(serato_check.CHECKS):
            self.check_list.item(row).setText(marks.get(self.answers.get(check.key), "") + _translate(check.name))
        works = sum(1 for answer in self.answers.values() if answer == serato_check.YES)
        self.summary.setText(
            self.tr("{works} of {count} checks work in Serato").format(works=works, count=len(serato_check.CHECKS))
            if self.answers
            else ""
        )

    def start_countdown(self) -> None:
        if not self.port_combo.currentText():
            return
        self.remaining = serato_check.COUNTDOWN_S
        self.start_button.setEnabled(False)
        self._show_countdown()
        self._timer.start()

    def _show_countdown(self) -> None:
        self.status.setText(self.tr("Look at Serato: sent in {seconds} s").format(seconds=self.remaining))

    def _tick(self) -> None:
        self.remaining -= 1
        if self.remaining > 0:
            self._show_countdown()
            return
        self._timer.stop()
        self.send_now()

    def _out(self, **message) -> bool:
        port = self.port_combo.currentText()
        try:
            self._send(output_port_name=port, channel_1_based=serato_check.CHANNEL, **message)
        except Exception as error:  # noqa: BLE001 -- shown, nothing else to do
            self._cancel()
            self.status.setText(self.tr("Could not send to {port}: {error}").format(port=port, error=error))
            self.start_button.setEnabled(True)
            return False
        return True

    def send_now(self) -> bool:
        """Sends this check: a press, or a knob turned up and down. Then asks."""
        check = self.check
        if check.kind == model.CC:
            self._sweep = serato_check.sweep_values()
            self.status.setText(self.tr("Turning the knob…"))
            self._sweep_timer.start()
            return True
        if not self._out(event_type="Note On", data1=check.number, data2=127):
            return False
        QTimer.singleShot(serato_check.NOTE_LENGTH_MS, lambda n=check.number: self._out(
            event_type="Note Off", data1=n, data2=0))
        self._ask()
        return True

    def _sweep_step(self) -> None:
        if not self._sweep:
            self._sweep_timer.stop()
            self._ask()
            return
        if not self._out(event_type="Control Change", data1=self.check.number, data2=self._sweep.pop(0)):
            self._sweep_timer.stop()

    def _ask(self) -> None:
        self.status.setText(self.tr("Sent. Did Serato do it? {text}").format(text=_translate(self.check.expect)))
        self.yes_button.setEnabled(True)
        self.no_button.setEnabled(True)
        self.start_button.setEnabled(True)
        self.start_button.setText(self.tr("Send again"))

    def answer(self, verdict: str) -> None:
        self.answers[self.check.key] = verdict
        try:
            folder = self._results_folder()
            self.results_path = self.results_path or folder / serato_check.results_name(self.started)
            serato_check.save_results(self.results_path, self.answers, self.started)
        except OSError:
            _LOGGER.warning("Serato check: results not saved", exc_info=True)
        self._refresh_marks()
        self.start_button.setText(self.tr("Start"))
        if self.index < len(serato_check.CHECKS) - 1:
            self.select(self.index + 1)
        else:
            self.yes_button.setEnabled(False)
            self.no_button.setEnabled(False)
            self.status.setText(
                self.tr("Last check done. Load your own MIDI preset again in Serato. Results: {file}").format(
                    file=self.results_path.name if self.results_path else "—"
                )
            )

    def _cancel(self) -> None:
        self._timer.stop()
        self._sweep_timer.stop()
        self._sweep = []
        self.start_button.setText(self.tr("Start"))

    def done(self, result: int) -> None:
        self._cancel()
        super().done(result)


__all__ = ["SeratoCheckDialog"]
