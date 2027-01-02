"""Independent Metronome dock: a loop-oriented MIDI session player driven by
the current Controller Setup session (play once or repeat at a Hz frequency).

Previously merged into MIDI Routing's "Controller Setup playback" panel
(commit d1e1f1d); pulled back out into its own View-menu dock so it does not
compete for space with routing/Clock configuration.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from djmidi.catalog._registry import ControlInfo
from djmidi.gui import help_texts, machine
from djmidi.gui.compact import button_flow, compact_box, fit_list_to_rows
from djmidi.gui.help_button import help_button
from djmidi.gui.port_list_utils import refresh_selectable_port_list
from djmidi.gui.window_size import ResponsiveRow
from djmidi.midi_io import list_output_ports
from djmidi.session_player import play_control_info_entries


class MetronomeView(QWidget):
    """Loop-oriented MIDI session player driven by the current Controller Setup session."""

    def __init__(
        self,
        all_rows_provider: Callable[[], list[ControlInfo]] | None = None,
        selected_rows_provider: Callable[[], list[ControlInfo]] | None = None,
        session_name_provider: Callable[[], str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._all_rows_provider = all_rows_provider or list
        self._selected_rows_provider = selected_rows_provider or list
        self._session_name_provider = session_name_provider or (lambda: "")
        self._loop_scope = "selected"

        self._session_summary = QLabel()
        self._session_summary.setWordWrap(True)
        refresh_summary_button = QPushButton(self.tr("Refresh session summary"))
        refresh_summary_button.clicked.connect(self.refresh_session_summary)
        machine.hardware_key(refresh_summary_button)

        source_box = machine.MachineFrame(self.tr("Session source"))
        source_layout = QVBoxLayout(source_box.body)
        compact_box(source_layout)
        source_layout.addWidget(self._session_summary)
        source_layout.addWidget(button_flow([refresh_summary_button]))

        self._output_port_list = QListWidget()
        self._output_port_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        refresh_output_button = QPushButton(self.tr("Refresh output ports"))
        refresh_output_button.clicked.connect(self._refresh_output_ports)
        machine.hardware_key(refresh_output_button)

        output_box = machine.MachineFrame(self.tr("Output"))
        output_layout = QVBoxLayout(output_box.body)
        compact_box(output_layout)
        output_layout.addWidget(self._output_port_list)
        output_layout.addWidget(button_flow([refresh_output_button]))

        self._value_edit = QLineEdit("127")
        self._hz_edit = QLineEdit("2.0")
        self._status = QLabel(self.tr("Ready."))
        self._status.setWordWrap(True)

        play_selected_button = QPushButton(self.tr("Play selected setup row(s) once"))
        play_selected_button.clicked.connect(self._on_play_selected_once_clicked)
        play_all_button = QPushButton(self.tr("Play all setup rows once"))
        play_all_button.clicked.connect(self._on_play_all_once_clicked)
        start_selected_button = QPushButton(self.tr("Start loop (selected setup rows)"))
        start_selected_button.clicked.connect(lambda: self._start_loop("selected"))
        start_all_button = QPushButton(self.tr("Start loop (all setup rows)"))
        start_all_button.clicked.connect(lambda: self._start_loop("all"))
        stop_button = QPushButton(self.tr("Stop loop"))
        stop_button.clicked.connect(self._stop_loop)

        transport_box = machine.MachineFrame(self.tr("Transport"))
        self.transport_machine = transport_box
        transport_layout = QVBoxLayout(transport_box.body)
        compact_box(transport_layout)
        # label and field on one line each, the help button on the first one
        fields = QFormLayout()
        fields.setContentsMargins(0, 0, 0, 0)
        value_row = QHBoxLayout()
        value_row.addWidget(self._value_edit, 1)
        value_row.addWidget(help_button(self, *help_texts.METRONOME))
        fields.addRow(self.tr("Value / velocity (0-127)"), value_row)
        fields.addRow(self.tr("Loop frequency (Hz)"), self._hz_edit)
        transport_layout.addLayout(fields)
        # the transport's screen: its rate in big digits, a light on each tick, what it just did
        self.screen = machine.LcdScreen(bare=True)
        self.screen_rate = machine.machine_only(QLabel())
        self.screen.adopt(self.screen_rate, 20)
        self.tick_led = machine.Led("#35e07a")
        self.screen.add_widget(machine.machine_only(self.tick_led))
        self.screen.adopt(self._status, 10)
        transport_layout.addWidget(self.screen)
        for button in (play_selected_button, play_all_button, start_selected_button, start_all_button, stop_button):
            machine.hardware_key(button)
        transport_layout.addWidget(button_flow([play_selected_button, play_all_button]))
        transport_layout.addWidget(button_flow([start_selected_button, start_all_button, stop_button]))
        transport_layout.addStretch(1)

        # Side by side when they fit, one under the other in a narrow dock.
        top_row = ResponsiveRow([(source_box, 1), (output_box, 1), (transport_box, 1)])

        # This dock's three side-by-side columns had no scroll protection at
        # all -- found while widening the issue #19 clipping audit: at a
        # narrow enough docked width, this dock's real minimum width (~3
        # columns' worth of buttons/labels) plus the central widget's own
        # minimum exceeds the window, and QMainWindow lets this dock's
        # geometry extend past the window's right edge rather than shrink
        # either below its floor -- silently clipping this dock's own title
        # bar (Undock/Close) along with it. Same fix as Dashboard
        # (IntroductionView) and MidiRoutingView: wrap the content in a
        # QScrollArea, whose small minimumSizeHint (regardless of the real
        # content's size) is what lets the dock actually shrink to fit.
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(top_row)
        # The boxes keep their own height; the room left goes under them (a stretch has no minimum
        # height, so it never inflates the scrolled height).
        content_layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        # the whole metronome on a faceplate while the DJ shows it as hardware
        self.metronome_machine = machine.MachineFrame(self.tr("Metronome"), classic="plain", component=machine.METRONOME)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.metronome_machine)
        layout = QVBoxLayout(self.metronome_machine.body)
        layout.setContentsMargins(0, 0, 0, 0)
        # Golden rule: say what this window does before its controls.
        self.purpose_label = QLabel(
            self.tr(
                "Plays the rows of your Controller Setup session to an output, once or in a loop: "
                "a quick way to test LEDs or a mapping without touching the controller."
            )
        )
        self.purpose_label.setWordWrap(True)
        layout.addWidget(self.purpose_label)
        layout.addWidget(scroll)

        self._loop_timer = QTimer(self)
        self._loop_timer.timeout.connect(self._on_loop_tick)

        self._refresh_output_ports()
        self.refresh_session_summary()
        self._show_screen()

    def _show_screen(self) -> None:
        """The transport's screen and power light: looping or not, at what rate."""
        running = self._loop_timer.isActive()
        self.transport_machine.set_power(running)
        rate = self._hz_edit.text().strip() or "—"
        self.screen_rate.setText(self.tr("LOOP {hz} HZ").format(hz=rate) if running else self.tr("STOPPED · {hz} HZ").format(hz=rate))
        if not running:
            self.tick_led.set_on(False)

    def refresh_session_summary(self) -> None:
        session_name = self._session_name_provider().strip() or self.tr("(unnamed setup session)")
        all_rows = len(self._all_rows_provider())
        selected_rows = len(self._selected_rows_provider())
        self._session_summary.setText(
            self.tr(
                "Current setup session: {name}\nAll rows: {all}\nSelected rows in Controller Setup: {selected}"
            ).format(name=session_name, all=all_rows, selected=selected_rows)
        )

    def _refresh_output_ports(self) -> None:
        refresh_selectable_port_list(self._output_port_list, list_output_ports)
        fit_list_to_rows(self._output_port_list)

    def _selected_output_port(self) -> str:
        item = self._output_port_list.currentItem()
        if item is None:
            raise ValueError(self.tr("No output port selected"))
        return item.text()

    def _entries_for_scope(self, scope: str) -> list[ControlInfo]:
        if scope == "selected":
            return self._selected_rows_provider()
        return self._all_rows_provider()

    def _play_scope_once(self, scope: str) -> tuple[int, int]:
        entries = self._entries_for_scope(scope)
        if not entries:
            return 0, 0
        value = self._value()
        stats = play_control_info_entries(self._selected_output_port(), entries, value)
        return stats.sent_messages, stats.skipped_entries

    def _value(self) -> int:
        """The Value / velocity field, or a translated ValueError."""
        try:
            value = int(self._value_edit.text().strip())
        except ValueError:
            value = -1
        if not 0 <= value <= 127:
            raise ValueError(self.tr("Value / velocity must be a whole number from 0 to 127."))
        return value

    def _on_play_selected_once_clicked(self) -> None:
        try:
            sent, skipped = self._play_scope_once("selected")
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            QMessageBox.critical(self, self.tr("Failed to play rows"), str(exc))
            return
        self._status.setText(
            self.tr("Played selected rows once: {sent} MIDI message(s), {skipped} skipped.").format(
                sent=sent, skipped=skipped
            )
        )
        self.refresh_session_summary()

    def _on_play_all_once_clicked(self) -> None:
        try:
            sent, skipped = self._play_scope_once("all")
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            QMessageBox.critical(self, self.tr("Failed to play rows"), str(exc))
            return
        self._status.setText(
            self.tr("Played all rows once: {sent} MIDI message(s), {skipped} skipped.").format(sent=sent, skipped=skipped)
        )
        self.refresh_session_summary()

    def _start_loop(self, scope: str) -> None:
        entries = self._entries_for_scope(scope)
        if not entries:
            QMessageBox.warning(self, self.tr("No rows to loop"), self.tr("The current Controller Setup session has no rows for that scope."))
            return
        try:
            hz = float(self._hz_edit.text().strip())
        except ValueError:
            QMessageBox.critical(self, self.tr("Invalid frequency"), self.tr("Loop frequency must be a number."))
            return
        if hz <= 0:
            QMessageBox.critical(self, self.tr("Invalid frequency"), self.tr("Loop frequency must be greater than 0."))
            return
        self._loop_scope = scope
        self._loop_timer.setInterval(max(1, int(1000.0 / hz)))
        self._loop_timer.start()
        started = (
            self.tr("Loop started for selected rows at {hz} Hz.")
            if scope == "selected"
            else self.tr("Loop started for all rows at {hz} Hz.")
        )
        self._status.setText(started.format(hz=f"{hz:.2f}"))
        self.refresh_session_summary()
        self._show_screen()

    def _stop_loop(self) -> None:
        self._loop_timer.stop()
        self._status.setText(self.tr("Loop stopped."))
        self._show_screen()

    def _on_loop_tick(self) -> None:
        try:
            sent, skipped = self._play_scope_once(self._loop_scope)
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            self._loop_timer.stop()
            self._show_screen()
            QMessageBox.critical(self, self.tr("Loop stopped"), str(exc))
            return
        self.tick_led.set_on(not self.tick_led.is_on())  # blinks with the ticks
        tick = (
            self.tr("Loop tick (selected): {sent} MIDI message(s), {skipped} skipped.")
            if self._loop_scope == "selected"
            else self.tr("Loop tick (all): {sent} MIDI message(s), {skipped} skipped.")
        )
        self._status.setText(tick.format(sent=sent, skipped=skipped))

    def shutdown(self) -> None:
        if self._loop_timer.isActive():
            self._loop_timer.stop()

    def save_state(self, settings: QSettings) -> None:
        """Persist the output port and transport fields; nothing here was
        previously saved, so every restart reset them to their defaults."""
        settings.beginGroup("metronome")
        try:
            item = self._output_port_list.currentItem()
            settings.setValue("outputPort", item.text() if item is not None else "")
            settings.setValue("value", self._value_edit.text())
            settings.setValue("hz", self._hz_edit.text())
        finally:
            settings.endGroup()

    def restore_state(self, settings: QSettings) -> None:
        """Reload the output port and transport fields saved by `save_state`.

        Called after `_refresh_output_ports()` has already populated the
        port list so a saved selection can actually be found.
        """
        settings.beginGroup("metronome")
        try:
            output_port = settings.value("outputPort", "")
            if output_port:
                matches = self._output_port_list.findItems(output_port, Qt.MatchFlag.MatchExactly)
                if matches:
                    self._output_port_list.setCurrentItem(matches[0])
            value = settings.value("value", "")
            if value:
                self._value_edit.setText(value)
            hz = settings.value("hz", "")
            if hz:
                self._hz_edit.setText(hz)
        finally:
            settings.endGroup()


__all__ = ["MetronomeView"]
