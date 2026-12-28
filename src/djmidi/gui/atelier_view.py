"""The Atelier tab (issue #413, step 4): design a controller's LED state for a
sync scene on its photo, instead of recording or typing MIDI messages.

Pick a scene and a controller, click a control on the photo (pad-mode
buttons and SHIFT work as in the emulator, `PhotoPicker`), choose what its
LED does -- not set, off, on, or a value -- and save: the scene becomes the
controller's sync set for that scene (`atelier.scene.Scene`), so the next
Sync (or plug-in, or launch) puts the controller in that state. Messages
the scene doesn't understand are kept as they were.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog
from djmidi.atelier.actions import LED_OFF, LED_ON, LED_VALUE, FeatureAction
from djmidi.atelier.describe import controller_for_port, describe_action
from djmidi.atelier.features import (
    Feature,
    feature_by_id,
    feature_for_message,
    features_for,
)
from djmidi.atelier.led_data import LedRecord, ring_label, rings, save_led_record
from djmidi.atelier.remap import describe_remap, remap_rule, with_remap, without_remap
from djmidi.atelier.scene import Scene, scene_coverage
from djmidi.controller_sync import DEFAULT_SCENE, ControllerSyncSet
from djmidi.gui import help_texts, simple_mode
from djmidi.gui import layout as layout_mod
from djmidi.gui.action_groups import FlowLayout, chip
from djmidi.gui.atelier_macro_panel import AtelierMacroPanel
from djmidi.gui.colour_names import colour_swatch, light_colour
from djmidi.gui.controller_emulator import EmulatorLayoutView
from djmidi.gui.empty_state import EmptyState
from djmidi.gui.feature_card import FeatureCard
from djmidi.gui.help_button import help_button
from djmidi.gui.led_probe_dialog import LedProbeDialog
from djmidi.gui.pad_light import no_light
from djmidi.gui.photo_picker import FEATURE, PAD_MODE, SHIFT, PhotoPicker
from djmidi.gui.theme import colors as theme_colors
from djmidi.gui.theme import signals as theme_signals
from djmidi.gui.translation import translator
from djmidi.midi_io import list_output_ports
from djmidi.midi_router import MidiValueTransform, RemapRule

_verb_translate = translator("FeatureActions")
_FEATURE_ROLE = Qt.ItemDataRole.UserRole + 1
# LED choices (radio ids)
_UNSET, _OFF, _ON, _VALUE = range(4)

SyncSetProvider = Callable[[str, str], "ControllerSyncSet | None"]




class AtelierView(QWidget):
    """`sync_set_provider(controller, scene)` reads the stored set; saving
    emits `saveRequested(ControllerSyncSet)` and sending
    `sendRequested(ControllerSyncSet)` -- MainWindow stores / sends them."""

    saveRequested = Signal(object)
    sendRequested = Signal(object)
    # Issue #427: every controller's set for the scene, sent in one go.
    sendAllRequested = Signal(object)
    # (route index, new MidiValueTransform): a remap added or removed
    routeTransformChanged = Signal(int, object)
    # An LED was probed here: the other views re-read the controller library.
    libraryChanged = Signal(str)
    coloursRequested = Signal(str)  # a controller whose light colours aren't known yet: open the colour chart
    # The scene as button taps for the DJ software, aimed at a virtual port.
    softwareSendRequested = Signal(object)

    def __init__(
        self,
        sync_set_provider: SyncSetProvider | None = None,
        scene_names_provider: Callable[[], list[str]] | None = None,
        active_scene_provider: Callable[[], str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._sync_set_provider = sync_set_provider or (lambda _controller, _scene: None)
        # Lights the control on the real controller and the virtual ones (MainWindow: gui/pad_light.PadLighter).
        self.light_pad: Callable[..., bool] = no_light
        self._lit_on_controller = False
        self.ports_provider: Callable[[], list[str]] = list_output_ports
        # Step 6: the MIDI Routing tab's routes (labels, and a route's transform).
        self.route_labels_provider: Callable[[], list[str]] = list
        self.route_transform_provider: Callable[[int], MidiValueTransform | None] = lambda _index: None
        self._remap_source: Feature | None = None
        self.led_probe_dialog_factory = LedProbeDialog
        self._scene_names_provider = scene_names_provider or (lambda: [DEFAULT_SCENE])
        self._active_scene_provider = active_scene_provider or (lambda: DEFAULT_SCENE)
        self.scene: Scene | None = None
        self.feature: Feature | None = None
        # Issue #427: unsaved scenes per (controller, scene name), so switching
        # controller or scene never loses an edit; the scene on screen is the
        # one of `_loaded_key`.
        self._drafts: dict[tuple[str, str], Scene] = {}
        self._loaded_key: tuple[str, str] | None = None

        self.controller_combo = QComboBox()
        self.scene_combo = QComboBox()
        self.controller_combo.currentTextChanged.connect(lambda _text: self.load())
        self.scene_combo.currentTextChanged.connect(lambda _text: self.load())
        top = QHBoxLayout()
        self._controller_label = QLabel(self.tr("Controller"))
        top.addWidget(self._controller_label)
        top.addWidget(self.controller_combo, 1)
        self._scene_label = QLabel(self.tr("Scene"))
        top.addWidget(self._scene_label)
        top.addWidget(self.scene_combo, 1)
        # On stage (#805): the photo and the Live line alone on the whole screen, following the controller.
        self.full_screen_button = chip(QPushButton(self.tr("Full screen")), "image")
        self.full_screen_button.setCheckable(True)
        self.full_screen_button.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.full_screen_button.setToolTip(
            self.tr("The controller's photo alone on the screen, following your controller live. Esc to come back.")
        )
        self.full_screen_button.toggled.connect(self.set_full_screen)
        self._full_screen_window = None
        top.addStretch(0)
        top.addWidget(self.full_screen_button)
        top.addWidget(help_button(self, *help_texts.ATELIER))
        self.coverage_label = QLabel()
        self.coverage_label.setWordWrap(True)

        self._photo_scroll = QScrollArea()
        self._photo_scroll.setWidgetResizable(True)
        self._photo_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.photo: EmulatorLayoutView | None = None
        self._picker: PhotoPicker | None = None

        self.feature_card = FeatureCard()
        self.led_box = led_box = QGroupBox(self.tr("LED in this scene"))
        self._led_form = led_layout = QFormLayout(led_box)
        self.led_group = QButtonGroup(self)
        radios = QVBoxLayout()
        for choice, label in (
            (_UNSET, self.tr("Not set (left as it is)")),
            (_OFF, self.tr("Off")),
            (_ON, self.tr("On")),
            (_VALUE, self.tr("Value")),
        ):
            radio = QRadioButton(label)
            self.led_group.addButton(radio, choice)
            radios.addWidget(radio)
        self.value_spin = QSpinBox()
        self.value_spin.setRange(0, 127)
        self.value_spin.setValue(64)
        led_layout.addRow(radios)
        # Colours by name (recorded on the unit with the colour chart): one click, no number to know.
        self._colour_row = QWidget()
        self._colour_chips = FlowLayout(self._colour_row)
        self._colour_chips.setContentsMargins(0, 0, 0, 0)
        self.colour_buttons: dict[str, QPushButton] = {}
        led_layout.addRow(self.tr("Colour"), self._colour_row)
        self.paint_check = QCheckBox(self.tr("Paint the pads I click with this colour"))
        self.paint_check.setToolTip(
            self.tr("Pick a colour, then click pads on the photo or press them on your controller: each one takes it.")
        )
        led_layout.addRow(self.paint_check)
        self.colours_hint = QLabel(self.tr("Its colours aren't known yet: light them once on your controller and name them."))
        self.colours_hint.setWordWrap(True)
        self.find_colours_button = QPushButton(self.tr("Find its colours…"))
        self.find_colours_button.setToolTip(
            self.tr("Opens the colour chart: every light shows a colour, you type its name once.")
        )
        self.find_colours_button.clicked.connect(lambda: self.coloursRequested.emit(self.controller or ""))
        led_layout.addRow(self.colours_hint)
        led_layout.addRow(self.find_colours_button)
        self._brush: str | None = None  # the colour name being painted
        self._value_label = QLabel(self.tr("Value"))
        led_layout.addRow(self._value_label, self.value_spin)
        simple_mode.on_change(lambda _expert: self._show_value_row())
        # Step 5: check this LED on the hardware and record what it does.
        self.probe_button = QPushButton(self.tr("Probe this LED…"))
        self.probe_button.setToolTip(
            self.tr("With the controller plugged in, check where this LED answers and record its values and colours.")
        )
        self.probe_button.clicked.connect(self.probe_led)
        self.probe_button.setEnabled(False)
        led_layout.addRow(self.probe_button)
        self.led_group.idClicked.connect(lambda _id: self._apply_led())
        self.value_spin.valueChanged.connect(lambda _value: self._on_value_changed())

        self.state_list = QListWidget()
        self.state_list.itemClicked.connect(self._on_state_item_clicked)
        self.load_button = QPushButton(self.tr("Reload saved"))
        self.load_button.setToolTip(self.tr("Drops this controller's unsaved changes for this scene."))
        self.load_button.clicked.connect(self.reload_saved)
        self.clear_button = QPushButton(self.tr("Clear LEDs"))
        self.clear_button.clicked.connect(self.clear_leds)
        self.save_button = QPushButton(self.tr("Save the scene"))
        self.save_button.clicked.connect(self.save)
        self.send_button = QPushButton(self.tr("Send to controller"))
        self.send_button.setToolTip(self.tr("Sends this scene's messages to the controller now, without saving."))
        self.send_button.clicked.connect(lambda: self.sendRequested.emit(self.current_sync_set()))
        self.save_all_button = QPushButton(self.tr("Save all"))
        self.save_all_button.setToolTip(self.tr("Saves this scene's unsaved changes for every controller."))
        self.save_all_button.clicked.connect(self.save_all)
        self.send_all_button = QPushButton(self.tr("Send all"))
        self.send_all_button.setToolTip(
            self.tr("Sends this scene to every controller it covers, saved or not, in one go.")
        )
        self.send_all_button.clicked.connect(self.send_all)
        buttons = QHBoxLayout()
        for button in (self.load_button, self.clear_button, self.save_button, self.send_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        buttons.addWidget(self.save_all_button)
        buttons.addWidget(self.send_all_button)
        # Playing the scene to the DJ software: its lit buttons tapped through
        # a virtual port (IAC bus) the software has learned, so the software
        # itself changes state and lights the controller.
        self.software_port_combo = QComboBox()
        self.software_port_combo.setToolTip(
            self.tr("A virtual MIDI port the DJ software listens to (an IAC bus); controllers aren't listed.")
        )
        self.software_send_button = QPushButton(self.tr("Send to DJ software"))
        self.software_send_button.setToolTip(
            self.tr(
                "Taps the button of every LED this scene lights, through the chosen port, as if you pressed "
                "them: the DJ software changes state and lights its own LEDs. Learn those buttons on that "
                "port in the DJ software first."
            )
        )
        self.software_send_button.clicked.connect(self.send_to_software)
        software_row = QHBoxLayout()
        software_row.addWidget(QLabel(self.tr("DJ software port")))
        software_row.addWidget(self.software_port_combo, 1)
        software_row.addWidget(self.software_send_button)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        # The real controller, live (#805): its decks and SHIFT, from the controller twin.
        self.live_label = QLabel()
        self.live_label.setObjectName("studioLive")
        self.live_label.setWordWrap(True)
        self.live_label.hide()

        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.addWidget(self.feature_card)
        side_layout.addWidget(led_box)
        # The scene's state and the remap panel share the space below as two
        # tabs: stacked, they didn't fit a normal window's height.
        self.lower_tabs = QTabWidget()
        self.lower_tabs.addTab(self.state_list, self.tr("Scene state"))
        self.lower_tabs.addTab(self._build_remap_box(), self.tr("Remap"))
        # Issue #428: while this tab shows, photo clicks add macro steps.
        self.macro_panel = AtelierMacroPanel()
        self.macro_panel.targetChanged.connect(self._on_macro_target_changed)
        self.lower_tabs.addTab(self.macro_panel, self.tr("Macros"))
        # Rings of LEDs around knobs (found with Check a Controller → Lights → Rings of LEDs…): one LED each.
        # Part of the light scene, so shown under its LED box (the lower tabs' bar is hidden).
        self.rings_panel = QWidget()
        self._rings_form = QFormLayout(self.rings_panel)
        self.ring_spins: dict[str, QSpinBox] = {}
        self.rings_box = QGroupBox(self.tr("Rings of LEDs"))
        rings_layout = QVBoxLayout(self.rings_box)
        rings_layout.addWidget(self.rings_panel)
        self.rings_box.hide()
        # The scene's LED choices mean nothing while editing a macro, and the
        # macro's step list needs their room.
        self.lower_tabs.currentChanged.connect(lambda _index: self.led_box.setVisible(not self.editing_macros))
        self.lower_tabs.setMinimumHeight(200)
        # Golden rule: the Studio's three jobs are chosen at the top (mode
        # bar), not from tabs hidden at the bottom right.
        self.lower_tabs.tabBar().hide()
        self.state_empty = EmptyState(
            self.state_list,
            "",
            self.tr("No light in this scene yet"),
            self.tr("Click a control on the photo, then choose its light: on, off or a value."),
            is_empty=lambda: self.state_list.count() == 0,
            top=True,  # the side panel scrolls: centred, the hint fell under its visible edge
        )
        side_layout.addWidget(self.rings_box)
        side_layout.addWidget(self.lower_tabs, 1)
        side_scroll = QScrollArea()
        side_scroll.setWidgetResizable(True)
        side_scroll.setFrameShape(QFrame.Shape.NoFrame)
        side_scroll.setWidget(side)
        # Room for the panel's own minimum plus a vertical scroll bar, or the
        # bar eats into the panel and its right edge (LED value box) is cut
        # behind a horizontal scroll bar (seen in French at 1280x800).
        scrollbar = side_scroll.verticalScrollBar().sizeHint().width()
        side_scroll.setMinimumWidth(max(300, side.minimumSizeHint().width() + scrollbar))

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter = splitter
        splitter.addWidget(self._photo_scroll)
        splitter.addWidget(side_scroll)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        layout = QVBoxLayout(self)
        self._main_layout = layout
        layout.addLayout(top)
        layout.addLayout(self._build_mode_bar())
        layout.addWidget(self.coverage_label)
        layout.addWidget(splitter, 1)
        # The scene's save / send actions only belong to the scene mode.
        self.scene_actions = QWidget()
        scene_actions_layout = QVBoxLayout(self.scene_actions)
        scene_actions_layout.setContentsMargins(0, 0, 0, 0)
        scene_actions_layout.addLayout(buttons)
        scene_actions_layout.addLayout(software_row)
        layout.addWidget(self.scene_actions)
        layout.addWidget(self.live_label)
        layout.addWidget(self.status_label)
        self.refresh_software_ports()
        self.refresh_controllers()
        self.refresh_scenes()

    # -- modes ------------------------------------------------------------

    def _build_mode_bar(self) -> QHBoxLayout:
        """Light scenes · Remap · Macros, as pills over a one-line hint of
        what the selected mode does; drives `lower_tabs` (same order)."""
        self._mode_hints = [
            self.tr("Design how the controller lights up: click a control or press it on your controller, choose its light, then send or save."),
            self.tr("Make one control act as another: click or press the control to change, then the one it should become."),
            self.tr("Build a macro by clicking the photo or pressing your controller: every click or press adds a step."),
        ]
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        row = QHBoxLayout()
        for index, label in enumerate((self.tr("Light scenes"), self.tr("Remap"), self.tr("Macros"))):
            pill = QPushButton(label)
            pill.setCheckable(True)
            pill.setObjectName("studioMode")
            self.mode_group.addButton(pill, index)
            row.addWidget(pill)
        self.mode_hint = QLabel()
        self.mode_hint.setObjectName("studioModeHint")
        self.mode_hint.setWordWrap(True)
        row.addWidget(self.mode_hint, 1)
        self.mode_group.idClicked.connect(self.lower_tabs.setCurrentIndex)
        self.lower_tabs.currentChanged.connect(self._sync_mode_bar)
        self._sync_mode_bar(self.lower_tabs.currentIndex())
        self._restyle_modes()
        theme_signals.themeChanged.connect(self._restyle_modes)
        return row

    def _restyle_modes(self, *_args: object) -> None:
        c = theme_colors()
        for button in self.mode_group.buttons():
            button.setStyleSheet(
                f"""
                QPushButton:checked {{ background: {c["accent"]}; color: {c["window_bg"]};
                                       border-color: {c["accent"]}; font-weight: 600; }}
                """
            )
        self.mode_hint.setStyleSheet(f"color: {c['hint_text']};")

    def _sync_mode_bar(self, index: int) -> None:
        button = self.mode_group.button(index)
        if button is not None:
            button.setChecked(True)
        self.mode_hint.setText(self._mode_hints[index] if 0 <= index < len(self._mode_hints) else "")
        if hasattr(self, "scene_actions"):
            self.scene_actions.setVisible(index == 0)
        self._show_rings()

    def _show_rings(self) -> None:
        """The rings box shows in the light scene mode, when the controller has rings recorded."""
        if hasattr(self, "rings_box"):
            self.rings_box.setVisible(getattr(self, "_has_rings", False) and self.lower_tabs.currentIndex() == 0)

    # -- lists ------------------------------------------------------------

    def refresh_controllers(self) -> None:
        current = self.controller_combo.currentText()
        self.controller_combo.blockSignals(True)
        self.controller_combo.clear()
        self.controller_combo.addItems(list(catalog.CONTROLLER_NAMES))
        if current:
            self.controller_combo.setCurrentText(current)
        self.controller_combo.blockSignals(False)
        self.load()

    def set_picker_visible(self, visible: bool) -> None:
        """The Controller tabs' shared bar picks the controller: this view's own picker can go."""
        self._controller_label.setVisible(visible)
        self.controller_combo.setVisible(visible)

    def set_scene_picker_visible(self, visible: bool) -> None:
        """One scene for the whole app (the picker at the top of the window): this view's own can go."""
        self._scene_label.setVisible(visible)
        self.scene_combo.setVisible(visible)

    def refresh_scenes(self) -> None:
        current = self.scene_combo.currentText() or self._active_scene_provider()
        names = list(dict.fromkeys([*self._scene_names_provider(), self._active_scene_provider()]))
        self.scene_combo.blockSignals(True)
        self.scene_combo.clear()
        self.scene_combo.addItems(names)
        self.scene_combo.setCurrentText(current if current in names else self._active_scene_provider())
        self.scene_combo.blockSignals(False)
        self.load()

    @property
    def controller(self) -> str:
        return self.controller_combo.currentText()

    @property
    def scene_name(self) -> str:
        return self.scene_combo.currentText() or DEFAULT_SCENE

    # -- scene ------------------------------------------------------------

    def load(self) -> None:
        """(Re)reads the stored sync set of the chosen controller and scene."""
        controller = self.controller
        if not controller:
            return
        if self.photo is None or self.photo.controller != controller:
            self.photo = EmulatorLayoutView(controller)
            self.photo.controlPressed.connect(self.pick_key)
            self._photo_scroll.setWidget(self.photo)
            self._picker = PhotoPicker(self.photo)
        key = (controller, self.scene_name)
        stored = self._sync_set_provider(*key)
        draft = self._drafts.get(key)
        self.scene = draft if draft is not None else Scene.from_sync_set(stored, controller)
        self._loaded_key = key
        self._set_feature(None)
        self._refresh_rings()
        self._refresh_state()
        self._refresh_coverage()
        if draft is not None:
            self.status_label.setText(
                self.tr("Unsaved changes kept for {controller}: click Save the scene to keep them.").format(
                    controller=controller
                )
            )
        elif stored is not None:
            self.status_label.setText(
                self.tr("Loaded the {scene} sync set: {count} LED(s) set.").format(
                    scene=self.scene_name, count=len(self.scene.lit)
                )
            )
        else:
            self.status_label.setText(
                self.tr("Nothing saved for this controller in this scene yet: click a control on the photo to light it.")
            )

    def refresh_library(self, controller: str) -> None:
        """The controller's library changed elsewhere (guided check, LED
        probe): its features carry the new LED data and checks. The scene and
        its unsaved draft stay; the selected control is shown again."""
        if controller != self.controller or self.scene is None:
            return
        feature_id = self.feature.id if self.feature is not None else None
        self._refresh_rings()
        self._refresh_state()
        if feature_id is None or not self.select_feature(feature_id):
            self.feature_card.refresh()

    def reload_saved(self) -> None:
        """Drops the unsaved changes of the controller and scene on screen."""
        if self._loaded_key is not None:
            self._drafts.pop(self._loaded_key, None)
        self.load()

    def _mark_dirty(self) -> None:
        if self._loaded_key is not None and self.scene is not None:
            self._drafts[self._loaded_key] = self.scene
        self._refresh_coverage()

    def unsaved_controllers(self, scene: str | None = None) -> list[str]:
        scene = scene or self.scene_name
        return [controller for controller, name in self._drafts if name == scene]

    def coverage(self):
        """The controllers the scene on screen covers (`SceneCoverage`)."""
        return scene_coverage(
            catalog.CONTROLLER_NAMES, self.scene_name, self._sync_set_provider, self.unsaved_controllers()
        )

    def _refresh_coverage(self) -> None:
        covered = self.coverage()
        names = {entry.controller for entry in covered}
        for index in range(self.controller_combo.count()):
            font = self.controller_combo.font()
            font.setBold(self.controller_combo.itemText(index) in names)
            self.controller_combo.setItemData(index, font, Qt.ItemDataRole.FontRole)
        if not covered:
            self.coverage_label.setText(self.tr("No controller has a set for this scene yet."))
        else:
            parts = [
                self.tr("{controller} (unsaved)").format(controller=entry.controller)
                if entry.unsaved
                else entry.controller
                for entry in covered
            ]
            self.coverage_label.setText(
                self.tr("Scene {scene} covers: {controllers}").format(
                    scene=self.scene_name, controllers=", ".join(parts)
                )
            )
        # Golden rule: the status line below already says nothing is saved, so
        # an empty scene shows no second line and no greyed "all" buttons.
        self.coverage_label.setVisible(bool(covered))
        self.save_all_button.setEnabled(bool(self.unsaved_controllers()))
        self.send_all_button.setEnabled(bool(covered))
        self.save_all_button.setVisible(self.save_all_button.isEnabled())
        self.send_all_button.setVisible(self.send_all_button.isEnabled())

    def _build_remap_box(self) -> QWidget:
        """Step 6: make one control act as another (or block it) on a MIDI
        Routing route, by clicking the two controls."""
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.addWidget(QLabel(self.tr("Remap through a route")))
        self.route_combo = QComboBox()
        self.route_combo.currentIndexChanged.connect(lambda _index: self._refresh_remaps())
        layout.addWidget(self.route_combo)
        row = QHBoxLayout()
        self.remap_button = QPushButton(self.tr("Remap from this control"))
        self.remap_button.setToolTip(self.tr("Then click the control it should act as."))
        self.remap_button.clicked.connect(self.start_remap)
        self.block_button = QPushButton(self.tr("Block this control"))
        self.block_button.clicked.connect(lambda: self.add_remap(self.feature, None))
        row.addWidget(self.remap_button)
        row.addWidget(self.block_button)
        layout.addLayout(row)
        self.remap_list = QListWidget()
        self.remap_list.setMaximumHeight(80)
        layout.addWidget(self.remap_list)
        self.remove_remap_button = QPushButton(self.tr("Remove remap"))
        self.remove_remap_button.clicked.connect(self.remove_selected_remap)
        layout.addWidget(self.remove_remap_button, 0, Qt.AlignmentFlag.AlignLeft)
        return box

    def refresh_routes(self) -> None:
        current = self.route_combo.currentIndex()
        self.route_combo.blockSignals(True)
        self.route_combo.clear()
        labels = self.route_labels_provider()
        self.route_combo.addItems(labels)
        if labels:
            self.route_combo.setCurrentIndex(min(max(current, 0), len(labels) - 1))
        else:
            self.route_combo.addItem(self.tr("No route yet: add one in MIDI Routing"))
        self.route_combo.setEnabled(bool(labels))
        self.route_combo.blockSignals(False)
        self._refresh_remaps()

    def _route_index(self) -> int:
        return self.route_combo.currentIndex() if self.route_combo.isEnabled() else -1

    def _refresh_remaps(self) -> None:
        self.remap_list.clear()
        index = self._route_index()
        transform = self.route_transform_provider(index) if index >= 0 else None
        for rule in transform.remaps if transform is not None else ():
            item = QListWidgetItem(describe_remap(self.controller, rule, _verb_translate))
            item.setData(_FEATURE_ROLE, rule)
            self.remap_list.addItem(item)
        self._update_remap_buttons()

    def _update_remap_buttons(self) -> None:
        ready = self._route_index() >= 0 and self.feature is not None
        self.remap_button.setEnabled(ready)
        self.block_button.setEnabled(ready)
        self.remove_remap_button.setEnabled(self.remap_list.count() > 0)

    def start_remap(self) -> None:
        if self.feature is None or self._route_index() < 0:
            return
        self._remap_source = self.feature
        self.status_label.setText(
            self.tr("Now click the control {control} should act as.").format(control=self.feature.name)
        )

    def add_remap(self, source: Feature | None, target: Feature | None) -> RemapRule | None:
        index = self._route_index()
        if source is None or index < 0:
            return None
        rule = remap_rule(source, target)
        transform = with_remap(self.route_transform_provider(index), rule)
        self.routeTransformChanged.emit(index, transform)
        self._refresh_remaps()
        self.status_label.setText(
            self.tr("Remap added: {remap}.").format(remap=describe_remap(self.controller, rule, _verb_translate))
        )
        return rule

    def remove_selected_remap(self) -> None:
        item = self.remap_list.currentItem()
        index = self._route_index()
        if item is None or index < 0:
            return
        self.routeTransformChanged.emit(index, without_remap(self.route_transform_provider(index), item.data(_FEATURE_ROLE)))
        self._refresh_remaps()

    @property
    def editing_macros(self) -> bool:
        return self.lower_tabs.currentWidget() is self.macro_panel

    def _on_macro_target_changed(self, controller: str) -> None:
        """Shows the photo of the controller the selected macro is about."""
        if controller and controller != self.controller and self.controller_combo.findText(controller) >= 0:
            self.controller_combo.setCurrentText(controller)

    def _pick_for_macro(self, key) -> Feature | None:
        pick = self._picker.click(key)
        if pick.kind == SHIFT:
            self.status_label.setText(
                self.tr("SHIFT held: clicks pick the SHIFT layer.") if pick.shift_held else self.tr("SHIFT released.")
            )
            return None
        if pick.kind == PAD_MODE:
            self.status_label.setText(self.tr("Pad mode set: {mode}. Now click a pad.").format(mode=pick.mode))
            return None
        if pick.kind != FEATURE:
            self.status_label.setText(self.tr("{control}: no MIDI message known for this control.").format(control=key[2]))
            return None
        target = self.macro_panel.target
        if target is None:
            self.status_label.setText(self.tr("Pick a macro that drives or simulates a controller first."))
            return None
        if target[0] != self.controller:
            self.status_label.setText(
                self.tr("This macro is about the {controller}: switch the controller to add steps.").format(
                    controller=target[0]
                )
            )
            return None
        self._picker.mark_picked(key)
        self.feature = pick.feature
        self.feature_card.set_feature(pick.feature)
        if not self.macro_panel.add_feature(self.controller, pick.feature):
            self.status_label.setText(
                self.tr("{control}: nothing this macro can do with it.").format(control=pick.feature.name)
            )
            return None
        self.status_label.setText(self.tr("Step added: click Save macros to keep it."))
        return pick.feature

    def pick_key(self, key) -> Feature | None:
        if self.editing_macros and self._remap_source is None:
            return self._pick_for_macro(key)
        if self._remap_source is not None:
            pick = self._picker.click(key)
            if pick.kind == FEATURE:
                source, self._remap_source = self._remap_source, None
                self.add_remap(source, pick.feature)
                return pick.feature
            if pick.kind == PAD_MODE or pick.kind == SHIFT:
                self.status_label.setText(self.tr("Pad mode or SHIFT set: now click the target control."))
            return None
        pick = self._picker.click(key)
        if pick.kind == SHIFT:
            self.status_label.setText(
                self.tr("SHIFT held: clicks pick the SHIFT layer.") if pick.shift_held else self.tr("SHIFT released.")
            )
            return None
        if pick.kind == PAD_MODE:
            self.status_label.setText(self.tr("Pad mode set: {mode}. Now click a pad.").format(mode=pick.mode))
            return None
        if pick.kind != FEATURE or pick.feature.led is None:
            self.status_label.setText(self.tr("{control}: no LED message known for this control.").format(control=key[2]))
            return None
        self._picker.mark_picked(key)
        self._set_feature(pick.feature)
        self._paint(pick.feature)
        return pick.feature

    ensure_listening = None  # MainWindow sets it: the Studio hears the real controller while shown

    def feed_event(self, event) -> bool:
        """A press on the real controller while the Studio is on screen: it does what a click on that
        control in the photo does (pick it for the scene, finish a remap, add a macro step).
        True when used; a release, another controller or an unknown message is left alone."""
        if getattr(event, "direction", "in") != "in" or not self.isVisible() or not self.controller:
            return False
        if event.event_type not in ("Note On", "Control Change"):
            return False
        try:
            channel, number, value = int(event.channel), int(event.data1), int(event.data2)
        except (TypeError, ValueError):
            return False
        if event.event_type == "Note On" and value == 0:
            return False
        feature = feature_for_message(self.controller, event.event_type, channel, number)
        if feature is None:
            return False
        used = self.press_feature(feature)
        if self.photo is not None:
            for hit in catalog.lookup(str(channel), event.event_type, str(number)):
                if hit.controller == self.controller:
                    key = layout_mod.presentation_key_for_hit(dataclasses.replace(hit, channels=(str(channel),)))
                    self.photo.flash_key(key)
                    if used:
                        self._picker.mark_picked(key)  # framed on the photo, as a click would
                    break
        return used

    @property
    def full_screen(self) -> bool:
        return self._full_screen_window is not None

    def set_full_screen(self, on: bool) -> None:
        """The photo and the Live line alone on the whole screen (Esc leaves); back in the page when off."""
        from djmidi.gui.surface_designer import FullScreenBoard

        if on == self.full_screen:
            return
        if on:
            window = FullScreenBoard(
                self.tr("Studio: {controller}").format(controller=self.controller or ""),
                lambda: self.set_full_screen(False),
            )
            window.layout().addWidget(self.live_label)
            window.layout().addWidget(self._photo_scroll, 1)
            self.live_label.setStyleSheet("font-size: 22pt; font-weight: bold;")
            self._full_screen_window = window
            self.full_screen_button.setText(self.tr("Leave full screen"))
            window.showFullScreen()
        else:
            window, self._full_screen_window = self._full_screen_window, None
            self._splitter.insertWidget(0, self._photo_scroll)
            self._main_layout.insertWidget(self._main_layout.indexOf(self.status_label), self.live_label)
            self.live_label.setStyleSheet("")
            self.full_screen_button.setText(self.tr("Full screen"))
            window.leaving = True
            window.close()
            window.deleteLater()
        if self.full_screen_button.isChecked() != on:
            self.full_screen_button.setChecked(on)

    def follow_twin(self, twin, others=()) -> bool:
        """The live state of a controller (`controller_twin.ControllerTwin`): when it is the one on screen, the
        photo follows its SHIFT and a line says its decks, with a warning when another controller (`others`)
        plays another deck on the same side. True when shown."""
        if twin is None or twin.controller != self.controller or not self.isVisible():
            return False
        parts = []
        for side, label in (("left", self.tr("left")), ("right", self.tr("right"))):
            if side in twin.decks:
                parts.append(self.tr("{side}: deck {deck}").format(side=label, deck=twin.decks[side]))
                for other in others:
                    deck = other.decks.get(side)
                    if other is not twin and other.controller and deck is not None and deck != twin.decks[side]:
                        parts.append(self.tr("⚠ {other} on deck {deck}").format(other=other.controller, deck=deck))
        if twin.shift:
            parts.append(self.tr("SHIFT held"))
        self.live_label.setText(self.tr("● Live · {state}").format(state=" · ".join(parts)) if parts else "")
        self.live_label.setVisible(bool(parts))
        key = self._shift_key()
        if key is not None and self._picker is not None:
            self._picker.follow_shift(key, twin.shift)
        return True

    def _shift_key(self):
        """The photo cell of the controller's SHIFT button, None when the photo has none."""
        if self.photo is None or not self.controller:
            return None
        for feature in features_for(self.controller):
            if feature.name.strip().upper() != "SHIFT":
                continue
            event_type = "Note On" if feature.input.kind == "NOTE" else "Control Change"
            for hit in catalog.lookup(str(feature.input.channel), event_type, str(feature.input.number)):
                if hit.controller == self.controller:
                    return layout_mod.presentation_key_for_hit(dataclasses.replace(hit, channels=(str(feature.input.channel),)))
        return None

    def press_feature(self, feature: Feature) -> bool:
        """`feature` pressed on the real controller: same outcome as clicking it on the photo."""
        if self.editing_macros and self._remap_source is None:
            target = self.macro_panel.target
            if target is None or target[0] != self.controller:
                self.status_label.setText(self.tr("Pick a macro that drives or simulates a controller first."))
                return False
            self.feature = feature
            self.feature_card.set_feature(feature)
            if not self.macro_panel.add_feature(self.controller, feature):
                self.status_label.setText(self.tr("{control}: nothing this macro can do with it.").format(control=feature.name))
                return False
            self.status_label.setText(self.tr("Step added from your controller: {control}.").format(control=feature.name))
            return True
        if self._remap_source is not None:
            source, self._remap_source = self._remap_source, None
            self.add_remap(source, feature)
            return True
        if feature.led is None:
            self.status_label.setText(self.tr("{control}: no LED message known for this control.").format(control=feature.name))
            return False
        self._set_feature(feature)
        self.status_label.setText(
            self.tr("{control} picked from your controller: choose its light.").format(control=feature.name)
        )
        self._paint(feature)
        return True

    def select_feature(self, feature_id: str) -> bool:
        feature = feature_by_id(self.controller, feature_id) if self.controller else None
        if feature is None:
            return False
        self._set_feature(feature)
        return True

    def _set_feature(self, feature: Feature | None) -> None:
        self.feature = feature
        self.feature_card.set_feature(feature)
        value = self.scene.led_value(feature.id) if (feature is not None and self.scene is not None) else None
        for button in self.led_group.buttons():
            button.setEnabled(feature is not None)
        self.probe_button.setEnabled(feature is not None and feature.led is not None)
        if hasattr(self, "remap_button"):
            self._update_remap_buttons()
        self.value_spin.blockSignals(True)
        if value is None:
            self.led_group.button(_UNSET).setChecked(True)
        elif feature is not None and feature.led is not None and value == feature.led.on_value:
            self.led_group.button(_ON).setChecked(True)
        elif feature is not None and feature.led is not None and value == feature.led.off_value:
            self.led_group.button(_OFF).setChecked(True)
        else:
            self.led_group.button(_VALUE).setChecked(True)
            self.value_spin.setValue(value)
        self.value_spin.blockSignals(False)
        self.value_spin.setEnabled(feature is not None and self.led_group.checkedId() == _VALUE)
        self._refresh_colour_chips()

    # -- colours by name --------------------------------------------------

    def colours_of(self, feature: Feature | None) -> dict[str, int]:
        """The feature's recorded colours, name -> its first value (in value order)."""
        found: dict[str, int] = {}
        if feature is not None and feature.led is not None:
            for value, name in feature.led.colours:
                found.setdefault(name, value)
        return found

    def _colour_name(self, feature_id: str, value: int | None) -> str | None:
        feature = feature_by_id(self.controller, feature_id) if self.controller else None
        if feature is None or feature.led is None or value is None:
            return None
        return dict(feature.led.colours).get(value)

    def _refresh_colour_chips(self) -> None:
        while self._colour_chips.count():
            widget = self._colour_chips.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        self.colour_buttons = {}
        feature = self.feature
        colours = self.colours_of(feature)
        current = self.scene.led_value(feature.id) if (feature is not None and self.scene is not None) else None
        named = dict(feature.led.colours).get(current) if colours and current is not None else None
        for name in colours:
            button = QPushButton(name)
            button.setProperty("chip", True)
            button.setCheckable(True)
            button.setChecked(name == named)
            swatch = colour_swatch(name)
            if swatch is not None:
                button.setIcon(swatch)
            button.setToolTip(self.tr("Light it {colour} in this scene").format(colour=name))
            button.clicked.connect(lambda _c=False, n=name: self.choose_colour(n))
            self._colour_chips.addWidget(button)
            self.colour_buttons[name] = button
        has_led = feature is not None and feature.led is not None
        self._led_form.setRowVisible(self._colour_row, bool(colours))
        self.paint_check.setVisible(bool(colours))
        self.colours_hint.setVisible(has_led and not colours)
        self.find_colours_button.setVisible(has_led and not colours)
        self._show_value_row()

    def _show_value_row(self) -> None:
        """The raw value (0-127) is for Expert mode, or a light whose colours aren't named yet."""
        raw = simple_mode.is_expert() or not self.colours_of(self.feature)
        self._led_form.setRowVisible(self.value_spin, raw)
        self.led_group.button(_VALUE).setVisible(raw)

    def choose_colour(self, name: str) -> bool:
        """Lights the selected control in the colour called `name` (also the brush for painting)."""
        value = self.colours_of(self.feature).get(name)
        if value is None:
            return False
        self._brush = name
        self.set_led_choice(_VALUE, value)
        text = (
            self.tr("{control}: {colour}, lit on your controller. Not saved yet: click Save the scene to keep it.")
            if self._lit_on_controller
            else self.tr("{control}: {colour}. Not saved yet: click Save the scene to keep it.")
        )
        self.status_label.setText(text.format(control=self.feature.name, colour=name))
        return True

    def _paint(self, feature: Feature) -> None:
        """Paint mode: a pad just picked takes the brush's colour, when it knows that colour."""
        if not self.paint_check.isChecked() or self._brush is None:
            return
        if not self.choose_colour(self._brush):
            self.status_label.setText(
                self.tr("{control}: no colour called {colour} recorded for it.").format(
                    control=feature.name, colour=self._brush
                )
            )

    def set_led_choice(self, choice: int, value: int | None = None) -> None:
        """What the LED choice radios do (also for tests): 0 not set, 1 off,
        2 on, 3 value (`value`, else the spin box's)."""
        if value is not None:
            self.value_spin.blockSignals(True)
            self.value_spin.setValue(value)
            self.value_spin.blockSignals(False)
        self.led_group.button(choice).setChecked(True)
        self._apply_led()

    def _on_value_changed(self) -> None:
        if self.led_group.checkedId() == _VALUE:
            self._apply_led()

    def _apply_led(self) -> None:
        feature = self.feature
        choice = self.led_group.checkedId()
        self.value_spin.setEnabled(feature is not None and choice == _VALUE)
        if feature is None or self.scene is None or feature.led is None:
            return
        value = {
            _UNSET: None,
            _OFF: feature.led.off_value,
            _ON: feature.led.on_value,
            _VALUE: self.value_spin.value(),
        }[choice]
        self.scene.set_led(feature.id, value)
        self._mark_dirty()
        self._refresh_state()
        named = dict(feature.led.colours).get(value) if value is not None else None
        for name, button in self.colour_buttons.items():
            button.setChecked(name == named)
        lit = value is not None and value != feature.led.off_value
        shown = self.light_pad(feature, value if value is not None else feature.led.off_value, light_colour(named) if lit else None)
        self._lit_on_controller = bool(shown)
        self.status_label.setText(
            self.tr("Lit on your controller. Not saved yet: click Save the scene to keep it.")
            if shown
            else self.tr("Not saved yet: click Save the scene to keep it.")
        )

    def clear_leds(self) -> None:
        if self.scene is None:
            return
        self.scene.clear()
        for ring in rings(self.controller) if self.controller in catalog.CONTROLLER_NAMES else []:
            self.scene.set_ring(ring, None)  # the rings are LEDs too
        self._mark_dirty()
        self._set_feature(self.feature)
        self._refresh_rings()
        self._refresh_state()

    def _refresh_rings(self) -> None:
        """One spin box per ring of LEDs recorded for the controller: Not set, all off (0) or LED N."""
        while self._rings_form.rowCount():
            self._rings_form.removeRow(0)
        self.ring_spins = {}
        recorded = rings(self.controller) if self.controller in catalog.CONTROLLER_NAMES else []
        self._has_rings = bool(recorded)
        self._show_rings()
        for ring in recorded:
            spin = QSpinBox()
            spin.setRange(-1, ring.positions or 127)
            spin.setSpecialValueText(self.tr("Not set"))
            value = self.scene.ring_value(ring) if self.scene is not None else None
            if value is not None and value == ring.off_value and not 0 < value <= spin.maximum():
                value = 0  # the ring's own off value (found with Rings of LEDs…), shown as 0 = all off
            spin.setValue(-1 if value is None else value)
            spin.setToolTip(self.tr("Which LED of the ring lights in this scene: 0 = all off"))
            spin.valueChanged.connect(lambda value, ring=ring: self.set_ring(ring, value))
            self._rings_form.addRow(ring_label(ring), spin)
            self.ring_spins[ring.feature_id] = spin

    def set_ring(self, ring: LedRecord, value: int) -> None:
        """A ring's LED in the scene (-1 = left as it is)."""
        if self.scene is None:
            return
        self.scene.set_ring(ring, None if value < 0 else (ring.off_value if value == 0 else value))
        self._mark_dirty()
        self._refresh_state()

    def _ring_names(self) -> dict[tuple[int, int], str]:
        if self.controller not in catalog.CONTROLLER_NAMES:
            return {}
        return {(ring.channel, ring.note): ring_label(ring) for ring in rings(self.controller)}

    def _refresh_state(self) -> None:
        """The list of what the scene sets, and the lit controls on the photo."""
        self.state_list.clear()
        if self.photo is not None:
            self.photo.clear_leds()
        if self.scene is None:
            return
        ring_names = self._ring_names()
        for item in self.scene.items:
            if isinstance(item, str):
                verb = self._verb_for(item)
                text = describe_action(self.controller, verb, _verb_translate) or item
                colour = self._colour_name(item, self.scene.values[item])
                if colour is not None and ":" in text:
                    # "Pad 3: LED value 5" reads "Pad 3: bleu" once the colour has a name.
                    text = self.tr("{control}: {colour}").format(control=text.rpartition(":")[0].strip(), colour=colour)
                entry = QListWidgetItem(text)
                entry.setData(_FEATURE_ROLE, item)
                self.state_list.addItem(entry)
                if self.scene.values[item] > 0:
                    for key in self._cell_keys(item):
                        self.photo.set_led(key, True)
            elif item.event_type == "Control Change" and (item.channel, item.data1) in ring_names:
                self.state_list.addItem(
                    self.tr("Ring {name}: LED {value}").format(name=ring_names[(item.channel, item.data1)], value=item.data2)
                    if item.data2
                    else self.tr("Ring {name}: off").format(name=ring_names[(item.channel, item.data1)])
                )
            else:
                entry = QListWidgetItem(
                    self.tr("{type} · ch {channel} · {data1} · {data2} (kept as is)").format(
                        type=item.event_type, channel=item.channel, data1=item.data1, data2=item.data2
                    )
                )
                entry.setForeground(self.palette().placeholderText())
                self.state_list.addItem(entry)

    def _verb_for(self, feature_id: str) -> FeatureAction:
        feature = feature_by_id(self.controller, feature_id)
        value = self.scene.values[feature_id]
        if feature is not None and feature.led is not None and value == feature.led.on_value:
            return FeatureAction(feature_id, LED_ON)
        if feature is not None and feature.led is not None and value == feature.led.off_value:
            return FeatureAction(feature_id, LED_OFF)
        return FeatureAction(feature_id, LED_VALUE, value)

    def _cell_keys(self, feature_id: str) -> list:
        feature = feature_by_id(self.controller, feature_id)
        if feature is None:
            return []
        event = "Note On" if feature.input.kind == "NOTE" else "Control Change"
        channel = str(feature.input.channel)
        hits = catalog.lookup(channel, event, str(feature.input.number))
        # Narrowed to this feature's own channel: an entry listing every deck
        # channel would otherwise land on the wrong side of the photo.
        return [
            layout_mod.presentation_key_for_hit(dataclasses.replace(hit, channels=(channel,)))
            for hit in hits
            if hit.controller == self.controller and hit.name == feature.name
        ]

    def _on_state_item_clicked(self, item: QListWidgetItem) -> None:
        feature_id = item.data(_FEATURE_ROLE)
        if feature_id:
            self.select_feature(feature_id)

    def probe_led(self) -> LedRecord | None:
        """Opens the LED probe for the selected control; a saved result is
        recorded (verified) and the scene reloaded with it."""
        if self.feature is None or self.feature.led is None:
            return None
        dialog = self.led_probe_dialog_factory(self.feature, self.ports_provider(), parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        record = dialog.record()
        save_led_record(self.controller, record)
        self.libraryChanged.emit(self.controller)
        feature_id = self.feature.id
        # Features now carry the verified LED; an unsaved draft keeps its
        # edits (it stores feature ids, compiled with the new data on save).
        self.load()
        self.select_feature(feature_id)
        self.status_label.setText(self.tr("LED recorded as verified for {control}.").format(control=self.feature.name))
        return record

    # -- save / send ------------------------------------------------------

    @property
    def is_dirty(self) -> bool:
        return self._loaded_key is not None and self._loaded_key in self._drafts

    def current_sync_set(self) -> ControllerSyncSet | None:
        if self.scene is None or not self.controller:
            return None
        return self.scene.to_sync_set(self._sync_set_provider(self.controller, self.scene_name), self.scene_name)

    def scene_sync_sets(self) -> list[ControllerSyncSet]:
        """Every covered controller's set for the scene on screen: its
        unsaved draft when there is one, else what is stored."""
        result = []
        for entry in self.coverage():
            stored = self._sync_set_provider(entry.controller, self.scene_name)
            draft = self._drafts.get((entry.controller, self.scene_name))
            result.append(draft.to_sync_set(stored, self.scene_name) if draft is not None else stored)
        return result

    def refresh_software_ports(self) -> None:
        """Lists the outputs that aren't a known controller, keeping the
        choice when it is still there."""
        current = self.software_port_combo.currentText()
        ports = [port for port in self.ports_provider() if controller_for_port(port) is None]
        self.software_port_combo.blockSignals(True)
        self.software_port_combo.clear()
        self.software_port_combo.addItems(ports)
        if current in ports:
            self.software_port_combo.setCurrentText(current)
        self.software_port_combo.blockSignals(False)
        self.software_send_button.setEnabled(bool(ports))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh_software_ports()
        if callable(self.ensure_listening):
            self.ensure_listening()  # a press on the real controller picks its control

    def send_to_software(self) -> ControllerSyncSet | None:
        """Emits the scene's taps for the chosen DJ-software port."""
        port = self.software_port_combo.currentText()
        if self.scene is None or not port:
            return None
        sync_set = self.scene.software_sync_set(port, self.scene_name)
        if not sync_set.messages:
            self.status_label.setText(self.tr("This scene lights no button: nothing to send to the DJ software."))
            return None
        self.softwareSendRequested.emit(sync_set)
        self.status_label.setText(
            self.tr("Sent {count} button tap(s) to {port}.").format(count=len(sync_set.messages) // 2, port=port)
        )
        return sync_set

    def send_all(self) -> list[ControllerSyncSet]:
        sets = self.scene_sync_sets()
        if sets:
            self.sendAllRequested.emit(sets)
        return sets

    def save_all(self) -> list[ControllerSyncSet]:
        """Saves every unsaved controller of the scene on screen."""
        saved = []
        for controller in self.unsaved_controllers():
            draft = self._drafts.pop((controller, self.scene_name))
            sync_set = draft.to_sync_set(self._sync_set_provider(controller, self.scene_name), self.scene_name)
            saved.append(sync_set)
            self.saveRequested.emit(sync_set)
        self._refresh_coverage()
        if saved:
            self.status_label.setText(
                self.tr("Saved the {scene} scene for {count} controller(s).").format(
                    scene=self.scene_name, count=len(saved)
                )
            )
        return saved

    def save(self) -> ControllerSyncSet | None:
        sync_set = self.current_sync_set()
        if sync_set is None:
            return None
        # Dropped before emitting: saving reloads the scene list, which reloads
        # this scene, and must find it saved.
        self._drafts.pop(self._loaded_key, None)
        self.saveRequested.emit(sync_set)
        self._refresh_coverage()
        self.status_label.setText(
            self.tr("Saved: {count} message(s) in the {scene} sync set of {controller}.").format(
                count=len(sync_set.messages), scene=sync_set.scene, controller=sync_set.controller
            )
        )
        return sync_set


__all__ = ["AtelierView"]

