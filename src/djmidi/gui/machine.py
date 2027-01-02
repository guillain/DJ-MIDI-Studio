"""Live tools drawn as machines: a faceplate with screws and an engraved nameplate, a backlit screen, LEDs
and rubber keys, so the sampler, the looper or the Live Dashboard are told apart at a glance and the app looks
like the gear it drives.

A **look** (`LOOKS`, Preferences → Look → Live tools) says how they are drawn: `MACHINES` (the faceplates) or
`CLASSIC` (the app's usual frames). Each look is a set of colour tokens over the theme's own (`look_colours`),
so a custom look later (the DJ's own colours, a virtual controller's skin) is one more entry. Every widget here
redraws when the look or the theme changes (`signals.lookChanged`, `theme.signals.themeChanged`).

    machine = MachineFrame(self.tr("Sampler"))
    screen = LcdScreen()
    big = screen.add_line(size=22)
    keys = [hardware_key(button) for button in …]
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QObject,
    QPointF,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractScrollArea,
    QAbstractSpinBox,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from djmidi import looks
from djmidi.gui.theme import colors as theme_colors
from djmidi.gui.theme import current_mode
from djmidi.gui.theme import signals as theme_signals
from djmidi.i18n import QT_TRANSLATE_NOOP

MACHINES = "machines"
CLASSIC = "classic"
MAKER = "DJ MIDI STUDIO"  # engraved on every faceplate: the app's own name, never a maker's


@dataclass(frozen=True)
class Look:
    """How the live tools are drawn: `faceplate` False = the app's usual frames; `colours[mode]` = tokens for
    the light / dark theme (missing ones come from the theme)."""

    id: str
    label: str  # marked for translation, context "Machine"; a custom look's is the DJ's own name
    faceplate: bool
    colours: dict[str, dict[str, str]] = field(default_factory=dict)
    custom: looks.CustomLook | None = None  # the DJ's own look (its label is not translated)
    guest: bool = False  # another DJ's look, shown while they share a controller (Mix Together); not kept
    library: bool = False  # one of the ready-made looks (`looks.LIBRARY`): its label is translated

    def shown_label(self) -> str:
        if self.library:
            return QCoreApplication.translate("Looks", self.label)
        return self.custom.name if self.custom is not None else QCoreApplication.translate("Machine", self.label)


LOOKS: dict[str, Look] = {
    MACHINES: Look(
        MACHINES,
        QT_TRANSLATE_NOOP("Machine", "Machines: like hardware"),
        True,
        {
            "dark": {  # graphite anodised aluminium, a green backlit screen
                "face_top": "#30363f", "face_bottom": "#1b1f26", "face_edge": "#07090c", "face_light": "#4a525e",
                "engrave": "#a9b4c2", "screw": "#69727e", "screw_slot": "#1a1e24",
                "lcd_bg": "#07150e", "lcd_bg2": "#0c2418", "lcd_text": "#7dffb2", "lcd_dim": "#2c6b48",
                "key_top": "#3c444f", "key_bottom": "#262c34", "key_edge": "#0b0e12", "key_text": "#e9eef5",
            },
            "light": {  # brushed silver aluminium, the same backlit screen
                "face_top": "#e3e7ec", "face_bottom": "#c3c9d1", "face_edge": "#7f8893", "face_light": "#fbfcfd",
                "engrave": "#3b4552", "screw": "#a2abb6", "screw_slot": "#56606c",
                "lcd_bg": "#0a1d13", "lcd_bg2": "#10301f", "lcd_text": "#8dffbe", "lcd_dim": "#2f7550",
                "key_top": "#f4f6f8", "key_bottom": "#d2d8df", "key_edge": "#7f8893", "key_text": "#1c2530",
            },
        },
    ),
    CLASSIC: Look(CLASSIC, QT_TRANSLATE_NOOP("Machine", "Classic: the app's usual frames"), False),
}


class _LookSignals(QObject):
    lookChanged = Signal(str)
    lookPicked = Signal(str)  # the DJ picked a look from a machine's menu: MainWindow keeps it in Preferences
    componentPicked = Signal(str, bool)  # a component shown as hardware or not, from its menu: kept too


signals = _LookSignals()
_current = MACHINES


def current_look() -> Look:
    return LOOKS.get(_current, LOOKS[MACHINES])


# The app's components, each shown as hardware or not on its own (an emulator: "emulator:<controller>").
MONITOR, ROUTING, CLOCK, METRONOME, DASHBOARD, STUDIO, DESIGNER = (
    "monitor", "routing", "clock", "metronome", "dashboard", "studio", "designer"
)
HOME, HUB, SETUP, IMAGES, BY_CHANNEL, BY_DECK, BY_CONTROLLER, TRACKS, SAMPLES, MIX = (
    "home", "hub", "setup", "images", "by_channel", "by_deck", "by_controller", "tracks", "samples", "mix"
)
EMULATOR = "emulator:"
LIVE_COMPONENTS = (DASHBOARD, MONITOR, ROUTING, CLOCK, METRONOME)
PAGE_COMPONENTS = (HOME, HUB, SETUP, IMAGES, STUDIO, DESIGNER, BY_CHANNEL, BY_DECK, BY_CONTROLLER, TRACKS, SAMPLES, MIX)
COMPONENTS = LIVE_COMPONENTS + PAGE_COMPONENTS
COMPONENT_LABELS = {
    HOME: QT_TRANSLATE_NOOP("Machine", "Dashboard"),
    HUB: QT_TRANSLATE_NOOP("Machine", "My controllers"),
    SETUP: QT_TRANSLATE_NOOP("Machine", "Setup"),
    IMAGES: QT_TRANSLATE_NOOP("Machine", "Images"),
    BY_CHANNEL: QT_TRANSLATE_NOOP("Machine", "By Channel"),
    BY_DECK: QT_TRANSLATE_NOOP("Machine", "By Deck"),
    BY_CONTROLLER: QT_TRANSLATE_NOOP("Machine", "By Controller"),
    TRACKS: QT_TRANSLATE_NOOP("Machine", "Tracks"),
    SAMPLES: QT_TRANSLATE_NOOP("Machine", "Samples"),
    MIX: QT_TRANSLATE_NOOP("Machine", "Mix Together"),
    DASHBOARD: QT_TRANSLATE_NOOP("Machine", "Live Dashboard"),
    MONITOR: QT_TRANSLATE_NOOP("Machine", "Live Monitor"),
    ROUTING: QT_TRANSLATE_NOOP("Machine", "MIDI Routing"),
    CLOCK: QT_TRANSLATE_NOOP("Machine", "MIDI Clock"),
    METRONOME: QT_TRANSLATE_NOOP("Machine", "Metronome"),
    STUDIO: QT_TRANSLATE_NOOP("Machine", "Studio"),
    DESIGNER: QT_TRANSLATE_NOOP("Machine", "Designer"),
}
HARDWARE_BY_DEFAULT = frozenset({DASHBOARD, MONITOR, ROUTING, CLOCK, METRONOME})  # the live tools
_hardware: dict[str, bool] = {}


def as_hardware(component: str) -> bool:
    """Whether a component is shown as hardware (in a machines look); the DJ's choice, else its default."""
    return _hardware.get(component, component in HARDWARE_BY_DEFAULT)


def hardware_choices() -> dict[str, bool]:
    return dict(_hardware)


def set_hardware_choices(choices: dict[str, bool]) -> None:
    """The DJ's choices (Preferences), every component redrawn."""
    _hardware.clear()
    _hardware.update({key: bool(on) for key, on in choices.items() if isinstance(key, str)})
    signals.lookChanged.emit(_current)


def refresh() -> None:
    """Every machine looks again (a component's name changed: an emulator's controller)."""
    signals.lookChanged.emit(_current)


def set_as_hardware(component: str, on: bool) -> None:
    if as_hardware(component) != on:
        _hardware[component] = on
        signals.lookChanged.emit(_current)


def pick_as_hardware(component: str, on: bool) -> None:
    """Switched from the component's right-click menu: applied at once, kept by MainWindow."""
    set_as_hardware(component, on)
    signals.componentPicked.emit(component, on)


def set_look(look_id: str) -> None:
    """Switch every live tool to `look_id` (an unknown one: Machines)."""
    global _current
    look_id = look_id if look_id in LOOKS else MACHINES
    if look_id != _current:
        _current = look_id
        signals.lookChanged.emit(look_id)


def look_colours(look_id: str | None = None) -> dict[str, str]:
    """The theme's tokens with the look's over them (for the theme in use); `look_id` = another look than the
    live tools' own (a virtual controller's skin)."""
    tokens = theme_colors()
    tokens.update(LOOKS[MACHINES].colours.get(current_mode(), {}))  # defaults for every token used here
    look = current_look() if look_id is None else LOOKS.get(look_id, LOOKS[MACHINES])
    tokens.update(look.colours.get(current_mode(), {}))
    return tokens


def look_menu(parent: QWidget, component: str = "", name: str = "") -> QMenu:
    """Every look to pick (the one in use ticked) and My looks…; a pick applies at once and is kept. On a
    component (`name` shown): its own Show as hardware switch first."""
    menu = QMenu(parent)
    if component:
        own = menu.addAction(QCoreApplication.translate("Machine", "Show {name} as hardware").format(name=name))
        own.setCheckable(True)
        own.setChecked(as_hardware(component))
        own.setEnabled(current_look().faceplate)
        own.toggled.connect(lambda on: pick_as_hardware(component, on))
        menu.addSeparator()
    library = QMenu(QCoreApplication.translate("Machine", "Library: inspired by DJ gear"), menu)
    for look in LOOKS.values():
        if look.guest:
            continue
        action = (library if look.library else menu).addAction(look.shown_label())
        action.setCheckable(True)
        action.setChecked(look.id == current_look().id)
        action.triggered.connect(lambda _checked=False, look_id=look.id: pick_look(look_id))
        if look.library and look.id == current_look().id:
            library.setTitle(library.title() + " ✓")
    menu.addMenu(library)
    menu.addSeparator()
    editor = menu.addAction(QCoreApplication.translate("Machine", "My looks…"))
    editor.triggered.connect(lambda: open_look_editor(parent))
    return menu


def pick_look(look_id: str) -> None:
    """The DJ picked `look_id` from a machine: applied everywhere, and kept (`lookPicked`)."""
    set_look(look_id)
    signals.lookPicked.emit(current_look().id)


def open_look_editor(parent: QWidget | None) -> None:
    from djmidi.gui.look_editor import LookEditor

    editor = LookEditor(parent.window() if parent is not None else None, current_look().id)
    editor.saved.connect(pick_look)  # a look made from a machine's menu: worn at once
    editor.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
    editor.open()


def _custom_entry(custom: looks.CustomLook) -> Look:
    colours = looks.tokens(custom)
    return Look(custom.id, custom.name, True, {"dark": colours, "light": colours}, custom)  # the same in both themes


def set_custom_looks(customs: list[looks.CustomLook]) -> None:
    """Make the DJ's own looks (`looks.load_all`) choosable next to the built-in ones. A look in use that is gone
    falls back to Machines; one in use that changed is redrawn."""
    global _current
    for look_id in [key for key, look in LOOKS.items() if look.custom is not None and not look.guest and not look.library]:
        del LOOKS[look_id]
    for custom in customs:
        LOOKS[custom.id] = _custom_entry(custom)
    if _current not in LOOKS:
        _current = MACHINES
    signals.lookChanged.emit(_current)


def custom_looks() -> list[looks.CustomLook]:
    return [look.custom for look in LOOKS.values() if look.custom is not None and not look.guest and not look.library]


def grouped_looks(faceplate_only: bool = False) -> list[list[Look]]:
    """Every look in its group (built-in, the library, the DJ's own), for lists with a line between groups."""
    shown = [look for look in LOOKS.values() if not look.guest and (look.faceplate or not faceplate_only)]
    groups = [
        [look for look in shown if look.custom is None],
        [look for look in shown if look.library],
        [look for look in shown if look.custom is not None and not look.library],
    ]
    return [group for group in groups if group]


def fill_look_combo(combo, faceplate_only: bool = False) -> None:
    """A combo of looks by group (a line between the built-in ones, the library and the DJ's own)."""
    for number, group in enumerate(grouped_looks(faceplate_only)):
        if number:
            combo.insertSeparator(combo.count())
        for look in group:
            combo.addItem(look.shown_label(), look.id)


def library_looks() -> list[Look]:
    """The ready-made looks inspired by DJ gear, in the library's order."""
    return [look for look in LOOKS.values() if look.library]


def _register_library() -> None:
    for slug, label, custom in looks.LIBRARY:
        colours = looks.tokens(custom)
        look_id = looks.LIBRARY_PREFIX + slug
        LOOKS[look_id] = Look(look_id, label, True, {"dark": colours, "light": colours}, custom, library=True)


def faceplate_looks() -> list[Look]:
    """Looks a virtual controller can wear: every one with a faceplate (another DJ's shown one left out)."""
    return [look for look in LOOKS.values() if look.faceplate and not look.guest]


GUEST = "shared:"


_register_library()

def guest_look(custom: looks.CustomLook) -> str:
    """Another DJ's look, for the controller they share: drawable by its id (`GUEST` + its colours) this session,
    never listed with the DJ's own nor saved (`keep_look` does that)."""
    look_id = GUEST + "".join(custom.colour(key)[1:] for key in looks.COLOURS)
    colours = looks.tokens(custom)
    LOOKS[look_id] = Look(look_id, custom.name, True, {"dark": colours, "light": colours}, custom, guest=True)
    return look_id


def keep_look(custom: looks.CustomLook) -> looks.CustomLook:
    """Save another DJ's look among the DJ's own (a new file, even with the same name) and offer it."""
    from djmidi import user_paths

    saved = looks.save(user_paths.subfolder(looks.FOLDER), looks.CustomLook(custom.name, *(custom.colour(k) for k in looks.COLOURS)))
    load_custom_looks()
    return saved


def load_custom_looks() -> None:
    """The workspace's `Looks` folder (real app and tests alike: each test has its own workspace)."""
    from djmidi import user_paths

    set_custom_looks(looks.load_all(user_paths.subfolder(looks.FOLDER)))


class _Follower(QObject):
    """A child of the widget: its slot goes with the widget, so a deleted widget is never restyled."""

    def __init__(self, widget: QWidget, restyle) -> None:
        super().__init__(widget)
        self._restyle = restyle
        signals.lookChanged.connect(self.changed)
        theme_signals.themeChanged.connect(self.changed)
        widget.installEventFilter(self)  # put in a component (or shown in one): its switch may differ

    def changed(self, _value: str = "") -> None:
        self._restyle()

    def eventFilter(self, watched, event) -> bool:
        if event.type() in (QEvent.Type.ParentChange, QEvent.Type.Show):
            self._restyle()
        return False


def _follow_look(widget: QWidget, restyle) -> None:
    """Call `restyle` now and whenever the look or the theme changes (while `widget` lives)."""
    restyle()
    _Follower(widget, restyle)


follow_look = _follow_look


def _component_frame(widget: QWidget) -> MachineFrame | None:
    """The whole component `widget` sits in (the nearest machine with a component of its own)."""
    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, MachineFrame) and parent._component:
            return parent
        parent = parent.parentWidget()
    return None


def plated_at(widget: QWidget) -> bool:
    """Whether `widget` shows as hardware: a machines look, and the component it sits in shown as hardware."""
    if isinstance(widget, MachineFrame):
        return widget.plated()
    frame = _component_frame(widget)
    return frame.plated() if frame is not None else current_look().faceplate

# A virtual controller's usual board (no skin): the Designer's colours as they always were.
USUAL_BOARD = {
    "board": "#161a20", "panel": "#1d2128", "edge": "#3a414c", "control": "#2a2f38", "control_bottom": "#2a2f38",
    "control_edge": "#3a414c", "ink": "#e9edf2", "muted_ink": "#8b95a3", "header": "#aab3bf", "cell": "#3a414c",
}


def _readable_fade(ink: str, key: str, key_bottom: str) -> str:
    """`ink` faded towards its key (a control with no function yet), never below 4.5:1 on any part of the key."""
    from djmidi.gui.accessibility import contrast_ratio

    for amount in (0.3, 0.25, 0.2, 0.15, 0.1, 0.05):
        faded = looks.mix(ink, key, amount)
        if min(contrast_ratio(faded, key), contrast_ratio(faded, key_bottom)) >= 4.5:
            return faded
    return ink


def skin_palette(skin: str) -> dict[str, str]:
    """The colours a virtual controller is drawn with: `skin` = a look with a faceplate (a deleted one: Machines),
    "" or a look without faceplate = the usual board. A skinned board has `plate` set: its matrices are faceplates."""
    look = LOOKS.get(skin) if skin else None
    if not skin or (look is not None and not look.faceplate):
        return dict(USUAL_BOARD)
    c = look_colours(skin)
    return {
        "board": looks.mix(c["face_bottom"], "#000000", 0.65), "panel": c["face_top"], "edge": c["face_edge"],
        "control": c["key_top"], "control_bottom": c["key_bottom"], "control_edge": c["key_edge"],
        "ink": c["key_text"], "muted_ink": _readable_fade(c["key_text"], c["key_top"], c["key_bottom"]), "header": c["engrave"],
        "cell": looks.mix(c["face_bottom"], c["engrave"], 0.4), "plate": "1", **{key: c[key] for key in (
            "face_top", "face_bottom", "face_edge", "face_light", "engrave", "screw", "screw_slot")},
    }


_CONTROLS = (QAbstractButton, QAbstractSpinBox, QComboBox, QLineEdit, QAbstractScrollArea, QLabel)


class MachineFrame(QFrame):
    """A machine's faceplate: a metal plate with a screw in each corner, its name engraved on top with a power
    LED (`set_power`) and the maker's name on the right. Lay its content out in `body`.

    In the classic look it is what the app showed before: `classic="section"` = a small uppercase title over
    the content (`action_groups.action_section`), `classic="group"` = a titled frame (a group box),
    `classic="plain"` = nothing around the content (a window that titles it itself)."""

    NAMEPLATE = 26

    def __init__(
        self, title: str, parent: QWidget | None = None, classic: str = "group", component: str | Callable[[], str] = ""
    ) -> None:
        super().__init__(parent)
        self._component = component  # a whole component: on a faceplate only while it is shown as hardware
        self._title = title
        self._power = False
        self._classic = classic
        self.setObjectName("machineFrame")
        self.setToolTip(QCoreApplication.translate("Machine", "Right-click to change how the live tools look"))
        outer = QVBoxLayout(self)
        outer.setSpacing(4)
        self._label = QLabel(title.upper())
        self._label.setProperty("sectionTitle", True)
        outer.addWidget(self._label)
        self.body = QWidget()
        self.body.setObjectName("machineBody")
        outer.addWidget(self.body)
        _follow_look(self, self._restyle)

    def title(self) -> str:
        return self._title

    def setTitle(self, title: str) -> None:
        self._title = title
        self._label.setText(title.upper())
        self.update()

    def set_power(self, on: bool) -> None:
        """The power LED beside the name: lit while the machine runs."""
        if on != self._power:
            self._power = on
            self.update()

    def component(self) -> str:
        return self._component() if callable(self._component) else self._component

    def contextMenuEvent(self, event) -> None:  # a right-click on any machine: change the look right there
        owner = self if self._component else _component_frame(self)
        component, name = (owner.component(), owner._title) if owner is not None else ("", "")
        look_menu(self, component, name).exec(event.globalPos())

    def power(self) -> bool:
        return self._power

    def plated(self) -> bool:
        """On a faceplate now: a machines look, and for a whole component its Show as hardware switch."""
        component = self.component()
        if component:
            return current_look().faceplate and as_hardware(component)
        owner = _component_frame(self)
        return owner.plated() if owner is not None else current_look().faceplate

    def _restyle(self) -> None:
        plate = self.plated()
        section = not plate and self._classic == "section"
        self._label.setVisible(section)
        layout = self.layout()
        # on the metal every part is the machine's: labels engraved, fields and lists on screens, buttons keys
        self.body.setStyleSheet(panel_stylesheet("QWidget#machineBody") if plate else "")
        if plate:
            if not self._component:  # a whole component: its body's stylesheet does it, and undoes it
                for child in self.body.findChildren(QWidget):  # rows of buttons, boxes of fields: see-through too
                    if not isinstance(child, _CONTROLS) and child.objectName() in ("", "machineRow"):
                        child.setObjectName("machineRow")  # its own rule: a renamed widget keeps its old style
                        child.setStyleSheet("QWidget#machineRow { background: transparent; }")
            layout.setContentsMargins(14, self.NAMEPLATE + 8, 14, 12)
        elif section:
            layout.setContentsMargins(0, 6, 0, 2)
        elif self._classic == "plain":
            layout.setContentsMargins(0, 0, 0, 0)
        else:
            layout.setContentsMargins(8, 26, 8, 8)
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._restyle()  # rows added after it was made get the see-through too

    def paintEvent(self, event) -> None:
        c = look_colours()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if not self.plated():
            if self._classic in ("section", "plain"):
                return  # its title is a label (action_section), or it had none
            painter.setPen(QPen(QColor(c["panel_border"]), 1))
            painter.setBrush(QColor(c["panel_bg"]))
            painter.drawRoundedRect(rect.adjusted(0, 8, 0, 0), 8, 8)
            self._name(painter, c["title"], QRectF(12, 0, rect.width() - 24, 18), led=False)
            return
        paint_plate(painter, rect, c, True)
        rule = QColor(c["face_edge"])
        rule.setAlpha(120)
        painter.setPen(QPen(rule, 1))
        painter.drawLine(QPointF(24, self.NAMEPLATE + 2), QPointF(rect.width() - 24, self.NAMEPLATE + 2))
        self._name(painter, c["engrave"], QRectF(22, 4, rect.width() - 44, self.NAMEPLATE - 4), led=True)

    def _name(self, painter: QPainter, colour: str, area: QRectF, led: bool) -> None:
        font = QFont(self.font())
        font.setBold(True)
        font.setPointSizeF(max(8.0, font.pointSizeF() * 0.85))
        font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 118)
        font.setCapitalization(QFont.Capitalization.AllUppercase)
        painter.setFont(font)
        left = area.left()
        if led:
            draw_led(painter, QPointF(left + 5, area.center().y()), 4, QColor("#35e07a"), self._power)
            left += 16
            shadow = QColor(look_colours()["face_light"])  # engraved: a light edge under dark letters
            shadow.setAlpha(70)
            painter.setPen(shadow)
            painter.drawText(QRectF(left, area.top() + 1, area.width(), area.height()), Qt.AlignmentFlag.AlignVCenter, self._title)
        painter.setPen(QColor(colour))
        painter.drawText(QRectF(left, area.top(), area.width(), area.height()), Qt.AlignmentFlag.AlignVCenter, self._title)
        title_width = painter.fontMetrics().horizontalAdvance(self._title.upper())
        if led:
            maker = QFont(font)
            maker.setBold(False)
            maker.setPointSizeF(max(7.0, font.pointSizeF() * 0.8))
            painter.setFont(maker)
            if left + title_width + 24 + painter.fontMetrics().horizontalAdvance(MAKER) > area.right():
                return  # a narrow plate: its own name only
            faint = QColor(colour)
            faint.setAlpha(150)
            painter.setPen(faint)
            painter.drawText(area, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, MAKER)


def panel_stylesheet(scope: str) -> str:
    """What the parts laid on a faceplate look like (`scope` = the plate's content): labels and tick boxes
    engraved on the metal (a tick box = a light), fields, lists and tables as screens, buttons as rubber keys."""
    c = look_colours()
    field = (
        f"background: {c['lcd_bg']}; color: {c['lcd_text']}; border: 1px solid {c['face_edge']}; "
        f"border-radius: 4px; selection-background-color: {c['lcd_dim']}; selection-color: {c['lcd_text']};"
    )
    key = (
        f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {c['key_top']}, stop:1 {c['key_bottom']}); "
        f"color: {c['key_text']}; border: 1px solid {c['key_edge']}; border-bottom: 3px solid {c['key_edge']}; "
        "border-radius: 5px; padding: 4px 10px 3px 10px; font-weight: 600;"
    )
    return (
        f"{scope} {{ background: transparent; }}"
        # every container on the plate shows the metal (the app paints each widget's background); the parts
        # that have a face of their own get it back below
        f"{scope} QWidget {{ background: transparent; }}"
        f"{scope} QScrollArea {{ border: none; }}"
        f"{scope} QTabWidget::pane {{ background: transparent; border: 1px solid {c['face_edge']}; border-radius: 6px; }}"
        f"{scope} QLabel {{ background: transparent; color: {c['engrave']}; }}"
        f"{scope} QCheckBox, {scope} QRadioButton {{ background: transparent; color: {c['engrave']}; spacing: 7px; }}"
        # tool buttons (the Designer's palette of controls): engraved names, the metal through them
        f"{scope} QToolButton {{ background: transparent; color: {c['engrave']}; border: 1px solid {c['face_edge']}; "
        f"border-radius: 6px; }}"
        f"{scope} QToolButton:hover {{ border-color: {c['accent']}; }}"
        f"{scope} QCheckBox::indicator, {scope} QRadioButton::indicator {{ width: 11px; height: 11px; "
        f"border-radius: 6px; border: 1px solid {c['face_edge']}; background: {c['lcd_bg']}; }}"
        f"{scope} QCheckBox::indicator:checked, {scope} QRadioButton::indicator:checked {{ "
        f"background: qradialgradient(cx:0.5, cy:0.5, radius:0.6, fx:0.4, fy:0.35, stop:0 #ffffff, "
        f"stop:0.45 {c['lcd_text']}, stop:1 {c['lcd_dim']}); }}"
        f"{scope} QComboBox, {scope} QAbstractSpinBox, {scope} QLineEdit {{ {field} padding: 3px 6px; }}"
        f"{scope} QComboBox:disabled, {scope} QAbstractSpinBox:disabled, {scope} QLineEdit:disabled {{ "
        f"color: {c['lcd_dim']}; }}"
        f"{scope} QComboBox QAbstractItemView {{ {field} }}"
        f"{scope} QAbstractItemView, {scope} QTextEdit, {scope} QPlainTextEdit {{ {field} "
        f"gridline-color: {c['lcd_dim']}; alternate-background-color: {c['lcd_bg2']}; }}"
        f"{scope} QHeaderView::section {{ background: {c['lcd_bg2']}; color: {c['lcd_text']}; border: none; "
        f"border-right: 1px solid {c['lcd_dim']}; padding: 3px 6px; font-weight: 600; }}"
        f"{scope} QTableCornerButton::section {{ background: {c['lcd_bg2']}; border: none; }}"
        f"{scope} QPushButton {{ {key} }}"
        f"{scope} QPushButton:pressed {{ border-bottom-width: 1px; margin-top: 2px; }}"
        f"{scope} QPushButton:checked, {scope} QPushButton#primaryAction, {scope} QPushButton#clockAction {{ "
        f"border: 2px solid {c['accent']}; border-bottom: 3px solid {c['accent']}; color: {c['accent_soft']}; }}"
        f"{scope} QPushButton:disabled {{ color: {c['disabled_text']}; }}"
        f"{scope} QPushButton[compact=\"true\"] {{ padding: 0px; border-bottom-width: 2px; }}"
        f"{scope} QGroupBox {{ background: transparent; color: {c['engrave']}; border: 1px solid {c['face_edge']}; "
        "border-radius: 6px; margin-top: 14px; padding-top: 6px; font-weight: 600; }"
        f"{scope} QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; background: transparent; color: {c['engrave']}; }}"
    )


def paint_plate(painter: QPainter, rect: QRectF, c: dict[str, str], screws: bool) -> None:
    """A brushed metal plate in `rect` with its edge catching the light, and a screw in each corner."""
    plate = QLinearGradient(0, rect.top(), 0, rect.bottom())
    plate.setColorAt(0, QColor(c["face_top"]))
    plate.setColorAt(1, QColor(c["face_bottom"]))
    painter.setPen(QPen(QColor(c["face_edge"]), 1.5))
    painter.setBrush(plate)
    painter.drawRoundedRect(rect, 10, 10)
    brush = QColor(c["face_light"])  # brushed metal: faint lines across the plate
    brush.setAlpha(14)
    painter.setPen(QPen(brush, 1))
    for y in range(int(rect.top()) + 4, int(rect.bottom()) - 4, 3):
        painter.drawLine(QPointF(rect.left() + 8, y), QPointF(rect.right() - 8, y))
    painter.setPen(QPen(QColor(c["face_light"]), 1))  # the top edge catches the light
    painter.drawLine(QPointF(rect.left() + 10, rect.top() + 1), QPointF(rect.right() - 10, rect.top() + 1))
    if screws:
        for x, y, angle in (
            (rect.left() + 8.5, rect.top() + 8.5, 30), (rect.right() - 8.5, rect.top() + 8.5, 110),
            (rect.left() + 8.5, rect.bottom() - 8.5, 75), (rect.right() - 8.5, rect.bottom() - 8.5, 160),
        ):
            _screw(painter, QPointF(x, y), c, angle)


def _screw(painter: QPainter, centre: QPointF, c: dict[str, str], angle: float) -> None:
    head = QRadialGradient(centre + QPointF(-1.2, -1.2), 5)
    head.setColorAt(0, QColor(c["face_light"]))
    head.setColorAt(1, QColor(c["screw"]))
    painter.setPen(QPen(QColor(c["face_edge"]), 0.8))
    painter.setBrush(head)
    painter.drawEllipse(centre, 3.6, 3.6)
    painter.save()
    painter.translate(centre)
    painter.rotate(angle)
    painter.setPen(QPen(QColor(c["screw_slot"]), 1.1))
    painter.drawLine(QPointF(-2.6, 0), QPointF(2.6, 0))
    painter.restore()


def draw_led(painter: QPainter, centre: QPointF, radius: float, colour: QColor, on: bool) -> None:
    """A round LED: glowing in its colour when on, a dark lens when off."""
    if on:
        glow = QRadialGradient(centre, radius * 2.6)
        halo = QColor(colour)
        halo.setAlpha(90)
        glow.setColorAt(0, halo)
        glow.setColorAt(1, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(centre, radius * 2.6, radius * 2.6)
    lens = QRadialGradient(centre + QPointF(-radius * 0.3, -radius * 0.3), radius * 1.2)
    lens.setColorAt(0, colour.lighter(170) if on else QColor(colour).darker(260))
    lens.setColorAt(1, colour if on else QColor(colour).darker(420))
    painter.setPen(QPen(QColor(0, 0, 0, 160), 0.8))
    painter.setBrush(lens)
    painter.drawEllipse(centre, radius, radius)


class Led(QWidget):
    """An LED on its own (a beat, a machine's state): `set_on`, `set_colour`."""

    def __init__(self, colour: str = "#3ddc84", parent: QWidget | None = None, size: int = 12) -> None:
        super().__init__(parent)
        self._colour = QColor(colour)
        self._on = False
        self.setFixedSize(size + 8, size + 8)
        self._radius = size / 2

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def set_on(self, on: bool) -> None:
        if on != self._on:
            self._on = on
            self.update()

    def is_on(self) -> bool:
        return self._on

    def set_colour(self, colour: str) -> None:
        self._colour = QColor(colour)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_led(painter, QPointF(self.width() / 2, self.height() / 2), self._radius, self._colour, self._on)


class LcdScreen(QFrame):
    """A backlit screen set in the faceplate: its lines (`add_line`, or `adopt` for a label made elsewhere) in
    a fixed-width font that glows. In the classic look: a plain field, or nothing at all with `bare` (the
    labels then look as they did before)."""

    def __init__(self, parent: QWidget | None = None, bare: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("lcdScreen")
        self._bare = bare
        self._column = QVBoxLayout(self)
        self._column.setSpacing(2)
        self._lines: list[tuple[QLabel, float, QFont]] = []
        _follow_look(self, self._restyle)

    def add_line(self, size: float = 11, word_wrap: bool = False) -> QLabel:
        label = QLabel()
        label.setWordWrap(word_wrap)
        label.setTextFormat(Qt.TextFormat.PlainText)
        return self.adopt(label, size)

    def adopt(self, label: QLabel, size: float = 11) -> QLabel:
        """Put `label` on the screen; the classic look gives it back its own font."""
        self._column.addWidget(label)
        self._lines.append((label, size, QFont(label.font())))
        self._restyle()
        return label

    def add_widget(self, widget: QWidget) -> None:
        widget.setObjectName(widget.objectName() or "machineRow")
        widget.setStyleSheet("QWidget#machineRow { background: transparent; }")
        self._column.addWidget(widget)

    def _restyle(self) -> None:
        c = look_colours()
        plate = plated_at(self)
        if plate:
            self._column.setContentsMargins(12, 8, 12, 8)
            self.setStyleSheet(
                f"QFrame#lcdScreen {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {c['lcd_bg']}, "
                f"stop:1 {c['lcd_bg2']}); border: 2px solid {c['face_edge']}; border-top-color: #000000; "
                f"border-radius: 6px; }}"
            )
        elif self._bare:
            self._column.setContentsMargins(0, 0, 0, 0)
            self.setStyleSheet("QFrame#lcdScreen { background: transparent; border: none; }")
        else:
            self._column.setContentsMargins(12, 8, 12, 8)
            self.setStyleSheet(
                f"QFrame#lcdScreen {{ background: {c['field_bg']}; border: 1px solid {c['field_border']}; border-radius: 6px; }}"
            )
        fixed = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        for label, size, own in self._lines:
            if plate:
                font = QFont(fixed)
                font.setPointSizeF(size)
                font.setBold(size >= 16)
                label.setFont(font)
                # in the stylesheet too: a window's own stylesheet (Stage Mode) sets label sizes over setFont
                label.setStyleSheet(
                    f"color: {c['lcd_text']}; background: transparent; border: none; font-family: '{fixed.family()}'; "
                    f"font-size: {size}pt; font-weight: {700 if size >= 16 else 400};"
                )
                glow = QGraphicsDropShadowEffect(label)
                glow.setColor(QColor(c["lcd_text"]))
                glow.setBlurRadius(10 if size >= 16 else 6)
                glow.setOffset(0, 0)
                label.setGraphicsEffect(glow)
            else:
                label.setFont(own)
                label.setStyleSheet("")
                label.setGraphicsEffect(None)  # type: ignore[arg-type]


class _Dress(QObject):
    """Paints a faceplate behind a frame built elsewhere (`dress`), before the frame draws itself."""

    def __init__(self, frame: QFrame, screws: bool) -> None:
        super().__init__(frame)
        self._frame = frame
        self._screws = screws

    def eventFilter(self, watched, event) -> bool:
        if watched is self._frame and event.type() == QEvent.Type.Paint and plated_at(self._frame):
            painter = QPainter(self._frame)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            paint_plate(painter, QRectF(self._frame.rect()).adjusted(0.5, 0.5, -0.5, -0.5), look_colours(), self._screws)
            painter.end()
        return False


def dress(frame: QFrame, screws: bool = True) -> QFrame:
    """Give a frame made elsewhere (a mixer strip) a machine's faceplate in the machines look: the plate is
    painted behind its content, its own background and border are put aside; the classic look leaves it as it
    was. Its title, if any, stays the frame's own label."""
    name = frame.objectName() or "machineDressed"
    frame.setObjectName(name)

    def restyle() -> None:
        frame.setStyleSheet(
            f"QFrame#{name} {{ background: transparent; border: none; }}"
            f"QFrame#{name} QLabel, QFrame#{name} QCheckBox {{ background: transparent; }}"
            if plated_at(frame)
            else ""
        )
        frame.update()

    frame.installEventFilter(_Dress(frame, screws))
    _follow_look(frame, restyle)
    return frame


def enclose(widget: QWidget, title: str, component: str | Callable[[], str]) -> MachineFrame:
    """A whole component (`widget`) laid on a machine's faceplate named `title`; nothing around it in the
    classic look or while the DJ shows it as usual (`as_hardware`)."""
    frame = MachineFrame(title, classic="plain", component=component)
    frame.setToolTip("")  # a whole page: no tip over every empty spot (its machines keep theirs)
    box = QVBoxLayout(frame.body)
    box.setContentsMargins(0, 0, 0, 0)
    box.addWidget(widget)
    return frame


def classic_only(widget: QWidget) -> QWidget:
    """A part the machine shows otherwise (a title its nameplate carries): hidden in a faceplate look."""
    _follow_look(widget, lambda: widget.setVisible(not plated_at(widget)))
    return widget


def machine_only(widget: QWidget) -> QWidget:
    """A part only a machine has (its screen): shown in a faceplate look, hidden in the classic one."""
    _follow_look(widget, lambda: widget.setVisible(plated_at(widget)))
    return widget


def hardware_key(button: QPushButton) -> QPushButton:
    """A button of a machine: a rubber key in the machines look (raised, pressed in when clicked, lit when
    checked), the app's usual pill otherwise."""

    def restyle() -> None:
        c = look_colours()
        if not plated_at(button):
            button.setStyleSheet("")
            return
        button.setStyleSheet(
            f"QPushButton {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {c['key_top']}, "
            f"stop:1 {c['key_bottom']}); color: {c['key_text']}; border: 1px solid {c['key_edge']}; "
            f"border-bottom: 3px solid {c['key_edge']}; border-radius: 5px; padding: 4px 10px 3px 10px; font-weight: 600; }}"
            f"QPushButton:pressed {{ border-bottom-width: 1px; margin-top: 2px; }}"
            f"QPushButton:checked {{ border: 2px solid {c['accent']}; border-bottom: 3px solid {c['accent']}; "
            f"color: {c['accent_soft']}; }}"
            f"QPushButton:disabled {{ color: {c['disabled_text']}; }}"
        )

    _follow_look(button, restyle)
    return button


def progress_path(rect: QRectF, share: float) -> QPainterPath:
    """The filled part of a bar (a loop going round), for screens that draw one."""
    path = QPainterPath()
    path.addRoundedRect(QRectF(rect.left(), rect.top(), rect.width() * max(0.0, min(1.0, share)), rect.height()), 2, 2)
    return path


class LcdBar(QWidget):
    """A thin bar on a screen (how far a loop or a recording is)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._share = 0.0
        self.setFixedHeight(8)

    def set_share(self, share: float) -> None:
        if abs(share - self._share) > 0.002:
            self._share = share
            self.update()

    def paintEvent(self, event) -> None:
        c = look_colours()
        plate = plated_at(self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setPen(QPen(QColor(c["lcd_dim"] if plate else c["field_border"]), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 2, 2)
        painter.fillPath(progress_path(rect.adjusted(1.5, 1.5, -1.5, -1.5), self._share), QColor(c["lcd_text"] if plate else c["accent2"]))
