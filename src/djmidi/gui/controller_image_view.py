"""A zoomable/pannable viewer for the official Pioneer controller diagrams
(cropped from the MIDI Message List PDFs, see controllers/hardware/<vendor>/<Model>/ and
README.md "Technical References"). No *automatic* interaction with the
loaded config beyond a modeled control's marker (gui/geometry.CONTROL_GEOMETRY,
"Show real layout") flashing on a live MIDI hit, mirroring
ControllerLayoutView.flash_key on the schematic tabs (see
MainWindow._on_live_midi_event) -- but clicking a marker, while "Show real
layout" is on, can additionally send a real MIDI message when the embedded
LiveSendControl (gui/live_send.py) is switched on (default off); see that
module's docstring for why this and ControllerLayoutView share one
widget/default rather than each growing its own toggle."""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractGraphicsShapeItem,
    QComboBox,
    QGraphicsEllipseItem,
    QGraphicsLineItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog
from djmidi.catalog.profile import USER_PLUGIN_PREFIX
from djmidi.gui import help_texts, simple_mode
from djmidi.gui import layout as layout_mod
from djmidi.gui.action_groups import FlowLayout
from djmidi.gui.geometry import CONTROL_GEOMETRY
from djmidi.gui.help_button import help_button
from djmidi.gui.jog import DEGREES_PER_TICK as _JOG_DEGREES_PER_TICK
from djmidi.gui.layer_toggles import LayerToggles
from djmidi.gui.live_send import LiveSendControl

_FLASH_DURATION_MS = 220
_FLASH_COLOR = "#ffffff"
# Persistent "held down" tint, matching layout_view._ACTIVE_BORDER_PEN's
# amber (QColor(255, 196, 60)) -- distinct from the 220ms white press
# pulse. Driven by input-direction Note On/Off (MainWindow._on_live_midi_event):
# lit while the physical control is held, cleared on release.
_ACTIVE_COLOR = "#ffc43c"
_ACTIVE_FILL_ALPHA = 170
_LABEL_ROLE = 0
_CLICK_DRAG_TOLERANCE_PX = 4

if getattr(sys, "frozen", False):
    _RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
else:
    _RESOURCE_ROOT = Path(__file__).resolve().parents[3]
# One common directory, one subdirectory per controller, holding every asset
# for that controller together (reference.png / reference-midi.png / its
# source PDF) -- see controllers/README.md. A "custom/" subdirectory is
# reserved for controllers built with Controller Setup (codegen.py).
CONTROLLERS_DIR = _RESOURCE_ROOT / "controllers"
DOCUMENTS = {
    "DDJ-XP2": "hardware/pioneer/DDJ-XP2/ddj-xp2-midi-message-list-e1.pdf",
    "XDJ-XZ": "hardware/pioneer/XDJ-XZ/xdj-xz-midi-message-list-e3.pdf",
    "DDJ-1000": "hardware/pioneer/DDJ-1000/ddj-1000-midi-message-list-e1.pdf",
    "DDJ-REV1": "hardware/pioneer/DDJ-REV1/ddj-rev1-midi-message-list-e1.pdf",
    "DDJ-FLX10": "hardware/pioneer/DDJ-FLX10/ddj-flx10-midi-message-list-e1.pdf",
    "DDJ-FLX4": "hardware/pioneer/DDJ-FLX4/ddj-flx4-midi-message-list-e1.pdf",
    "DDJ-S1": "hardware/pioneer/DDJ-S1/DDJ-S1_DRI1137A_manual.pdf",
    "Numark Mixtrack Pro FX": "hardware/numark/Mixtrack-Pro-FX/numark-mixtrack-pro-fx-user-guide-v1.2.pdf",
    "Hercules DJControl Inpulse 500": (
        "hardware/hercules/DJControl-Inpulse-500/hercules-djcontrol-inpulse-500-product-sheet-fr.pdf"
    ),
}
# Compatibility snapshot for callers that need to enumerate known image assets.
# New plugins provide this metadata through ControllerDefinition.reference_image.
IMAGES = {
    definition.name: definition.reference_image
    for definition in catalog.all_controller_definitions()
    if definition.reference_image
}


def image_for_controller(name: str) -> str | None:
    """Returns the reference image declared by the current controller plugin."""
    return catalog.get_definition(name).reference_image


def _resolve_image_path(reference_image: str | None) -> Path | None:
    """A controller's ``reference_image`` is either a path bundled under
    ``controllers/`` (the built-ins name it ``hardware/<vendor>/<Model>/reference.png``, a
    Controller Setup export names it ``custom/<filename>``) or an absolute
    path to a user-supplied image attached in Controller Setup, not yet
    exported (issue #16). Accept both."""
    if not reference_image:
        return None
    candidate = Path(reference_image)
    return candidate if candidate.is_absolute() else CONTROLLERS_DIR / reference_image


_MIDI_SUFFIX = "-midi"


def image_variants(reference_image: str | None) -> tuple[Path | None, Path | None]:
    """``(clean_path, annotated_path)`` for a controller's reference image,
    following the ``reference.png`` (clean device render) / ``reference-midi.png``
    (same view with the MIDI Message List's callouts overlaid) bundling
    convention -- both siblings living in that controller's own
    ``controllers/hardware/<vendor>/<Model>/`` directory. Either entry is ``None`` when that
    file isn't bundled.

    A user-supplied absolute path (a Controller Setup attachment, issue #16)
    has no annotated sibling by convention, so it comes back as
    ``(that path, None)``.

    Which of the two a controller's ``reference_image`` actually names is
    also which one ``gui/geometry.CONTROL_GEOMETRY`` was measured against --
    the "Show real layout" overlay only lines up on that one (see
    ``ControllerImageView._load``)."""
    if not reference_image:
        return None, None
    p = Path(reference_image)
    if p.is_absolute():
        return (p if p.exists() else None), None
    stem = p.stem.removesuffix(_MIDI_SUFFIX)
    directory = CONTROLLERS_DIR / p.parent
    clean = directory / f"{stem}{p.suffix}"
    annotated = directory / f"{stem}{_MIDI_SUFFIX}{p.suffix}"
    return (clean if clean.exists() else None), (annotated if annotated.exists() else None)


def documentation_for_controller(name: str) -> Path | None:
    """Return the bundled local document for a controller, when available."""
    filename = DOCUMENTS.get(name)
    path = CONTROLLERS_DIR / filename if filename else None
    return path if path is not None and path.exists() else None


class _ZoomableView(QGraphicsView):
    """Pannable (ScrollHandDrag) and zoomable (mouse wheel); also emits
    markerClicked(label) for a genuine click -- press and release close
    enough together to not be a pan gesture -- on a marker carrying
    _LABEL_ROLE data, so a caller can wire real-MIDI-send to it without
    this view knowing anything about MIDI itself."""

    markerClicked = Signal(str)

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._press_pos: QPointF | None = None

    def wheelEvent(self, event) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)

    def mousePressEvent(self, event) -> None:
        self._press_pos = event.position()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        press_pos, self._press_pos = self._press_pos, None
        if press_pos is None:
            return
        moved = (event.position() - press_pos).manhattanLength()
        if moved > _CLICK_DRAG_TOLERANCE_PX:
            return  # a pan gesture, not a click
        item = self.itemAt(event.position().toPoint())
        if item is None:
            return
        label = item.data(_LABEL_ROLE)
        if label is not None:
            self.markerClicked.emit(label)



def _load_pixmap(path: Path | None) -> QPixmap | None:
    if path is None or not path.exists():
        return None
    pixmap = QPixmap(str(path))
    return None if pixmap.isNull() else pixmap

class ControllerImageView(QWidget):
    """Combo to pick a controller, a zoomable/pannable image of its official
    diagram, and a button to reset the view back to fit-to-window."""

    # "Place controls…" clicked for this installed profile (issue #363).
    placeControlsRequested = Signal(str)
    controllerChanged = Signal(str)  # the picker's controller (also moved by `set_controller`)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._combo = QComboBox()
        self._combo.addItems(catalog.CONTROLLER_NAMES)
        self._combo.currentTextChanged.connect(self._load)
        self._combo.currentTextChanged.connect(self.controllerChanged)

        reset_button = QPushButton(self.tr("Reset zoom"))
        reset_button.setToolTip(self.tr("Back to the whole controller (the wheel zooms, dragging pans)."))
        reset_button.clicked.connect(lambda: self._load(self._combo.currentText()))
        self._documentation_button = QPushButton(self.tr("Open documentation"))
        self._documentation_button.clicked.connect(self._open_documentation)
        # Only a profile the user installed has a file to store a layout in (issue #363).
        self._place_button = QPushButton(self.tr("Place controls…"))
        self._place_button.setToolTip(self.tr("Choose this controller's picture and place its controls on it"))
        self._place_button.clicked.connect(lambda: self.placeControlsRequested.emit(self._combo.currentText()))
        # The display layers (gui/layer_toggles.py): Controller photo, MIDI
        # picture, Layout markers. The Layout starts off here: this tab is
        # first a picture viewer. The old checkbox names stay as aliases.
        self._layers = LayerToggles(controller=True, midi=False, layout=False)
        self._layers.changed.connect(self._apply_layers)
        self._geometry_checkbox = self._layers.layout_box
        self._midi_checkbox = self._layers.midi_box
        self._photo_checkbox = self._layers.controller_box
        self._midi_item: QGraphicsPixmapItem | None = None
        self._placeholder: QGraphicsTextItem | None = None

        # Off by default (see gui/live_send.py's docstring): this tab is
        # looked at just to see a real photo, so a click must never send
        # real MIDI unless the user has deliberately switched this on --
        # and only makes sense while a clickable overlay is even showing.
        # Starts on a hidden tab: scan ports when first shown (issue #264).
        self._live_send = LiveSendControl(defer_port_scan=True)
        simple_mode.expert_only(self._live_send)  # an output port to pick: Expert mode only

        # The toolbar wraps onto more lines when the window is narrow (or the
        # labels long, in French or German) instead of hiding its end behind
        # a horizontal scroll bar (issue #19).
        controls = FlowLayout()
        controls.addWidget(self._combo)
        controls.addWidget(reset_button)
        controls.addWidget(self._documentation_button)
        controls.addWidget(self._place_button)
        controls.addWidget(self._layers)
        controls.addWidget(self._live_send)
        controls.addWidget(help_button(self, *help_texts.CONTROLLER_IMAGES))
        self._controls_container = QWidget()
        self._controls_container.setLayout(controls)

        self._scene = QGraphicsScene(self)
        self._view = _ZoomableView(self._scene)
        self._view.markerClicked.connect(self._on_marker_clicked)
        self._pixmap_item: QGraphicsPixmapItem | None = None
        self._overlay_items: list[QAbstractGraphicsShapeItem] = []
        self._overlay_items_by_label: dict[str, QAbstractGraphicsShapeItem] = {}
        # Labels whose physical control is currently held down (live Note On,
        # cleared on Note Off) -- drawn with a persistent amber tint.
        self._active_labels: set[str] = set()
        # Labels whose LED is lit per output-direction MIDI (Serato -> device
        # feedback on the virtual monitor port). Latched, same amber tint,
        # kept separate so an input-direction release can't clear it.
        self._led_labels: set[str] = set()
        # Accumulated jog-notch angle (degrees, 0..360) per jog geometry
        # label, from live relative jog-turn MIDI (gui/jog.py -> spin_jog).
        # Mirrors ControllerLayoutView._jog_angles; the schematic tabs and
        # the emulator already spin, this brings the decorative overlay in
        # line. _overlay_jog_notches holds the notch line item per label so
        # spin_jog can turn it in place without a full overlay redraw
        # (which would clobber an in-flight flash_key mutation).
        self._jog_angles: dict[str, float] = {}
        self._overlay_jog_notches: dict[str, QGraphicsLineItem] = {}

        self._live_send_status = QLabel("")
        self._live_send_status.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._controls_container, 0)
        # Golden rule: say what this tab is for, in one line.
        self.usage_hint = QLabel(
            self.tr(
                "Press a button on your controller: it lights up here. Tick Layout and click a control "
                "to see its MIDI; the mouse wheel zooms."
            )
        )
        self.usage_hint.setObjectName("imagesUsageHint")
        self.usage_hint.setWordWrap(True)
        layout.addWidget(self.usage_hint, 0)
        layout.addWidget(self._view)
        layout.addWidget(self._live_send_status)

        self._load(self._combo.currentText())

    def refresh_controllers(self) -> None:
        """Repopulates the controller combo from the live registry — call after
        a controller is registered mid-session (see gui/controller_setup.py's
        "Apply now" action), since CONTROLLER_NAMES was only read once at
        __init__ time otherwise."""
        current = self._combo.currentText()
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.addItems(catalog.CONTROLLER_NAMES)
        restored = self._combo.findText(current)
        self._combo.setCurrentIndex(max(restored, 0))
        self._combo.blockSignals(False)
        self._load(self._combo.currentText())

    def show_only(self, names: set[str]) -> None:
        """Simple mode: only these controllers in the picker (empty = all);
        a hidden current controller gives way to the first one kept."""
        view = self._combo.view()
        for index in range(self._combo.count()):
            view.setRowHidden(index, bool(names) and self._combo.itemText(index) not in names)
        if names and self._combo.currentText() not in names:
            first = next((i for i in range(self._combo.count()) if self._combo.itemText(i) in names), None)
            if first is not None:
                self._combo.setCurrentIndex(first)

    def set_controller(self, name: str) -> bool:
        """Selects a controller by name; returns False if not present."""
        index = self._combo.findText(name)
        if index < 0:
            return False
        self._combo.setCurrentIndex(index)
        return True

    def set_picker_visible(self, visible: bool) -> None:
        """The Controller tabs' shared bar picks the controller: this view's own picker can go."""
        self._combo.setVisible(visible)

    def current_controller_name(self) -> str:
        return self._combo.currentText()

    def _load(self, name: str) -> None:
        definition = catalog._registry._REGISTRY.get(name)
        # only your own profiles get placed by hand: hidden rather than greyed out for the others
        self._place_button.setVisible(
            definition is not None and (definition.plugin_id or "").startswith(USER_PLUGIN_PREFIX)
        )
        documentation = documentation_for_controller(name)
        self._documentation_button.setEnabled(documentation is not None)
        self._documentation_button.setToolTip(
            str(documentation) if documentation is not None else self.tr("No local controller document bundled")
        )
        self._scene.clear()
        self._pixmap_item = None
        self._midi_item = None
        self._placeholder = None
        self._overlay_items = []
        self._overlay_items_by_label = {}
        self._active_labels.clear()  # held-state is per-controller
        self._led_labels.clear()  # LED-state is per-controller
        self._jog_angles.clear()  # jog rotation is per-controller
        self._overlay_jog_notches = {}
        self._view.resetTransform()

        reference = image_for_controller(name)
        clean_path, annotated_path = image_variants(reference)
        canonical_path = _resolve_image_path(reference)
        photo_path = clean_path or canonical_path
        midi_path = annotated_path if annotated_path is not None and annotated_path != photo_path else None
        photo = _load_pixmap(photo_path)
        midi = _load_pixmap(midi_path)
        if photo is not None:
            # Always in the scene: CONTROL_GEOMETRY's fractions map onto its
            # size even while the photo itself is hidden (Layout only).
            self._pixmap_item = QGraphicsPixmapItem(photo)
            self._scene.addItem(self._pixmap_item)
        if midi is not None:
            self._midi_item = QGraphicsPixmapItem(midi)
            self._scene.addItem(self._midi_item)
        # The markers were measured on the canonical image, so the Layout is
        # only offered while that's the one the Controller layer shows.
        has_geometry = name in CONTROL_GEOMETRY and photo is not None and photo_path == canonical_path
        self._layers.set_available(photo=photo is not None, midi=midi is not None, layout=has_geometry)
        if not has_geometry:
            self._geometry_checkbox.setToolTip(
                self.tr("No control geometry modeled yet for this controller.")
            )
        self._apply_layers(fit=True)

    def _apply_layers(self, fit: bool = False) -> None:
        """Show the ticked layers without reloading the controller, so a
        toggle keeps the zoom and the live held/LED/jog state."""
        state = self._layers.state()
        if self._pixmap_item is not None:
            self._pixmap_item.setVisible(state.photo)
        if self._midi_item is not None:
            self._midi_item.setVisible(state.midi)
        if self._placeholder is not None:
            self._scene.removeItem(self._placeholder)
            self._placeholder = None
        self._draw_geometry_overlay()
        shown = self._midi_item if state.midi else self._pixmap_item
        if shown is None:
            name = self._combo.currentText()
            self._placeholder = QGraphicsTextItem(
                self.tr("Image not found: {image}").format(image=image_for_controller(name) or name)
            )
        elif not (state.photo or state.midi or state.layout):
            self._placeholder = QGraphicsTextItem(self.tr("All layers are off: tick Controller, MIDI or Layout."))
        if self._placeholder is not None:
            # Kept inside the graphics scene: embedding a QWidget here (via
            # addWidget) can leave a deleted QLabel proxy behind when the
            # scene is cleared during a controller switch.
            self._placeholder.setDefaultTextColor(Qt.GlobalColor.darkGray)
            self._scene.addItem(self._placeholder)
        if shown is None:
            self._scene.setSceneRect(self._scene.itemsBoundingRect())
            return
        rect = shown.boundingRect()
        self._scene.setSceneRect(rect)
        if fit or self._view.transform().isIdentity():
            self._view.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)

    def _draw_geometry_overlay(self) -> None:
        """Colored markers over the real photo at each modeled control's
        true position (gui/geometry.CONTROL_GEOMETRY) -- the DJ layout visual
        fidelity chantier (issue #13). Decorative only, like the rest of this
        tab: no click handling, no binding to loaded config."""
        for item in (*self._overlay_items, *self._overlay_jog_notches.values()):
            self._scene.removeItem(item)
        self._overlay_items = []
        self._overlay_items_by_label = {}
        self._overlay_jog_notches = {}
        # isEnabled() gates out the "checked but the annotated variant is on
        # screen" case -- CONTROL_GEOMETRY only aligns to the canonical image.
        if self._pixmap_item is None or not self._layers.state().layout:
            return
        pixmap = self._pixmap_item.pixmap()
        image_w, image_h = pixmap.width(), pixmap.height()
        geometry = CONTROL_GEOMETRY.get(self._combo.currentText(), {})
        for label, geom in geometry.items():
            rect = QRectF(
                geom.x * image_w,
                geom.y * image_h,
                geom.w * image_w,
                geom.h * image_h,
            )
            fill, pen = self._marker_look(label, geom)
            shape_item: QAbstractGraphicsShapeItem = (
                QGraphicsEllipseItem(rect) if geom.shape == "circle" else QGraphicsRectItem(rect)
            )
            shape_item.setBrush(QBrush(fill))
            shape_item.setPen(pen)
            shape_item.setToolTip(label)
            shape_item.setData(_LABEL_ROLE, label)
            self._scene.addItem(shape_item)
            self._overlay_items.append(shape_item)
            self._overlay_items_by_label[label] = shape_item

            # A jog marker gets a rotating notch line (like the schematic
            # layouts' jog glyph), turned by spin_jog from live relative
            # jog-turn MIDI. Kept as its own item so spin_jog can setLine()
            # it in place rather than redraw the whole overlay.
            if layout_mod.visual_kind_for("DISPLAY", label) == "jog":
                notch = QGraphicsLineItem(
                    self._jog_notch_line(rect, self._jog_angles.get(label, 0.0))
                )
                notch_pen = QPen(QColor(_FLASH_COLOR))
                notch_pen.setWidth(3)
                notch.setPen(notch_pen)
                notch.setZValue(shape_item.zValue() + 1)
                notch.setData(_LABEL_ROLE, label)
                self._scene.addItem(notch)
                # Tracked only in _overlay_jog_notches (not _overlay_items,
                # whose consumers assume every entry is a .rect() shape) --
                # the cleanup loop above sweeps this dict's values too.
                self._overlay_jog_notches[label] = notch

    @staticmethod
    def _jog_notch_line(rect: QRectF, angle_deg: float) -> QLineF:
        """A line from the marker centre to its rim at ``angle_deg`` (0 = up,
        clockwise), the jog-rotation indicator over the reference photo."""
        cx, cy = rect.center().x(), rect.center().y()
        radius = min(rect.width(), rect.height()) / 2
        rad = math.radians(angle_deg)
        return QLineF(cx, cy, cx + radius * math.sin(rad), cy - radius * math.cos(rad))

    def flash_key(self, label: str) -> None:
        """Briefly (220ms) turns a modeled control's marker white on a live
        MIDI hit, mirroring ControllerLayoutView.flash_key on the schematic
        tabs. A no-op if that label isn't currently drawn -- the overlay is
        off, the control isn't modeled, or a different controller is shown."""
        item = self._overlay_items_by_label.get(label)
        if item is None:
            return
        flash_fill = QColor(_FLASH_COLOR)
        flash_fill.setAlpha(200)
        item.setBrush(QBrush(flash_fill))
        controller = self._combo.currentText()
        QTimer.singleShot(_FLASH_DURATION_MS, lambda: self._clear_flash(controller, label))

    def _clear_flash(self, controller: str, label: str) -> None:
        # The controller/overlay may have changed since the flash was
        # scheduled; only restore the marker if it's still the same one.
        if self._combo.currentText() != controller:
            return
        item = self._overlay_items_by_label.get(label)
        geom = CONTROL_GEOMETRY.get(controller, {}).get(label)
        if item is None or geom is None:
            return
        # Fall back to the amber tint, not the resting colour, if the control
        # is still held or its LED still lit when the flash pulse expires.
        fill, pen = self._marker_look(label, geom)
        item.setBrush(QBrush(fill))
        item.setPen(pen)

    def _restyle_label(self, label: str) -> None:
        """Repaint one overlay marker to match its current amber/resting
        state (amber when held or LED-lit, resting colour otherwise)."""
        item = self._overlay_items_by_label.get(label)
        if item is None:
            return
        geom = CONTROL_GEOMETRY.get(self._combo.currentText(), {}).get(label)
        if geom is None:
            return
        fill, pen = self._marker_look(label, geom)
        item.setBrush(QBrush(fill))
        item.setPen(pen)

    def _marker_look(self, label: str, geom) -> tuple[QColor, QPen]:
        """Fill = a light seen from the DJ software; a thick amber outline =
        pressed on the controller (the pad's own light belongs to Serato)."""
        if label in self._led_labels:
            fill = QColor(_ACTIVE_COLOR)
            fill.setAlpha(_ACTIVE_FILL_ALPHA)
        else:
            fill = QColor(geom.color)
            fill.setAlpha(110)
        if label in self._active_labels:
            pen = QPen(QColor(_ACTIVE_COLOR), 4)
            pen.setCosmetic(True)  # 4 screen pixels whatever the zoom
        else:
            pen = QPen(QColor(_ACTIVE_COLOR) if label in self._led_labels else QColor(geom.color), 3)
        return fill, pen

    def set_active(self, label: str, active: bool) -> None:
        """Persistent "held down" highlight for a modeled control -- called
        by MainWindow._on_live_midi_event on a live Note On (active=True) /
        Note Off (active=False). A no-op if the state doesn't actually
        change or the label isn't currently drawn."""
        if (label in self._active_labels) == active:
            return
        if active:
            self._active_labels.add(label)
        else:
            self._active_labels.discard(label)
        self._restyle_label(label)

    def set_led(self, label: str, active: bool) -> None:
        """Latched LED highlight for a modeled control, driven by
        output-direction MIDI (Serato lighting the control up). Same amber
        look as set_active but a separate set -- see the _led_labels comment."""
        if (label in self._led_labels) == active:
            return
        if active:
            self._led_labels.add(label)
        else:
            self._led_labels.discard(label)
        self._restyle_label(label)

    def spin_jog(self, label: str, delta_ticks: int) -> None:
        """Turn a jog marker's notch by ``delta_ticks`` signed relative MIDI
        ticks, integrated into a running 0..360 angle -- the decorative
        overlay's version of ControllerLayoutView.spin_jog. No-op for a zero
        delta or a label with no notch currently drawn (overlay off, not a
        jog, or a different controller shown)."""
        if not delta_ticks:
            return
        angle = (
            self._jog_angles.get(label, 0.0) + delta_ticks * _JOG_DEGREES_PER_TICK
        ) % 360.0
        self._jog_angles[label] = angle
        notch = self._overlay_jog_notches.get(label)
        rect = self._geometry_rect(label)
        if notch is not None and rect is not None:
            notch.setLine(self._jog_notch_line(rect, angle))

    def _geometry_rect(self, label: str) -> QRectF | None:
        """The scene rect a CONTROL_GEOMETRY entry maps to over the current
        reference image, or None if nothing's drawn / the label is unknown."""
        if self._pixmap_item is None:
            return None
        geom = CONTROL_GEOMETRY.get(self._combo.currentText(), {}).get(label)
        if geom is None:
            return None
        pixmap = self._pixmap_item.pixmap()
        return QRectF(
            geom.x * pixmap.width(),
            geom.y * pixmap.height(),
            geom.w * pixmap.width(),
            geom.h * pixmap.height(),
        )

    def _on_marker_clicked(self, label: str) -> None:
        """Resolves a clicked overlay marker's label back to a raw trigger
        and sends it via the shared LiveSendControl -- a no-op unless live
        send is on and a port is selected. This view has no other click
        behavior to interfere with (unlike ControllerLayoutView's cross-tab
        navigation), so there's nothing to preserve here beyond the
        existing flash-on-live-hit path.

        Passes the *raw* label (e.g. "Pad 3 (R)"), not the merged key
        cell_key_for_geometry_label() would collapse it to, so
        LiveSendControl's layout.resolve_side_aware_variant() can tell a
        right-pad-grid marker's click apart from its left counterpart's --
        otherwise clicking the right grid here would silently resolve/send
        the left grid's deck (1/3) trigger instead of the right's (2/4)."""
        controller = self._combo.currentText()
        merged_key = layout_mod.cell_key_for_geometry_label(controller, label)
        if merged_key is None:
            self._live_send_status.setText(
                self.tr("{control}: no raw MIDI trigger known for this control.").format(control=label)
            )
            return
        key = (
            (merged_key[0], merged_key[1], label)
            if label.endswith(layout_mod._RIGHT_GRID_SUFFIX)
            else merged_key
        )
        sent = self._live_send.resolve_and_send(controller, key)
        if sent is None:
            self._live_send_status.setText("")
            return
        channel = sent.channels[0] if sent.channels else "?"
        self._live_send_status.setText(
            self.tr("LIVE SENT — {control}: ch{channel} {kind} {data1}").format(
                control=label, channel=channel, kind=sent.note_or_cc, data1=sent.data1
            )
        )

    def _open_documentation(self) -> None:
        documentation = documentation_for_controller(self._combo.currentText())
        if documentation is not None:
            QDesktopServices.openUrl(documentation.as_uri())


__all__ = [
    "CONTROLLERS_DIR",
    "DOCUMENTS",
    "IMAGES",
    "ControllerImageView",
    "documentation_for_controller",
    "image_for_controller",
    "image_variants",
]
