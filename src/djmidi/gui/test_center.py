"""Tests → Test Center: every test and tool of the Tests menu in one place.

On top, **Next for your rig**: what the startup check says is still missing on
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
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Test Center"))
        self._report = report
        self._on_item = on_item
        intro = QLabel(
            self.tr("Everything to check your gear, your DJ software and your live set. Start with the first card.")
        )
        intro.setWordWrap(True)
        self.next_box = QGroupBox(self.tr("Next for your rig"))
        self.next_layout = QVBoxLayout(self.next_box)
        page = QWidget()
        column = QVBoxLayout(page)
        column.addWidget(intro)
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

    def refresh(self) -> None:
        """Re-reads what the rig still needs (the startup check), on top."""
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
