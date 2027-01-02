"""Find the rings of LEDs around a controller's knobs (Check a Controller → Lights → Rings of LEDs…).

Learnt on the CMD LC-1: a ring answers the Control Change its knob sends, on the same channel, and value N
lights LED N (0 = all off). The DJ turns a knob, the app hears its CC, sends 1, 2, 3… so one LED goes round,
and the DJ says how many LEDs the ring has. Knobs side by side usually send CCs in a row: one Save keeps them all.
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
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from djmidi.atelier.captures import today
from djmidi.atelier.led_data import RING_LED, LedRecord, ring_id
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible
from djmidi.midi_io import send_midi_message

ROUND_MS = 150  # one LED shown that long while going round
CONTROL_CHANGE = "Control Change"


def _spin(low: int, high: int, value: int, tip: str) -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(low, high)
    spin.setValue(value)
    spin.setToolTip(tip)
    return spin


class RingFinderDialog(QDialog):
    def __init__(
        self,
        ports: Sequence[str],
        sender: Callable[..., None] | None = None,
        port: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Rings of LEDs"))
        self._sender = sender or send_midi_message
        self.heard = False
        intro = QLabel(
            self.tr(
                "Turn a knob that has a ring of LEDs around it: the app hears its message. Then Go round: one LED "
                "should go round the ring. Set how many LEDs it has and how many knobs like it stand in a row, "
                "then Save."
            )
        )
        intro.setWordWrap(True)
        self.prompt = QLabel(self.tr("Turn a knob that has a ring of LEDs."))
        self.prompt.setWordWrap(True)
        font = self.prompt.font()
        font.setPointSize(font.pointSize() + 4)
        font.setBold(True)
        self.prompt.setFont(font)
        self.port_combo = QComboBox()
        self.port_combo.addItems(list(ports))
        if port:
            self.port_combo.setCurrentText(port)
        self.port_combo.setToolTip(self.tr("The controller's own MIDI output"))
        self.channel_spin = _spin(1, 16, 1, self.tr("The channel the knob sends on"))
        self.cc_spin = _spin(0, 127, 0, self.tr("The Control Change the knob sends (the first one of the row)"))
        self.positions_spin = _spin(1, 127, 15, self.tr("How many LEDs the ring has: the last value that moved one"))
        self.knobs_spin = _spin(1, 16, 1, self.tr("Knobs side by side, sending the next CCs (8 on a CMD LC-1)"))
        self.off_spin = _spin(
            0, 127, 0, self.tr("The value that turns the rings off. If All off leaves them lit, try another value")
        )
        self.name_edit = QLineEdit(self.tr("Knob"))
        self.name_edit.setToolTip(self.tr("The knobs' name, numbered from 1"))
        form = QFormLayout()
        form.addRow(self.tr("Send to"), self.port_combo)
        form.addRow(self.tr("Channel"), self.channel_spin)
        form.addRow(self.tr("Control Change"), self.cc_spin)
        form.addRow(self.tr("LEDs around"), self.positions_spin)
        form.addRow(self.tr("Knobs in a row"), self.knobs_spin)
        form.addRow(self.tr("Off value"), self.off_spin)
        form.addRow(self.tr("Name"), self.name_edit)
        self.round_button = QPushButton(self.tr("▶ Go round"))
        self.round_button.setToolTip(self.tr("Send 1, 2, 3… to every knob of the row: one LED goes round"))
        self.round_button.clicked.connect(self.go_round)
        self.clear_button = QPushButton(self.tr("All off"))
        self.clear_button.setToolTip(self.tr("Send the off value to every knob of the row"))
        self.clear_button.clicked.connect(self.clear)
        row = QHBoxLayout()
        row.addWidget(self.round_button)
        row.addWidget(self.clear_button)
        row.addStretch(1)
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
        intro_row.addWidget(help_button(self, *help_texts.RING_FINDER), 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(intro_row)
        layout.addWidget(self.prompt)
        layout.addLayout(form)
        layout.addLayout(row)
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        layout.addWidget(self.buttons)
        self._timer = QTimer(self, interval=ROUND_MS, timeout=self._round_step)
        self._position = 0
        keep_wrapped_text_visible(self)
        fit_to_screen(self, 560, 520)

    def feed_event(self, event) -> bool:
        """A live event: a Control Change sets the knob (True when used)."""
        if getattr(event, "direction", "in") != "in" or event.event_type != CONTROL_CHANGE:
            return False
        try:
            channel, number = int(event.channel), int(event.data1)
        except ValueError:
            return False
        self.channel_spin.setValue(channel)
        self.cc_spin.setValue(number)
        self.heard = True
        self.prompt.setText(
            self.tr("Heard CC {cc} on channel {channel}. Click Go round and watch the ring.").format(
                cc=number, channel=channel
            )
        )
        return True

    def _send_all(self, value: int) -> bool:
        port = self.port_combo.currentText().strip()
        if not port:
            self.status_label.setText(self.tr("Pick the controller's output port first."))
            return False
        try:
            for knob in range(self.knobs_spin.value()):
                self._sender(
                    output_port_name=port, event_type=CONTROL_CHANGE, channel_1_based=self.channel_spin.value(),
                    data1=min(127, self.cc_spin.value() + knob), data2=value,
                )
        except Exception as exc:  # noqa: BLE001 - a light must never crash the dialog
            self.status_label.setText(self.tr("Could not send: {error}").format(error=exc))
            return False
        return True

    def go_round(self) -> None:
        self._position = 0
        self._timer.start()
        self._round_step()

    def _round_step(self) -> None:
        self._position += 1
        if self._position > self.positions_spin.value():
            self._timer.stop()
            self.status_label.setText(
                self.tr(
                    "Did one LED go round to the last one? If it stopped early, set LEDs around to fewer; if it "
                    "never reached the end, to more. Nothing lit: try another channel or turn the knob again."
                )
            )
            return
        if not self._send_all(self._position):
            self._timer.stop()
            return
        self.status_label.setText(self.tr("LED {position}…").format(position=self._position))

    def clear(self) -> None:
        self._timer.stop()
        if self._send_all(self.off_spin.value()):
            self.status_label.setText(
                self.tr("Did every ring go dark? If not, change Off value (16, 64, 127…) and click All off again.")
            )

    def records(self) -> list[LedRecord]:
        name = self.name_edit.text().strip() or self.tr("Knob")
        count = self.knobs_spin.value()
        positions = self.positions_spin.value()
        channel = self.channel_spin.value()
        return [
            LedRecord(
                ring_id(f"{name} {knob + 1}" if count > 1 else name, channel),
                channel,
                self.cc_spin.value() + knob,
                (positions + 1) // 2,
                self.off_spin.value(),
                source=f"ring finder {today()}",
                kind=RING_LED,
                positions=positions,
            )
            for knob in range(count)
            if self.cc_spin.value() + knob <= 127
        ]

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)
