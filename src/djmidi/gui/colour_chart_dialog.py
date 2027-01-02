"""The colour chart: a whole category of lights (a pad grid) lit at once, each
light on another value, so the DJ names many colours at a time instead of
trying 127 values on one pad.

Page 1 lights the first light with 0, the second with 1, and so on; the next
page goes on from there, up to 127. The DJ types the colour each light shows;
the values that give a colour are saved, as seen on the hardware, for every
light of the chart (`atelier.led_data`, verified). Nothing is guessed: a value
nobody named stays unnamed. Closing the chart turns the lights off.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from djmidi.atelier.captures import today
from djmidi.atelier.features import Feature
from djmidi.atelier.led_data import LedRecord, load_led_data, save_led_record
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible
from djmidi.midi_io import send_midi_message

LAST_VALUE = 127


def page_count(lights: int) -> int:
    """How many pages show every value 0-127 on `lights` lights at once."""
    return 0 if lights <= 0 else -(-(LAST_VALUE + 1) // lights)


def page_values(page: int, lights: int) -> list[int | None]:
    """The value each light shows on `page` (None: past 127, that light stays off)."""
    first = page * lights
    return [first + i if first + i <= LAST_VALUE else None for i in range(lights)]


class ColourChartDialog(QDialog):
    def __init__(
        self,
        controller: str,
        features: Sequence[Feature],
        ports: Sequence[str],
        sender: Callable[..., None] | None = None,
        columns: int = 4,
        parent: QWidget | None = None,
        controllers: Sequence[str] = (),
        features_of: Callable[[str], Sequence[Feature]] | None = None,
        columns_of: Callable[[str], int] | None = None,
        port_of: Callable[[str], str | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Colour chart"))
        self._sender = sender or send_midi_message
        self._features_of = features_of
        self._columns_of = columns_of or (lambda _controller: columns)
        self._port_of = port_of or (lambda _controller: None)
        self.controller = ""
        self.features: list[Feature] = []
        self.boxes: list[QLineEdit] = []
        self.names: dict[int, str] = {}
        self.page = 0
        self._values: list[int | None] = []

        intro = QLabel(
            self.tr(
                "Every light below is lit at once, each with another value (shown in its box). Type the colour "
                "each one shows, then Next page, up to value 127. Leave a box empty when it is off or you are "
                "not sure. Save keeps the colours for every light of the chart."
            )
        )
        intro.setWordWrap(True)
        self.controller_combo = QComboBox()
        self.controller_combo.addItems(list(dict.fromkeys([controller, *controllers])))
        self.controller_combo.setEnabled(features_of is not None and self.controller_combo.count() > 1)
        self.controller_combo.setToolTip(self.tr("The controller whose lights you name"))
        controller_row = QHBoxLayout()
        controller_row.addWidget(QLabel(self.tr("Controller")))
        controller_row.addWidget(self.controller_combo, 1)
        self.port_combo = QComboBox()
        self.port_combo.addItems(list(ports))
        self.port_combo.setToolTip(self.tr("The controller's own MIDI output (picked for you when it is plugged in)"))
        port_row = QHBoxLayout()
        port_row.addWidget(QLabel(self.tr("Send to")))
        port_row.addWidget(self.port_combo, 1)
        # Some controllers light on 0 and go dark on 127: what the DJ saw, for every light of the chart.
        self.on_spin = QSpinBox()
        self.on_spin.setRange(0, LAST_VALUE)
        self.on_spin.setToolTip(self.tr("The value that lights a light (Send this value on one pad tells)"))
        self.off_spin = QSpinBox()
        self.off_spin.setRange(0, LAST_VALUE)
        self.off_spin.setToolTip(self.tr("The value that turns a light off"))
        port_row.addWidget(QLabel(self.tr("On value")))
        port_row.addWidget(self.on_spin)
        port_row.addWidget(QLabel(self.tr("Off value")))
        port_row.addWidget(self.off_spin)

        self.page_label = QLabel()
        self.previous_button = QPushButton(self.tr("Previous page"))
        self.previous_button.clicked.connect(lambda: self.show_page(self.page - 1))
        self.next_button = QPushButton(self.tr("Next page"))
        self.next_button.clicked.connect(lambda: self.show_page(self.page + 1))
        self.light_button = QPushButton(self.tr("Light this page"))
        self.light_button.setToolTip(self.tr("Send the values of this page again"))
        self.light_button.clicked.connect(lambda: self.show_page(self.page))
        nav = QHBoxLayout()
        nav.addWidget(self.previous_button)
        nav.addWidget(self.page_label, 1)
        nav.addWidget(self.light_button)
        nav.addWidget(self.next_button)

        self._grid_host = QWidget()
        self._grid = QGridLayout(self._grid_host)
        self._grid.setContentsMargins(0, 0, 0, 0)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.save)
        self.buttons.rejected.connect(self.reject)

        from djmidi.gui import help_texts
        from djmidi.gui.help_button import help_row

        layout = QVBoxLayout(self)
        layout.addLayout(help_row(self, *help_texts.COLOUR_CHART))
        layout.addWidget(intro)
        layout.addLayout(controller_row)
        layout.addLayout(port_row)
        layout.addLayout(nav)
        layout.addWidget(self._grid_host)
        layout.addStretch(1)
        layout.addWidget(self.status_label)
        layout.addWidget(self.buttons)
        self._load(controller, features)
        self.controller_combo.currentTextChanged.connect(self.switch_controller)
        fit_to_screen(self, 560, 640)
        keep_wrapped_text_visible(self)

    # --- the controller -------------------------------------------------------------

    def _load(self, controller: str, features: Sequence[Feature]) -> None:
        self.controller = controller
        self.features = [feature for feature in features if feature.led is not None]
        known = load_led_data(controller)
        # value -> colour seen: what was named before comes back, to finish or fix it
        self.names = {}
        for feature in self.features:
            record = known.get(feature.id)
            if record is not None:
                self.names.update(record.colours)
        first = known.get(self.features[0].id) if self.features else None
        led = first or (self.features[0].led if self.features else None)
        self.on_spin.setValue(led.on_value if led else 127)
        self.off_spin.setValue(led.off_value if led else 0)
        port = self._port_of(controller)
        if port and self.port_combo.findText(port) >= 0:
            self.port_combo.setCurrentText(port)
        for box in self.boxes:
            self._grid.removeWidget(box)
            box.deleteLater()
        self.boxes = []
        columns = max(1, self._columns_of(controller))
        for index, feature in enumerate(self.features):
            box = QLineEdit()
            box.setToolTip(feature.label)
            box.setMinimumWidth(90)
            self.boxes.append(box)
            self._grid.addWidget(box, index // columns, index % columns)
        self.page = 0
        self._values = []

    def switch_controller(self, controller: str) -> bool:
        """Another controller's lights: the current ones go dark, the new ones light on page 1."""
        if self._features_of is None or not controller or controller == self.controller:
            return False
        self.turn_off()
        self._load(controller, self._features_of(controller))
        if self.features:
            self.show_page(0)
        else:
            self.page_label.clear()
            self.status_label.setText(self.tr("This controller has no lights to chart."))
        return True

    # --- pages --------------------------------------------------------------------

    @property
    def pages(self) -> int:
        return page_count(len(self.features))

    def _keep_typed(self) -> None:
        for box, value in zip(self.boxes, self._values, strict=False):
            if value is None:
                continue
            name = box.text().strip()
            if name:
                self.names[value] = name
            else:
                self.names.pop(value, None)

    def show_page(self, page: int) -> bool:
        """Lights every light of the chart with the values of `page`."""
        if not self.features or not 0 <= page < self.pages:
            return False
        self._keep_typed()
        self.page = page
        self._values = page_values(page, len(self.features))
        sent = True
        for feature, box, value in zip(self.features, self.boxes, self._values, strict=True):
            box.setEnabled(value is not None)
            box.setPlaceholderText(self.tr("value {value}").format(value=value) if value is not None else "")
            box.setText(self.names.get(value, "") if value is not None else "")
            led = feature.led
            sent = self._send(led.channel, led.note, value if value is not None else self.off_spin.value()) and sent
        last = max(value for value in self._values if value is not None)
        self.page_label.setText(
            self.tr("Values {first}-{last} · page {page} of {pages}").format(
                first=self._values[0], last=last, page=page + 1, pages=self.pages
            )
        )
        self.previous_button.setEnabled(page > 0)
        self.next_button.setEnabled(page + 1 < self.pages)
        if sent:
            self.status_label.setText(self.tr("Type the colour of each light, as you see it on the controller."))
        return sent

    def _send(self, channel: int, note: int, value: int) -> bool:
        port = self.port_combo.currentText().strip()
        if not port:
            self.status_label.setText(self.tr("Pick the controller's output port first."))
            return False
        try:
            self._sender(
                output_port_name=port, event_type="Note On", channel_1_based=channel, data1=note, data2=value
            )
        except Exception as exc:  # noqa: BLE001 - a light must never crash the dialog
            self.status_label.setText(self.tr("Could not send: {error}").format(error=exc))
            return False
        return True

    def turn_off(self) -> None:
        if not self.port_combo.currentText().strip():
            return
        for feature in self.features:
            self._send(feature.led.channel, feature.led.note, self.off_spin.value())

    # --- saving -------------------------------------------------------------------

    def colours(self) -> dict[int, str]:
        self._keep_typed()
        return dict(sorted(self.names.items()))

    def save(self) -> int:
        """The colours named go to every light of the chart; returns how many lights were saved."""
        colours = self.colours()
        if not colours and self.on_spin.value() == self.features[0].led.on_value:
            self.status_label.setText(self.tr("No colour typed yet."))
            return 0
        known = load_led_data(self.controller)
        on, off = self.on_spin.value(), self.off_spin.value()
        for feature in self.features:
            led = known.get(feature.id)
            channel, note = (led.channel, led.note) if led else (feature.led.channel, feature.led.note)
            save_led_record(
                self.controller,
                LedRecord(feature.id, channel, note, on, off, colours, f"colour chart {today()}"),
            )
        self.accept()
        return len(self.features)

    def done(self, result: int) -> None:
        self.turn_off()
        super().done(result)


__all__ = ["ColourChartDialog", "page_count", "page_values"]
