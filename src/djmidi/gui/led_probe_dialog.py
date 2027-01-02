"""Check one control's LED on the hardware and record what it does (Atelier,
issue #413, step 5).

The feature model only *assumes* where an LED answers (same channel and
note as the button). With the controller plugged in, this dialog sends LED
messages to it -- a value on the address being checked -- and lets you
record what you saw: the address that lights, the values for on and off,
and a name for each value that gives a colour. Saving writes a verified
`atelier.led_data.LedRecord`; the Atelier, the feature card and macros then
use it. Nothing is sent until you click a send button.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from djmidi.atelier.features import Feature
from djmidi.atelier.led_data import LedRecord, probe_source
from djmidi.controller_sync import ControllerSyncSet, resolve_output_port
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.midi_io import send_midi_message

Sender = Callable[..., None]  # send_midi_message's keyword arguments
SWEEP_MS = 400  # one value or one channel shown that long while trying them all
_VALUE_ROLE = Qt.ItemDataRole.UserRole + 1


def _spin(low: int, high: int, value: int) -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(low, high)
    spin.setValue(value)
    return spin


class LedProbeDialog(QDialog):
    def __init__(
        self,
        feature: Feature,
        ports: Sequence[str],
        sender: Sender | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Probe the LED of {control}").format(control=feature.name))
        self.feature = feature
        self._sender = sender or send_midi_message
        led = feature.led

        intro = QLabel(
            self.tr(
                "With the controller plugged in, send a value and look at the control. Record what lights: "
                "the note that answers, the values for on and off, and a name for each value that gives a "
                "colour. Saving marks this LED as verified."
            )
        )
        intro.setWordWrap(True)

        self.port_combo = QComboBox()
        self.port_combo.addItems(list(ports))
        guess = resolve_output_port(ControllerSyncSet(feature.controller), list(ports))
        if guess:
            self.port_combo.setCurrentText(guess)

        self.channel_spin = _spin(1, 16, led.channel if led else feature.input.channel)
        self.note_spin = _spin(0, 127, led.note if led else feature.input.number)
        self.value_spin = _spin(0, 127, led.on_value if led else 127)
        self.on_spin = _spin(0, 127, led.on_value if led else 127)
        self.off_spin = _spin(0, 127, led.off_value if led else 0)
        self.send_button = QPushButton(self.tr("Send this value"))
        self.send_button.clicked.connect(lambda: self.send(self.value_spin.value()))
        self.off_button = QPushButton(self.tr("Send off"))
        self.off_button.clicked.connect(lambda: self.send(self.off_spin.value()))
        send_row = QHBoxLayout()
        send_row.addWidget(self.value_spin)
        send_row.addWidget(self.send_button)
        send_row.addWidget(self.off_button)
        # Trying them all: the DJ stops when the light shows (a colour, or the channel that answers).
        self.sweep_values_button = QPushButton(self.tr("Try every value"))
        self.sweep_values_button.setToolTip(
            self.tr("Sends 1, 2, 3… up to 127, one at a time: stop when you see a colour, then name it")
        )
        self.sweep_values_button.clicked.connect(lambda: self.sweep("value"))
        self.sweep_channels_button = QPushButton(self.tr("Try every channel"))
        self.sweep_channels_button.setToolTip(
            self.tr("Sends the on value on channels 1 to 16 in turn: stop when the control lights")
        )
        self.sweep_channels_button.clicked.connect(lambda: self.sweep("channel"))
        self.sweep_notes_button = QPushButton(self.tr("Try every note"))
        self.sweep_notes_button.setToolTip(
            self.tr("Sends the on value on notes 0 to 127 of this channel in turn: stop when a light comes on")
        )
        self.sweep_notes_button.clicked.connect(lambda: self.sweep("note"))
        sweep_row = QHBoxLayout()
        sweep_row.addWidget(self.sweep_values_button)
        sweep_row.addWidget(self.sweep_channels_button)
        sweep_row.addWidget(self.sweep_notes_button)
        sweep_row.addStretch(1)
        self.sweeping = ""  # "value" or "channel" while trying them all
        self._sweep_timer = QTimer(self, interval=SWEEP_MS, timeout=self._sweep_step)

        self.colour_edit = QLineEdit()
        self.colour_edit.setPlaceholderText(self.tr("e.g. red, dim blue"))
        self.name_button = QPushButton(self.tr("Name this value"))
        self.name_button.clicked.connect(self._name_value)
        colour_row = QHBoxLayout()
        colour_row.addWidget(self.colour_edit, 1)
        colour_row.addWidget(self.name_button)
        self.colour_list = QListWidget()
        usable_minimum(self.colour_list, 260, 80)
        self.remove_button = QPushButton(self.tr("Remove colour"))
        self.remove_button.clicked.connect(self._remove_colour)
        if led is not None:
            for value, name in led.colours:
                self._add_colour(value, name)

        form = QFormLayout()
        form.addRow(self.tr("Output port"), self.port_combo)
        form.addRow(self.tr("Channel"), self.channel_spin)
        form.addRow(self.tr("Note"), self.note_spin)
        form.addRow(self.tr("Value to send"), send_row)
        form.addRow("", sweep_row)
        form.addRow(self.tr("On value"), self.on_spin)
        form.addRow(self.tr("Off value"), self.off_spin)
        form.addRow(self.tr("Colour at this value"), colour_row)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        from djmidi.gui import help_texts
        from djmidi.gui.help_button import help_button

        layout = QVBoxLayout(self)
        intro_row = QHBoxLayout()
        intro_row.addWidget(intro, 1)
        intro_row.addWidget(help_button(self, *help_texts.LED_PROBE), 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(intro_row)
        layout.addLayout(form)
        layout.addWidget(self.colour_list, 1)
        layout.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.status_label)
        layout.addWidget(self.buttons)
        fit_to_screen(self, 560, 560)
        keep_wrapped_text_visible(self)

    def send(self, value: int) -> bool:
        port = self.port_combo.currentText().strip()
        if not port:
            self.status_label.setText(self.tr("Pick the controller's output port first."))
            return False
        try:
            self._sender(
                output_port_name=port,
                event_type="Note On",
                channel_1_based=self.channel_spin.value(),
                data1=self.note_spin.value(),
                data2=value,
            )
        except Exception as exc:  # noqa: BLE001 - a test send must never crash the dialog
            self.status_label.setText(self.tr("Could not send: {error}").format(error=exc))
            return False
        self.status_label.setText(
            self.tr("Sent value {value} to channel {channel}, note {note}. What do you see?").format(
                value=value, channel=self.channel_spin.value(), note=self.note_spin.value()
            )
        )
        return True

    # --- trying every value or channel ---------------------------------------------

    def sweep(self, kind: str) -> None:
        """Start trying every value (or channel); clicked again, stop on the one shown."""
        if self.sweeping:
            self.stop_sweep()
            return
        self.sweeping = kind
        for name, button in self._sweep_buttons().items():
            if name == kind:
                button.setText(self.tr("■ Stop: I see it"))
            else:
                button.setEnabled(False)
        if kind == "value":
            self.value_spin.setValue(1)
            sent = self.send(1)
        elif kind == "note":
            self.note_spin.setValue(0)
            sent = self.send(self.on_spin.value())
        else:
            self.channel_spin.setValue(1)
            sent = self.send(self.on_spin.value())
        if sent:
            self._sweep_timer.start()
        else:
            self.stop_sweep()

    def _sweep_step(self) -> None:
        if self.sweeping == "value":
            if self.value_spin.value() >= 127:
                self.stop_sweep(finished=True)
                return
            self.value_spin.setValue(self.value_spin.value() + 1)
            sent = self.send(self.value_spin.value())
        else:
            spin, last = (self.note_spin, 127) if self.sweeping == "note" else (self.channel_spin, 16)
            self.send(self.off_spin.value())  # the address just tried goes dark first
            if spin.value() >= last:
                self.stop_sweep(finished=True)
                return
            spin.setValue(spin.value() + 1)
            sent = self.send(self.on_spin.value())
        if not sent:
            self.stop_sweep()

    def stop_sweep(self, finished: bool = False) -> None:
        kind, self.sweeping = self.sweeping, ""
        self._sweep_timer.stop()
        self.sweep_values_button.setText(self.tr("Try every value"))
        self.sweep_channels_button.setText(self.tr("Try every channel"))
        self.sweep_notes_button.setText(self.tr("Try every note"))
        for button in self._sweep_buttons().values():
            button.setEnabled(True)
        if finished:
            self.status_label.setText(
                self.tr("Every value tried. Type a colour you saw, set its value and click Name this value.")
                if kind == "value"
                else self.tr("Every note tried with value {value}. Try another on value (0, 1, 127).").format(
                    value=self.on_spin.value()
                )
                if kind == "note"
                else self.tr("Every channel tried and nothing kept: this control may have no light of its own.")
            )
        elif kind == "note":
            self.status_label.setText(
                self.tr(
                    "Stopped at note {note}: if this control lit, Save keeps note {note} for its light; if another "
                    "one lit, note which (the notes may be shifted)."
                ).format(note=self.note_spin.value())
            )
        elif kind == "value":
            self.status_label.setText(
                self.tr("Stopped at value {value}: type the colour you see and click Name this value.").format(
                    value=self.value_spin.value()
                )
            )
        elif kind == "channel":
            self.status_label.setText(
                self.tr("Stopped at channel {channel}: Save keeps this channel for the light.").format(
                    channel=self.channel_spin.value()
                )
            )

    def _sweep_buttons(self) -> dict[str, QPushButton]:
        return {"value": self.sweep_values_button, "channel": self.sweep_channels_button, "note": self.sweep_notes_button}

    def done(self, result: int) -> None:
        if self.sweeping:
            self.stop_sweep()
        super().done(result)

    def _add_colour(self, value: int, name: str) -> None:
        for row in range(self.colour_list.count()):
            if self.colour_list.item(row).data(_VALUE_ROLE) == value:
                self.colour_list.takeItem(row)
                break
        item = QListWidgetItem(f"{value} — {name}")
        item.setData(_VALUE_ROLE, value)
        item.setData(_VALUE_ROLE + 1, name)
        self.colour_list.addItem(item)

    def _name_value(self) -> None:
        name = self.colour_edit.text().strip()
        if not name:
            return
        self._add_colour(self.value_spin.value(), name)
        self.colour_edit.clear()

    def _remove_colour(self) -> None:
        row = self.colour_list.currentRow()
        if row >= 0:
            self.colour_list.takeItem(row)

    def colours(self) -> dict[int, str]:
        return {
            self.colour_list.item(row).data(_VALUE_ROLE): self.colour_list.item(row).data(_VALUE_ROLE + 1)
            for row in range(self.colour_list.count())
        }

    def record(self) -> LedRecord:
        return LedRecord(
            self.feature.id,
            self.channel_spin.value(),
            self.note_spin.value(),
            self.on_spin.value(),
            self.off_spin.value(),
            self.colours(),
            probe_source(),
        )


__all__ = ["LedProbeDialog"]
