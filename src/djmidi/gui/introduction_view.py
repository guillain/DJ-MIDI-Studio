from __future__ import annotations

import html
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar

from PySide6.QtCore import QCoreApplication, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog
from djmidi.gui import help_texts
from djmidi.gui.controller_image_view import CONTROLLERS_DIR, image_for_controller
from djmidi.gui.help_button import help_row
from djmidi.gui.layout import CellKey
from djmidi.gui.layout_view import scene_view_stylesheet
from djmidi.gui.theme import colors as theme_colors
from djmidi.gui.theme import current_mode as theme_current_mode
from djmidi.gui.theme import signals as theme_signals
from djmidi.gui.window_size import ResponsiveRow, keep_tab_titles_whole

# Fixed per-software accent, one pair per theme mode (light/dark) so each
# stays legible against both backgrounds -- same convention as theme.py's
# own "clock_accent" token, kept local here since only the Dashboard's
# loaded-file badge needs it (issue #121). Any other/unknown software plugin
# falls back to the theme's own neutral "hint_text" shade rather than
# guessing a color for a controller-agnostic future plugin.
_SOFTWARE_BADGE_COLORS: dict[str, dict[str, str]] = {
    "serato": {"dark": "#e8792a", "light": "#b8560f"},
    "traktor": {"dark": "#29c1d1", "light": "#0a7fa0"},
}


def _status_pill(colour: str, filled: bool = False) -> str:
    """A controller's MIDI status as a pill: filled when connected."""
    background = colour if filled else "transparent"
    text = "#ffffff" if filled else colour
    return (
        f"background: {background}; color: {text}; border: 1px solid {colour}; border-radius: 10px;"
        " padding: 2px 10px; font-weight: 600;"
    )


class IntroductionView(QWidget):
    """Home tab presenting known controllers, app context, and quick navigation."""

    drillDownRequested = Signal(str, str)  # target tab key, controller name
    toolRequested = Signal(str)  # independent tool dock key
    # "open" / "reveal" / "restore" / "sync" / "recent:<path>" (issue #175)
    fileActionRequested = Signal(str)
    # The "Your setup" card's main button: open the startup check.
    startupCheckRequested = Signal()
    expertModeRequested = Signal(bool)  # Simple mode ↔ Expert mode
    setupActionRequested = Signal(object)  # a startup_check.StartupItem to finish
    mappingOpenRequested = Signal(str, str)  # path, software id

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._usage_summary: dict[str, tuple[int, int, int]] = {}
        self._card_stats: dict[str, QLabel] = {}
        self._expert = False
        self._expert_widgets: list[QWidget] = []
        self._card_expert_widgets: list[QWidget] = []
        self._availability_labels: dict[str, QLabel] = {}
        # Card photo label -> image path, until that card is first shown
        # (issue #264): loading and smooth-scaling every 2000 px reference
        # photo up front was ~0.3 s of startup for cards nobody had opened.
        self._pending_card_images: dict[QLabel, Path | None] = {}
        self._midi_port_names: list[str] = []
        self._loaded_software_id: str | None = None

        title = QLabel("DJ MIDI Studio")
        title.setObjectName("dashboardTitle")

        self._description_label = QLabel()
        self._description_label.setWordWrap(True)

        self._loaded_file_label = QLabel(self.tr("Loaded file: none"))
        self._loaded_file_label.setWordWrap(True)
        self._loaded_file_label.setVisible(False)  # shown once a mapping is open
        # Bold, per-software-colored name (issue #121) -- a small always-
        # visible marker next to the loaded-file line, since the one-time
        # "which software?" dialog at File -> Open is otherwise the only
        # place this ever showed. Empty/hidden until a file with a known
        # software plugin is loaded.
        self._software_badge_label = QLabel()
        self._software_badge_label.setStyleSheet("font-weight: 600;")
        self._software_badge_label.hide()
        loaded_file_row = QHBoxLayout()
        loaded_file_row.addWidget(self._loaded_file_label, 1)
        loaded_file_row.addWidget(self._software_badge_label, 0)

        self._update_description(None)

        self._controller_combo = QComboBox()
        self._controller_combo.addItems(catalog.CONTROLLER_NAMES)

        catalog_box = QGroupBox(self.tr("Known controllers"))
        self._expert_widgets.append(catalog_box)  # the drill-down picker: expert
        catalog_layout = QVBoxLayout(catalog_box)
        catalog_layout.addLayout(help_row(self, *help_texts.DASHBOARD_CONTROLLERS))
        catalog_layout.addWidget(QLabel(self.tr("Active controller for drill-down:")))
        catalog_layout.addWidget(self._controller_combo)
        self._known_count_label = QLabel()
        self._known_list_label = QLabel()
        self._known_list_label.setWordWrap(True)
        # Golden rule: the full list of supported models is reference, not a
        # next step -- one click away (tooltip), not a wall of names.
        self._known_list_label.hide()
        catalog_layout.addWidget(self._known_count_label)
        catalog_layout.addWidget(self._known_list_label)

        self._controller_tabs = QTabWidget()
        self._controller_tabs.setDocumentMode(True)
        self._controller_tabs.setTabPosition(QTabWidget.TabPosition.North)
        # Fourteen controller names never fit: scroll, don't cut them to "DD…" (#290).
        keep_tab_titles_whole(self._controller_tabs)
        self._controller_tabs.currentChanged.connect(self._load_card_image)

        cards_box = QGroupBox(self.tr("Controller overview"))
        cards_box_layout = QVBoxLayout(cards_box)
        cards_box_layout.addLayout(help_row(self, *help_texts.DASHBOARD_OVERVIEW))
        # Nothing plugged in: say that these are the models the app knows, not the DJ's own.
        self.overview_hint = QLabel(
            self.tr("Nothing plugged in: here are the controllers the app knows. Plug yours in and its card comes first.")
        )
        self.overview_hint.setWordWrap(True)
        cards_box_layout.addWidget(self.overview_hint)
        cards_box_layout.addWidget(self._controller_tabs)

        tools_box = QGroupBox(self.tr("MIDI tools"))
        self.tools_box = tools_box  # expert only
        tools_layout = QVBoxLayout(tools_box)
        tools_layout.addLayout(help_row(self, *help_texts.DASHBOARD_TOOLS))
        monitor_button = QPushButton(self.tr("Open Live Monitor"))
        monitor_button.clicked.connect(lambda: self.toolRequested.emit("monitor"))
        routing_button = QPushButton(self.tr("Open MIDI Routing"))
        routing_button.clicked.connect(lambda: self.toolRequested.emit("routing"))
        clock_button = QPushButton(self.tr("Open MIDI Clock"))
        clock_button.clicked.connect(lambda: self.toolRequested.emit("clock"))
        metronome_button = QPushButton(self.tr("Open Metronome"))
        metronome_button.clicked.connect(lambda: self.toolRequested.emit("metronome"))
        tools_layout.addWidget(monitor_button)
        tools_layout.addWidget(routing_button)
        tools_layout.addWidget(clock_button)
        tools_layout.addWidget(metronome_button)

        info = QLabel(
            self.tr(
                "Tip: a controller you install from Controller Setup appears immediately in every view, "
                "and again at every launch."
            )
        )
        info.setWordWrap(True)
        info.setFrameShape(QFrame.Shape.StyledPanel)

        files_box = self._build_files_box()

        # The music library at a glance, next to the controller cards.
        music_box = QGroupBox(self.tr("Music"))
        music_layout = QVBoxLayout(music_box)
        self.library_summary_label = QLabel(self.tr("Open the Music tab to load your library."))
        self.library_summary_label.setObjectName("dashboardFigure")
        self.library_summary_label.setWordWrap(True)
        music_layout.addWidget(self.library_summary_label)
        music_button = QPushButton(self.tr("Open Music"))
        music_button.clicked.connect(lambda: self.drillDownRequested.emit("library", self._controller_combo.currentText()))
        music_layout.addWidget(music_button)
        music_layout.addStretch(1)

        # Side by side when they fit, one under the other when the window is narrow (a docked
        # tool beside the Dashboard): never four squeezed cards and a sideways scroll bar.
        overview_header = ResponsiveRow([(files_box, 3), (catalog_box, 3), (tools_box, 1), (music_box, 1)], spacing=10)

        # The Controller overview card (a controller photo + stats + drill-down
        # buttons) is tall enough that below ~750px window height the bottom
        # of this tab -- the drill-down buttons especially -- fell off the
        # visible area with no way to reach it (issue #19). Wrap the whole
        # tab in a scroll area, same fix as Controller Setup's io_row.
        content = QWidget()
        layout = QVBoxLayout(content)
        # Simple mode hides the expert tools; this says so and brings them back.
        self.expert_button = QPushButton()
        self.expert_button.setObjectName("expertToggle")
        self.expert_button.clicked.connect(lambda: self.expertModeRequested.emit(not self._expert))
        title_row = QHBoxLayout()
        title_row.addWidget(title, 1)
        title_row.addWidget(self.expert_button, 0, Qt.AlignmentFlag.AlignTop)
        self.set_expert_mode(False)
        layout.addLayout(title_row)
        layout.addWidget(self._description_label)
        layout.addLayout(loaded_file_row)
        layout.addWidget(self._build_setup_card())
        layout.addWidget(overview_header)
        layout.addWidget(cards_box)
        layout.addWidget(info)
        # No trailing addStretch: the QScrollArea (widgetResizable) already
        # stretches `content` to fill the viewport when it's taller than the
        # content, and a stretch here would only inflate the scrolled height.

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self.refresh_controllers()
        # refresh_midi_availability only reruns on live_monitor_view
        # .portNamesChanged (MainWindow.__init__), a relatively rare event
        # (plugging/unplugging a device) -- reconnected here too so its two
        # "not checked"/"not detected" labels (previously a literal
        # hardcoded "#777") don't sit stale until the next port change. A
        # persistent singleton for the app's session, so a plain
        # bound-method connection is enough -- no stale-QObject risk.
        theme_signals.themeChanged.connect(self._on_theme_changed)

    def _show_plugged_cards(self) -> None:
        """Simple mode: only the plugged-in controllers' cards (all of them
        when none is plugged in); Expert mode: every supported model."""
        plugged = set(getattr(self, "_plugged", []))
        tabs = getattr(self, "_controller_tabs", None)
        if tabs is None:
            return
        for index in range(tabs.count()):
            tabs.setTabVisible(index, self._expert or not plugged or tabs.tabText(index) in plugged)

    def set_expert_mode(self, expert: bool) -> None:
        self._expert = expert
        for widget in (self.tools_box, *self._expert_widgets, *self._card_expert_widgets):
            widget.setVisible(expert)
        self._show_plugged_cards()
        if expert:
            self.expert_button.setText(self.tr("Back to simple mode"))
            self.expert_button.setToolTip(self.tr("Hide the expert tools: the essentials only"))
        else:
            self.expert_button.setText(self.tr("Show every tool"))
            self.expert_button.setToolTip(
                self.tr("Expert mode: the mapping lists by channel and by deck, the Studio, the MIDI tools, every menu command")
            )

    def _on_theme_changed(self, *_args: object) -> None:
        self._restyle_setup_card()
        for photo in self.findChildren(QLabel):
            if photo.property("controllerPhoto"):
                photo.setStyleSheet(scene_view_stylesheet())
        self.refresh_midi_availability(self._midi_port_names)
        if self._loaded_software_id is not None:
            self._restyle_software_badge()

    def refresh_controllers(self) -> None:
        current = self._controller_combo.currentText()
        self._controller_combo.blockSignals(True)
        self._controller_combo.clear()
        self._controller_combo.addItems(catalog.CONTROLLER_NAMES)
        restored = self._controller_combo.findText(current)
        self._controller_combo.setCurrentIndex(max(restored, 0))
        self._controller_combo.blockSignals(False)

        names = list(catalog.CONTROLLER_NAMES)
        self._known_count_label.setText(self.tr("{count} controller model(s) supported").format(count=len(names)))
        self._known_list_label.setText(", ".join(names) if names else self.tr("(no registered controllers)"))
        self._known_count_label.setToolTip(", ".join(names))
        self._rebuild_controller_cards(names)

    def refresh_midi_availability(self, port_names: list[str]) -> None:
        """Update the presence indicator for each registered controller."""
        self._midi_port_names = list(port_names)
        detected = {
            match.controller.name
            for port_name in port_names
            for match in catalog.detect_controller(port_name)
        }
        for controller, label in self._availability_labels.items():
            if not port_names:
                label.setText(self.tr("Not checked yet"))
                label.setStyleSheet(_status_pill(theme_colors()["disabled_text"]))
            elif controller in detected:
                label.setText(self.tr("Plugged in"))
                label.setStyleSheet(_status_pill("#1fa64f", filled=True))
            else:
                label.setText(self.tr("Not plugged in"))
                label.setStyleSheet(_status_pill(theme_colors()["disabled_text"]))
        # What's plugged in comes first: show the first connected controller.
        plugged = [name for name in catalog.CONTROLLER_NAMES if name in detected]
        self._plugged = plugged
        self.overview_hint.setVisible(not plugged)
        self._show_plugged_cards()
        if plugged and self._controller_combo.currentText() not in plugged:
            self.set_controller(plugged[0])

    def set_library_summary(self, tracks: int | None, playlists: int | None) -> None:
        """None: the library isn't loaded yet in this session."""
        if tracks is None:
            text = self.tr("Open the Music tab to load your library.")
        elif tracks == 0:
            text = self.tr("No track yet: add your music folder in the Music tab.")
        else:
            text = self.tr("{tracks} track(s) · {playlists} playlist(s)").format(tracks=tracks, playlists=playlists or 0)
        self.library_summary_label.setText(text)

    def set_controller(self, controller: str) -> bool:
        """Select a controller in the Dashboard without opening a drill-down."""
        if self._controller_combo.findText(controller) < 0:
            return False
        self._controller_combo.setCurrentText(controller)
        return True

    def _update_description(self, software_name: str | None) -> None:
        """Software-neutral by default; names the currently loaded software
        once one is loaded (issue #121) -- the previous hardcoded "Serato"
        wording was actively wrong once a Traktor mapping was open."""
        if software_name:
            self._description_label.setText(
                self.tr(
                    "Your DJ setup in one place: controllers, your {software} mapping, and your music. "
                    "Start with the card below: it says what's ready and what's next."
                ).format(software=software_name)
            )
        else:
            self._description_label.setText(
                self.tr(
                    "Your DJ setup in one place: controllers, Serato or Traktor mappings, and your music. "
                    "Start with the card below: it says what's ready and what's next."
                )
            )

    def _build_files_box(self) -> QGroupBox:
        """"Your files" (issue #175): every file the user works with, in one
        place -- the open mapping and its previous version, recent mappings,
        and the controller sync sets -- with an action for each."""
        box = QGroupBox(self.tr("Your files"))
        layout = QVBoxLayout(box)
        layout.addLayout(help_row(self, *help_texts.DASHBOARD_FILES))
        self._files_mapping_label = QLabel()
        self._files_mapping_label.setWordWrap(True)
        self._files_mapping_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._files_folder_label = QLabel()
        self._files_folder_label.setWordWrap(True)
        self._files_folder_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._files_backup_label = QLabel()
        self._files_backup_label.setWordWrap(True)
        self._files_sync_label = QLabel()
        self._files_sync_label.setWordWrap(True)
        # Recent mappings as links, so this is a block like the others.
        self._files_recent_label = QLabel()
        self._files_recent_label.setWordWrap(True)
        self._files_recent_label.setTextFormat(Qt.TextFormat.RichText)
        self._files_recent_label.linkActivated.connect(lambda path: self.fileActionRequested.emit(f"recent:{path}"))
        # Same model as Known controllers: every block takes an equal share of
        # the height, its text vertically centered.
        info = QVBoxLayout()
        for label in (
            self._files_mapping_label,
            self._files_folder_label,
            self._files_backup_label,
            self._files_recent_label,
            self._files_sync_label,
        ):
            label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
            label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            info.addWidget(label, 1)

        # Two columns: the information gets the width, the actions a narrow
        # column of compact buttons beside it.
        buttons = QVBoxLayout()
        buttons.setSpacing(6)
        self._files_buttons: dict[str, QPushButton] = {}
        for action, label in (
            ("open", self.tr("Open mapping…")),
            ("reveal", self.tr("Show in Finder") if sys.platform == "darwin" else self.tr("Show in folder")),
            ("restore", self.tr("Restore previous…")),
            ("sync", self.tr("Sync sets…")),
        ):
            button = QPushButton(label)
            button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            button.clicked.connect(lambda _checked=False, a=action: self.fileActionRequested.emit(a))
            button.setMinimumHeight(34)
            if self._files_buttons:
                buttons.addStretch(1)
            buttons.addWidget(button)
            self._files_buttons[action] = button
        # The previous version and the sync sets: expert rows.
        self._expert_widgets += [
            self._files_backup_label,
            self._files_sync_label,
            self._files_buttons["restore"],
            self._files_buttons["sync"],
        ]
        self._files_buttons["restore"].setToolTip(self.tr("Restore the version saved before the last save"))
        self._files_buttons["sync"].setToolTip(self.tr("Manage the controller sync sets (Preferences)"))
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addLayout(info, 1)
        row.addLayout(buttons, 0)
        layout.addLayout(row, 1)
        self.set_files_summary(mapping=None)
        return box

    def set_files_summary(
        self,
        mapping: str | Path | None,
        backup: str | Path | None = None,
        sync_sets: list[str] | None = None,
        recents: list[str] | None = None,
    ) -> None:
        if mapping is None:
            self._files_mapping_label.setText(self.tr("<b>Mapping:</b> none open — <i>File → Open Mapping…</i>"))
        else:
            path = Path(mapping)
            self._files_mapping_label.setText(self.tr("<b>Mapping:</b> {name}").format(name=html.escape(path.name)))
            self._files_mapping_label.setToolTip(str(path))
        self._files_folder_label.setText(
            self.tr("<b>Folder:</b> {folder}").format(folder=html.escape(str(Path(mapping).parent)))
            if mapping is not None
            else ""
        )
        self._files_folder_label.setVisible(mapping is not None)
        if backup is None:
            self._files_backup_label.setText(self.tr("<b>Previous version:</b> none yet (made on every save)"))
        else:
            when = datetime.fromtimestamp(Path(backup).stat().st_mtime, tz=UTC).astimezone()
            self._files_backup_label.setText(
                self.tr("<b>Previous version:</b> kept from {when}").format(when=f"{when:%Y-%m-%d %H:%M}")
            )
        others = [entry for entry in (recents or []) if mapping is None or entry != str(mapping)][:3]
        links = ", ".join(
            f'<a href="{html.escape(entry, quote=True)}">{html.escape(Path(entry).name)}</a>' for entry in others
        )
        self._files_recent_label.setText(
            self.tr("<b>Recent:</b> {links}").format(links=links) if others else self.tr("<b>Recent:</b> none yet")
        )
        names = sync_sets or []
        self._files_sync_label.setText(
            self.tr("<b>Sync sets:</b> {names}").format(names=html.escape(", ".join(names)))
            if names
            else self.tr("<b>Sync sets:</b> none — record one with ● Rec or in Controller Setup")
        )
        self._files_buttons["reveal"].setEnabled(mapping is not None)
        self._files_buttons["restore"].setEnabled(backup is not None)

    def set_loaded_config_info(
        self,
        path: str | Path | None,
        control_count: int = 0,
        software_id: str | None = None,
        software_name: str | None = None,
    ) -> None:
        # Nothing open: the "Your files" card already says so and offers Open mapping.
        self._loaded_file_label.setVisible(path is not None)
        if path is None:
            self._loaded_file_label.setText(self.tr("Loaded file: none"))
            self._loaded_software_id = None
            self._software_badge_label.hide()
            self._update_description(None)
            return
        name = Path(path).name
        self._loaded_file_label.setText(
            self.tr("Loaded file: {name} ({count} control(s))").format(name=name, count=control_count)
        )
        self._update_description(software_name)
        self._loaded_software_id = software_id
        if software_name:
            self._software_badge_label.setText(software_name)
            self._restyle_software_badge()
            self._software_badge_label.show()
        else:
            self._software_badge_label.hide()

    # -- "Your setup" (golden rule: the next step is always visible) ---------

    def _build_setup_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("setupCard")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        text = QVBoxLayout()
        self.setup_headline = QLabel(self.tr("Your setup"))
        self.setup_headline.setObjectName("setupHeadline")
        self.setup_headline.setWordWrap(True)
        self.setup_devices = QLabel(self.tr("Checking what's plugged in…"))
        self.setup_devices.setObjectName("setupDevices")
        self.setup_devices.setWordWrap(True)
        text.addWidget(self.setup_headline)
        text.addWidget(self.setup_devices)
        # Each plugged-in controller's path to the live: ●●○○ 2 of 4, the next step's button.
        self.setup_journeys = QVBoxLayout()
        self.setup_journeys.setSpacing(4)
        text.addLayout(self.setup_journeys)
        # What needs the DJ, right here with its button (no popup to open).
        self.setup_steps = QVBoxLayout()
        self.setup_steps.setSpacing(4)
        text.addLayout(self.setup_steps)
        # "Open my Serato mapping for the DDJ-XP2": the file found for you.
        self.setup_mappings = QVBoxLayout()
        self.setup_mappings.setSpacing(4)
        text.addLayout(self.setup_mappings)
        self.setup_software = QLabel()
        self.setup_software.setObjectName("setupSoftware")
        self.setup_software.setWordWrap(True)
        text.addWidget(self.setup_software)
        layout.addLayout(text, 1)
        self.setup_check_button = QPushButton(self.tr("See what's missing"))
        self.setup_check_button.setToolTip(self.tr("Every plugged-in device, what's missing, and the button that fixes it."))
        self.setup_check_button.setDefault(True)
        self.setup_check_button.setProperty("primary", True)  # until the first check says otherwise
        self.setup_check_button.clicked.connect(self.startupCheckRequested)
        self.setup_controller_button = controller_button = QPushButton(self.tr("Set up a controller"))
        controller_button.setToolTip(self.tr("Teach the app a controller by pressing its buttons."))
        controller_button.clicked.connect(lambda: self.drillDownRequested.emit("setup", self._controller_combo.currentText()))
        self.setup_set_button = set_button = QPushButton(self.tr("Prepare a set"))
        set_button.setToolTip(self.tr("Your music: tags, keys, playlists and the set you'll play."))
        set_button.clicked.connect(lambda: self.drillDownRequested.emit("library", self._controller_combo.currentText()))
        buttons = QVBoxLayout()
        for button in (self.setup_check_button, controller_button, set_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self._setup_card = card
        self._restyle_setup_card()
        return card

    MAX_STEPS = 3

    def set_journeys(self, journeys: list) -> None:
        """One line per plugged-in device (startup_check.Journey): its progress dots, how far it is, and
        the next step's button, or a ready mark."""
        from djmidi.gui.startup_check_dialog import action_label
        from djmidi.gui.translation import translator
        from djmidi.startup_check import JOURNEY_STEPS, JOURNEY_TEXTS

        while self.setup_journeys.count():
            widget = self.setup_journeys.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        translate = translator("StartupCheck")
        self.journey_rows: dict[str, QLabel] = {}
        for journey in journeys:
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            dots = "●" * journey.done + "○" * (journey.total - journey.done)
            if journey.ready:
                what = self.tr("ready for the live ★")
            else:
                step = JOURNEY_STEPS[0] if journey.done == 0 else JOURNEY_STEPS[journey.done]
                if journey.next_item is not None and journey.next_item.text_key in JOURNEY_TEXTS:
                    step = journey.next_item.text_key
                what = self.tr("next: {step}").format(step=translate(JOURNEY_TEXTS[step]))
            label = QLabel(
                self.tr("<b>{device}</b> {dots} {done}/{total} · {what}").format(
                    device=journey.device, dots=dots, done=journey.done, total=journey.total, what=what
                )
            )
            label.setWordWrap(True)
            row_layout.addWidget(label, 1)
            if journey.next_item is not None and journey.next_item.action is not None:
                button = QPushButton(action_label(journey.next_item))
                button.setProperty("chip", True)
                button.clicked.connect(lambda _c=False, it=journey.next_item: self.setupActionRequested.emit(it))
                row_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            self.setup_journeys.addWidget(row)
            self.journey_rows[journey.device] = label

    def set_setup_steps(self, items: list, software: list) -> None:
        """The first things that need the DJ, each with its button, and the
        DJ software found on this computer (dj_software.FoundSoftware)."""
        from djmidi.gui.startup_check_dialog import action_label
        from djmidi.gui.translation import translator

        while self.setup_steps.count():
            row = self.setup_steps.takeAt(0)
            widget = row.widget()
            if widget is not None:
                widget.deleteLater()
        translate = translator("StartupCheck")
        shown = [item for item in items if item.action is not None][: self.MAX_STEPS]
        for item in shown:
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            text = QLabel(self.tr("<b>{device}</b>: {what}").format(device=item.device, what=item.text(translate)))
            text.setWordWrap(True)
            row_layout.addWidget(text, 1)
            button = QPushButton(action_label(item))
            button.setProperty("chip", True)
            button.clicked.connect(lambda _checked=False, it=item: self.setupActionRequested.emit(it))
            row_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            self.setup_steps.addWidget(row)
        more = len([item for item in items if item.action is not None]) - len(shown)
        if more > 0:
            self.setup_steps.addWidget(QLabel(self.tr("…and {count} more: See what's missing.").format(count=more)))
        if software:
            names = [
                self.tr("{name} (open)").format(name=found.name) if found.running else found.name for found in software
            ]
            self.setup_software.setText(self.tr("DJ software on this computer: {names}").format(names=", ".join(names)))
        else:
            self.setup_software.setText(
                self.tr("No DJ software found. The app works with Serato DJ, Traktor, rekordbox and Mixxx.")
            )

    _SOFTWARE_NAMES: ClassVar[dict[str, str]] = {"serato": "Serato", "traktor": "Traktor", "rekordbox": "rekordbox"}

    def set_mapping_suggestions(self, suggestions: list) -> None:
        """(controller, software id, path): one button each to open the DJ's
        own mapping for a plugged controller."""
        while self.setup_mappings.count():
            widget = self.setup_mappings.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        for controller, software_id, path in suggestions:
            button = QPushButton(
                self.tr("Open my {software} mapping for the {controller}").format(
                    software=self._SOFTWARE_NAMES.get(software_id, software_id), controller=controller
                )
            )
            button.setToolTip(str(path))
            button.clicked.connect(
                lambda _checked=False, p=str(path), s=software_id: self.mappingOpenRequested.emit(p, s)
            )
            self.setup_mappings.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)

    def set_setup_summary(self, headline: str, devices: str, status: str, plugged: bool = True) -> None:
        """Shows the startup check's verdict: `status` is ok / todo / blocking. One of the three buttons
        is the next step, drawn as the primary one: what's missing first, else setting up a controller
        when none is plugged in, else preparing a set."""
        self.setup_headline.setText(headline)
        self.setup_devices.setText(devices)
        self._setup_card.setProperty("status", status)
        self.setup_check_button.setText(self.tr("See my setup") if status == "ok" else self.tr("See what's missing"))
        if status != "ok":
            primary = self.setup_check_button
        elif not plugged:
            primary = self.setup_controller_button
        else:
            primary = self.setup_set_button
        for button in (self.setup_check_button, self.setup_controller_button, self.setup_set_button):
            button.setProperty("primary", button is primary)
            button.setDefault(button is primary)
            button.style().unpolish(button)
            button.style().polish(button)
        self._restyle_setup_card()

    def _restyle_setup_card(self) -> None:
        c = theme_colors()
        edge = {"blocking": "#e5484d", "todo": "#f5a524", "ok": "#30a46c"}.get(
            str(self._setup_card.property("status") or ""), c["accent"]
        )
        self._setup_card.setStyleSheet(
            f"""
            QFrame#setupCard {{ background: {c["panel_bg"]}; border: 1px solid {c["panel_border"]};
                                border-left: 5px solid {edge}; border-radius: 10px; }}
            QFrame#setupCard QLabel {{ background: transparent; border: none; }}
            QLabel#setupHeadline {{ font-size: 16px; font-weight: 600; color: {c["title"]}; }}
            QLabel#setupDevices {{ color: {c["hint_text"]}; }}
            """
        )

    def _restyle_software_badge(self) -> None:
        """Re-picks the badge's light/dark color for the current theme mode
        -- called on load and again on every theme change, since the two
        modes use different hex values (see _SOFTWARE_BADGE_COLORS)."""
        palette = _SOFTWARE_BADGE_COLORS.get(self._loaded_software_id or "")
        color = (palette or {}).get(theme_current_mode(), theme_colors()["hint_text"])
        self._software_badge_label.setStyleSheet(f"font-weight: 600; color: {color};")

    def set_usage_summary(self, usage: dict[CellKey, dict[str, set[str]]]) -> None:
        summary: dict[str, tuple[int, int, int]] = {}
        for controller in catalog.CONTROLLER_NAMES:
            controller_cells = [
                per_deck for key, per_deck in usage.items() if key[0] == controller
            ]
            used_cells = len(controller_cells)
            decks: set[str] = set()
            tags: set[str] = set()
            for per_deck in controller_cells:
                decks.update(per_deck.keys())
                for deck_tags in per_deck.values():
                    tags.update(deck_tags)
            summary[controller] = (used_cells, len(decks), len(tags))
        self._usage_summary = summary
        self._refresh_card_stats()

    def _rebuild_controller_cards(self, names: list[str]) -> None:
        self._card_expert_widgets = []  # the cards (and their widgets) are rebuilt
        self._controller_tabs.clear()
        self._card_stats = {}
        self._availability_labels = {}
        self._pending_card_images = {}

        for name in names:
            self._controller_tabs.addTab(self._build_controller_card(name), name)
        self._load_card_image(self._controller_tabs.currentIndex())

        self._refresh_card_stats()
        self.refresh_midi_availability(self._midi_port_names)

    def _build_controller_card(self, controller: str) -> QWidget:
        card = QGroupBox(controller)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(18)

        image = QLabel()
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Keep a floor so the card stays readable, but low enough that the
        # whole Dashboard still fits without a scrollbar at the default
        # window height (the scroll area added for issue #19 takes over
        # below that).
        image.setMinimumSize(320, 170)
        image.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        image_name = image_for_controller(controller)
        self._pending_card_images[image] = CONTROLLERS_DIR / image_name if image_name else None
        image.setProperty("controllerPhoto", True)
        image.setStyleSheet(scene_view_stylesheet())
        layout.addWidget(image)

        details = QVBoxLayout()
        details.setSpacing(8)
        definition = catalog.get_definition(controller)
        catalog_info = QLabel(
            self.tr("Catalog: {entries} static entry(ies), {pads} pad(s)").format(
                entries=len(definition.static_entries), pads=definition.pad_count
            )
        )
        catalog_info.setWordWrap(True)
        details.addWidget(catalog_info, 1)

        availability = QLabel(self.tr("Not checked yet"))
        availability.setStyleSheet(_status_pill(theme_colors()["disabled_text"]))
        self._availability_labels[controller] = availability
        details.addWidget(availability, 0, Qt.AlignmentFlag.AlignLeft)

        stats = QLabel()
        stats.setWordWrap(True)
        self._card_stats[controller] = stats
        details.addWidget(stats, 1)

        # The three lines share the column's height down to the buttons
        # instead of bunching at the top above an empty gap.
        for label in (catalog_info, availability, stats):
            label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
            label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        # The pill keeps its own height (it stretched alone in simple mode).
        availability.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        for label in (catalog_info, stats):  # catalog and file counts: expert detail
            self._card_expert_widgets.append(label)
            label.setVisible(self._expert)
        buttons = QVBoxLayout()
        for target, label in (
            ("channel", self.tr("Channel")),
            ("controller", self.tr("Controller")),
            ("images", self.tr("Images")),
        ):
            btn = QPushButton(label)
            btn.clicked.connect(lambda _checked=False, t=target, c=controller: self._drilldown_controller(t, c))
            buttons.addWidget(btn)
            if target == "channel":
                self._card_expert_widgets.append(btn)  # the raw mapping list
                btn.setVisible(self._expert)
        details.addLayout(buttons)
        layout.addLayout(details, 0)
        return card

    def _load_card_image(self, index: int) -> None:
        """Load the photo of the card at ``index`` the first time it shows."""
        card = self._controller_tabs.widget(index)
        if card is None:
            return
        for image, path in list(self._pending_card_images.items()):
            if card.isAncestorOf(image):
                del self._pending_card_images[image]
                _set_card_image(image, path)

    def _refresh_card_stats(self) -> None:
        for controller, label in self._card_stats.items():
            used_cells, deck_count, function_count = self._usage_summary.get(controller, (0, 0, 0))
            label.setText(
                self.tr("In loaded file: {cells} cell(s), {decks} deck(s), {functions} function(s)").format(
                    cells=used_cells, decks=deck_count, functions=function_count
                )
            )

    def _drilldown_controller(self, target: str, controller: str) -> None:
        self._controller_combo.setCurrentText(controller)
        self.drillDownRequested.emit(target, controller)

    def _emit_drilldown(self, target: str) -> None:
        self.drillDownRequested.emit(target, self._controller_combo.currentText())


__all__ = ["IntroductionView"]


def _set_card_image(image: QLabel, path: Path | None) -> None:
    pixmap = QPixmap(str(path)) if path is not None and path.exists() else QPixmap()
    if pixmap.isNull():
        image.setText(QCoreApplication.translate("IntroductionView", "Image unavailable"))
        image.setFrameShape(QFrame.Shape.Box)
    else:
        image.setPixmap(pixmap.scaled(520, 300, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))
