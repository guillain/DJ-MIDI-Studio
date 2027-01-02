"""Tests → Test Center: every test and tool of the Tests menu in one place.

On top, **Clean test**: what the app does by itself (macros fired by presses, syncs on plug-in, pad sounds, the
deck follow) and one button to pause it while you test (`automations`). Then **Next for your rig**: what the startup check says is still missing on
the machines plugged in (a controller never checked, lights never probed…), one
button each. Below, the tools grouped by what the DJ wants to know: *My
controllers*, *My DJ software*, *My live*. Each card is an existing menu action
(its own text and tooltip), so the Test Center and the menu never disagree.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from djmidi.gui.translation import translator
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible

NEXT_SHOWN = 4  # suggestions on top: the first few, not a to-do list


def plain(text: str) -> str:
    """A menu text as a card title: no mnemonic, no trailing dots."""
    return text.replace("&&", "\0").replace("&", "").replace("\0", "&").rstrip(".…").strip()


class TestCenter(QDialog):
    def __init__(
        self,
        groups: Sequence[tuple[str, Sequence[QAction]]],
        *,
        report: Callable[[], object] | None = None,
        on_item: Callable[[object], None] = lambda _item: None,
        automations: Callable[[], list] | None = None,
        paused: Callable[[], bool] = lambda: False,
        on_pause: Callable[[bool], None] = lambda _paused: None,
        on_instrument: Callable[[str], None] = lambda _port: None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Test Center"))
        self._report = report
        self._on_item = on_item
        self._automations = automations
        self._paused = paused
        self._on_pause = on_pause
        self._on_instrument = on_instrument
        intro = QLabel(
            self.tr("Everything to check your gear, your DJ software and your live set. Start with the first card.")
        )
        intro.setWordWrap(True)
        self.clean_box = QGroupBox(self.tr("Clean test"))
        clean_layout = QVBoxLayout(self.clean_box)
        self.clean_state = QLabel()
        self.clean_state.setWordWrap(True)
        self.clean_list = QLabel()
        self.clean_list.setWordWrap(True)
        self.clean_list.setTextFormat(Qt.TextFormat.PlainText)
        self.pause_button = QPushButton(self.tr("Pause what acts by itself"))
        self.pause_button.setProperty("chip", True)
        self.pause_button.clicked.connect(lambda: (self._on_pause(not self._paused()), self.refresh()))
        clean_layout.addWidget(self.clean_state)
        clean_layout.addWidget(self.clean_list)
        # One button per noisy input: a sequencer playing isn't noise, the DJ says so once.
        self.instrument_row = QHBoxLayout()
        self.instrument_buttons: list[QPushButton] = []
        clean_layout.addLayout(self.instrument_row)
        clean_layout.addWidget(self.pause_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.clean_box.setVisible(automations is not None)
        self.next_box = QGroupBox(self.tr("Next for your rig"))
        self.next_layout = QVBoxLayout(self.next_box)
        page = QWidget()
        column = QVBoxLayout(page)
        from djmidi.gui import help_texts
        from djmidi.gui.help_button import help_button

        intro_row = QHBoxLayout()
        intro_row.addWidget(intro, 1)
        intro_row.addWidget(help_button(self, *help_texts.TEST_CENTER), 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(intro_row)
        column.addWidget(self.clean_box)
        column.addWidget(self.next_box)
        self.cards: dict[str, QPushButton] = {}
        for title, actions in groups:
            box = QGroupBox(title)
            grid = QGridLayout(box)
            for index, action in enumerate(actions):
                card = self._card(action)
                grid.addWidget(card, index // 2, index % 2)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            column.addWidget(box)
        column.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        layout = QVBoxLayout(self)
        layout.addWidget(scroll)
        self.refresh()
        keep_wrapped_text_visible(self)
        fit_to_screen(self, 820, 640)

    def _card(self, action: QAction) -> QWidget:
        card = _Card()
        card.setObjectName("testCard")
        card.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(card)
        button = QPushButton(plain(action.text()))
        button.setToolTip(action.toolTip())
        button.clicked.connect(lambda _c=False, a=action: (self.hide(), a.trigger()))
        what = QLabel(action.toolTip())
        what.setWordWrap(True)
        card.text = what
        layout.addWidget(button)
        layout.addWidget(what)
        self.cards[plain(action.text())] = button
        return card

    def refresh_clean(self) -> None:
        """What acts by itself, and the button that pauses or resumes it."""
        if self._automations is None:
            return
        found = self._automations()
        paused = self._paused()
        if paused:
            self.clean_state.setText(self.tr("⏸ Paused: the marked lines wait until you resume them."))
            self.pause_button.setText(self.tr("Resume what acts by itself"))
            self.pause_button.setToolTip(self.tr("Macros fired by presses, syncs on plug-in and pad sounds work again."))
        else:
            self.clean_state.setText(
                self.tr("Before a test, pause what acts by itself: a macro or a sync firing on its own blurs the result.")
                if found else self.tr("✓ Nothing acts by itself: your tests show only what you do.")
            )
            self.pause_button.setText(self.tr("Pause what acts by itself"))
            self.pause_button.setToolTip(
                self.tr("Clean test mode: macros fired by presses, syncs on plug-in and pad sounds wait. Nothing is changed in your files.")
            )
        self.pause_button.setVisible(bool(found) or paused)
        mark = "⏸ " if paused else "• "
        self.clean_list.setText("\n".join((mark if item.pausable else "• ") + item.text for item in found))
        self.clean_list.setVisible(bool(found))
        for button in self.instrument_buttons:
            button.hide()
            button.deleteLater()
        self.instrument_buttons = []
        for item in found:
            if not item.port:
                continue
            button = QPushButton(self.tr("“{port}” is an instrument").format(port=item.port))
            button.setProperty("chip", True)
            button.setToolTip(self.tr("It plays on purpose (a sequencer, a drum machine): never listed here again."))
            button.clicked.connect(lambda _c=False, port=item.port: (self._on_instrument(port), self.refresh()))
            self.instrument_row.addWidget(button)
            self.instrument_buttons.append(button)
        self.instrument_row.addStretch(0)

    def refresh(self) -> None:
        """Re-reads what the rig still needs (the startup check), on top."""
        self.refresh_clean()
        while self.next_layout.count():
            widget = self.next_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        items = []
        if self._report is not None:
            try:
                items = self._report().needing_attention()
            except Exception:  # noqa: BLE001 - no MIDI system: the cards still work
                items = []
        self.next_buttons: list[QPushButton] = []
        if not items:
            self.next_layout.addWidget(QLabel(self.tr("✓ Nothing waiting: your plugged-in gear is checked.")))
            return
        from djmidi.gui.startup_check_dialog import action_label

        texts = translator("StartupCheck")
        self.next_labels: list[QLabel] = []
        for item in items[:NEXT_SHOWN]:
            # What is missing in words, and a button that names what it does (golden rule: a
            # status written on a button doesn't say what pressing it will do).
            name = item.controller or item.device
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            label = QLabel(self.tr("<b>{device}</b>: {what}").format(device=name, what=item.text(texts)))
            label.setWordWrap(True)
            row_layout.addWidget(label, 1)
            if item.action is not None:
                button = QPushButton(action_label(item))
                button.clicked.connect(lambda _c=False, it=item: (self.hide(), self._on_item(it)))
            else:
                button = QPushButton(self.tr("Check again"))
                button.setToolTip(self.tr("Look again at what is plugged in."))
                button.clicked.connect(self.refresh)
            button.setProperty("chip", True)
            row_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            self.next_layout.addWidget(row)
            self.next_buttons.append(button)
            self.next_labels.append(label)
        if len(items) > NEXT_SHOWN:
            self.next_layout.addWidget(
                QLabel(self.tr("and {count} more after these.").format(count=len(items) - NEXT_SHOWN))
            )

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()


class _Card(QFrame):
    """A tool card whose description keeps every line at any width: the page scrolls instead."""

    text: QLabel | None = None

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.text is not None and self.text.width() > 0:
            needed = self.text.heightForWidth(self.text.width())
            if needed > 0 and self.text.minimumHeight() != needed:
                self.text.setMinimumHeight(needed)


__all__ = ["TestCenter", "plain"]
