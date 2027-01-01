"""Force this tempo everywhere: a BPM box, the button and a ✓ line saying what was reached. The same row
sits in the Live Dashboard's Master box and in the MIDI Clock panel (`MidiRoutingView.force_tempo` does the
work: the tempo glides once to the Ableton Link session and the machines)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QCoreApplication, QTimer, Signal
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from djmidi.tempo_source import MAX_SET_BPM, MIN_SET_BPM

FOLLOW_MS = 500  # how often the box follows the master's tempo, until the DJ types one


class ForceTempoRow(QWidget):
    """`force(tempo)` returns what it reached ("link", "machines"); `current_tempo()` the master's tempo
    (None without one), shown in the box until the DJ types a value."""

    forced = Signal(float)

    def __init__(
        self,
        force: Callable[[float, float], list[str]],
        current_tempo: Callable[[], float | None] = lambda: None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._force = force
        self._current_tempo = current_tempo
        self.spin = QDoubleSpinBox()
        self.spin.setRange(MIN_SET_BPM, MAX_SET_BPM)
        self.spin.setDecimals(1)
        self.spin.setSingleStep(0.1)
        self.spin.setValue(120.0)
        self.spin.setSuffix(" BPM")
        self.spin.setKeyboardTracking(False)  # the value counts once typed (Enter or leaving the box)
        self.spin.setToolTip(self.tr("The tempo to impose on Serato, the Link apps and the machines"))
        # How long the tempo glides there, as a pitch fader would (a jump made Serato's decks lose their phase);
        # remembered between launches.
        self.glide = QDoubleSpinBox()
        self.glide.setRange(MIN_GLIDE_S, MAX_GLIDE_S)
        self.glide.setDecimals(1)
        self.glide.setSingleStep(0.5)
        self.glide.setValue(_stored_glide())
        self.glide.setPrefix(self.tr("glide "))
        self.glide.setSuffix(" s")
        self.glide.setToolTip(self.tr("How long the tempo takes to glide to the new value, like a pitch fader"))
        self.glide.valueChanged.connect(_store_glide)
        self.button = QPushButton(self.tr("Force this tempo everywhere"))
        self.button.setToolTip(
            self.tr("Sends this tempo once to the Ableton Link session (Serato, Link apps) and to the machines")
        )
        self.button.clicked.connect(self.force)
        self.result = QLabel()
        self.result.setWordWrap(True)
        self.result.hide()  # no empty line until something was forced
        self.touched = False
        self.spin.valueChanged.connect(self._touch)
        self.spin.lineEdit().textEdited.connect(self._touch)
        # The box and the button wrap in a narrow dock; the ✓ line goes under them.
        from djmidi.gui.action_groups import FlowLayout

        self.button.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        controls = QWidget()
        flow = FlowLayout(controls)
        flow.setContentsMargins(0, 0, 0, 0)
        flow.addWidget(self.spin)
        flow.addWidget(self.glide)
        flow.addWidget(self.button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(controls)
        layout.addWidget(self.result)
        self._timer = QTimer(self, interval=FOLLOW_MS, timeout=self.follow)
        self._timer.start()
        self.follow()

    def _touch(self, *_args) -> None:
        self.touched = True

    def follow(self, tempo: float | None = None) -> None:
        """Show the master's tempo in the box, until the DJ types one; never while the DJ is in the box."""
        if self.touched or self.spin.hasFocus():
            return
        if tempo is None:
            try:
                tempo = self._current_tempo()
            except Exception:  # noqa: BLE001 - a source gone away: keep the box as it is
                tempo = None
        if tempo is None:
            return
        self.spin.blockSignals(True)
        self.spin.setValue(round(tempo, 1))
        self.spin.blockSignals(False)

    def force(self) -> list[str]:
        """Force this tempo everywhere: once, the last one to change the tempo afterwards wins."""
        tempo = self.spin.value()
        reached = self._force(tempo, self.glide.value())
        self.show_result(tempo, reached)
        self.forced.emit(tempo)
        return reached

    def show_result(self, tempo: float, reached: list[str]) -> None:
        self.result.setText(describe_result(tempo, reached))
        self.result.setVisible(bool(self.result.text()))


MIN_GLIDE_S, MAX_GLIDE_S = 0.5, 16.0
_GLIDE_KEY = "force_tempo/glide_s"


def _stored_glide() -> float:
    from djmidi.gui.style_blend_dialog import app_settings
    from djmidi.tempo_source import RAMP_SECONDS

    settings = app_settings()  # None in tests: never the DJ's settings
    try:
        value = float(settings.value(_GLIDE_KEY, RAMP_SECONDS)) if settings is not None else RAMP_SECONDS
    except (TypeError, ValueError):
        value = RAMP_SECONDS
    return min(MAX_GLIDE_S, max(MIN_GLIDE_S, value))


def _store_glide(value: float) -> None:
    from djmidi.gui.style_blend_dialog import app_settings

    settings = app_settings()
    if settings is not None:
        settings.setValue(_GLIDE_KEY, value)


def describe_result(tempo: float, reached: list[str]) -> str:
    """The ✓ line: where the tempo went, or that nothing was reached."""

    names = {
        "link": QCoreApplication.translate("ForceTempoRow", "Ableton Link (Serato, Link apps)"),
        "machines": QCoreApplication.translate("ForceTempoRow", "the machines"),
    }
    if not reached:
        return QCoreApplication.translate("ForceTempoRow", "Nothing reached: no Link and no machine on a clock")
    return QCoreApplication.translate("ForceTempoRow", "✓ {tempo:.1f} BPM sent to {targets}").format(
        tempo=tempo, targets=", ".join(names[key] for key in reached)
    )


__all__ = ["ForceTempoRow", "describe_result"]
