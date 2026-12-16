"""Tests → Machines Power-On: the DJ turns the machines on one after the
other, the window says when each has finished starting and keeps what it
sent in the live set recording (`power_on.PowerOnSession`)."""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi.gui import help_texts
from djmidi.gui.help_button import help_button
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.power_on import MachineInit, PowerOnSession

Note = Callable[..., None]  # LiveMonitorView.note_event(kind, **data)


class PowerOnDialog(QDialog):
    finishedPowerOn = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        note: Note | None = None,
        clock: Callable[[], float] = time.monotonic,
        analyse: Callable[[], object] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("powerOn")
        self.setWindowTitle(self.tr("Machines Power-On"))
        self.session = PowerOnSession()
        self._note = note or (lambda *_a, **_k: None)
        self._clock = clock
        self._rows: dict[str, int] = {}

        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        intro = QLabel(
            self.tr(
                "Turn your machines on one at a time. Each one is listened to while it starts; "
                "when it shows ✓, turn on the next one. Everything is kept in the live set recording, "
                "then you mix as usual."
            )
        )
        intro.setWordWrap(True)
        header.addWidget(intro, 1)
        header.addWidget(help_button(self, *help_texts.POWER_ON))
        layout.addLayout(header)

        self.next_step = QLabel()
        self.next_step.setObjectName("powerOnNextStep")
        self.next_step.setWordWrap(True)
        font = self.next_step.font()
        font.setPointSize(font.pointSize() + 4)
        font.setBold(True)
        self.next_step.setFont(font)
        layout.addWidget(self.next_step)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([self.tr("Machine"), self.tr("Status"), self.tr("Messages"), self.tr("SysEx")])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        usable_minimum(self.table, 360, 120)
        layout.addWidget(self.table, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.analyse_button = None
        if analyse is not None:
            self.analyse_button = QPushButton(self.tr("Analyse the recording"))
            self.analyse_button.setToolTip(
                self.tr("What the recording holds so far: each machine's start, the clocks and their tempo. "
                        "Save it as a dataset from there.")
            )
            self.analyse_button.clicked.connect(lambda: analyse())
            buttons.addWidget(self.analyse_button)
        self.mix_button = QPushButton(self.tr("Start the mix"))
        self.mix_button.setToolTip(self.tr("Close this window; the live set recording goes on."))
        self.mix_button.setDefault(True)
        self.mix_button.clicked.connect(self.close)
        buttons.addWidget(self.mix_button)
        layout.addLayout(buttons)

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self._note("power_on_start")
        self.refresh()
        fit_to_screen(self, 640, 460)
        keep_wrapped_text_visible(self)

    def refresh(self) -> None:
        now = self._clock()
        for machine in self.session.newly_settled(now):
            self._note("machine_ready", **machine.summary())
        for machine in self.session.machines.values():
            self._show(machine, machine.settled(now))
        listening = self.session.listening(now)
        if listening:
            text = self.tr("Listening to {machine}… wait for ✓.").format(machine=listening[0].machine)
        elif self.session.machines:
            last = list(self.session.machines.values())[-1]
            text = self.tr("✓ {machine} has started. Turn on the next machine, or start the DJ software.").format(
                machine=last.machine
            )
        else:
            text = self.tr("Turn on your first machine.")
        self.next_step.setText(text)

    def _show(self, machine: MachineInit, settled: bool) -> None:
        row = self._rows.get(machine.machine)
        if row is None:
            row = self._rows[machine.machine] = self.table.rowCount()
            self.table.insertRow(row)
        status = self.tr("✓ started") if settled else self.tr("● listening…")
        sysex = ", ".join(f"{header} ×{count}" for header, count in machine.sysex_headers.items())
        for column, text in enumerate((machine.machine, status, str(machine.messages), sysex)):
            item = self.table.item(row, column)
            if item is None:
                self.table.setItem(row, column, QTableWidgetItem(text))
            elif item.text() != text:
                item.setText(text)

    def closeEvent(self, event) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.refresh()
            self._note("power_on_end", machines=[m.summary() for m in self.session.machines.values()])
            self.finishedPowerOn.emit()
        super().closeEvent(event)


__all__ = ["PowerOnDialog"]
