"""A controller's journey, one step after another (golden rule: the next step always visible).

When the DJ closes a tool opened from the Dashboard's "Your setup" card and the
controller moved forward (●●○○ → ●●●○), this small window says so and offers
the next step's button, so the DJ never has to go back and look for it. Ready
(4/4): a cheer, and nothing left to press.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from djmidi.gui.startup_check_dialog import action_label
from djmidi.gui.translation import translator
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible
from djmidi.startup_check import JOURNEY_TEXTS, Journey


class JourneyStepDialog(QDialog):
    nextRequested = Signal(object)  # the next step's StartupItem

    def __init__(self, journey: Journey, parent=None) -> None:
        super().__init__(parent)
        self.journey = journey
        self.setWindowTitle(self.tr("Step done"))
        layout = QVBoxLayout(self)
        dots = "●" * journey.done + "○" * (journey.total - journey.done)
        if journey.ready:
            headline = self.tr("🎉 <b>{device}</b> {dots} is ready for your live!").format(
                device=journey.device, dots=dots
            )
        else:
            headline = self.tr("<b>{device}</b> {dots} {done}/{total}: one more step done.").format(
                device=journey.device, dots=dots, done=journey.done, total=journey.total
            )
        self.headline = QLabel(headline)
        self.headline.setWordWrap(True)
        layout.addWidget(self.headline)
        item = journey.next_item
        self.next_button: QPushButton | None = None
        if item is not None and not journey.ready:
            step = JOURNEY_TEXTS.get(item.text_key)
            if step is not None:
                self.next_label = QLabel(
                    self.tr("Next: {step}.").format(step=translator("StartupCheck")(step))
                )
                self.next_label.setWordWrap(True)
                layout.addWidget(self.next_label)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        later = QPushButton(self.tr("Later") if item is not None and not journey.ready else self.tr("OK"))
        later.clicked.connect(self.reject)
        buttons.addWidget(later)
        if item is not None and item.action is not None and not journey.ready:
            self.next_button = QPushButton(action_label(item))
            self.next_button.setDefault(True)
            self.next_button.clicked.connect(self._next)
            buttons.addWidget(self.next_button)
        else:
            later.setDefault(True)
        layout.addStretch(1)
        layout.addLayout(buttons)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        keep_wrapped_text_visible(self)
        fit_to_screen(self, 420, 160)

    def _next(self) -> None:
        self.accept()
        self.nextRequested.emit(self.journey.next_item)
