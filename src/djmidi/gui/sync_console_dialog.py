"""Tests → Sync Console…: is everything on the same beat?

One line per thing that keeps time: the reference the MIDI Clock routes follow,
each Clock route sent, each MIDI Clock heard on an input, the click, and a
machine's sound heard on an audio input. Each line says its tempo, how far it
is from the reference and a verdict (`sync_check`). Nothing is sent: it reads.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from djmidi import sync_check
from djmidi.gui.translation import translator
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible

_LOGGER = logging.getLogger(__name__)
POLL_MS = 2  # clock ticks are timed when read: the tighter, the truer the jitter
REFRESH_MS = 250
COLOURS = {sync_check.OK: "#16803c", sync_check.CHECK: "#b26a00", sync_check.OFF: "#b00020"}


class SyncConsoleDialog(QDialog):
    def __init__(
        self,
        reference: Callable[[], tuple[str, object] | None],
        *,
        inputs: Callable[[], list[str]] | None = None,
        open_input: Callable[[str], object] | None = None,
        routes: Callable[[], list[object]] = list,
        click: Callable[[], str] = lambda: "",
        audio_backend_factory: Callable[[], object] | None = None,
        now: Callable[[], float] = time.monotonic,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Sync Console"))
        self._reference = reference
        self._routes = routes
        self._click = click
        self._now = now
        self._backend_factory = audio_backend_factory
        self._backend = None
        self._verdict_tr = translator("SyncCheck")
        if inputs is None or open_input is None:
            from djmidi.midi_io import PolledInput, list_input_ports

            inputs, open_input = list_input_ports, PolledInput
        self._ports: dict[str, object] = {}
        for name in inputs():
            try:
                self._ports[name] = open_input(name)
            except Exception:
                _LOGGER.info("Sync console cannot read %s", name, exc_info=True)
        self.meters: dict[str, sync_check.ClockMeter] = {}
        self._listening = None
        self._audio_input = None

        intro = QLabel(
            self.tr(
                "Everything that keeps time, against the beat your MIDI Clock routes follow. "
                "To check a machine that sends nothing back, plug its sound into an audio input and listen to it."
            )
        )
        intro.setWordWrap(True)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([self.tr("What"), self.tr("Tempo"), self.tr("Offset"), self.tr("State")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(120)  # a few lines stay readable in a small window
        self.sound_combo = QComboBox()
        self.sound_combo.setToolTip(self.tr("The audio input a machine's sound is plugged into"))
        self.listen_button = QPushButton(self.tr("Listen to this machine"))
        self.listen_button.setToolTip(self.tr("Hear the machine's beat and say how far it is from the reference"))
        self.listen_button.clicked.connect(lambda: self.toggle_listening())
        row = QHBoxLayout()
        row.addWidget(QLabel(self.tr("Machine's sound")))
        row.addWidget(self.sound_combo, 1)
        row.addWidget(self.listen_button)
        layout = QVBoxLayout(self)
        from djmidi.gui import help_texts
        from djmidi.gui.help_button import help_button

        intro_row = QHBoxLayout()
        intro_row.addWidget(intro, 1)
        intro_row.addWidget(help_button(self, *help_texts.SYNC_CONSOLE), 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(intro_row)
        layout.addWidget(self.table, 1)
        layout.addLayout(row)
        self._poll_timer = QTimer(self, interval=POLL_MS, timeout=self.poll)
        self._refresh_timer = QTimer(self, interval=REFRESH_MS, timeout=self.refresh)
        self._poll_timer.start()
        self._refresh_timer.start()
        self._fill_sound_inputs()
        keep_wrapped_text_visible(self)
        fit_to_screen(self, 760, 460)
        self.refresh()

    # -- reading ---------------------------------------------------------------

    def _reference_state(self, at: float):
        found = self._reference()
        if found is None:
            return None, None
        name, provider = found
        try:
            return name, provider.state_at(at)
        except Exception:  # noqa: BLE001 - a reference gone away
            return name, None

    def poll(self) -> None:
        for name, port in self._ports.items():
            for message in port.iter_pending():
                if message.type != "clock":
                    continue
                at = self._now()
                _ref_name, state = self._reference_state(at)
                meter = self.meters.setdefault(name, sync_check.ClockMeter())
                meter.tick(at, state.beat if state else None, state.tempo if state else None)
        if self._audio_input is not None and self._listening is not None:
            block = self._audio_input.read()
            if len(block):
                self._listening.feed(block)

    # -- the machine's sound -----------------------------------------------------

    def _audio(self):
        if self._backend is None:
            if self._backend_factory is not None:
                self._backend = self._backend_factory()
            else:
                from djmidi.gui.remote_mix_audio import QtAudioBackend

                self._backend = QtAudioBackend()
        return self._backend

    def _fill_sound_inputs(self) -> None:
        try:
            names = self._audio().inputs()
        except Exception:  # noqa: BLE001 - no sound system: the MIDI lines still work
            names = []
        self.sound_combo.clear()
        self.sound_combo.addItems(names)
        self.listen_button.setEnabled(bool(names))

    def toggle_listening(self) -> bool:
        if self._audio_input is not None:
            self._stop_listening()
            return False
        from djmidi.remote_mix import audio
        from djmidi.remote_mix.beat_clock import ListeningClock

        name = self.sound_combo.currentText()
        try:
            self._audio_input = self._audio().open_input(name)
        except Exception as exc:  # noqa: BLE001 - a busy or missing device
            self.listen_button.setText(self.tr("Cannot listen: {error}").format(error=exc))
            return False
        self._listening = ListeningClock(audio.RATE)
        self.listen_button.setText(self.tr("Stop listening"))
        return True

    def _stop_listening(self) -> None:
        if self._audio_input is not None:
            self._audio_input.close()
        self._audio_input, self._listening = None, None
        self.listen_button.setText(self.tr("Listen to this machine"))

    # -- the console -------------------------------------------------------------

    def lines(self) -> list[tuple[str, str, str, str]]:
        """(what, tempo, offset, verdict) per line, as shown."""
        now = self._now()
        ref_name, ref = self._reference_state(now)
        rows: list[tuple[str, str, str, str]] = []
        if ref is None:
            rows.append((self.tr("Reference"), "", "", self.tr("No Clock route: add one in MIDI Clock")))
        else:
            rows.append((self.tr("Reference: {name}").format(name=ref_name), f"{ref.tempo:.2f}", "", sync_check.OK))
        for route in self._routes():
            active = route.clock_active(now) if hasattr(route, "clock_active") else False
            destinations = ", ".join(getattr(route, "destination_port_ids", ()))
            state = sync_check.OK if active else sync_check.NONE
            rows.append((self.tr("Clock sent to {port}").format(port=destinations), "", "", state))
        for name, meter in self.meters.items():
            reading = meter.reading()
            if reading is None:
                continue
            state = sync_check.verdict(
                tempo=reading.tempo,
                reference_tempo=ref.tempo if ref else None,
                offset_ms=reading.grid_ms,
                jitter_ms=reading.jitter_ms,
            )
            offset = "" if math.isnan(reading.grid_ms) else self.tr("{ms:+.1f} ms").format(ms=reading.grid_ms)
            rows.append((self.tr("Clock heard on {port}").format(port=name), f"{reading.tempo:.2f}", offset, state))
        click = self._click()
        if click:
            rows.append((self.tr("Click on {output}").format(output=click), "", "", sync_check.OK))
        if self._listening is not None:
            heard = self._listening.snapshot(now)
            if heard is None:
                rows.append((self.tr("Machine's sound"), "", "", sync_check.NONE))
            else:
                offset_ms = sync_check.beat_offset_ms(heard.beat, ref.beat, ref.tempo) if ref else None
                state = sync_check.verdict(tempo=heard.tempo, reference_tempo=ref.tempo if ref else None, offset_ms=offset_ms)
                offset = self.tr("{ms:+.1f} ms").format(ms=offset_ms) if offset_ms is not None else ""
                rows.append((self.tr("Machine's sound"), f"{heard.tempo:.2f}", offset, state))
        return rows

    def refresh(self) -> None:
        rows = self.lines()
        self.table.setRowCount(len(rows))
        for row, (what, tempo, offset, state) in enumerate(rows):
            text = self._verdict_tr(sync_check.VERDICT_TEXT[state]) if state in sync_check.VERDICT_TEXT else state
            for column, value in enumerate((what, tempo, offset, text)):
                item = QTableWidgetItem(value)
                if column == 3 and state in COLOURS:
                    item.setForeground(_colour(COLOURS[state]))
                self.table.setItem(row, column, item)

    def done(self, result: int) -> None:
        self._poll_timer.stop()
        self._refresh_timer.stop()
        self._stop_listening()
        for port in self._ports.values():
            try:
                port.close()
            except Exception:
                _LOGGER.debug("Closing a sync console port failed", exc_info=True)
        self._ports.clear()
        super().done(result)


def _colour(name: str):
    from PySide6.QtGui import QColor

    return QColor(name)


__all__ = ["SyncConsoleDialog"]
