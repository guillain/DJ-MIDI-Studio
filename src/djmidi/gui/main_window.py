from __future__ import annotations

import dataclasses
import functools
import logging
import re
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import PySide6
from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QSettings,
    QSize,
    QSortFilterProxyModel,
    Qt,
    QTimer,
    QUrl,
    qVersion,
)
from PySide6.QtGui import (
    QAction,
    QDesktopServices,
    QGuiApplication,
    QKeySequence,
    QUndoStack,
)

# Read or patched on this module by tests (issue #429 split).
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDockWidget,
    QFileDialog,  # noqa: F401
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTabWidget,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from djmidi import (
    catalog,
    controller_twin,
    first_run,
    midi_io,
    midi_macros,
    pad_colours,
    software,
    startup_check,
    sync_store,
    tunables,
    user_paths,
)
from djmidi.atelier import light_atlas
from djmidi.atelier.actions import lights_left_on
from djmidi.atelier.captures import captures_file
from djmidi.atelier.features import features_for
from djmidi.atelier.led_data import led_file
from djmidi.catalog.library import (
    connected_library_profiles,
    install_library_profile,
    list_library_profiles,
)
from djmidi.catalog.profile import (
    USER_PLUGIN_PREFIX,
    find_user_profile_file,
    load_user_profiles,
)
from djmidi.controller_sync import (
    ControllerSyncSet,
    PlugInSyncTracker,
    SyncResult,
    normalize_scene,
    recorded_sync_sets,
    resolve_output_port,
    run_sync,
    scene_names,
    summarize_results,
)
from djmidi.file_locations import has_bindings, software_mapping_dirs
from djmidi.first_run import FirstRunChoices
from djmidi.gui import jog as jog_mod  # noqa: F401
from djmidi.gui import layout as layout_mod
from djmidi.gui import machine, simple_mode
from djmidi.gui.accessibility import name_icon_buttons
from djmidi.gui.atelier_view import AtelierView
from djmidi.gui.controller_emulator import ControllerEmulatorView
from djmidi.gui.controller_hub_view import ControllerHubView
from djmidi.gui.controller_image_view import ControllerImageView
from djmidi.gui.controller_setup import ControllerSetupView
from djmidi.gui.edit_panel import EditPanel
from djmidi.gui.first_run_wizard import FirstRunWizard
from djmidi.gui.function_search_view import FunctionSearchView
from djmidi.gui.geometry import (
    sync_profile_geometry,
)
from djmidi.gui.geometry_editor import GeometryEditorDialog
from djmidi.gui.hardware_session_dialog import HardwareSessionDialog
from djmidi.gui.helpful_notes_dialog import HelpfulNotesDialog
from djmidi.gui.introduction_view import IntroductionView
from djmidi.gui.layer_map_dialog import LayerMapDialog
from djmidi.gui.layout_view import ControllerLayoutView
from djmidi.gui.live_monitor import LiveMonitorView
from djmidi.gui.live_ready_dialog import LiveReadyDialog
from djmidi.gui.macro_editor import MacroManagerDialog
from djmidi.gui.macro_player import MacroPlayer
from djmidi.gui.main_window_parts import (
    DockWindowsMixin,
    LiveMidiMixin,
    MacrosMixin,
    MappingFilesMixin,
    MappingViewsMixin,
    ToolsMixin,
)
from djmidi.gui.main_window_parts._shared import (  # noqa: F401 -- re-exported
    _DISMISSED_LIBRARY_PROFILES_KEY,
    _LAST_ANNOUNCED_VERSION_SETTINGS_KEY,
    _LAST_DIR_SETTINGS_KEY,
    _LAST_DRAFT_SETTINGS_KEY,
    _LAST_MAPPING_SETTINGS_KEY,
    _LAST_SOFTWARE_SETTINGS_KEY,
    _LAST_UPDATE_CHECK_SETTINGS_KEY,
    _LOCAL_CONTROLLER_DOCUMENTS,
    _LOCAL_HELP_DOCUMENTS,
    _PERFORMANCE_TREE_RATIO,
    _PERFORMANCE_ZOOM_FACTOR,
    _PLUG_IN_POLL_MS,
    _RECENT_SETTINGS_KEY,
    _REFERENCE_LINKS,
    _SEVERITY_COLORS,
    _STARTUP_HISTORY_CHECK_DELAY_MS,
    _STARTUP_LIBRARY_SUGGEST_DELAY_MS,
    _STARTUP_SYNC_DELAY_MS,
    _STARTUP_UPDATE_CHECK_DELAY_MS,
    MAPPING_COLUMN_MIN_WIDTH,
    POWER_ON_PORT_CHECK_MS,
    _detection_translate,
    _human_size,
    _live_ready_translate,
    _macro_translate,
    _refresh_tree_row_layout,
    _sync_translate,
    _validator_translate,
)
from djmidi.gui.mapping_diff_dialog import MappingDiffDialog
from djmidi.gui.metronome_view import MetronomeView
from djmidi.gui.midi_clock_view import MidiClockView
from djmidi.gui.midi_latency_dialog import MidiLatencyDialog
from djmidi.gui.midi_routing_view import MidiRoutingView
from djmidi.gui.mixxx_export_dialog import MixxxExportDialog
from djmidi.gui.music_library_view import MusicLibraryView
from djmidi.gui.nav_tabs import NavTabs
from djmidi.gui.pad_light import PadLighter
from djmidi.gui.preferences_dialog import PreferencesDialog
from djmidi.gui.profile_check_dialog import ProfileCheckDialog
from djmidi.gui.profile_library_dialog import ProfileLibraryDialog
from djmidi.gui.remote_mix_dialog import RemoteMixDialog
from djmidi.gui.report_problem_dialog import ReportProblemDialog
from djmidi.gui.samples_view import SamplesView
from djmidi.gui.scroll_utils import AutoSizeScrollArea
from djmidi.gui.serato_learn_dialog import SeratoLearnDialog
from djmidi.gui.set_catalogue_dialog import SetCatalogueDialog
from djmidi.gui.set_insights_dialog import SetInsightsDialog
from djmidi.gui.snapshots_dialog import SnapshotsDialog
from djmidi.gui.splitter_utils import scrollable_columns
from djmidi.gui.stage_window import StageWindow
from djmidi.gui.start_hint import StartHint
from djmidi.gui.startup_check_dialog import StartupCheckDialog
from djmidi.gui.surface_designer import SurfaceDesigner
from djmidi.gui.theme import apply_theme
from djmidi.gui.theme import signals as theme_signals
from djmidi.gui.track_index_dialog import TrackIndexDialog
from djmidi.gui.update_notice import UpdateChecker
from djmidi.gui.whats_new_dialog import WhatsNewDialog
from djmidi.hardware_session import (
    SESSION_FILE_NAME,
    TOOL_ANALYSE_SET,
    TOOL_ATELIER,
    TOOL_COLOUR_CHART,
    TOOL_DESIGNER,
    TOOL_IMAGES,
    TOOL_LIGHTS,
    TOOL_LIVE_MONITOR,
    TOOL_MACROS,
    TOOL_PROFILE_CHECK,
    TOOL_RECORD_SET,
    TOOL_SERATO_LEARN,
    TOOL_STARTUP_CHECK,
)
from djmidi.integration_detection import (
    detect_controller_ports,
)
from djmidi.library.set_prep import SetTrack, set_track_from_row
from djmidi.logging_config import (
    configure_logging,
    current_log_path,
    default_log_path,
    enable_crash_log,
)
from djmidi.midi_io import (
    MidiEvent,
    MidiMonitor,
    list_input_ports,
    list_output_ports,
    software_port_supported,
)
from djmidi.model import MidiConfig
from djmidi.plugins import PluginPreferences, default_preferences_path
from djmidi.problem_report import ReportContext, collect_context
from djmidi.software_start import SoftwareStartWatch
from djmidi.stage import suggest_next_tracks
from djmidi.startup_check import (
    StartupItem,
    StartupReport,
    check_startup,
    serato_iac_loop,
    serato_output_lighting,
    serato_virtual_ports_on,
)
from djmidi.update_check import ReleaseInfo, current_version, is_check_due, is_newer

_LOGGER = logging.getLogger("djmidi.gui.main_window")
# The Live Dashboard attached to the app's window (a panel) rather than in a window of its own.
LIVE_DASHBOARD_ATTACHED_KEY = "live_dashboard/attached"



def _supported_software(controller: str) -> tuple[str, ...]:
    """The DJ programs that drive ``controller`` natively ("XDJ-XZ (2)" = the XDJ-XZ's second port)."""
    from djmidi import catalog

    known = {definition.name for definition in catalog.all_controller_definitions()}
    for name in dict.fromkeys((controller, re.sub(r"\s*\(\d+\)$", "", controller))):
        if name in known:  # asking for an unknown name would log a warning every poll
            return tuple(catalog.get_definition(name).supported_software)
    return ()

@functools.cache
def _has_pads(controller: str) -> bool:
    """Its catalog has a grid of pads (or lit buttons, as the CMD LC-1's): My controllers offers a sampler."""
    from djmidi.atelier import surface as surface_model
    from djmidi.atelier.surface_from_catalog import surface_from_controller

    try:
        return bool(surface_model.sampler_grids(surface_from_controller(controller, controller)))
    except Exception:  # noqa: BLE001 - a profile the Atelier can't read: no sampler offered
        return False


class MainWindow(DockWindowsMixin, MappingViewsMixin, LiveMidiMixin, MappingFilesMixin, MacrosMixin, ToolsMixin, QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.preferences_path = default_preferences_path()
        # Read before anything saves preferences: no file = a first launch,
        # which offers the first-run wizard (issue #251).
        self._preferences_existed = self.preferences_path.exists()
        # The build smoke test turns it off: its screenshot must not wait on a modal wizard.
        self.first_run_wizard_enabled = True
        self.preferences = PluginPreferences.load(self.preferences_path)
        tunables.apply(self.preferences.tunables)  # expert settings, before anything reads them
        application = QApplication.instance()
        if application is not None:
            apply_theme(application, self.preferences.theme)
            machine.load_custom_looks()  # the DJ's own looks, before the one in use is picked
            machine.set_look(self.preferences.live_look)
            machine.set_hardware_choices(self.preferences.hardware_views)
            machine.signals.lookPicked.connect(self._on_look_picked)
            machine.signals.componentPicked.connect(self._on_component_picked)
            # Follow the OS light/dark switch live while in "system" mode.
            application.styleHints().colorSchemeChanged.connect(self._on_os_color_scheme_changed)
        self.setWindowTitle("DJ MIDI Studio")
        self.resize(self._default_window_size())
        # The absolute minimum stays intentionally tiny (v0.47.7: the window
        # must be draggable smaller than the controller-selector content
        # width); the *default* is what issue #19 was about — 1100x700 clipped
        # panels in both dimensions on macOS.
        self.setMinimumSize(320, 240)
        self.setStatusBar(QStatusBar())
        self.setAutoFillBackground(True)

        self.config: MidiConfig | None = None
        self.current_path: Path | None = None
        self.software_id = "serato"
        catalog.discover_plugins(trust_external=self.preferences.trust_external_plugins)
        software.discover_plugins(trust_external=self.preferences.trust_external_plugins)
        # Controller profiles the user installed from Controller Setup
        # (issue #175): JSON files in their DJ MIDI Studio folder.
        loaded, failed = load_user_profiles(user_paths.controllers_dir())
        sync_profile_geometry()
        if loaded:
            _LOGGER.info("Loaded %d installed controller profile(s): %s", len(loaded), ", ".join(loaded))
        for path, reason in failed.items():
            _LOGGER.warning("Skipped controller profile %s: %s", path, reason)
        # The user's visible folder (issue #175 phase 3); sync sets live there
        # as one file per controller, moved out of preferences.json once.
        user_paths.ensure_workspace()
        self.preferences.controller_sync_sets = sync_store.adopt_sync_sets(
            user_paths.sync_dir(), list(self.preferences.controller_sync_sets)
        )
        # MIDI macros (issue #228): one file per macro in the Macros folder.
        self.macros: list[midi_macros.MidiMacro] = midi_macros.load_macros(user_paths.macros_dir())
        self._macro_player = MacroPlayer(parent=self)
        # Which side each toggle macro plays next (issue #367), session only.
        self._macro_toggles: dict[str, bool] = {}
        # Remembers recent presses so a trigger sequence can complete.
        self._macro_matcher = midi_macros.MacroTriggerMatcher()
        self.automations_paused = False  # clean test mode: what acts by itself waits (`automations`)
        # Where Stage Mode's set panel stood when it last closed (issue #366).
        self._stage_set_index = 0
        self._snapshots_dialog: SnapshotsDialog | None = None
        self._mixxx_export_dialog: MixxxExportDialog | None = None
        self._stage_candidates: list[SetTrack] = []
        self._stage_candidates_key: tuple[int, int] | None = None
        # The open "Verify Profile" window (issue #364), fed every live event.
        self._profile_check_dialog: ProfileCheckDialog | None = None
        self._startup_check_dialog: StartupCheckDialog | None = None
        self._last_journeys: list = []  # the Dashboard's journeys as last shown
        self._journey_step_dialog = None
        self._pending_journey: tuple[str, int] | None = None  # (device, steps done) a tab step started
        self._startup_dismissed_fallback: set[str] = set()  # tests: no QSettings
        # Step 3: a device plugged in later gets the same check (real app only).
        self._startup_seen_ports: set[str] | None = None
        self._startup_shown_ids: set[str] = set()
        self._startup_watch_timer = QTimer(self)
        self._startup_watch_timer.setInterval(3000)
        self._startup_watch_timer.timeout.connect(self.watch_plugged_devices)
        self._hardware_session_dialog: HardwareSessionDialog | None = None
        # Library profiles declined this session, when there are no QSettings (tests).
        self._session_dismissed_profiles: set[str] = set()
        self._macro_player.finished.connect(self._on_macro_finished)
        # The open Manage Macros dialog, fed live events for its Learn button
        # (issue #252); macros don't fire from the controller while it's open.
        self._macro_dialog: MacroManagerDialog | None = None
        # "Show all controllers" (Tools menu) bypasses the per-controller
        # Preferences enablement so the mapping tabs list every registered
        # controller again; the real state is restored from QSettings in
        # _restore_user_layout once the menu action exists.
        self._show_all_controllers = False
        self._apply_plugin_preferences()
        self._last_save_plan = None
        self._diff_dialog: MappingDiffDialog | None = None
        self.node_to_item: dict[int, object] = {}
        self.channel_proxies: list[QSortFilterProxyModel] = []
        self._channel_model_owner: dict[int, tuple[QTreeView, QSortFilterProxyModel]] = {}
        self._deck_tree_views: list[QTreeView] = []
        self._controller_tree_views: list[QTreeView] = []
        # One connection, bound to self (MainWindow's own app-session
        # lifetime), rather than one theme_signals.themeChanged connection
        # per tree -- see _restyle_mapping_trees's docstring for why a
        # per-tree closure leaked.
        theme_signals.themeChanged.connect(self._restyle_mapping_trees)
        self._pair_splitters: list[QSplitter] = []
        self._pair_ratio_by_id: dict[int, float] = {}
        self._last_controller_detection: tuple[str, ...] = ()
        self._detection_question: QMessageBox | None = None
        self._performance_mode = False
        self._performance_saved_ratios: dict[int, float] | None = None
        # Stage Mode (issue #230): the full-screen emulator + compact monitor
        # window while it is open, else None. Session-only, like Performance
        # Mode -- never persisted.
        self._stage_window: StageWindow | None = None

        self.undo_stack = QUndoStack(self)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText(self.tr("Filter by channel, control, event type, function, deck, slot..."))
        self.search_box.textChanged.connect(self._on_search_text_changed)

        # Each representation is a row of columns (one per channel / one per
        # deck) instead of a single tree nesting that level, so the channel or
        # deck a row belongs to is implicit in which column it's in.
        self.channel_columns_container = QWidget()
        channel_layout = QVBoxLayout(self.channel_columns_container)
        channel_layout.setContentsMargins(0, 0, 0, 0)
        channel_layout.addWidget(self.search_box)
        self.channel_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.channel_splitter.addWidget(self._no_mapping_hint())
        self._channel_columns_scroll = scrollable_columns(self.channel_splitter)
        channel_layout.addWidget(self._channel_columns_scroll)

        self.layout_view = ControllerLayoutView()
        self.layout_view.cellActivated.connect(lambda key: self._on_layout_cell_activated(key, "channel"))

        self.deck_columns_container = QWidget()
        deck_columns_layout = QVBoxLayout(self.deck_columns_container)
        deck_columns_layout.setContentsMargins(0, 0, 0, 0)
        self.deck_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.deck_splitter.addWidget(self._no_mapping_hint())
        self._deck_columns_scroll = scrollable_columns(self.deck_splitter)
        deck_columns_layout.addWidget(self._deck_columns_scroll)

        self.deck_layout_view = ControllerLayoutView(show_deck_filter=True)
        self.deck_layout_view.cellActivated.connect(lambda key: self._on_layout_cell_activated(key, "deck"))

        self.controller_columns_container = QWidget()
        controller_columns_layout = QVBoxLayout(self.controller_columns_container)
        controller_columns_layout.setContentsMargins(0, 0, 0, 0)
        self.controller_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.controller_splitter.addWidget(self._no_mapping_hint())
        self._controller_columns_scroll = scrollable_columns(self.controller_splitter)
        controller_columns_layout.addWidget(self._controller_columns_scroll)

        self.controller_layout_view = ControllerLayoutView()
        self.controller_layout_view.cellActivated.connect(lambda key: self._on_layout_cell_activated(key, "controller"))

        # Each representation pairs the columns (text, precise) with a schematic
        # layout (visual, at-a-glance) of the same underlying data.
        channel_pair = QSplitter(Qt.Orientation.Vertical)
        channel_pair.addWidget(self.channel_columns_container)
        channel_pair.addWidget(self.layout_view)
        channel_pair.setChildrenCollapsible(False)
        channel_pair.setStretchFactor(0, 1)
        channel_pair.setStretchFactor(1, 1)

        deck_pair = QSplitter(Qt.Orientation.Vertical)
        deck_pair.addWidget(self.deck_columns_container)
        deck_pair.addWidget(self.deck_layout_view)
        deck_pair.setChildrenCollapsible(False)
        deck_pair.setStretchFactor(0, 1)
        deck_pair.setStretchFactor(1, 1)

        controller_pair = QSplitter(Qt.Orientation.Vertical)
        controller_pair.addWidget(self.controller_columns_container)
        controller_pair.addWidget(self.controller_layout_view)
        controller_pair.setChildrenCollapsible(False)
        controller_pair.setStretchFactor(0, 1)
        controller_pair.setStretchFactor(1, 1)

        self._pair_splitters = [channel_pair, deck_pair, controller_pair]
        for splitter in self._pair_splitters:
            self._pair_ratio_by_id[id(splitter)] = 0.5
            splitter.splitterMoved.connect(lambda *_args, s=splitter: self._remember_pair_ratio(s))

        self.controller_image_view = ControllerImageView()
        self.controller_image_view.placeControlsRequested.connect(lambda name: self.open_geometry_editor(name))

        self.live_monitor_view = LiveMonitorView(on_event=self._on_live_midi_event)
        self.live_monitor_view.deckAlertChanged.connect(self._on_deck_alert)
        self.live_monitor_view.followRequested.connect(self.offer_deck_follow)
        self.live_monitor_view.machineAlertChanged.connect(self._on_deck_alert)
        self.live_monitor_view.manifest_provider = self._live_set_manifest
        self.live_monitor_view.active_scene_provider = lambda: self.preferences.active_sync_scene
        self.live_monitor_view.output_monitor_provider = lambda: self.preferences.record_software_output
        self.live_monitor_view.capture_system_log = self._layout_settings() is not None  # real app only
        self._auto_recording_done = False
        self._deck_alert_toast = None  # over every app while controllers differ (#550)
        self.live_monitor_view.syncRequested.connect(self._on_sync_controllers)
        self.live_monitor_view.batchStarted.connect(self._begin_live_batch)
        self.live_monitor_view.batchFinished.connect(self._end_live_batch)
        self._live_batch_views: list = []

        self.controller_setup_view = ControllerSetupView()
        self.controller_setup_view.set_default_file(self.preferences.controller_setup_default_file)
        self.controller_setup_view.controllerApplied.connect(self._on_controller_applied)
        self.controller_setup_view.openMappingRequested.connect(self._on_open_mapping_requested)
        self.controller_setup_view.syncSetSaveRequested.connect(self._on_sync_set_save_requested)

        self.midi_routing_view = MidiRoutingView()
        self.midi_routing_view.ensure_listening = self._ensure_learn_listening
        self.midi_routing_view.set_routing_enabled(self.preferences.routing_enabled)
        self.midi_routing_view.enableRoutingRequested.connect(self._turn_routing_on)
        self.midi_clock_view = MidiClockView(self.midi_routing_view.take_clock_panel())
        self.metronome_view = MetronomeView(
            all_rows_provider=self.controller_setup_view.session_rows,
            selected_rows_provider=self.controller_setup_view.selected_session_rows,
            session_name_provider=self.controller_setup_view.session_controller_name,
        )
        # Controller Emulator instances are dynamic (phase 2 of issue #9's
        # roadmap: several may be open at once, each bound to its own
        # controller) -- see _create_emulator_instance, not a fixed
        # single-instance tool dock like monitor/routing/clock/metronome.
        self._emulator_docks: dict[str, QDockWidget] = {}

        self.introduction_view = IntroductionView()
        self.live_monitor_view.portNamesChanged.connect(
            self.introduction_view.refresh_midi_availability
        )
        self.live_monitor_view.portNamesChanged.connect(self._on_midi_ports_changed)
        self.introduction_view.refresh_midi_availability(
            self.live_monitor_view.input_port_names()
        )
        self.introduction_view.drillDownRequested.connect(self._on_intro_drilldown_requested)
        self.introduction_view.toolRequested.connect(self._show_tool_dock)
        self.introduction_view.startupCheckRequested.connect(lambda: self.open_startup_check())

        # Music Library (issue #133/#132): a separate domain from mappings --
        # the DJ's own collection. Opens its index lazily on first show.
        self.music_library_view = MusicLibraryView()
        self.music_library_view.stemsPlayerRequested.connect(self.open_stems_player)
        # Preview volume / auto-advance persist only in the real app (#210).
        self.music_library_view.audio_preview.set_settings(self._layout_settings())

        # The Atelier (issue #413, step 4): a controller's LED state per sync
        # scene, designed on its photo and stored as that scene's sync set.
        self.atelier_view = AtelierView(
            sync_set_provider=lambda controller, scene: self.preferences.sync_set_for(controller, scene),
            scene_names_provider=lambda: scene_names(self.preferences.controller_sync_sets),
            active_scene_provider=lambda: self.preferences.active_sync_scene,
        )
        self.atelier_view.feature_card.roles_provider = self.function_roles
        self.atelier_view.saveRequested.connect(self._on_atelier_save_requested)
        self.atelier_view.ensure_listening = self._ensure_learn_listening
        self.atelier_view.sendRequested.connect(self._on_atelier_send_requested)
        self.atelier_view.sendAllRequested.connect(self._on_atelier_send_all_requested)
        self.atelier_view.softwareSendRequested.connect(self._on_atelier_software_send_requested)
        self.atelier_view.macro_panel.macrosSaved.connect(self._on_atelier_macros_saved)
        self.atelier_view.libraryChanged.connect(self._on_controller_library_changed)
        self.atelier_view.coloursRequested.connect(lambda name: self.open_colour_chart(name or None))
        # A colour picked in the Studio or the Designer lights the real pad and every virtual one.
        # Only the real app reaches real ports (tests and doc captures send nothing).
        self.pad_lighter = PadLighter(
            views=lambda: self._emulator_views(),
            ports=None if self._layout_settings() is not None else list,
        )
        self.atelier_view.light_pad = self.pad_lighter.light
        self.atelier_view.macro_panel.set_macros(self.macros)
        # Step 6: remaps go through the MIDI Routing tab's routes.
        self.atelier_view.route_labels_provider = self.midi_routing_view.route_labels
        self.atelier_view.route_transform_provider = self.midi_routing_view.route_transform
        self.atelier_view.routeTransformChanged.connect(self.midi_routing_view.set_route_transform)
        self.midi_routing_view.routesChanged.connect(self.atelier_view.refresh_routes)
        self.atelier_view.refresh_routes()

        # Dashboard · Controller (Setup, Images, Studio, By…) · Music: the
        # nested tabs keep the flat page indexes the window used before.
        self.left_tabs = NavTabs()
        controller_tabs = self.left_tabs.add_group(self.tr("Controller"))
        self.controller_hub_view = ControllerHubView(self._hub_cards, lambda: list(catalog.CONTROLLER_NAMES))
        self.controller_hub_view.actionRequested.connect(self._on_hub_action)
        self.controller_hub_view.workOnRequested.connect(lambda name: self.controller_selection.set_current(name, by_user=True))
        self._tab_indexes = {"intro": self.left_tabs.add_page("intro", self.introduction_view, self.tr("Dashboard"), component=machine.HOME)}
        # The group sits second, after the Dashboard.
        self.left_tabs.top.tabBar().moveTab(0, 1)
        self._tab_indexes["hub"] = self.left_tabs.add_page(
            "hub", self.controller_hub_view, self.tr("My controllers"), controller_tabs, component=machine.HUB
        )
        self._tab_indexes["setup"] = self.left_tabs.add_page(
            "setup", self.controller_setup_view, self.tr("Setup"), controller_tabs, component=machine.SETUP
        )
        self._tab_indexes["images"] = self.left_tabs.add_page(
            "images", self.controller_image_view, self.tr("Images"), controller_tabs, component=machine.IMAGES
        )
        self._tab_indexes["atelier"] = self.left_tabs.add_page(
            "atelier", self.atelier_view, self.tr("Studio"), controller_tabs, component=machine.STUDIO
        )
        # The Designer (WYSIWYG): draw a controller surface, a function per control.
        self.surface_designer = SurfaceDesigner()
        self.surface_designer.listen = self._ensure_learn_listening
        self.surface_designer.light_pad = self.pad_lighter.light
        self.surface_designer.try_press = self.try_pad_press
        self.surface_designer.sample_library = lambda: self.samples_view.library()
        self.surface_designer.sample_at = lambda path: self.samples_view.sample_at(path)
        self.surface_designer.loop_saved = lambda path: self.samples_view.add_file(path)
        self.surface_designer.loop_saved = lambda path: self.samples_view.add_file(path)
        self.surface_designer.audition_sample = lambda sample: self.samples_view.play_sample(sample)
        self.surface_designer.stop_audition = lambda: self.samples_view.stop_audition()
        self.surface_designer.open_samples = lambda: self.left_tabs.setCurrentIndex(self._tab_indexes["samples"])
        self.surface_designer.find_ring = self.find_ring_of
        self.surface_designer.output_device = lambda: self.preferences.sampler_output
        self.surface_designer.scene_names = lambda: scene_names(self.preferences.controller_sync_sets)
        self.surface_designer.fill_sound_scenes(self.preferences.active_sync_scene)
        self.surface_designer.output_channels = lambda: (  # real app only: tests open no sound system
            self.sampler_output.output_channels(self.preferences.sampler_output) if self._layout_settings() is not None else 2
        )
        # Sounds put on pads (sampler.py): played by the app, on the output chosen in Preferences.
        from djmidi.gui.sampler_output import SamplerOutput

        self.sampler_output = SamplerOutput(parent=self)
        self.sampler_output.set_device(self.preferences.sampler_output, self.preferences.sampler_first_channel)
        self.deck_follower = None  # the DDJ-XP2 following the XDJ-XZ's decks (Preferences, real app only)
        QTimer.singleShot(0, self.apply_deck_follow)
        self._pad_sound_map = None  # read again from the surfaces when they change
        self._step_press_map = None  # the samplers' pads (step_sampler), read again with it
        from djmidi.gui.step_sampler_runner import StepSamplerRunner

        self.step_sampler = StepSamplerRunner(
            self.sampler_output,
            self.pad_lighter,
            load=self._sampler_surfaces,
            tempo=self._sampler_tempo,
            parent=self,
        )
        self.surface_designer.set_step_sampler(self.step_sampler)
        self.sampler_output.sampler.tempo = lambda: self.step_sampler.beat()[0]  # an echo in beats follows it
        self._lit_sound_pads = {}  # feature id -> Feature of the pads lit for their sound
        self._pad_light_timer = QTimer(self)
        self._pad_light_timer.setSingleShot(True)
        self._pad_light_timer.setInterval(400)
        self._pad_light_timer.timeout.connect(self.light_sound_pads)
        self.surface_designer.surfaceChanged.connect(self._on_pad_sounds_changed)
        self.surface_designer.coloursRequested.connect(lambda name: self.open_colour_chart(name or None))
        self.surface_designer.playTogetherRequested.connect(self._on_play_surface_together)
        self._tab_indexes["designer"] = self.left_tabs.add_page(
            "designer", self.surface_designer, self.tr("Designer"), controller_tabs, component=machine.DESIGNER
        )
        by_tabs = self.left_tabs.add_group(self.tr("Mapping"), controller_tabs)
        self._tab_indexes["channel"] = self.left_tabs.add_page("channel", channel_pair, self.tr("By Channel"), by_tabs, component=machine.BY_CHANNEL)
        self._tab_indexes["deck"] = self.left_tabs.add_page("deck", deck_pair, self.tr("By Deck"), by_tabs, component=machine.BY_DECK)
        self._tab_indexes["controller"] = self.left_tabs.add_page(
            "controller", controller_pair, self.tr("By Controller"), by_tabs, component=machine.BY_CONTROLLER
        )
        for key, text in (
            ("hub", self.tr("Start here: each of your controllers and what is left to do for it.")),
            ("setup", self.tr("Buttons: teach the app what each button of your controller is.")),
            ("images", self.tr("Photo of your controller, lit live when you press a button.")),
            ("atelier", self.tr("Lights: design how your controller lights up, in scenes.")),
            ("designer", self.tr("Pads and sounds: draw a surface, give pads a function or your own sound.")),
            ("channel", self.tr("The mapping file, control by control, grouped by MIDI channel.")),
            ("deck", self.tr("The mapping file grouped by deck: what each deck's controls do.")),
            ("controller", self.tr("The mapping file grouped by the physical control of your controller.")),
        ):
            self.left_tabs.set_page_tooltip(key, text)
        self._setup_controller_selection(controller_tabs)
        music_tabs = self.left_tabs.add_group(self.tr("Music"))
        self._tab_indexes["library"] = self.left_tabs.add_page("library", self.music_library_view, self.tr("Tracks"), music_tabs, component=machine.TRACKS)
        self.samples_view = SamplesView(
            lambda: self.music_library_view.ensure_open(), sampler_output=lambda: self.sampler_output
        )
        self._tab_indexes["samples"] = self.left_tabs.add_page("samples", self.samples_view, self.tr("Samples"), music_tabs, component=machine.SAMPLES)
        self.left_tabs.set_page_tooltip("library", self.tr("Your tracks: scan, tags, keys, playlists and set preparation."))
        self.left_tabs.set_page_tooltip(
            "samples", self.tr("Short sounds for your pads: find them by type, tag or key, listen, drag onto a pad.")
        )
        # Mix Together gets its own tab; its content (sound devices, sockets) is built on first visit.
        self._remote_mix_page = QWidget()
        QVBoxLayout(self._remote_mix_page).setContentsMargins(0, 0, 0, 0)
        self._tab_indexes["mix"] = self.left_tabs.add_page("mix", self._remote_mix_page, self.tr("Mix Together"), component=machine.MIX)
        self.left_tabs.currentChanged.connect(self._on_tab_for_remote_mix)
        self.left_tabs.set_sections(["dashboard", "controller", "music", "mix"])
        self.left_tabs.setCurrentIndex(self._tab_indexes["intro"])
        self.edit_panel = EditPanel(
            self.undo_stack,
            self._on_command_applied,
            self._on_group_edit_applied,
            config_provider=lambda: self.config,
            ensure_listening=self._ensure_learn_listening,
            on_layers_changed=self._on_layers_changed,
        )

        self.issues_table = QTableWidget(0, 3)
        self.issues_table.setHorizontalHeaderLabels([self.tr("Severity"), self.tr("Message"), self.tr("Location")])
        self.issues_table.horizontalHeader().setStretchLastSection(True)
        self.issues_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        # The validation area: the issue table under a strip with the two
        # checks (issue #254 added "Ready for live", a pre-gig report).
        self.validate_button = QPushButton(self.tr("Validate"))
        self.validate_button.setToolTip(self.tr("Check the mapping's structure and conflicts (Edit → Validate)."))
        self.validate_button.clicked.connect(self._on_validate)
        self.live_ready_button = QPushButton(self.tr("Ready for live…"))
        self.live_ready_button.setToolTip(
            self.tr("Before a gig: missing Play/Cue/Sync/Load per deck, conflicts, buttons without LED feedback.")
        )
        self.live_ready_button.clicked.connect(self._on_live_ready_check)
        validation_bar = QHBoxLayout()
        validation_bar.setContentsMargins(0, 0, 0, 0)
        validation_bar.addWidget(self.validate_button)
        validation_bar.addWidget(self.live_ready_button)
        validation_bar.addStretch(1)
        self._validation_area = QWidget()
        validation_layout = QVBoxLayout(self._validation_area)
        validation_layout.setContentsMargins(0, 0, 0, 0)
        validation_layout.addLayout(validation_bar)
        validation_layout.addWidget(self.issues_table, 1)
        self._live_ready_dialog: LiveReadyDialog | None = None

        # Reverse search (issue #185): "which control triggers function X?".
        # Lives in the editing column so it's there on all three mapping tabs
        # without adding a field to each one.
        self.function_search_view = FunctionSearchView()
        self.function_search_view.resultSelected.connect(self._on_function_result_selected)

        # The edit panel's real minimum height (~850 px) exceeds what this
        # column gets at the default 1100x700, so it scrolls instead of
        # overlapping its own group boxes (issue #19's rule) -- more so now
        # that Find function shares the column.
        self._edit_panel_scroll = AutoSizeScrollArea()
        self._edit_panel_scroll.setWidgetResizable(True)
        self._edit_panel_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._edit_panel_scroll.setWidget(self.edit_panel)

        self._right_splitter = QSplitter(Qt.Orientation.Vertical)
        self._right_splitter.addWidget(self.function_search_view)
        self._right_splitter.addWidget(self._edit_panel_scroll)
        self._right_splitter.addWidget(self._validation_area)
        self._right_splitter.setStretchFactor(0, 0)
        self._right_splitter.setStretchFactor(1, 2)
        self._right_splitter.setStretchFactor(2, 1)
        # Search a short strip, the edit panel most of the column, the issue
        # table a strip (Qt rescales these to the real height).
        self._right_splitter.setSizes([150, 600, 150])

        # The edit / validation column only makes sense on the tree tabs; on
        # Dashboard / Controller Setup / Controller Images there is no node to
        # edit, so hide it there and give those tabs the full width.
        self._editing_tab_indexes = {
            self._tab_indexes[key] for key in ("channel", "deck", "controller")
        }
        self.left_tabs.currentChanged.connect(self._on_left_tab_changed)

        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_splitter.addWidget(self.left_tabs)
        main_splitter.addWidget(self._right_splitter)
        main_splitter.setStretchFactor(0, 1)
        main_splitter.setStretchFactor(1, 1)
        self.setCentralWidget(main_splitter)
        self._on_left_tab_changed(self.left_tabs.currentIndex())
        main_splitter.setAutoFillBackground(True)
        self._tool_docks = self._create_tool_docks()

        settings = self._layout_settings()
        self._recent_mappings: list[str] = (
            [str(entry) for entry in (settings.value(_RECENT_SETTINGS_KEY, [], type=list) or [])]
            if settings is not None
            else []
        )
        self._build_menu()
        self.apply_expert_mode()
        self.introduction_view.fileActionRequested.connect(self._on_dashboard_file_action)
        self.introduction_view.expertModeRequested.connect(self.set_expert_mode)
        self.introduction_view.setupActionRequested.connect(self._on_startup_action)
        self.introduction_view.mappingOpenRequested.connect(
            lambda path, software_id: (
                self._load_mapping_from_path(Path(path), software_id=software_id),
                self.update_setup_summary(),
            )
        )
        self._refresh_file_actions()
        self._layer_map_dialog: LayerMapDialog | None = None
        self.helpful_notes_dialog = HelpfulNotesDialog(self)
        self.helpful_notes_dialog.closedPersistently.connect(self._persist_helpful_notes_closed)
        self.helpful_notes_dialog.closedForSession.connect(self._allow_helpful_notes_next_start)
        self._restore_user_layout()
        name_icon_buttons(self)
        self.controller_setup_view.draftFileChanged.connect(self._remember_draft)
        self._prepare_reopen_last_files()
        if self._layout_settings() is not None:
            # Real app only, like reopening files: tests never touch MIDI here.
            QTimer.singleShot(_STARTUP_SYNC_DELAY_MS, self._start_controller_sync)
            # Controller-triggered macros (issue #252) need the inputs open.
            QTimer.singleShot(0, self._ensure_macro_triggers_listening)
            QTimer.singleShot(_STARTUP_LIBRARY_SUGGEST_DELAY_MS, self._suggest_library_profiles)
            # The Music tab notices played tracks outside its folders by itself.
            QTimer.singleShot(_STARTUP_HISTORY_CHECK_DELAY_MS, self._check_played_folders)
        self._update_checker = UpdateChecker(self)
        self._update_checker.finished.connect(self._on_update_check_finished)
        self.whats_new_dialog_factory = WhatsNewDialog
        self._update_label = QLabel()
        self._update_label.setTextFormat(Qt.TextFormat.RichText)
        self._update_label.setOpenExternalLinks(True)
        self._update_label.hide()
        self.statusBar().addPermanentWidget(self._update_label)
        if self._layout_settings() is not None and self.preferences.check_for_updates:
            # Real app only, like Sync at launch: tests never touch the network.
            QTimer.singleShot(_STARTUP_UPDATE_CHECK_DELAY_MS, self._check_for_updates_at_startup)
        QTimer.singleShot(0, self._initialize_pair_splitters)
        QTimer.singleShot(0, self._show_startup_dialog)
        self.introduction_view.set_loaded_config_info(None)

    @staticmethod
    def _layout_settings() -> QSettings | None:
        """Return persistent window settings only for the real application.

        Tests and documentation capture helpers construct windows directly;
        avoiding persistence there keeps those isolated from a user's saved
        desktop arrangement.
        """
        if QCoreApplication.applicationName() != "DJ MIDI Studio":
            return None
        return QSettings("DJ MIDI Studio", "DJ MIDI Studio")

    # Preferred first-run size; scaled down to fit smaller screens.
    _PREFERRED_WINDOW_SIZE = QSize(1280, 820)
    _MIN_DEFAULT_WINDOW_SIZE = QSize(1100, 720)

    def _default_window_size(self) -> QSize:
        """First-run window size, derived from the available screen area.

        The old hardcoded ``1100x700`` clipped panels in both dimensions on
        macOS (issue #19). Use a larger preferred size, but never exceed the
        usable screen so the title bar and edges stay reachable; on a genuinely
        small display fall back to the minimum sensible default.
        """
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return QSize(self._PREFERRED_WINDOW_SIZE)
        available = screen.availableGeometry()
        width = min(self._PREFERRED_WINDOW_SIZE.width(), int(available.width() * 0.92))
        height = min(self._PREFERRED_WINDOW_SIZE.height(), int(available.height() * 0.90))
        return QSize(
            max(self._MIN_DEFAULT_WINDOW_SIZE.width(), width),
            max(self._MIN_DEFAULT_WINDOW_SIZE.height(), height),
        )

    def _center_on_screen(self) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        # Never let the top of the frame slide under the menu bar / off screen.
        frame.moveTop(max(available.top(), frame.top()))
        frame.moveLeft(max(available.left(), frame.left()))
        self.move(frame.topLeft())

    def _restore_user_layout(self) -> None:
        settings = self._layout_settings()
        if settings is None:
            self._center_on_screen()
            return
        geometry = settings.value("window/geometry")
        state = settings.value("window/state")
        self._restore_emulator_instances(settings)
        if geometry:
            self.restoreGeometry(geometry)
        else:
            self._center_on_screen()
        if state:
            self.restoreState(state, 1)
        if settings.value("view/show_all_controllers", False, type=bool):
            # setChecked fires _on_show_all_controllers_toggled, which flips the
            # flag, re-applies the registry filter, and refreshes the combos.
            self._show_all_controllers_action.setChecked(True)
        self.midi_routing_view.restore_state(settings)
        self.metronome_view.restore_state(settings)

    def changeEvent(self, event: QEvent) -> None:
        """Refresh the backing store after native macOS window transitions."""
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            QTimer.singleShot(0, self._refresh_window_surface)

    def _refresh_window_surface(self) -> None:
        """Repaint the window after macOS has finished a native transition."""
        if self.isWindow() and not self.isVisible():
            return
        widgets = [self, self.centralWidget(), *self._tool_docks.values()]
        for widget in widgets:
            if widget is not None:
                widget.setUpdatesEnabled(False)
                widget.setUpdatesEnabled(True)
                widget.update()
        self.repaint()

    def _on_midi_ports_changed(self, port_names: list[str]) -> None:
        """Apply a high-confidence controller plugin suggestion to all views."""
        signature = tuple(sorted(port_names))
        if signature == self._last_controller_detection:
            return
        self._last_controller_detection = signature
        detection = detect_controller_ports(port_names, translate=_detection_translate)
        best = detection.best
        if best is None:
            return
        if detection.needs_confirmation and self.preferences.detection_policy == "ask":
            # Asked without blocking: this can fire while the window is still
            # being built, and a modal question there held back everything
            # after it (a live set recording started at launch waited 21 min).
            previous = self._detection_question
            if previous is not None:
                previous.close()
            box = QMessageBox(
                QMessageBox.Icon.Question,
                self.tr("MIDI controller detected"),
                self.tr("Enable '{name}'?\n{score}% confidence — {reason}").format(
                    name=best.name, score=best.score, reason=best.reasons[0]
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                self,
            )
            box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            name, score, reason = best.name, best.score, best.reasons[0]

            def answered(result: int) -> None:
                self._detection_question = None
                if result == QMessageBox.StandardButton.Yes:
                    self._apply_detected_controller(name, score, reason)

            box.finished.connect(answered)
            self._detection_question = box
            box.open()
            return
        elif detection.needs_confirmation:
            self.statusBar().showMessage(
                self.tr("Detected controller suggestion: {name} ({score}% confidence).").format(
                    name=best.name, score=best.score
                )
            )
            return
        self._apply_detected_controller(best.name, best.score, best.reasons[0])

    def _setup_controller_selection(self, controller_tabs: QTabWidget) -> None:
        """One "working on" controller for the whole Controller tab (`gui/current_controller.py`): a bar
        in the corner of its tabs; Images, Studio, Designer, Mapping and the Dashboard follow it."""
        from djmidi.gui.current_controller import ControllerBar, ControllerSelection

        self.controller_selection = ControllerSelection(self._selectable_controllers, self._plugged_controllers)
        settings = self._layout_settings()
        if settings is not None:
            saved = str(settings.value("ui/current_controller", "") or "")
            if saved in self.controller_selection.names():
                self.controller_selection.current = saved
                if settings.value("ui/current_controller_mine", False, type=bool):
                    self._remembered_controller = saved
        self.controller_bar = ControllerBar(self.controller_selection)
        controller_tabs.setCornerWidget(self.controller_bar, Qt.Corner.TopRightCorner)
        self.controller_selection.changed.connect(self._follow_controller)
        self.controller_hub_view.set_current(self._hub_controller(self.controller_selection.current))
        self.controller_image_view.controllerChanged.connect(self.controller_selection.set_current)
        self.atelier_view.controller_combo.currentTextChanged.connect(self.controller_selection.set_current)
        self.controller_image_view.set_picker_visible(False)
        self.atelier_view.set_picker_visible(False)
        for view in (self.layout_view, self.deck_layout_view, self.controller_layout_view):
            view.set_picker_visible(False)
        self.atelier_view.set_scene_picker_visible(False)
        self.refresh_controller_selection()

    def _hub_cards(self, shown: set[str]) -> list:
        """My controllers: what stands done and left for each (`controller_hub.build_cards`)."""
        from djmidi import controller_hub, step_sampler
        from djmidi.atelier import surface as surface_model

        controllers_dir = user_paths.controllers_dir()
        with_scene = {sync_set.controller for sync_set in self.preferences.active_sync_sets()}
        scene = self.preferences.active_sync_scene
        surfaces: dict[str, controller_hub.SurfaceInfo] = {}
        for drawn in surface_model.load_all(self.surface_designer.directory()):
            if drawn.controller:
                before = surfaces.get(drawn.controller, controller_hub.SurfaceInfo())
                sounds = sum(1 for control in drawn.controls if control.sound is not None)
                pressed = sum(1 for control in drawn.controls if control.lit and control.pressed_colour)
                samplers = [panel for panel in drawn.panels if panel.sampler is not None]
                lanes = sum(
                    1 for panel in samplers for lane in step_sampler.lanes(drawn, panel) if lane.sound is not None
                )
                surfaces[drawn.controller] = controller_hub.SurfaceInfo(
                    before.surfaces + 1, before.sounds + sounds, before.pressed + pressed,
                    before.samplers + len(samplers), before.sampler_sounds + lanes,
                )
        files = self._serato_mapping_files()
        return controller_hub.build_cards(
            list(catalog.CONTROLLER_NAMES),
            self._plugged_controllers(),
            shown=shown,
            has_captures=lambda controller: captures_file(controller, controllers_dir).exists(),
            has_leds=lambda controller: led_file(controller, controllers_dir).exists(),
            scene_of=lambda controller: scene if controller in with_scene else None,
            surface_of=lambda controller: surfaces.get(controller, controller_hub.SurfaceInfo()),
            mapping_files=lambda controller: startup_check.serato_files_for(controller, files),
            light_coverage=lambda controller: light_atlas.coverage(controller, controllers_dir),
            has_pads=_has_pads,
        )

    def _on_hub_action(self, controller: str, action: str) -> None:
        """A button of a My controllers card: the tool opens already set on that controller."""
        from djmidi import controller_hub

        self.controller_selection.set_current(controller, by_user=True)
        if action == controller_hub.OPEN_SAMPLER:
            self.left_tabs.setCurrentIndex(self._tab_indexes["designer"])
            self.surface_designer.open_sampler(controller)
            return
        if action == controller_hub.MAPPING:
            self.left_tabs.setCurrentIndex(self._tab_indexes["controller"])
            return
        step = {
            controller_hub.CHECK: startup_check.CHECK,
            controller_hub.FIND_LIGHTS: startup_check.LEDS,
            controller_hub.SCENE: startup_check.SCENE,
            controller_hub.SOUNDS: startup_check.SOUNDS,
        }.get(action)
        if step is not None:
            self._on_startup_action(StartupItem(f"hub:{controller}:{action}", controller, startup_check.TODO, "hub", step, controller))

    def _selectable_controllers(self) -> list[str]:
        mine = self._my_controllers()  # Simple mode: only the DJ's own; empty = all
        return [name for name in catalog.CONTROLLER_NAMES if not mine or name in mine]

    def _plugged_controllers(self) -> list[str]:
        return [match.controller.name for port in list_input_ports() for match in catalog.detect_controller(port)]

    def refresh_controller_selection(self) -> None:
        """Picks the plugged controller when the DJ has not chosen one; redraws the bar."""
        self.controller_selection.refresh()
        self.controller_bar.sync()
        # The same controller plugged in now: it becomes the DJ's (no `changed` signal for it).
        self.controller_hub_view.set_current(self._hub_controller(self.controller_selection.current))

    _remembered_controller = ""  # the DJ's controller of a previous session (plugged in or picked then)

    def _hub_controller(self, name: str) -> str:
        """`name` when it is the DJ's controller (picked, plugged in, or so last time), else "": with nothing
        plugged in and nothing picked, Working on falls back to the first model of the catalog, and My
        controllers must not show that model's to-do list as if the DJ owned it."""
        selection = self.controller_selection
        if selection.chosen or name in selection.plugged() or name == self._remembered_controller:
            return name
        return ""

    def _follow_controller(self, name: str) -> None:
        """Every tool of the Controller tab shows `name`."""
        for view in (
            self.layout_view,
            self.deck_layout_view,
            self.controller_layout_view,
            self.controller_image_view,
            self.introduction_view,
        ):
            view.set_controller(name)
        if self.atelier_view.controller_combo.currentText() != name:
            self.atelier_view.controller_combo.setCurrentText(name)
        self.surface_designer.show_controller(name)
        mine = self._hub_controller(name)
        self.controller_hub_view.set_current(mine)
        settings = self._layout_settings()
        if settings is not None:
            settings.setValue("ui/current_controller", name)
            settings.setValue("ui/current_controller_mine", bool(mine))
        if mine:
            self._remembered_controller = mine

    def _apply_detected_controller(self, name: str, score: int, reason: str) -> None:
        selected = (
            self.layout_view.set_controller(name)
            and self.deck_layout_view.set_controller(name)
            and self.controller_layout_view.set_controller(name)
            and self.controller_image_view.set_controller(name)
            and self.introduction_view.set_controller(name)
        )
        if selected:
            self.statusBar().showMessage(
                self.tr("Controller enabled: {name} ({score}% — {reason})").format(name=name, score=score, reason=reason)
            )

    def _initialize_pair_splitters(self) -> None:
        for splitter in self._pair_splitters:
            self._set_pair_ratio(splitter, 0.5)

    def _remember_pair_ratio(self, splitter: QSplitter) -> None:
        sizes = splitter.sizes()
        if len(sizes) < 2:
            return
        total = sizes[0] + sizes[1]
        if total <= 0:
            return
        ratio = sizes[0] / total
        # Keep both panes visible even after repeated window resizes.
        self._pair_ratio_by_id[id(splitter)] = min(max(ratio, 0.1), 0.9)

    def _set_pair_ratio(self, splitter: QSplitter, ratio: float) -> None:
        sizes = splitter.sizes()
        total = sum(sizes)
        if total <= 0:
            total = splitter.height()
        if total <= 0:
            return
        top = max(1, int(total * ratio))
        bottom = max(1, total - top)
        splitter.setSizes([top, bottom])

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        for splitter in self._pair_splitters:
            ratio = self._pair_ratio_by_id.get(id(splitter), 0.5)
            self._set_pair_ratio(splitter, ratio)

    def _build_menu(self) -> None:
        # On macOS, Qt moves the menu bar into the system-wide bar at the top of
        # the screen by default, which is easy to miss; keep it in-window instead.
        self.menuBar().setNativeMenuBar(False)
        # Organized by object (issue #175): the DJ software mapping first,
        # then the controller profile being built, then imports/exports that
        # used to live only behind buttons in their tabs.
        file_menu = self.menuBar().addMenu(self.tr("&File"))
        # Simple mode (the default) hides these; Expert mode shows them. Kept
        # as QAction references, never matched on their (translated) text.
        self._expert_items: list[QAction] = []

        open_action = QAction(self.tr("&Open Mapping…"), self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self._on_open)
        file_menu.addAction(open_action)
        self._recent_menu = file_menu.addMenu(self.tr("Open &Recent Mapping"))

        save_action = QAction(self.tr("&Save Mapping"), self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self._on_save)
        file_menu.addAction(save_action)

        save_as_action = QAction(self.tr("Save Mapping &As…"), self)
        save_as_action.triggered.connect(self._on_save_as)
        file_menu.addAction(save_as_action)

        self._rollback_action = QAction(self.tr("Restore &Previous Version…"), self)
        self._rollback_action.setToolTip(self.tr("Replace the mapping with the version saved before its last save."))
        self._rollback_action.setEnabled(False)
        self._rollback_action.triggered.connect(self._on_rollback_last_save)
        file_menu.addAction(self._rollback_action)

        # Issue #189: what changed, trigger by trigger, instead of a raw XML diff.
        self._compare_action = QAction(self.tr("Co&mpare Mapping With…"), self)
        self._expert_items.append(self._compare_action)
        self._compare_action.setToolTip(self.tr("List what another mapping file does differently from the one open."))
        self._compare_action.setEnabled(False)
        self._compare_action.triggered.connect(self._on_compare_with_file)
        file_menu.addAction(self._compare_action)
        self._compare_backup_action = QAction(self.tr("Compare With Previous &Version"), self)
        self._expert_items.append(self._compare_backup_action)
        self._compare_backup_action.setToolTip(self.tr("List what changed since the version saved before the last save."))
        self._compare_backup_action.setEnabled(False)
        self._compare_backup_action.triggered.connect(self._on_compare_with_backup)
        file_menu.addAction(self._compare_backup_action)

        self._save_snapshot_action = QAction(self.tr("Save S&napshot…"), self)
        self._expert_items.append(self._save_snapshot_action)
        self._save_snapshot_action.setToolTip(self.tr("Keep the mapping as it is now under a name, to compare or restore later."))
        self._save_snapshot_action.setEnabled(False)
        self._save_snapshot_action.triggered.connect(lambda _checked=False: self.save_snapshot())
        file_menu.addAction(self._save_snapshot_action)
        self._snapshots_action = QAction(self.tr("Snapshots…"), self)
        self._expert_items.append(self._snapshots_action)
        self._snapshots_action.setToolTip(self.tr("Compare, restore or delete this mapping's snapshots."))
        self._snapshots_action.setEnabled(False)
        self._snapshots_action.triggered.connect(lambda _checked=False: self.open_snapshots())
        file_menu.addAction(self._snapshots_action)

        reveal_label = (
            self.tr("Show Mapping in Finder") if sys.platform == "darwin" else self.tr("Show Mapping in File Manager")
        )
        self._reveal_action = QAction(reveal_label, self)
        self._reveal_action.setEnabled(False)
        self._reveal_action.triggered.connect(self._on_reveal_mapping)
        file_menu.addAction(self._reveal_action)

        file_menu.addSeparator()
        profile_menu = file_menu.addMenu(self.tr("&Controller Profile"))
        setup = self.controller_setup_view
        for label, handler in (
            (self.tr("New Draft"), setup._on_new_session_clicked),
            (self.tr("Open Draft…"), setup._on_load_session_clicked),
            (self.tr("Save Draft…"), setup._on_save_session_clicked),
            (self.tr("Learn Triggers from a Mapping…"), setup._on_import_xml_clicked),
            (self.tr("Install Profile"), setup._on_apply_clicked),
        ):
            action = QAction(label, self)
            action.triggered.connect(lambda _checked=False, h=handler: self._run_in_tab("setup", h))
            profile_menu.addAction(action)
            self._expert_items.append(action)  # drafts: building a profile by hand
        check_action = QAction(self.tr("Verify Profile with the Controller…"), self)
        check_action.triggered.connect(lambda: self.open_profile_check())
        profile_menu.addAction(check_action)
        place_action = QAction(self.tr("Place Controls on a Picture…"), self)
        self._expert_items.append(place_action)
        place_action.triggered.connect(lambda: self.open_geometry_editor())
        profile_menu.addAction(place_action)
        library_action = QAction(self.tr("Install from Library…"), self)
        self._expert_items.append(library_action)
        library_action.triggered.connect(lambda: self.open_profile_library())
        profile_menu.addAction(library_action)
        installed_action = QAction(self.tr("Show Installed Profiles"), self)
        self._expert_items.append(installed_action)
        installed_action.triggered.connect(self._on_reveal_installed_profiles)
        profile_menu.addAction(installed_action)

        library = self.music_library_view
        import_menu = file_menu.addMenu(self.tr("&Import"))
        for label, handler in (
            (self.tr("Serato Crates into the Music Library…"), library._on_import_serato_clicked),
            (self.tr("Traktor Playlists into the Music Library…"), library._on_import_traktor_clicked),
            (self.tr("Rekordbox USB Export into the Music Library…"), library._on_import_rekordbox_clicked),
        ):
            action = QAction(label, self)
            action.triggered.connect(lambda _checked=False, h=handler: self._run_in_tab("library", h))
            import_menu.addAction(action)
        export_menu = file_menu.addMenu(self.tr("&Export"))
        for label, handler in (
            (self.tr("Selected Playlist as a Serato Crate…"), library._on_export_serato_clicked),
            (self.tr("Selected Playlist as a Traktor Playlist…"), library._on_export_traktor_clicked),
        ):
            action = QAction(label, self)
            action.triggered.connect(lambda _checked=False, h=handler: self._run_in_tab("library", h))
            export_menu.addAction(action)
        log_action = QAction(self.tr("Live Monitor Log…"), self)
        self._expert_items.append(log_action)
        log_action.triggered.connect(self.live_monitor_view._save_log)
        export_menu.addAction(log_action)
        export_menu.addSeparator()
        self._cheat_sheet_action = QAction(self.tr("Cheat Sheet (PDF)…"), self)
        self._cheat_sheet_action.setToolTip(
            self.tr("Print each controller's photo with the function the loaded mapping binds to every control")
        )
        self._cheat_sheet_action.setEnabled(False)
        self._cheat_sheet_action.triggered.connect(lambda _checked=False: self._on_export_cheat_sheet())
        export_menu.addAction(self._cheat_sheet_action)
        self._cheat_sheet_web_action = QAction(self.tr("Cheat Sheet (Web Page)…"), self)
        self._cheat_sheet_web_action.setToolTip(
            self.tr("One offline web page to open on a phone or tablet: tap a control to see its functions")
        )
        self._cheat_sheet_web_action.setEnabled(False)
        self._cheat_sheet_web_action.triggered.connect(lambda _checked=False: self._on_export_cheat_sheet(web=True))
        export_menu.addAction(self._cheat_sheet_web_action)
        mixxx_export_action = QAction(self.tr("Mixxx Mapping from Profile…"), self)
        self._expert_items.append(mixxx_export_action)
        mixxx_export_action.setToolTip(self.tr("Write a Mixxx mapping for a controller profile, a function per button"))
        mixxx_export_action.triggered.connect(lambda _checked=False: self.open_mixxx_export())
        export_menu.addAction(mixxx_export_action)

        file_menu.addSeparator()
        backup_action = QAction(self.tr("&Back Up Workspace…"), self)
        backup_action.setToolTip(self.tr("Save your profiles, sync sets, drafts, preferences (and optionally the library index) in one zip."))
        backup_action.triggered.connect(self._on_backup_workspace)
        file_menu.addAction(backup_action)
        restore_action = QAction(self.tr("Restore &Workspace…"), self)
        restore_action.setToolTip(self.tr("Restore a workspace backup, after confirming what it overwrites."))
        restore_action.triggered.connect(self._on_restore_workspace)
        file_menu.addAction(restore_action)
        self._rebuild_recent_menu()

        edit_menu = self.menuBar().addMenu(self.tr("&Edit"))

        undo_action = self.undo_stack.createUndoAction(self, self.tr("&Undo"))
        undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        edit_menu.addAction(undo_action)

        redo_action = self.undo_stack.createRedoAction(self, self.tr("&Redo"))
        redo_action.setShortcut(QKeySequence.StandardKey.Redo)
        edit_menu.addAction(redo_action)

        edit_menu.addSeparator()

        validate_action = QAction(self.tr("&Validate"), self)
        validate_action.triggered.connect(self._on_validate)
        edit_menu.addAction(validate_action)

        self._deck_copy_action = QAction(self.tr("Copy &Deck Mappings…"), self)
        self._expert_items.append(self._deck_copy_action)
        self._deck_copy_action.setStatusTip(self.tr("Copy one deck's mappings onto another deck."))
        self._deck_copy_action.triggered.connect(lambda _checked=False: self.open_deck_copy())
        edit_menu.addAction(self._deck_copy_action)

        live_ready_action = QAction(self.tr("Ready for &Live…"), self)
        live_ready_action.setStatusTip(self.tr("Check the mapping before a gig (read-only)."))
        live_ready_action.triggered.connect(self._on_live_ready_check)
        edit_menu.addAction(live_ready_action)

        # No View menu: the Live Dashboard and Stage Mode are buttons of the top bar (beside ● Rec and
        # ⟳ Sync); the expert view switches sit in Tools.
        tools_menu = self.menuBar().addMenu(self.tr("&Tools"))
        # Simple mode keeps the search, the Live Monitor and the emulator here; the rest is Expert.
        # Issue #222: one keyboard search over everything below. Ctrl maps to
        # Cmd on macOS; application-wide so it also works from a floating dock.
        self._command_palette_action = QAction(self.tr("Command Palette…"), self)
        self._command_palette_action.setShortcut(QKeySequence("Ctrl+K"))
        self._command_palette_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        self._command_palette_action.setToolTip(self.tr("Search every action, tab, mapping function and library track"))
        self._command_palette_action.triggered.connect(lambda _checked=False: self.open_command_palette())
        tools_menu.addAction(self._command_palette_action)
        self.addAction(self._command_palette_action)  # Ctrl+K even when Tools is hidden (Simple mode)
        tools_menu.addSeparator()
        # The whole rig at a glance while playing: master, machines, clocks, catch-up buttons.
        self._live_dashboard_action = QAction(self.tr("Live Dashboard…"), self)
        self._live_dashboard_action.setShortcut(QKeySequence("Ctrl+Shift+L"))
        self._live_dashboard_action.setToolTip(
            self.tr("Who is master, whether every machine follows its tempo and beat, with catch-up buttons")
        )
        self._live_dashboard_action.triggered.connect(lambda _checked=False: self.open_live_dashboard())
        self.addAction(self._live_dashboard_action)  # its shortcut works from the top-bar button's window
        self._helpful_notes_action = QAction(self.tr("Helpful Notes…"), self)
        self._helpful_notes_action.triggered.connect(self._show_helpful_notes)
        for key in ("monitor", "routing", "clock", "metronome"):
            dock = self._tool_docks[key]
            tools_menu.addAction(dock.toggleViewAction())
            if key != "monitor":
                self._expert_items.append(dock.toggleViewAction())
        self._new_emulator_action = QAction(self.tr("New Controller Emulator…"), self)
        self._new_emulator_action.setToolTip(
            self.tr(
                "Open another Controller Emulator window -- several may be open at "
                "once, each bound to its own controller"
            )
        )
        self._new_emulator_action.triggered.connect(lambda: self._create_emulator_instance())
        tools_menu.addAction(self._new_emulator_action)
        # the looks, found from the menu and the command palette too, not only in Preferences
        self._looks_action = QAction(self.tr("Looks…"), self)
        self._looks_action.setToolTip(
            self.tr("How the live tools and your drawn controllers look: every look as a picture, click one")
        )
        self._looks_action.triggered.connect(lambda _checked=False: self.open_looks())
        tools_menu.addAction(self._looks_action)
        self._expert_items.append(self._looks_action)  # Simple mode: right-click on a machine, Preferences
        tools_menu.addSeparator()
        self._stems_player_action = QAction(self.tr("Stems Player…"), self)
        self._stems_player_action.setToolTip(
            self.tr("Plays a split track's vocals, drums, bass and melody here, one button to mute each")
        )
        self._stems_player_action.triggered.connect(lambda _checked=False: self.open_stems_player())
        tools_menu.addAction(self._stems_player_action)
        self._expert_items.append(self._stems_player_action)  # Simple mode: from Split into stems
        self._remote_mix_action = QAction(self.tr("Mix Together…"), self)
        self._remote_mix_action.setToolTip(
            self.tr("Mix with a DJ in another place: test the line, then share one tempo through Ableton Link")
        )
        self._remote_mix_action.triggered.connect(self._on_remote_mix_test)
        tools_menu.addAction(self._remote_mix_action)
        self._expert_items.append(self._remote_mix_action)  # Simple mode: the Mix Together tab
        self._layer_map_action = QAction(self.tr("Layer Map…"), self)
        self._layer_map_action.setToolTip(
            self.tr(
                "What each control of a controller does in every layer (normal, SHIFT, "
                "pad modes), with the free combinations highlighted"
            )
        )
        self._layer_map_action.setEnabled(False)
        self._layer_map_action.triggered.connect(lambda _checked=False: self._on_show_layer_map())
        tools_menu.addAction(self._layer_map_action)
        self._expert_items.append(self._layer_map_action)
        self._show_all_controllers_action = QAction(self.tr("Show all controllers"), self, checkable=True)
        self._expert_items.append(self._show_all_controllers_action)
        self._show_all_controllers_action.setChecked(self._show_all_controllers)
        self._show_all_controllers_action.setToolTip(
            self.tr("Ignore the per-controller Preferences enablement and list every registered controller")
        )
        self._show_all_controllers_action.toggled.connect(self._on_show_all_controllers_toggled)
        tools_menu.addSeparator()
        tools_menu.addAction(self._show_all_controllers_action)
        self._performance_mode_action = QAction(self.tr("Performance Mode"), self, checkable=True)
        self._expert_items.append(self._performance_mode_action)
        self._performance_mode_action.setToolTip(
            self.tr(
                "Hide the mapping tree and enlarge the schematic layout for on-stage use "
                "(session-only, not remembered across restarts)"
            )
        )
        self._performance_mode_action.toggled.connect(self._on_performance_mode_toggled)
        tools_menu.addAction(self._performance_mode_action)
        self._stage_mode_action = QAction(self.tr("Stage Mode"), self, checkable=True)
        self._stage_mode_action.setShortcut(QKeySequence("Ctrl+Shift+F"))
        self._stage_mode_action.setToolTip(
            self.tr(
                "Full-screen, high-contrast Controller Emulator and compact Live Monitor "
                "for on-stage use -- Esc to exit (session-only, not remembered across restarts)"
            )
        )
        self._stage_mode_action.toggled.connect(self._on_stage_mode_toggled)
        self.addAction(self._stage_mode_action)  # Ctrl+Shift+F; the top bar holds its button

        # MIDI macros (issue #228): one entry per macro, each with its own
        # shortcut, rebuilt by _rebuild_macro_menu whenever the list changes.
        self._macro_menu = self.menuBar().addMenu(self.tr("&Macros"))
        self._macro_actions: list[QAction] = []
        self._rebuild_macro_menu()
        self._build_tests_menu()

        # Preferences moved out of the menu bar (issue #137) into an
        # always-visible corner icon instead of a menu someone has to open
        # first to discover it. Kept as an instance attribute -- unlike
        # addWidget() on a layout, setCornerWidget() doesn't reliably keep
        # PySide6's Python-side wrapper alive on its own, so a purely local
        # variable here gets garbage-collected out from under the C++ widget.
        self._preferences_button = QPushButton("⚙")
        self._preferences_button.setFixedSize(28, 28)
        self._preferences_button.setProperty("compact", True)
        self._preferences_button.setToolTip(self.tr("Preferences…"))
        self._preferences_button.clicked.connect(lambda: self._on_preferences())
        # One-click controller initialization (Sync), beside the gear so it's
        # reachable from every tab; Live Monitor carries the same action.
        self._sync_button = QPushButton(self.tr("⟳ Sync"))
        self._sync_button.setFixedHeight(28)
        self._sync_button.setToolTip(
            self.tr(
                "Sync controllers: send each connected controller its recorded set (its lights and start-up "
                "messages). It goes to the controller, not to the DJ software"
            )
        )
        self._sync_button.clicked.connect(self._on_sync_controllers)
        # Active sync scene (issue #188): which named set ⟳ Sync, launch and
        # plug-in sync send, and which scene ● Rec records into.
        self._sync_scene_combo = QComboBox()
        self._sync_scene_combo.setFixedHeight(28)
        self._sync_scene_combo.setMaximumWidth(140)
        self._sync_scene_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self._sync_scene_combo.setToolTip(
            self.tr(
                "Sync scene: ⟳ Sync, launch and plug-in sync send each controller its set for this scene "
                "(or its Default set when it has none); ● Rec records into it"
            )
        )
        self._refresh_sync_scene_combo()
        self._sync_scene_combo.activated.connect(self._on_sync_scene_activated)
        # Record the controllers' setup in one click: listen to every MIDI
        # input while checked, save one sync set per controller on release.
        self._record_button = QPushButton(self.tr("● Rec"))
        self._record_button.setCheckable(True)
        self._record_button.setFixedHeight(28)
        self._record_button.setToolTip(
            self.tr(
                "Record controller setup: press the controls to send at initialization, then click "
                "again to save them as each controller's sync set (played by ⟳ Sync and at launch, to the "
                "controller itself; a replaced set is kept in Sync/_replaced)"
            )
        )
        self._record_button.toggled.connect(self._on_record_toggled)
        self._record_monitor = MidiMonitor()
        self._record_events: list[MidiEvent] = []
        # Inputs the Live Monitor already holds while recording: their events
        # come from its stream (_on_live_midi_event), never a second open.
        self._record_shared_ports: frozenset[str] = frozenset()
        # The controller twin (#802): every port's live state, fed by the live chain and by what the app sends.
        self.twins = controller_twin.Twins()
        self._unwatch_twins = midi_io.watch_sent(
            lambda port, data, now, direction: self.twins.feed_bytes(port, direction, data, now)
        )
        self.destroyed.connect(lambda *_: self._unwatch_twins())
        # Sync-on-plug-in (issue #183): started by _start_controller_sync in
        # the real app only; _poll_plugged_controllers stays callable by tests.
        self._plug_in_tracker = PlugInSyncTracker()
        self._pad_light_tracker = PlugInSyncTracker()  # a controller plugged in: its sound pads are lit again
        self._software_start_watch = SoftwareStartWatch()  # the scene again once Serato has started
        self._plug_in_timer = QTimer(self)
        self._plug_in_timer.setInterval(_PLUG_IN_POLL_MS)
        self._plug_in_timer.timeout.connect(self._poll_plugged_controllers)
        self._record_timer = QTimer(self)
        self._record_timer.setInterval(20)
        self._record_timer.timeout.connect(self._poll_recording)
        # Same keep-alive concern as the gear button above: hold the container.
        self._menu_corner = QWidget()
        corner_layout = QHBoxLayout(self._menu_corner)
        corner_layout.setContentsMargins(0, 0, 0, 0)
        corner_layout.setSpacing(4)
        # Studio-style lamps: ● REC + time while anything records, on every tab.
        from djmidi.gui.on_air import OnAirLamps

        self.on_air = OnAirLamps(self._menu_corner)
        self.on_air.lampClicked.connect(self._on_air_lamp_clicked)
        corner_layout.addWidget(self.on_air)
        self._on_air_timer = QTimer(self)
        self._on_air_timer.setInterval(1000)
        self._on_air_timer.timeout.connect(self.refresh_on_air)
        self._on_air_timer.start()
        # Golden rule: the two screens to play with, one click away on every tab.
        self._live_dashboard_button = QPushButton(self.tr("Live Dashboard"))
        self._live_dashboard_button.setFixedHeight(28)
        self._live_dashboard_button.setToolTip(
            self.tr("Live Dashboard ({shortcut}): who is master, whether every machine follows its tempo and beat")
            .format(shortcut=self._live_dashboard_action.shortcut().toString(QKeySequence.SequenceFormat.NativeText))
        )
        self._live_dashboard_button.clicked.connect(lambda _checked=False: self._live_dashboard_action.trigger())
        self._stage_mode_button = QPushButton(self.tr("Stage Mode"))
        self._stage_mode_button.setCheckable(True)
        self._stage_mode_button.setFixedHeight(28)
        self._stage_mode_button.setToolTip(
            self.tr("Stage Mode ({shortcut}): full screen, big controller and compact Live Monitor; Esc to exit")
            .format(shortcut=self._stage_mode_action.shortcut().toString(QKeySequence.SequenceFormat.NativeText))
        )
        self._stage_mode_button.clicked.connect(lambda checked: self._stage_mode_action.setChecked(checked))
        self._stage_mode_action.toggled.connect(self._stage_mode_button.setChecked)
        for button in (self._live_dashboard_button, self._stage_mode_button):  # never stretched (Simple mode)
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        corner_layout.addWidget(self._live_dashboard_button)
        corner_layout.addWidget(self._stage_mode_button)
        corner_layout.addWidget(self._record_button)
        self._sync_scene_label = QLabel(self.tr("Scene:"))
        self._sync_scene_label.setToolTip(self._sync_scene_combo.toolTip())
        corner_layout.addWidget(self._sync_scene_label)
        corner_layout.addWidget(self._sync_scene_combo)
        corner_layout.addWidget(self._sync_button)
        # The tempo the Live Dashboard shows (its master), at a glance on every tab; a click opens where it is set.
        self._tempo_button = QPushButton("♩ —")
        self._tempo_button.setObjectName("topTempo")
        self._tempo_button.setFixedHeight(28)
        self._tempo_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._tempo_button.setToolTip(
            self.tr("The tempo now, as the Live Dashboard shows it. Click to set where it comes from (MIDI Clock).")
        )
        self._tempo_button.clicked.connect(lambda _checked=False: self.show_clock_tool())
        corner_layout.addWidget(self._tempo_button)
        corner_layout.addWidget(self._preferences_button)
        # Recording and switching the controllers' light set-ups: expert tools.
        # The sets recorded still play at launch and on plug-in.
        for widget in (self._record_button, self._sync_scene_label, self._sync_scene_combo, self._sync_button):
            simple_mode.expert_only(widget)
        self.menuBar().setCornerWidget(self._menu_corner, Qt.Corner.TopRightCorner)

        help_menu = self.menuBar().addMenu(self.tr("&Help"))
        help_menu.addAction(self._helpful_notes_action)
        documentation_menu = help_menu.addMenu(self.tr("Project Documentation"))
        for title, relative_path in _LOCAL_HELP_DOCUMENTS:
            action = QAction(self.tr(title), self)
            action.triggered.connect(
                lambda checked=False, p=relative_path: self._open_local_help(p)
            )
            documentation_menu.addAction(action)
            if relative_path.startswith("docs/developer/"):
                self._expert_items.append(action)  # Simple mode: DJ pages only

        controller_menu = help_menu.addMenu(self.tr("Controller References"))
        for title, relative_path in _LOCAL_CONTROLLER_DOCUMENTS:
            # Only the index is marked; document names are official titles.
            action = QAction(self.tr(title), self)
            action.triggered.connect(
                lambda checked=False, p=relative_path: self._open_local_help(p)
            )
            controller_menu.addAction(action)

        help_menu.addSeparator()
        online_menu = help_menu.addMenu(self.tr("Official and External References"))
        for title, url in _REFERENCE_LINKS:
            action = QAction(title, self)
            action.triggered.connect(lambda checked=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            online_menu.addAction(action)
        # Raw MIDI message lists and outside references are Expert reading.
        self._expert_items += [controller_menu.menuAction(), online_menu.menuAction()]

        help_menu.addSeparator()
        self._startup_check_action = QAction(self.tr("Startup &Check…"), self)
        self._startup_check_action.setToolTip(
            self.tr("What's plugged in, what's missing, and the button that fixes each thing.")
        )
        self._startup_check_action.triggered.connect(lambda: self.open_startup_check())
        help_menu.addAction(self._startup_check_action)
        self._first_run_action = QAction(self.tr("First-Run &Setup…"), self)
        self._expert_items.append(self._first_run_action)  # the Dashboard does it in simple mode
        self._first_run_action.setToolTip(
            self.tr("Detect your controllers, open your Serato mapping and record a controller sync set.")
        )
        self._first_run_action.triggered.connect(lambda: self._on_first_run_wizard())
        help_menu.addAction(self._first_run_action)
        self._check_updates_action = QAction(self.tr("Check for &Updates…"), self)
        self._check_updates_action.setToolTip(self.tr("Ask GitHub whether a newer DJ MIDI Studio release exists."))
        self._check_updates_action.triggered.connect(self._on_check_for_updates)
        help_menu.addAction(self._check_updates_action)
        self._report_problem_action = QAction(self.tr("&Report a Problem…"), self)
        self._report_problem_action.setToolTip(
            self.tr(
                "Preview a bug report with your app version, system and recent log lines, "
                "then open it as a pre-filled GitHub issue."
            )
        )
        self._report_problem_action.triggered.connect(self._on_report_problem)
        help_menu.addAction(self._report_problem_action)

    def _decks_for_port(self, port: str):
        """(left, right) deck layer a controller's port last switched to (Live Monitor's DeckLayers), or None."""
        from djmidi.deck_layers import LEFT, RIGHT, controller_for_port

        layers = self.live_monitor_view.deck_layers
        sides = layers.decks.get(controller_for_port(port))
        return None if sides is None else (sides.get(LEFT), sides.get(RIGHT))

    def open_live_dashboard(self):
        """Live Dashboard (top-bar button, Tests menu), non-modal, brought to the front when already open: in a
        window of its own (beside Serato) or attached to the app's window as a panel, as the DJ last chose."""
        from djmidi.gui.live_dashboard import LiveDashboard

        dashboard = getattr(self, "_live_dashboard", None)
        if dashboard is None:
            dashboard = LiveDashboard(
                self.midi_routing_view,
                decks_for=self._decks_for_port,
                virtual_controllers=self._shared_controllers,
                settings=self._layout_settings(),
                open_clock=self.show_clock_tool,
                toggle_attached=lambda: self.attach_live_dashboard(not self._live_dashboard_attached()),
                parent=self,
            )
            dashboard.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            dashboard.destroyed.connect(lambda _obj=None: self._live_dashboard_gone())
            self._live_dashboard = dashboard
            settings = self._layout_settings()
            attached = settings is not None and str(settings.value(LIVE_DASHBOARD_ATTACHED_KEY, False)).lower() == "true"
            self.attach_live_dashboard(attached, remember=False)
            return dashboard
        if self._live_dashboard_attached():
            self._live_dashboard_dock.show()
            self._live_dashboard_dock.raise_()
        else:
            dashboard.show()
            dashboard.raise_()
        return dashboard

    def _live_dashboard_attached(self) -> bool:
        dock = getattr(self, "_live_dashboard_dock", None)
        dashboard = getattr(self, "_live_dashboard", None)
        return dock is not None and dashboard is not None and dock.widget() is dashboard

    def attach_live_dashboard(self, attached: bool, remember: bool = True) -> None:
        """Moves the open dashboard into a panel of the app's window, or back into a window of its own."""
        from djmidi.gui.live_dashboard import DashboardDock

        dashboard = getattr(self, "_live_dashboard", None)
        if dashboard is None:
            return
        if attached:
            dock = getattr(self, "_live_dashboard_dock", None)
            if dock is None:
                dock = DashboardDock(self.tr("Live Dashboard"), self)
                dock.setObjectName("liveDashboardDock")
                dock.setFeatures(
                    QDockWidget.DockWidgetFeature.DockWidgetMovable | QDockWidget.DockWidgetFeature.DockWidgetClosable
                )
                self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
                dock.closed.connect(self._close_attached_dashboard)
                self._live_dashboard_dock = dock
            dashboard.setWindowFlags(Qt.WindowType.Widget)
            dock.setWidget(dashboard)
            dashboard.show()
            dock.show()
            dock.raise_()
            # wide enough for a machine's row of buttons; the DJ can drag it narrower or wider
            self.resizeDocks([dock], [640], Qt.Orientation.Horizontal)
        else:
            dock = getattr(self, "_live_dashboard_dock", None)
            dashboard.setParent(self, Qt.WindowType.Dialog)  # leaves the panel
            if dock is not None:
                dock.hide()
            dashboard.resize(dashboard.sizeHint().expandedTo(QSize(760, 480)))
            dashboard.show()
            dashboard.raise_()
        dashboard.show_attached(attached)
        settings = self._layout_settings()
        if remember and settings is not None:
            settings.setValue(LIVE_DASHBOARD_ATTACHED_KEY, attached)

    def _close_attached_dashboard(self) -> None:
        """The panel was closed: the dashboard stops listening (its ports, timers) and goes."""
        dashboard = getattr(self, "_live_dashboard", None)
        if dashboard is not None and self._live_dashboard_attached():
            dashboard.close()

    def _live_dashboard_gone(self) -> None:
        self._live_dashboard = None

    def show_clock_tool(self) -> None:
        """Tools → MIDI Clock, shown and brought forward (the Live Dashboard's Open MIDI Clock)."""
        dock = self._tool_docks["clock"]
        dock.show()
        dock.raise_()

    def _shared_controllers(self) -> list:
        """Mix Together's shared controllers, for the Live Dashboard (none before the tab is first opened)."""
        dialog = getattr(self, "_remote_mix_dialog", None)
        return dialog.virtual_controllers() if dialog is not None else []

    def current_automations(self) -> list:
        """What acts by itself right now (Test Center, clean test mode)."""
        import time

        from djmidi.automations import automations
        from djmidi.gui.translation import translator

        return automations(
            macros=[(m.name, m.trigger_label(_macro_translate)) for m in self.macros if m.triggers]
            if self.preferences.macros_enabled else [],
            macros_off=not self.preferences.macros_enabled and bool(self.macros),
            sync_sets=len(self.preferences.active_sync_sets()),
            sync_at_launch=self.preferences.auto_sync_on_startup,
            sync_on_plug_in=self.preferences.auto_sync_on_plug_in,
            sound_controllers=self.sound_pad_controllers(),
            deck_follow=self.deck_follower is not None,
            clock_at_launch=self.preferences.clock_at_launch,
            noisy_ports=[
                (port, rate)
                for port, rate in self.live_monitor_view.noise.noisy(time.monotonic())
                if port not in self.preferences.instrument_ports
            ],
            serato=self._serato_lighting_now(),
            translate=translator("Automations"),
        )

    def _serato_lighting_now(self) -> tuple[bool, str] | None:
        """Serato DJ Pro's Enable Output Lighting and loaded mapping, read-only (real app only)."""
        if self._layout_settings() is None:
            return None
        from djmidi.startup_check import serato_output_lighting

        return serato_output_lighting()

    def mark_instrument_port(self, port: str) -> None:
        """The DJ says an input plays on purpose (a sequencer): it is never listed as noisy again."""
        if port and port not in self.preferences.instrument_ports:
            self.preferences.instrument_ports.append(port)
            self._save_preferences()

    def set_automations_paused(self, paused: bool) -> None:
        """Clean test mode on or off: macros fired by presses, syncs on plug-in and pad sounds wait while it is on.
        Nothing is changed in the files; quitting the app ends it."""
        if paused == self.automations_paused:
            return
        self.automations_paused = paused
        self._macro_matcher.reset()
        if paused:
            self.stop_pad_sounds()
            self.statusBar().showMessage(self.tr("Clean test mode: what acts by itself waits until you resume it."), 8000)
        else:
            if self._layout_settings() is not None:  # real app only: tests never send MIDI
                self.light_sound_pads()
            self.statusBar().showMessage(self.tr("Macros, syncs on plug-in and pad sounds are back."), 8000)
        self.live_monitor_view.note_event("test_mode", paused=paused)
        self.refresh_on_air()
        center = getattr(self, "_test_center", None)
        if center is not None:
            center.refresh()

    def open_test_center(self):
        """Tests → Test Center: the tools grouped by goal, and what the rig still needs on top."""
        from djmidi.gui.test_center import TestCenter

        groups = (
            (self.tr("My controllers"), ("_tests_profile_check_action", "_tests_colour_chart_action", "_hardware_session_action")),
            (self.tr("My DJ software"), ("_serato_learn_action", "_serato_check_action")),
            (
                self.tr("My live"),
                (
                    "_live_dashboard_action", "_sync_console_action", "_tests_record_action", "_tests_my_sets_action",
                    "_tests_power_on_action",
                    "_tests_analyse_action", "_latency_action",
                ),
            ),
        )
        center = getattr(self, "_test_center", None)
        if center is None:
            center = TestCenter(
                [(title, [getattr(self, name) for name in names if hasattr(self, name)]) for title, names in groups],
                report=self.run_startup_check,
                on_item=self._on_startup_action,
                automations=self.current_automations,
                paused=lambda: self.automations_paused,
                on_pause=self.set_automations_paused,
                on_instrument=self.mark_instrument_port,
                parent=self,
            )
            self._test_center = center
        center.show()
        center.raise_()
        return center

    def open_sync_console(self):
        """Tests → Sync Console: every clock against the beat the Clock routes follow (non-modal)."""
        from djmidi.gui.sync_console_dialog import SyncConsoleDialog

        routing = self.midi_routing_view
        dialog = SyncConsoleDialog(
            routing.clock_reference,
            routes=lambda: routing.clock_routes,
            click=routing.click_output_name,
            parent=self,
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()
        self._sync_console = dialog
        return dialog

    def _build_tests_menu(self) -> None:
        """Tests (between Macros and Help): every functional test and hardware
        validation in one place -- the scenarios first, then the tools they use."""
        menu = self._tests_menu = self.menuBar().addMenu(self.tr("&Tests"))
        # One door first (golden rule): the Test Center groups every test and says what the rig still
        # needs; the Live Dashboard is the one to keep open while playing. Every tool stays one
        # submenu away for those who know what they want.
        self._test_center_action = QAction(self.tr("Test &Center…"), self)
        self._test_center_action.setShortcut(QKeySequence("Ctrl+Shift+T"))
        self._test_center_action.setToolTip(
            self.tr("Every test in one place, and what your plugged-in gear still needs")
        )
        self._test_center_action.triggered.connect(lambda _checked=False: self.open_test_center())
        menu.addAction(self._test_center_action)
        if hasattr(self, "_live_dashboard_action"):
            menu.addAction(self._live_dashboard_action)
        menu.addSeparator()
        tools_menu = self._all_tests_menu = menu.addMenu(self.tr("&All Tests and Tools"))
        # Simple mode: one door, the Test Center, which shows every one of these as a card.
        self._expert_items.append(tools_menu.menuAction())
        entries = (
            ("_hardware_session_action", self.tr("&Hardware Scenarios…"),
             self.tr("Step-by-step checks on real controllers and DJ software, with a report to share."),
             lambda: self.open_hardware_session()),
            ("_tests_profile_check_action", self.tr("Check a &Controller…"),
             self.tr("Press each control and answer for each light, to verify a controller's profile."),
             lambda: self.open_profile_check()),
            ("_tests_colour_chart_action", self.tr("Name a Controller's C&olours…"),
             self.tr("Light a pad grid with one value per pad and name the colours you see, a page at a time."),
             lambda: self.open_colour_chart()),
            ("_serato_learn_action", self.tr("&Serato MIDI Learn…"),
             self.tr("Teach Serato the notes this app's macros send on the IAC bus, one function at a time."),
             lambda: self.open_serato_learn()),
            ("_serato_check_action", self.tr("Check a Serato &Export…"),
             self.tr("Try what Export for Serato writes in Serato: hot cues, Play, Sync, an FX knob, one by one."),
             lambda: self.open_serato_check()),
            None,
            ("_tests_record_action", self.tr("&Record a Live Set"),
             self.tr("Record every MIDI message from now on, to analyse the set afterwards."),
             lambda: self.open_test_tool(TOOL_RECORD_SET)),
            ("_tests_power_on_action", self.tr("Machines &Power-On…"),
             self.tr("Turn your machines on one at a time and record what each one sends as it starts, then mix."),
             lambda: self.open_power_on()),
            ("_tests_my_sets_action", self.tr("My &Sets…"),
             self.tr("Every set you recorded: find one, give it a title and tags, open its analysis."),
             lambda: self.open_set_catalogue()),
            ("_tests_analyse_action", self.tr("&Analyse a Set…"),
             self.tr("Which controls a recorded set used, how often and in which order."),
             lambda: self.open_test_tool(TOOL_ANALYSE_SET)),
            ("_sync_console_action", self.tr("S&ync Console…"),
             self.tr("Is everything on the same beat? Tempo and offset of every clock, the click and a machine's sound."),
             lambda: self.open_sync_console()),
            ("_latency_action", self.tr("MIDI Latency Test…"),
             self.tr("Measure MIDI round-trip latency through a port or device that echoes what it receives"),
             self._on_midi_latency_test),
        )
        for entry in entries:
            if entry is None:
                tools_menu.addSeparator()
                continue
            name, text, tip, slot = entry
            action = QAction(text, self)
            action.setToolTip(tip)
            action.triggered.connect(lambda _checked=False, run=slot: run())
            tools_menu.addAction(action)
            setattr(self, name, action)

    def open_power_on(self):
        """Tests → Machines Power-On…: records the live set (started if
        needed) and listens to each machine as it is switched on."""
        from djmidi.gui.power_on_dialog import PowerOnDialog

        dialog = getattr(self, "_power_on_dialog", None)
        if dialog is not None:
            dialog.raise_()
            dialog.activateWindow()
            return dialog
        monitor = self.live_monitor_view
        if not monitor.is_recording and monitor.start_recording() is None:
            self.statusBar().showMessage(self.tr("Couldn't start the live set recording: no MIDI input yet."), 8000)
        from djmidi.power_on import last_power_on

        previous = last_power_on(user_paths.subfolder(user_paths.LOGS), exclude=monitor.recording_path)
        dialog = PowerOnDialog(self, note=monitor.note_event, analyse=monitor.analyse_last, previous=previous)
        monitor.power_on = dialog.session
        # Machines starting up: open each new port within 0.1 s, not 0.5 s,
        # so as little as possible of what it sends first is missed.
        monitor.set_port_check_interval(POWER_ON_PORT_CHECK_MS)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        def closed() -> None:
            monitor.power_on = None
            monitor.set_port_check_interval(None)
            self._power_on_dialog = None

        dialog.finishedPowerOn.connect(closed)
        self._power_on_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        return dialog

    def open_serato_learn(self) -> SeratoLearnDialog:
        """Tests → Serato MIDI Learn…: one non-modal window."""
        dialog = getattr(self, "_serato_learn_dialog", None)
        if dialog is not None:
            dialog.raise_()
            dialog.activateWindow()
            return dialog
        dialog = SeratoLearnDialog(list_output_ports(), self, ensure_listening=self._ensure_learn_listening)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(lambda _result=0: setattr(self, "_serato_learn_dialog", None))
        self._serato_learn_dialog = dialog
        dialog.show()
        return dialog

    def open_set_catalogue(self) -> SetCatalogueDialog:
        """Tests → My Sets…: the catalogue of the recorded live sets, one non-modal window."""
        dialog = getattr(self, "_set_catalogue_dialog", None)
        if dialog is not None:
            dialog.reload()
            dialog.raise_()
            dialog.activateWindow()
            return dialog
        dialog = SetCatalogueDialog(
            user_paths.subfolder(user_paths.LOGS),
            user_paths.subfolder(user_paths.DATASETS),
            analyse=self.live_monitor_view.analyse_set,
            insights=self.open_set_insights,
            tracks=self.open_track_index,
            suggest=self._suggest_set_tags,
            parent=self,
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(lambda _result=0: setattr(self, "_set_catalogue_dialog", None))
        self._set_catalogue_dialog = dialog
        dialog.show()
        return dialog

    def _facts_loader(self):
        """The library index's facts (BPM, key, genre) about the tracks of a set, read-only; none without an index."""
        from djmidi import set_insights
        from djmidi.library.db import default_library_db_path

        db_path = getattr(self.music_library_view, "_db_path", None) or default_library_db_path()
        return set_insights.facts_loader(db_path)

    def _suggest_set_tags(self, entry) -> list[str]:
        from djmidi import set_insights

        plays = set_insights.load_plays(entry.path)
        return set_insights.suggested_tags(plays, self._facts_loader()(plays))

    def open_set_insights(self, entry, entries) -> SetInsightsDialog:
        """My Sets → Insights…: the styles, timeline, tracks, alerts, audio and comparison of one set."""
        from djmidi import set_insights

        plays = set_insights.load_plays(entry.path)
        load_facts = self._facts_loader()
        older = [e for e in entries if e.is_set and e.started and entry.started and e.started < entry.started]
        dialog = SetInsightsDialog(
            entry,
            plays,
            set_insights.load_events(entry.path),
            load_facts(plays),
            previous=older[0] if older else None,
            audio=set_insights.audio_for(entry, [Path.home() / "Music" / "_Serato_" / set_insights.AUDIO_FOLDER_NAME]),
            others=[e for e in entries if e.is_set],
            facts_for=load_facts,
            parent=self,
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()
        self._set_insights_dialog = dialog
        return dialog

    def _set_prep_tolerance(self) -> float:
        """The BPM gap the DJ set in Set preparation (remembered in the library index), read-only."""
        from djmidi.library import set_prep
        from djmidi.library.db import LibraryDB, default_library_db_path

        db_path = getattr(self.music_library_view, "_db_path", None) or default_library_db_path()
        try:
            with LibraryDB(db_path) as db:
                return set_prep.load_set_draft(db).bpm_tolerance_pct
        except Exception:  # noqa: BLE001 - no index yet, or unreadable: the default
            return set_prep.DEFAULT_BPM_TOLERANCE_PCT

    def open_track_index(self, entries) -> TrackIndexDialog:
        """My Sets → My tracks…: every track played across the sets, and what usually follows it."""
        from djmidi import set_insights

        sets = set_insights.sets_with_plays([e for e in entries if e.is_set])
        facts = self._facts_loader()([play for one in sets for play in one.plays])
        dialog = TrackIndexDialog(sets, facts, parent=self, tolerance_pct=self._set_prep_tolerance())
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()
        self._track_index_dialog = dialog
        return dialog

    def open_serato_check(self):
        """Tests → Check a Serato Export…: one non-modal window."""
        from djmidi.gui.serato_check_dialog import SeratoCheckDialog

        dialog = getattr(self, "_serato_check_dialog", None)
        if dialog is not None:
            dialog.raise_()
            dialog.activateWindow()
            return dialog
        dialog = SeratoCheckDialog(list_output_ports(), self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(lambda _result=0: setattr(self, "_serato_check_dialog", None))
        self._serato_check_dialog = dialog
        dialog.show()
        return dialog

    def open_test_tool(self, tool: str, controller: str = "") -> None:
        """Opens the tool a hardware scenario is done in (hardware_session.TOOLS)."""
        if tool == TOOL_PROFILE_CHECK:
            self.open_profile_check(controller or None)
        elif tool == TOOL_SERATO_LEARN:
            self.open_serato_learn()
        elif tool == TOOL_RECORD_SET:
            self._tool_docks["monitor"].show()
            self._tool_docks["monitor"].raise_()
            if not self.live_monitor_view.is_recording:
                self.live_monitor_view.start_recording()
        elif tool == TOOL_ANALYSE_SET:
            self.live_monitor_view.choose_set_to_analyse()
        elif tool == TOOL_ATELIER:
            if controller:
                self.atelier_view.controller_combo.setCurrentText(controller)
            self.left_tabs.setCurrentIndex(self._tab_indexes["atelier"])
        elif tool == TOOL_MACROS:
            self._on_manage_macros()
        elif tool == TOOL_STARTUP_CHECK:
            self.open_startup_check()
        elif tool == TOOL_COLOUR_CHART:
            self.open_colour_chart(controller or None)
        elif tool == TOOL_LIGHTS:
            self.open_profile_check(controller or None).show_lights()
        elif tool == TOOL_DESIGNER:
            self.left_tabs.setCurrentIndex(self._tab_indexes["designer"])
        elif tool == TOOL_IMAGES:
            if controller:
                self.controller_selection.set_current(controller, by_user=True)
            self.left_tabs.setCurrentIndex(self._tab_indexes["images"])
        elif tool == TOOL_LIVE_MONITOR:
            self._tool_docks["monitor"].show()
            self._tool_docks["monitor"].raise_()

    def _show_helpful_notes(self) -> None:
        self.helpful_notes_dialog.show()
        self.helpful_notes_dialog.raise_()
        self.helpful_notes_dialog.activateWindow()

    def _show_startup_dialog(self) -> None:
        """Simple mode: no window over the app, the Dashboard says what's next
        (it detects the controllers and the DJ software and offers the
        mapping, what the first-run wizard asked one page at a time).
        Expert mode: the first-run wizard on a genuine first launch, else the
        startup check or Helpful Notes."""
        if not self.preferences.expert_mode:
            if self._layout_settings() is not None:  # the real app, not tests or doc captures
                self.update_setup_summary()
                self.left_tabs.setCurrentIndex(self._tab_indexes["intro"])
            self._startup_watch_timer.start()
            return
        if self._should_show_first_run_wizard():
            self._on_first_run_wizard()
        elif not self._show_startup_check_if_needed():
            self._show_helpful_notes_if_enabled()
        self._startup_watch_timer.start()

    def _should_show_first_run_wizard(self) -> bool:
        """Real app only (tests and doc captures have no settings), and only
        without a preferences file and before the wizard was finished/skipped."""
        settings = self._layout_settings()
        if settings is None or not self.first_run_wizard_enabled:
            return False
        done = settings.value(first_run.WIZARD_DONE_SETTINGS_KEY, False, type=bool)
        return first_run.should_show_wizard(self._preferences_existed, bool(done))

    def _on_first_run_wizard(self, wizard: FirstRunWizard | None = None) -> FirstRunChoices | None:
        """Runs the wizard (Help → First-Run Setup, or a first launch) and
        applies its choices; finished or skipped, it won't open by itself again."""
        if wizard is None:
            wizard = FirstRunWizard(list_input_ports, parent=self)
        accepted = wizard.exec() == QDialog.DialogCode.Accepted
        settings = self._layout_settings()
        if settings is not None:
            settings.setValue(first_run.WIZARD_DONE_SETTINGS_KEY, True)
            settings.sync()
        if not accepted:
            return None
        choices = wizard.choices()
        self._apply_first_run_choices(choices)
        return choices

    def _apply_first_run_choices(self, choices: FirstRunChoices) -> None:
        if choices.controller:
            self.introduction_view.set_controller(choices.controller)
        if choices.mapping is not None:
            # Opening only reads the file; the Serato folder is never written
            # unless the user saves the mapping themselves.
            self._load_mapping_from_path(choices.mapping, software_id="serato")
        if choices.record_sync_set and not self._record_button.isChecked():
            self._record_button.setChecked(True)

    # -- startup check (golden rule: the app comes to the DJ) ----------------

    _STARTUP_CHECK_DISMISSED_KEY = "ui/startup_check_dismissed"
    _STARTUP_CHECK_SHOW_KEY = "ui/startup_check_show"

    def _no_mapping_hint(self) -> StartHint:
        """What the mapping views show before a mapping is open: what they are
        for, and the one button that fills them. Replaced on the first load."""
        return StartHint(
            "◉",
            self.tr("No mapping open yet"),
            self.tr(
                "Open your Serato (or Traktor) mapping to see every button, what it does, and where it sits on "
                "your controller. Nothing changes in the file until you save."
            ),
            (self.tr("Open a mapping…"), lambda: self._on_open()),
        )

    def run_startup_check(self) -> StartupReport:
        controllers_dir = user_paths.controllers_dir()
        lighting = None if self._layout_settings() is None else serato_output_lighting()
        return check_startup(
            list(dict.fromkeys(list_input_ports())),
            list(dict.fromkeys(list_output_ports())),
            self.macros,
            {sync_set.controller for sync_set in self.preferences.controller_sync_sets},
            has_captures=lambda controller: captures_file(controller, controllers_dir).exists(),
            has_leds=lambda controller: led_file(controller, controllers_dir).exists(),
            serato_files=self._serato_mapping_files(),
            without_software=self._layout_settings() is not None
            and not any(program.running for program in self._find_dj_software()),
            has_pads=lambda controller: any(f.kind == "pad" and f.led for f in features_for(controller)),
            has_sounds=self._controller_has_pad_sounds,
            serato_lighting=lighting,
            serato_presses_missing=self._serato_presses_missing(lighting),
            app_port=software_port_supported(),
            serato_iac_loop=lighting is not None
            and serato_iac_loop(lighting, list_input_ports(), serato_virtual_ports_on()),
        )

    def move_macros_to_app_port(self, port: str) -> int:
        """Every macro sending to ``port`` (an IAC bus) now sends to the app's own port, which echoes nothing back
        (#802); Serato knows the same notes from there. Returns how many moved."""
        from djmidi.midi_io import SOFTWARE_PORT

        moved = 0
        for index, macro in enumerate(self.macros):
            if (macro.output_port or "").strip() == port:
                self.macros[index] = dataclasses.replace(macro, output_port=SOFTWARE_PORT)
                moved += 1
        if moved:
            midi_macros.save_macros(user_paths.macros_dir(), self.macros)
            self._rebuild_macro_menu()
            self.statusBar().showMessage(
                self.tr("{count} macro(s) now reach your DJ software through the app's own port.").format(count=moved),
                8000,
            )
        if self._startup_check_dialog is not None:
            self._startup_check_dialog.set_report(self.run_startup_check())
        return moved

    def _serato_presses_missing(self, lighting: tuple[bool, str] | None) -> str | None:
        """The Serato mapping loaded, when a stored sync set presses a control Serato must hear (SYNC of the
        XDJ-XZ) and that mapping lacks the app's triggers (read-only); else None."""
        from djmidi import serato_check, serato_sync_presses

        if lighting is None:
            return None
        if not any(
            serato_sync_presses.serato_presses(
                sync_set.controller,
                [(m.event_type, m.channel, m.data1, m.data2) for m in sync_set.messages],
            )
            for sync_set in self.preferences.controller_sync_sets
        ):
            return None
        preset = lighting[1]
        try:
            text = (serato_check.serato_midi_folder() / f"{preset}.xml").read_text(encoding="utf-8")
        except OSError:
            return None
        return None if serato_sync_presses.has_presses(text) else preset

    def _controller_has_pad_sounds(self, controller: str) -> bool:
        return controller in self.sound_pad_controllers()

    def function_roles(self, feature):
        """What `feature` does on the unit, in the DJ's Serato mapping (the preset Serato has loaded, read-only)
        and in this app (#804)."""
        from djmidi.atelier import function_map
        from djmidi.atelier.describe import controller_for_port
        from djmidi.gui.translation import translator

        mapping = None
        if self._layout_settings() is not None:
            loaded = serato_output_lighting()
            mapping = function_map.loaded_mapping(
                software_mapping_dirs("serato")[0], loaded[1] if loaded else None, feature.controller,
                self._serato_mapping_files(),
            )
        ports = [port for port in list_input_ports() if controller_for_port(port) == feature.controller]
        return function_map.roles(
            feature, mapping=mapping, macros=self.macros, ports=ports, translate=translator("FunctionMap")
        )

    def _serato_mapping_files(self) -> list[Path]:
        """The DJ's Serato MIDI mapping files (read-only); none in tests,
        which must never read the real home folder."""
        if self._layout_settings() is None:
            return []
        folder = software_mapping_dirs("serato")[0]
        return sorted(folder.glob("*.xml")) if folder.is_dir() else []

    def _startup_check_dismissed(self) -> set[str]:
        settings = self._layout_settings()
        if settings is None:
            return set(self._startup_dismissed_fallback)
        value = settings.value(self._STARTUP_CHECK_DISMISSED_KEY, [])
        return {str(item) for item in (value if isinstance(value, list) else [value] if value else [])}

    def _remember_startup_dismissed(self, item_id: str) -> None:
        self._startup_dismissed_fallback.add(item_id)
        settings = self._layout_settings()
        if settings is not None:
            settings.setValue(self._STARTUP_CHECK_DISMISSED_KEY, sorted(self._startup_check_dismissed() | {item_id}))

    def _show_startup_check_if_needed(self) -> bool:
        """Real app only: opens the check when something not dismissed needs
        the DJ and the DJ didn't turn it off. True when it opened."""
        settings = self._layout_settings()
        if settings is None:
            return False
        report = self.update_setup_summary()  # the Dashboard card, even when the window stays shut
        if not settings.value(self._STARTUP_CHECK_SHOW_KEY, True, type=bool):
            return False
        needing = report.needing_attention(self._startup_check_dismissed())
        if not needing:
            return False
        if not self.preferences.expert_mode:
            # Simple mode: the Dashboard shows the steps with their buttons;
            # no window pops up over the app.
            self.left_tabs.setCurrentIndex(self._tab_indexes["intro"])
            return True
        self._startup_shown_ids |= {item.id for item in needing}
        self.open_startup_check(report)
        return True

    def update_setup_summary(self, report: StartupReport | None = None) -> StartupReport:
        """The Dashboard's "Your setup" card: the startup check's verdict in
        one line, what's plugged in in another."""
        report = report or self.run_startup_check()
        needing = report.needing_attention(self._startup_check_dismissed())
        blocking = sum(1 for item in needing if item.status == startup_check.BLOCKING)
        todo = len(needing) - blocking
        if blocking:
            headline = (
                self.tr("1 thing won't work right now") if blocking == 1
                else self.tr("{count} things won't work right now").format(count=blocking)
            )
            status = startup_check.BLOCKING
        elif todo:
            headline = (
                self.tr("Almost ready: 1 thing to finish") if todo == 1
                else self.tr("Almost ready: {count} things to finish").format(count=todo)
            )
            status = startup_check.TODO
        elif not report.devices:
            headline = self.tr("Plug in your controller to start")
            status = startup_check.OK
        else:
            headline = self.tr("All set: everything plugged in is ready")
            status = startup_check.OK
        devices = (
            self.tr("Plugged in: {devices}").format(devices=", ".join(report.devices))
            if report.devices
            else self.tr("No controller plugged in: plug one in and the app takes it from there.")
        )
        self.introduction_view.set_setup_summary(headline, devices, status, plugged=bool(report.devices))
        journeys = startup_check.journeys(report)
        self._last_journeys = journeys
        self.introduction_view.set_journeys(journeys)
        # The journeys carry each device's steps, one at a time (its next one, one button): the
        # list below keeps the rest, so a controller never shows three buttons at once (golden rule).
        # "See what's missing" still lists every step.
        journey_keys = {"unknown", *startup_check.JOURNEY_STEPS[1:]}
        on_journey = {j.device for j in journeys}
        next_ids = {j.next_item.id for j in journeys if j.next_item is not None}
        self.introduction_view.set_setup_steps(
            [
                item
                for item in needing
                if item.id not in next_ids and not (item.device in on_journey and item.text_key in journey_keys)
            ],
            self._find_dj_software(),
        )
        self._apply_my_controllers()  # a controller plugged in or out
        open_path = Path(self.current_path).resolve() if getattr(self, "current_path", None) else None
        self.introduction_view.set_mapping_suggestions(
            [
                (controller, software_id, path)
                for controller, software_id, path in startup_check.mapping_suggestions(
                    [device for device in report.devices if device in catalog.CONTROLLER_NAMES],
                    self._mapping_files_by_software(),
                )
                if path.resolve() != open_path
            ]
        )
        return report

    def _mapping_files_by_software(self) -> dict[str, list[Path]]:
        """The DJ's own mapping files per DJ software (read-only); none in
        tests, which must never read the real home folder."""
        if self._layout_settings() is None:
            return {}
        files: dict[str, list[Path]] = {}
        for software_id, pattern in (("serato", "*.xml"), ("traktor", "*.tsi"), ("rekordbox", "*.midi.csv")):
            folders = software_mapping_dirs(software_id)
            if folders and folders[0].is_dir():
                found = sorted(folders[0].glob(pattern))
                files[software_id] = [path for path in found if has_bindings(path)] if software_id == "rekordbox" else found
        return files

    def _find_dj_software(self) -> list:
        """The DJ programs on this computer; none in tests (the real disk and
        processes are never looked at there)."""
        if self._layout_settings() is None:
            return []
        from djmidi.dj_software import find_dj_software

        return find_dj_software()

    def offer_deck_follow(self) -> bool:
        """The Live Monitor's "Let the DDJ-XP2 follow the XDJ-XZ": says the one Serato step, then turns it on."""
        from djmidi.deck_follow import FOLLOW_PORT_NAME

        answer = QMessageBox.question(
            self,
            self.tr("Let the DDJ-XP2 follow the XDJ-XZ"),
            self.tr("From now on, switch decks on the XDJ-XZ only: the DDJ-XP2's pads play the same deck.\n\n"
                    "Once, in Serato DJ Pro → Setup → MIDI: untick the DDJ-XP2 and tick “{port}” with your XP2 "
                    "preset. The XP2's lights stay on its own deck.\n\nTurn it on now?").format(port=FOLLOW_PORT_NAME),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        self.preferences.xp2_follows_xz = True
        self._save_preferences()
        self.apply_deck_follow()
        return True

    def apply_deck_follow(self, force: bool = False) -> None:
        """Starts or stops the DDJ-XP2 following the XDJ-XZ's decks, as Preferences say (real app only: it opens
        a virtual MIDI port; `force` for tests)."""
        wanted = self.preferences.xp2_follows_xz and (force or self._layout_settings() is not None)
        if wanted and self.deck_follower is None:
            from djmidi.gui.deck_follower import DeckFollower

            follower = DeckFollower(parent=self)
            try:
                follower.start()
            except Exception as error:  # noqa: BLE001 - no virtual MIDI port here (Windows): say so, keep going
                _LOGGER.warning("Deck follow not started: %s", error)
                self.statusBar().showMessage(self.tr("The DDJ-XP2 can't follow the XDJ-XZ here: {error}").format(error=error), 10000)
                return
            self.deck_follower = follower
            self.live_monitor_view.set_following({follower.follow.follower})
            self.statusBar().showMessage(self.tr("The DDJ-XP2 now plays the decks the XDJ-XZ is on."), 6000)
        elif not wanted and self.deck_follower is not None:
            self.deck_follower.stop()
            self.deck_follower.deleteLater()
            self.deck_follower = None
            self.live_monitor_view.set_following(set())

    def watch_plugged_devices(self) -> StartupCheckDialog | None:
        """Polled every few seconds: when an input port appears, checks again
        and opens (or refreshes) the window if that brought something new
        that needs the DJ. The first poll only learns the current ports."""
        ports = set(list_input_ports())
        if self._startup_seen_ports is None:
            self._startup_seen_ports = ports
            return None
        appeared = ports - self._startup_seen_ports
        changed = ports != self._startup_seen_ports
        self._startup_seen_ports = ports
        if changed and self.deck_follower is not None:
            self.deck_follower.open_plugged()  # the XP2 or the XZ plugged in again
        if changed:
            report = self.run_startup_check()
            self.update_setup_summary(report)
            self.refresh_controller_selection()  # a controller plugged in becomes the one worked on
            if self.controller_hub_view.isVisible():
                self.controller_hub_view.refresh()
        if not appeared:
            return None
        if self._startup_check_dialog is not None:
            self._startup_check_dialog.set_report(report)
            return self._startup_check_dialog
        settings = self._layout_settings()
        if settings is not None and not settings.value(self._STARTUP_CHECK_SHOW_KEY, True, type=bool):
            return None
        fresh = [
            item
            for item in report.needing_attention(self._startup_check_dismissed())
            if item.id not in self._startup_shown_ids
        ]
        if not fresh:
            return None
        self._startup_shown_ids |= {item.id for item in fresh}
        if not self.preferences.expert_mode:
            return None  # simple mode: the Dashboard already lists them
        return self.open_startup_check(report)

    def open_startup_check(self, report: StartupReport | None = None) -> StartupCheckDialog:
        if self._startup_check_dialog is not None:
            self._startup_check_dialog.set_report(report or self.run_startup_check())
            self._startup_check_dialog.raise_()
            self._startup_check_dialog.activateWindow()
            return self._startup_check_dialog
        settings = self._layout_settings()
        show = settings.value(self._STARTUP_CHECK_SHOW_KEY, True, type=bool) if settings is not None else True
        dialog = StartupCheckDialog(
            report or self.run_startup_check(), self._startup_check_dismissed(), show, parent=self
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.dismissed.connect(self._remember_startup_dismissed)
        dialog.dismissed.connect(lambda *_args: self.update_setup_summary())
        dialog.recheckRequested.connect(lambda: dialog.set_report(self.run_startup_check()))
        dialog.actionRequested.connect(self._on_startup_action)
        if settings is not None:
            dialog.show_at_startup.toggled.connect(lambda on: settings.setValue(self._STARTUP_CHECK_SHOW_KEY, on))
        dialog.destroyed.connect(lambda *_args: setattr(self, "_startup_check_dialog", None))
        self._startup_check_dialog = dialog
        dialog.show()
        return dialog

    def _on_startup_action(self, item: StartupItem) -> None:
        """Opens the tool that finishes `item`."""
        _LOGGER.info("Startup check: %s for %s", item.action, item.controller or item.device)
        tool: QWidget | None = None  # a window opened over the main window
        if item.action == startup_check.LEARN:
            self.left_tabs.setCurrentIndex(self._tab_indexes["setup"])
        elif item.action == startup_check.CHECK:
            tool = self.open_profile_check(item.controller)
        elif item.action == startup_check.LEDS:
            # The guided light check, values tried for the DJ (what found every light of the CMD LC-1).
            tool = self.open_profile_check(item.controller)
            known = light_atlas.coverage(item.controller, user_paths.controllers_dir()) if item.controller else None
            if known is not None and known.checked and known.untried:
                tool.unanswered_box.setChecked(True)  # straight to the lights still to try
            tool.show_lights()
        elif item.action == startup_check.SCENE:
            if item.controller:
                self.atelier_view.controller_combo.setCurrentText(item.controller)
            self.left_tabs.setCurrentIndex(self._tab_indexes["atelier"])
        elif item.action == startup_check.SOUNDS:
            if item.controller:
                self.surface_designer.open_for_controller(item.controller)
            self.left_tabs.setCurrentIndex(self._tab_indexes["designer"])
        elif item.action == startup_check.MACROS:
            self._on_manage_macros()
        elif item.action == startup_check.MOVE_TRIGGER:
            self.move_macro_trigger(item)
            if self._startup_check_dialog is not None:
                self._startup_check_dialog.set_report(self.run_startup_check())
            return
        elif item.action == startup_check.TO_APP_PORT:
            self.move_macros_to_app_port(dict(item.params)["port"])
            return
        elif item.action == startup_check.SERATO_PRESSES:
            self.add_serato_presses(dict(item.params)["preset"])
            return
        elif item.action == startup_check.IAC:
            QDesktopServices.openUrl(QUrl.fromLocalFile("/System/Applications/Utilities/Audio MIDI Setup.app"))
        if tool is not None and item.action in (startup_check.CHECK, startup_check.LEDS):
            self._follow_journey_step(item.device, tool)
        elif item.action in (startup_check.LEARN, startup_check.SCENE):
            # A tab never closes: its save (profile applied, scene saved) reports back instead.
            before = self._journey_done(item.device)
            self._pending_journey = None if before is None else (item.device, before)
        if item.action != startup_check.IAC and self._startup_check_dialog is not None:
            # The check window stays above the main window (a dialog over its
            # parent): left open, it hid the tab its button had just opened,
            # so the button seemed to do nothing. Step aside; the Dashboard's
            # "See what's missing" brings it back.
            self._startup_check_dialog.close()
            self.statusBar().showMessage(
                self.tr("The setup check is one click away: Dashboard → See what's missing."), 10000
            )
        self.raise_()
        self.activateWindow()
        if tool is not None:
            # Raising the main window last hid the window just opened behind
            # it (macOS): "Check it" seemed to do nothing.
            tool.raise_()
            tool.activateWindow()

    def _journey_done(self, device: str) -> int | None:
        return next((j.done for j in self._last_journeys if j.device == device), None)

    def _journey_tab_step_saved(self) -> None:
        """A profile applied or a scene saved: when it finished the journey step a tab
        started, the Step done window offers the next one; else keep waiting."""
        if self._pending_journey is None:
            return
        device, before = self._pending_journey
        if self.after_journey_step(device, before) is not None:
            self._pending_journey = None

    def _follow_journey_step(self, device: str, tool: QDialog) -> None:
        """When `tool` closes, say how far `device` got and offer its next step (golden rule)."""
        before = self._journey_done(device)
        if before is None:
            return
        tool.finished.connect(
            lambda _result=0: self.after_journey_step(device, before), Qt.ConnectionType.SingleShotConnection
        )

    def after_journey_step(self, device: str, before: int):
        """The Dashboard re-checked; when `device` moved forward, a small window says so
        and offers the next step's button. Returns that window, or None."""
        from djmidi.gui.journey_step_dialog import JourneyStepDialog

        self.update_setup_summary()
        journey = next((j for j in self._last_journeys if j.device == device), None)
        if journey is None or journey.done <= before:
            return None
        if self._journey_step_dialog is not None:
            self._journey_step_dialog.close()
        dialog = JourneyStepDialog(journey, self)
        dialog.nextRequested.connect(self._on_startup_action)
        dialog.destroyed.connect(lambda _obj=None: setattr(self, "_journey_step_dialog", None))
        self._journey_step_dialog = dialog
        dialog.show()
        dialog.raise_()
        return dialog

    def move_macro_trigger(self, item: StartupItem) -> bool:
        """Moves one macro trigger to the free pad the startup check found,
        saves the macros, and says so. False when the macro or trigger is gone."""
        params = dict(item.params)
        old = (int(params["old_channel"]), int(params["old_note"]))
        for index, macro in enumerate(self.macros):
            if macro.name != params["macro"]:
                continue
            triggers = list(macro.triggers)
            for position, trigger in enumerate(triggers):
                if (trigger.channel, trigger.data1) != old:
                    continue
                triggers[position] = midi_macros.MacroTrigger.create(
                    trigger.event_type, int(params["channel"]), int(params["note"]), trigger.port
                )
                self.macros[index] = dataclasses.replace(macro, triggers=tuple(triggers))
                midi_macros.save_macros(user_paths.macros_dir(), self.macros)
                self._rebuild_macro_menu()
                self._ensure_macro_triggers_listening()
                self.statusBar().showMessage(
                    self.tr("{macro} now plays from {pad}.").format(macro=macro.name, pad=params["pad"]), 8000
                )
                return True
        return False

    def _show_helpful_notes_if_enabled(self) -> None:
        settings = self._layout_settings()
        if settings is not None and not bool(settings.value("ui/helpful_notes_closed", False)):
            self._show_helpful_notes()

    def _persist_helpful_notes_closed(self) -> None:
        settings = self._layout_settings()
        if settings is not None:
            settings.setValue("ui/helpful_notes_closed", True)
            settings.sync()

    def _allow_helpful_notes_next_start(self) -> None:
        settings = self._layout_settings()
        if settings is not None:
            settings.setValue("ui/helpful_notes_closed", False)
            settings.sync()

    @staticmethod
    def _resource_root() -> Path:
        if getattr(sys, "frozen", False):
            return Path(getattr(sys, "_MEIPASS", Path.cwd()))
        return Path(__file__).resolve().parents[3]

    def _open_local_help(self, relative_path: str) -> None:
        path = self._resource_root() / relative_path
        if not path.exists():
            QMessageBox.warning(self, self.tr("Documentation unavailable"), str(path))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _on_os_color_scheme_changed(self, _scheme: object) -> None:
        """Re-apply the stylesheet when the OS flips light/dark, but only while
        the user's theme preference is 'system'."""
        if self.preferences.theme == "system":
            application = QApplication.instance()
            if application is not None:
                apply_theme(application, "system")

    def _turn_routing_on(self) -> None:
        """The MIDI Routing window's banner: the same switch as Preferences →
        Advanced → Enable MIDI routing policies, saved."""
        self.preferences.routing_enabled = True
        self._save_preferences()
        self.midi_routing_view.set_routing_enabled(True)
        self.statusBar().showMessage(self.tr("MIDI routing is on."), 5000)

    # Pages only Expert mode shows (the mapping lists by channel and by deck,
    # the Studio); "By Controller" stays: it's the controller's own picture.
    _EXPERT_PAGES = ("setup", "atelier", "designer", "channel", "deck")  # My controllers opens them by button

    def apply_expert_mode(self) -> None:
        """Simple mode (default) or Expert mode: shows or hides the expert
        pages and menu commands. Nothing is removed, a page a button asks
        for still opens."""
        expert = self.preferences.expert_mode
        simple_mode.apply(expert)  # every view's expert-only widgets
        for key in self._EXPERT_PAGES:
            self.left_tabs.set_page_visible(key, expert)
        for item in self._expert_items:
            item.setVisible(expert)
        self.introduction_view.set_expert_mode(expert)
        self._relayout_menu_corner()  # Simple mode hides buttons: the corner shrinks to the rest
        if getattr(self, "_last_usage", None) is not None:
            self._refresh_controller_columns(self._last_usage)
        else:
            self._apply_my_controllers()

    def _my_controllers(self) -> set[str]:
        """Simple mode: the controllers plugged in and those the open mapping
        is named after; By Controller shows only those (a mapping's notes
        also match models the DJ doesn't own). Empty = show every model
        (Expert mode, or nothing to go by)."""
        if self.preferences.expert_mode:
            return set()
        names = list(catalog.CONTROLLER_NAMES)
        mine = {match.controller.name for port in list_input_ports() for match in catalog.detect_controller(port)}
        if getattr(self, "current_path", None):
            mine |= set(startup_check.controllers_named_in(Path(self.current_path).stem, names))
        return mine

    def _apply_my_controllers(self) -> set[str]:
        """Narrows every controller picker to the DJ's own controllers in
        simple mode (all of them in Expert mode); returns that set."""
        mine = self._my_controllers()
        for view in (self.layout_view, self.deck_layout_view, self.controller_layout_view, self.controller_image_view):
            view.show_only(mine)
        return mine

    def set_expert_mode(self, on: bool) -> None:
        self.preferences.expert_mode = on
        self._save_preferences()
        self.apply_expert_mode()
        self.statusBar().showMessage(
            self.tr("Expert mode on: every tool is shown.") if on else self.tr("Simple mode: the essentials only."),
            6000,
        )

    def _on_preferences(self, tab: str | None = None) -> None:
        dialog = PreferencesDialog(self.preferences, self)
        dialog.backupRequested.connect(self._on_backup_workspace)
        # A restore rewrote preferences.json: close without saving, or OK
        # would overwrite it with this session's preferences.
        dialog.restoreRequested.connect(lambda: self._on_restore_workspace() and dialog.reject())
        if tab:
            # Matched on the untranslated key (tab data), not the shown title.
            for index in range(dialog.tabs.count()):
                if dialog.tabs.tabBar().tabData(index) == tab:
                    dialog.tabs.setCurrentIndex(index)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._save_preferences()
            application = QApplication.instance()
            if application is not None:
                apply_theme(application, self.preferences.theme)
            machine.set_look(self.preferences.live_look)
            machine.set_hardware_choices(self.preferences.hardware_views)
            if getattr(dialog, "dress_controllers_with", None):
                self.surface_designer.dress_all(dialog.dress_controllers_with)
            self._apply_plugin_preferences()
            self.sampler_output.set_device(self.preferences.sampler_output, self.preferences.sampler_first_channel)
            self.apply_deck_follow()
            self.apply_expert_mode()
            self._on_controller_applied(self.introduction_view._controller_combo.currentText())
            self.midi_routing_view.set_routing_enabled(self.preferences.routing_enabled)
            self.controller_setup_view.set_default_file(self.preferences.controller_setup_default_file)
            log_path = self.preferences.log_path or current_log_path()
            log_path = configure_logging(self.preferences.log_level, log_path)
            enable_crash_log(log_path, only_if_enabled=True)
            if self._layout_settings() is not None:
                self._update_plug_in_watch()
            if self.preferences.auto_start_live_monitor and self.config is not None:
                # Turning the setting on with a mapping already loaded starts
                # monitoring immediately, matching "Enable MIDI routing
                # policies" applying right away above -- no-op if already running.
                self.live_monitor_view.ensure_monitoring_started()
            self._refresh_file_actions()
            self.statusBar().showMessage(self.tr("Preferences saved"))

    def _on_sync_controllers(self) -> list[SyncResult]:
        """Sends each controller its sync set for the active scene."""
        sync_sets = self.preferences.active_sync_sets()
        if not sync_sets:
            recorded = (
                self.tr(
                    "No initialization set is recorded for the scene \"{scene}\" and no controller has a Default set."
                ).format(scene=self.preferences.active_sync_scene)
                if self.preferences.controller_sync_sets
                else self.tr("No initialization set is recorded yet.")
            )
            QMessageBox.information(
                self,
                self.tr("No controller sync set"),
                recorded
                + "\n\n"
                + self.tr(
                    "Click ● Rec, press the controls to send at initialization, then click ■ Stop -- or, in "
                    "Controller Setup, start learning, press the controls, then click \"Save as controller sync set\"."
                ),
            )
            return []
        ports = list_output_ports()
        results = self._run_sync(self._aim_sync_sets(sync_sets, ports), ports)
        message = summarize_results(results, _sync_translate)
        warning = self._lights_driven_by_software(results)
        self.statusBar().showMessage(f"{message} · {warning}" if warning else message, 20_000 if warning else 10_000)
        return results

    def _lights_driven_by_software(self, results: list[SyncResult]) -> str:
        """While Serato (say) runs, it lights the controllers it supports from its own state and may
        replace what ⟳ Sync just sent: one line naming them, "" when no such program runs."""
        synced = [result.controller for result in results if result.ok]
        if not synced:
            return ""
        lines = []
        for program in self._find_dj_software():
            if not program.running:
                continue
            driven = [name for name in synced if program.id in _supported_software(name)]
            if driven:
                lines.append(
                    self.tr("{software} is running: it lights {controllers} from its own state and may replace "
                            "the scene's lights.").format(software=program.name, controllers=", ".join(driven))
                )
        return " ".join(lines)

    def _sync_at_startup(self, ports: list[str] | None = None) -> list[SyncResult]:
        """Launch-time Sync: silent when nothing is recorded, status bar only.
        Seeds the plug-in tracker with the same port list, so a controller
        synced here isn't synced again by the first plug-in poll."""
        if ports is None:
            ports = list_output_ports()
        self._plug_in_tracker.seed(ports)
        sync_sets = self.preferences.active_sync_sets()
        if not sync_sets:
            return []
        results = self._run_sync(self._aim_sync_sets(sync_sets, ports), ports)
        self.statusBar().showMessage(summarize_results(results, _sync_translate), 10_000)
        return results

    def _sampler_surfaces(self) -> list:
        """Every surface, with the sounds of the app's active scene (as the pads play them)."""
        from djmidi.atelier import surface as surface_model
        from djmidi.controller_sync import DEFAULT_SCENE

        scene = self.preferences.active_sync_scene
        surfaces = surface_model.load_all(self.surface_designer.directory())
        for surface in surfaces:
            surface.use_sound_scene("" if scene in ("", DEFAULT_SCENE) else scene)
        return surfaces

    def _sampler_tempo(self) -> tuple[float, float] | None:
        """The beat the samplers follow: the MIDI Clock master's (Link, the sound, taps, the tempo set there)."""
        master = self.midi_routing_view.master()
        if master is None or not master.ready:
            return None
        return master.tempo, master.beat

    def _on_pad_sounds_changed(self) -> None:
        self._pad_sound_map = None
        self._step_press_map = None
        self.step_sampler.reload()
        if self._layout_settings() is not None:  # real app only: tests never send MIDI
            self._pad_light_timer.start()  # one relight once the edits settle

    def _start_controller_sync(self) -> None:
        """Launch-time entry point (real app only): the Sync at launch, if
        enabled, then watching for controllers being plugged in."""
        if self.preferences.auto_sync_on_startup:
            self._sync_at_startup()
        self.light_sound_pads()  # after the sync: a pad with a sound keeps its light
        self._update_plug_in_watch()
        if self.preferences.clock_at_launch and self.midi_routing_view.start_clock_at_launch():
            self.statusBar().showMessage(self.tr("MIDI Clock sent to your machines (Preferences)."), 8000)

    def _update_plug_in_watch(self) -> None:
        """Starts or stops the plug-in poll to match the preference. Starting
        it seeds the tracker with what's connected now (without sending), so
        only controllers plugged in from then on are synced."""
        if not self.preferences.auto_sync_on_plug_in and not self.sound_pad_controllers():
            self._plug_in_timer.stop()
            self._plug_in_tracker.reset()
            self._pad_light_tracker.reset()
            return
        if self._plug_in_timer.isActive():
            return
        if not self._plug_in_tracker.seeded:
            self._plug_in_tracker.seed(list_output_ports())
        if not self._pad_light_tracker.seeded:
            self._pad_light_tracker.seed(list_output_ports())
        self._plug_in_timer.start()

    def _poll_plugged_controllers(self) -> list[SyncResult]:
        """Sends a sync set once to each controller whose port just appeared."""
        if self.automations_paused:
            return []  # clean test mode: a controller plugged in meanwhile gets its sync set on resume
        ports = list_output_ports()
        sound_controllers = self.sound_pad_controllers()
        appeared = self._pad_light_tracker.due([ControllerSyncSet(name) for name in sorted(sound_controllers)], ports)
        due = []
        if self.preferences.auto_sync_on_plug_in:
            due = self._plug_in_tracker.due(self._aim_sync_sets(self.preferences.active_sync_sets(), ports), ports)
        results = self._run_sync(due, ports) if due else []
        if appeared:  # after its sync set: a pad with a sound keeps its light
            self.light_sound_pads({sync_set.controller for sync_set in appeared})
        if not due:
            return self._resend_after_software_start(ports)
        self.statusBar().showMessage(self.tr("Plugged in -- ") + summarize_results(results, _sync_translate), 10_000)
        return results

    @staticmethod
    def _serato_running() -> bool:
        from djmidi.library.dj_playlists import SERATO, is_running

        return is_running(SERATO)

    def _serato_answer(self) -> bool | None:
        """Whether Serato runs, read off the GUI thread: listing the processes starts a `ps`, which took 86 s on
        2027-01-02 on a loaded Mac and froze the window meanwhile. A quick answer (50 ms) is used at once; a
        slow one is kept for the next check (None until then)."""
        box = getattr(self, "_serato_box", {})
        if "on" in box:  # the slow answer of the last check
            return box.pop("on")
        thread = getattr(self, "_serato_thread", None)
        if thread is None or not thread.is_alive():
            box: dict[str, bool] = {}
            thread = threading.Thread(target=lambda: box.update(on=self._serato_running()), name="serato-check",
                                      daemon=True)
            self._serato_thread, self._serato_box = thread, box
            thread.start()
        thread.join(0.05)
        return self._serato_box.pop("on", None)

    def _resend_after_software_start(self, ports: list[str]) -> list[SyncResult]:
        """Serato sets up the controllers it supports itself when it starts, over what the scene had set: the
        scene goes again a little after Serato opened (twice, see software_start)."""
        if not self.preferences.auto_sync_on_plug_in:
            return []
        now = time.monotonic()
        watch = self._software_start_watch
        running = self._serato_answer() if watch.check_due(now) else None
        if not watch.feed(running, now):
            return []
        sync_sets = self._aim_sync_sets(self.preferences.active_sync_sets(), ports)
        results = self._run_sync(sync_sets, ports) if sync_sets else []
        self.light_sound_pads()
        _LOGGER.info("Serato started: scene sent again (%d set(s))", len(sync_sets))
        if results:
            self.statusBar().showMessage(
                self.tr("Serato started -- scene sent again: ") + summarize_results(results, _sync_translate), 10_000
            )
        return results

    def _check_for_updates_at_startup(self) -> bool:
        """Launch-time update check: at most once per 24 h, silent unless newer."""
        settings = self._layout_settings()
        if settings is None or not self.preferences.check_for_updates:
            return False
        try:
            last_check = float(settings.value(_LAST_UPDATE_CHECK_SETTINGS_KEY, 0) or 0) or None
        except (TypeError, ValueError):
            last_check = None
        if not is_check_due(last_check, datetime.now(UTC).timestamp()):
            return False
        return self._update_checker.start(manual=False)

    def _on_check_for_updates(self) -> None:
        if not self._update_checker.start(manual=True):
            self.statusBar().showMessage(self.tr("Already checking for updates..."), 5_000)
            return
        self.statusBar().showMessage(self.tr("Checking for updates..."))

    def _problem_report_context(self) -> ReportContext:
        """Facts for Help → Report a Problem: versions, the plugins enabled in
        Preferences and the log tail — never mapping or library content."""
        controllers = [
            definition.name
            for definition in catalog.all_controller_definitions()
            if self.preferences.is_enabled(definition.plugin_id or definition.name)
        ]
        softwares = [
            definition.name
            for definition in software.all_definitions()
            if self.preferences.is_enabled(definition.plugin_id)
        ]
        log_path = current_log_path() or default_log_path()
        return collect_context(
            app_version=current_version(),
            qt_version=f"{qVersion()} (PySide6 {PySide6.__version__})",
            controller_plugins=controllers,
            software_plugins=softwares,
            log_path=log_path if log_path.exists() else None,
        )

    def _on_midi_latency_test(self) -> None:
        # Non-modal and kept alive: a test can run while the user keeps working,
        # and reopening shows the same dialog with its last result.
        dialog = getattr(self, "_latency_dialog", None)
        if dialog is None:
            dialog = self._latency_dialog = MidiLatencyDialog(self)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _ensure_remote_mix(self) -> RemoteMixDialog:
        """The Mix Together content, built inside its tab on first use and kept alive."""
        dialog = getattr(self, "_remote_mix_dialog", None)
        if dialog is None:
            dialog = RemoteMixDialog(self._remote_mix_page, ensure_listening=self._ensure_learn_listening)
            dialog.setWindowFlags(Qt.WindowType.Widget)
            self._remote_mix_page.layout().addWidget(dialog)
            dialog.show()
            self._remote_mix_dialog = dialog
            dialog.sound_panel.listen_to_controller()
            dialog.surface_panel.designerRequested.connect(
                lambda: self.left_tabs.setCurrentIndex(self._tab_indexes["designer"])
            )
        return dialog

    def _on_play_surface_together(self, name: str) -> RemoteMixDialog:
        """Designer → This surface → Play it with other DJs: Mix Together, that surface picked."""
        dialog = self._on_remote_mix_test()
        dialog.surface_panel.pick(name)
        return dialog

    def _on_tab_for_remote_mix(self, index: int) -> None:
        if index == self._tab_indexes.get("mix"):
            self._ensure_remote_mix()

    def _on_remote_mix_test(self) -> RemoteMixDialog:
        """Tools → Mix Together…: the Mix Together tab."""
        self.left_tabs.setCurrentIndex(self._tab_indexes["mix"])
        return self._ensure_remote_mix()

    def _on_report_problem(self) -> None:
        dialog = ReportProblemDialog(self._problem_report_context(), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        if dialog.last_inlined:
            self.statusBar().showMessage(
                self.tr("Problem report copied to the clipboard and opened as a GitHub issue."), 10_000
            )
        else:
            self.statusBar().showMessage(
                self.tr("The report was too long for the link: it's on your clipboard — paste it into the issue."),
                15_000,
            )

    def _on_update_check_finished(self, release: ReleaseInfo | None, manual: bool) -> None:
        local = current_version()
        newer = release is not None and is_newer(release.version, local)
        if release is not None:
            # Only a successful check counts toward the daily limit, so an
            # offline launch tries again next time.
            settings = self._layout_settings()
            if settings is not None:
                settings.setValue(_LAST_UPDATE_CHECK_SETTINGS_KEY, datetime.now(UTC).timestamp())
        if manual:
            self.statusBar().clearMessage()
        if newer:
            version = ".".join(map(str, release.version))
            self._update_label.setText(
                '<a href="{url}">{text}</a>'.format(
                    url=release.url, text=self.tr("Update available: v{version}").format(version=version)
                )
            )
            self._update_label.setToolTip(
                self.tr("Open the {tag} release page in your browser").format(tag=release.tag)
            )
            self._update_label.show()
            self.statusBar().showMessage(
                self.tr("DJ MIDI Studio v{version} is available (you have v{local}).").format(
                    version=version, local=local
                ),
                15_000,
            )
            if not manual:
                self._maybe_show_whats_new(release)
        if not manual:
            return
        title = self.tr("Check for Updates")
        if release is None:
            QMessageBox.information(
                self,
                title,
                self.tr("Couldn't reach GitHub to check for a new version. Check your connection and try again."),
            )
        elif newer:
            answer = QMessageBox.question(
                self,
                title,
                self.tr(
                    "DJ MIDI Studio v{version} is available (you have v{local}).\n\n"
                    "Open the release page to download it?"
                ).format(version=".".join(map(str, release.version)), local=local),
            )
            if answer == QMessageBox.StandardButton.Yes:
                QDesktopServices.openUrl(QUrl(release.url))
        elif local is None:
            QMessageBox.information(
                self,
                title,
                self.tr("The latest release is {tag}, but this copy's own version is unknown.").format(
                    tag=release.tag
                ),
            )
        else:
            QMessageBox.information(
                self,
                title,
                self.tr("You're up to date (v{local}, latest release {tag}).").format(local=local, tag=release.tag),
            )

    def _maybe_show_whats_new(self, release: ReleaseInfo) -> bool:
        """Shows the full release notes once per newly detected version
        (issue #409), from a silent background check -- a manual check
        already asks its own question. False when there is nothing new to
        announce (already shown for this version, or no settings to
        remember it in, i.e. the test suite)."""
        settings = self._layout_settings()
        if settings is None:
            return False
        version = ".".join(map(str, release.version))
        if settings.value(_LAST_ANNOUNCED_VERSION_SETTINGS_KEY, "") == version:
            return False
        settings.setValue(_LAST_ANNOUNCED_VERSION_SETTINGS_KEY, version)
        self.whats_new_dialog_factory(release, self).exec()
        return True

    def _on_record_toggled(self, recording: bool) -> None:
        if recording:
            self._start_recording()
        else:
            self._stop_recording()

    def _start_recording(self) -> None:
        self._record_events = []
        # Windows lets one client only open a MIDI input: record the ports the
        # Live Monitor already listens on from its stream (like MIDI Learn)
        # and open only the others.
        shared = list(self.live_monitor_view.listening_input_ports())
        self._record_shared_ports = frozenset(shared)
        opened, failed = list(shared), []
        # Two identical units can share a port name on macOS; it opens once.
        for name in dict.fromkeys(list_input_ports()):
            if name in self._record_shared_ports:
                continue
            try:
                self._record_monitor.open_input(name)
            except Exception as exc:  # noqa: BLE001 - one busy port must not block the others
                _LOGGER.warning("Record: cannot open MIDI input %r: %s", name, exc)
                failed.append(name)
                continue
            opened.append(name)
        if not opened:
            QMessageBox.warning(
                self,
                self.tr("Cannot record"),
                self.tr(
                    "None of the MIDI inputs could be opened ({ports}): another program, or the "
                    "Live Monitor, may be using them."
                ).format(ports=", ".join(failed))
                if failed
                else self.tr("No MIDI input could be opened: is a controller connected?"),
            )
            self._record_shared_ports = frozenset()
            self._record_button.blockSignals(True)
            self._record_button.setChecked(False)
            self._record_button.blockSignals(False)
            return
        self._record_button.setText(self.tr("■ Stop"))
        self._relayout_menu_corner()
        # Issue #307: the recording depends on which ports the Live Monitor
        # holds right now, so freeze them until ■ Stop (an auto-start on a
        # mapping load waits for it too).
        self.live_monitor_view.set_locked(
            self.tr("● Rec is recording: the Live Monitor keeps its current inputs until you click ■ Stop")
        )
        self._record_timer.start()
        _LOGGER.info("Record: listening on %s", opened)
        self.statusBar().showMessage(
            self.tr(
                "Recording on {count} MIDI input(s): press the controls to send at initialization, "
                "then click ■ Stop (macros and MIDI Learn are paused meanwhile)"
            ).format(count=len(opened))
            + (self.tr(" (couldn't open: {ports})").format(ports=", ".join(failed)) if failed else "")
        )

    def _poll_recording(self) -> None:
        self._record_events.extend(self._record_monitor.poll())

    def _stop_recording(self) -> list[ControllerSyncSet]:
        self._record_timer.stop()
        self._poll_recording()
        self._record_monitor.close_all()
        self._record_shared_ports = frozenset()
        self.live_monitor_view.set_locked(None)
        self._record_button.setText(self.tr("● Rec"))
        self._relayout_menu_corner()
        scene = self.preferences.active_sync_scene
        recorded, collapsed_by_port = recorded_sync_sets(self._record_events, self._controller_name_for_port)
        self._record_events = []
        # Only recognized controllers: a loopback bus (IAC Driver) or another
        # program's virtual port would otherwise be replayed at every launch.
        # An unknown device records through Controller Setup instead.
        ignored = [sync_set.output_port for sync_set in recorded if not self._controller_name_for_port(sync_set.output_port)]
        recorded = [sync_set for sync_set in recorded if sync_set.output_port not in ignored]
        if ignored:
            _LOGGER.info("Record: ignored unrecognized port(s) %s", ignored)
        if not recorded:
            self.statusBar().showMessage(
                self.tr("Recording stopped: no MIDI note/CC received from a recognized controller, nothing saved")
                + (
                    self.tr(" (ignored: {ports}; use Controller Setup for these)").format(ports=", ".join(ignored))
                    if ignored
                    else ""
                ),
                10_000,
            )
            return []
        # A press and its release replayed to the controller would leave its light off: keep it lit.
        sync_sets = [
            sync_set.with_messages(lights_left_on(sync_set.controller, sync_set.messages)).in_scene(scene)
            for sync_set in recorded
        ]
        stored = {
            sync_set.controller: existing
            for sync_set in sync_sets
            if (existing := self.preferences.sync_set_for(sync_set.controller, scene)) is not None
        }
        if stored:
            reply = QMessageBox.question(
                self,
                self.tr("Replace sync sets"),
                self.tr("Replace the sync set(s) already stored for:")
                + "\n"
                + "\n".join(
                    self.tr("{name} ({count} message(s))").format(name=existing.label, count=len(existing.messages))
                    for existing in stored.values()
                )
                + "\n\n"
                + self.tr("No keeps them; what you recorded on other controllers is saved either way."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                # Declining keeps those sets; it's no reason to drop the
                # recording of a controller that had none.
                sync_sets = [sync_set for sync_set in sync_sets if sync_set.controller not in stored]
                if not sync_sets:
                    self.statusBar().showMessage(
                        self.tr("Recording discarded: the stored sync set(s) were kept"), 10_000
                    )
                    return []
        stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
        for sync_set in sync_sets:
            if (previous := stored.get(sync_set.controller)) is not None:
                try:  # the replaced set stays in Sync/_replaced: a new recording never loses the previous one
                    sync_store.keep_replaced(user_paths.sync_dir(), previous, stamp)
                except OSError:
                    _LOGGER.warning("Cannot keep a copy of the replaced sync set %s", previous.label, exc_info=True)
            self.preferences.set_sync_set(sync_set)
        self._save_preferences()
        self._say_sync_goes_to_the_controller(sync_sets)
        collapsed = sum(collapsed_by_port.get(sync_set.output_port, 0) for sync_set in sync_sets)
        self.statusBar().showMessage(
            self.tr("Sync set(s) saved: ")
            + ", ".join(
                self.tr("{name} ({count} msg)").format(name=sync_set.label, count=len(sync_set.messages))
                for sync_set in sync_sets
            )
            + (self.tr("; {count} CC message(s) collapsed to their last value").format(count=collapsed) if collapsed else "")
            + (self.tr(" (ignored unrecognized: {ports})").format(ports=", ".join(ignored)) if ignored else ""),
            10_000,
        )
        return sync_sets

    def _say_sync_goes_to_the_controller(self, sync_sets: list[ControllerSyncSet]) -> list[str]:
        """A controller driven by the DJ software itself (the XDJ-XZ, the DDJ-XP2 in Serato) does nothing with
        its own presses sent back to it: ⟳ Sync then only lights it. Said once per recording, plainly
        (2026-12-29: the maintainer recorded deck and pad settings expecting ⟳ Sync to set them in Serato)."""
        from djmidi.software import _registry as software_registry

        names = {definition.plugin_id: definition.name for definition in software_registry.all_definitions()}
        native = sorted(
            {
                f"{sync_set.label} ({', '.join(names.get(program, program) for program in software)})"
                for sync_set in sync_sets
                if (software := _supported_software(sync_set.controller))
            }
        )
        if not native or not self.isVisible():
            return native
        QMessageBox.information(
            self,
            self.tr("Sync sends to the controller"),
            self.tr(
                "⟳ Sync sends what you recorded back to the controller itself (its lights and start-up messages). "
                "These controllers are driven by your DJ software directly:\n{controllers}\n\n"
                "Their recorded presses won't change anything in the DJ software (pad mode, deck, effects): "
                "set those in the DJ software, or with a macro learnt there."
            ).format(controllers="\n".join(native)),
        )
        return native

    @staticmethod
    def _controller_name_for_port(port: str) -> str:
        """The catalog controller behind a MIDI port, or "" (a recorded set
        is then named after the port). Only a match on the controller's own
        name or port names counts: a manufacturer-only match (score 75) says
        who made the device, not which one it is -- "Pioneer DJ DDJ-400"
        would otherwise be filed as the DDJ-XP2's set, replacing it and, while
        that port is gone, sending its messages to a connected DDJ-XP2."""
        matches = catalog.detect_controller(port, include_disabled=True)
        # Disabled plugins count too: the name is stored, and must not change
        # (a second set for the same device) when one is switched off.
        exact = [match for match in matches if match.score >= 100]
        return exact[0].controller.name if exact else ""

    def _run_sync(self, sync_sets, ports):
        """run_sync, through the DJ software for a controller the app relays (see _sync_port_opener)."""
        if self.deck_follower is None:
            return run_sync(sync_sets, ports)
        return run_sync(sync_sets, ports, port_opener=self._sync_port_opener)

    def _sync_port_opener(self, port: str):
        """Where a sync set's messages go: to the controller (its lights), or, for a controller the app relays to the
        DJ software (the DDJ-XP2 following the XDJ-XZ), to the software as presses, so the software really turns the
        effect, the sync, the pad mode on and lights the controller itself (live test 2026-12-26)."""
        from contextlib import contextmanager

        from djmidi.deck_follow import FOLLOW_PORT_NAME
        from djmidi.midi_io import build_midi_message, open_midi_output

        follower = self.deck_follower
        if follower is None or port == FOLLOW_PORT_NAME:
            return open_midi_output(port)
        if not follower.follow.is_follower(port):
            return self._also_pressed_in_serato(port, open_midi_output(port), follower)

        @contextmanager
        def to_software():
            messages: list[list[int]] = []

            def send(*, event_type: str, channel_1_based: int, data1: int, data2: int) -> None:
                messages.append(build_midi_message(
                    event_type=event_type, channel_1_based=channel_1_based, data1=data1, data2=data2
                ).bytes())

            yield send
            follower.press_in_software(messages)

        return to_software()

    def add_serato_presses(self, preset: str, folder: Path | None = None) -> Path | None:
        """On the DJ's click: writes "<preset> + DJ MIDI Studio" next to their Serato mapping (which stays as it
        is), with the triggers the app sends to press SYNC in Serato, and says how to load it."""
        from djmidi import serato_check, serato_sync_presses

        folder = folder if folder is not None else serato_check.serato_midi_folder()
        try:
            path = serato_sync_presses.write_copy(folder, preset)
        except OSError as error:
            QMessageBox.warning(self, self.tr("Serato mapping"), self.tr("Not written: {error}").format(error=error))
            return None
        _LOGGER.info("Serato presses: wrote %s", path)
        QMessageBox.information(
            self,
            self.tr("Serato mapping"),
            self.tr(
                "Written: {name}. Your own mapping is unchanged.\n\nIn Serato, open Setup, MIDI, select "
                "DJ MIDI Studio Follow, pick {name} under MIDI Presets and click Load. A sync then presses SYNC in "
                "Serato itself."
            ).format(name=path.stem),
        )
        return path

    @staticmethod
    def _also_pressed_in_serato(port: str, output, follower):
        """The controller's lights as before, and the presses Serato must make itself (SYNC of the XDJ-XZ, which
        Serato plays over HID and never hears from a sync) sent to it on the follow port (live test 2026-12-27)."""
        from contextlib import contextmanager

        from djmidi import serato_sync_presses
        from djmidi.midi_io import build_midi_message

        controller = startup_check.controller_of_port(port)
        if controller is None:
            return output

        @contextmanager
        def both():
            sent: list[tuple[str, int, int, int]] = []
            with output as send_to_controller:

                def send(*, event_type: str, channel_1_based: int, data1: int, data2: int) -> None:
                    send_to_controller(
                        event_type=event_type, channel_1_based=channel_1_based, data1=data1, data2=data2
                    )
                    sent.append((event_type, channel_1_based, data1, data2))

                yield send
            presses = serato_sync_presses.serato_presses(controller, sent)
            if presses:
                follower.send_to_software(
                    [
                        build_midi_message(
                            event_type="Note On", channel_1_based=channel, data1=note, data2=velocity
                        ).bytes()
                        for channel, note, velocity in presses
                    ]
                )

        return both()

    def _aim_sync_sets(self, sync_sets: list[ControllerSyncSet], ports: list[str]) -> list[ControllerSyncSet]:
        """The sets to send, each one its names can't place among ``ports``
        aimed at the single connected output detected as its catalog
        controller. A set records its input port, but Windows numbers the
        input and output lists separately and renumbers them as devices come
        and go ("CMD Micro 0" recorded, "CMD Micro 2" now), some devices name
        the two differently, and a catalog name may not appear in the port
        name at all ("Behringer CMD Micro"). Stored sets stay as recorded."""
        aimed = []
        for sync_set in sync_sets:
            if resolve_output_port(sync_set, ports) is None:
                same = [port for port in ports if self._controller_name_for_port(port) == sync_set.controller]
                if len(same) == 1:
                    sync_set = ControllerSyncSet(sync_set.controller, same[0], sync_set.messages, sync_set.scene)
            # Sets recorded before ● Rec kept lights lit hold press + release pairs: send them lit.
            aimed.append(sync_set.with_messages(lights_left_on(sync_set.controller, sync_set.messages)))
        return aimed

    def _relayout_menu_corner(self) -> None:
        """QMenuBar sizes its corner widget when it is set, shown or the bar
        resized -- not when the corner's contents grow ("● Rec" → "■ Stop", a
        longer scene name) -- so set it again; otherwise a neighbour stays
        squeezed below its minimum until the window is next resized."""
        corner = getattr(self, "_menu_corner", None)
        if corner is not None:
            corner.adjustSize()  # shrinks too, when buttons are hidden (Simple mode)
            self.menuBar().setCornerWidget(corner, Qt.Corner.TopRightCorner)

    def _on_sync_set_save_requested(self, sync_set: ControllerSyncSet) -> None:
        # Controller Setup records into the active scene, like ● Rec.
        sync_set = sync_set.in_scene(self.preferences.active_sync_scene)
        existing = self.preferences.sync_set_for(sync_set.controller, sync_set.scene)
        if existing is not None:
            reply = QMessageBox.question(
                self,
                self.tr("Replace sync set"),
                self.tr(
                    "Replace the {old}-message sync set already stored for {name} with this {new}-message recording?"
                ).format(old=len(existing.messages), name=sync_set.label, new=len(sync_set.messages)),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        self.preferences.set_sync_set(sync_set)
        self._save_preferences()
        self.statusBar().showMessage(
            self.tr("Sync set saved for {name} ({count} message(s))").format(
                name=sync_set.label, count=len(sync_set.messages)
            ),
            10_000,
        )

    def _on_pad_colours_save_requested(self, controller: str, colours: dict) -> ControllerSyncSet | None:
        """A Controller Emulator's painted pad colours (issue #232): merged
        into the controller's sync set for the active scene -- each pad's
        previous colour message is replaced, everything else in the set is
        kept, so no confirmation is needed."""
        palette = pad_colours.palette_for(controller)
        if palette is None or not colours:
            return None
        scene = self.preferences.active_sync_scene
        sync_set = pad_colours.merge_into_sync_set(
            palette, self.preferences.sync_set_for(controller, scene), colours, scene
        )
        self.preferences.set_sync_set(sync_set)
        self._save_preferences()
        self._reload_emulator_pad_colours()
        self.statusBar().showMessage(
            self.tr("{pads} pad colour(s) saved in the sync set for {name} ({count} message(s))").format(
                pads=len(colours), name=sync_set.label, count=len(sync_set.messages)
            ),
            10_000,
        )
        return sync_set

    def _on_atelier_save_requested(self, sync_set: ControllerSyncSet) -> None:
        """The Atelier's scene, stored as that controller's sync set for its
        scene (the set is rebuilt from the scene, keeping every message the
        Atelier didn't recognise, so no confirmation is needed)."""
        self.preferences.set_sync_set(sync_set)
        self._save_preferences()
        self._reload_emulator_pad_colours()
        self._journey_tab_step_saved()
        self.statusBar().showMessage(
            self.tr("Atelier scene saved in the sync set for {name} ({count} message(s))").format(
                name=sync_set.label, count=len(sync_set.messages)
            ),
            10_000,
        )

    def _on_atelier_send_requested(self, sync_set: ControllerSyncSet | None) -> list[SyncResult]:
        """Sends the Atelier's scene to its controller now, unsaved."""
        if sync_set is None:
            return []
        ports = list_output_ports()
        results = self._run_sync(self._aim_sync_sets([sync_set], ports), ports)
        self.statusBar().showMessage(summarize_results(results, _sync_translate), 10_000)
        return results

    def _on_atelier_send_all_requested(self, sync_sets: list[ControllerSyncSet]) -> list[SyncResult]:
        """Sends the Atelier's scene to every controller it covers (issue #427)."""
        sets = [sync_set for sync_set in sync_sets if sync_set is not None]
        if not sets:
            return []
        ports = list_output_ports()
        results = self._run_sync(self._aim_sync_sets(sets, ports), ports)
        self.statusBar().showMessage(summarize_results(results, _sync_translate), 10_000)
        return results

    def _on_atelier_software_send_requested(self, sync_set: ControllerSyncSet | None) -> list[SyncResult]:
        """Sends the Atelier scene's taps to the DJ software's port, and only
        there: a port that went away must not fall back to the controller
        (run_sync's name matching), which would toggle nothing in the software."""
        ports = list_output_ports()
        if sync_set is None or sync_set.output_port not in ports:
            self.statusBar().showMessage(self.tr("That MIDI port is no longer connected."), 10_000)
            return []
        results = run_sync([sync_set], [sync_set.output_port])
        self.statusBar().showMessage(summarize_results(results, _sync_translate), 10_000)
        return results

    def _on_atelier_macros_saved(self, macros: list) -> None:
        """The Atelier's Macros tab saved (issue #428): stored like Manage Macros."""
        self.macros = list(macros)
        midi_macros.save_macros(user_paths.macros_dir(), self.macros)
        self._rebuild_macro_menu()
        self._ensure_macro_triggers_listening()
        self.statusBar().showMessage(self.tr("{count} macro(s) saved").format(count=len(self.macros)), 5000)

    def _reload_emulator_pad_colours(self) -> None:
        """Every open Controller Emulator re-reads its saved pad colours."""
        for dock in self._emulator_docks.values():
            view = dock.widget()
            if isinstance(view, ControllerEmulatorView):
                view.reload_pad_colours()

    _NEW_SCENE_DATA = "\x00new-scene"

    def _refresh_sync_scene_combo(self) -> None:
        """Fills the scene combo: every scene in use (plus the active one,
        which may not have a set yet), then "New scene…"."""
        combo = self._sync_scene_combo
        active = self.preferences.active_sync_scene
        if hasattr(self, "atelier_view"):
            self.atelier_view.refresh_scenes()
            self.atelier_view.scene_combo.setCurrentText(active)  # one scene for everything: the one at the top
        combo.blockSignals(True)
        combo.clear()
        for name in scene_names(self.preferences.controller_sync_sets, active):
            combo.addItem(name, name)
        combo.insertSeparator(combo.count())
        combo.addItem(self.tr("New scene…"), self._NEW_SCENE_DATA)
        combo.setCurrentIndex(max(combo.findData(active), 0))
        combo.blockSignals(False)
        self._relayout_menu_corner()

    def _on_sync_scene_activated(self, index: int) -> None:
        data = self._sync_scene_combo.itemData(index)
        if data == self._NEW_SCENE_DATA:
            name, accepted = QInputDialog.getText(
                self, self.tr("New sync scene"), self.tr("Scene name (e.g. Tek, DnB, Warm-up):")
            )
            if not accepted or not name.strip():
                self._refresh_sync_scene_combo()  # back to the active scene
                return
            data = name
        self._set_active_sync_scene(str(data))

    def _set_active_sync_scene(self, scene: str) -> list[SyncResult]:
        """Makes ``scene`` active (persisted). By default nothing is sent --
        ⟳ Sync does that, so switching scenes mid-set never surprises a
        controller -- unless "Sync when switching scene" (issue #212) is on:
        then an actual change sends the new scene's sets right away, silently
        like the launch-time Sync (status bar only, no dialog without sets).
        Re-picking the scene that is already active sends nothing."""
        scene = normalize_scene(scene)
        changed = scene != self.preferences.active_sync_scene
        self.preferences.active_sync_scene = scene
        self._save_preferences()
        if changed:
            self._reload_emulator_pad_colours()
            self.surface_designer.fill_sound_scenes(scene)  # the Designer shows the scene's pad sounds
            self._on_pad_sounds_changed()  # the pads play this scene's sounds
        message = self.tr("Sync scene: {scene}").format(scene=scene)
        results: list[SyncResult] = []
        if changed and self.preferences.sync_on_scene_switch:
            sync_sets = self.preferences.active_sync_sets()
            if sync_sets:
                ports = list_output_ports()
                results = self._run_sync(self._aim_sync_sets(sync_sets, ports), ports)
                message += f" -- {summarize_results(results, _sync_translate)}"
        self.statusBar().showMessage(message, 10_000 if results else 5_000)
        return results

    def _apply_plugin_preferences(self) -> None:
        controller_ids = {
            definition.plugin_id or definition.name
            for definition in catalog.all_controller_definitions()
            if self.preferences.is_enabled(definition.plugin_id or definition.name)
        }
        software_ids = {
            definition.plugin_id
            for definition in software.all_definitions()
            if self.preferences.is_enabled(definition.plugin_id)
        }
        software.set_enabled_plugin_ids(software_ids)
        # The Tools-menu "Show all controllers" override wins over the
        # per-controller Preferences checkboxes without discarding them —
        # unticking it restores exactly this enabled set.
        catalog.set_enabled_plugin_ids(None if self._show_all_controllers else controller_ids)

    def _on_performance_mode_toggled(self, checked: bool) -> None:
        self._performance_mode = checked
        if checked:
            self._performance_saved_ratios = dict(self._pair_ratio_by_id)
            for splitter in self._pair_splitters:
                self._pair_ratio_by_id[id(splitter)] = _PERFORMANCE_TREE_RATIO
                self._set_pair_ratio(splitter, _PERFORMANCE_TREE_RATIO)
        else:
            if self._performance_saved_ratios is not None:
                self._pair_ratio_by_id.update(self._performance_saved_ratios)
            self._performance_saved_ratios = None
            for splitter in self._pair_splitters:
                ratio = self._pair_ratio_by_id.get(id(splitter), 0.5)
                self._set_pair_ratio(splitter, ratio)
        zoom = _PERFORMANCE_ZOOM_FACTOR if checked else 1.0
        for view in (self.layout_view, self.deck_layout_view, self.controller_layout_view):
            view.set_zoom(zoom)
        self.statusBar().showMessage(
            self.tr("Performance mode on — tree hidden, layout enlarged")
            if checked
            else self.tr("Performance mode off")
        )

    def _on_stage_mode_toggled(self, checked: bool) -> None:
        """Open or close the full-screen Stage Mode window (issue #230). It
        shows the controller of the first open emulator, else the one the
        Controller Images tab shows, and starts live monitoring (a no-op when a
        session already runs) since a stage view without live input would
        be empty."""
        if checked:
            if self._stage_window is not None:
                return
            controller = next(
                (view.current_controller() for view in self._emulator_views()),
                self.controller_image_view.current_controller_name(),
            )
            window = StageWindow(
                config_provider=lambda: self.config,
                initial_controller=controller,
                set_provider=self._stage_set,
                set_index=self._stage_set_index,
                suggestion_provider=self._stage_suggestions,
            )
            window.closed.connect(self._on_stage_window_closed)
            window.on_air.lampClicked.connect(lambda key: key in ("sounds", "test_mode") and self._on_air_lamp_clicked(key))
            self._stage_window = window
            view = self.live_monitor_view
            window.set_deck_alert("\n".join(alert for alert in (view.deck_alert, view.machine_alert) if alert))
            window.showFullScreen()
            self.live_monitor_view.ensure_monitoring_started()
            self.statusBar().showMessage(self.tr("Stage mode on — press Esc to exit"))
        elif self._stage_window is not None:
            # close() emits closed -> _on_stage_window_closed, which clears
            # the reference and unchecks the action (already unchecked here).
            self._stage_window.close()

    def _stage_set(self):
        """The set prepared in Music Library → Set, for Stage Mode (issue
        #366); opens the library index if the tab wasn't shown yet."""
        try:
            self.music_library_view.ensure_open()
        except Exception:
            _LOGGER.warning("Could not open the music library for Stage Mode's set", exc_info=True)
            return (), ()
        panel = self.music_library_view.set_panel
        return panel.tracks, panel.transitions

    def _stage_suggestions(self, current: SetTrack, set_paths: set[str]) -> list[SetTrack]:
        """Library tracks that mix after `current`, within the set panel's own
        BPM tolerance. The rows' SetTracks are cached per loaded row list."""
        rows = self.music_library_view.table_model.rows()
        key = (len(rows), id(self.music_library_view.table_model._rows))
        if self._stage_candidates_key != key:
            self._stage_candidates = [set_track_from_row(row) for row in rows]
            self._stage_candidates_key = key
        tolerance = self.music_library_view.set_panel.tolerance_spin.value()
        return suggest_next_tracks(current, self._stage_candidates, set_paths, tolerance)

    def _on_deck_alert(self, _text: str = "") -> None:
        """Two controllers play different decks (or agree again), or a machine went
        away during a recorded set: a big line in Stage Mode and a small window over
        every app, Serato included, while it lasts (#550)."""
        view = self.live_monitor_view
        self._update_deck_light_cue()
        text = "\n".join(alert for alert in (view.deck_alert, view.machine_alert) if alert)
        if self._stage_window is not None:
            self._stage_window.set_deck_alert(text)
        blink = getattr(self, "_deck_alert_blink", None)
        if blink is None:
            blink = self._deck_alert_blink = QTimer(self)
            blink.setInterval(500)
            blink.timeout.connect(self._blink_deck_alert)
        if not text:
            blink.stop()
            if self._deck_alert_toast is not None:
                self._deck_alert_toast.hide()
            return
        from djmidi.gui.remote_mix_signals import SignalToast

        if self._deck_alert_toast is None:
            self._deck_alert_toast = SignalToast(self)
        self._deck_alert_lit = True
        self._deck_alert_toast.show_text(text, self._deck_alert_style())
        blink.start()

    def _update_deck_light_cue(self) -> None:
        """The DDJ-XP2's DECK 3/4 light blinks on each side where it isn't on the XDJ-XZ's deck, and shows its
        real deck again once it is (`deck_layers.light_cues`, captured 2026-12-30). One output per controller is
        kept open while it blinks: never opened per message (a CoreMIDI client each time, #834)."""
        from djmidi.deck_layers import deck_light_messages

        layers = self.live_monitor_view.deck_layers
        cues = layers.light_cues() if self.preferences.deck_light_cue else {}
        previous = getattr(self, "_deck_light_cues", {})
        self._deck_light_cues = cues
        for controller, side in set(previous) - set(cues):  # agrees again: the light shows its real deck
            deck = layers.decks.get(controller, {}).get(side, 1 if side == "left" else 2)
            self._send_deck_light(controller, deck_light_messages(controller, side, deck in (3, 4)))
        timer = getattr(self, "_deck_light_timer", None)
        if cues:
            if timer is None:
                timer = self._deck_light_timer = QTimer(self)
                timer.setInterval(400)
                timer.timeout.connect(self._blink_deck_light)
            self._deck_light_phase = False
            if not timer.isActive():
                timer.start()
            self._blink_deck_light()
            return
        if timer is not None:
            timer.stop()
        for output in getattr(self, "_deck_light_outputs", {}).values():
            try:
                output.close()
            except Exception:
                _LOGGER.debug("Closing a deck light output failed", exc_info=True)
        self._deck_light_outputs = {}

    def _blink_deck_light(self) -> None:
        from djmidi.deck_layers import deck_light_messages

        self._deck_light_phase = not getattr(self, "_deck_light_phase", False)
        for controller, side in getattr(self, "_deck_light_cues", {}):
            self._send_deck_light(controller, deck_light_messages(controller, side, self._deck_light_phase))

    def _send_deck_light(self, controller: str, messages: list[tuple[str, int, int, int]]) -> None:
        from djmidi import midi_io
        from djmidi.deck_layers import controller_for_port

        outputs = self.__dict__.setdefault("_deck_light_outputs", {})
        output = outputs.get(controller)
        try:
            if output is None:
                port = next((name for name in list_output_ports() if controller_for_port(name) == controller), None)
                if port is None:
                    return
                output = outputs[controller] = midi_io.open_output(port)
            for event_type, channel, number, value in messages:
                message = midi_io.build_midi_message(
                    event_type=event_type, channel_1_based=channel, data1=number, data2=value
                )
                output.send(message)
                midi_io.notify_sent(output.name, list(message.bytes()))
        except Exception:
            _LOGGER.info("Deck light of %s not sent", controller, exc_info=True)
            outputs.pop(controller, None)

    def _deck_alert_style(self) -> str:
        """Red, like the REC lamps: filled when lit, outlined when not."""
        from djmidi.gui import theme
        from djmidi.gui.on_air import _RED

        red = _RED.get(theme.current_mode(), _RED["dark"])
        lit = getattr(self, "_deck_alert_lit", True)
        background, colour = (red, "#ffffff") if lit else (theme.colors()["panel_bg"], red)
        return (
            f"QFrame#remoteSignalToast {{ background: {background}; border: 4px solid {red}; border-radius: 12px; }}"
            f"QLabel#remoteSignal {{ font-size: 30px; font-weight: 800; color: {colour}; padding: 14px 24px; "
            f"background: transparent; border: none; }}"
        )

    def _blink_deck_alert(self) -> None:
        toast = self._deck_alert_toast
        if toast is None or not toast.isVisible():
            self._deck_alert_blink.stop()
            return
        self._deck_alert_lit = not getattr(self, "_deck_alert_lit", True)
        toast.setStyleSheet(self._deck_alert_style())

    def _on_stage_window_closed(self) -> None:
        window = self._stage_window
        self._stage_window = None
        if window is not None:
            # Reopening Stage Mode this session resumes at the same track.
            self._stage_set_index = window.set_index
        if window is not None:
            window.deleteLater()
        if self._stage_mode_action.isChecked():
            self._stage_mode_action.setChecked(False)
        self.statusBar().showMessage(self.tr("Stage mode off"))

    def _on_left_tab_changed(self, index: int) -> None:
        """Show the edit / validation column only on the tree tabs; the
        Dashboard's music card is refreshed when it shows."""
        # Golden rule: no search / edit / validation column before there's a
        # mapping to search, edit or validate -- the no-mapping hint gets the room.
        self._right_splitter.setVisible(index in self._editing_tab_indexes and self.config is not None)
        if index == self._tab_indexes.get("intro"):
            self._refresh_dashboard_library()

    def _refresh_dashboard_library(self) -> None:
        library = self.music_library_view
        if getattr(library, "_db", None) is None:
            self.introduction_view.set_library_summary(None, None)
            return
        self.introduction_view.set_library_summary(library.table_model.rowCount(), library.playlist_list.count())

    def _on_show_all_controllers_toggled(self, checked: bool) -> None:
        self._show_all_controllers = checked
        settings = self._layout_settings()
        if settings is not None:
            settings.setValue("view/show_all_controllers", checked)
        self._apply_plugin_preferences()
        # Repopulate every controller combo/tree from the now-changed registry.
        self._on_controller_applied(self.introduction_view._controller_combo.currentText())
        self.statusBar().showMessage(
            self.tr("Showing all controllers") if checked else self.tr("Showing enabled controllers only")
        )

    def _on_intro_drilldown_requested(self, target: str, controller_name: str) -> None:
        if target in self._tool_docks:
            self._show_tool_dock(target)
            return
        self.layout_view.set_controller(controller_name)
        self.deck_layout_view.set_controller(controller_name)
        self.controller_layout_view.set_controller(controller_name)
        self.controller_image_view.set_controller(controller_name)
        target_index = self._tab_indexes.get(target)
        if target_index is not None:
            self.left_tabs.setCurrentIndex(target_index)

    def _on_controller_applied(self, name: str) -> None:
        """A Controller Setup draft was registered into the live catalog registry
        (in-memory only) — refresh every view whose controller combo/columns
        were only ever populated once, at construction time, so it shows up
        immediately instead of only after restarting the app."""
        # The enabled-controller filter was computed from the controllers
        # registered at startup; recompute it so a new one isn't filtered out.
        self._apply_plugin_preferences()
        sync_profile_geometry()
        layout_mod.clear_reverse_lookup_cache()
        self.atelier_view.refresh_controllers()
        layout_mod.clear_label_to_key_cache()
        self.layout_view.refresh_controllers()
        self.deck_layout_view.refresh_controllers()
        self.controller_layout_view.refresh_controllers()
        self.controller_image_view.refresh_controllers()
        self.introduction_view.refresh_controllers()
        for view in self._emulator_views():
            view.refresh_controllers()
        if self.config is not None:
            self._refresh_layout_usage()
        self.statusBar().showMessage(self.tr("'{name}' applied for this session.").format(name=name))
        self._journey_tab_step_saved()

    def open_mixxx_export(self, controller: str | None = None) -> MixxxExportDialog:
        """File → Export → Mixxx Mapping from Profile…: one non-modal window,
        preselecting the controller Controller Images shows."""
        if self._mixxx_export_dialog is not None:
            self._mixxx_export_dialog.raise_()
            return self._mixxx_export_dialog
        names = sorted(catalog.CONTROLLER_NAMES, key=str.casefold)
        dialog = MixxxExportDialog(
            names,
            initial=controller or self.controller_image_view.current_controller_name(),
            parent=self,
            save_dir=user_paths.subfolder(user_paths.EXPORTS),
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.destroyed.connect(lambda _obj=None: setattr(self, "_mixxx_export_dialog", None))
        self._mixxx_export_dialog = dialog
        dialog.show()
        return dialog

    def open_colour_chart(self, controller: str | None = None) -> ProfileCheckDialog:
        """Tests → Name a Controller's Colours…: Check a Controller on its Lights tab, the colour
        chart opened at once (on the controller plugged in, else the one picked)."""
        dialog = self.open_profile_check(controller)
        dialog.show_lights()
        QTimer.singleShot(0, dialog.open_colour_chart)
        return dialog

    def open_profile_check(self, controller: str | None = None) -> ProfileCheckDialog:
        """File → Controller Profile → Verify Profile with the Controller…:
        one non-modal window, preselecting the controller detected on an
        input (else the one Controller Images shows)."""
        if self._profile_check_dialog is not None:
            combo = self._profile_check_dialog.controller_combo
            if controller and combo.findText(controller) >= 0:
                combo.setCurrentText(controller)  # a bench of another controller: switch to it
            self._profile_check_dialog.raise_()
            self._profile_check_dialog.activateWindow()
            return self._profile_check_dialog
        ports = list(dict.fromkeys(list_input_ports()))
        if controller is None:
            detected = [match.controller.name for port in ports for match in catalog.detect_controller(port)]
            controller = detected[0] if detected else self.controller_image_view.current_controller_name()
        dialog = ProfileCheckDialog(
            catalog.CONTROLLER_NAMES,
            ports,
            self,
            ensure_listening=self._ensure_learn_listening,
            initial=controller,
            reports_dir=user_paths.subfolder(user_paths.EXPORTS),
            output_ports=list(dict.fromkeys(list_output_ports())),
            judge_delay_ms=800,
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(self._on_profile_check_closed)
        dialog.libraryChanged.connect(self._on_controller_library_changed)
        self._profile_check_dialog = dialog
        dialog.show()
        return dialog

    def find_ring_of(self, controller: str) -> ProfileCheckDialog:
        """The Designer's Find its ring of LEDs…: Check a Controller on its Lights, Rings of LEDs… open."""
        dialog = self.open_profile_check(controller)
        dialog.show_lights()
        QTimer.singleShot(0, dialog.open_ring_finder)
        return dialog

    def _on_controller_library_changed(self, controller: str) -> None:
        """A capture or verified LED was recorded: every view showing that
        controller's features re-reads them (issue #451)."""
        if self.sender() is not self.atelier_view:
            self.atelier_view.refresh_library(controller)
        for view in self._emulator_views():
            card = view.feature_card
            if card.feature is not None and card.feature.controller == controller:
                card.refresh()
        dialog = self._profile_check_dialog
        if dialog is not None and self.sender() is not dialog and dialog.controller == controller:
            dialog.refresh_audit()
        if self.surface_designer.surface.controller == controller:
            self.surface_designer.refresh_control()  # a ring just found: Ring at rest shows up
            self._on_pad_sounds_changed()  # and the rings light

    def _on_profile_check_closed(self, _result: int = 0) -> None:
        self._profile_check_dialog = None

    def open_hardware_session(self) -> HardwareSessionDialog:
        """Tests → Hardware Scenarios… (issue #426): one non-modal window, its
        session saved in the workspace's Exports folder."""
        if self._hardware_session_dialog is not None:
            self._hardware_session_dialog.raise_()
            self._hardware_session_dialog.activateWindow()
            return self._hardware_session_dialog
        dialog = HardwareSessionDialog(
            user_paths.subfolder(user_paths.EXPORTS) / SESSION_FILE_NAME,
            self,
            ensure_listening=self._ensure_learn_listening,
            paused=lambda: self.automations_paused,
            on_pause=self.set_automations_paused,
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(self._on_hardware_session_closed)
        dialog.toolRequested.connect(self.open_test_tool)
        self._hardware_session_dialog = dialog
        dialog.show()
        return dialog

    def _on_hardware_session_closed(self, _result: int = 0) -> None:
        self._hardware_session_dialog = None

    def open_geometry_editor(self, name: str | None = None, dialog_factory=None) -> GeometryEditorDialog | None:
        """Place a profile's controls on a picture (issue #363). Without a
        name: the controller Controller Images shows when it is an installed
        profile, else a choice among the installed profiles."""
        installed = sorted(
            definition.name
            for definition in catalog.all_controller_definitions()
            if (definition.plugin_id or "").startswith(USER_PLUGIN_PREFIX)
        )
        if name is None:
            shown = self.controller_image_view.current_controller_name()
            if shown in installed:
                name = shown
            elif not installed:
                QMessageBox.information(
                    self,
                    self.tr("Place controls"),
                    self.tr(
                        "Only an installed profile can get a picture and a layout: install one from "
                        "File → Controller Profile → Install from Library…, or make one in Controller Setup."
                    ),
                )
                return None
            else:
                name, accepted = QInputDialog.getItem(
                    self, self.tr("Place controls"), self.tr("Profile:"), installed, 0, False
                )
                if not accepted:
                    return None
        path = find_user_profile_file(name, user_paths.controllers_dir())
        if path is None:
            QMessageBox.warning(
                self, self.tr("Place controls"), self.tr("No installed profile file found for '{name}'.").format(name=name)
            )
            return None
        dialog = (dialog_factory or GeometryEditorDialog)(name, path, self)
        dialog.saved.connect(self._on_geometry_saved)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
        return dialog

    def _on_geometry_saved(self, name: str) -> None:
        self._on_controller_applied(name)
        self.controller_image_view.set_controller(name)
        self.statusBar().showMessage(self.tr("Layout of '{name}' saved.").format(name=name), 8000)

    def open_profile_library(self, dialog_factory=None) -> ProfileLibraryDialog:
        """File → Controller Profile → Install from Library…: the dialog is
        non-modal; each install refreshes the controller lists at once."""
        factory = dialog_factory or ProfileLibraryDialog
        dialog = factory(list_library_profiles(), user_paths.controllers_dir(), self)
        dialog.installed.connect(self._on_library_profile_installed)
        dialog.uninstalled.connect(self._on_library_profile_uninstalled)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
        return dialog

    def _on_library_profile_installed(self, name: str) -> None:
        self._on_controller_applied(name)
        self.statusBar().showMessage(self.tr("'{name}' installed from the profile library.").format(name=name), 8000)

    def _on_library_profile_uninstalled(self, name: str) -> None:
        self._on_controller_applied(name)
        self.statusBar().showMessage(self.tr("'{name}' uninstalled.").format(name=name), 8000)

    def _dismissed_library_profiles(self) -> set[str]:
        settings = self._layout_settings()
        if settings is None:
            return set(self._session_dismissed_profiles)
        value = settings.value(_DISMISSED_LIBRARY_PROFILES_KEY, [])
        return {str(item) for item in (value if isinstance(value, list) else [value]) if item}

    def _dismiss_library_profiles(self, names: list[str]) -> None:
        dismissed = self._dismissed_library_profiles() | set(names)
        self._session_dismissed_profiles = dismissed
        settings = self._layout_settings()
        if settings is not None:
            settings.setValue(_DISMISSED_LIBRARY_PROFILES_KEY, sorted(dismissed))

    def _check_played_folders(self) -> None:
        """Reads the DJ history in the background once the library exists
        (never creates the library on its own)."""
        from djmidi.library.db import default_library_db_path

        if default_library_db_path().exists():
            self.music_library_view.check_history_in_background()

    def _suggest_library_profiles(self, ports: list[str] | None = None, ask=None) -> list[str]:
        """At launch: a connected controller with an uninstalled library
        profile (a DDJ-400 plugged in) gets one question offering to install
        it. "No" is remembered per profile, so it is asked once. Returns the
        names installed. Skipped while another window (the first-run wizard)
        is modal."""
        if ask is None and QApplication.activeModalWidget() is not None:
            return []
        dismissed = self._dismissed_library_profiles()
        matches = [
            (profile, port)
            for profile, port in connected_library_profiles(
                list_input_ports() if ports is None else ports, list_library_profiles()
            )
            if profile.name not in dismissed
        ]
        if not matches:
            return []
        lines = "\n".join(f"• {profile.name} ({port})" for profile, port in matches)
        question = self.tr(
            "These connected controllers have a ready-made profile in the library:\n\n{lines}\n\n"
            "Install them? (File → Controller Profile → Install from Library… does it later too.)"
        ).format(lines=lines)
        if ask is None:
            answer = QMessageBox.question(self, self.tr("Controller profiles available"), question)
            accepted = answer == QMessageBox.StandardButton.Yes
        else:
            accepted = ask(question)
        if not accepted:
            self._dismiss_library_profiles([profile.name for profile, _port in matches])
            return []
        installed: list[str] = []
        for profile, _port in matches:
            try:
                install_library_profile(profile, user_paths.controllers_dir())
            except (OSError, ValueError, TypeError) as exc:
                _LOGGER.warning("Could not install library profile %s: %s", profile.name, exc)
                continue
            installed.append(profile.name)
            self._on_controller_applied(profile.name)
        if installed:
            self.statusBar().showMessage(
                self.tr("Installed from the profile library: {names}").format(names=", ".join(installed)), 8000
            )
        return installed

    def closeEvent(self, event) -> None:
        _log_close_request(event)
        self.step_sampler.close()
        self.sampler_output.close()
        if self._record_button.isChecked():
            reply = QMessageBox.question(
                self,
                self.tr("Recording in progress"),
                self.tr("A controller sync recording is in progress. Save it before quitting?"),
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if reply == QMessageBox.StandardButton.Discard:
                # Stopped below without saving anything.
                self._record_events = []
                self._record_button.blockSignals(True)
                self._record_button.setChecked(False)
                self._record_button.blockSignals(False)
            else:
                self._record_button.setChecked(False)  # stops and saves
        if self._stage_window is not None:
            self._stage_window.close()
        self._record_timer.stop()
        self._plug_in_timer.stop()
        self._record_monitor.close_all()
        self._macro_player.stop_all()  # a waiting macro holds its port open (#314)
        if self.deck_follower is not None:
            self.deck_follower.stop()  # closes its virtual port
        settings = self._layout_settings()
        if settings is not None:
            settings.setValue("window/geometry", self.saveGeometry())
            settings.setValue("window/state", self.saveState(1))
            self.midi_routing_view.save_state(settings)
            self.metronome_view.save_state(settings)
            open_controllers = [
                widget.current_controller()
                for dock in self._emulator_docks.values()
                if isinstance(widget := dock.widget(), ControllerEmulatorView)
            ]
            settings.setValue("emulator/open_controllers", open_controllers)
            settings.sync()
        self.live_monitor_view.shutdown()
        self.midi_routing_view.shutdown()
        self.music_library_view.close_db()
        self.metronome_view.shutdown()
        self.controller_setup_view.shutdown()
        super().closeEvent(event)

    def open_stems_player(self, source: str = ""):
        """The Stems player on ``source`` (else the newest split track), on the pad sounds' output; the
        controller's learned buttons reach it through the Live Monitor. Returns the window (tests)."""
        from djmidi.gui.stems_player_dialog import StemsPlayerDialog
        from djmidi.library import stems

        existing = getattr(self, "_stems_player", None)
        if existing is not None:
            existing.close()
        player = StemsPlayerDialog(
            stems.all_sets(),
            self,
            current=source,
            device=self.preferences.sampler_output,
            first_channel=self.preferences.sampler_first_channel,
        )
        player.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.live_monitor_view.eventReceived.connect(player.handle_event)
        player.destroyed.connect(lambda *_args: setattr(self, "_stems_player", None))
        self._stems_player = player
        self.live_monitor_view.ensure_monitoring_started()
        player.show()
        return player

    def open_looks(self):
        """The library of looks: a click dresses the live tools at once (kept), and the drawn controllers if
        ticked. Returns the gallery (tests)."""
        from djmidi.gui.look_editor import LookGallery

        gallery = LookGallery(self, machine.current_look().id, usual="", offer_controllers=True)

        def picked(look_id: str) -> None:
            look_id = look_id or machine.MACHINES
            machine.set_look(look_id)
            self._on_look_picked(look_id)
            if gallery.dress_controllers.isChecked():
                self.surface_designer.dress_all(look_id)

        gallery.picked.connect(picked)
        gallery.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        gallery.open()
        return gallery

    def _on_look_picked(self, look_id: str) -> None:
        """A look picked from a machine's right-click menu: kept like one chosen in Preferences."""
        self.preferences.live_look = look_id
        self._save_preferences()

    def _on_component_picked(self, component: str, on: bool) -> None:
        """A component shown as hardware or not from its right-click menu: kept like a Preferences choice."""
        self.preferences.hardware_views[component] = on
        self._save_preferences()

    def _save_preferences(self) -> None:
        """preferences.json, plus the Sync folder mirroring the sync sets --
        and what shows them: the scene combo and the Dashboard's "Your files"
        card (both built with the menu)."""
        self.preferences.save(self.preferences_path)
        sync_store.save_sync_sets(user_paths.sync_dir(), self.preferences.controller_sync_sets)
        if hasattr(self, "_sync_scene_combo"):
            self._refresh_sync_scene_combo()
            self._refresh_file_actions()

    # --- MIDI macros (issue #228) ---------------------------------------------

    def _on_manage_macros(self, dialog_factory=None) -> bool:
        """Opens the macro editor; on OK saves the macros and rebuilds the menu."""
        factory = dialog_factory or MacroManagerDialog
        dialog = factory(
            self.macros,
            list_output_ports(),
            list(self.preferences.controller_sync_sets),
            self._reserved_shortcuts(),
            parent=self,
            ensure_listening=self._ensure_learn_listening,
        )
        self._macro_dialog = dialog
        try:
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
        finally:
            self._macro_dialog = None
            # Presses made while editing (Learn, tests) never start a sequence.
            self._macro_matcher.reset()
        if not accepted:
            return False
        self.macros = list(dialog.edited_macros())
        midi_macros.save_macros(user_paths.macros_dir(), self.macros)
        self._rebuild_macro_menu()
        self.atelier_view.macro_panel.set_macros(self.macros)
        self._ensure_macro_triggers_listening()
        self.statusBar().showMessage(self.tr("{count} macro(s) saved").format(count=len(self.macros)), 5000)
        return True

    def start_auto_recording(self) -> bool:
        """Starts recording the live set at launch (Preferences, or
        --record-live-set); with no MIDI input yet, tries again every 3 s
        until a controller is plugged in. Once per launch: a set stopped by
        hand stays stopped."""
        if self._auto_recording_done:
            return True
        if self.live_monitor_view.is_recording or self.live_monitor_view.start_recording() is not None:
            self._auto_recording_done = True
            return True
        QTimer.singleShot(3000, self.start_auto_recording)
        return False

    def on_air_lamps(self) -> list:
        """What records right now, one lamp each (polled every second)."""
        import time

        from djmidi.gui.on_air import Lamp

        lamps = []
        recorder = self.live_monitor_view._recorder
        if recorder is not None and recorder.is_recording:
            started = recorder.manifest.get("started")
            since = time.monotonic() - (time.time() - started) if isinstance(started, float) else None
            lamps.append(
                Lamp("live_set", self.tr("REC set"), self.tr("Recording the live set: every MIDI message and the tracks played. Click to see it."), since)
            )
        if self._record_button.isChecked():
            lamps.append(Lamp("setup", self.tr("REC setup"), self.tr("● Rec is recording the controllers' setup: click ■ Stop to save it.")))
        dialog = getattr(self, "_remote_mix_dialog", None)
        if dialog is not None and getattr(dialog.sound_panel, "recorder", None) is not None:
            lamps.append(Lamp("mix", self.tr("REC mix"), self.tr("Mix Together is recording the mix. Click to see it.")))
        if self.automations_paused:
            lamps.append(
                Lamp("test_mode", self.tr("⏸ Test mode · Resume"),
                     self.tr("Clean test mode: macros, syncs on plug-in and pad sounds wait. Click to resume them."))
            )
        if count := len(self.sampler_output.sampler.playing_keys()):
            lamps.append(
                Lamp("sounds", self.tr("♪ {count} · Stop").format(count=count),
                     self.tr("Pad sounds playing (a loop goes on until its pad is pressed again). Click to stop them all."))
            )
        return lamps

    def refresh_tempo_button(self) -> None:
        """The top bar's tempo: the Live Dashboard's master (the one the MIDI Clock follows), else a dash."""
        view = getattr(self, "midi_routing_view", None)
        master = view.master() if view is not None else None
        if master is None:
            text = "♩ —"
        else:
            text = self.tr("♩ {tempo:.1f} BPM").format(tempo=master.tempo)
        before = self._tempo_button.text()
        if before != text:
            self._tempo_button.setText(text)
            if len(before) != len(text):  # the menu bar sizes its corner only when told (see _relayout_menu_corner)
                self._relayout_menu_corner()

    def refresh_on_air(self) -> None:
        self.refresh_tempo_button()
        before = bool(self.on_air.keys)
        lamps = self.on_air_lamps()
        self.on_air.update_lamps(lamps)
        stage = getattr(self, "_stage_window", None)
        if stage is not None:
            stage.on_air.update_lamps(lamps)
        if bool(self.on_air.keys) != before:
            self._relayout_menu_corner()

    def _on_air_lamp_clicked(self, key: str) -> None:
        if key == "sounds":
            self.stop_pad_sounds()
        elif key == "test_mode":
            self.set_automations_paused(False)
        elif key == "live_set":
            self._show_tool_dock("monitor")
        elif key == "mix":
            self._on_remote_mix_test()

    def _live_set_manifest(self) -> dict[str, object]:
        """The loaded mapping and scene, for a live set recording's manifest."""
        import hashlib

        manifest: dict[str, object] = {"sync_scene": self.preferences.active_sync_scene or ""}
        path = getattr(self, "current_path", None)
        if path and Path(path).is_file():
            manifest["mapping_file"] = Path(path).name
            manifest["mapping_sha256"] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        manifest["macros"] = [macro.name for macro in self.macros]
        return manifest

    def _play_macro(self, name: str) -> midi_macros.MacroResult | None:
        macro = next((macro for macro in self.macros if macro.name == name), None)
        if macro is None or not self.preferences.macros_enabled:
            return None
        self.live_monitor_view.note_event("macro", name=name)
        return self._macro_player.play(self._macro_to_play(macro), list_output_ports())

    def _play_triggered_macros(self, event: MidiEvent) -> list[str]:
        """Plays every macro this controller press fires -- a one-press
        trigger, or the last press of a trigger sequence, among the macros
        allowed in the active sync scene; returns their names. A press a
        playing macro's wait step was waiting for resumes it instead."""
        if self._macro_player.feed_event(event):
            return []
        if self.automations_paused or not self.preferences.macros_enabled:
            return []  # clean test mode, or Macros → Turn Off All Macros
        scene = self.preferences.active_sync_scene
        fired = self._macro_matcher.feed([m for m in self.macros if m.plays_in_scene(scene)], event)
        if fired:
            ports = list_output_ports()
            for macro in fired:
                self.live_monitor_view.note_event("macro", name=macro.name, triggered_by=[event.port, event.channel, event.data1])
                self._macro_player.play(self._macro_to_play(macro), ports)
        return [macro.name for macro in fired]

    def _cheat_sheet_preselection(self, candidates: list[str]) -> set[str]:
        """Which candidate controllers the cheat-sheet dialog ticks first:
        the ones connected right now (by MIDI port name) and the one the
        Controller Images tab shows; failing both, the best-matching one."""
        guessed: set[str] = set()
        for port in list_input_ports():
            guessed.update(match.controller.name for match in catalog.detect_controller(port))
        guessed.add(self.controller_image_view.current_controller_name())
        chosen = guessed & set(candidates)
        return chosen or set(candidates[:1])

    # --- command palette (issue #222) -----------------------------------------


def _log_close_request(event) -> None:
    """Say who closes the main window: the window system (the red button, Cmd+W, Cmd+Q,
    a logout) or the app's own code, with where in the code; the dialog still open, if any."""
    import traceback

    from PySide6.QtWidgets import QApplication as _App

    modal = _App.activeModalWidget()
    open_dialog = type(modal).__name__ if modal is not None else "none"
    if event.spontaneous():
        _LOGGER.info("Main window closing: asked by the window system (red button, Cmd+W/Cmd+Q, logout); modal dialog: %s", open_dialog)
    else:
        where = "".join(traceback.format_stack(limit=8)[:-1]).strip().replace("\n", " | ")
        _LOGGER.info("Main window closing: asked by the app's code; modal dialog: %s; from: %s", open_dialog, where)

