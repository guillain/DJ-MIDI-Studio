"""My controllers: a card per controller with its four lines (buttons, lights, pads and sounds, DJ
software), each with the one button that opens the right tool, already set on that controller.
Read-only: `actionRequested(controller, action)` asks MainWindow to open the tool."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from djmidi import controller_hub as hub
from djmidi.gui import help_texts, theme
from djmidi.gui.help_button import help_button
from djmidi.gui.translation import translator

_GLYPHS = {hub.OK: "✓", hub.TODO: "●", hub.OPTIONAL: "○"}
TWO_COLUMNS_MIN_WIDTH = 1000  # narrower: one card per row, nothing squeezed


class ControllerHubView(QWidget):
    actionRequested = Signal(str, str)  # controller, action
    workOnRequested = Signal(str)

    def __init__(
        self,
        cards: Callable[[set[str]], list[hub.Card]],
        controllers: Callable[[], list[str]] = list,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._cards_provider = cards
        self._controllers = controllers
        self._shown: set[str] = set()  # controllers the DJ asked to see
        self.current = ""
        box = QVBoxLayout(self)
        self.headline = QLabel()
        self.headline.setObjectName("hubHeadline")
        self.headline.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(self.headline, 1)
        top.addWidget(help_button(self, *help_texts.MY_CONTROLLERS), 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)
        self._body = QWidget()
        self._body_layout = QGridLayout(self._body)
        self._body_layout.setContentsMargins(0, 0, 0, 0)
        self._body_layout.setSpacing(10)
        self._tiles: list[QWidget] = []
        self.columns = 0
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self._body)
        box.addWidget(scroll, 1)
        more = QHBoxLayout()
        more.addWidget(QLabel(self.tr("Another controller")))
        self.more_combo = QComboBox()
        self.more_combo.setMinimumContentsLength(18)
        more.addWidget(self.more_combo)
        self.more_button = QPushButton(self.tr("Add it here"))
        self.more_button.clicked.connect(self._add_other)
        more.addWidget(self.more_button)
        more.addStretch(1)
        box.addLayout(more)
        from djmidi.gui import machine

        machine.follow_look(self, self._restyle)  # the theme, the look, and the page shown as hardware or not

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()  # what was done elsewhere meanwhile shows up

    def set_current(self, controller: str) -> None:
        self.current = controller
        if self.isVisible():
            self.refresh()

    def refresh(self) -> None:
        shown = set(self._shown)
        if self.current:
            shown.add(self.current)
        cards = self._cards_provider(shown)
        while self._body_layout.count():
            child = self._body_layout.takeAt(0).widget()
            if child is not None:
                child.hide()
                child.deleteLater()
        self._tiles = []
        todo = sum(card.todo for card in cards)
        if not cards:
            self.headline.setText(self.tr("No controller yet: plug one in, or add one below."))
        elif todo:
            self.headline.setText(
                self.tr("1 thing to finish on your controllers") if todo == 1
                else self.tr("{count} things to finish on your controllers").format(count=todo)
            )
        else:
            self.headline.setText(self.tr("Your controllers are ready."))
        if not cards:
            hint = QLabel(self.tr("Plug a controller in and it shows up here."))
            hint.setWordWrap(True)
            self._tiles.append(hint)
        self._tiles += [self._card(card) for card in cards]
        self._place_tiles()
        listed = {card.controller for card in cards}
        self.more_combo.clear()
        self.more_combo.addItems([name for name in self._controllers() if name not in listed])
        self.more_button.setEnabled(self.more_combo.count() > 0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._wanted_columns() != self.columns:
            self._place_tiles()

    def _wanted_columns(self) -> int:
        return 2 if self.width() >= TWO_COLUMNS_MIN_WIDTH and len(self._tiles) > 1 else 1

    def _place_tiles(self) -> None:
        """Cards two by two on a wide window, one per row on a narrow one."""
        grid = self._body_layout
        for tile in self._tiles:
            grid.removeWidget(tile)
        for row in range(grid.rowCount()):
            grid.setRowStretch(row, 0)
        self.columns = self._wanted_columns()
        for index, tile in enumerate(self._tiles):
            grid.addWidget(tile, index // self.columns, index % self.columns)
            tile.show()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1 if self.columns == 2 else 0)
        grid.setRowStretch((len(self._tiles) + self.columns - 1) // self.columns, 1)

    def card_controllers(self) -> list[str]:
        return [label.text() for label in self._body.findChildren(QLabel, "hubCardTitle") if label.isVisibleTo(self._body)]

    def _add_other(self) -> None:
        name = self.more_combo.currentText()
        if name:
            self._shown.add(name)
            self.refresh()

    def _card(self, card: hub.Card) -> QFrame:
        frame = QFrame()
        frame.setObjectName("hubCard")
        frame.setProperty("status", hub.TODO if card.todo else hub.OK)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 10, 14, 10)
        head = QHBoxLayout()
        title = QLabel(card.controller)
        title.setObjectName("hubCardTitle")
        head.addWidget(title)
        badge = QLabel(self.tr("● plugged in") if card.plugged else self.tr("not plugged in"))
        badge.setObjectName("hubBadge")
        badge.setProperty("plugged", card.plugged)
        head.addWidget(badge)
        head.addStretch(1)
        if card.controller != self.current:
            work = QPushButton(self.tr("Work on it"))
            work.setToolTip(self.tr("Make every tab of Controller work on this one."))
            work.clicked.connect(lambda _checked=False, name=card.controller: self.workOnRequested.emit(name))
            head.addWidget(work)
        layout.addLayout(head)
        translate = translator("ControllerHub")
        for facet in card.facets:
            row = QHBoxLayout()
            dot = QLabel(_GLYPHS[facet.state])
            dot.setObjectName("hubDot")
            dot.setProperty("status", facet.state)
            dot.setAlignment(Qt.AlignmentFlag.AlignTop)
            row.addWidget(dot)
            name = QLabel(facet.title(translate))
            name.setObjectName("hubFacet")
            name.setMinimumWidth(110)
            row.addWidget(name)
            text = QLabel(facet.text(translate))
            text.setWordWrap(True)
            row.addWidget(text, 1)
            button = QPushButton(facet.label(translate))
            button.setProperty("chip", True)
            button.clicked.connect(
                lambda _checked=False, c=card.controller, a=facet.action: self.actionRequested.emit(c, a)
            )
            row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            layout.addLayout(row)
        return frame

    def _restyle(self) -> None:
        from djmidi.gui import machine

        c = dict(theme.colors())
        card_bg, card_border = c["panel_bg"], c["panel_border"]
        if machine.plated_at(self):  # on the page's faceplate: each card a module engraved on the metal
            look = machine.look_colours()
            card_bg, card_border = "transparent", look["face_edge"]
            c.update(title=look["engrave"], text=look["engrave"])
        self.setStyleSheet(
            f"""
            QLabel#hubHeadline {{ font-size: 17px; font-weight: 600; color: {c["title"]}; }}
            QFrame#hubCard {{ background: {card_bg}; border: 1px solid {card_border}; border-radius: 10px; }}
            QFrame#hubCard[status="todo"] {{ border-left: 4px solid #f5a524; }}
            QFrame#hubCard[status="ok"] {{ border-left: 4px solid #30a46c; }}
            QFrame#hubCard QLabel {{ background: transparent; border: none; color: {c["text"]}; }}
            QFrame#hubCard QLabel#hubCardTitle {{ font-weight: 600; font-size: 14px; color: {c["title"]}; }}
            QFrame#hubCard QLabel#hubFacet {{ font-weight: 600; }}
            QFrame#hubCard QLabel#hubBadge {{ color: {c["hint_text"]}; }}
            QFrame#hubCard QLabel#hubBadge[plugged="true"] {{ color: #30a46c; }}
            QFrame#hubCard QLabel#hubDot {{ font-size: 15px; }}
            QFrame#hubCard QLabel#hubDot[status="todo"] {{ color: #f5a524; }}
            QFrame#hubCard QLabel#hubDot[status="ok"] {{ color: #30a46c; }}
            QFrame#hubCard QLabel#hubDot[status="optional"] {{ color: {c["hint_text"]}; }}
            """
        )


__all__ = ["ControllerHubView"]
