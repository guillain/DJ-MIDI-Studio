"""Controller → Designer: draw a controller surface and give each control a
function, by drag and drop and a settings panel. The model is Qt-free
(`atelier/surface.py`); every change is saved at once in the workspace's
Controllers folder."""

from __future__ import annotations

import dataclasses
import json
import math
import shutil
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Callable
from functools import partial
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QMimeData,
    QObject,
    QPoint,
    QPointF,
    QRectF,
    QSettings,
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QDrag,
    QIcon,
    QKeySequence,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from djmidi import (
    audio_looper,
    catalog,
    file_locations,
    function_categories,
    function_names,
    looks,
    output_names,
    parser,
    sampler,
    sound_bank,
    step_sampler,
    user_paths,
)
from djmidi.atelier import (
    serato_export,
    surface_from_catalog,
    surface_from_serato,
    surface_from_set,
    surface_sheet,
    surface_templates,
)
from djmidi.atelier import surface as model
from djmidi.atelier.describe import controller_for_port
from djmidi.atelier.features import Feature, feature_for_message
from djmidi.gui import help_texts, simple_mode
from djmidi.gui import machine as hardware
from djmidi.gui.action_groups import FlowLayout, chip
from djmidi.gui.colour_names import LIT, colour_swatch, light_colour
from djmidi.gui.help_button import help_button
from djmidi.gui.icons import line_icon
from djmidi.gui.list_dialog import show_list
from djmidi.gui.pad_light import no_light
from djmidi.gui.theme import colors as theme_colors
from djmidi.gui.theme import signals as theme_signals
from djmidi.gui.translation import translator
from djmidi.i18n import QT_TRANSLATE_NOOP
from djmidi.tempo_source import IDLE_TEMPO, MAX_SET_BPM, MIN_SET_BPM

KIND_MIME = "application/x-djmidi-surface-kind"
MOVE_MIME = "application/x-djmidi-surface-move"
CELL = 72
ICON = 40  # a control's picture (drawn and dragged)
PALETTE_ICON = 24  # its picture in the palette
FLASH_MS = 700  # how long a touched control lights up
LIVE_SETS_SHOWN = 8  # recorded sets offered by From my live set
LEARNED_MS = 1500  # how long learned message fields stand out
GAP = 8
PRESS_PREVIEW_MS = 600  # a colour when pressed just picked: the real pad shows it this long
STEP = (CELL + GAP) // model.CELL_UNITS  # px per board unit: a matrix moves by 8 px
MARGIN = 12
HEADER = STEP * (model.EDGE_UNITS + model.TITLE_UNITS) - GAP  # a matrix's title bar: drag it to move the matrix
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.4, 3.0, 1.25  # the board's zoom
SIDE_WIDTH = 640  # the settings at first: two columns, the control | its light and sound (the DJ drags it)
SIDE_MINIMUM = 260  # narrower, the settings column scrolls on its own
MATRIX_SIZES = ((4, 2), (4, 4), (8, 2), (2, 2), (1, 4), (8, 1))  # offered by Add a matrix
_STATUS_COLOURS = {"ok": "#1f8a5b", "todo": "#b7791f", "blocking": "#c53030"}


def _shade(colour: QColor, factor: int) -> QColor:
    return colour.lighter(factor) if factor >= 100 else colour.darker(int(10000 / factor))


def draw_ring(painter: QPainter, rect: QRectF, leds: int, lit: int, colour: QColor) -> None:
    """A knob's ring of `leds` LEDs around its picture, from the lower left to the lower right as on the
    hardware, LED `lit` on (0 = all off)."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    centre, radius = rect.center(), min(rect.width(), rect.height()) / 2 + 3
    painter.setPen(Qt.PenStyle.NoPen)
    for led in range(1, leds + 1):
        angle = math.radians(225 - 270 * (led - 1) / max(leds - 1, 1))  # 7:30 round to 4:30, clockwise
        point = QPointF(centre.x() + radius * math.cos(angle), centre.y() - radius * math.sin(angle))
        painter.setBrush(colour if led == lit else QColor("#4a525e"))
        painter.drawEllipse(point, 2.2 if led == lit else 1.5, 2.2 if led == lit else 1.5)
    painter.restore()


def draw_glyph(painter: QPainter, kind: str, rect: QRectF, ink: QColor, fill: QColor | None) -> None:
    """The control's picture, drawn inside `rect`: a small hardware-like drawing (body, cap, ticks), in
    the control's colour when it has one."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = rect.center()
    r = min(rect.width(), rect.height()) / 2 - 2
    rim = QColor(ink)
    rim.setAlpha(200)
    accent = fill if fill is not None else QColor("#8fd3ff")

    def gradient(top: QColor, bottom: QColor, area: QRectF) -> QLinearGradient:
        shade = QLinearGradient(area.topLeft(), area.bottomLeft())
        shade.setColorAt(0, top)
        shade.setColorAt(1, bottom)
        return shade

    if kind == "pad":
        square = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
        lit = fill if fill is not None else QColor("#4a525e")
        painter.setPen(QPen(_shade(lit, 140), 1.5))
        painter.setBrush(gradient(_shade(lit, 135), _shade(lit, 80), square))
        painter.drawRoundedRect(square, r * 0.22, r * 0.22)
        painter.setPen(Qt.PenStyle.NoPen)
        shine = QColor(255, 255, 255, 45)
        painter.setBrush(shine)
        painter.drawRoundedRect(QRectF(square.left() + 3, square.top() + 3, square.width() - 6, square.height() * 0.4), 4, 4)
    elif kind == "button":
        painter.setPen(QPen(rim, 1.5))
        painter.setBrush(gradient(QColor("#59616d"), QColor("#2b3038"), rect))
        painter.drawEllipse(c, r * 0.85, r * 0.85)
        lit = fill if fill is not None else QColor("#6b7380")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(lit)
        painter.drawEllipse(c, r * 0.55, r * 0.55)
        painter.setBrush(QColor(255, 255, 255, 60))
        painter.drawEllipse(c + QPoint(-int(r * 0.15), -int(r * 0.2)), r * 0.22, r * 0.15)
    elif kind in ("knob", "encoder"):
        painter.setPen(QPen(rim, 1.2))
        for step in range(11):  # scale around the knob (an encoder turns endlessly: no scale ends)
            if kind == "knob" or step % 2 == 0:
                angle = math.radians(225 - step * 27)
                outer = QPointF(c.x() + math.cos(angle) * r, c.y() - math.sin(angle) * r)
                inner = QPointF(c.x() + math.cos(angle) * r * 0.82, c.y() - math.sin(angle) * r * 0.82)
                painter.drawLine(inner, outer)
        painter.setPen(QPen(QColor("#15181d"), 1))
        painter.setBrush(gradient(QColor("#6a7280"), QColor("#262a31"), rect))
        painter.drawEllipse(c, r * 0.68, r * 0.68)
        if kind == "encoder":
            painter.setPen(QPen(QColor("#9aa3af"), 1, Qt.PenStyle.DotLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(c, r * 0.55, r * 0.55)
        painter.setPen(QPen(accent, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        angle = math.radians(45)
        painter.drawLine(
            QPointF(c.x() + math.cos(angle) * r * 0.15, c.y() - math.sin(angle) * r * 0.15),
            QPointF(c.x() + math.cos(angle) * r * 0.6, c.y() - math.sin(angle) * r * 0.6),
        )
    elif kind in ("fader", "crossfader"):
        vertical = kind == "fader"
        length = (rect.height() if vertical else rect.width()) / 2 - 3
        slot = (
            QRectF(c.x() - 2.5, c.y() - length, 5, 2 * length)
            if vertical
            else QRectF(c.x() - length, c.y() - 2.5, 2 * length, 5)
        )
        painter.setPen(QPen(rim, 1))
        for step in range(9):
            at = -length + step * (2 * length / 8)
            if vertical:
                painter.drawLine(QPointF(c.x() - r * 0.55, c.y() + at), QPointF(c.x() - r * 0.35, c.y() + at))
            else:
                painter.drawLine(QPointF(c.x() + at, c.y() - r * 0.55), QPointF(c.x() + at, c.y() - r * 0.35))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#0e1013"))
        painter.drawRoundedRect(slot, 2.5, 2.5)
        cap = (
            QRectF(c.x() - r * 0.5, c.y() + length * 0.2 - r * 0.22, r, r * 0.44)
            if vertical
            else QRectF(c.x() - r * 0.22, c.y() - r * 0.5, r * 0.44, r)
        )
        painter.setPen(QPen(QColor("#15181d"), 1))
        painter.setBrush(gradient(QColor("#d6dbe2"), QColor("#7c8592"), cap))
        painter.drawRoundedRect(cap, 3, 3)
        painter.setPen(QPen(accent, 2))
        if vertical:
            painter.drawLine(QPointF(cap.left() + 2, cap.center().y()), QPointF(cap.right() - 2, cap.center().y()))
        else:
            painter.drawLine(QPointF(cap.center().x(), cap.top() + 2), QPointF(cap.center().x(), cap.bottom() - 2))
    elif kind == "jog":
        painter.setPen(QPen(rim, 1.5))
        painter.setBrush(gradient(QColor("#4c535e"), QColor("#1d2026"), rect))
        painter.drawEllipse(c, r, r)
        painter.setPen(QPen(QColor(255, 255, 255, 40), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for ring in (0.86, 0.74):
            painter.drawEllipse(c, r * ring, r * ring)
        painter.setPen(QPen(QColor("#8b95a3"), 1))
        for step in range(24):  # the grip around the platter
            angle = math.radians(step * 15)
            painter.drawLine(
                QPointF(c.x() + math.cos(angle) * r * 0.9, c.y() + math.sin(angle) * r * 0.9),
                QPointF(c.x() + math.cos(angle) * r * 0.98, c.y() + math.sin(angle) * r * 0.98),
            )
        painter.setPen(QPen(QColor("#15181d"), 1))
        painter.setBrush(gradient(QColor("#2a2f37"), QColor("#121418"), rect))
        painter.drawEllipse(c, r * 0.42, r * 0.42)
        painter.setPen(QPen(accent, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(c.x(), c.y() - r * 0.5), QPointF(c.x(), c.y() - r * 0.68))
    elif kind == "strip":
        length = rect.height() / 2 - 3
        strip = QRectF(c.x() - r * 0.28, c.y() - length, r * 0.56, 2 * length)
        painter.setPen(QPen(rim, 1.2))
        painter.setBrush(gradient(QColor("#2f343c"), QColor("#15181d"), strip))
        painter.drawRoundedRect(strip, r * 0.28, r * 0.28)
        painter.setPen(Qt.PenStyle.NoPen)
        for step in range(7):  # its row of lights, the lower ones lit
            led = QColor(accent) if step >= 4 else QColor("#3a404a")
            y = strip.top() + (step + 0.5) * strip.height() / 7
            painter.setBrush(led)
            painter.drawEllipse(QPointF(c.x(), y), r * 0.09, r * 0.09)
    elif kind == "switch":  # a slide switch with three set positions, its lever on the middle one
        slot = QRectF(c.x() - r * 0.7, c.y() - r * 0.22, r * 1.4, r * 0.44)
        painter.setPen(QPen(rim, 1))
        for step in (-1, 0, 1):
            x = c.x() + step * r * 0.55
            painter.drawLine(QPointF(x, slot.top() - r * 0.3), QPointF(x, slot.top() - r * 0.12))
        painter.setPen(QPen(rim, 1.2))
        painter.setBrush(QColor("#0e1013"))
        painter.drawRoundedRect(slot, r * 0.2, r * 0.2)
        lever = QRectF(c.x() - r * 0.2, c.y() - r * 0.32, r * 0.4, r * 0.64)
        painter.setPen(QPen(QColor("#15181d"), 1))
        painter.setBrush(gradient(QColor("#d6dbe2"), QColor("#7c8592"), lever))
        painter.drawRoundedRect(lever, 2, 2)
        painter.setPen(QPen(accent, 2))
        painter.drawLine(QPointF(c.x(), lever.top() + 2), QPointF(c.x(), lever.bottom() - 2))
    painter.restore()


def _app_settings() -> QSettings | None:
    """The real app's settings; None in tests and screenshot helpers."""
    if QCoreApplication.applicationName() != "DJ MIDI Studio":
        return None
    return QSettings("DJ MIDI Studio", "DJ MIDI Studio")


def _see_through(widget: QWidget) -> None:
    """A plain container shows its group box's colour: the theme paints every QWidget with the window's."""
    widget.setObjectName("seeThrough")  # styled by the settings box (SurfaceDesigner.settings_box)


def panel_fill(colour: str) -> QColor:
    """A matrix's background: its colour, dimmed so the controls stay readable."""
    base = QColor("#1d2128")
    if not colour:
        return base
    tint = QColor(colour)
    mix = 0.32
    return QColor(
        round(base.red() + (tint.red() - base.red()) * mix),
        round(base.green() + (tint.green() - base.green()) * mix),
        round(base.blue() + (tint.blue() - base.blue()) * mix),
    )


def function_text(function: model.Function, translate: Callable[[str], str]) -> str:
    """"Hot cue 2", "Loop roll · slot 1", "Play" (slot 0 of a slotless function unsaid)."""
    slot = str(function.slot) if function.slot or function.tag == "cue_point" else None
    return function_names.function_label(function.tag, slot, translate)


def kind_icon(kind: str, colour: str) -> QPixmap:
    pixmap = QPixmap(ICON * 2, ICON * 2)  # drawn at twice the size: sharp on a Retina screen
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    draw_glyph(painter, kind, QRectF(1, 1, ICON - 2, ICON - 2), QColor(colour), None)
    painter.end()
    return pixmap


_KEEP = "\x00keep"  # a sampler colour list's "As drawn on each pad": nothing changed

class _WholeFlow(QObject):
    """A form row holding a flow of buttons gets the height its wrapped rows need (a form gives its size
    hint, one row short when the buttons wrap): when it is resized and when its content changes (a button's
    text grew)."""

    def eventFilter(self, watched, event) -> bool:
        if event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest) and watched.hasHeightForWidth():
            watched.setMinimumHeight(watched.heightForWidth(watched.width()))
        return False


def _fit_wrapped(label: QWidget) -> None:
    """A wrapped hint (or a flow of chips) in a form gets the height it needs at its width now (a form row
    keeps the height of what it held before: the last line was cut)."""
    if label.width() > 0:
        label.setMinimumHeight(label.heightForWidth(label.width()))


class PaletteButton(QToolButton):
    """Drag it onto the surface, or click it to add one on the first free cell."""

    def __init__(self, kind: str, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.kind = kind
        self.setText(label)
        # the name beside a small picture: one short row, the board keeps the height (maintainer, 2027-01-02)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setIconSize(QSize(PALETTE_ICON, PALETTE_ICON))
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._press: QPoint | None = None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._press = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._press is not None and (event.position().toPoint() - self._press).manhattanLength() > 8:
            self._press = None
            self.setDown(False)
            mime = QMimeData()
            mime.setData(KIND_MIME, self.kind.encode())
            drag = QDrag(self)
            drag.setMimeData(mime)
            drag.setPixmap(self.icon().pixmap(ICON, ICON))
            drag.exec(Qt.DropAction.CopyAction)
            return
        super().mouseMoveEvent(event)


def _fit_lines(metrics, lines: list[str], width: int, most: int = 3) -> list[str]:
    """`lines` wrapped at whole words to `width`, at most `most` lines in all (the last line kept for the last
    entry: a pad's name); a word longer than the width is cut with "…", never in the middle without it."""
    keep_last = len(lines) > 1
    room = most - (1 if keep_last else 0)
    out: list[str] = []
    for words in (lines[0].split(" "),):
        current = ""
        for word in words:
            trial = f"{current} {word}".strip()
            if metrics.horizontalAdvance(trial) <= width - 2 or not current:  # a margin: elidedText measures a hair wider
                current = trial
            else:
                out.append(current)
                current = word
        out.append(current)
    if len(out) > room:
        out = out[: room - 1] + [" ".join(out[room - 1 :])]
    if keep_last:
        out.append(lines[-1])
    return [metrics.elidedText(line, Qt.TextElideMode.ElideRight, width) for line in out]


class SurfaceCanvas(QWidget):
    """The board: one or more matrices of cells. Drop a palette item on a free cell to add a control,
    drag a control to move it (to another matrix too; onto another control: they swap), drag a
    matrix by its title to place it, click to select a control or a matrix."""

    selectionChanged = Signal(object)  # SurfaceControl | None
    panelSelected = Signal(object)  # Panel | None
    changed = Signal()
    zoomChanged = Signal(float)
    played = Signal(object, int)  # play mode: (SurfaceControl, value 0-127)
    boardColourChanged = Signal(str)  # the board's colour (its skin), for the scroll area around it

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.surface = model.Surface("")
        hardware.follow_look(self, self._skin_shown)  # a skin's look changed (the theme, the DJ's own edited): redrawn
        self.layer = "normal"
        self.deck = 1
        # (channel, CC) -> LEDs of the ring recorded around that knob (Rings of LEDs…), set by the Designer
        self.rings: dict[tuple[int, int], int] = {}
        self.selected: model.SurfaceControl | None = None
        self.selected_panel: model.Panel | None = None
        self._drop_cell: tuple[str, int, int] | None = None
        self._press: tuple[QPoint, model.SurfaceControl] | None = None
        self._panel_drag: tuple[model.Panel, QPoint, tuple[int, int]] | None = None
        self.magnet = True  # a dragged matrix sticks to the others' edges
        self.flashing: model.SurfaceControl | None = None
        self.group: list[model.SurfaceControl] = []  # every selected control (several: edited together)
        self._band: tuple[QPointF, QPointF] | None = None  # from a free cell: a rectangle selecting controls
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.setInterval(FLASH_MS)
        self._flash_timer.timeout.connect(lambda: self.flash(None))
        self._tr = translator("SurfaceDesigner")
        self.zoom = 1.0
        # Play mode (Mix Together): a click presses a button, a drag turns a knob; nothing is edited.
        self.playing = False
        self.values: dict[int, int] = {}  # id(control) -> its last value, in play mode
        self.steps_now: dict[str, int] = {}  # matrix id -> the step a running sampler's light is on
        self._held: model.SurfaceControl | None = None
        self._turning: tuple[model.SurfaceControl, QPoint, int] | None = None
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def flash(self, control: model.SurfaceControl | None) -> None:
        """Light `control` up for a moment: the one the controller just touched."""
        self.flashing = control
        if control is not None:
            self._flash_timer.start()
        self.update()

    def set_surface(self, surface: model.Surface) -> None:
        self.surface = surface
        self.steps_now = {}
        self.select(None)
        self.refit()
        self._skin_shown()

    def palette_colours(self) -> dict[str, str]:
        """How this board is drawn: its surface's skin (`machine.skin_palette`)."""
        return hardware.skin_palette(self.surface.skin)

    def set_skin(self, skin: str) -> None:
        """Dress the board in a look (a faceplate per matrix, keys for controls); "" = the usual board."""
        if skin != self.surface.skin:
            self.surface.skin = skin
            self.changed.emit()
        self._skin_shown()

    def _skin_shown(self) -> None:
        self.boardColourChanged.emit(self.palette_colours()["board"])
        self.update()

    def set_zoom(self, zoom: float) -> float:
        """Shows the board bigger or smaller (1 = actual size); returns the zoom kept."""
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, zoom))
        self.refit()
        self.zoomChanged.emit(self.zoom)
        return self.zoom

    def zoom_in(self) -> float:
        return self.set_zoom(self.zoom * ZOOM_STEP)

    def zoom_out(self) -> float:
        return self.set_zoom(self.zoom / ZOOM_STEP)

    def fit_zoom(self, size: QSize) -> float:
        """The zoom that shows the whole board in `size` (a scroll area's viewport)."""
        board = self.board_size()
        if board.width() <= 0 or board.height() <= 0:
            return self.set_zoom(1.0)
        return self.set_zoom(min(size.width() / board.width(), size.height() / board.height()))

    def set_playing(self, on: bool) -> None:
        self.playing = on
        self.setAcceptDrops(not on)
        self.select(None)
        self.select_panel(None)

    def show_move(self, control: model.SurfaceControl, value: int) -> None:
        """A control played (here or by another DJ): it lights up, a knob shows where it is."""
        if control.event_type in (model.CC, model.PITCH_BEND):
            self.values[id(control)] = value
        self.flash(control)

    def _play_press(self, point: QPoint) -> None:
        found = self.hit(point)
        control = self.surface.at(found[1], found[2], found[0]) if found else None
        if control is None:
            return
        if control.event_type == model.NOTE:
            self._held = control
            self.show_move(control, 127)
            self.played.emit(control, 127)
        else:
            self._turning = (control, point, self.values.get(id(control), 0))

    def _play_drag(self, point: QPoint) -> None:
        if self._turning is None:
            return
        control, start, value = self._turning
        across = control.kind == "crossfader" or control.width > control.height
        moved = point.x() - start.x() if across else start.y() - point.y()  # up or right: more
        value = max(0, min(127, value + moved))
        if self.values.get(id(control)) != value:
            self.show_move(control, value)
            self.played.emit(control, value)

    def _play_release(self) -> None:
        held, self._held, self._turning = self._held, None, None
        if held is not None:
            self.played.emit(held, 0)

    def board(self, point) -> QPoint:
        """A point of the widget on the unzoomed board."""
        return QPointF(point.x() / self.zoom, point.y() / self.zoom).toPoint()

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:  # Ctrl + wheel (pinch on a trackpad)
            (self.zoom_in if event.angleDelta().y() > 0 else self.zoom_out)()
            event.accept()
            return
        super().wheelEvent(event)

    def refit(self) -> None:
        self.updateGeometry()
        self.resize(self.sizeHint())  # in a scroll area: a bigger board scrolls
        self.update()

    # geometry
    def panel_rect(self, panel: model.Panel) -> QRectF:
        return QRectF(MARGIN + panel.x * STEP, MARGIN + panel.y * STEP, panel.width * STEP, panel.height * STEP)

    def header_rect(self, panel: model.Panel) -> QRectF:
        rect = self.panel_rect(panel)
        return QRectF(rect.left(), rect.top(), rect.width(), HEADER)

    def cell_rect(self, column: int, row: int, panel: str | None = None) -> QRectF:
        rect = self.panel_rect(self.surface.panel(panel))
        return QRectF(
            rect.left() + GAP + column * (CELL + GAP), rect.top() + HEADER + GAP + row * (CELL + GAP), CELL, CELL
        )

    def control_rect(self, control: model.SurfaceControl) -> QRectF:
        first = self.cell_rect(control.column, control.row, control.panel)
        last = self.cell_rect(control.column + control.width - 1, control.row + control.height - 1, control.panel)
        return first.united(last)

    def board_size(self) -> QSize:
        """The unzoomed board: every matrix, with room to drag one further."""
        right = max((self.panel_rect(p).right() for p in self.surface.panels), default=0)
        bottom = max((self.panel_rect(p).bottom() for p in self.surface.panels), default=0)
        room = (CELL + GAP) * 2  # to drag a matrix further
        return QSize(int(right + MARGIN + room), int(bottom + MARGIN + room // 2))

    def sizeHint(self) -> QSize:
        board = self.board_size()
        return QSize(math.ceil(board.width() * self.zoom), math.ceil(board.height() * self.zoom))

    minimumSizeHint = sizeHint

    def hit(self, point: QPoint) -> tuple[str, int, int] | None:
        """(matrix id, column, row) of the cell under `point`."""
        for panel in reversed(self.surface.panels):
            rect = self.panel_rect(panel)
            column = int((point.x() - rect.left() - GAP) // (CELL + GAP))
            row = int((point.y() - rect.top() - HEADER - GAP) // (CELL + GAP))
            if self.surface.inside(column, row, panel.id) and self.cell_rect(column, row, panel.id).contains(point):
                return panel.id, column, row
        return None

    def cell_at(self, point: QPoint) -> tuple[int, int] | None:
        found = self.hit(point)
        return found[1:] if found else None

    def header_at(self, point: QPoint) -> model.Panel | None:
        return next((p for p in reversed(self.surface.panels) if self.header_rect(p).contains(point)), None)

    def overlaps(self, panel: model.Panel) -> bool:
        return bool(self.surface.covering(panel))

    def place_below(self, panel: model.Panel) -> None:
        """Puts a new matrix under the others."""
        panel.x, panel.y = 0, self.surface.bottom(without=panel)

    def select(self, control: model.SurfaceControl | None) -> None:
        self.selected = control
        self.group = [control] if control is not None else []
        if control is not None:
            self.selected_panel = None
            self.panelSelected.emit(None)
        self.selectionChanged.emit(control)
        self.update()

    def toggle(self, control: model.SurfaceControl) -> None:
        """⌘/Shift-click: add a control to the selection, or take it out (several pads edited at once)."""
        if control in self.group:
            self.group.remove(control)
        else:
            self.group.append(control)
        self.selected = control if control in self.group else (self.group[-1] if self.group else None)
        if self.selected is not None:
            self.selected_panel = None
            self.panelSelected.emit(None)
        self.selectionChanged.emit(self.selected)
        self.update()

    def select_many(self, controls: list[model.SurfaceControl]) -> None:
        """Select these controls together (a whole matrix's pads); the first one's settings are shown."""
        self.selected = controls[0] if controls else None
        self.group = list(controls)
        if controls:
            self.selected_panel = None
            self.panelSelected.emit(None)
        self.selectionChanged.emit(self.selected)
        self.update()

    def select_panel(self, panel: model.Panel | None) -> None:
        self.selected_panel = panel
        if panel is not None and self.selected is not None:
            self.selected = None
            self.group = []
            self.selectionChanged.emit(None)
        self.panelSelected.emit(panel)
        self.update()

    def add(self, kind: str, cell: tuple | None = None) -> model.SurfaceControl | None:
        """A new control at `cell` ((column, row) of the first matrix, or (matrix, column, row)), else at
        the first place it fits."""
        if cell is None:
            width, height = model.SPANS.get(kind, (1, 1))
            place = self.surface.first_fit(width, height) or self.surface.first_fit(1, 1)
            if place is None:
                return None
            panel_id, column, row = place
        elif len(cell) == 2:
            panel_id, (column, row) = self.surface.panels[0].id, cell
        else:
            panel_id, column, row = cell
        try:
            control = self.surface.add(kind, column, row, translate=translator("Surface"), panel=panel_id)
        except ValueError:
            return None
        self.changed.emit()
        self.select(control)
        return control

    # painting
    def paintEvent(self, _event) -> None:
        c = theme_colors()
        skin = self.palette_colours()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(skin["board"]))
        painter.scale(self.zoom, self.zoom)
        conflicts = {id(x) for x in self.surface.conflicts()}
        ink = QColor(skin["ink"])
        font = painter.font()
        for index, panel in enumerate(self.surface.panels):
            frame = self.panel_rect(panel)
            if "plate" in skin:  # a faceplate, tinted by the matrix's colour
                plate = dict(skin)
                if panel.colour:
                    tint = QColor(panel.colour).name()
                    plate["face_top"] = looks.mix(skin["face_top"], tint, 0.22)
                    plate["face_bottom"] = looks.mix(skin["face_bottom"], tint, 0.22)
                hardware.paint_plate(painter, frame, plate, True)
                if panel is self.selected_panel:
                    painter.setPen(QPen(QColor(c["accent"]), 2))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRoundedRect(frame, 10, 10)
            else:
                painter.setPen(QPen(QColor(c["accent"]) if panel is self.selected_panel else QColor(skin["edge"]), 1.5))
                painter.setBrush(panel_fill(panel.colour))
                painter.drawRoundedRect(frame, 10, 10)
            font.setPointSizeF(9)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor(skin["header"]))
            title = panel.name or self._tr("Matrix {number}").format(number=index + 1)
            room = self.header_rect(panel).adjusted(10, 0, -10, 0)
            text = f"⠿ {title} · {panel.columns}×{panel.rows}"
            metrics = painter.fontMetrics()
            if metrics.horizontalAdvance(text) > room.width():  # a narrow matrix: its name only, cut short
                text = metrics.elidedText(f"⠿ {title}", Qt.TextElideMode.ElideRight, int(room.width()))
            painter.drawText(room, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
            font.setBold(False)
            painter.setFont(font)
            for row in range(panel.rows):
                for column in range(panel.columns):
                    if self.surface.at(column, row, panel.id) is not None:
                        continue
                    pen = QPen(
                        QColor(c["accent"]) if self._drop_cell == (panel.id, column, row) else QColor(skin["cell"]), 1.5
                    )
                    pen.setStyle(Qt.PenStyle.DashLine)
                    painter.setPen(pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRoundedRect(self.cell_rect(column, row, panel.id), 8, 8)
        for control in self.surface.controls:
            rect = self.control_rect(control)
            painter.setPen(QPen(QColor(skin["control_edge"]), 1))
            key = QLinearGradient(0, rect.top(), 0, rect.bottom())  # a key: lit from above in a skin
            key.setColorAt(0, QColor(skin["control"]))
            key.setColorAt(1, QColor(skin["control_bottom"]))
            painter.setBrush(key)
            painter.drawRoundedRect(rect, 8, 8)
            if control is self.flashing:
                glow = QColor(c["accent"])
                glow.setAlpha(110)
                painter.setBrush(glow)
                painter.drawRoundedRect(rect, 8, 8)
            fill = QColor(control.colour) if control.colour else None
            if control is self.flashing and control.pressed_colour:
                fill = QColor(control.pressed_colour)  # touched on the controller: its colour when pressed, as the real pad
            draw_glyph(painter, control.kind, rect.adjusted(20, 6, -20, -36), ink, fill)
            leds = self.rings.get((control.channel, control.number)) if control.turns_sounds else None
            if leds and control.ring_led is not None:
                draw_ring(painter, rect.adjusted(20, 6, -20, -36), leds, control.ring_led, QColor(c["accent"]))
            function = control.function(self.layer, self.deck)
            text = function_text(function, self._tr) if function else control.name
            elsewhere = None if function else next(
                ((deck, f) for deck in model.DECKS if (f := control.function(self.layer, deck)) is not None), None
            )
            if elsewhere is not None:  # it plays another deck (one deck per column): said, not hidden
                text = self._tr(QT_TRANSLATE_NOOP("SurfaceDesigner", "Deck {deck} · {function}")).format(
                    deck=elsewhere[0], function=function_text(elsewhere[1], self._tr)
                )
            lines: list[str] = []  # what it does to the sounds and to which pad: one line each, never cut mid-word
            if control.sound is not None:
                text = f"♪ {control.sound.name}"
            elif control.sound_knob is not None and (control.turns_sounds or control.presses_sounds):
                jobs = model.KNOB_JOBS if control.turns_sounds else model.PRESS_JOBS
                job = translator("Surface")(jobs.get(control.sound_knob.job, ""))
                lines = [f"♪\u00a0{job}"] + ([control.sound_knob.pad] if control.sound_knob.pad else [])  # ♪ kept with its word
            painter.setPen(ink if function or elsewhere or control.sound is not None or control.sound_knob is not None else QColor(skin["muted_ink"]))
            font.setPointSizeF(8)
            painter.setFont(font)
            box = QRectF(rect.left() + 2, rect.bottom() - 36, rect.width() - 4, 35)
            if lines:
                size = 8.0
                while size > 6.5 and any("…" in line for line in _fit_lines(painter.fontMetrics(), lines, int(box.width()))):
                    size -= 0.5  # a long word (German), or too many lines: smaller rather than cut
                    font.setPointSizeF(size)
                    painter.setFont(font)
                if any("…" in line for line in _fit_lines(painter.fontMetrics(), lines, int(box.width()))):
                    lines[0] = lines[0].removeprefix("♪\u00a0")  # still too wide: the words matter more than the ♪
                text = "\n".join(_fit_lines(painter.fontMetrics(), lines, int(box.width())))
                painter.drawText(box, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, text)
            else:
                painter.drawText(
                    box, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap, text
                )
            if self.playing and id(control) in self.values:  # where the knob or fader is
                bar = QRectF(rect.left() + 8, rect.bottom() - 5, rect.width() - 16, 3)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(skin["edge"]))
                painter.drawRect(bar)
                painter.setBrush(QColor(c["accent"]))
                painter.drawRect(QRectF(bar.left(), bar.top(), bar.width() * self.values[id(control)] / 127, bar.height()))
            if control.uses:
                font.setPointSizeF(7.5)
                painter.setFont(font)
                painter.setPen(QColor(c["accent"]))
                painter.drawText(
                    QRectF(rect.left() + 4, rect.top() + 2, rect.width() - 8, 14),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
                    f"×{control.uses}",
                )
            if id(control) in conflicts:
                painter.setPen(QPen(QColor(_STATUS_COLOURS["blocking"]), 3))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 7, 7)
            if control is self.selected or control in self.group:
                path = QPainterPath()
                path.addRoundedRect(rect.adjusted(-3, -3, 3, 3), 10, 10)
                painter.setPen(QPen(QColor(c["accent"]), 2.5))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)
        self._paint_samplers(painter)
        if self._band is not None:  # a rectangle being drawn to select several controls
            band = QColor(c["accent"])
            painter.setPen(QPen(band, 1.5, Qt.PenStyle.DashLine))
            band.setAlpha(40)
            painter.setBrush(band)
            painter.drawRect(QRectF(*self._band).normalized())
        painter.end()

    def _paint_samplers(self, painter: QPainter) -> None:
        """A sampler's steps switched on (a dot and a frame) and the step its light is on (a band)."""
        for panel in self.surface.panels:
            grid = panel.sampler
            if grid is None:
                continue
            step = self.steps_now.get(panel.id)
            if step is not None:
                band = QColor("#ffffff")
                band.setAlpha(55)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(band)
                for lane in range(step_sampler.lane_count(panel)):
                    painter.drawRoundedRect(self.cell_rect(*step_sampler.cell(panel, lane, step), panel.id), 8, 8)
            for column, row in grid.on:
                if column >= panel.columns or row >= panel.rows:
                    continue
                rect = self.cell_rect(column, row, panel.id)
                control = self.surface.at(column, row, panel.id)
                colour = QColor(control.colour) if control is not None and control.colour else QColor("#3ddc84")
                muted = step_sampler.lane_and_step(panel, column, row)[0] in grid.muted
                if muted:
                    colour.setAlpha(110)  # a muted lane: its steps kept, faded and dashed
                painter.setPen(QPen(colour, 3, Qt.PenStyle.DashLine if muted else Qt.PenStyle.SolidLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rect.adjusted(3, 3, -3, -3), 7, 7)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(colour)
                size = 15 if (column, row) in grid.accents else 9  # an accent: a bigger dot
                painter.drawEllipse(QRectF(rect.left() + 8, rect.top() + 8, size, size))

    # mouse
    def mousePressEvent(self, event: QMouseEvent) -> None:
        point = self.board(event.position())
        if self.playing:
            self._play_press(point)
            return
        panel = self.header_at(point)
        if panel is not None:
            self._panel_drag = (panel, point, (panel.x, panel.y))
            self.select_panel(panel)
            return
        found = self.hit(point)
        control = self.surface.at(found[1], found[2], found[0]) if found else None
        adding = event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        if control is not None and adding:
            self.toggle(control)  # ⌘ or Shift: several pads at once
            return
        self._press = (point, control) if control else None
        if control is None:
            self._band = (QPointF(point), QPointF(point))  # a drag from here selects what it covers
        if control is None and found is not None:
            self.select_panel(self.surface.panel(found[0]))
            return
        self.select(control)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        point = self.board(event.position())
        if self.playing:
            self._play_drag(point)
            return
        if self._panel_drag is not None:
            panel, start, (x, y) = self._panel_drag
            delta = point - start
            target = (max(0, x + round(delta.x() / STEP)), max(0, y + round(delta.y() / STEP)))
            panel.x, panel.y = self.surface.snap(panel, *target) if self.magnet else target
            self.refit()
            return
        if self._band is not None:
            self._band = (self._band[0], QPointF(point))
            self.update()
            return
        if self._press is None:
            return
        start, control = self._press
        if (point - start).manhattanLength() < 8:
            return
        self._press = None
        mime = QMimeData()
        mime.setData(MOVE_MIME, str(self.surface.controls.index(control)).encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.MoveAction)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._press = None
        if self._band is not None:
            start, end = self._band
            self._band = None
            area = QRectF(start, end).normalized().adjusted(-1, -1, 1, 1)  # a flat drag still covers its row
            if area.width() > 8 or area.height() > 8:
                covered = [c for c in self.surface.controls if self.control_rect(c).intersects(area)]
                if covered:
                    self.select_many(covered)
            self.update()
        if self.playing:
            self._play_release()
            return
        if self._panel_drag is not None:
            panel, _start, (x, y) = self._panel_drag
            self._panel_drag = None
            self.surface.make_room(panel)  # the matrices it lands on move down
            if (panel.x, panel.y) != (x, y):
                self.changed.emit()
            self.refit()

    def move_panel(self, panel: model.Panel, x: int, y: int) -> list[model.Panel]:
        """Places a matrix at (`x`, `y`) units (onto the others' edges with the magnet); the matrices
        it lands on move down to make room. Returns those."""
        target = (max(0, x), max(0, y))
        panel.x, panel.y = self.surface.snap(panel, *target) if self.magnet else target
        moved = self.surface.make_room(panel)
        self.changed.emit()
        self.refit()
        return moved

    def keyPressEvent(self, event) -> None:
        if event.matches(QKeySequence.StandardKey.SelectAll) and not self.playing:
            panel = self.selected.panel if self.selected is not None else (self.selected_panel.id if self.selected_panel else None)
            controls = self.surface.controls_of(panel) if panel is not None else list(self.surface.controls)
            if controls:
                self.select_many(controls)  # ⌘A: the whole matrix (or the whole surface)
            return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.selected is not None and not self.playing:
            for control in self.group if len(self.group) > 1 else [self.selected]:  # every selected control
                self.surface.remove(control)
            self.changed.emit()
            self.select(None)
            return
        super().keyPressEvent(event)

    # drag and drop
    @staticmethod
    def audio_files_of(mime: QMimeData) -> list[str]:
        """Every audio file a drag carries, by name (several sounds dropped on a matrix)."""
        if not mime.hasUrls():
            return []
        files = [u.toLocalFile() for u in mime.urls() if u.isLocalFile() and sampler.is_audio_file(u.toLocalFile())]
        return sorted(files, key=lambda path: Path(path).name.casefold())

    @staticmethod
    def sample_sounds_of(mime: QMimeData) -> dict[str, sampler.PadSound]:
        """How the sample library says each dragged sample plays (mode, volume, trim), by file."""
        if not mime.hasFormat(sampler.SAMPLE_MIME):
            return {}
        try:
            items = json.loads(bytes(mime.data(sampler.SAMPLE_MIME)).decode())
        except (ValueError, UnicodeDecodeError):
            return {}
        sounds = (sampler.PadSound.from_dict(item) for item in items) if isinstance(items, list) else ()
        return {sound.path: sound for sound in sounds if sound is not None}

    def _sound_for(self, path: str, previous: sampler.PadSound | None, control: model.SurfaceControl, given: sampler.PadSound | None) -> sampler.PadSound:
        """What a pad plays once `path` is dropped on it. A sample from the library brings its own mode, volume
        and trim; a plain file keeps the pad's mode and volume (its press mode when a pressed colour was set first)."""
        outputs = previous.outputs if previous else None
        if given is not None:
            return dataclasses.replace(given, outputs=outputs)
        mode = previous.mode if previous else control.press_mode if control.pressed_colour else sampler.ONE_SHOT
        return sampler.PadSound(path, mode, previous.volume if previous else sampler.DEFAULT_VOLUME, outputs)

    def drop_sounds(self, paths: list[str], target: tuple[str, int, int], given: dict[str, sampler.PadSound] | None = None) -> list[model.SurfaceControl]:
        """Several sound files: one per pad, from `target` along the matrix's rows (free cells get a new
        pad, knobs and faders are skipped). The pads that got one; files past the matrix's end are left."""
        panel_id, column, row = target
        panel = self.surface.panel(panel_id)
        if panel is None:
            return []
        cells = [(c, r) for r in range(panel.rows) for c in range(panel.columns)]
        filled: list[model.SurfaceControl] = []
        files = iter(paths)
        path = next(files, None)
        for cell_column, cell_row in cells[cells.index((column, row)) if (column, row) in cells else 0 :]:
            if path is None:
                break
            control = self.surface.at(cell_column, cell_row, panel_id)
            if control is None:
                control = self.surface.add("pad", cell_column, cell_row, translate=translator("Surface"), panel=panel_id)
            elif not control.lit or control in filled:
                continue  # a knob, or the other cells of a bigger pad
            control.sound = self._sound_for(path, control.sound, control, (given or {}).get(path))
            control.press_mode = control.sound.mode
            filled.append(control)
            path = next(files, None)
        if filled:
            self.changed.emit()
            self.select_many(filled)
        return filled

    @staticmethod
    def audio_file_of(mime: QMimeData) -> str | None:
        """The first audio file a drag carries (a sound dropped on a pad), else None."""
        if not mime.hasUrls():
            return None
        return next((u.toLocalFile() for u in mime.urls() if u.isLocalFile() and sampler.is_audio_file(u.toLocalFile())), None)

    def _accepts(self, mime: QMimeData) -> bool:
        return mime.hasFormat(KIND_MIME) or mime.hasFormat(MOVE_MIME) or self.audio_file_of(mime) is not None

    def dragEnterEvent(self, event) -> None:
        if self._accepts(event.mimeData()):
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        cell = self.hit(self.board(event.position()))
        if cell != self._drop_cell:
            self._drop_cell = cell
            self.update()
        if cell is not None and self._accepts(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, _event) -> None:
        self._drop_cell = None
        self.update()

    def dropEvent(self, event) -> None:
        self._drop_cell = None
        cell = self.hit(self.board(event.position()))
        mime = event.mimeData()
        if cell is None:
            return
        given = self.sample_sounds_of(mime)
        if len(files := self.audio_files_of(mime)) > 1:
            if self.drop_sounds(files, cell, given):
                event.acceptProposedAction()
        elif (file := self.audio_file_of(mime)) is not None:
            if self.drop_sound(file, cell, given.get(file)) is not None:
                event.acceptProposedAction()
        elif mime.hasFormat(KIND_MIME):
            if self.add(bytes(mime.data(KIND_MIME)).decode(), cell) is not None:
                event.acceptProposedAction()
        elif mime.hasFormat(MOVE_MIME):
            index = int(bytes(mime.data(MOVE_MIME)).decode())
            if 0 <= index < len(self.surface.controls):
                self.drop_move(self.surface.controls[index], cell)
            event.acceptProposedAction()
        self.update()

    def drop_sound(
        self, path: str, target: tuple[str, int, int], given: sampler.PadSound | None = None
    ) -> model.SurfaceControl | None:
        """A sound file dropped on a cell: a pad or button there plays it from now on; on a free cell
        a new pad is made for it."""
        panel_id, column, row = target
        control = self.surface.at(column, row, panel_id)
        if control is None:
            control = self.add("pad", target)
        if control is None or not control.lit:
            return None
        # a plain file takes the pad's press mode when a pressed colour was set up first (one mode for both), else
        # once; a sample from the library brings its own mode, volume and trim
        control.sound = self._sound_for(path, control.sound, control, given)
        control.press_mode = control.sound.mode
        self.changed.emit()
        self.select(control)
        return control

    def drop_move(self, control: model.SurfaceControl, target: tuple[str, int, int]) -> None:
        panel_id, column, row = target
        if (control.panel, control.column, control.row) == target:
            return
        if self.surface.move(control, column, row, panel_id):
            self.changed.emit()
        self.select(control)


class FullScreenBoard(QWidget):
    """The window a board goes to in full screen; Esc or closing it calls `leave` (which brings the
    board back and closes this window)."""

    def __init__(self, title: str, leave: Callable[[], None]) -> None:
        super().__init__(None, Qt.WindowType.Window)
        self._leave = leave
        self.leaving = False
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._leave()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        if not self.leaving:
            QTimer.singleShot(0, self._leave)
        super().closeEvent(event)


class SurfaceDesigner(QWidget):
    """The Designer page: palette | surface | settings of the selected control."""

    playTogetherRequested = Signal(str)  # a surface's name: play it with other DJs in Mix Together
    coloursRequested = Signal(str)  # a controller: open its colour chart
    surfaceChanged = Signal()  # anything edited or switched: pad sounds are read again

    def __init__(
        self,
        directory: Callable[[], Path] | None = None,
        parent: QWidget | None = None,
        logs: Callable[[], Path] | None = None,
    ) -> None:
        super().__init__(parent)
        self._directory = directory or user_paths.controllers_dir
        self._logs = logs or (lambda: user_paths.subfolder(user_paths.LOGS))
        self._loading = False
        self._analyses: dict[Path, object] = {}
        # Opens the MIDI inputs (MainWindow: the Live Monitor); True when one is open.
        self.listen: Callable[[], bool] = lambda: False
        # Lights a control on the real controller and the virtual ones (MainWindow: gui/pad_light.PadLighter).
        self.light_pad: Callable[..., bool] = no_light
        # How many outputs the pads' sound card has (MainWindow: the one chosen in Preferences → Sound).
        self.output_channels: Callable[[], int] = lambda: 2
        self.output_device: Callable[[], str] = lambda: ""  # the pads' sound card (names its pairs)
        self.scene_names: Callable[[], list[str]] = list  # the app's scenes (each can have its own sounds)
        # Plays a press of a control as if it came from the controller (MainWindow: its pad sounds and lights):
        # (event type, channel, number, value, controller or None).
        self.try_press: Callable[[str, int, int, int, str | None], None] | None = None
        # The sample library (MainWindow: the Samples page): its samples, listening to one, and going to its page.
        self.sample_library: Callable[[], list] = list
        self.audition_sample: Callable[[object], None] | None = None
        self.stop_audition: Callable[[], None] | None = None
        self.open_samples: Callable[[], None] | None = None
        self.sample_at: Callable[[str], object | None] = lambda _path: None  # the library's sample for a file
        self.loop_saved: Callable[[str], object] = lambda _path: None  # a loop saved as a file: into the library
        self._loop_saved = ""  # the sentence saying where the loop was saved
        self.step_sampler = None  # plays the matrices set as samplers (MainWindow: gui/step_sampler_runner)

        # top bar: which surface, layer, deck
        self.surface_combo = QComboBox()
        self.surface_combo.setMinimumContentsLength(20)  # a controller's whole name (Behringer CMD LC-1)
        self.surface_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.surface_combo.activated.connect(lambda index: self._open(index))
        # Golden rule: one box for the surface, not its name twice. Pick a
        # surface in the list, or type over its name to rename it.
        self.surface_combo.setEditable(True)
        self.surface_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.name_edit = self.surface_combo.lineEdit()
        self.name_edit.setPlaceholderText(self.tr("Name of this surface"))
        self.surface_combo.setToolTip(self.tr("Pick a surface, or type over its name to rename it."))
        self.name_edit.editingFinished.connect(self._rename)
        self.new_button = chip(QPushButton(self.tr("New surface")), "add")
        self.new_button.setToolTip(self.tr("A blank surface, or a ready-made layout to start from"))
        self.new_menu = QMenu(self.new_button)
        self.new_menu.addAction(self.tr("Blank surface")).triggered.connect(lambda _checked=False: self.new_surface())
        self.new_menu.addSection(self.tr("Templates"))
        template_tr = translator("SurfaceTemplates")
        for key, template in surface_templates.SURFACES.items():
            action = self.new_menu.addAction(template_tr(template.name))
            action.setToolTip(template_tr(template.description))
            action.setStatusTip(template_tr(template.description))
            action.triggered.connect(lambda _checked=False, k=key: self.new_surface(k))
        self.catalog_menu = self.new_menu.addMenu(self.tr("A controller of the catalog"))
        self.catalog_menu.setToolTip(
            self.tr("Every control of a supported controller with the exact message it sends: give each one its function")
        )
        self.catalog_menu.aboutToShow.connect(self._fill_catalog_menu)
        self.new_menu.setToolTipsVisible(True)
        self.new_button.setMenu(self.new_menu)
        self.live_button = chip(QPushButton(self.tr("From my live set")), "auto")
        self.live_button.setToolTip(
            self.tr("A new surface with the controls you really used in a recorded live set, most used first")
        )
        self.live_menu = QMenu(self.live_button)
        self.live_menu.aboutToShow.connect(self._fill_live_menu)
        self.live_button.setMenu(self.live_menu)
        self.serato_import_button = chip(QPushButton(self.tr("From a Serato mapping…")), "import")
        self.serato_import_button.setToolTip(
            self.tr("A new surface from a Serato MIDI mapping file: each control with its message and functions")
        )
        self.serato_import_button.clicked.connect(lambda: self.from_serato_mapping())
        self.serato_button = chip(QPushButton(self.tr("Export for Serato…")), "export")
        self.serato_button.setToolTip(
            self.tr("Save this surface as a Serato DJ Pro MIDI mapping file, with a report of what went in")
        )
        self.serato_button.clicked.connect(lambda: self.export_to_serato())
        self.surface_menu_button = chip(QPushButton(self.tr("This surface")), "edit")
        self.surface_menu_button.setToolTip(self.tr("Duplicate or delete the surface you see, or play it with other DJs"))
        self.surface_menu = QMenu(self.surface_menu_button)
        self.surface_menu.addAction(self.tr("Duplicate this surface")).triggered.connect(
            lambda _checked=False: self.duplicate_surface()
        )
        self.surface_menu.addAction(self.tr("Delete this surface…")).triggered.connect(
            lambda _checked=False: self.delete_surface()
        )
        self.add_missing_action = self.surface_menu.addAction(self.tr("Add the {count} controls it lacks").format(count=0))
        self.add_missing_action.triggered.connect(lambda _checked=False: self.add_missing_controls())
        self.add_missing_action.setVisible(False)
        self._lacking: model.Surface | None = None
        self.surface_menu.addSeparator()
        self.surface_menu.addAction(self.tr("Play it with other DJs (Mix Together)")).triggered.connect(
            lambda _checked=False: self.play_together()
        )
        self.surface_menu_button.setMenu(self.surface_menu)
        self.matrix_button = chip(QPushButton(self.tr("Add a matrix")), "add")
        self.matrix_button.setToolTip(
            self.tr("Another grid of cells, of any size, that you place where you want on the board")
        )
        self.matrix_menu = QMenu(self.matrix_button)
        for columns, rows in MATRIX_SIZES:
            action = self.matrix_menu.addAction(self.tr("{columns} × {rows}").format(columns=columns, rows=rows))
            action.triggered.connect(lambda _checked=False, c=columns, r=rows: self.add_matrix(c, r))
        self.matrix_menu.addAction(self.tr("Custom size…")).triggered.connect(lambda _checked=False: self.add_custom_matrix())
        self.matrix_menu.addSection(self.tr("Filled matrices"))
        for key, matrix in surface_templates.MATRICES.items():
            label = template_tr(matrix.name).replace(" {deck}", "").replace("{deck}", "")
            text = self.tr("{name} · {columns} × {rows}").format(name=label, columns=matrix.columns, rows=matrix.rows)
            action = self.matrix_menu.addAction(text)
            if matrix.per_deck:
                action.setToolTip(self.tr("Its functions go on the deck shown at the top"))
            action.triggered.connect(lambda _checked=False, k=key: self.add_template_matrix(k))
        self.matrix_menu.setToolTipsVisible(True)
        self.matrix_button.setMenu(self.matrix_menu)
        self.sheet_button = chip(QPushButton(self.tr("Cheat sheet")), "list")
        self.sheet_button.setToolTip(self.tr("A printable page of this surface: each control with its function per deck"))
        self.sheet_button.clicked.connect(lambda: self.make_cheat_sheet())
        # Opens a page in the browser (tests replace it).
        self.open_url: Callable[[QUrl], object] = QDesktopServices.openUrl
        self.layer_group = QButtonGroup(self)
        layer_row = QHBoxLayout()
        for index, label in enumerate((self.tr("Normal"), self.tr("SHIFT"))):
            pill = QPushButton(label)
            pill.setCheckable(True)
            pill.setObjectName("studioMode")
            pill.setToolTip(self.tr("The layer whose functions you see and set"))
            self.layer_group.addButton(pill, index)
            layer_row.addWidget(pill)
        self.layer_group.button(0).setChecked(True)
        self.layer_group.idClicked.connect(self._on_layer)
        self.deck_combo = QComboBox()
        for deck in model.DECKS:
            self.deck_combo.addItem(self.tr("Deck {deck}").format(deck=deck), deck)
        self.deck_combo.currentIndexChanged.connect(self._on_deck)

        top = FlowLayout()
        top.addWidget(QLabel(self.tr("Surface")))
        top.addWidget(self.surface_combo)
        top.addWidget(self.new_button)
        top.addWidget(self.surface_menu_button)
        top.addWidget(self.matrix_button)
        top.addWidget(self.live_button)
        top.addWidget(self.serato_import_button)
        top.addWidget(self.serato_button)
        top.addWidget(self.sheet_button)
        layers = QWidget()
        layers.setLayout(layer_row)
        layer_row.setContentsMargins(0, 0, 0, 0)
        top.addWidget(layers)
        top.addWidget(self.deck_combo)
        # pad sounds per scene: the set shown and edited; a scene without its own set plays the default one
        self.sound_scene_combo = QComboBox()
        self.sound_scene_combo.setToolTip(
            self.tr("The scene whose pad sounds you see and set. A scene plays the sounds of Every scene until you "
                    "change one of its pads here.")
        )
        self.sound_scene_combo.currentIndexChanged.connect(lambda _index: self._on_sound_scene())
        self.sound_scene_default = QPushButton(self.tr("Use the sounds of Every scene"))
        self.sound_scene_default.setToolTip(self.tr("This scene forgets its own sounds and plays those of Every scene"))
        self.sound_scene_default.clicked.connect(self._follow_default_sounds)
        self.sound_scene_default.hide()
        top.addWidget(QLabel(self.tr("Sounds of:")))
        top.addWidget(self.sound_scene_combo)
        top.addWidget(self.sound_scene_default)
        top.addWidget(help_button(self, *help_texts.SURFACE_DESIGNER))

        # palette
        palette_box = QGroupBox(self.tr("Drag onto the surface"))
        palette_layout = FlowLayout(palette_box)
        self.palette_buttons: list[PaletteButton] = []
        kind_tr = translator("Surface")
        for kind, (label, _type) in model.KINDS.items():
            button = PaletteButton(kind, kind_tr(label))
            button.setToolTip(self.tr("Drag onto a free cell, or click to add one"))
            button.clicked.connect(lambda _checked=False, k=kind: self.canvas.add(k))
            self.palette_buttons.append(button)
            palette_layout.addWidget(button)

        # surface
        self.canvas = SurfaceCanvas()
        self.canvas.selectionChanged.connect(self._show_control)
        self.canvas.changed.connect(self._on_changed)
        self.canvas_scroll = canvas_scroll = QScrollArea()
        canvas_scroll.setWidget(self.canvas)
        canvas_scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        canvas_scroll.setMinimumHeight(200)
        canvas_scroll.viewport().setStyleSheet("background: #161a20;")  # the board's colour around it when zoomed out
        self.canvas.boardColourChanged.connect(lambda colour: canvas_scroll.viewport().setStyleSheet(f"background: {colour};"))
        # zoom and full screen
        self.zoom_out_button = QToolButton()
        self.zoom_out_button.setText("−")
        self.zoom_out_button.setToolTip(self.tr("Zoom out (Ctrl + wheel)"))
        self.zoom_out_button.clicked.connect(lambda: self.canvas.zoom_out())
        self.zoom_label = QLabel("100 %")
        self.zoom_label.setToolTip(self.tr("Size of the board"))
        self.zoom_in_button = QToolButton()
        self.zoom_in_button.setText("+")
        self.zoom_in_button.setToolTip(self.tr("Zoom in (Ctrl + wheel)"))
        self.zoom_in_button.clicked.connect(lambda: self.canvas.zoom_in())
        self.fit_button = QToolButton()
        self.fit_button.setText(self.tr("Fit"))
        self.fit_button.setToolTip(self.tr("The whole board in view"))
        self.fit_button.clicked.connect(lambda: self.fit_board())
        self.actual_button = QToolButton()
        self.actual_button.setText("1:1")
        self.actual_button.setToolTip(self.tr("Actual size"))
        self.actual_button.clicked.connect(lambda: self.canvas.set_zoom(1.0))
        self.full_screen_button = chip(QPushButton(self.tr("Full screen")), "image")
        self.full_screen_button.setCheckable(True)
        self.full_screen_button.setToolTip(
            self.tr("The board alone on the whole screen, for a live: touched controls light up (Esc to leave)")
        )
        self.full_screen_button.toggled.connect(self.set_full_screen)
        self.canvas.zoomChanged.connect(lambda zoom: self.zoom_label.setText(f"{round(zoom * 100)} %"))
        # a row that wraps: a narrow board (the DJ widened the settings) keeps every button, on two lines
        self.zoom_bar = QWidget()
        zoom_row = FlowLayout(self.zoom_bar)
        zoom_row.setContentsMargins(0, 0, 0, 0)
        zoom_group = QWidget()  # the zoom keys stay together
        zoom_keys = QHBoxLayout(zoom_group)
        zoom_keys.setContentsMargins(0, 0, 0, 0)
        for widget in (self.zoom_out_button, self.zoom_label, self.zoom_in_button, self.fit_button, self.actual_button):
            zoom_keys.addWidget(widget)
        zoom_row.addWidget(zoom_group)
        self.magnet_checkbox = QCheckBox(self.tr("Magnet"))
        self.magnet_checkbox.setChecked(True)
        self.magnet_checkbox.setToolTip(self.tr("A matrix you drag sticks to the edges of the others"))
        self.magnet_checkbox.toggled.connect(lambda on: setattr(self.canvas, "magnet", on))
        zoom_row.addWidget(self.magnet_checkbox)
        # its skin: the usual board, or a look (Machines, the DJ's own) with faceplates and keys
        self.skin_combo = QComboBox()
        self.skin_combo.setToolTip(
            self.tr("How this controller is drawn: the usual board, or a look with faceplates and keys (make yours in Preferences → My looks…)")
        )
        self.skin_combo.activated.connect(lambda _index: self.canvas.set_skin(self.skin_combo.currentData() or ""))
        self.canvas.boardColourChanged.connect(lambda _colour: self._show_skins())
        hardware.follow_look(self.skin_combo, self._show_skins)  # a look made or deleted: the list follows
        look_group = QWidget()  # the label with its list
        look_keys = QHBoxLayout(look_group)
        look_keys.setContentsMargins(0, 0, 0, 0)
        look_keys.addWidget(QLabel(self.tr("Look:")))
        look_keys.addWidget(self.skin_combo)
        zoom_row.addWidget(look_group)
        self.skin_library_button = QPushButton(self.tr("Library…"))
        self.skin_library_button.setToolTip(self.tr("See every look as a picture, inspired by DJ gear, and pick one"))
        self.skin_library_button.clicked.connect(lambda: self.open_skin_library())
        zoom_row.addWidget(self.skin_library_button)
        # Plain words, not bare arrows (golden rule); the icon comes from the text.
        self.undo_button = QPushButton(self.tr("Undo"))
        self.undo_button.setToolTip(self.tr("Undo the last change (Ctrl+Z)"))
        self.undo_button.clicked.connect(lambda: self.undo())
        self.redo_button = QPushButton(self.tr("Redo"))
        self.redo_button.setToolTip(self.tr("Redo (Ctrl+Shift+Z)"))
        self.redo_button.clicked.connect(lambda: self.redo())
        zoom_row.addWidget(self.undo_button)
        zoom_row.addWidget(self.redo_button)
        zoom_row.addWidget(self.full_screen_button)
        self._full_screen_window: FullScreenBoard | None = None
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setTextFormat(Qt.TextFormat.RichText)
        self.touch_checkbox = QCheckBox(self.tr("Add each control I touch"))
        self.touch_checkbox.setToolTip(
            self.tr("Press or turn the controls of your controller: each one not on the surface yet is added")
        )
        self.touch_checkbox.toggled.connect(self._on_touch_toggled)
        self.touch_label = QLabel(
            self.tr("Touch a control on your controller: the one sending that message gets selected here.")
        )
        self.touch_label.setWordWrap(True)
        self.touch_label.setProperty("hint", True)

        # settings of the selected control
        self.settings_box = QGroupBox(self.tr("Selected control"))
        settings_layout = QVBoxLayout(self.settings_box)
        # its labels on the box's colour (the theme paints every widget with the window's: black strips)
        self.settings_box.setStyleSheet("QLabel, QWidget#seeThrough{background:transparent}")
        # several pads selected (⌘/Shift-click, or a matrix's Select its pads): what they get together
        self.group_label = QLabel()
        self.group_label.setWordWrap(True)
        self.group_label.setProperty("hint", True)
        settings_layout.addWidget(self.group_label)
        self.empty_hint = QLabel(self.tr("Click a control on the surface to give it a function and a colour."))
        self.empty_hint.setWordWrap(True)
        settings_layout.addWidget(self.empty_hint)
        # two columns side by side: the control (what it is, what it does, its MIDI) | its light and its sound
        columns = QHBoxLayout()
        columns.setSpacing(14)
        settings_layout.addLayout(columns)
        self._columns: list[tuple[QLabel, QFormLayout]] = []
        for heading in (self.tr("The control"), self.tr("Light and sound")):
            column = QWidget()
            _see_through(column)
            column_layout = QVBoxLayout(column)
            column_layout.setContentsMargins(0, 0, 0, 0)
            title = QLabel(heading)
            title_font = title.font()
            title_font.setBold(True)
            title.setFont(title_font)
            column_layout.addWidget(title)
            column_form = QFormLayout()
            # the control: labels beside short fields; light and sound: each label over its row (swatches, buttons)
            column_form.setRowWrapPolicy(
                QFormLayout.RowWrapPolicy.WrapAllRows if self._columns else QFormLayout.RowWrapPolicy.WrapLongRows
            )
            column_layout.addLayout(column_form)
            column_layout.addStretch(1)
            columns.addWidget(column, 1)
            self._columns.append((title, column_form))
        self.control_name = QLineEdit()
        self.control_name.editingFinished.connect(self._set_name)
        self.function_combo = QComboBox()
        self.function_combo.setMinimumContentsLength(16)
        self.function_combo.activated.connect(lambda _index: self._set_function())
        self.slot_spin = QSpinBox()
        self.slot_spin.setRange(0, 15)
        self.slot_spin.setToolTip(self.tr("Serato's slot number; for a hot cue, slot 0 is hot cue 1"))
        self.slot_spin.valueChanged.connect(lambda _value: self._set_function())
        # several pads selected: their function on the shown deck, or each column (row) on its own deck
        self.deck_spread = QComboBox()
        self.deck_spread.addItem(self.tr("The deck shown above"), model.SHOWN_DECK)
        self.deck_spread.addItem(self.tr("One deck per column"), model.DECK_PER_COLUMN)
        self.deck_spread.addItem(self.tr("One deck per row"), model.DECK_PER_ROW)
        self.deck_spread.setToolTip(
            self.tr("One deck per column: the first selected column plays deck 1, the next deck 2… (deck 1 again "
                    "after 4); hot cues start again in each column")
        )
        self.deck_spread.activated.connect(lambda _index: self._set_function())
        self.kind_combo = QComboBox()
        kind_names = translator("Surface")
        for kind, (label, _type) in model.KINDS.items():
            self.kind_combo.addItem(kind_names(label), kind)
        self.kind_combo.activated.connect(lambda _index: self._set_kind())
        self.message_combo = QComboBox()
        self.message_combo.addItem(self.tr("Note"), model.NOTE)
        self.message_combo.addItem(self.tr("Control Change"), model.CC)
        self.message_combo.addItem(self.tr("Pitch Bend"), model.PITCH_BEND)
        self.message_combo.activated.connect(lambda _index: self._set_message(0))
        self.learn_button = chip(QPushButton(self.tr("Learn from the controller")), "auto")
        self.learn_button.setCheckable(True)
        self.learn_button.setToolTip(self.tr("Then press or turn the control on your controller: its message is taken"))
        self.learn_button.toggled.connect(self._on_learn_toggled)
        self.number_spin = QSpinBox()
        self.number_spin.setRange(0, 127)
        self.number_spin.valueChanged.connect(self._set_message)
        self.channel_spin = QSpinBox()
        self.channel_spin.setRange(1, 16)
        self.channel_spin.valueChanged.connect(self._set_message)
        # Simple mode: the message in words, read only; Learn changes it (Expert mode edits the numbers).
        self.midi_summary = QLabel()
        self.midi_summary.setWordWrap(False)  # one short line: wrapped, the form row cut it in two
        self.colour_row = QWidget()
        colour_column = QVBoxLayout(self.colour_row)
        colour_column.setContentsMargins(0, 0, 0, 0)
        # the app's own swatches, or the colours recorded on the real controller (Studio's colour chart)
        self.app_swatches = QWidget()
        colours = QHBoxLayout(self.app_swatches)
        colours.setContentsMargins(0, 0, 0, 0)
        colours.setSpacing(4)
        self.colour_buttons: list[QPushButton] = []
        for colour in model.COLOURS:
            swatch = QPushButton()
            swatch.setFixedSize(24, 24)
            swatch.setCheckable(True)
            swatch.setProperty("swatch", colour)
            swatch.setStyleSheet(
                f"QPushButton{{background:{colour};border:2px solid transparent;border-radius:5px;padding:0}}"
                "QPushButton:checked{border-color:palette(text)}"
            )
            swatch.setToolTip(self.tr("Colour {colour}").format(colour=colour))
            swatch.clicked.connect(lambda _checked=False, value=colour: self._set_colour(value))
            colours.addWidget(swatch)
            self.colour_buttons.append(swatch)
        colours.addStretch(1)
        colour_column.addWidget(self.app_swatches)
        self.named_colours = QWidget()
        self._named_layout = FlowLayout(self.named_colours)
        self._named_layout.setContentsMargins(0, 0, 0, 0)
        self.named_buttons: dict[str, QPushButton] = {}
        colour_column.addWidget(self.named_colours)
        self.find_colours_button = chip(QPushButton(self.tr("Find its colours…")), "search")
        self.find_colours_button.setToolTip(
            self.tr("Opens the colour chart: try each value on the pad and name the colours you see")
        )
        self.find_colours_button.clicked.connect(lambda: self.coloursRequested.emit(self.surface.controller))
        colour_column.addWidget(self.find_colours_button, 0, Qt.AlignmentFlag.AlignLeft)
        # its colour while pressed (on the real pad too): the chart's colours, else the app's swatches
        self.pressed_row = QWidget()
        self._pressed_layout = FlowLayout(self.pressed_row)
        self._pressed_layout.setContentsMargins(0, 0, 0, 0)
        self.pressed_buttons: dict[str, QPushButton] = {}
        # one short line (a wrapped label in this form row gets clipped); the reason in the tooltip
        self.colour_note = QLabel(self.tr("Shown in the app only."))
        self.colour_note.setToolTip(self.tr("Shown in the app only: no light is recorded for this control yet."))
        self.colour_note.setProperty("hint", True)
        self.duplicate_button = chip(QPushButton(self.tr("Duplicate")), "copy")
        self.duplicate_button.setToolTip(self.tr("A copy of this control on the next free place, with a new MIDI message"))
        self.duplicate_button.clicked.connect(lambda: self.duplicate_control())
        self.delete_button = chip(QPushButton(self.tr("Remove")), "delete")
        self.delete_button.clicked.connect(self._remove)
        self.size_row = QWidget()
        size_layout = QHBoxLayout(self.size_row)
        size_layout.setContentsMargins(0, 0, 0, 0)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, model.MAX_SIZE)
        self.width_spin.setToolTip(self.tr("Cells it takes across"))
        self.height_spin = QSpinBox()
        self.height_spin.setRange(1, model.MAX_SIZE)
        self.height_spin.setToolTip(self.tr("Cells it takes down"))
        size_layout.addWidget(self.width_spin)
        size_layout.addWidget(QLabel("×"))
        size_layout.addWidget(self.height_spin)
        size_layout.addStretch(1)
        self.width_spin.valueChanged.connect(lambda _value: self._set_size())
        self.height_spin.valueChanged.connect(lambda _value: self._set_size())
        # the sound a pad plays (sampler.py): a file dropped on the pad, or chosen here
        # its name on a line of its own, the buttons under it (they wrap): nothing clipped in a narrow panel
        self.sound_row = QWidget()
        sound_layout = QVBoxLayout(self.sound_row)
        sound_layout.setContentsMargins(0, 0, 0, 0)
        sound_buttons = QHBoxLayout()
        sound_buttons.setContentsMargins(0, 0, 0, 0)
        self.sound_label = QLabel()
        self.sound_label.setWordWrap(True)
        self.sound_choose = QPushButton(self.tr("Choose a sound…"))
        self.sound_choose.clicked.connect(self._choose_sound)
        # a sample from the library (Music › Samples) keeps its mode, volume and trim
        self.sample_choose = QPushButton(self.tr("Choose a sample…"))
        self.sample_choose.setToolTip(self.tr("Pick one from your sample library: it plays the way you set it there"))
        self.sample_choose.clicked.connect(self._choose_sample)
        # no sound file at hand: ready-made ones (sound_bank.py), written to the workspace when picked
        self.sound_bank_button = QPushButton(self.tr("Ready-made sound"))
        self.sound_bank_button.setToolTip(
            self.tr("No sound file? Pick a kick, a siren, a bass drop… the pad plays it right away")
        )
        self.sound_bank_button.setMenu(self._sound_bank_menu())
        # a pad's sound is a copy of its sample's settings: when the library's differ, one click brings them over
        self.sound_refresh = QPushButton(self.tr("Update from the library"))
        self.sound_refresh.setVisible(False)
        self.sound_refresh.clicked.connect(self._update_from_library)
        self.sound_remove = QPushButton(self.tr("No sound"))
        self.sound_remove.setToolTip(self.tr("Take the sound off this pad"))
        self.sound_remove.clicked.connect(self._remove_sound)
        # its equaliser, filter, pitch, reverse, echo and reverb (sound_shape.py): the file stays as it is
        self.sound_shape_button = QPushButton(self.tr("Shape the sound…"))
        self.sound_shape_button.setToolTip(
            self.tr("Equaliser, filter, pitch, backwards, echo and reverb for this pad's sound (your file is not changed)")
        )
        self.sound_shape_button.clicked.connect(self.shape_sound)
        sound_layout.addWidget(self.sound_label)
        sound_buttons.addWidget(self.sound_choose)
        sound_buttons.addWidget(self.sound_remove)
        sound_layout.addLayout(sound_buttons)
        sound_layout.addWidget(self.sound_shape_button)
        sound_layout.addWidget(self.sample_choose)
        sound_layout.addWidget(self.sound_refresh)
        sound_layout.addWidget(self.sound_bank_button)
        self.sound_mode = QComboBox()
        for mode in sampler.MODES:
            self.sound_mode.addItem(translator("Sampler")(sampler.MODE_LABELS[mode]), mode)
        self.sound_mode.setToolTip(
            self.tr("What a press does to its colour when pressed, and to its sound: once, until pressed again, or while held")
        )
        self.sound_mode.activated.connect(lambda _index: self._set_sound_options())
        self.sound_volume = QSlider(Qt.Orientation.Horizontal)
        self.sound_volume.setRange(0, 100)
        self.sound_volume.setToolTip(self.tr("How loud this pad plays"))
        self.sound_volume.sliderReleased.connect(self._set_sound_options)
        self.sound_volume.valueChanged.connect(lambda _value: None if self.sound_volume.isSliderDown() else self._set_sound_options())
        # which outputs of the sound card this pad plays on (a DJ mixer: one of its channels)
        self.sound_outputs = QComboBox()
        self.sound_outputs.setToolTip(
            self.tr("The outputs this pad plays on: on a DJ mixer's sound card, one of its channels. "
                    "As in Preferences: the outputs chosen in ⚙ Preferences → Sound.")
        )
        self.sound_outputs.activated.connect(lambda _index: self._set_sound_outputs())
        # hold it = press the pad: its sound and its colour when pressed, as its press mode says
        self.try_button = QPushButton(self.tr("Try it"))
        self.try_button.setToolTip(
            self.tr("Hold it like the pad: plays its sound and shows its colour when pressed on your controller")
        )
        self.try_button.pressed.connect(lambda: self._try(True))
        self.try_button.released.connect(lambda: self._try(False))
        # a knob or fader turning the pads' sounds (sampler.py): its job, and which pad
        self.knob_job = QComboBox()
        self.knob_job.addItem(self.tr("Nothing"), "")
        for job, label in model.KNOB_JOBS.items():
            self.knob_job.addItem(translator("Surface")(label), job)
        self.knob_job.setToolTip(
            self.tr("What this knob does to the pads' sounds. Filter: in the middle it lets everything through, "
                    "to the left it keeps the lows, to the right the highs.")
        )
        self.knob_job.activated.connect(lambda _index: self._set_knob())
        # a button held acting on the pads' sounds (surface.PRESS_JOBS): throw the echo
        self.press_job = QComboBox()
        self.press_job.addItem(self.tr("Nothing"), "")
        for job, label in model.PRESS_JOBS.items():
            self.press_job.addItem(translator("Surface")(label), job)
        self.press_job.setToolTip(
            self.tr("Throw an echo: while you hold this button, everything playing goes into the echo at once; "
                    "let go and the repeats ring on. Cut the dry sound: while you hold it, the sounds go silent and "
                    "only their echo is heard (hold both for an echo out). Cut the lows, the mids or the highs: while you hold "
                    "it, that part of the sound goes, as with a mixer's kill. "
                    "Switch the filter off: while you hold it, the Filter knob does nothing. "
                    "Mute: while you hold it, the sounds and their echo go silent")
        )
        self.press_job.activated.connect(lambda _index: self._set_knob())
        self.knob_pad = QComboBox()
        self.knob_pad.setToolTip(self.tr("The pad whose sound this knob turns, or every sound of this surface"))
        self.knob_pad.activated.connect(lambda _index: self._set_knob())
        # a knob with a ring of LEDs found with Rings of LEDs… (the CMD LC-1's encoders): the LED lit at rest
        self.ring_combo = QComboBox()
        self.ring_combo.setToolTip(
            self.tr("The LED of the ring around this knob that the app lights while it is open. "
                    "A knob turning the sounds then shows where it stands as you turn it.")
        )
        self.ring_combo.activated.connect(lambda _index: self._set_ring())
        # an encoder whose ring isn't recorded yet: the way to find it, from here (MainWindow sets find_ring)
        self.find_ring: Callable[[str], object] | None = None
        self.find_ring_button = QPushButton(self.tr("Find its ring of LEDs…"))
        self.find_ring_button.setToolTip(
            self.tr("If this encoder has LEDs around it: turn it, watch one LED go round, save. "
                    "Ring at rest then appears here.")
        )
        self.find_ring_button.clicked.connect(self._find_ring)
        # a pad of a sampler: its settings are the matrix's, one click away
        self.sampler_link = chip(QPushButton(self.tr("Sampler settings…")), "play")
        self.sampler_link.setToolTip(
            self.tr("This pad is a step of a sampler: Play, tempo, swing and the looper are on its matrix")
        )
        self.sampler_link.clicked.connect(self._select_sampler_of_pad)
        self.pressed_row.setMinimumWidth(200)
        self.sound_row.setMinimumWidth(200)
        self._fields: list[tuple[QLabel, QWidget]] = []
        for label, field in (
            (self.tr("Name"), self.control_name),
            (self.tr("Type"), self.kind_combo),
            ("", self.sampler_link),
            (self.tr("Size"), self.size_row),
            (self.tr("Function"), self.function_combo),
            (self.tr("Slot"), self.slot_spin),
            (self.tr("On decks"), self.deck_spread),
            (self.tr("Message"), self.message_combo),
            (self.tr("Number"), self.number_spin),
            (self.tr("Channel"), self.channel_spin),
            (self.tr("Sends"), self.midi_summary),
            ("", self.learn_button),
            (self.tr("Colour at rest"), self.colour_row),
            ("", self.colour_note),
            (self.tr("Colour when pressed"), self.pressed_row),
            (self.tr("Sound"), self.sound_row),
            (self.tr("On press"), self.sound_mode),
            (self.tr("Volume"), self.sound_volume),
            (self.tr("Plays on"), self.sound_outputs),
            ("", self.try_button),
            (self.tr("Turns"), self.knob_job),
            (self.tr("Hold to"), self.press_job),
            (self.tr("Of"), self.knob_pad),
            (self.tr("Ring at rest"), self.ring_combo),
            ("", self.find_ring_button),
            ("", self.duplicate_button),
            ("", self.delete_button),
        ):
            title = QLabel(label)
            light_and_sound = field in (
                self.colour_row, self.colour_note, self.pressed_row, self.sound_row, self.sound_mode,
                self.sound_volume, self.sound_outputs, self.try_button, self.knob_job, self.press_job, self.knob_pad, self.ring_combo,
                self.find_ring_button,
            )
            form = self._columns[1 if light_and_sound else 0][1]
            if label:
                form.addRow(title, field)
            else:  # a button alone takes the whole column, not only the fields' part (nothing clipped)
                title.setParent(form.parentWidget())
                title.hide()
                form.addRow(field)
            self._fields.append((title, field))
        for row in (self.size_row, self.colour_row, self.app_swatches, self.named_colours, self.pressed_row, self.sound_row):
            _see_through(row)  # a plain container: the box's colour, not the window's (dark theme)
        self._fill_functions()
        simple_mode.on_change(
            lambda _expert: self._show_control(self.canvas.selected) if hasattr(self, "canvas") else None
        )

        # settings of the selected matrix
        self.panel_box = QGroupBox(self.tr("Selected matrix"))
        panel_form = QFormLayout(self.panel_box)
        self.panel_name = QLineEdit()
        self.panel_name.setPlaceholderText(self.tr("e.g. Deck 1 pads"))
        self.panel_name.editingFinished.connect(self._set_panel_name)
        self.panel_columns = QSpinBox()
        self.panel_columns.setRange(1, model.MAX_SIZE)
        self.panel_rows = QSpinBox()
        self.panel_rows.setRange(1, model.MAX_SIZE)
        self.panel_columns.valueChanged.connect(lambda _value: self._set_panel_size())
        self.panel_rows.valueChanged.connect(lambda _value: self._set_panel_size())
        self.panel_duplicate = chip(QPushButton(self.tr("Duplicate")), "copy")
        self.panel_duplicate.setToolTip(self.tr("A copy of this matrix and its controls, with new MIDI messages"))
        self.panel_duplicate.clicked.connect(lambda: self.duplicate_matrix(0))
        self.panel_next_deck = chip(QPushButton(self.tr("Duplicate for the next deck")), "copy")
        self.panel_next_deck.setToolTip(
            self.tr("A copy whose functions move one deck on: deck 1's layout made for deck 2")
        )
        self.panel_next_deck.clicked.connect(lambda: self.duplicate_matrix(1))
        self.panel_remove = chip(QPushButton(self.tr("Remove this matrix")), "delete")
        self.panel_remove.clicked.connect(self._remove_panel)
        self.panel_colour_row = QWidget()
        panel_colours = QHBoxLayout(self.panel_colour_row)
        panel_colours.setContentsMargins(0, 0, 0, 0)
        panel_colours.setSpacing(4)
        self.panel_colour_buttons: list[QPushButton] = []
        for colour in ("", *model.COLOURS):
            swatch = QPushButton()
            swatch.setFixedSize(18, 18)
            swatch.setCheckable(True)
            swatch.setProperty("swatch", colour)
            swatch.setStyleSheet(
                f"QPushButton{{background:{panel_fill(colour).name()};border:2px solid #3a414c;border-radius:5px;padding:0}}"
                "QPushButton:checked{border-color:palette(text)}"
            )
            swatch.setToolTip(
                self.tr("The usual background") if not colour else self.tr("Background {colour}").format(colour=colour)
            )
            swatch.clicked.connect(lambda _checked=False, value=colour: self.set_panel_colour(value))
            panel_colours.addWidget(swatch)
            self.panel_colour_buttons.append(swatch)
        panel_colours.addStretch(1)
        self.panel_hint = QLabel(
            self.tr("Drag its title bar to move it on the board: dropped on another matrix, that one moves down.")
        )
        self.panel_hint.setWordWrap(True)
        self.panel_hint.setProperty("hint", True)
        panel_form.addRow(self.tr("Name"), self.panel_name)
        panel_form.addRow(self.tr("Columns"), self.panel_columns)
        panel_form.addRow(self.tr("Rows"), self.panel_rows)
        panel_form.addRow(self.tr("Background"), self.panel_colour_row)
        self.panel_select_pads = chip(QPushButton(self.tr("Select its pads")), "list")
        self.panel_select_pads.setToolTip(
            self.tr("Selects every pad and button of this matrix: a colour, a press mode or a volume then goes to all of them")
        )
        self.panel_select_pads.clicked.connect(self.select_matrix_pads)
        panel_form.addRow(self.panel_select_pads)
        self.panel_sounds = chip(QPushButton(self.tr("Put sounds on its pads…")), "files")
        self.panel_sounds.setToolTip(
            self.tr("Choose several sound files: one per pad, along the rows (you can also drop them on the matrix)")
        )
        self.panel_sounds.clicked.connect(self._choose_matrix_sounds)
        panel_form.addRow(self.panel_sounds)
        self.panel_samples = chip(QPushButton(self.tr("Put samples on its pads…")), "files")
        self.panel_samples.setToolTip(
            self.tr("Pick several samples from your library: one per pad, along the rows, each as you set it there")
        )
        self.panel_samples.clicked.connect(self._choose_matrix_samples)
        panel_form.addRow(self.panel_samples)
        self._build_sampler_rows(panel_form)
        panel_form.addRow(self.panel_duplicate)
        panel_form.addRow(self.panel_next_deck)
        panel_form.addRow(self.panel_remove)
        panel_form.addRow(self.panel_hint)
        self.panel_box.setVisible(False)
        self.canvas.panelSelected.connect(self._show_panel)

        # the board | the settings, the line between them dragged by the DJ (maintainer, 2027-01-02: the board took
        # the room and the settings were hard to reach); the split is remembered
        body = QHBoxLayout()
        self.board_column = QWidget()
        middle = QVBoxLayout(self.board_column)
        middle.setContentsMargins(0, 0, 0, 0)
        middle.addWidget(self.zoom_bar)
        middle.addWidget(canvas_scroll, 1)
        middle.addWidget(self.status_label)
        middle.addWidget(self.touch_checkbox)
        middle.addWidget(self.touch_label)
        self._middle = middle
        self.side = QWidget()
        self.side.setMinimumWidth(SIDE_MINIMUM)
        side = QVBoxLayout(self.side)
        side.setContentsMargins(0, 0, 0, 0)
        side.addWidget(self.settings_box)
        side.addWidget(self.panel_box)
        side.addStretch(1)
        side_scroll = QScrollArea()  # a narrow settings column scrolls on its own, the board stays in view
        side_scroll.setWidgetResizable(True)
        side_scroll.setFrameShape(QFrame.Shape.NoFrame)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side_scroll.setWidget(self.side)
        side_scroll.setMinimumWidth(SIDE_MINIMUM)  # the splitter never squeezes the settings below readable
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(8)
        self.split.addWidget(self.board_column)
        self.split.addWidget(side_scroll)
        self.split.setStretchFactor(0, 1)
        self.split.setStretchFactor(1, 0)
        self.split.handle(1).setToolTip(self.tr("Drag to give the board or the settings more room"))
        self.split.handle(1).setCursor(Qt.CursorShape.SplitHCursor)
        self._restore_split()
        self.split.splitterMoved.connect(lambda _pos, _index: self._save_split())
        body.addWidget(self.split, 1)

        # A short window (a laptop with its Dock, ~600 px) scrolls the page instead of squeezing the board
        # under its hints (small-window audit, 2026-12-24).
        page = QWidget()
        page_scroll = QScrollArea()
        page_scroll.setWidgetResizable(True)
        page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        page_scroll.setWidget(page)
        self.page_scroll = page_scroll
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(page_scroll)
        layout = QVBoxLayout(page)
        intro = QLabel(
            self.tr(
                "Draw your controller: add matrices of any size and place them, drag pads, buttons, knobs, faders, "
                "jog wheels and more onto them, then click a control to choose what it does on each deck and "
                "layer. Every change is saved."
            )
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        layout.addLayout(top)
        layout.addWidget(palette_box)
        layout.addLayout(body, 1)

        self._restyle()
        theme_signals.themeChanged.connect(self._restyle)
        self.reload()

    def dress_all(self, skin: str) -> int:
        """Every controller drawn here wears `skin` (saved); how many changed."""
        current = self.surface.name
        changed = 0
        for surface in model.load_all(self.directory()):
            if surface.skin != skin:
                surface.skin = skin
                model.save(surface, self.directory())
                changed += 1
        if changed:
            self.reload(select=current)
            self.surfaceChanged.emit()
        return changed

    def open_skin_library(self):
        """The library of looks as pictures: a click dresses this controller."""
        from djmidi.gui.look_editor import LookGallery

        gallery = LookGallery(self, self.canvas.surface.skin, usual=self.tr("Usual board"))
        gallery.picked.connect(self.use_skin)
        gallery.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        gallery.open()
        return gallery

    def use_skin(self, skin: str) -> None:
        self.canvas.set_skin(skin)
        self._show_skins()

    def _show_skins(self) -> None:
        """The Skin list: the usual board, then every look with a faceplate; the surface's own picked."""
        if not hasattr(self, "canvas"):
            return
        skin = self.canvas.surface.skin
        self.skin_combo.blockSignals(True)
        self.skin_combo.clear()
        self.skin_combo.addItem(self.tr("Usual board"), "")
        self.skin_combo.insertSeparator(1)
        hardware.fill_look_combo(self.skin_combo, faceplate_only=True)
        index = self.skin_combo.findData(skin)
        self.skin_combo.setCurrentIndex(index if index >= 0 else (2 if skin else 0))  # a deleted look: Machines
        self.skin_combo.blockSignals(False)

    # zoom and full screen
    def fit_board(self) -> float:
        return self.canvas.fit_zoom(self.canvas_scroll.viewport().size() - QSize(4, 4))

    _SPLIT_KEY = "designer/split"

    def _restore_split(self) -> None:
        """The settings column as wide as the DJ left it (else SIDE_WIDTH)."""
        from djmidi.gui.style_blend_dialog import app_settings

        settings = app_settings()
        width = SIDE_WIDTH
        if settings is not None:
            try:
                width = max(SIDE_MINIMUM, int(settings.value(self._SPLIT_KEY, SIDE_WIDTH)))
            except (TypeError, ValueError):
                width = SIDE_WIDTH
        self.split.setSizes([10_000, width])  # the board takes the rest

    def _save_split(self) -> None:
        from djmidi.gui.style_blend_dialog import app_settings

        settings = app_settings()
        if settings is not None:
            settings.setValue(self._SPLIT_KEY, self.split.sizes()[1])

    def settings_width(self) -> int:
        return self.split.sizes()[1]

    @property
    def full_screen(self) -> bool:
        return self._full_screen_window is not None

    def set_full_screen(self, on: bool) -> None:
        """The board (and its zoom bar) alone on the whole screen; back in the page when `on` is False."""
        if on == self.full_screen:
            return
        if on:
            window = FullScreenBoard(
                self.tr("Designer: {name}").format(name=self.surface.name), lambda: self.set_full_screen(False)
            )
            self.listen()  # touched controls light up on the board
            window.layout().addWidget(self.zoom_bar)
            window.layout().addWidget(self.canvas_scroll, 1)
            self._full_screen_window = window
            self.full_screen_button.setText(self.tr("Leave full screen"))
            window.showFullScreen()
            QTimer.singleShot(0, self.fit_board)
        else:
            window, self._full_screen_window = self._full_screen_window, None
            self._middle.insertWidget(0, self.zoom_bar)
            self._middle.insertWidget(1, self.canvas_scroll, 1)
            self.full_screen_button.setText(self.tr("Full screen"))
            window.leaving = True
            window.close()
            window.deleteLater()
        if self.full_screen_button.isChecked() != on:
            self.full_screen_button.setChecked(on)

    # surfaces
    def directory(self) -> Path:
        return Path(self._directory())

    def reload(self, select: str | None = None) -> None:
        surfaces = model.load_all(self.directory())
        if not surfaces:
            surfaces = [model.Surface(self.tr("My controller"))]
        self._surfaces = surfaces
        self.surface_combo.clear()
        for surface in surfaces:
            self.surface_combo.addItem(surface.name)
        names = [s.name for s in surfaces]
        index = names.index(select) if select in names else 0
        self.surface_combo.setCurrentIndex(index)
        self._open(index)

    def _open(self, index: int) -> None:
        if not 0 <= index < len(self._surfaces):
            return
        surface = self._surfaces[index]
        self.name_edit.setText(surface.name)
        surface.use_sound_scene(self.sound_scene)
        self.canvas.set_surface(surface)
        self._update_rings()
        self.history = model.History(surface)
        self._find_lacking()
        self._show_history()
        self._refresh_status()

    def _find_lacking(self) -> None:
        """What the catalog gives today that this surface (made from it) lacks: offered in This surface."""
        self._lacking = surface_from_catalog.missing_controls(
            self.surface, translator("SurfaceFromCatalog"), photo_box(self.surface.controller)
        ) if self.surface.controller else None
        count = len(self._lacking.controls) if self._lacking else 0
        self.add_missing_action.setVisible(count > 0)
        self.add_missing_action.setText(self.tr("Add the {count} controls it lacks").format(count=count))

    def add_missing_controls(self) -> int:
        """Adds what `_find_lacking` found, under the surface's matrices; the rest is left as it is."""
        if not self._lacking:
            return 0
        added = surface_from_catalog.add_missing(self.surface, self._lacking, translator("Surface"))
        self._lacking = None
        self.add_missing_action.setVisible(False)
        if added:
            self._on_changed()
            self.touch_label.setText(
                self.tr("{count} controls added at the bottom; move their matrix where you want.").format(count=added)
            )
        return added

    # --- undo / redo --------------------------------------------------------------

    def undo(self) -> bool:
        return self._restore(self.history.undo())

    def redo(self) -> bool:
        return self._restore(self.history.redo())

    def _restore(self, surface: model.Surface | None) -> bool:
        if surface is None:
            return False
        surface.name = self.surface.name  # a rename is not undone here: the file keeps its name
        index = next((i for i, s in enumerate(self._surfaces) if s is self.surface), -1)
        if index >= 0:
            self._surfaces[index] = surface
        surface.use_sound_scene(self.sound_scene)
        self.canvas.set_surface(surface)
        self._update_rings()
        self._find_lacking()
        if surface.name:
            model.save(surface, self.directory())
        self._show_history()
        self._refresh_status()
        self._show_control(None)
        return True

    def _show_history(self) -> None:
        history = getattr(self, "history", None)
        self.undo_button.setEnabled(history is not None and history.can_undo)
        self.redo_button.setEnabled(history is not None and history.can_redo)

    def event(self, event) -> bool:
        # Ctrl+Z here undoes the Designer, not the mapping (Edit menu), unless a field is being typed in.
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and self._history_key(event) is not None
            and not isinstance(QApplication.focusWidget(), (QLineEdit, QSpinBox))
        ):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:
        key = self._history_key(event)
        if key is not None and not isinstance(QApplication.focusWidget(), (QLineEdit, QSpinBox)):
            self.undo() if key == "undo" else self.redo()
            return
        super().keyPressEvent(event)

    @staticmethod
    def _history_key(event) -> str | None:
        if event.matches(QKeySequence.StandardKey.Undo):
            return "undo"
        if event.matches(QKeySequence.StandardKey.Redo):
            return "redo"
        return None

    @property
    def surface(self) -> model.Surface:
        return self.canvas.surface

    def new_surface(self, template: str | None = None) -> model.Surface:
        """A blank surface, or one laid out as `template` (`surface_templates.SURFACES`)."""
        taken = {s.name for s in self._surfaces}
        template_tr = translator("SurfaceTemplates")
        base = template_tr(surface_templates.SURFACES[template].name) if template else self.tr("My controller")
        name, n = base, 2
        while name in taken:
            name, n = f"{base} {n}", n + 1
        if template:
            surface = surface_templates.surface_from_template(template, name, template_tr)
        else:
            surface = model.Surface(name)
        model.save(surface, self.directory())
        self.reload(select=name)
        return surface

    # cheat sheet
    def make_cheat_sheet(self, path: Path | None = None) -> Path:
        """Write the surface's cheat sheet (HTML, in Exports) and open it."""
        if path is None:
            exports = user_paths.subfolder(user_paths.EXPORTS)
            exports.mkdir(parents=True, exist_ok=True)
            path = exports / f"{model.slug(self.surface.name)}-cheat-sheet.html"
        path.write_text(surface_sheet.to_html(self.surface, translator("SurfaceSheet")), encoding="utf-8")
        self.open_url(QUrl.fromLocalFile(str(path)))
        self.touch_label.setText(self.tr("Cheat sheet saved: {path}. Print it from your browser.").format(path=path))
        return path

    # Serato
    def export_to_serato(self, path: Path | None = None) -> Path | None:
        """Write the surface as a Serato mapping where the DJ chooses, then
        say what went in and what was left out."""
        result = serato_export.export(self.surface, translator("SeratoExport"))
        if not result.exported:
            self.touch_label.setText(
                self.tr("Nothing to export yet: give a control a function Serato knows (Play, Sync, a hot cue, a loop).")
            )
            return None
        if path is None:
            exports = user_paths.subfolder(user_paths.EXPORTS)
            exports.mkdir(parents=True, exist_ok=True)
            chosen, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("Export for Serato"),
                str(exports / f"{model.slug(self.surface.name)}.xml"),
                self.tr("Serato MIDI mapping (*.xml)"),
            )
            if not chosen:
                return None
            path = Path(chosen)
        path.write_text(result.xml(), encoding="utf-8")
        rows = [(name, self.tr("Exported"), what) for name, what in result.exported]
        rows += [(name, self.tr("Left out"), why) for name, why in result.skipped]
        show_list(
            self,
            self.tr("Export for Serato"),
            self.tr("{count} controls saved in {file}.").format(count=len(result.exported), file=path.name),
            [self.tr("Control"), self.tr("Result"), self.tr("Function")],
            rows,
            self.tr(
                "Every binding is copied from a real Serato file, each control nine times as Serato saves it. "
                "Check each control once in Serato before playing live."
            ),
        )
        self.touch_label.setText(self.tr("Saved for Serato: {path}").format(path=path))
        return path

    # from a recorded live set
    def _fill_live_menu(self) -> None:
        """The latest recorded sets, each with the machines heard in it."""
        self.live_menu.clear()
        sets = surface_from_set.recorded_sets(self._logs())[:LIVE_SETS_SHOWN]
        if not sets:
            action = self.live_menu.addAction(self.tr("No live set recorded yet: Tests → Record a live set"))
            action.setEnabled(False)
            return
        for path in sets:
            sub = self.live_menu.addMenu(self.tr("Live set of {date}").format(date=surface_from_set.set_date(path)))
            sub.aboutToShow.connect(lambda sub=sub, path=path: self._fill_machines(sub, path))

    def _fill_machines(self, menu: QMenu, path: Path) -> None:
        if menu.actions():
            return
        analysis = self._analyse(path)
        found = surface_from_set.machines(analysis)
        if not found:
            menu.addAction(self.tr("Nothing was played on a controller")).setEnabled(False)
        for machine, count in found:
            action = menu.addAction(self.tr("{machine} ({count} messages)").format(machine=machine, count=count))
            action.triggered.connect(lambda _c=False, p=path, m=machine: self.from_live_set(p, m))

    def _analyse(self, path: Path):
        cached = self._analyses.get(path)
        if cached is None:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                cached = self._analyses[path] = surface_from_set.analyse_set(path)
            finally:
                QApplication.restoreOverrideCursor()
        return cached

    def _unique_name(self, base: str) -> str:
        taken = {s.name for s in self._surfaces}
        name, n = base, 2
        while name in taken:
            name, n = f"{base} {n}", n + 1
        return name

    def from_serato_mapping(self, path: Path | None = None) -> model.Surface | None:
        """A new surface read from a Serato mapping (read from a copy, never changed)."""
        if path is None:
            folders = [f for f in file_locations.software_mapping_dirs("serato") if f.is_dir()]
            chosen, _ = QFileDialog.getOpenFileName(
                self,
                self.tr("From a Serato mapping"),
                str(folders[0]) if folders else str(Path.home()),
                self.tr("Serato MIDI mapping (*.xml)"),
            )
            if not chosen:
                return None
            path = Path(chosen)
        try:
            with tempfile.TemporaryDirectory() as folder:
                copy = Path(folder) / path.name
                shutil.copy2(path, copy)
                config = parser.parse_file(copy)
        except (OSError, ValueError, ET.ParseError) as error:
            self.touch_label.setText(self.tr("Could not read {file}: {error}").format(file=path.name, error=error))
            return None
        result = surface_from_serato.surface_from_config(config, self._unique_name(path.stem), translator("SeratoImport"))
        surface = result.surface
        model.save(surface, self.directory())
        self.reload(select=surface.name)
        self.touch_label.setText(
            self.tr("{count} controls read from {file}; {left} bindings left out.").format(
                count=len(surface.controls), file=path.name, left=len(result.skipped)
            )
        )
        if result.skipped:
            show_list(
                self,
                self.tr("From a Serato mapping"),
                self.tr("{count} bindings were not read:").format(count=len(result.skipped)),
                [self.tr("Control"), self.tr("Why")],
                result.skipped,
            )
        return surface

    def _fill_catalog_menu(self) -> None:
        self.catalog_menu.clear()
        for controller in sorted(catalog.CONTROLLER_NAMES, key=str.casefold):
            action = self.catalog_menu.addAction(controller)
            action.triggered.connect(lambda _checked=False, c=controller: self.from_controller(c))

    def show_controller(self, controller: str) -> bool:
        """Open the surface already drawn for `controller` (the shared controller changed); nothing is
        created. False when it has none or is already shown."""
        if self.surface.controller == controller:
            return False
        for index, surface in enumerate(self._surfaces):
            if surface.controller == controller:
                self.surface_combo.setCurrentIndex(index)
                self._open(index)
                return True
        return False

    def open_for_controller(self, controller: str) -> model.Surface:
        """The surface already drawn for `controller` (its first one), else a new one from the catalog;
        a hint says what to do next with sounds."""
        existing = next((s for s in model.load_all(self.directory()) if s.controller == controller), None)
        if existing is not None:
            self.reload(select=existing.name)
            surface = existing
        else:
            surface = self.from_controller(controller)
        self.touch_label.setText(
            self.tr(
                "Drop a sound file on a pad of the {controller}, or click a pad and pick a ready-made sound: "
                "it plays it and lights up. Then click a knob: it can turn their volume or a filter."
            ).format(
                controller=controller
            )
        )
        return surface

    def _sampler_panel_of(self, control: model.SurfaceControl) -> model.Panel | None:
        panel = next((p for p in self.surface.panels if p.id == control.panel), None)
        return panel if panel is not None and panel.sampler is not None else None

    def _select_sampler_of_pad(self) -> None:
        control = self._selected()
        panel = self._sampler_panel_of(control) if control is not None else None
        if panel is not None:
            self.show_sampler_panel(panel)

    def show_sampler_panel(self, panel: model.Panel) -> None:
        """The matrix selected, its sampler settings in view."""
        self.canvas.select_panel(panel)

        def into_view() -> None:
            rect = self.canvas.panel_rect(panel)
            self.canvas_scroll.ensureVisible(int(rect.center().x()), int(rect.center().y()), int(rect.width() / 2) + 8, int(rect.height() / 2) + 8)
            self.page_scroll.ensureWidgetVisible(self.sampler_check, 0, 80)

        QTimer.singleShot(0, into_view)

    def open_sampler(self, controller: str) -> model.Panel | None:
        """My controllers → Sampler: the controller's surface (drawn from the catalog if none), its pad matrix
        played as a sampler (the one already a sampler, else the one with the most pads), selected and in view,
        with what to do next. None when the controller has no pads."""
        self.open_for_controller(controller)
        grids = model.sampler_grids(self.surface)  # the one opened, as the board holds it
        if not grids:
            self.touch_label.setText(
                self.tr("The {controller} has no pads to play as a sampler.").format(controller=controller)
            )
            return None
        panel = grids[0]
        if panel.sampler is None:
            panel.sampler = model.StepGrid()
            pads = self._grid_leds(panel)
            if pads and not any(c.colour or c.pressed_colour for c, _led in pads):  # nobody coloured it yet
                step, light = step_sampler.default_colours(pads[0][1])
                if step:
                    self._set_sampler_colours(panel, step, light)
            self._on_changed()
        self.show_sampler_panel(panel)
        first = self.tr("the first pad of each row") if step_sampler.direction(panel) == model.ACROSS else self.tr(
            "the first pad of each column"
        )
        self.touch_label.setText(
            self.tr(
                "Sampler ready on {matrix}: drop a sample on {first}, press pads to switch steps on, then Play."
            ).format(matrix=panel.name or self.tr("the pads"), first=first)
        )
        return panel

    def from_controller(self, controller: str) -> model.Surface:
        """A new surface with `controller`'s catalog controls and their messages, opened."""
        name = self._unique_name(controller)
        surface = surface_from_catalog.surface_from_controller(
            controller, name, translator("SurfaceFromCatalog"), photo_box(controller)
        )
        model.save(surface, self.directory())
        self.reload(select=name)
        self.touch_label.setText(
            self.tr(
                "{count} controls of the {controller} placed with the messages it sends. "
                "Now give each one its function."
            ).format(count=len(surface.controls), controller=controller)
        )
        return surface

    def from_live_set(self, path: Path, machine: str) -> model.Surface:
        """A new surface of `machine`'s controls from the set at `path`, opened."""
        name = self._unique_name(
            self.tr("{machine} · live {date}").format(machine=machine, date=surface_from_set.set_date(path))
        )
        surface = surface_from_set.surface_from_set(self._analyse(path), machine, name, translator("Surface"))
        model.save(surface, self.directory())
        self.reload(select=name)
        self.touch_label.setText(
            self.tr(
                "{count} controls placed, most used first; the number on each is how often you used it. "
                "Now give each one its function."
            ).format(count=len(surface.controls))
        )
        return surface

    def _rename(self) -> None:
        name = self.name_edit.text().strip()
        surface = self.surface
        if not name or name == surface.name:
            self.name_edit.setText(surface.name)
            return
        old = model.path_for(self.directory(), surface.name)
        surface.name = name
        model.save(surface, self.directory())
        if old != model.path_for(self.directory(), name) and old.exists():
            old.unlink()
        self.reload(select=name)

    def _update_rings(self) -> None:
        """The rings of LEDs recorded for this surface's controller, for the board to draw them."""
        from djmidi.atelier import led_data

        records = led_data.rings(self.surface.controller, Path(self.directory())) if self.surface.controller else []
        self.canvas.rings = {(record.channel, record.note): record.positions for record in records}
        self.canvas.update()

    def _on_changed(self) -> None:
        self._update_rings()
        if self.surface.name:
            model.save(self.surface, self.directory())
        self.sound_scene_default.setVisible(self.surface.has_own_sounds(self.sound_scene))
        self.surfaceChanged.emit()
        if getattr(self, "history", None) is not None:
            self.history.record(self.surface)
        self._show_history()
        self._refresh_status()
        self._show_control(self.canvas.selected)

    def _refresh_status(self) -> None:
        lines = self.surface.status(translator("Surface"))
        if self._lacking:
            lines.append(
                (
                    "todo",
                    self.tr("{count} controls of the {controller} are not here yet: This surface → Add the {count} controls it lacks").format(
                        count=len(self._lacking.controls), controller=self.surface.controller
                    ),
                )
            )
        not_for_serato = len(serato_export.export(self.surface).skipped)
        if not_for_serato:
            lines.append(
                (
                    "todo",
                    self.tr("{count} functions can't go to Serato yet (Export for Serato says why)").format(
                        count=not_for_serato
                    ),
                )
            )
        self.status_label.setText(
            "<br>".join(f"<span style='color:{_STATUS_COLOURS[level]}'>●</span> {text}" for level, text in lines)
        )
        self.canvas.update()

    # layer / deck
    def _on_layer(self, index: int) -> None:
        self.canvas.layer = model.LAYERS[index]
        self.canvas.update()
        self._show_control(self.canvas.selected)

    def _on_deck(self, _index: int) -> None:
        self.canvas.deck = int(self.deck_combo.currentData())
        self.canvas.update()
        self._show_control(self.canvas.selected)

    # settings panel
    def _fill_functions(self) -> None:
        self.function_combo.clear()
        self.function_combo.addItem(self.tr("No function"), None)
        # Grouped by category (Transport, Hot cues, Loops, Effects...): a bold
        # heading that can't be picked, then its functions, indented.
        translate = translator("FunctionCategories")
        tags = sorted(function_names.FUNCTION_NAMES, key=lambda t: function_names.function_name(t).casefold())
        model_items = self.function_combo.model()
        for category, members in function_categories.grouped(tags):
            self.function_combo.insertSeparator(self.function_combo.count())
            self.function_combo.addItem(function_categories.category_label(category, translate).upper(), None)
            heading = model_items.item(self.function_combo.count() - 1)
            heading.setEnabled(False)
            font = heading.font()
            font.setBold(True)
            heading.setFont(font)
            for tag in members:
                self.function_combo.addItem("    " + function_names.function_name(tag), tag)
                self.function_combo.setItemData(self.function_combo.count() - 1, tag, Qt.ItemDataRole.ToolTipRole)

    def _show_columns(self) -> None:
        """A column's title only over fields shown (a knob has no light; nothing selected, no columns)."""
        for title, column_form in self._columns:
            shown = any(
                (item := column_form.itemAt(row, QFormLayout.ItemRole.FieldRole)) is not None
                and item.widget() is not None and not item.widget().isHidden()
                for row in range(column_form.rowCount())
            )
            title.setVisible(shown)

    def _show_control(self, control: model.SurfaceControl | None) -> None:
        self._loading = True
        try:
            many = [c for c in self.canvas.group if c.lit] if control is not None and len(self.canvas.group) > 1 else []
            self.group_label.setVisible(bool(many))
            if many:
                self.group_label.setText(
                    self.tr("{count} pads selected: colours, On press, volume, outputs and function go to all of them "
                            "(hot cues numbered in order, row by row, or column by column with one deck per column). "
                            "Name: {name} only.").format(count=len(many), name=control.name)
                )
            self.empty_hint.setVisible(control is None)
            raw = (self.message_combo, self.number_spin, self.channel_spin)
            for title, field in self._fields:
                visible = control is not None and (
                    field
                    not in (self.colour_row, self.colour_note, self.pressed_row, self.sound_row, self.sound_mode, self.sound_volume)
                    or control.lit
                )
                if field is self.sound_volume:
                    visible = visible and control is not None and control.sound is not None
                if field is self.sound_outputs:
                    visible = (
                        visible and control is not None and control.sound is not None
                        and (self.output_channels() > 2 or control.sound.outputs is not None)
                    )
                if field is self.deck_spread:
                    visible = control is not None and len(self.canvas.group) > 1
                if field is self.try_button:
                    visible = (
                        control is not None and control.lit and self.try_press is not None
                        and (control.sound is not None or bool(control.pressed_colour))
                    )
                if field is self.ring_combo:
                    visible = control is not None and control.turns_sounds and self._ring_of(control) is not None
                if field is self.find_ring_button:
                    visible = (
                        control is not None and control.kind == "encoder" and control.turns_sounds
                        and bool(self.surface.controller) and self.find_ring is not None
                        and self._ring_of(control) is None
                    )
                if field in (self.knob_job, self.knob_pad):
                    visible = control is not None and control.turns_sounds
                    if field is self.knob_pad:
                        visible = control is not None and (control.turns_sounds or control.presses_sounds)
                        visible = visible and control.sound_knob is not None
                if field is self.press_job:
                    visible = control is not None and control.presses_sounds
                if field is self.sampler_link:
                    visible = control is not None and self._sampler_panel_of(control) is not None
                if field in raw:
                    visible = visible and simple_mode.is_expert()
                elif field is self.midi_summary:
                    visible = visible and not simple_mode.is_expert()
                title.setVisible(visible and bool(title.text()))
                field.setVisible(visible)
            self._show_columns()
            if control is None:
                return
            self.control_name.setText(control.name)
            function = control.function(self.canvas.layer, self.canvas.deck)
            index = self.function_combo.findData(function.tag) if function else 0
            self.function_combo.setCurrentIndex(max(0, index))
            hot_cue = function is not None and function.tag == "cue_point"
            self.slot_spin.setRange(1 if hot_cue else 0, 16 if hot_cue else 15)
            self.slot_spin.setPrefix(self.tr("Hot cue ") if hot_cue else "")
            self.slot_spin.setValue((function.slot + 1 if hot_cue else function.slot) if function else 0)
            self.slot_spin.setEnabled(function is not None)
            self.kind_combo.setCurrentIndex(max(0, self.kind_combo.findData(control.kind)))
            self.width_spin.setValue(control.width)
            self.height_spin.setValue(control.height)
            self.message_combo.setCurrentIndex(max(0, self.message_combo.findData(control.event_type)))
            self.number_spin.setValue(control.number)
            self.channel_spin.setValue(control.channel)
            summary = (
                self.tr("Note {number} on channel {channel}")
                if control.event_type == model.NOTE
                else self.tr("Pitch Bend on channel {channel}")
                if control.event_type == model.PITCH_BEND
                else self.tr("Control Change {number} on channel {channel}")
            )
            self.number_spin.setEnabled(control.event_type != model.PITCH_BEND)  # Pitch Bend has no number
            self.midi_summary.setText(summary.format(number=control.number, channel=control.channel))
            for swatch in self.colour_buttons:
                swatch.setChecked(swatch.property("swatch") == control.colour)
            self._show_light_choices(control)
            sound = control.sound
            shaped = sound.shape.summary(translator("SoundShape")) if sound else ""
            name = self.tr("{name} · {shape}").format(name=sound.name, shape=shaped) if shaped else sound.name if sound else ""
            self.sound_label.setText(name or self.tr("None: drop a sound file on the pad"))
            self.sound_label.setToolTip(sound.path if sound else "")
            self.sound_remove.setVisible(sound is not None)
            self.sound_shape_button.setVisible(sound is not None)
            self._show_library_update()
            self.sound_mode.setCurrentIndex(max(0, self.sound_mode.findData(control.mode)))
            if sound:
                self.sound_volume.setValue(sound.volume)
                self._fill_sound_outputs(sound.outputs)
            if control.turns_sounds or control.presses_sounds:
                self._show_knob(control)
                self._show_ring(control)
        finally:
            self._loading = False

    def _selected(self) -> model.SurfaceControl | None:
        return None if self._loading else self.canvas.selected

    PREVIEW_KEY = ("shape-preview",)  # the sound heard while Listen is held in Shape the sound

    def shape_sound(self) -> bool:
        """Shape the sound…: the selected pad's sound (and every selected pad that has one) gets the shape set
        in the dialog. True when it changed."""
        from djmidi.gui.sound_shape_dialog import SoundShapeDialog

        control = self._selected()
        if control is None or control.sound is None:
            return False
        output = self.step_sampler.output if self.step_sampler is not None else None

        def listen(sound: sampler.PadSound) -> None:
            if output is not None:
                output.press(self.PREVIEW_KEY, dataclasses.replace(sound, mode=sampler.HOLD))

        def stop() -> None:
            if output is not None:
                output.sampler.stop(self.PREVIEW_KEY)

        dialog = SoundShapeDialog(control.sound, listen if output is not None else None, stop, self)
        accepted = self._run_shape_dialog(dialog)
        stop()
        if not accepted:
            return False
        shape = dialog.shape()
        changed = False
        for target in self._targets():
            if target.sound is not None and target.sound.shape != shape:
                target.sound = dataclasses.replace(target.sound, shape=shape)
                changed = True
        if changed:
            self._on_changed()
            self._show_control(control)
        return changed

    def _run_shape_dialog(self, dialog) -> bool:  # tests answer it
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _targets(self) -> list[model.SurfaceControl]:
        """What a colour, a press mode, a volume or outputs go to: every selected pad and button when
        several are selected, else the selected control."""
        control = self._selected()
        if control is None:
            return []
        group = [c for c in self.canvas.group if c.lit]
        return group if len(self.canvas.group) > 1 and control in group else [control]

    def select_matrix_pads(self) -> None:
        panel = self.canvas.selected_panel
        if panel is None:
            return
        pads = [c for c in self.surface.controls_of(panel.id) if c.lit]
        if pads:
            self.canvas.select_many(pads)

    def _choose_sound(self) -> None:
        control = self._selected()
        if control is None:
            return
        start = control.sound.path if control.sound else str(Path.home())
        filters = " ".join(f"*{suffix}" for suffix in sampler.AUDIO_SUFFIXES)
        path, _ = QFileDialog.getOpenFileName(self, self.tr("Choose a sound"), start, self.tr("Sounds ({filters})").format(filters=filters))
        if path:
            self.canvas.drop_sound(path, (control.panel, control.column, control.row))

    def _library_version(self, control: model.SurfaceControl) -> sampler.PadSound | None:
        """The pad's sound as its library sample now sets it, when that differs (mode, volume, trim, its shape when it
        has one); else None.
        The pad's own outputs are kept."""
        sound = control.sound
        if sound is None:
            return None
        sample = self.sample_at(sound.path)
        if sample is None:
            return None
        wanted = sample.pad_sound()
        shape = wanted.shape if not wanted.shape.plain else sound.shape  # a pad's own shape stays, unless the sample has one
        wanted = dataclasses.replace(sound, mode=wanted.mode, volume=wanted.volume, start=wanted.start, end=wanted.end, shape=shape)
        return wanted if wanted != sound else None

    def _show_library_update(self) -> None:
        group = [c for c in self.canvas.group if c.lit]  # not _targets(): it answers nothing while the panel loads
        selected = self.canvas.selected
        targets = [c for c in (group if len(group) > 1 and selected in group else [selected]) if c is not None and c.sound is not None]
        self.sound_refresh.setVisible(any(self._library_version(c) is not None for c in targets))
        self.sound_refresh.setToolTip(
            self.tr("The sample's mode, volume, trim or sound shape in your library differ from this pad's: bring them over")
        )

    def _update_from_library(self) -> None:
        changed = False
        for control in self._targets():
            wanted = self._library_version(control)
            if wanted is not None:
                control.sound, control.press_mode, changed = wanted, wanted.mode, True
        if changed:
            self._on_changed()

    def _choose_sample(self) -> None:
        """A library sample on the selected pad(s), with its own mode, volume and trim."""
        from djmidi.gui.sample_picker import SamplePicker

        targets = [c for c in self._targets() if c.lit]
        if not targets:
            return
        picker = SamplePicker(
            self.sample_library(), self.audition_sample, self.stop_audition, self.open_samples, parent=self
        )
        picker.exec()
        if picker.wants_library and self.open_samples is not None:
            self.open_samples()
            return
        sample = picker.chosen
        if sample is None:
            return
        for control in targets:
            self.canvas.drop_sound(sample.path, (control.panel, control.column, control.row), given=sample.pad_sound())
        if len(targets) > 1:
            self.canvas.select_many(targets)

    def _sound_bank_menu(self) -> QMenu:
        menu = QMenu(self)
        translate = translator("SoundBank")
        for group, sounds in sound_bank.groups():
            submenu = menu.addMenu(translate(group))
            for sound in sounds:
                action = submenu.addAction(sound_bank.label(sound, translate))
                action.triggered.connect(lambda _checked=False, name=sound.name: self._use_bank_sound(name))
        return menu

    def _use_bank_sound(self, name: str) -> None:
        """A ready-made sound on the selected pad(s): written to the workspace once, then a file like any other."""
        sound = sound_bank.find(name)
        targets = [c for c in self._targets() if c.lit]
        if sound is None or not targets:
            return
        try:
            path = sound_bank.write(sound)
        except OSError as error:
            QMessageBox.warning(self, self.tr("Ready-made sound"), self.tr("Could not write the sound: {error}").format(error=error))
            return
        for control in targets:
            self.canvas.drop_sound(str(path), (control.panel, control.column, control.row))
        if len(targets) > 1:
            self.canvas.select_many(targets)  # drop_sound selects the last pad: keep them all selected

    @property
    def sound_scene(self) -> str:
        """The scene whose pad sounds are shown ("" = Every scene, the default set)."""
        return self.sound_scene_combo.currentData() or ""

    def fill_sound_scenes(self, active: str = "") -> None:
        """The scenes offered (the app's, plus any a surface already has sounds for); `active` shown when given."""
        from djmidi.controller_sync import DEFAULT_SCENE

        chosen = active if active and active != DEFAULT_SCENE else self.sound_scene
        names = [name for name in self.scene_names() if name and name != DEFAULT_SCENE]
        names += sorted({name for s in self._surfaces for name in s.sound_sets} - set(names))
        if chosen and chosen not in names:
            names.append(chosen)  # the active scene, even before it has sync sets
        self.sound_scene_combo.blockSignals(True)
        self.sound_scene_combo.clear()
        self.sound_scene_combo.addItem(self.tr("Every scene"), "")
        for name in names:
            self.sound_scene_combo.addItem(name, name)
        self.sound_scene_combo.setCurrentIndex(max(self.sound_scene_combo.findData(chosen), 0))
        self.sound_scene_combo.blockSignals(False)
        self._on_sound_scene()

    def _on_sound_scene(self) -> None:
        scene = self.sound_scene
        before = dict(self.surface.sound_sets)
        self.surface.use_sound_scene(scene)
        if self.surface.sound_sets != before and self.surface.name:
            model.save(self.surface, self.directory())  # a scene left unchanged follows the default again
        own = self.surface.has_own_sounds(scene)
        self.sound_scene_default.setVisible(own)
        self.canvas.update()
        self._show_control(self.canvas.selected)

    def _follow_default_sounds(self) -> None:
        self.surface.follow_default_sounds(self.sound_scene)
        self._on_changed()
        self._on_sound_scene()

    def _choose_matrix_sounds(self) -> None:
        panel = self.canvas.selected_panel
        if panel is None:
            return
        filters = " ".join(f"*{suffix}" for suffix in sampler.AUDIO_SUFFIXES)
        paths, _ = QFileDialog.getOpenFileNames(
            self, self.tr("Choose the sounds of this matrix"), str(Path.home()), self.tr("Sounds ({filters})").format(filters=filters)
        )
        self.put_sounds_on_matrix(sorted(paths, key=lambda path: Path(path).name.casefold()), panel)

    def _choose_matrix_samples(self) -> None:
        from djmidi.gui import sample_picker

        panel = self.canvas.selected_panel
        if panel is None:
            return
        picker = sample_picker.SamplePicker(
            self.sample_library(), self.audition_sample, self.stop_audition, self.open_samples, parent=self, several=True
        )
        picker.exec()
        if picker.wants_library and self.open_samples is not None:
            self.open_samples()
            return
        if picker.chosen_many:
            self.put_samples_on_matrix(picker.chosen_many, panel)

    def put_samples_on_matrix(self, samples: list, panel: model.Panel) -> list[model.SurfaceControl]:
        """One sample per pad of the matrix, in the order given, each with its own mode, volume and trim."""
        if not samples:
            return []
        paths = [sample.path for sample in samples]
        given = {sample.path: sample.pad_sound() for sample in samples}
        filled = self.canvas.drop_sounds(paths, (panel.id, 0, 0), given)
        left = len(paths) - len(filled)
        text = self.tr("{count} sample(s) put on the pads.").format(count=len(filled))
        if left:
            text += " " + self.tr("{left} left out: the matrix is full.").format(left=left)
        self.touch_label.setText(text)
        return filled

    def put_sounds_on_matrix(self, paths: list[str], panel: model.Panel) -> list[model.SurfaceControl]:
        """One sound per pad of the matrix, from its first cell; says how many went in and what was left."""
        if not paths:
            return []
        filled = self.canvas.drop_sounds(paths, (panel.id, 0, 0))
        left = len(paths) - len(filled)
        text = self.tr("{count} sound(s) put on the pads.").format(count=len(filled))
        if left:
            text += " " + self.tr("{left} left out: the matrix is full.").format(left=left)
        self.touch_label.setText(text)
        return filled

    def _remove_sound(self) -> None:
        changed = False
        for control in self._targets():
            if control.sound is not None:
                control.sound, changed = None, True
        if changed:
            self._on_changed()

    def _show_knob(self, control: model.SurfaceControl) -> None:
        knob = control.sound_knob
        self.knob_job.setCurrentIndex(max(0, self.knob_job.findData(knob.job if knob else "")))
        self.press_job.setCurrentIndex(max(0, self.press_job.findData(knob.job if knob else "")))
        self.knob_pad.clear()
        self.knob_pad.addItem(self.tr("Every sound"), "")
        for pad in self.surface.controls:
            if pad.sound is not None and pad.lit:
                self.knob_pad.addItem(f"{pad.name} (♪ {pad.sound.name})", pad.name)
        if knob is not None and knob.pad and self.knob_pad.findData(knob.pad) < 0:
            self.knob_pad.addItem(self.tr("{pad} (no sound now)").format(pad=knob.pad), knob.pad)
        self.knob_pad.setCurrentIndex(max(0, self.knob_pad.findData(knob.pad if knob else "")))

    def _ring_of(self, control: model.SurfaceControl):
        """The ring of LEDs recorded around `control` (Check a Controller → Lights → Rings of LEDs…), else None."""
        from djmidi.atelier import led_data
        from djmidi.pad_sounds import ring_for

        if not self.surface.controller:
            return None
        records = led_data.rings(self.surface.controller, Path(self.directory()))
        return ring_for(records, control.channel, control.number)

    def _show_ring(self, control: model.SurfaceControl) -> None:
        ring = self._ring_of(control) if control.turns_sounds else None
        self.ring_combo.clear()
        if ring is None:
            return
        unset = self.tr("Where its sound stands") if control.sound_knob is not None else self.tr("Not lit by the app")
        self.ring_combo.addItem(unset, None)
        self.ring_combo.addItem(self.tr("Off"), 0)
        middle = (ring.positions + 1) // 2
        for led in range(1, ring.positions + 1):
            label = self.tr("LED {led} of {count}").format(led=led, count=ring.positions)
            if led == middle:
                label = self.tr("LED {led} of {count} (middle)").format(led=led, count=ring.positions)
            self.ring_combo.addItem(label, led)
        self.ring_combo.setCurrentIndex(max(0, self.ring_combo.findData(control.ring_led)))

    def _find_ring(self) -> None:
        if self.find_ring is not None and self.surface.controller:
            self.find_ring(self.surface.controller)

    def refresh_control(self) -> None:
        """The selected control's settings shown again (LED data recorded elsewhere, e.g. a ring found)."""
        self._update_rings()
        self._show_control(self.canvas.selected)

    def _set_ring(self) -> None:
        control = self._selected()
        if control is None:
            return
        led = self.ring_combo.currentData()
        if led != control.ring_led:
            control.ring_led = led
            self._on_changed()

    def _set_knob(self) -> None:
        control = self._selected()
        if control is None or not (control.turns_sounds or control.presses_sounds):
            return
        job = self.knob_job.currentData() if control.turns_sounds else self.press_job.currentData()
        pad = self.knob_pad.currentData() or "" if control.sound_knob is not None else ""
        knob = model.SoundKnob(job, pad) if job else None
        if knob != control.sound_knob:
            control.sound_knob = knob
            self._on_changed()
            self._show_knob(control)  # "Of" offered once it acts on the sounds
            self._show_ring(control)  # "where its sound stands" is offered once it turns a sound

    def _set_sound_options(self) -> None:
        """On press (the pressed colour's and the sound's one mode) and the sound's volume."""
        control = self._selected()
        if control is None:
            return
        mode, volume = self.sound_mode.currentData(), self.sound_volume.value()
        # only what was changed goes to the other selected pads: their own volumes stay when the mode changes
        new_mode = control.mode != mode or control.press_mode != mode
        new_volume = control.sound is not None and control.sound.volume != volume
        changed = False
        for target in self._targets():
            if new_mode and target.press_mode != mode:
                target.press_mode, changed = mode, True
            if target.sound is not None:
                sound = target.sound
                wanted = dataclasses.replace(
                    sound, mode=mode if new_mode else sound.mode, volume=volume if new_volume else sound.volume
                )
                if wanted != sound:
                    target.sound, changed = wanted, True
        if changed:
            self._on_changed()

    def _fill_sound_outputs(self, chosen: int | None) -> None:
        self.sound_outputs.clear()
        self.sound_outputs.addItem(self.tr("As in Preferences"), None)
        pairs = set(range(0, max(self.output_channels(), 2) - 1, 2)) | ({chosen} if chosen is not None else set())
        for first in sorted(pairs):
            label = self.tr("Outputs {first}-{second}").format(first=first + 1, second=first + 2)
            if (where := output_names.place(self.output_device(), first, translator("OutputNames"))) is not None:
                label = self.tr("Outputs {first}-{second} · {place}").format(first=first + 1, second=first + 2, place=where)
            self.sound_outputs.addItem(label, first)
        self.sound_outputs.setCurrentIndex(max(self.sound_outputs.findData(chosen), 0) if chosen is not None else 0)

    def _set_sound_outputs(self) -> None:
        outputs = self.sound_outputs.currentData()
        changed = False
        for control in self._targets():
            if control.sound is not None and outputs != control.sound.outputs:
                control.sound, changed = dataclasses.replace(control.sound, outputs=outputs), True
        if changed:
            self._on_changed()

    def _try(self, down: bool) -> None:
        """A press (down) or a release of the selected pad, as if from the controller."""
        control = self._selected()
        if control is None or self.try_press is None:
            return
        event_type, channel, number = control.message()
        value = 127 if down else 0
        self.try_press(event_type, channel, number, value, self.surface.controller or None)
        if down:
            self.canvas.flash(control)

    def _set_name(self) -> None:
        control = self._selected()
        if control is not None and self.control_name.text().strip():
            previous, control.name = control.name, self.control_name.text().strip()
            for knob in self.surface.controls:  # the knobs turning this pad follow its new name
                if knob.sound_knob is not None and knob.sound_knob.pad == previous and previous != control.name:
                    knob.sound_knob = model.SoundKnob(knob.sound_knob.job, control.name)
            self._on_changed()

    def _set_function(self) -> None:
        control = self._selected()
        if control is None:
            return
        tag = self.function_combo.currentData()
        previous = control.function(self.canvas.layer, self.canvas.deck)
        value = self.slot_spin.value()
        if previous is None or previous.tag != tag:
            value = 0  # another function: its first slot
        elif tag == "cue_point":
            value -= 1  # shown as the hot cue number
        # several selected: the same function on each, hot cues numbered on from this one; on the shown deck,
        # or one deck per column (row) of the selection
        group = self.canvas.group if len(self.canvas.group) > 1 and control in self.canvas.group else [control]
        spread = self.deck_spread.currentData() if len(group) > 1 else model.SHOWN_DECK
        panels = [panel.id for panel in self.surface.panels]
        model.assign_function(group, panels, self.canvas.layer, self.canvas.deck, tag, value, spread)
        self._on_changed()

    def _set_message(self, _value: int) -> None:
        control = self._selected()
        if control is None:
            return
        self.surface.learn(
            control, self.message_combo.currentData(), self.channel_spin.value(), self.number_spin.value()
        )
        self._on_changed()

    def _set_kind(self) -> None:
        control = self._selected()
        if control is not None:
            self.surface.set_kind(control, self.kind_combo.currentData())
            self._on_changed()

    # the real controller
    def _start_listening(self) -> bool:
        if self.listen():
            return True
        self.touch_label.setText(self.tr("No MIDI input is open: plug in your controller, then try again."))
        return False

    def _on_learn_toggled(self, checked: bool) -> None:
        if not checked:
            self.learn_button.setText(self.tr("Learn from the controller"))
            return
        if self.canvas.selected is None or not self._start_listening():
            self.learn_button.setChecked(False)
            return
        self.learn_button.setText(self.tr("Listening… press a control"))
        self.touch_label.setText(self.tr("Press or turn the control on your controller now."))

    def _show_learned(self) -> None:
        """The message fields that just changed stand out for a moment."""
        accent = theme_colors()["accent"]
        fields = (self.message_combo, self.number_spin, self.channel_spin, self.midi_summary)
        for field in fields:
            field.setStyleSheet(f"border:2px solid {accent};border-radius:4px")
        QTimer.singleShot(LEARNED_MS, lambda: [field.setStyleSheet("") for field in fields])

    def _on_touch_toggled(self, checked: bool) -> None:
        if checked and not self._start_listening():
            self.touch_checkbox.setChecked(False)

    def feed_event(self, event) -> bool:
        """A live MIDI event while the Designer is on screen: learn it,
        select the control that sends it, or add one. True when used."""
        if event.direction != "in" or not (self.isVisible() or self.full_screen) or event.event_type not in (model.NOTE, model.CC, model.PITCH_BEND):
            return False
        try:
            channel, number, value = int(event.channel), int(event.data1), int(event.data2)
        except (TypeError, ValueError):
            return False
        if event.event_type == model.NOTE and value == 0:
            return False  # a release
        message = self._message_text(event.event_type, channel, number)
        control = self.canvas.selected
        if self.learn_button.isChecked() and control is not None:
            self.learn_button.setChecked(False)
            self.surface.learn(control, event.event_type, channel, number)
            if not self.surface.controller:
                self.surface.controller = controller_for_port(getattr(event, "port", "")) or ""
            self.touch_label.setText(self.tr("{name} now sends {message}.").format(name=control.name, message=message))
            self._on_changed()
            self.canvas.flash(control)
            self._show_learned()
            return True
        found = self.surface.find(event.event_type, channel, number)
        if found is not None:
            if found is not control:
                self.canvas.select(found)
            self.canvas.flash(found)
            self.touch_label.setText(self.tr("{message}: {name}").format(message=message, name=found.name))
            return True
        if self.touch_checkbox.isChecked():
            added = self.surface.add_touched(event.event_type, channel, number, translator("Surface"))
            if added is None:
                self.touch_label.setText(self.tr("The surface is full: remove a control or start a new surface."))
                return True
            self._on_changed()
            self.canvas.select(added)
            self.canvas.flash(added)
            self.touch_label.setText(self.tr("{message}: {name} added.").format(message=message, name=added.name))
            return True
        self.touch_label.setText(
            self.tr(
                "{message}: no control sends it yet. Select one and click Learn from the controller, "
                "or tick Add each control I touch."
            ).format(message=message)
        )
        return False

    def _message_text(self, event_type: str, channel: int, number: int) -> str:
        if event_type == model.NOTE:
            return self.tr("Note {number}, channel {channel}").format(number=number, channel=channel)
        if event_type == model.PITCH_BEND:
            return self.tr("Pitch Bend, channel {channel}").format(channel=channel)
        return self.tr("CC {number}, channel {channel}").format(number=number, channel=channel)

    def feature_of(self, control: model.SurfaceControl) -> Feature | None:
        """The real controller's feature `control` stands for (same message on
        the surface's controller), or None for a surface drawn by hand."""
        if self.surface.controller not in catalog.CONTROLLER_NAMES:
            return None
        return feature_for_message(self.surface.controller, control.event_type, control.channel, control.number)

    def _show_light_choices(self, control: model.SurfaceControl) -> None:
        """Named colours when the controller's chart has them, else the app's
        swatches; the note says whether the real pad lights up."""
        feature = self.feature_of(control)
        led = feature.led if feature is not None else None
        named = {name: value for value, name in reversed(led.colours)} if led is not None else {}
        while self._named_layout.count():
            item = self._named_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()  # gone now, not at the next turn of the event loop
                widget.deleteLater()
        self.named_buttons = {}
        for name, value in sorted(named.items(), key=lambda item: item[1]):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setProperty("chip", True)
            icon = colour_swatch(name)
            if icon is not None:
                button.setIcon(icon)
            button.setChecked(control.colour == light_colour(name) and control.light == value)
            button.setToolTip(self.tr("Lights the pad in {colour} on your controller").format(colour=name))
            button.clicked.connect(lambda _checked=False, n=name: self.choose_named_colour(n))
            self._named_layout.addWidget(button)
            self.named_buttons[name] = button
        self._show_pressed_choices(control, named)
        self.app_swatches.setVisible(not named)
        self.named_colours.setVisible(bool(named))
        self.find_colours_button.setVisible(led is not None and not named)
        if led is None:
            self.colour_note.setText(self.tr("Shown in the app only."))
        elif named:
            self.colour_note.setText(self.tr("Lights the pad on your controller too."))
        else:
            self.colour_note.setText(self.tr("Lights the pad on your controller; its colours have no names yet."))

    def _show_pressed_choices(self, control: model.SurfaceControl, named: dict[str, int]) -> None:
        """The colours a press can show: the controller's named ones (each lights the real pad), else the app's."""
        while self._pressed_layout.count():
            item = self._pressed_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()  # gone now, not at the next turn of the event loop
                widget.deleteLater()
        self.pressed_buttons = {}
        same = QPushButton(self.tr("Unchanged"))
        same.setToolTip(self.tr("A press keeps its colour at rest"))
        choices: list[tuple[QPushButton, str, int | None]] = [(same, "", None)]
        if named:
            for name, value in sorted(named.items(), key=lambda item: item[1]):
                button = QPushButton(name)
                icon = colour_swatch(name)
                if icon is not None:
                    button.setIcon(icon)
                button.setToolTip(self.tr("A press lights the pad in {colour}").format(colour=name))
                choices.append((button, light_colour(name), value))
        else:
            for colour in model.COLOURS:
                button = QPushButton()
                button.setFixedSize(22, 22)
                button.setStyleSheet(
                    f"QPushButton{{background:{colour};border:2px solid transparent;border-radius:5px;padding:0}}"
                    "QPushButton:checked{border-color:palette(text)}"
                )
                button.setToolTip(self.tr("Colour {colour} when pressed").format(colour=colour))
                choices.append((button, colour, None))
        for button, colour, value in choices:
            button.setCheckable(True)
            if button.text():
                button.setProperty("chip", True)
            button.setChecked(control.pressed_colour == colour and (value is None or control.pressed_light == value))
            button.clicked.connect(lambda _checked=False, c=colour, v=value: self.choose_pressed_colour(c, v))
            self._pressed_layout.addWidget(button)
            self.pressed_buttons[colour] = button

    def choose_pressed_colour(self, colour: str, value: int | None = None) -> None:
        """Its colour while pressed ("" = unchanged); the real pad shows it a moment, then its colour at rest."""
        control = self._selected()
        if control is None:
            return
        for target in self._targets():
            target.pressed_colour, target.pressed_light = colour, (value if colour else None)
        feature = self.feature_of(control)
        if colour and feature is not None and feature.led is not None:
            from djmidi.pad_sounds import pressed_light, rest_light

            def show(light: tuple[int, str]) -> None:
                value, shade = light
                self.light_pad(feature, value, shade or (LIT if value != feature.led.off_value else None))

            show(pressed_light(control, feature))
            QTimer.singleShot(PRESS_PREVIEW_MS, lambda: show(rest_light(control, feature)))
        self._on_changed()
        self._show_light_choices(control)

    def choose_named_colour(self, name: str) -> bool:
        """A colour of the controller's chart: drawn here, lit on the real pad and the virtual ones."""
        control = self._selected()
        feature = self.feature_of(control) if control is not None else None
        if control is None or feature is None or feature.led is None:
            return False
        value = next((v for v, n in feature.led.colours if n == name), None)
        if value is None:
            return False
        clear = control.colour == light_colour(name) and control.light == value
        for target in self._targets():
            target_feature = feature if target is control else self.feature_of(target)
            if target_feature is None or target_feature.led is None:
                continue
            target_value = next((v for v, n in target_feature.led.colours if n == name), None)
            if clear or target_value is None:
                target.colour, target.light = "", None
                self.light_pad(target_feature, target_feature.led.off_value, None)
            else:
                target.colour, target.light = light_colour(name), target_value
                self.light_pad(target_feature, target_value, target.colour)
        self._on_changed()
        self._show_light_choices(control)
        return True

    def _set_colour(self, colour: str) -> None:
        control = self._selected()
        if control is None:
            return
        chosen = "" if control.colour == colour else colour
        for target in self._targets():
            target.colour, target.light = chosen, None
            feature = self.feature_of(target)
            if feature is not None and feature.led is not None:
                # no colour names yet: the pad lights in its usual colour
                self.light_pad(feature, feature.led.on_value if chosen else feature.led.off_value, chosen or None)
        self._on_changed()

    def add_matrix(self, columns: int, rows: int) -> model.Panel:
        panel = self.surface.add_panel(columns, rows)
        self.canvas.place_below(panel)
        self.canvas.refit()
        self._on_changed()
        self.canvas.select_panel(panel)
        return panel

    def add_template_matrix(self, key: str) -> model.Panel:
        """A filled matrix (`surface_templates.MATRICES`), its functions on the deck shown at the top."""
        panel = surface_templates.add_matrix(
            self.surface, key, self.canvas.deck, translate=translator("SurfaceTemplates")
        )
        self.canvas.place_below(panel)
        self.canvas.refit()
        self._on_changed()
        self.canvas.select_panel(panel)
        return panel

    def add_custom_matrix(self) -> model.Panel | None:
        size = self.ask_matrix_size()
        if size is None:
            return None
        panel = self.add_matrix(*size[:2])
        if size[2]:
            panel.name = size[2]
            self._on_changed()
            self.canvas.select_panel(panel)
        return panel

    def ask_matrix_size(self) -> tuple[int, int, str] | None:
        """(columns, rows, name) from a small dialog; None when cancelled (tests replace it)."""
        dialog = QDialog(self)
        dialog.setWindowTitle(self.tr("New matrix"))
        form = QFormLayout(dialog)
        name = QLineEdit()
        name.setPlaceholderText(self.tr("e.g. Deck 1 pads"))
        columns = QSpinBox()
        columns.setRange(1, model.MAX_SIZE)
        columns.setValue(4)
        rows = QSpinBox()
        rows.setRange(1, model.MAX_SIZE)
        rows.setValue(2)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(self.tr("Name"), name)
        form.addRow(self.tr("Columns"), columns)
        form.addRow(self.tr("Rows"), rows)
        form.addRow(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return columns.value(), rows.value(), name.text().strip()

    def _show_panel(self, panel: model.Panel | None) -> None:
        self.panel_box.setVisible(panel is not None)
        self.settings_box.setVisible(panel is None)
        if panel is None:
            return
        self._loading = True
        try:
            self.panel_name.setText(panel.name)
            least_columns, least_rows = self.surface.smallest_size(panel.id)
            self.panel_columns.setMinimum(least_columns)
            self.panel_rows.setMinimum(least_rows)
            self.panel_columns.setValue(panel.columns)
            self.panel_rows.setValue(panel.rows)
            for swatch in self.panel_colour_buttons:
                swatch.setChecked(swatch.property("swatch") == panel.colour)
            last = len(self.surface.panels) < 2
            self.panel_remove.setEnabled(not last)
            self.panel_remove.setToolTip(
                self.tr("A surface keeps at least one matrix") if last else self.tr("Removes this matrix and its controls")
            )
            self._show_sampler(panel)
        finally:
            self._loading = False

    # sampler (a matrix whose pads switch steps a light runs along: djmidi.step_sampler)
    _DIRECTIONS = (
        (model.ACROSS, QT_TRANSLATE_NOOP("SurfaceDesigner", "Left to right: each row is a sound")),
        (model.DOWN, QT_TRANSLATE_NOOP("SurfaceDesigner", "Top to bottom: each column is a sound")),
    )
    _STEP_LENGTHS = (
        (0, QT_TRANSLATE_NOOP("SurfaceDesigner", "Automatic: one run = about a bar")),
        (1, QT_TRANSLATE_NOOP("SurfaceDesigner", "A beat")),
        (2, QT_TRANSLATE_NOOP("SurfaceDesigner", "Half a beat")),
        (3, QT_TRANSLATE_NOOP("SurfaceDesigner", "A third of a beat (triplets)")),
        (4, QT_TRANSLATE_NOOP("SurfaceDesigner", "A quarter of a beat")),
    )

    _SWINGS = (
        (50, QT_TRANSLATE_NOOP("SurfaceDesigner", "None: straight")),
        (55, QT_TRANSLATE_NOOP("SurfaceDesigner", "A touch (55%)")),
        (60, QT_TRANSLATE_NOOP("SurfaceDesigner", "Light (60%)")),
        (66, QT_TRANSLATE_NOOP("SurfaceDesigner", "Shuffle (66%, triplets)")),
        (75, QT_TRANSLATE_NOOP("SurfaceDesigner", "Heavy (75%)")),
    )

    def _build_sampler_rows(self, form: QFormLayout) -> None:
        self.sampler_check = QCheckBox(self.tr("Play it as a sampler"))
        self.sampler_check.setToolTip(
            self.tr("A light runs along its pads in time; each pad you switch on plays the sound of its row or column")
        )
        self.sampler_check.toggled.connect(self._set_sampler)
        form.addRow(self.sampler_check)
        rows = form  # its rows, shown only for a sampler (`_sampler_fields`)
        self._sampler_form = form
        self.sampler_play = chip(QPushButton(self.tr("Play")), "play")
        self.sampler_play.setToolTip(self.tr("Starts or stops the light running along the steps"))
        self.sampler_play.clicked.connect(self.toggle_sampler)
        self.sampler_rec = chip(QPushButton(self.tr("● Rec")))
        self.sampler_rec.setCheckable(True)
        self.sampler_rec.setToolTip(
            self.tr("While it plays, the pads you play sound at once and go on the nearest step: each pass adds to the loop")
        )
        self.sampler_rec.toggled.connect(self._set_recording)
        self.sampler_accent = chip(QPushButton(self.tr("Accent")))
        self.sampler_accent.setCheckable(True)
        self.sampler_accent.setToolTip(
            self.tr("While it is down, a pad you press accents its step (louder); press again to take the accent off")
        )
        self.sampler_accent.toggled.connect(lambda _on: self._show_sampler(self.canvas.selected_panel))
        self.sampler_roll = chip(QPushButton(self.tr("Roll")))
        self.sampler_roll.setToolTip(
            self.tr("Hold it while the sampler plays: the steps from where it is repeat (a loop roll); let go and it is back in time")
        )
        self.sampler_roll.pressed.connect(lambda: self._roll_here(True))
        self.sampler_roll.released.connect(lambda: self._roll_here(False))
        self.sampler_clear = chip(QPushButton(self.tr("Clear the steps")), "delete")
        self.sampler_clear.setToolTip(self.tr("Switches every step of this matrix off"))
        self.sampler_clear.clicked.connect(self.clear_steps)
        # the sampler as a machine: a faceplate, a screen (tempo, what it does) and its keys
        buttons = hardware.MachineFrame(self.tr("Sampler"), classic="section")
        self.sampler_machine = buttons
        body = QVBoxLayout(buttons.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)
        self.sampler_screen = hardware.machine_only(hardware.LcdScreen())
        self.sampler_screen_tempo = self.sampler_screen.add_line(20)
        self.sampler_screen_state = self.sampler_screen.add_line(10)
        body.addWidget(self.sampler_screen)
        keys = FlowLayout()
        for button, role in ((self.sampler_play, "play"), (self.sampler_rec, None), (self.sampler_accent, None), (self.sampler_roll, None), (self.sampler_clear, "delete")):
            keys.addWidget(hardware.hardware_key(chip(button, role)))
        keys.addWidget(help_button(self, *help_texts.SAMPLER))
        body.addLayout(keys)
        rows.addRow(buttons)
        self._sampler_section = buttons
        self.sampler_hint = QLabel()  # what it holds and the next step, right under its buttons
        self.sampler_hint.setWordWrap(True)
        self.sampler_hint.setProperty("hint", True)
        self._wrapped_hints = _WholeFlow(self)
        self.sampler_hint.installEventFilter(self._wrapped_hints)
        buttons.installEventFilter(self._wrapped_hints)
        rows.addRow(self.sampler_hint)
        # its patterns: several sets of steps, switched live (from the next pass while it plays)
        self.sampler_patterns = QWidget()
        pattern_row = QHBoxLayout(self.sampler_patterns)
        pattern_row.setContentsMargins(0, 0, 0, 0)
        self.pattern_buttons: list[QPushButton] = []
        for index in range(model.PATTERNS):
            button = chip(QPushButton(str(index + 1)))
            button.setCheckable(True)
            button.clicked.connect(lambda _checked=False, i=index: self.choose_pattern(i))
            pattern_row.addWidget(button)
            self.pattern_buttons.append(button)
        pattern_row.addStretch(1)
        rows.addRow(self.tr("Patterns"), self.sampler_patterns)
        # its song: patterns one pass each, in the order built here (A A B C…), then from the start again
        self.sampler_song = QWidget()
        song_box = QVBoxLayout(self.sampler_song)
        song_box.setContentsMargins(0, 0, 0, 0)
        self.song_label = QLabel()
        self.song_label.setWordWrap(True)
        song_box.addWidget(self.song_label)
        song_buttons = QWidget()
        song_flow = FlowLayout(song_buttons)
        song_flow.setContentsMargins(0, 0, 0, 0)
        song_box.addWidget(song_buttons)
        song_buttons.installEventFilter(self._wrapped_hints)
        self.song_add_buttons: list[QPushButton] = []
        for index in range(model.PATTERNS):
            button = chip(QPushButton(self.tr("+ {n}").format(n=index + 1)))
            button.setToolTip(self.tr("Add a pass of pattern {n} at the end of the song").format(n=index + 1))
            button.clicked.connect(lambda _checked=False, i=index: self.add_to_song(i))
            song_flow.addWidget(button)
            self.song_add_buttons.append(button)
        self.song_remove = chip(QPushButton(self.tr("Remove the last")))
        self.song_remove.setToolTip(self.tr("Takes the last pass out of the song"))
        self.song_remove.clicked.connect(lambda: self.remove_from_song())
        song_flow.addWidget(self.song_remove)
        self.song_play = chip(QPushButton(self.tr("Play the song")))
        self.song_play.setCheckable(True)
        self.song_play.setToolTip(
            self.tr("On: the patterns follow the song by themselves, one pass each; off: the pattern you pick plays on")
        )
        self.song_play.toggled.connect(self.set_song_on)
        song_flow.addWidget(self.song_play)
        self.sampler_song.installEventFilter(self._wrapped_hints)
        rows.addRow(self.tr("Song"), self.sampler_song)
        self.sampler_song_with = QComboBox()
        self.sampler_song_with.setToolTip(
            self.tr("A button of your controller that plays the song or stops following it; lit while the song plays")
        )
        self.sampler_song_with.activated.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Song with"), self.sampler_song_with)
        # its sounds, one chip per lane: click to silence it live, click again to bring it back
        self.sampler_sounds = QWidget()
        self._sound_flow = FlowLayout(self.sampler_sounds)
        self._sound_flow.setContentsMargins(0, 0, 0, 0)
        self.sound_buttons: list[QPushButton] = []
        self.sampler_sounds.installEventFilter(self._wrapped_hints)
        rows.addRow(self.tr("Sounds"), self.sampler_sounds)
        # its lights on the real controller: the recorded chart's colours, for the whole grid at once
        self.sampler_step_colour = QComboBox()
        self.sampler_step_colour.setToolTip(self.tr("The colour of a step switched on, on every pad of this matrix"))
        self.sampler_step_colour.activated.connect(lambda _i: self._set_sampler_colours())
        rows.addRow(self.tr("Steps switched on"), self.sampler_step_colour)
        self.sampler_light_colour = QComboBox()
        self.sampler_light_colour.setToolTip(
            self.tr("The colour of the light running along the steps; a step that would look the same goes out as it passes")
        )
        self.sampler_light_colour.activated.connect(lambda _i: self._set_sampler_colours())
        rows.addRow(self.tr("Running light"), self.sampler_light_colour)
        self.sampler_direction = QComboBox()
        for key, text in self._DIRECTIONS:
            self.sampler_direction.addItem(self.tr(text), key)
        self.sampler_direction.currentIndexChanged.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Steps run"), self.sampler_direction)
        self.sampler_length = QComboBox()
        for value, text in self._STEP_LENGTHS:
            self.sampler_length.addItem(self.tr(text), value)
        self.sampler_length.currentIndexChanged.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("A step lasts"), self.sampler_length)
        self.sampler_swing = QComboBox()
        for value, text in self._SWINGS:
            self.sampler_swing.addItem(self.tr(text), value)
        self.sampler_swing.setToolTip(self.tr("Every second step comes a little late: the groove of a shuffle"))
        self.sampler_swing.currentIndexChanged.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Swing"), self.sampler_swing)
        # a sound's own swing: the hi-hat shuffles, the kick stays straight
        self.sampler_sound_swing = QWidget()
        sound_swing_row = QHBoxLayout(self.sampler_sound_swing)
        sound_swing_row.setContentsMargins(0, 0, 0, 0)
        self.swing_sound = QComboBox()
        self.swing_sound.setToolTip(self.tr("The sound whose swing you set"))
        self.swing_sound.currentIndexChanged.connect(lambda _i: self._show_lane_swing())
        self.swing_of_sound = QComboBox()
        self.swing_of_sound.addItem(self.tr("Like the sampler"), None)
        for value, text in self._SWINGS:
            self.swing_of_sound.addItem(self.tr(text), value)
        self.swing_of_sound.setToolTip(self.tr("This sound's own swing; the other sounds keep the sampler's"))
        self.swing_of_sound.activated.connect(lambda _i: self.set_lane_swing())
        sound_swing_row.addWidget(self.swing_sound, 1)
        sound_swing_row.addWidget(self.swing_of_sound, 1)
        rows.addRow(self.tr("Swing of a sound"), self.sampler_sound_swing)
        self.sampler_tempo = QDoubleSpinBox()
        self.sampler_tempo.setRange(MIN_SET_BPM, MAX_SET_BPM)
        self.sampler_tempo.setDecimals(1)
        self.sampler_tempo.setSuffix(" BPM")
        self.sampler_tempo.setValue(IDLE_TEMPO)
        self.sampler_tempo.setToolTip(self.tr("The tempo of the samplers when the MIDI Clock has no master"))
        self.sampler_tempo.valueChanged.connect(self._set_sampler_tempo)
        rows.addRow(self.tr("Tempo"), self.sampler_tempo)
        self.sampler_start_with = QComboBox()
        self.sampler_start_with.setToolTip(
            self.tr("A button of your controller that starts and stops this sampler (outside the matrix)")
        )
        self.sampler_start_with.activated.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Start / stop with"), self.sampler_start_with)
        self.sampler_next_with = QComboBox()
        self.sampler_next_with.setToolTip(
            self.tr("A button of your controller that moves to the next pattern with steps, from the next pass")
        )
        self.sampler_next_with.activated.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Next pattern with"), self.sampler_next_with)
        self.sampler_mute_with = QComboBox()
        self.sampler_mute_with.setToolTip(
            self.tr("A matrix of buttons of your controller: its first button mutes or brings back the first sound, "
                    "the second the second sound…; each stays lit while its sound plays")
        )
        self.sampler_mute_with.activated.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Mute sounds with"), self.sampler_mute_with)
        self.sampler_roll_length = QComboBox()
        for quarters, text in self._ROLL_LENGTHS:
            self.sampler_roll_length.addItem(self.tr(text), quarters)
        self.sampler_roll_length.setToolTip(self.tr("How much a roll repeats while you hold Roll"))
        self.sampler_roll_length.activated.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Roll length"), self.sampler_roll_length)
        self.sampler_roll_with = QComboBox()
        self.sampler_roll_with.setToolTip(
            self.tr("A button of your controller: held, the steps from where the sampler is repeat; let go, it is back in time")
        )
        self.sampler_roll_with.activated.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Roll with"), self.sampler_roll_with)
        looper = self._build_looper_rows(rows)
        self._sampler_fields = [
            buttons, self.sampler_step_colour, self.sampler_light_colour, self.sampler_direction, self.sampler_length, self.sampler_swing, self.sampler_tempo, self.sampler_start_with, self.sampler_hint,
            self.sampler_patterns, self.sampler_song, self.sampler_song_with, self.sampler_sound_swing, self.sampler_sounds,
            self.sampler_next_with, self.sampler_mute_with,
            self.sampler_roll_length, self.sampler_roll_with,
            *looper,
        ]
        self._show_sampler_rows(False)
        self._sampler_tempo_timer = QTimer(self, interval=250, timeout=self._show_sampler_tempo)

    _ROLL_LENGTHS = (
        (2, QT_TRANSLATE_NOOP("SurfaceDesigner", "Half a beat")),
        (4, QT_TRANSLATE_NOOP("SurfaceDesigner", "1 beat")),
        (8, QT_TRANSLATE_NOOP("SurfaceDesigner", "2 beats")),
    )

    _LOOP_LENGTHS = (
        (0, QT_TRANSLATE_NOOP("SurfaceDesigner", "Automatic: one run of the sampler")),
        (1, QT_TRANSLATE_NOOP("SurfaceDesigner", "1 bar")),
        (2, QT_TRANSLATE_NOOP("SurfaceDesigner", "2 bars")),
        (4, QT_TRANSLATE_NOOP("SurfaceDesigner", "4 bars")),
        (8, QT_TRANSLATE_NOOP("SurfaceDesigner", "8 bars")),
    )

    def _build_looper_rows(self, rows: QFormLayout) -> list[QWidget]:
        """The looper (djmidi.audio_looper): what the pads and samplers play, recorded and looped, with layers."""
        self.loop_record = QPushButton(self.tr("Record a loop"))
        self.loop_record.setToolTip(
            self.tr("Records what the pads and the samplers play, from the next bar, then plays it in a loop")
        )
        self.loop_record.clicked.connect(self.record_loop)
        self.loop_layer = QPushButton(self.tr("Add a layer"))
        self.loop_layer.setToolTip(self.tr("What you play over the loop for one turn goes on top of it"))
        self.loop_layer.clicked.connect(self.layer_loop)
        self.loop_play = QPushButton(self.tr("Play the loop"))
        self.loop_play.setToolTip(self.tr("Plays or stops the loop (it is kept)"))
        self.loop_play.clicked.connect(self.toggle_loop)
        self.loop_undo = QPushButton(self.tr("Undo the last layer"))
        self.loop_undo.setToolTip(self.tr("Takes the last layer away; the first take too when it is the only one"))
        self.loop_undo.clicked.connect(self.undo_loop)
        self.loop_save = QPushButton(self.tr("Save as a sample"))
        self.loop_save.setToolTip(
            self.tr("Writes the loop as a WAV file in your workspace and adds it to Music › Samples, ready for a pad")
        )
        self.loop_save.clicked.connect(self.save_loop)
        self.loop_clear = QPushButton(self.tr("Clear the loop"))
        self.loop_clear.setToolTip(self.tr("Forgets the loop and every layer"))
        self.loop_clear.clicked.connect(self.clear_loop)
        section = hardware.MachineFrame(self.tr("Loop what plays"), classic="section")
        self.loop_machine = section
        body = QVBoxLayout(section.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)
        self.loop_screen = hardware.machine_only(hardware.LcdScreen())
        self.loop_screen_state = self.loop_screen.add_line(18)
        self.loop_screen_detail = self.loop_screen.add_line(10)
        self.loop_screen_bar = hardware.LcdBar()
        self.loop_screen.add_widget(self.loop_screen_bar)
        body.addWidget(self.loop_screen)
        keys = FlowLayout()
        for button, role in ((self.loop_record, "add"), (self.loop_layer, "add"), (self.loop_play, "play"), (self.loop_undo, "undo"),
                             (self.loop_save, "save"), (self.loop_clear, "clean")):
            keys.addWidget(hardware.hardware_key(chip(button, role)))
        keys.addWidget(help_button(self, *help_texts.LOOPER))
        body.addLayout(keys)
        self._whole_flow = _WholeFlow(self)
        section.installEventFilter(self._whole_flow)
        self._loop_section = section
        rows.addRow(section)
        self.loop_length = QComboBox()
        for value, text in self._LOOP_LENGTHS:
            self.loop_length.addItem(self.tr(text), value)
        self.loop_length.currentIndexChanged.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Loop length"), self.loop_length)
        self.loop_tempo_change = QComboBox()
        self.loop_tempo_change.addItem(self.tr("Keep its pitch"), True)
        self.loop_tempo_change.addItem(self.tr("Like a record: its pitch moves too"), False)
        self.loop_tempo_change.setToolTip(
            self.tr("When the clock's tempo moves, the loop speeds up or slows down to stay on the beat: "
                    "its pitch stays where it was, or moves with the speed like a record")
        )
        self.loop_tempo_change.activated.connect(lambda _i: self._set_loop_keeps_pitch(bool(self.loop_tempo_change.currentData())))
        rows.addRow(self.tr("When the tempo changes"), self.loop_tempo_change)
        self.loop_with = QComboBox()
        self.loop_with.setToolTip(
            self.tr("A button of your controller that records, adds a layer, ends it, and plays the loop again; "
                    "its light shows where the looper is")
        )
        self.loop_with.activated.connect(lambda _i: self._set_sampler_options())
        rows.addRow(self.tr("Loop with"), self.loop_with)
        self.loop_status = QLabel()
        self.loop_status.setWordWrap(True)
        self.loop_status.setProperty("hint", True)
        self.loop_status.installEventFilter(self._wrapped_hints)
        rows.addRow(self.loop_status)
        return [section, self.loop_length, self.loop_tempo_change, self.loop_with, self.loop_status]

    _KEEPS_PITCH_KEY = "sampler/loop_keeps_pitch"

    def _set_loop_keeps_pitch(self, keep: bool) -> None:
        """The looper stretches the loop with its pitch kept, or plays it faster/slower like a record;
        remembered in the real app."""
        self.loop_tempo_change.setCurrentIndex(0 if keep else 1)
        if self.step_sampler is not None:
            self.step_sampler.output.looper.keep_pitch = keep
        settings = _app_settings()
        if settings is not None:
            settings.setValue(self._KEEPS_PITCH_KEY, keep)
        self._show_looper()

    def _show_sampler_rows(self, on: bool) -> None:
        for field in self._sampler_fields:
            self._sampler_form.setRowVisible(field, on)

    @property
    def sampler_shown(self) -> bool:
        return self.sampler_hint.isVisibleTo(self)

    def set_step_sampler(self, runner) -> None:
        """MainWindow's `StepSamplerRunner`: Play here starts it, its steps show on the board."""
        self.step_sampler = runner
        runner.stepped.connect(self._on_step)
        runner.runningChanged.connect(lambda: self._show_sampler(self.canvas.selected_panel))
        runner.loopChanged.connect(self._show_looper)
        runner.patternSwitched.connect(self.apply_pattern)
        self.sampler_tempo.setValue(runner.own.tempo)
        settings = _app_settings()
        keep = settings is None or str(settings.value(self._KEEPS_PITCH_KEY, True)).lower() not in ("false", "0")
        runner.output.looper.keep_pitch = keep
        self.loop_tempo_change.setCurrentIndex(0 if keep else 1)

    def _on_step(self, surface: str, panel: str, step: int) -> None:
        if surface != self.surface.name:
            return
        if step < 0:
            self.canvas.steps_now.pop(panel, None)
        else:
            self.canvas.steps_now[panel] = step
        self.canvas.update()
        selected = self.canvas.selected_panel
        if selected is not None and selected.id == panel:
            self._show_sampler_screen(selected)

    def _show_sampler(self, panel: model.Panel | None) -> None:
        if panel is None or not hasattr(self, "sampler_check"):
            self._sampler_tempo_timer.stop() if hasattr(self, "_sampler_tempo_timer") else None
            return
        grid = panel.sampler
        loading, self._loading = self._loading, True
        try:
            self.sampler_check.setChecked(grid is not None)
            self._show_sampler_rows(grid is not None)
            if grid is None:
                self._sampler_tempo_timer.stop()
                return
            self.sampler_direction.setCurrentIndex(max(0, self.sampler_direction.findData(step_sampler.direction(panel))))
            self.sampler_length.setCurrentIndex(max(0, self.sampler_length.findData(grid.per_beat)))
            self.sampler_swing.setCurrentIndex(max(0, self.sampler_swing.findData(grid.swing)))
            self.sampler_start_with.clear()
            self.sampler_start_with.addItem(self.tr("Only from here"), "")
            for control in self.surface.controls:
                if control.panel != panel.id and control.event_type == model.NOTE:
                    self.sampler_start_with.addItem(control.name, control.name)
            self.sampler_start_with.setCurrentIndex(max(0, self.sampler_start_with.findData(grid.start_stop)))
            self.sampler_next_with.clear()
            for index in range(self.sampler_start_with.count()):
                self.sampler_next_with.addItem(self.sampler_start_with.itemText(index), self.sampler_start_with.itemData(index))
            self.sampler_next_with.setCurrentIndex(max(0, self.sampler_next_with.findData(grid.next_with)))
            self.sampler_song_with.clear()
            for index in range(self.sampler_start_with.count()):
                self.sampler_song_with.addItem(self.sampler_start_with.itemText(index), self.sampler_start_with.itemData(index))
            self.sampler_song_with.setCurrentIndex(max(0, self.sampler_song_with.findData(grid.song_with)))
            self._show_patterns(panel)
            self._show_song(panel)
            self._show_sounds(panel)
            self._show_swing_sounds(panel)
            self._sampler_form.setRowVisible(self.sampler_sounds, any(b.isVisibleTo(self.sampler_sounds) for b in self.sound_buttons))
            for section in (self._sampler_section, self._loop_section):  # rows shown again: their wrapped buttons
                _fit_wrapped(section)
            self.sampler_mute_with.clear()
            self.sampler_mute_with.addItem(self.tr("Only from here"), "")
            for other in step_sampler.mute_panels(self.surface, panel):
                self.sampler_mute_with.addItem(other.name or other.id, other.id)
            self.sampler_mute_with.setCurrentIndex(max(0, self.sampler_mute_with.findData(grid.mute_with)))
            self.sampler_roll_with.clear()
            for index in range(self.sampler_start_with.count()):
                self.sampler_roll_with.addItem(self.sampler_start_with.itemText(index), self.sampler_start_with.itemData(index))
            self.sampler_roll_with.setCurrentIndex(max(0, self.sampler_roll_with.findData(grid.roll_with)))
            self.sampler_roll_length.setCurrentIndex(max(0, self.sampler_roll_length.findData(grid.roll)))
            self.loop_with.clear()
            for index in range(self.sampler_start_with.count()):
                self.loop_with.addItem(self.sampler_start_with.itemText(index), self.sampler_start_with.itemData(index))
            self.loop_with.setCurrentIndex(max(0, self.loop_with.findData(grid.loop_with)))
            self.loop_length.setCurrentIndex(max(0, self.loop_length.findData(grid.loop_bars)))
            running = self.step_sampler is not None and self.step_sampler.running(self.surface.name, panel.id)
            self.sampler_play.setText(self.tr("Stop") if running else self.tr("Play"))
            self.sampler_play.setIcon(line_icon("stop" if running else "play", theme_colors()["icon"]))
            self.sampler_play.setEnabled(bool(self.surface.name) and self.step_sampler is not None)
            recording = self.step_sampler is not None and self.step_sampler.recording(self.surface.name, panel.id)
            self.sampler_rec.setChecked(recording)
            self.sampler_roll.setEnabled(running)
            self.sampler_rec.setEnabled(self.sampler_play.isEnabled())
            lanes = step_sampler.lanes(self.surface, panel)
            silent = sum(1 for lane in lanes if lane.sound is None)
            bars = step_sampler.bars(panel)
            hint = self.tr("{lanes} sounds × {steps} steps, one run = {bars} bar(s). A pad you press switches its step.").format(
                lanes=len(lanes), steps=step_sampler.step_count(panel), bars=f"{bars:g}"
            )
            if silent:
                first = self.tr("the first pad of each row") if step_sampler.direction(panel) == model.ACROSS else self.tr(
                    "the first pad of each column"
                )
                hint += " " + self.tr("{count} without a sound yet: drop a sample on {first}.").format(count=silent, first=first)
            if self.sampler_accent.isChecked():
                hint += " " + self.tr("Accent is down: a pad you press accents its step, the others play a little softer.")
            self.sampler_hint.setText(hint)
            _fit_wrapped(self.sampler_hint)
            self._show_sampler_colours(panel)
            self._show_sampler_tempo()
            self._sampler_tempo_timer.start()
        finally:
            self._loading = loading

    def _show_sampler_tempo(self) -> None:
        """The tempo box: the samplers' own tempo, or greyed with the MIDI Clock's when it leads; the looper."""
        if self.step_sampler is None or not self.sampler_hint.isVisible():
            self._sampler_tempo_timer.stop()
            return
        self._show_looper()
        tempo, _beat, following = self.step_sampler.beat()
        self.sampler_tempo.setEnabled(not following)
        if following:
            self.sampler_tempo.setToolTip(self.tr("Follows the MIDI Clock's master: {tempo:.1f} BPM").format(tempo=tempo))
            blocked = self.sampler_tempo.blockSignals(True)
            self.sampler_tempo.setValue(tempo)
            self.sampler_tempo.blockSignals(blocked)
        else:
            self.sampler_tempo.setToolTip(self.tr("The tempo of the samplers when the MIDI Clock has no master"))
        if self.canvas.selected_panel is not None:
            self._show_sampler_screen(self.canvas.selected_panel)

    def _show_sampler_screen(self, panel: model.Panel) -> None:
        """The sampler machine's screen and power light: its tempo, and whether it plays, its pattern, its step."""
        grid = panel.sampler
        if grid is None or self.step_sampler is None or not self.sampler_screen.isVisibleTo(self.sampler_machine):
            self.sampler_machine.set_power(False)
            return
        name = self.surface.name
        tempo, _beat, following = self.step_sampler.beat()
        running = self.step_sampler.running(name, panel.id)
        self.sampler_machine.set_power(running)
        clock = self.tr("CLOCK") if following else ""
        self.sampler_screen_tempo.setText(f"{tempo:5.1f} BPM  {clock}".rstrip())
        parts = [self.tr("▶ PLAYING") if running else self.tr("■ STOPPED")]
        if self.step_sampler.recording(name, panel.id):
            parts.append(self.tr("● REC"))
        if self.step_sampler.rolling(name, panel.id):
            parts.append(self.tr("ROLL"))
        parts.append(self.tr("PATTERN {n}").format(n=grid.pattern + 1))
        if grid.song_on and grid.song:
            link = self.step_sampler.song_link(name, panel.id) if running else 0
            parts.append(self.tr("SONG {n}/{of}").format(n=link + 1, of=len(grid.song)))
        self._show_song_line(panel)
        step = self.step_sampler.step_of(name, panel.id)
        if running and step is not None:
            parts.append(self.tr("STEP {n}/{of}").format(n=step + 1, of=step_sampler.step_count(panel)))
        self.sampler_screen_state.setText("  ·  ".join(parts))

    # looper (djmidi.audio_looper through StepSamplerRunner)
    def _loop_bars(self) -> int:
        panel = self.canvas.selected_panel
        if self.step_sampler is None:
            return 1
        return self.step_sampler.loop_bars(self.surface, panel.id if panel is not None else "")

    def save_loop(self) -> Path | None:
        """Save as a sample: the loop as a WAV in the workspace's Sounds/Loops, added to the sample library."""
        if self.step_sampler is None:
            return None
        from djmidi import user_paths

        try:
            path = audio_looper.save(self.step_sampler.output.looper, user_paths.subfolder(user_paths.SOUNDS) / audio_looper.LOOPS_FOLDER)
        except OSError as error:
            self._loop_saved = self.tr("Not saved: {error}").format(error=error)
            self._show_looper()
            return None
        if path is not None:
            self.loop_saved(str(path))
            self._loop_saved = self.tr(
                "Saved as <b>{name}</b> in Music › Samples: <b>Choose a sample…</b> on a pad puts it there."
            ).format(name=path.stem)
        self._show_looper()
        return path

    def record_loop(self) -> None:
        self._loop_saved = ""
        if self.step_sampler is not None:
            self.step_sampler.record_loop(self._loop_bars())
            self._show_looper()

    def layer_loop(self) -> None:
        if self.step_sampler is None:
            return
        looper = self.step_sampler.output.looper
        if looper.state == audio_looper.LAYERING:
            looper.end_layer()
        else:
            self.step_sampler.loop_layer()
        self._show_looper()

    def toggle_loop(self) -> None:
        if self.step_sampler is None:
            return
        looper = self.step_sampler.output.looper
        if looper.active():
            looper.stop()
        else:
            self.step_sampler.loop_play()
        self._show_looper()

    def undo_loop(self) -> None:
        if self.step_sampler is not None:
            self.step_sampler.output.looper.undo()
            self._show_looper()

    def clear_loop(self) -> None:
        self._loop_saved = ""
        if self.step_sampler is not None:
            self.step_sampler.output.looper.clear()
            self._show_looper()

    def _show_looper(self) -> None:
        """The looper's buttons and a sentence saying where it is."""
        if self.step_sampler is None:
            for button in (self.loop_record, self.loop_layer, self.loop_play, self.loop_undo, self.loop_save, self.loop_clear):
                button.setEnabled(False)
            self.loop_status.setText("")
            return
        looper = self.step_sampler.output.looper
        state = looper.state
        has_loop = bool(looper.layers)
        self.loop_record.setEnabled(True)
        self.loop_layer.setEnabled(has_loop)
        self.loop_layer.setText(self.tr("End the layer") if state == audio_looper.LAYERING else self.tr("Add a layer"))
        self.loop_play.setEnabled(has_loop or looper.active())
        playing = looper.active()
        self.loop_play.setText(self.tr("Stop the loop") if playing else self.tr("Play the loop"))
        self.loop_play.setIcon(line_icon("stop" if playing else "play", theme_colors()["icon"]))
        self.loop_undo.setEnabled(has_loop or state == audio_looper.LAYERING)
        self.loop_clear.setEnabled(state != audio_looper.EMPTY)
        self.loop_save.setEnabled(has_loop)
        bars = self._loop_bars()
        seconds = f"{looper.seconds():.1f}"
        layers = len(looper.layers)
        if state == audio_looper.EMPTY:
            text = self.tr(
                "No loop yet: <b>Record a loop</b> records what the pads and the samplers play for {bars} bar(s), "
                "then plays it again and again."
            ).format(bars=bars)
        elif state == audio_looper.WAITING:
            text = self.tr("Recording starts on the next bar…")
        elif state == audio_looper.RECORDING:
            text = self.tr("Recording: {percent}%. Play your pads!").format(percent=int(looper.progress() * 100))
        elif state == audio_looper.LAYERING:
            text = self.tr("Adding a layer over the loop ({seconds} s): play over it.").format(seconds=seconds)
        elif state == audio_looper.PLAYING:
            text = self.tr("The loop plays: {seconds} s, {layers} layer(s). <b>Add a layer</b> to play over it.").format(
                seconds=seconds, layers=layers
            )
        else:
            text = self.tr("The loop is stopped: {seconds} s, {layers} layer(s).").format(seconds=seconds, layers=layers)
        if state in (audio_looper.PLAYING, audio_looper.LAYERING) and self.step_sampler.keeps_time():
            text += " " + self.tr("It stays in time with the clock.")
            if looper.tempo > 0 and abs(looper.rate - 1.0) >= 0.005:  # the clock moved: it follows
                follows = (
                    self.tr("Made at {made} BPM, it follows {now} BPM: {percent} % speed, same pitch.")
                    if looper.keep_pitch
                    else self.tr("Made at {made} BPM, it follows {now} BPM: {percent} % speed, its pitch too.")
                )
                text += " " + follows.format(
                    made=f"{looper.tempo:g}", now=f"{looper.tempo * looper.rate:.1f}", percent=f"{round((looper.rate - 1) * 100):+d}"
                )
        if self._loop_saved and has_loop:
            text += " " + self._loop_saved
        self.loop_status.setText(text)
        _fit_wrapped(self.loop_status)
        self._show_loop_screen(looper)
        _fit_wrapped(self._loop_section)  # its buttons' texts changed: their rows may wrap differently

    def _show_loop_screen(self, looper) -> None:
        """The looper machine's screen: where it is, its length and layers, a bar going round with the loop."""
        state = looper.state
        self.loop_machine.set_power(looper.active())
        words = {
            audio_looper.EMPTY: self.tr("EMPTY"),
            audio_looper.WAITING: self.tr("WAITING FOR THE 1"),
            audio_looper.RECORDING: self.tr("REC {percent}%").format(percent=int(looper.progress() * 100)),
            audio_looper.PLAYING: self.tr("▶ PLAYING"),
            audio_looper.LAYERING: self.tr("● LAYER"),
            audio_looper.STOPPED: self.tr("■ STOPPED"),
        }
        self.loop_screen_state.setText(words.get(state, ""))
        detail = [self.tr("{bars} BAR(S)").format(bars=looper.bars or self._loop_bars())]
        if looper.layers:
            detail.append(self.tr("{seconds} S").format(seconds=f"{looper.seconds():.1f}"))
            detail.append(self.tr("{layers} LAYER(S)").format(layers=len(looper.layers)))
        if looper.tempo > 0:
            detail.append(f"{looper.tempo * looper.rate:.1f} BPM")
        self.loop_screen_detail.setText("  ·  ".join(detail))
        self.loop_screen_bar.set_share(looper.progress() if state != audio_looper.EMPTY else 0.0)

    def _set_sampler_tempo(self, tempo: float) -> None:
        if self.step_sampler is not None and self.sampler_tempo.isEnabled():
            self.step_sampler.set_tempo(tempo)

    def _set_sampler(self, on: bool) -> None:
        panel = self.canvas.selected_panel
        if self._loading or panel is None or (panel.sampler is not None) == on:
            return
        if not on and self.step_sampler is not None:
            self.step_sampler.stop(self.surface.name, panel.id)
        panel.sampler = model.StepGrid() if on else None
        self._on_changed()
        self._show_sampler(panel)

    def _grid_leds(self, panel: model.Panel) -> list[tuple[model.SurfaceControl, object]]:
        """The grid's pads with a recorded LED (pad, its LedOutput)."""
        found = []
        for control in self.surface.controls_of(panel.id):
            feature = self.feature_of(control) if control.lit else None
            if feature is not None and feature.led is not None:
                found.append((control, feature.led))
        return found

    def _show_sampler_colours(self, panel: model.Panel) -> None:
        """Steps switched on / Running light: the chart's colours shared by the grid, else hidden."""
        pads = self._grid_leds(panel)
        names = step_sampler.grid_palette(led for _c, led in pads)
        shown = bool(names) and self.sampler_check.isChecked()
        for combo, currents in (
            (self.sampler_step_colour, {c.colour for c, _led in pads}),
            (self.sampler_light_colour, {c.pressed_colour for c, _led in pads}),
        ):
            combo.clear()
            combo.addItem(self.tr("Lit as usual"), "")
            for name in names:
                combo.addItem(colour_swatch(name) or QIcon(), name, name)
            if len(currents) > 1:  # pads coloured one by one: kept until a colour is picked for all
                combo.addItem(self.tr("As drawn on each pad"), _KEEP)
                combo.setCurrentIndex(combo.count() - 1)
                continue
            current = next(iter(currents), "")
            match = next((i for i in range(1, combo.count()) if light_colour(combo.itemData(i)) == current), 0)
            combo.setCurrentIndex(match)
            self._sampler_form.setRowVisible(combo, shown)

    def _set_sampler_colours(self, panel: model.Panel | None = None, step: str | None = None, light: str | None = None) -> None:
        """The grid's steps and running light in a colour of the recorded chart ("" = lit as usual), every pad."""
        panel = panel or self.canvas.selected_panel
        if panel is None or panel.sampler is None:
            return
        step = self.sampler_step_colour.currentData() or "" if step is None else step
        light = self.sampler_light_colour.currentData() or "" if light is None else light
        for control, led in self._grid_leds(panel):
            values: dict[str, int] = {}
            for value, name in sorted(led.colours):  # a name at several values: its first (the one the check saw)
                values.setdefault(name, value)
            if step != _KEEP:
                control.colour, control.light = (light_colour(step), values[step]) if step in values else ("", None)
            if light != _KEEP:
                control.pressed_colour, control.pressed_light = (
                    (light_colour(light), values[light]) if light in values else ("", None)
                )
        self._on_changed()  # surfaceChanged: the running sampler shows it on the real pads

    def _set_sampler_options(self) -> None:
        panel = self.canvas.selected_panel
        if self._loading or panel is None or panel.sampler is None:
            return
        grid = panel.sampler
        grid.direction = self.sampler_direction.currentData() or ""
        grid.per_beat = int(self.sampler_length.currentData() or 0)
        grid.swing = int(self.sampler_swing.currentData() or 50)
        grid.start_stop = self.sampler_start_with.currentData() or ""
        grid.next_with = self.sampler_next_with.currentData() or ""
        grid.song_with = self.sampler_song_with.currentData() or ""
        grid.mute_with = self.sampler_mute_with.currentData() or ""
        grid.roll_with = self.sampler_roll_with.currentData() or ""
        grid.roll = int(self.sampler_roll_length.currentData() or 4)
        grid.loop_bars = int(self.loop_length.currentData() or 0)
        grid.loop_with = self.loop_with.currentData() or ""
        self._on_changed()
        self._show_sampler(panel)

    def toggle_sampler(self) -> bool:
        """▶ Play / ■ Stop of the selected matrix; True when it runs now."""
        panel = self.canvas.selected_panel
        if panel is None or panel.sampler is None or self.step_sampler is None or not self.surface.name:
            return False
        model.save(self.surface, self.directory())
        return self.step_sampler.toggle(self.surface, panel.id)

    def _set_recording(self, on: bool) -> None:
        panel = self.canvas.selected_panel
        if self._loading or panel is None or panel.sampler is None or self.step_sampler is None:
            return
        self.step_sampler.set_recording(self.surface.name, panel.id, on)
        if on and not self.step_sampler.running(self.surface.name, panel.id):
            self.toggle_sampler()  # Rec starts it: the loop is made while it plays

    def set_step(self, surface_name: str, panel_id: str, column: int, row: int) -> None:
        """A hit recorded live (● Rec): its step is switched on (saved, undoable when open here)."""
        surface = self.surface_named(surface_name)
        if surface is None or not any(p.id == panel_id and p.sampler is not None for p in surface.panels):
            return
        grid = surface.panel(panel_id).sampler
        if (column, row) in grid.on:
            return
        grid.on.add((column, row))
        if surface is self.surface:
            self._on_changed()
        else:
            model.save(surface, self.directory())
            self.surfaceChanged.emit()

    def _show_patterns(self, panel: model.Panel) -> None:
        """1 2 3 4: the one playing ticked, one waiting for the next pass marked, empty ones offered as a copy."""
        grid = panel.sampler
        if grid is None:
            return
        queued = self.step_sampler.queued_pattern(self.surface.name, panel.id) if self.step_sampler is not None else None
        for index, button in enumerate(self.pattern_buttons):
            has_steps = bool(step_sampler.pattern_steps(grid, index))
            button.setChecked(index == grid.pattern)
            if index == queued:
                button.setText(f"{index + 1} …")
                button.setToolTip(self.tr("Pattern {n} plays from the next pass").format(n=index + 1))
            elif index == grid.pattern or has_steps:
                button.setText(str(index + 1))
                button.setToolTip(
                    self.tr("Pattern {n}: playing").format(n=index + 1)
                    if index == grid.pattern
                    else self.tr("Play pattern {n} (from the next pass while it plays)").format(n=index + 1)
                )
            else:
                button.setText(f"{index + 1} +")
                button.setToolTip(
                    self.tr("A new pattern {n}, starting as a copy of pattern {playing}: change a few steps for a variation").format(
                        n=index + 1, playing=grid.pattern + 1
                    )
                )

    # the song (patterns chained) and each sound's own swing
    def _song_grid(self) -> model.StepGrid | None:
        panel = self.canvas.selected_panel
        return panel.sampler if panel is not None else None

    def add_to_song(self, index: int) -> None:
        grid = self._song_grid()
        if grid is None or len(grid.song) >= model.SONG_LENGTH:
            return
        if not step_sampler.pattern_steps(grid, index):
            self.song_label.setText(self.tr("Pattern {n} has no step yet: switch some on first").format(n=index + 1))
            return
        grid.song.append(index)
        self._on_changed()
        self._show_song(self.canvas.selected_panel)

    def remove_from_song(self) -> None:
        grid = self._song_grid()
        if grid is None or not grid.song:
            return
        grid.song.pop()
        grid.song_on = grid.song_on and bool(grid.song)
        self._on_changed()
        self._show_song(self.canvas.selected_panel)

    def set_song_on(self, on: bool) -> None:
        grid = self._song_grid()
        if self._loading or grid is None or grid.song_on == (on and bool(grid.song)):
            return
        grid.song_on = on and bool(grid.song)
        self._on_changed()
        self._show_song(self.canvas.selected_panel)

    def _show_song(self, panel: model.Panel | None) -> None:
        grid = panel.sampler if panel is not None else None
        if grid is None:
            return
        self._show_song_line(panel)
        full = len(grid.song) >= model.SONG_LENGTH
        for index, button in enumerate(self.song_add_buttons):
            button.setEnabled(not full and bool(step_sampler.pattern_steps(grid, index)))
        self.song_remove.setEnabled(bool(grid.song))
        self.song_play.blockSignals(True)
        self.song_play.setChecked(grid.song_on)
        self.song_play.blockSignals(False)
        self.song_play.setEnabled(bool(grid.song))
        self.song_play.style().unpolish(self.song_play)  # its checked look changes its font: measured again
        self.song_play.style().polish(self.song_play)
        self.song_play.updateGeometry()
        _fit_wrapped(self.sampler_song)

    def _show_song_line(self, panel: model.Panel) -> None:
        """1 → 1 → 2 → 3, the pass playing in brackets while the song plays."""
        grid = panel.sampler
        if grid is None:
            return
        if not grid.song:
            self.song_label.setText(self.tr("Empty: add passes with + 1 … + 4"))
            return
        playing = (
            grid.song_on and self.step_sampler is not None and self.step_sampler.running(self.surface.name, panel.id)
        )
        link = self.step_sampler.song_link(self.surface.name, panel.id) if playing else None
        text = " → ".join(f"[{index + 1}]" if at == link else str(index + 1) for at, index in enumerate(grid.song))
        if self.song_label.text() != text:
            self.song_label.setText(text)

    def _show_swing_sounds(self, panel: model.Panel) -> None:
        keep = self.swing_sound.currentData()
        self.swing_sound.blockSignals(True)
        self.swing_sound.clear()
        for lane in step_sampler.lanes(self.surface, panel):
            if lane.sound is not None:
                self.swing_sound.addItem(f"{lane.index + 1} · {Path(lane.sound.path).stem}", lane.index)
        self.swing_sound.setCurrentIndex(max(0, self.swing_sound.findData(keep)))
        self.swing_sound.blockSignals(False)
        self._sampler_form.setRowVisible(self.sampler_sound_swing, self.swing_sound.count() > 1)
        self._show_lane_swing()

    def _show_lane_swing(self) -> None:
        grid = self._song_grid()
        lane = self.swing_sound.currentData()
        own = grid.lane_swing.get(lane) if grid is not None and lane is not None else None
        self.swing_of_sound.setCurrentIndex(max(0, self.swing_of_sound.findData(own)))

    def set_lane_swing(self) -> None:
        grid = self._song_grid()
        lane = self.swing_sound.currentData()
        if grid is None or lane is None:
            return
        value = self.swing_of_sound.currentData()
        if value is None or value == grid.swing:
            grid.lane_swing.pop(lane, None)  # the sampler's own: nothing to keep
        else:
            grid.lane_swing[lane] = int(value)
        self._on_changed()
        self._show_lane_swing()

    def _show_sounds(self, panel: model.Panel) -> None:
        """A chip per lane with its sound's name: down = it plays, up = muted (its steps kept)."""
        grid = panel.sampler
        if grid is None:
            return
        found = step_sampler.lanes(self.surface, panel)
        while len(self.sound_buttons) > len(found):
            button = self.sound_buttons.pop()
            self._sound_flow.removeWidget(button)
            button.deleteLater()
        while len(self.sound_buttons) < len(found):
            button = chip(QPushButton())
            button.setCheckable(True)
            button.clicked.connect(partial(self._chip_mute, len(self.sound_buttons)))
            self._sound_flow.addWidget(button)
            self.sound_buttons.append(button)
        across = step_sampler.direction(panel) == model.ACROSS
        for lane, button in zip(found, self.sound_buttons, strict=True):
            number = lane.index + 1
            name = Path(lane.sound.path).stem if lane.sound is not None else ""
            short = name if len(name) <= 14 else name[:13] + "…"
            playing = lane.index not in grid.muted
            label = f"{number} · {short}" if short else str(number)
            button.setChecked(playing)
            button.setText(label if playing else self.tr("{sound} (muted)").format(sound=label))
            button.style().unpolish(button)  # its checked look changes its font: measured again
            button.style().polish(button)
            button.updateGeometry()
            button.setVisible(lane.sound is not None)  # a lane without a sound has nothing to mute
            where = (self.tr("Row {n}") if across else self.tr("Column {n}")).format(n=number)
            if playing:
                button.setToolTip(self.tr("{where}: {sound} plays; click to mute it (its steps are kept)").format(where=where, sound=name))
            else:
                button.setToolTip(self.tr("{where}: {sound} is muted; click to bring it back").format(where=where, sound=name))
        _fit_wrapped(self.sampler_sounds)

    def _roll_here(self, on: bool) -> None:
        panel = self.canvas.selected_panel
        if panel is not None:
            self.roll(self.surface.name, panel.id, on)

    def roll(self, surface_name: str, panel_id: str, on: bool) -> None:
        """Roll held (on the screen or its controller button) or let go: the runner repeats the last steps."""
        if self.step_sampler is None:
            return
        self.step_sampler.set_roll(surface_name, panel_id, on)
        if surface_name == self.surface.name and self.canvas.selected_panel is not None and self.canvas.selected_panel.id == panel_id:
            self.sampler_roll.setText(self.tr("Rolling…") if on else self.tr("Roll"))

    def _chip_mute(self, lane: int, _checked: bool = False) -> None:
        panel = self.canvas.selected_panel
        if panel is not None:
            self.mute_lane(self.surface.name, panel.id, lane)

    def toggle_song(self, surface_name: str, panel_id: str) -> None:
        """Its Song with button pressed: the song on or off (saved; its light follows)."""
        surface = self.surface_named(surface_name)
        if surface is None or not any(p.id == panel_id and p.sampler is not None for p in surface.panels):
            return
        if not step_sampler.toggle_song(surface.panel(panel_id).sampler):
            return
        self._save_surface(surface)
        if surface is self.surface and self.canvas.selected_panel is not None and self.canvas.selected_panel.id == panel_id:
            self._show_song(self.canvas.selected_panel)

    def mute_lane(self, surface_name: str, panel_id: str, lane: int) -> None:
        """A sound chip clicked, or a button of its Mute with matrix pressed: that lane silenced or back, at once."""
        surface = self.surface_named(surface_name)
        if surface is None or not any(p.id == panel_id and p.sampler is not None for p in surface.panels):
            return
        panel = surface.panel(panel_id)
        if not 0 <= lane < step_sampler.lane_count(panel):
            return
        step_sampler.toggle_mute(panel, lane)
        self._save_surface(surface)
        if surface is self.surface and self.canvas.selected_panel is not None and self.canvas.selected_panel.id == panel_id:
            self._show_sampler(self.canvas.selected_panel)
        self.canvas.update()

    def choose_pattern(self, index: int) -> None:
        """A pattern button: an empty one starts as a copy of the one playing; while it plays, the pattern
        waits for the next pass, else it plays at once (saved, undoable)."""
        panel = self.canvas.selected_panel
        if panel is None or panel.sampler is None:
            return
        grid = panel.sampler
        changed = False
        if index != grid.pattern and not step_sampler.pattern_steps(grid, index):
            changed = step_sampler.copy_pattern(grid, index)
        self._go_to_pattern(self.surface, panel, index, changed)

    def next_pattern(self, surface_name: str, panel_id: str) -> None:
        """Its next-pattern button pressed on the controller: the next pattern with steps."""
        surface = self.surface_named(surface_name)
        if surface is None or not any(p.id == panel_id and p.sampler is not None for p in surface.panels):
            return
        panel = surface.panel(panel_id)
        index = step_sampler.next_pattern(panel.sampler)
        if index != panel.sampler.pattern:
            self._go_to_pattern(surface, panel, index, False)

    def _go_to_pattern(self, surface: model.Surface, panel: model.Panel, index: int, changed: bool) -> None:
        queued = self.step_sampler is not None and self.step_sampler.queue_pattern(surface.name, panel.id, index)
        if not queued:
            changed = step_sampler.switch_pattern(panel.sampler, index) or changed
        if changed:
            self._save_surface(surface)
        if surface is self.surface:
            self._show_sampler(panel)

    def apply_pattern(self, surface_name: str, panel_id: str, index: int) -> None:
        """A queued pattern began its pass while playing: kept as the one playing (saved)."""
        surface = self.surface_named(surface_name)
        if surface is None or not any(p.id == panel_id and p.sampler is not None for p in surface.panels):
            return
        panel = surface.panel(panel_id)
        step_sampler.switch_pattern(panel.sampler, index)
        self._save_surface(surface)
        if surface is self.surface and self.canvas.selected_panel is not None and self.canvas.selected_panel.id == panel_id:
            self._show_sampler(self.canvas.selected_panel)

    def _save_surface(self, surface: model.Surface) -> None:
        if surface is self.surface:
            self._on_changed()
        else:
            model.save(surface, self.directory())
            self.surfaceChanged.emit()

    def clear_steps(self) -> None:
        panel = self.canvas.selected_panel
        if panel is not None and panel.sampler is not None and panel.sampler.on:
            panel.sampler.on.clear()
            panel.sampler.accents.clear()
            self._on_changed()

    def surface_named(self, name: str) -> model.Surface | None:
        """The surface called `name`: the one open here, else read from its file."""
        if name == self.surface.name:
            return self.surface
        found = next((s for s in model.load_all(self.directory()) if s.name == name), None)
        if found is not None:
            found.use_sound_scene(self.sound_scene)
        return found

    def toggle_step(self, surface_name: str, panel_id: str, column: int, row: int) -> bool | None:
        """A sampler's pad pressed on the controller: its step switches (saved, undoable when open here).
        A step switched on while its sampler is stopped plays its sound once. None when there is no such sampler."""
        surface = self.surface_named(surface_name)
        if surface is None or not any(p.id == panel_id and p.sampler is not None for p in surface.panels):
            return None
        panel = surface.panel(panel_id)
        on = step_sampler.toggle(panel, column, row, accent=self.sampler_accent.isChecked())
        if surface is self.surface:
            self._on_changed()
        else:
            model.save(surface, self.directory())
            self.surfaceChanged.emit()
        if on and self.step_sampler is not None and not self.step_sampler.running(surface.name, panel_id):
            self.step_sampler.audition(surface, panel, column, row)
        return on

    def play_together(self) -> None:
        """Ask for Mix Together with this surface picked for sharing."""
        if self.surface.name:
            model.save(self.surface, self.directory())
            self.playTogetherRequested.emit(self.surface.name)

    def set_panel_colour(self, colour: str) -> None:
        """The selected matrix's background ("" = the usual one)."""
        panel = self.canvas.selected_panel
        if panel is None:
            return
        panel.colour = colour
        for swatch in self.panel_colour_buttons:
            swatch.setChecked(swatch.property("swatch") == colour)
        self._on_changed()

    def _set_panel_name(self) -> None:
        panel = self.canvas.selected_panel
        if panel is not None and not self._loading and panel.name != self.panel_name.text().strip():
            panel.name = self.panel_name.text().strip()
            self._on_changed()

    def _set_panel_size(self) -> None:
        panel = self.canvas.selected_panel
        if panel is None or self._loading:
            return
        if self.surface.resize_panel(panel.id, self.panel_columns.value(), self.panel_rows.value()):
            if self.canvas.overlaps(panel):
                self.canvas.place_below(panel)
            self.canvas.refit()
            self._on_changed()

    def _remove_panel(self) -> None:
        panel = self.canvas.selected_panel
        if panel is None:
            return
        count = len(self.surface.controls_of(panel.id))
        if count and not self.confirm(
            self.tr("Remove this matrix and its {count} controls?").format(count=count)
        ):
            return
        if self.surface.remove_panel(panel.id, with_controls=True):
            self.canvas.select_panel(None)
            self.canvas.refit()
            self._on_changed()

    def confirm(self, question: str) -> bool:
        """Yes / No (No by default); tests replace it."""
        answer = QMessageBox.question(
            self, self.tr("Designer"), question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def duplicate_matrix(self, deck_shift: int = 0) -> model.Panel | None:
        """A copy of the selected matrix under the others (functions `deck_shift` decks on)."""
        panel = self.canvas.selected_panel
        if panel is None:
            return None
        copy = self.surface.duplicate_panel(panel.id, deck_shift)
        self.canvas.place_below(copy)
        self.canvas.refit()
        self._on_changed()
        self.canvas.select_panel(copy)
        return copy

    def duplicate_control(self) -> model.SurfaceControl | None:
        control = self._selected()
        if control is None:
            return None
        copy = self.surface.duplicate_control(control)
        if copy is None:
            self.touch_label.setText(self.tr("No room left for a copy: enlarge a matrix or add one."))
            return None
        self._on_changed()
        self.canvas.select(copy)
        return copy

    def duplicate_surface(self) -> model.Surface:
        """A copy of this surface under a new name, opened."""
        taken = {s.name for s in self._surfaces}
        name, n = f"{self.surface.name} 2", 3
        while name in taken:
            name, n = f"{self.surface.name} {n}", n + 1
        copy = model.Surface.from_json(self.surface.to_json())
        copy.name = name
        model.save(copy, self.directory())
        self.reload(select=name)
        return copy

    def delete_surface(self) -> bool:
        """Deletes this surface's file after a question; another one opens."""
        name = self.surface.name
        if not self.confirm(self.tr("Delete the surface {name}? This can't be undone.").format(name=name)):
            return False
        model.delete(self.directory(), name)
        self.reload()
        return True

    def _set_size(self) -> None:
        control = self._selected()
        if control is None or self._loading:
            return
        if self.surface.resize_control(control, self.width_spin.value(), self.height_spin.value()):
            self._on_changed()
        else:
            self._loading = True
            self.width_spin.setValue(control.width)
            self.height_spin.setValue(control.height)
            self._loading = False
            self.touch_label.setText(self.tr("That size doesn't fit there: make room or enlarge the matrix."))

    def _remove(self) -> None:
        control = self._selected()
        if control is None:
            return
        self.surface.remove(control)
        self.canvas.select(None)
        self._on_changed()

    def _restyle(self) -> None:
        c = theme_colors()
        icon = c["icon"]
        for pill in self.layer_group.buttons():
            pill.setStyleSheet(
                f"QPushButton:checked {{ background: {c['accent']}; color: {c['window_bg']};"
                f" border-color: {c['accent']}; font-weight: 600; }}"
            )
        for button in self.palette_buttons:
            button.setIcon(kind_icon(button.kind, icon))
        self.canvas.update()


__all__ = ["FullScreenBoard", "SurfaceCanvas", "SurfaceDesigner"]


# Template controls whose marker carries another name: the touch strips are the FX LEVEL strips, the
# browse knob's turn and push are the Rotary Selector.
_TEMPLATE_PLACES: dict[str, dict[str, str]] = {
    "DDJ-REV1": {"LEVEL/DEPTH (ch 5)": "LEVEL/DEPTH", "LEVEL/DEPTH (ch 6)": "LEVEL/DEPTH"},  # one knob, FX 1 and FX 2
    "DDJ-FLX4": {
        "BROWSE (rotate)": "BROWSE",
        "LEVEL/DEPTH (ch 5)": "LEVEL/DEPTH",  # one knob, sent on CH1's or CH2's channel
        "LEVEL/DEPTH (ch 6)": "LEVEL/DEPTH",
    },
    "DDJ-S1": {
        "AUTO LOOP (rotate) · Deck 1": "AUTO LOOP",
        "AUTO LOOP (rotate) · Deck 2": "AUTO LOOP (R)",
        "BROWSE (rotate)": "BROWSE (push)",
    },
    "Hercules DJControl Inpulse 500": {
        "AUTOLOOP (rotate) · Deck 1": "AUTOLOOP (press)",
        "AUTOLOOP (rotate) · Deck 2": "AUTOLOOP (press) (R)",
        "BROWSE (rotate)": "BROWSE (press)",
        "XFADER CURVE": "XFADER CURVE ON/OFF",  # M-2: one switch, on/off and its curve
    },  # the browse knob's turn sits on its push's marker
    "DDJ-800": {"Rotary Selector (rotate)": "BROWSE"},
    "DDJ-REV5": {
        "BROWSE (rotate)": "BROWSE",
        "LEVEL/DEPTH (ch 5)": "LEVEL/DEPTH",  # one knob, FX 1 and FX 2
        "LEVEL/DEPTH (ch 6)": "LEVEL/DEPTH",
    },
    "DDJ-XP2": {
        "TOUCH STRIP (ch 5)": "FX LEVEL",
        "TOUCH STRIP (ch 6)": "Slide FX 2",
        "BROWSE rotate": "Rotary Selector",
        "Rotary Selector (press)": "Rotary Selector",
    },
}


# Template controls that sit on another control's marker of the same side (the " (R)" suffix still applies):
# the jog touch is the jog, the Mixtrack's BEAT JUMP / SAMPLE 2 modes are the SHIFT layer of its CUE (hot cue)
# and Sampler mode buttons (Mixxx's script: their `unshiftedControl`), the XDJ-XZ's Beat FX selector positions
# are their knob. A key ending in ":" matches every name it starts.
_SHARED_PLACES: dict[str, dict[str, str]] = {
    "XDJ-XZ": {
        "Jog dial touch": "Jog wheel",
        "BEAT EFFECT ON/OFF (= X-PAD press)": "BEAT EFFECT ON/OFF",
        "EFFECT SELECT:": "EFFECT SELECT",
        "CH SELECT:": "CH SELECT",
    },
    "Numark Mixtrack Pro FX": {"BEAT JUMP": "HOT CUE", "SAMPLE 2": "SAMPLE"},
}


def _shared_place(controller: str, name: str) -> str | None:
    for key, place in _SHARED_PLACES.get(controller, {}).items():
        if name == key or (key.endswith(":") and name.startswith(key)):
            return place
    return None


def photo_box(controller: str):
    """Where each catalog control sits on the controller's photo (`geometry`), for a template laid out as the
    unit: (x, y, width, height) fractions, a right-deck control on its " (R)" marker; None when unknown."""
    from types import SimpleNamespace

    from djmidi.gui.geometry import CONTROL_GEOMETRY, resolve_geometry_label
    from djmidi.gui.layout import RIGHT_SUFFIX, is_definitively_right_side

    markers = CONTROL_GEOMETRY.get(controller, {})
    by_case = {label.upper(): found for label, found in markers.items()}  # "TEMPO" (catalog) on "Tempo" (photo)

    def box(feature):
        placed = _TEMPLATE_PLACES.get(controller, {}).get(feature.name)
        if placed is not None:  # already the side's own marker
            found = markers.get(placed)
            return (found.x, found.y, found.w, found.h) if found is not None else None
        label = _shared_place(controller, feature.name) or resolve_geometry_label(controller, feature.name) or feature.name
        hit = SimpleNamespace(name=feature.name, channels=(str(feature.input.channel),))
        own_deck = " · Deck " in label  # "EQ HI · Deck 2" already names its marker
        if not own_deck and is_definitively_right_side(controller, feature.section, hit) and not label.endswith(RIGHT_SUFFIX):
            label = f"{label}{RIGHT_SUFFIX}"
        found = markers.get(label) or by_case.get(label.upper())
        return (found.x, found.y, found.w, found.h) if found is not None else None

    return box

