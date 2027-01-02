from __future__ import annotations

import dataclasses

from PySide6.QtCore import QCoreApplication, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog, deck_follow, output_names, software, user_paths
from djmidi.controller_sync import ControllerSyncSet
from djmidi.gui.file_reveal import reveal_in_file_manager
from djmidi.gui.sync_set_editor import SyncSetEditorDialog
from djmidi.i18n import LANGUAGE_CHOICES
from djmidi.logging_config import default_log_path
from djmidi.midi_io import list_output_ports
from djmidi.plugins import PluginPreferences

# Controller sync tab columns: Controller, Scene, Output port, Messages.
_PORT_COLUMN = 2
_MESSAGES_COLUMN = 3


class PreferencesDialog(QDialog):
    """Safe, explicit preferences for plugins and integration policies."""

    # Workspace backup/restore (issue #187), handled by MainWindow.
    backupRequested = Signal()
    restoreRequested = Signal()


    def _confirm_deck_follow(self, checked: bool) -> None:
        """Ticking the follow costs the DDJ-XP2's own Serato features: said before it is kept."""
        if not checked:
            return
        reply = QMessageBox.question(
            self,
            self.tr("The DDJ-XP2 follows the XDJ-XZ"),
            self.tr(
                "This sends every DDJ-XP2 press to Serato through “{port}”. In Serato → Setup → MIDI, untick "
                "the DDJ-XP2 and tick “{port}”: the XP2's own pad modes (stems FX, custom modes) are then lost. "
                "Keep both ticked and every press reaches Serato twice.\n\nTurn the follow on?"
            ).format(port=deck_follow.FOLLOW_PORT_NAME),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            self._xp2_follows_xz.setChecked(False)
    def __init__(self, preferences: PluginPreferences, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("DJ MIDI Studio Preferences"))
        self._preferences = preferences
        self._plugin_checks: dict[str, QCheckBox] = {}
        self._controller_plugin_ids: set[str] = set()

        detection = QComboBox()
        detection.addItem(self.tr("Ask before enabling"), "ask")
        detection.addItem(self.tr("Suggest detected integration"), "suggest")
        detection.setCurrentIndex(max(detection.findData(preferences.detection_policy), 0))
        self._detection = detection

        routing = QCheckBox(self.tr("Enable MIDI routing policies"))
        routing.setChecked(preferences.routing_enabled)
        self._routing = routing
        trust = QCheckBox(self.tr("Trust external plugins"))
        trust.setChecked(preferences.trust_external_plugins)
        self._trust = trust
        auto_start_live_monitor = QCheckBox(self.tr("Auto-start Live Monitor when a mapping is loaded"))
        auto_start_live_monitor.setChecked(preferences.auto_start_live_monitor)
        auto_start_live_monitor.setToolTip(
            self.tr(
                "Automatically listen on every available MIDI input when a mapping is loaded, so "
                "By Channel/Deck/Controller reflect live controller presses without opening Live "
                "Monitor and clicking Start monitoring. Turn off to require that manual step."
            )
        )
        self._auto_start_live_monitor = auto_start_live_monitor
        record_live_sets = QCheckBox(self.tr("Record every live set from launch"))
        record_live_sets.setChecked(preferences.record_live_sets)
        record_live_sets.setToolTip(
            self.tr(
                "Start Record live set as soon as the app opens (or as soon as a controller is plugged in): every "
                "MIDI message, the tracks played and the deck changes, in Documents/DJ MIDI Studio/Logs. A red "
                "REC lamp shows while it records."
            )
        )
        self._record_live_sets = record_live_sets
        record_software_output = QCheckBox(self.tr("Also record what my DJ software sends"))
        record_software_output.setChecked(preferences.record_software_output)
        record_software_output.setToolTip(
            self.tr(
                "A live set recording opens the virtual monitor port. Add that port as an extra MIDI output in your "
                "DJ software's MIDI setup (once) and its messages to the controllers are recorded too. Careful: "
                "enabled in Serato, it stopped a DDJ-XP2 custom pad mode; if a control stops working, disable it there."
            )
        )
        self._record_software_output = record_software_output
        clock_at_launch = QCheckBox(self.tr("Send the MIDI Clock to my machines at launch"))
        clock_at_launch.setChecked(preferences.clock_at_launch)
        clock_at_launch.setToolTip(
            self.tr(
                "Start the MIDI Clock routes saved in the MIDI Clock panel as soon as the app opens, as if you had "
                "clicked Start routing: drum machines and sequencers set to follow an external clock play at your "
                "tempo. The clock also carries Start and Stop, so they may start when the DJ software or Link "
                "starts. Needs MIDI routing turned on."
            )
        )
        self._clock_at_launch = clock_at_launch
        reopen_last_files = QCheckBox(self.tr("Reopen my last mapping and Controller Setup draft at launch"))
        reopen_last_files.setChecked(preferences.reopen_last_files)
        reopen_last_files.setToolTip(
            self.tr(
                "Load the mapping you had open last (with the same DJ software, without asking again) and "
                "the Controller Setup draft you saved or opened last, so you pick up where you left off."
            )
        )
        self._reopen_last_files = reopen_last_files
        auto_sync_on_startup = QCheckBox(self.tr("Sync controllers at launch"))
        auto_sync_on_startup.setChecked(preferences.auto_sync_on_startup)
        auto_sync_on_startup.setToolTip(
            self.tr(
                "Send each connected controller its recorded initialization set (● Rec / Controller "
                "Setup) when the app starts, as if you had clicked ⟳ Sync."
            )
        )
        self._auto_sync_on_startup = auto_sync_on_startup
        auto_sync_on_plug_in = QCheckBox(self.tr("Sync a controller when it is plugged in"))
        auto_sync_on_plug_in.setChecked(preferences.auto_sync_on_plug_in)
        auto_sync_on_plug_in.setToolTip(
            self.tr(
                "Watch for controllers being connected and send each one its recorded initialization "
                "set once, as soon as it appears. A controller that stays connected is not re-sent; "
                "unplugging and replugging it sends the set again."
            )
        )
        self._auto_sync_on_plug_in = auto_sync_on_plug_in
        sync_on_scene_switch = QCheckBox(self.tr("Sync when switching scene"))
        sync_on_scene_switch.setChecked(preferences.sync_on_scene_switch)
        sync_on_scene_switch.setToolTip(
            self.tr(
                "Send each connected controller its set for the new scene as soon as you pick another "
                "scene beside ⟳ Sync. Off: switching scenes sends nothing until you click ⟳ Sync."
            )
        )
        self._sync_on_scene_switch = sync_on_scene_switch
        check_for_updates = QCheckBox(self.tr("Check for a new version at launch"))
        check_for_updates.setChecked(preferences.check_for_updates)
        check_for_updates.setToolTip(
            self.tr(
                "Once a day at most, ask GitHub whether a newer DJ MIDI Studio release exists and show "
                "a notice in the status bar. Nothing is downloaded or installed; offline is silent."
            )
        )
        self._check_for_updates = check_for_updates
        workspace_row = QWidget()
        workspace_rows = QVBoxLayout(workspace_row)
        workspace_rows.setContentsMargins(0, 0, 0, 0)
        workspace_layout = QHBoxLayout()
        # A read-only field on its own line, buttons below: as a label beside
        # the buttons, a long path set the dialog's minimum width (1118 px in
        # English, 1243 in French, past a 1000 px screen; issue #290).
        workspace_label = QLineEdit(str(user_paths.workspace_dir()))
        workspace_label.setReadOnly(True)
        workspace_label.setObjectName("workspacePath")
        workspace_label.setCursorPosition(0)
        workspace_label.setToolTip(
            self.tr(
                "Your controller profiles, sync sets, Controller Setup drafts, saved logs and exports. "
                "Your Serato / Traktor mappings stay where your DJ software keeps them."
            )
        )
        open_workspace = QPushButton(self.tr("Open folder"))
        open_workspace.clicked.connect(lambda: reveal_in_file_manager(user_paths.ensure_workspace()))
        workspace_rows.addWidget(workspace_label)
        workspace_rows.addLayout(workspace_layout)
        workspace_layout.addWidget(open_workspace)
        backup_workspace = QPushButton(self.tr("Back up..."))
        backup_workspace.setToolTip(self.tr("Save your files and preferences in one zip (File → Back Up Workspace)."))
        backup_workspace.clicked.connect(self.backupRequested.emit)
        restore_workspace = QPushButton(self.tr("Restore..."))
        restore_workspace.setToolTip(self.tr("Restore a workspace backup, after confirming what it overwrites."))
        restore_workspace.clicked.connect(self.restoreRequested.emit)
        workspace_layout.addWidget(backup_workspace)
        workspace_layout.addWidget(restore_workspace)
        workspace_layout.addStretch(1)
        self._backup_button = backup_workspace
        self._restore_button = restore_workspace
        theme = QComboBox()
        theme.addItem(self.tr("Follow system"), "system")
        theme.addItem(self.tr("Light"), "light")
        theme.addItem(self.tr("Dark"), "dark")
        theme.setCurrentIndex(max(theme.findData(preferences.theme), 0))
        self._theme = theme
        # Issue #263: language names stay in their own language ("Français"),
        # only "System" is translated; applied at the next launch.
        language = QComboBox()
        for value, label in LANGUAGE_CHOICES:
            language.addItem(self.tr("System") if value == "system" else label, value)
        language.setCurrentIndex(max(language.findData(preferences.language), 0))
        language.setToolTip(self.tr("Interface language. Takes effect the next time DJ MIDI Studio starts."))
        self._language = language

        log_level = QComboBox()
        log_level.addItems(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
        log_level.setCurrentText(preferences.log_level)
        self._log_level = log_level
        
        log_path = QLineEdit()
        log_path.setText(preferences.log_path)
        log_path.setPlaceholderText(str(default_log_path()))
        self._log_path = log_path
        browse_button = QPushButton(self.tr("Browse..."))
        browse_button.clicked.connect(self._browse_log_path)
        log_path_row = QHBoxLayout()
        log_path_row.addWidget(log_path, 1)
        log_path_row.addWidget(browse_button)

        # Pad sounds (sampler.py): where the files a DJ puts on pads play.
        self._sampler_output = QComboBox()
        self._sampler_output.addItem(self.tr("Default output of this computer"), "")
        self._sampler_test = QPushButton(self.tr("Test the sound"))
        self._sampler_test.clicked.connect(self._test_sampler_output)
        self._sampler_delay = QPushButton(self.tr("Measure the delay"))
        self._sampler_delay.setToolTip(
            self.tr("Times what the app adds between a pad press and its sound, on the chosen output.")
        )
        self._sampler_delay.clicked.connect(self._measure_sampler_delay)
        # a DJ mixer's sound card has a stereo pair per mixer channel: which pair the pads play on
        self._sampler_pair = QComboBox()
        self._sampler_pair.setToolTip(
            self.tr("On a DJ mixer or a controller, each pair of outputs goes to one of its channels: "
                    "choose the one your pads play on, then Test the sound.")
        )
        self._sampler_test_result = QLabel("")
        self._sampler_test_result.setWordWrap(True)
        self._sampler_output_service = None

        setup_file = QLineEdit()
        setup_file.setText(preferences.controller_setup_default_file)
        setup_file.setPlaceholderText(self.tr("None — start with an empty draft"))
        setup_file.setToolTip(
            self.tr(
                "Session JSON, Serato XML or Traktor TSI loaded into Controller Setup the first time "
                "that tab is shown, when its draft is still empty."
            )
        )
        self._setup_file = setup_file
        setup_browse = QPushButton(self.tr("Browse..."))
        setup_browse.clicked.connect(self._browse_setup_file)
        setup_file_row = QHBoxLayout()
        setup_file_row.addWidget(setup_file, 1)
        setup_file_row.addWidget(setup_browse)

        # Golden rule: what a DJ changes, grouped by when it matters; the
        # troubleshooting settings wait behind "Show advanced settings".
        general_content = QWidget()
        general_layout = QVBoxLayout(general_content)

        # The app: its language and how much it shows (General); how it looks has a tab of its own (Look)
        app_box = QGroupBox(self.tr("The app"))
        app_layout = QFormLayout(app_box)
        app_layout.addRow(self.tr("Language:"), language)
        look_box = QGroupBox(self.tr("Look"))
        look_layout = QFormLayout(look_box)
        look_layout.addRow(self.tr("Theme:"), theme)

        self._live_look = QComboBox()
        self._fill_live_looks(preferences.live_look)
        self._live_look.setToolTip(
            self.tr("How the sampler, the looper and the Live Dashboard look: like machines, or like the rest of the app")
        )
        self.my_looks_button = QPushButton(self.tr("My looks…"))
        self.my_looks_button.setToolTip(self.tr("Make your own look: six colours for the live tools and virtual controllers"))
        self.my_looks_button.clicked.connect(self.open_my_looks)
        self.look_library_button = QPushButton(self.tr("Library…"))
        self.look_library_button.setToolTip(self.tr("See every look as a picture, inspired by DJ gear, and pick one"))
        self.look_library_button.clicked.connect(lambda: self.open_look_library())
        look_layout.addRow(self.tr("Live tools:"), self._live_look)
        # the two ways to another look, each at its own width (squeezed beside the list, a word got cut)
        look_buttons = QWidget()
        look_buttons_row = QHBoxLayout(look_buttons)
        look_buttons_row.setContentsMargins(0, 0, 0, 0)
        look_buttons_row.addWidget(self.look_library_button)
        look_buttons_row.addWidget(self.my_looks_button)
        look_buttons_row.addStretch(1)
        look_layout.addRow("", look_buttons)
        # each component shown as hardware or as usual, on its own (an emulator: right-click on it): tick boxes
        # on a fixed grid of columns, every label whole (a wrapping row inside a form was squeezed on macOS)
        from djmidi.gui import machine

        self.hardware_checks: dict[str, QCheckBox] = {}
        hardware_boxes = []
        for title, components in (
            (self.tr("Live tools as hardware"), machine.LIVE_COMPONENTS),
            (self.tr("Pages as hardware"), machine.PAGE_COMPONENTS),
        ):
            box = QGroupBox(title)
            grid = QGridLayout(box)
            grid.setHorizontalSpacing(18)
            for number, component in enumerate(components):
                check = QCheckBox(QCoreApplication.translate("Machine", machine.COMPONENT_LABELS[component]))
                check.setChecked(preferences.hardware_views.get(component, component in machine.HARDWARE_BY_DEFAULT))
                check.setToolTip(self.tr("Shown as a machine in the look above; unticked, as the rest of the app"))
                grid.addWidget(check, number // 3, number % 3)
                self.hardware_checks[component] = check
            for column in range(3):
                grid.setColumnStretch(column, 1)
            hardware_boxes.append(box)
        self.expert_mode = QCheckBox(self.tr("Expert mode: show every tool"))
        self.expert_mode.setChecked(preferences.expert_mode)
        self.expert_mode.setToolTip(
            self.tr(
                "Adds the mapping lists by channel and by deck, the Studio, the MIDI tools and every "
                "menu command. Off, the app shows what most DJs need."
            )
        )
        app_layout.addRow(self.expert_mode)

        launch_box = QGroupBox(self.tr("When the app starts"))
        launch_layout = QFormLayout(launch_box)
        launch_layout.addRow(reopen_last_files)
        launch_layout.addRow(auto_sync_on_startup)
        launch_layout.addRow(auto_start_live_monitor)
        launch_layout.addRow(record_live_sets)
        launch_layout.addRow(record_software_output)
        launch_layout.addRow(clock_at_launch)
        launch_layout.addRow(check_for_updates)
        launch_layout.addRow(self.tr("Detection:"), detection)

        sync_box = QGroupBox(self.tr("Controller sync"))
        sync_layout = QFormLayout(sync_box)
        sync_layout.addRow(auto_sync_on_plug_in)
        sync_layout.addRow(sync_on_scene_switch)
        self._xp2_follows_xz = QCheckBox(self.tr("The DDJ-XP2 follows the XDJ-XZ's decks (1↔3, 2↔4)"))
        self._xp2_follows_xz.setChecked(preferences.xp2_follows_xz)
        self._xp2_follows_xz.setToolTip(
            self.tr("Switch decks on the XDJ-XZ only: the DDJ-XP2's pads then play the same deck. In Serato DJ Pro → "
                    "Setup → MIDI, untick the DDJ-XP2 and tick “{port}” with your XP2 preset. Serato's lights "
                    "come back to the XP2 for the deck it plays, and a sync presses in Serato.").format(port=deck_follow.FOLLOW_PORT_NAME)
        )
        sync_layout.addRow(self._xp2_follows_xz)
        # Always visible, not only in the tooltip (2026-12-29: with both the DDJ-XP2 and the follow port
        # enabled in Serato, every pad press reached Serato twice and the stems FX pads toggled back off).
        follow_note = QLabel(
            self.tr(
                "Only with the DDJ-XP2 unticked in Serato's MIDI setup: Serato then sees it as a plain MIDI "
                "device and its own pad modes are lost. With both ticked, every press reaches Serato twice "
                "and on/off pads (stems FX) switch straight back off."
            )
        )
        follow_note.setWordWrap(True)
        sync_layout.addRow(follow_note)
        self._xp2_follows_xz.clicked.connect(self._confirm_deck_follow)
        self._deck_light_cue = QCheckBox(self.tr("Blink the DDJ-XP2's DECK 3/4 light when it isn't on the XDJ-XZ's deck"))
        self._deck_light_cue.setChecked(preferences.deck_light_cue)
        self._deck_light_cue.setToolTip(
            self.tr("Switch the XDJ-XZ to deck 3 and the XP2's INT light blinks until you switch the XP2 too "
                    "(SHIFT + INT). Serato leaves that light alone.")
        )
        sync_layout.addRow(self._deck_light_cue)

        sound_box = QGroupBox(self.tr("Pad sounds"))
        sound_layout = QFormLayout(sound_box)
        sound_layout.addRow(self.tr("Play on:"), self._sampler_output)
        sound_layout.addRow(self.tr("Outputs:"), self._sampler_pair)
        sound_buttons = QWidget()  # side by side at their own width, not two full-width bars
        sound_buttons_row = QHBoxLayout(sound_buttons)
        sound_buttons_row.setContentsMargins(0, 0, 0, 0)
        sound_buttons_row.addWidget(self._sampler_test)
        sound_buttons_row.addWidget(self._sampler_delay)
        sound_buttons_row.addStretch(1)
        sound_layout.addRow("", sound_buttons)
        sound_layout.addRow(self._sampler_test_result)
        self._sampler_output.setToolTip(
            self.tr("Where the sounds you put on controller pads play: headphones, a mixer channel, speakers")
        )
        self._fill_sampler_outputs(preferences.sampler_output)
        self._fill_sampler_pairs(preferences.sampler_first_channel)
        self._sampler_output.currentIndexChanged.connect(lambda _index: self._fill_sampler_pairs(self._sampler_pair.currentData() or 0))

        files_box = QGroupBox(self.tr("Your files"))
        files_layout = QFormLayout(files_box)
        files_layout.addRow(self.tr("Your files folder:"), workspace_row)

        self.advanced_box = QGroupBox(self.tr("Advanced"))
        advanced_layout = QFormLayout(self.advanced_box)
        advanced_layout.addRow(routing)
        # Inputs the DJ said play on purpose (a sequencer) from the noisy-input warning: listed here so that
        # choice can be taken back (it could not be before, 2027-01-01).
        self._instrument_list = QListWidget()
        self._instrument_list.addItems(list(preferences.instrument_ports))
        self._instrument_list.setToolTip(
            self.tr("Inputs you marked as instruments in the Test Center: never reported as sending too many messages")
        )
        self._instrument_remove = QPushButton(self.tr("Remove"))
        self._instrument_remove.setToolTip(self.tr("Report this input again when it sends too many messages"))
        self._instrument_remove.clicked.connect(
            lambda: [self._instrument_list.takeItem(self._instrument_list.row(item))
                     for item in self._instrument_list.selectedItems()]
        )
        instrument_row = QHBoxLayout()
        instrument_row.addWidget(self._instrument_list, 1)
        instrument_row.addWidget(self._instrument_remove, 0, Qt.AlignmentFlag.AlignTop)
        self._instrument_list.setMaximumHeight(90)
        if preferences.instrument_ports:
            advanced_layout.addRow(self.tr("Inputs marked as instruments:"), instrument_row)
        else:
            self._instrument_list.hide()
            self._instrument_remove.hide()
        advanced_layout.addRow(trust)
        advanced_layout.addRow(self.tr("Log level:"), log_level)
        advanced_layout.addRow(self.tr("Log file path:"), log_path_row)
        advanced_layout.addRow(self.tr("Controller Setup default file:"), setup_file_row)
        self.show_advanced = QCheckBox(self.tr("Show advanced settings"))
        self.show_advanced.setToolTip(self.tr("MIDI routing policies, external plugins, logs: for troubleshooting."))
        self.show_advanced.toggled.connect(self.advanced_box.setVisible)
        self.advanced_box.setVisible(False)

        self._sync_box = sync_box  # on the Controller sync tab, above the sets
        for box in (app_box, launch_box, files_box):
            general_layout.addWidget(box)
        general_layout.addWidget(self.show_advanced)
        general_layout.addWidget(self.advanced_box)
        general_layout.addStretch(1)
        # Sound: its own tab (the pads' sounds, where they play)
        sound_content = QWidget()
        sound_page_layout = QVBoxLayout(sound_content)
        sound_page_layout.addWidget(sound_box)
        sound_page_layout.addStretch(1)
        sound_tab = QScrollArea()
        sound_tab.setWidgetResizable(True)
        sound_tab.setFrameShape(QFrame.Shape.NoFrame)
        sound_tab.setWidget(sound_content)
        # Look: the theme, the live tools' look, and what shows as hardware
        look_content = QWidget()
        look_page_layout = QVBoxLayout(look_content)
        look_page_layout.addWidget(look_box)
        for box in hardware_boxes:
            look_page_layout.addWidget(box)
        look_page_layout.addStretch(1)
        look_tab = QScrollArea()
        look_tab.setWidgetResizable(True)
        look_tab.setFrameShape(QFrame.Shape.NoFrame)
        look_tab.setWidget(look_content)
        general_tab = QScrollArea()
        general_tab.setWidgetResizable(True)
        general_tab.setFrameShape(QFrame.Shape.NoFrame)
        general_tab.setWidget(general_content)

        controller_ids = {
            definition.plugin_id or definition.name
            for definition in catalog.all_controller_definitions()
        }
        self._controller_plugin_ids = controller_ids

        plugins_page = QWidget()
        plugins_layout = QVBoxLayout(plugins_page)
        hint = QLabel(
            self.tr(
                "Disabled controllers are hidden from the mapping tabs, the Dashboard, "
                "and the Controller Images selector. Use Tools → Show all controllers "
                "to see every registered controller without changing these choices."
            )
        )
        hint.setWordWrap(True)
        plugins_layout.addWidget(hint)
        for label, plugin_id in self._plugin_entries():
            checkbox = QCheckBox(label)
            checkbox.setChecked(preferences.is_enabled(plugin_id))
            self._plugin_checks[plugin_id] = checkbox
            plugins_layout.addWidget(checkbox)
        plugins_layout.addStretch(1)

        select_all = QPushButton(self.tr("Enable all controllers"))
        select_all.clicked.connect(lambda: self._set_all_controllers(True))
        select_none = QPushButton(self.tr("Disable all controllers"))
        select_none.clicked.connect(lambda: self._set_all_controllers(False))
        controller_buttons = QHBoxLayout()
        controller_buttons.addWidget(select_all)
        controller_buttons.addWidget(select_none)
        controller_buttons.addStretch(1)
        plugins_layout.addLayout(controller_buttons)

        # The plugin list grows with every new controller/software plugin
        # (11 controllers and counting) -- its own scroll area keeps the
        # dialog from growing ever taller as the catalog does, rather than
        # widening/heightening the whole window.
        plugins_scroll = QScrollArea()
        plugins_scroll.setWidget(plugins_page)
        plugins_scroll.setWidgetResizable(True)
        plugins_scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        # Tabs, not a fixed side-by-side split: scales better as more
        # settings/plugins are added over time than either a single long
        # vertical stack or a two-column layout whose column widths would
        # need constant rebalancing.
        tabs = QTabWidget()
        self.tabs = tabs
        from djmidi.gui import help_texts
        from djmidi.gui.help_button import help_button

        self._help_button = help_button(self, *help_texts.PREFERENCES)  # beside Save / Cancel
        from djmidi.gui.window_size import keep_tab_titles_whole

        keep_tab_titles_whole(tabs, scroll=False)  # every tab title whole: the window keeps their width
        # Each tab keeps its English title as data: MainWindow opens one by
        # that key, which must not depend on the interface language.
        for page, key, title in (
            (general_tab, "General", self.tr("General")),
            (look_tab, "Look", self.tr("Look")),
            (sound_tab, "Sound", self.tr("Sound")),
            (plugins_scroll, "Plugins", self.tr("Plugins")),
            (self._scrolled(self._build_sync_tab(preferences)), "Controller sync", self.tr("Controller sync")),
        ):
            tabs.tabBar().setTabData(tabs.addTab(page, title), key)
        self._tunable_spins: dict[str, QDoubleSpinBox] = {}
        if preferences.expert_mode:  # the app's inner timings: for advanced users only
            tabs.tabBar().setTabData(tabs.addTab(self._build_expert_tab(preferences), self.tr("Expert")), "Expert")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        bottom = QHBoxLayout()
        bottom.addWidget(self._help_button)
        bottom.addWidget(buttons, 1)
        layout.addLayout(bottom)
        self._fit_to_tabs()

    @staticmethod
    def _scrolled(page: QWidget) -> QScrollArea:
        """A tab in a scroll area: a window made smaller than it scrolls instead of squeezing rows together."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        return scroll

    def _fit_to_tabs(self) -> None:
        """As big as its fullest tab needs, so no tab scrolls (capped to the screen: a small one still scrolls).
        The Expert timings' table keeps its own scroll: all its rows would be taller than a laptop's screen."""
        from djmidi.gui.window_size import fit_to_screen

        pages = [self.tabs.widget(index) for index in range(self.tabs.count())]
        contents = [page.widget() if isinstance(page, QScrollArea) else page for page in pages]
        width = max(700, *(content.sizeHint().width() for content in contents)) + 40
        heights = []
        for content in contents:
            layout = content.layout()
            if layout is not None and layout.hasHeightForWidth():
                heights.append(layout.heightForWidth(width - 40))
            else:
                heights.append(content.sizeHint().height())
        chrome = self.tabs.tabBar().sizeHint().height() + 110  # the tab row, the Save / Cancel row, margins
        fit_to_screen(self, width, max(heights) + chrome)

    _AUTO_PORT_LABEL = "Auto (match controller name)"

    def _build_expert_tab(self, preferences: PluginPreferences) -> QWidget:
        """Every `tunables.TUNABLES` entry: its value, its default, ↺ back to it. Saved with the rest."""
        from djmidi import tunables
        from djmidi.gui.translation import translator

        translate = translator("Tunables")
        page = QWidget()
        layout = QVBoxLayout(page)
        intro = QLabel(
            self.tr(
                "The app's inner timings and thresholds. The defaults suit most DJs: change one when the app "
                "is too quick or too slow for your gear. ↺ puts a value back. Marked * : from the next launch."
            )
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels([self.tr("Setting"), self.tr("Value"), self.tr("Default"), ""])
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2, 3):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        group = None
        for tunable in tunables.TUNABLES:
            if tunable.group != group:
                group = tunable.group
                row = table.rowCount()
                table.insertRow(row)
                title = QTableWidgetItem(translate(group))
                font = title.font()
                font.setBold(True)
                title.setFont(font)
                table.setItem(row, 0, title)
                table.setSpan(row, 0, 1, 4)
            label, help_text = tunables.describe(tunable, translate)
            row = table.rowCount()
            table.insertRow(row)
            name = QTableWidgetItem(label + (" *" if tunable.next_launch else ""))
            name.setToolTip(help_text)
            table.setItem(row, 0, name)
            spin = QDoubleSpinBox()
            spin.setRange(tunable.low, tunable.high)
            spin.setDecimals(tunable.decimals)
            spin.setSingleStep(10 ** -tunable.decimals if tunable.decimals else 1)
            spin.setSuffix(f" {tunable.unit}")
            spin.setValue(float(preferences.tunables.get(tunable.key, tunables.DEFAULTS[tunable.key])))
            spin.setToolTip(help_text)
            table.setCellWidget(row, 1, spin)
            default = tunables.DEFAULTS[tunable.key]
            table.setItem(row, 2, QTableWidgetItem(f"{default:g} {tunable.unit}"))
            reset = QPushButton("↺")
            reset.setToolTip(self.tr("Back to the default"))
            reset.clicked.connect(lambda _checked=False, box=spin, value=default: box.setValue(float(value)))
            table.setCellWidget(row, 3, reset)
            self._tunable_spins[tunable.key] = spin
        layout.addWidget(table, 1)
        reset_all = QPushButton(self.tr("Reset all"))
        reset_all.setToolTip(self.tr("Every expert setting back to its default"))
        reset_all.clicked.connect(
            lambda: [spin.setValue(float(tunables.DEFAULTS[key])) for key, spin in self._tunable_spins.items()]
        )
        layout.addWidget(reset_all, 0, Qt.AlignmentFlag.AlignRight)
        return page

    def _build_sync_tab(self, preferences: PluginPreferences) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        if hasattr(self, "_sync_box"):  # when and how controllers are synced, above their sets
            layout.addWidget(self._sync_box)
        hint = QLabel(
            self.tr(
                "Initialization sets sent by the Sync button (menu bar and Live Monitor), one per "
                "controller and scene. ⟳ Sync sends each controller its set for the scene chosen "
                "beside it in the menu bar, or its Default set when it has none for that scene. "
                "Record one with ● Rec (into the active scene), or in Controller Setup: name the "
                "controller, start learning, press the controls, then \"Save as controller sync set\"."
            )
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self._sync_sets: list[ControllerSyncSet] = list(preferences.controller_sync_sets)
        self._sync_table = QTableWidget(0, 4)
        self._sync_table.setHorizontalHeaderLabels(
            [self.tr("Controller"), self.tr("Scene"), self.tr("Output port"), self.tr("Messages")]
        )
        self._sync_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._sync_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self._sync_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(_PORT_COLUMN, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(_MESSAGES_COLUMN, QHeaderView.ResizeMode.ResizeToContents)
        # Port names ("PIONEER DDJ-XP2 ...") need room to stay readable.
        self._sync_table.setMinimumWidth(480)
        self._sync_table.verticalHeader().setVisible(False)
        available = list_output_ports()
        for sync_set in self._sync_sets:
            row = self._sync_table.rowCount()
            self._sync_table.insertRow(row)
            self._sync_table.setItem(row, 0, QTableWidgetItem(sync_set.controller))
            self._sync_table.setItem(row, 1, QTableWidgetItem(sync_set.scene))
            port_combo = QComboBox()
            port_combo.addItem(self.tr("Auto (match controller name)"), "")
            for port in dict.fromkeys([*available, sync_set.output_port]):
                if port:
                    port_combo.addItem(
                        port if port in available else self.tr("{port} (not connected)").format(port=port), port
                    )
            port_combo.setCurrentIndex(max(port_combo.findData(sync_set.output_port), 0))
            self._sync_table.setCellWidget(row, _PORT_COLUMN, port_combo)
            self._sync_table.setItem(row, _MESSAGES_COLUMN, QTableWidgetItem(str(len(sync_set.messages))))
        self._sync_table.cellDoubleClicked.connect(lambda row, _column: self._edit_sync_set(row))
        self._sync_table.setMinimumHeight(120)  # a few rows stay visible: the tab scrolls before it squeezes
        layout.addWidget(self._sync_table, 1)
        edit_button = QPushButton(self.tr("Edit messages…"))
        edit_button.setToolTip(self.tr("List, edit, delete or reorder the selected set's messages"))
        edit_button.clicked.connect(self._edit_selected_sync_set)
        remove_button = QPushButton(self.tr("Remove selected set"))
        remove_button.clicked.connect(self._remove_selected_sync_set)
        buttons = QHBoxLayout()
        buttons.addWidget(edit_button)
        buttons.addWidget(remove_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        return page

    def _remove_selected_sync_set(self) -> None:
        rows = sorted({index.row() for index in self._sync_table.selectedIndexes()}, reverse=True)
        for row in rows:
            self._sync_table.removeRow(row)
            del self._sync_sets[row]

    def _edit_selected_sync_set(self) -> None:
        rows = sorted({index.row() for index in self._sync_table.selectedIndexes()})
        if rows:
            self._edit_sync_set(rows[0])

    def _edit_sync_set(self, row: int) -> None:
        """Opens the message editor for one set. Its result only replaces the
        set in this dialog; Preferences' own Save persists it, Cancel drops it."""
        if not 0 <= row < len(self._sync_sets):
            return
        # Test sends follow the port currently chosen in the combo.
        current = self._edited_sync_sets()[row]
        editor = SyncSetEditorDialog(current, list_output_ports(), parent=self)
        if editor.exec() != QDialog.DialogCode.Accepted:
            return
        self._sync_sets[row] = dataclasses.replace(self._sync_sets[row], messages=editor.edited_sync_set().messages)
        self._sync_table.setItem(row, _MESSAGES_COLUMN, QTableWidgetItem(str(len(self._sync_sets[row].messages))))

    def _edited_sync_sets(self) -> list[ControllerSyncSet]:
        edited = []
        for row, sync_set in enumerate(self._sync_sets):
            combo = self._sync_table.cellWidget(row, _PORT_COLUMN)
            port = combo.currentData() if isinstance(combo, QComboBox) else sync_set.output_port
            edited.append(dataclasses.replace(sync_set, output_port=port or ""))
        return edited

    def _plugin_entries(self) -> list[tuple[str, str]]:
        entries = [
            (self.tr("Controller: {name}").format(name=definition.name), definition.plugin_id or definition.name)
            for definition in catalog.all_controller_definitions()
        ]
        entries.extend(
            (self.tr("Software: {name}").format(name=definition.name), definition.plugin_id)
            for definition in software.all_definitions()
        )
        return entries

    def _set_all_controllers(self, enabled: bool) -> None:
        for plugin_id in self._controller_plugin_ids:
            checkbox = self._plugin_checks.get(plugin_id)
            if checkbox is not None:
                checkbox.setChecked(enabled)

    def _browse_log_path(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Select log file location"),
            self._log_path.text() or str(default_log_path()),
            self.tr("Log files (*.log);;All files (*)"),
        )
        if path:
            self._log_path.setText(path)

    def _sampler_service(self):
        if self._sampler_output_service is None:
            from djmidi.gui.sampler_output import SamplerOutput

            self._sampler_output_service = SamplerOutput(self.sampler_backend_factory, self)
        return self._sampler_output_service

    sampler_backend_factory = None  # tests inject a fake sound system

    def _fill_sampler_outputs(self, chosen: str) -> None:
        names = self._sampler_service().outputs()
        for name in dict.fromkeys([*names, chosen] if chosen else names):
            label = name if name in names else self.tr("{name} (not found)").format(name=name)
            self._sampler_output.addItem(label, name)
        self._sampler_output.setCurrentIndex(max(self._sampler_output.findData(chosen), 0))

    def _fill_sampler_pairs(self, chosen: int) -> None:
        """The stereo pairs of the chosen output: 1-2, 3-4… (a DJ mixer: one per channel)."""
        channels = max(self._sampler_service().output_channels(self._sampler_output.currentData() or ""), 2)
        self._sampler_pair.blockSignals(True)
        self._sampler_pair.clear()
        from djmidi.gui.translation import translator

        device = self._sampler_output.currentData() or ""
        for first in range(0, channels - 1, 2):
            label = self.tr("{first}-{second}").format(first=first + 1, second=first + 2)
            if (where := output_names.place(device, first, translator("OutputNames"))) is not None:
                label = self.tr("{first}-{second} · {place}").format(first=first + 1, second=first + 2, place=where)
            self._sampler_pair.addItem(label, first)
        self._sampler_pair.setCurrentIndex(max(self._sampler_pair.findData(chosen), 0))
        self._sampler_pair.blockSignals(False)
        self._sampler_pair.setEnabled(self._sampler_pair.count() > 1)

    def _chosen_sampler_output(self) -> tuple[str, int]:
        return self._sampler_output.currentData() or "", self._sampler_pair.currentData() or 0

    def _test_sampler_output(self) -> None:
        service = self._sampler_service()
        service.set_device(*self._chosen_sampler_output())
        problem = service.play_test()
        self._sampler_test_result.setText(
            self.tr("✗ {problem}").format(problem=problem) if problem else self.tr("♪ You should hear a beep.")
        )

    def _measure_sampler_delay(self) -> None:
        from djmidi.gui.translation import translator

        service = self._sampler_service()
        service.set_device(*self._chosen_sampler_output())
        result = service.measure_delay()
        self._sampler_test_result.setText(
            self.tr("✗ {problem}").format(problem=result) if isinstance(result, str) else result.text(translator("PadLatency"))
        )

    def _browse_setup_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr("Select Controller Setup default file"),
            self._setup_file.text(),
            self.tr("Controller Setup session or mapping (*.json *.xml *.tsi *.csv);;All files (*)"),
        )
        if path:
            self._setup_file.setText(path)

    def open_look_library(self):
        """The library as pictures: a click picks the live tools' look here (kept on OK)."""
        from djmidi.gui import machine
        from djmidi.gui.look_editor import LookGallery

        gallery = LookGallery(self, self._live_look.currentData() or "", usual="", offer_controllers=True)

        def picked(look_id: str) -> None:
            self._fill_live_looks(look_id or machine.MACHINES)
            # kept for OK: the drawn controllers wear it too (MainWindow dresses them)
            self.dress_controllers_with = look_id if gallery.dress_controllers.isChecked() else None

        gallery.picked.connect(picked)
        gallery.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        gallery.open()
        return gallery

    dress_controllers_with: str | None = None  # a look for every drawn controller too, asked in the library

    def _fill_live_looks(self, look_id: str) -> None:
        from djmidi.gui import machine

        self._live_look.clear()
        machine.fill_look_combo(self._live_look)
        self._live_look.setCurrentIndex(max(self._live_look.findData(look_id), 0))

    def open_my_looks(self) -> None:
        """My looks…: a saved look is picked here at once (applied with the rest on OK)."""
        from djmidi.gui.look_editor import LookEditor

        current = self._live_look.currentData()
        editor = LookEditor(self, current or "")
        editor.saved.connect(self._fill_live_looks)
        editor.deleted.connect(lambda: self._fill_live_looks(self._live_look.currentData() or ""))
        self.look_editor = editor
        editor.open()

    def _save(self) -> None:
        self._preferences.theme = self._theme.currentData()
        self._preferences.live_look = self._live_look.currentData()
        for component, check in self.hardware_checks.items():
            self._preferences.hardware_views[component] = check.isChecked()
        self._preferences.language = self._language.currentData()
        self._preferences.detection_policy = self._detection.currentData()
        self._preferences.routing_enabled = self._routing.isChecked()
        self._preferences.trust_external_plugins = self._trust.isChecked()
        self._preferences.auto_start_live_monitor = self._auto_start_live_monitor.isChecked()
        self._preferences.record_live_sets = self._record_live_sets.isChecked()
        self._preferences.record_software_output = self._record_software_output.isChecked()
        self._preferences.clock_at_launch = self._clock_at_launch.isChecked()
        self._preferences.reopen_last_files = self._reopen_last_files.isChecked()
        self._preferences.auto_sync_on_startup = self._auto_sync_on_startup.isChecked()
        self._preferences.auto_sync_on_plug_in = self._auto_sync_on_plug_in.isChecked()
        if self._tunable_spins:
            from djmidi import tunables

            self._preferences.tunables = tunables.only_changed(
                {key: spin.value() for key, spin in self._tunable_spins.items()}
            )
            tunables.apply(self._preferences.tunables)
        self._preferences.instrument_ports = [
            self._instrument_list.item(row).text() for row in range(self._instrument_list.count())
        ]
        self._preferences.sync_on_scene_switch = self._sync_on_scene_switch.isChecked()
        self._preferences.xp2_follows_xz = self._xp2_follows_xz.isChecked()
        self._preferences.deck_light_cue = self._deck_light_cue.isChecked()
        self._preferences.check_for_updates = self._check_for_updates.isChecked()
        self._preferences.expert_mode = self.expert_mode.isChecked()
        self._preferences.sampler_output, self._preferences.sampler_first_channel = self._chosen_sampler_output()
        self._preferences.log_level = self._log_level.currentText()
        self._preferences.log_path = self._log_path.text().strip()
        self._preferences.controller_setup_default_file = self._setup_file.text().strip()
        for plugin_id, checkbox in self._plugin_checks.items():
            self._preferences.set_enabled(plugin_id, checkbox.isChecked())
        self._preferences.controller_sync_sets = self._edited_sync_sets()
        self.accept()


__all__ = ["PreferencesDialog"]
