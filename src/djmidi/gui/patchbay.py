"""MIDI Routing as a patchbay (machines look): the ports a route reads on the left, the ports it plays to on
the right, a patch cable per route. Display and pick only: a click on a cable selects its route in the table;
routes are still made and changed with the panel's own buttons."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from djmidi.gui import machine

CABLES = ("#e5484d", "#f5c518", "#3e8ef7", "#35c46a", "#f08a24", "#b36bf2")  # a colour per cable, as on a real patchbay
ROW = 44  # height per jack: its name above it, the jack under it
MARGIN = 24
JACK = 7  # a jack's radius


@dataclass(frozen=True)
class Cable:
    source: str
    destination: str
    enabled: bool


class Patchbay(QWidget):
    """The routes as cables between jacks. `cableClicked(index)` = the route at that index in `set_routes`."""

    cableClicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cables: list[Cable] = []
        self.running = False
        self.selected = -1
        self.empty_text = ""
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(False)
        machine.follow_look(self, self.update)

    def set_routes(self, cables: list[Cable], running: bool, selected: int = -1) -> None:
        self.cables, self.running, self.selected = list(cables), running, selected
        self.updateGeometry()
        self.update()

    # --- geometry -------------------------------------------------------------------

    def _ports(self) -> tuple[list[str], list[str]]:
        sources: list[str] = []
        destinations: list[str] = []
        for cable in self.cables:
            if cable.source not in sources:
                sources.append(cable.source)
            if cable.destination not in destinations:
                destinations.append(cable.destination)
        return sources, destinations

    def sizeHint(self) -> QSize:
        sources, destinations = self._ports()
        rows = max(len(sources), len(destinations), 1)
        return QSize(360, rows * ROW + 2 * MARGIN)

    def minimumSizeHint(self) -> QSize:
        return QSize(200, self.sizeHint().height())

    def _jacks(self) -> tuple[dict[str, QPointF], dict[str, QPointF]]:
        sources, destinations = self._ports()
        width = self.width()
        left = MARGIN + JACK + 2
        right = width - MARGIN - JACK - 2
        top = MARGIN + ROW * 0.62
        return (
            {name: QPointF(left, top + index * ROW) for index, name in enumerate(sources)},
            {name: QPointF(right, top + index * ROW) for index, name in enumerate(destinations)},
        )

    def _path(self, start: QPointF, end: QPointF) -> QPainterPath:
        """A cable hanging a little between its two jacks."""
        path = QPainterPath(start)
        span = end.x() - start.x()
        sag = 18 + abs(end.y() - start.y()) * 0.15
        path.cubicTo(
            QPointF(start.x() + span * 0.35, start.y() + sag), QPointF(end.x() - span * 0.35, end.y() + sag), end
        )
        return path

    def cable_at(self, point: QPointF) -> int:
        """The cable nearest `point` (within a few pixels), else -1."""
        sources, destinations = self._jacks()
        best, found = 8.0, -1
        for index, cable in enumerate(self.cables):
            path = self._path(sources[cable.source], destinations[cable.destination])
            for step in range(41):
                near = path.pointAtPercent(step / 40)
                distance = ((near.x() - point.x()) ** 2 + (near.y() - point.y()) ** 2) ** 0.5
                if distance < best:
                    best, found = distance, index
        return found

    def mousePressEvent(self, event: QMouseEvent) -> None:
        index = self.cable_at(event.position())
        if index >= 0:
            self.selected = index
            self.update()
            self.cableClicked.emit(index)
        super().mousePressEvent(event)

    # --- painting -------------------------------------------------------------------

    def paintEvent(self, _event) -> None:
        c = machine.look_colours()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.cables:
            painter.setPen(QColor(c["engrave"]))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.empty_text)
            painter.end()
            return
        sources, destinations = self._jacks()
        font = QFont(self.font())
        font.setPointSizeF(max(8.0, font.pointSizeF() - 1))
        font.setBold(True)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        room = int(self.width() / 2 - MARGIN - 8)
        for names, align in ((sources, Qt.AlignmentFlag.AlignLeft), (destinations, Qt.AlignmentFlag.AlignRight)):
            for name, centre in names.items():
                self._jack(painter, centre, c)
                text = metrics.elidedText(name, Qt.TextElideMode.ElideMiddle, room)
                line = metrics.height()
                top = centre.y() - JACK - 4 - line  # its name above the jack: the cables never cross it
                box = (
                    QRectF(centre.x() - JACK - 2, top, room, line)
                    if align == Qt.AlignmentFlag.AlignLeft
                    else QRectF(centre.x() + JACK + 2 - room, top, room, line)
                )
                painter.setPen(QColor(c["engrave"]))
                painter.drawText(box, align | Qt.AlignmentFlag.AlignVCenter, text)
        for index, cable in enumerate(self.cables):
            path = self._path(sources[cable.source], destinations[cable.destination])
            colour = QColor(CABLES[index % len(CABLES)])
            if not cable.enabled:
                colour = QColor(c["screw"])
            width = 5.0 if index == self.selected else 3.5
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(0, 0, 0, 110), width + 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(path)  # its shadow
            pen = QPen(colour, width, Qt.PenStyle.SolidLine if cable.enabled else Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(path)
            for end in (sources[cable.source], destinations[cable.destination]):  # the plug in its jack
                painter.setPen(QPen(colour.darker(150), 1))
                painter.setBrush(colour)
                painter.drawEllipse(end, JACK - 2.5, JACK - 2.5)
        for cable in self.cables:  # a light by each output that plays
            end = destinations[cable.destination]
            machine.draw_led(painter, QPointF(end.x() + JACK + 9, end.y()), 3.5, QColor("#35e07a"),
                             self.running and cable.enabled)
        painter.end()

    def _jack(self, painter: QPainter, centre: QPointF, c: dict[str, str]) -> None:
        painter.setPen(QPen(QColor(c["face_edge"]), 1.5))
        painter.setBrush(QColor(c["screw"]))
        painter.drawEllipse(centre, JACK + 2, JACK + 2)
        painter.setBrush(QColor("#0b0d10"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(centre, JACK - 1.5, JACK - 1.5)
