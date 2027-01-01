"""Shape a pad's sound (Designer → Shape the sound…): equaliser, filter, pitch, reverse, echo, reverb.

Every move is heard at once when the DJ holds **Listen** (the pad's sound shaped as set now, on the pads'
output); **Flat** puts everything back. OK gives `shape()`; the file is never changed
(`djmidi.sound_shape`).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from djmidi import sound_shape
from djmidi.gui import window_size
from djmidi.gui.translation import translator
from djmidi.sampler import PadSound
from djmidi.sound_shape import Shape


class SoundShapeDialog(QDialog):
    def __init__(
        self,
        sound: PadSound,
        listen: Callable[[PadSound], None] | None = None,
        stop: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Shape the sound"))
        self._sound = sound
        self._listen, self._stop = listen, stop
        layout = QVBoxLayout(self)
        intro = QLabel(
            self.tr("<b>{name}</b>: the pad plays it shaped, your file stays as it is. Hold <b>Listen</b> to hear it.").format(
                name=sound.name
            )
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        eq_box = QGroupBox(self.tr("Equaliser"))
        eq_form = QFormLayout(eq_box)
        self.low, self.low_label = self._eq_row(eq_form, self.tr("Low"), sound.shape.low)
        self.mid, self.mid_label = self._eq_row(eq_form, self.tr("Mid"), sound.shape.mid)
        self.high, self.high_label = self._eq_row(eq_form, self.tr("High"), sound.shape.high)
        layout.addWidget(eq_box)

        sound_box = QGroupBox(self.tr("Filter and pitch"))
        sound_form = QFormLayout(sound_box)
        self.filter = self._slider(-100, 100, round(sound.shape.filter * 100))
        self.filter.setToolTip(self.tr("Left: low-pass (muffled), right: high-pass (thin), in the middle: off"))
        self.filter_label = QLabel()
        sound_form.addRow(self.tr("Filter"), self._with_label(self.filter, self.filter_label))
        self.pitch = QSpinBox()
        self.pitch.setRange(-sound_shape.PITCH_RANGE, sound_shape.PITCH_RANGE)
        self.pitch.setValue(sound.shape.pitch)
        self.pitch.setSuffix(self.tr(" semitones"))
        self.pitch.setToolTip(self.tr("Higher plays faster and shorter, lower slower and longer, like a record"))
        self.pitch.valueChanged.connect(lambda _v: self._changed())
        sound_form.addRow(self.tr("Pitch"), self.pitch)
        self.reverse = QCheckBox(self.tr("Play it backwards"))
        self.reverse.setChecked(sound.shape.reverse)
        self.reverse.toggled.connect(lambda _on: self._changed())
        sound_form.addRow(self.reverse)
        layout.addWidget(sound_box)

        fx_box = QGroupBox(self.tr("Effects"))
        fx_form = QFormLayout(fx_box)
        self.echo = self._slider(0, 100, round(sound.shape.echo * 100))
        self.echo.setToolTip(self.tr("How loud the repeats are, and how long they last"))
        self.echo_time = QComboBox()
        beat_labels = {
            0.25: self.tr("¼ beat"), 0.5: self.tr("½ beat"), 0.75: self.tr("¾ beat"), 1.0: self.tr("1 beat"),
            1.5: self.tr("1½ beats"),
        }
        for beats in sound_shape.ECHO_BEATS:  # first: in time with the app's tempo
            self.echo_time.addItem(beat_labels[beats], f"beats:{beats}")
        for ms in sound_shape.ECHO_TIMES:
            self.echo_time.addItem(self.tr("{ms} ms").format(ms=ms), f"ms:{ms}")
        chosen = f"beats:{sound.shape.echo_beats}" if sound.shape.echo_beats else f"ms:{sound.shape.echo_ms}"
        if not sound.shape.echo:
            chosen = "beats:0.75"  # a new echo: a dotted eighth, in time
        self.echo_time.setCurrentIndex(max(0, self.echo_time.findData(chosen)))
        self.echo_time.setToolTip(
            self.tr("Time between repeats: in beats it follows the app's tempo (the MIDI Clock, else the samplers' own); "
                    "in ms it stays fixed")
        )
        self.echo_time.currentIndexChanged.connect(lambda _i: self._changed())
        echo_row = QWidget()
        echo_line = QHBoxLayout(echo_row)
        echo_line.setContentsMargins(0, 0, 0, 0)
        echo_line.addWidget(self.echo, 1)
        echo_line.addWidget(self.echo_time)
        fx_form.addRow(self.tr("Echo"), echo_row)
        self.reverb = self._slider(0, 100, round(sound.shape.reverb * 100))
        self.reverb.setToolTip(self.tr("From a small room to a big hall"))
        fx_form.addRow(self.tr("Reverb"), self.reverb)
        layout.addWidget(fx_box)

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setProperty("hint", True)
        layout.addWidget(self.summary)

        actions = QHBoxLayout()
        self.listen_button = QPushButton(self.tr("Listen"))
        self.listen_button.setToolTip(self.tr("Hold it: plays the sound shaped as set now"))
        self.listen_button.setEnabled(listen is not None)
        self.listen_button.pressed.connect(self.listen)
        self.listen_button.released.connect(self._release)
        self.flat_button = QPushButton(self.tr("Flat"))
        self.flat_button.setToolTip(self.tr("Puts every setting back: the sound as the file is"))
        self.flat_button.clicked.connect(self.flat)
        actions.addWidget(self.listen_button)
        actions.addWidget(self.flat_button)
        actions.addStretch(1)
        layout.addLayout(actions)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._changed()
        window_size.fit_to_screen(self, 480, 560)
        window_size.keep_wrapped_text_visible(self)

    # -- building --------------------------------------------------------------
    def _slider(self, low: int, high: int, value: int) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(low, high)
        slider.setValue(value)
        slider.valueChanged.connect(lambda _v: self._changed())
        return slider

    def _with_label(self, slider: QSlider, label: QLabel) -> QWidget:
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(slider, 1)
        label.setMinimumWidth(label.fontMetrics().horizontalAdvance(self.tr("High-pass {percent}%").format(percent=100)))
        line.addWidget(label)
        return row

    def _eq_row(self, form: QFormLayout, name: str, value: float) -> tuple[QSlider, QLabel]:
        slider = self._slider(int(sound_shape.EQ_MIN), int(sound_shape.EQ_MAX), round(value))
        slider.setToolTip(self.tr("All the way left cuts it, like a mixer's kill"))
        label = QLabel()
        form.addRow(name, self._with_label(slider, label))
        return slider, label

    # -- what it shows ---------------------------------------------------------
    def shape(self) -> Shape:
        return Shape(
            low=float(self.low.value()),
            mid=float(self.mid.value()),
            high=float(self.high.value()),
            filter=self.filter.value() / 100,
            pitch=self.pitch.value(),
            reverse=self.reverse.isChecked(),
            echo=self.echo.value() / 100,
            echo_ms=self._echo_choice("ms", sound_shape.DEFAULT_ECHO_MS),
            echo_beats=self._echo_choice("beats", 0.0) if self.echo.value() else 0.0,
            reverb=self.reverb.value() / 100,
        )

    def _echo_choice(self, unit: str, otherwise):
        kind, _, value = str(self.echo_time.currentData() or "").partition(":")
        if kind != unit:
            return otherwise
        return float(value) if unit == "beats" else int(value)

    def sound(self) -> PadSound:
        return dataclasses.replace(self._sound, shape=self.shape())

    def _db(self, value: int) -> str:
        if value <= sound_shape.EQ_MIN:
            return self.tr("cut")
        return self.tr("{db:+d} dB").format(db=value) if value else self.tr("0 dB")

    def _changed(self) -> None:
        for slider, label in ((self.low, self.low_label), (self.mid, self.mid_label), (self.high, self.high_label)):
            label.setText(self._db(slider.value()))
        amount = self.filter.value()
        if abs(amount) < 4:
            self.filter_label.setText(self.tr("off"))
        elif amount < 0:
            self.filter_label.setText(self.tr("Low-pass {percent}%").format(percent=-amount))
        else:
            self.filter_label.setText(self.tr("High-pass {percent}%").format(percent=amount))
        self.echo_time.setEnabled(self.echo.value() > 0)
        summary = self.shape().summary(translator("SoundShape"))
        self.summary.setText(
            self.tr("Changed: {what}.").format(what=summary) if summary else self.tr("Nothing changed: it plays as the file is.")
        )

    # -- what it does ----------------------------------------------------------
    def listen(self) -> None:
        if self._listen is not None:
            self._listen(self.sound())

    def _release(self) -> None:
        if self._stop is not None:
            self._stop()

    def flat(self) -> None:
        for slider in (self.low, self.mid, self.high, self.filter, self.echo, self.reverb):
            slider.setValue(0)
        self.pitch.setValue(0)
        self.reverse.setChecked(False)
        self.echo_time.setCurrentIndex(max(0, self.echo_time.findData("beats:0.75")))
