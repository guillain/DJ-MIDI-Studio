"""Controller Setup tab: builds a brand-new catalog/<slug>.py module for a
controller with no official MIDI docs yet, by either learning MIDI events
live (pressing buttons on the physical device, via the same polled
midi_io.MidiMonitor infrastructure as the Live Monitor tab) or importing an
existing Serato XML config's set of unique (channel, event_type, control)
triggers as a starting point. The in-progress draft can be saved/loaded as
its own session file (distinct from importing a Serato XML). "Apply now"
registers the draft into the live catalog registry immediately (in-memory
only, replacing any prior same-name registration) so it shows up right away
in this session's Layout/By Controller/Controller Images tabs — see
MainWindow._on_controller_applied, which refreshes those views' controller
combos and, if a config is loaded, rebuilds the By Controller tree. Export
writes the persisted catalog/<slug>.py module in the same hand-written style
as ddj_xp2.py/xdj_xz.py. Neither action ever edits catalog/__init__.py — the
one remaining import line for a *future* app launch to pick the controller up
automatically is left as an explicit manual step (see that module's
docstring), same as adding any hand-written controller.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import re
import shutil
from pathlib import Path
from string import Template
from typing import cast

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QItemSelectionModel,
    QObject,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog, user_paths
from djmidi.catalog._registry import (
    ControlInfo,
    NoteOrCC,
    _event_kind,
    register,
)
from djmidi.catalog.codegen import (
    build_definition,
    definition_entries,
    find_trigger_conflicts,
    generate_module_source,
)
from djmidi.catalog.community import (
    build_submission_payload,
    payload_json,
    submission_issue_url,
    summarise_source,
)
from djmidi.catalog.profile import USER_PLUGIN_PREFIX, save_controller_profile
from djmidi.controller_sync import ControllerSyncSet, sync_set_from_events
from djmidi.gui import help_texts, simple_mode
from djmidi.gui.accessibility import name_icon_buttons
from djmidi.gui.action_groups import FlowLayout
from djmidi.gui.controller_submission_dialog import ControllerSubmissionDialog
from djmidi.gui.empty_state import EmptyState
from djmidi.gui.help_button import help_button
from djmidi.gui.icons import line_icon
from djmidi.gui.list_dialog import show_list
from djmidi.gui.port_list_utils import refresh_checked_port_list
from djmidi.gui.scroll_utils import AutoSizeScrollArea
from djmidi.gui.theme import colors as theme_colors
from djmidi.gui.theme import signals as theme_signals
from djmidi.gui.translation import translator
from djmidi.gui.window_size import ResponsiveRow
from djmidi.i18n import QT_TRANSLATE_NOOP
from djmidi.midi_io import (
    MidiEvent,
    MidiMonitor,
    list_input_ports,
    list_output_ports,
    midi_message_type,
    send_midi_message,
)
from djmidi.model import MidiConfig
from djmidi.parser import parse_file
from djmidi.session_player import (
    _parse_int,
    play_control_info_entries,
    replay_midi_events,
)
from djmidi.software import mixxx, rekordbox
from djmidi.software.traktor import parse_string as parse_traktor

_LOGGER = logging.getLogger(__name__)

_POLL_INTERVAL_MS = 30

_ALL_TSI_DEVICES = QT_TRANSLATE_NOOP("ControllerSetupView", "All devices")
# Field names in the number errors of the MIDI Output panel, as its labels
# read (issue #326).
_FIELD_CHANNEL = QT_TRANSLATE_NOOP("ControllerSetupView", "Channel")
_FIELD_DATA1 = QT_TRANSLATE_NOOP("ControllerSetupView", "Data1")
_FIELD_DATA2 = QT_TRANSLATE_NOOP("ControllerSetupView", "Value")
_FIELD_DELAY = QT_TRANSLATE_NOOP("ControllerSetupView", "Delay (ms)")
# The Source column: what the stored source value means (issue #326). The
# session file keeps the English value; `catalog:<name>` shows the name.
_SOURCE_LABELS = {
    "learned": QT_TRANSLATE_NOOP("ControllerSetupView", "learned"),
    "xml-import": QT_TRANSLATE_NOOP("ControllerSetupView", "XML import"),
    "tsi-import": QT_TRANSLATE_NOOP("ControllerSetupView", "TSI import"),
    "rekordbox-import": QT_TRANSLATE_NOOP("ControllerSetupView", "rekordbox import"),
    "manual": QT_TRANSLATE_NOOP("ControllerSetupView", "manual"),
}
_SOURCE_CATALOG = QT_TRANSLATE_NOOP("ControllerSetupView", "copy of {controller}")
_number_translate = translator("SessionPlayer")


def source_label(source: str) -> str:
    """The Source column's text for a stored source value, in the interface language."""
    if source in _SOURCE_LABELS:
        return QCoreApplication.translate("ControllerSetupView", _SOURCE_LABELS[source])
    if source.startswith("catalog:"):
        return QCoreApplication.translate("ControllerSetupView", _SOURCE_CATALOG).format(
            controller=source.split(":", 1)[1]
        )
    return source


def read_mapping_file(path: str | Path) -> MidiConfig:
    """Serato `.xml`, Mixxx `.midi.xml`, Traktor `.tsi` or rekordbox `.csv`
    mapping -> model, chosen by suffix (and, for `.xml`, by content)."""
    target = Path(path)
    if target.suffix.lower() == ".tsi":
        return parse_traktor(target.read_text(encoding="utf-8"))
    if target.suffix.lower() == ".csv":
        return rekordbox.parse_string(target.read_text(encoding="utf-8"))
    text = target.read_text(encoding="utf-8")
    if mixxx.is_mixxx_text(text):
        return mixxx.parse_string(text)
    return parse_file(target)


def tsi_device_labels(config: MidiConfig) -> dict[str, str]:
    """`tsi_device` index -> readable label, for each device of a Traktor
    `.tsi` that has at least one MIDI-bound control (empty for Serato)."""
    document = getattr(config, "_tsi_document", None)
    used = {control.extra_attrs.get("tsi_device") for control in config.controls}
    if document is None:
        return {}
    labels: dict[str, str] = {}
    for device in document.devices:
        key = str(device.index)
        if key not in used:
            continue
        name = device.comment.strip() or device.name.strip() or "Device"
        port = f" — {device.in_port}" if device.in_port else ""
        labels[key] = f"#{device.index} {name}{port}"
    return labels
# This view's few custom-styled elements (a QGroupBox-styled QFrame with no
# native title row, its title, a muted "hint" subtitle, a small caption, and
# the learn-status pill) used to set a literal hardcoded copy of the dark
# palette's colors, so this whole tab stayed dark even after picking Light in
# Preferences -- same bug, same fix, as theme.mapping_tree_stylesheet() /
# theme.midi_tools_stylesheet(). Kept local rather than added to theme.py:
# each is a single-rule snippet specific to this one view, unlike those two
# shared multi-selector blocks several distinct widgets substitute from.
_PANEL_FRAME_QSS = Template("QFrame { background: $panel_bg; border: 1px solid $panel_border; border-radius: 9px; }")
_PANEL_TITLE_QSS = Template("QLabel { font-weight: bold; color: $title; border: none; }")
_HINT_LABEL_QSS = Template("QLabel { color: $hint_text; border: none; }")
_COLUMN_LABEL_QSS = Template("QLabel { font-weight: bold; color: $hint_text; font-size: 11px; }")
_STATUS_PILL_QSS = Template(
    "QLabel {"
    " font-weight: bold; padding: 6px 10px; margin-top: 4px;"
    " background: $header_bg; border: 1px solid $field_border; border-radius: 4px;"
    " }"
)


def _is_user_profile(name: str) -> bool:
    """A controller the user installed (so Install may update it), not a built-in."""
    definition = catalog._registry._REGISTRY.get(name)
    return definition is not None and (definition.plugin_id or "").startswith(USER_PLUGIN_PREFIX)


def _slugify(name: str) -> str:
    lowered = name.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "_", lowered).strip("_")
    if not slug:
        return ""
    if not slug[0].isalpha():
        slug = f"_{slug}"
    return slug


class ControllerSetupView(QWidget):
    controllerApplied = Signal(str)
    # The draft file just saved or opened (issue #175: reopened at launch).
    draftFileChanged = Signal(str)
    # Emitted with a file path when the user, after importing triggers from a
    # Serato XML, also wants that file opened as an editable mapping.
    openMappingRequested = Signal(str)
    # Emitted with a controller_sync.ControllerSyncSet built from the recorded
    # session; MainWindow stores it in PluginPreferences for one-click "Sync".
    syncSetSaveRequested = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._monitor = MidiMonitor()
        self._rows: list[ControlInfo] = []
        self._recorded_events: list[MidiEvent] = []
        self._replay_generation = 0
        self._sources: list[str] = []
        self._devices: list[str] = []
        self._controller_name = ""
        # Absolute path to a user-supplied reference image (issue #16); shown in
        # the Controller Images tab once the draft is applied, persisted in the
        # session JSON, and emitted as reference_image by "Generate catalog
        # module…". "" means none attached.
        self._reference_image = ""
        self._dirty = False
        self._rebuilding = False
        self._learning = False
        self._applied_names: set[str] = set()
        # PluginPreferences.controller_setup_default_file, loaded the first
        # time the tab is shown (see _maybe_load_default_file).
        self._default_file = ""
        self._default_file_loaded = False
        # This view builds several panels/labels with their own scoped QSS
        # (a QGroupBox-styled QFrame with no native title row, a muted
        # "hint" subtitle, a small caption, a status pill) instead of
        # relying on the app-wide cascade -- each helper below appends what
        # it creates here rather than hardcoding colors at creation time, so
        # _restyle_theme() (called once at the end of __init__, and on every
        # live theme.signals.themeChanged) can build every one of them from
        # the current theme.colors() instead of a frozen dark snapshot.
        self._panel_frames: list[QFrame] = []
        self._panel_title_labels: list[QLabel] = []
        self._hint_labels: list[QLabel] = []
        self._column_labels: list[QLabel] = []

        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText(self.tr("Controller name, e.g. Behringer CMD LC-1"))
        self._name_edit.setMinimumHeight(30)
        self._name_edit.textChanged.connect(self._on_name_changed)
        name_label = QLabel(self.tr("Controller name:"))
        name_label.setStyleSheet("QLabel { font-weight: bold; }")
        name_row = QHBoxLayout()
        name_row.setSpacing(10)
        name_row.addWidget(name_label)
        name_row.addWidget(self._name_edit, 1)

        start_from_button = QPushButton(self._get_icon("template"), self.tr("From a known controller…"))
        start_from_button.setToolTip(self.tr("Start from controller…"))
        start_from_button.clicked.connect(self._on_start_from_controller_clicked)

        self._port_list = QListWidget()
        self._port_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        # QListWidget.sizeHint() ignores setMinimumHeight (it returns a fixed
        # ~192px regardless); a floor keeps it from collapsing, and it grows
        # to fill "MIDI input"'s panel height via the stretch factor below.
        self._port_list.setMinimumHeight(70)
        # Beside "Your controller profile" it takes that panel's height
        # instead of its own ~192 px default (which overflowed the row);
        # stacked under it, _fit_port_list gives it room for its ports.
        self._port_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        refresh_button = QPushButton(self._get_icon("refresh"), "")
        refresh_button.setToolTip(self.tr("Refresh ports"))
        refresh_button.clicked.connect(self._refresh_ports)
        # Text, not just an icon: learning is this tab's first step.
        self._learn_button = QPushButton(self._get_icon("start"), self.tr("Learn"))
        self._learn_button.setToolTip(self.tr("Start learning"))
        self._learn_button.clicked.connect(self._toggle_learning)
        self._learn_status = QLabel(self.tr("Stopped"))
        capture_help_button = help_button(self, *help_texts.CONTROLLER_SETUP_CAPTURE)
        capture_box, capture_layout = self._titled_panel(
            self.tr("MIDI input"), [refresh_button, self._learn_button, capture_help_button]
        )
        capture_layout.addWidget(self._port_list, 1)
        capture_layout.addSpacing(6)
        capture_layout.addWidget(self._learn_status)

        import_button = QPushButton(self._get_icon("import"), self.tr("From a mapping…"))
        import_button.setToolTip(self.tr("Learn triggers from a mapping (Serato XML or Traktor TSI)…"))
        import_button.clicked.connect(self._on_import_xml_clicked)
        self._attach_image_button = QPushButton(self._get_icon("image"), self.tr("Add a photo…"))
        self._attach_image_button.setToolTip(self.tr("Attach reference image…"))
        self._attach_image_button.clicked.connect(self._on_attach_image_clicked)
        import_help_button = help_button(self, *help_texts.CONTROLLER_SETUP_IMPORT)
        self._image_label = QLabel(self.tr("No reference image"))
        self._image_label.setWordWrap(True)
        self._hint_labels.append(self._image_label)

        self._output_port_list = QListWidget()
        self._output_port_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        refresh_output_button = QPushButton(self._get_icon("refresh"), self.tr("Refresh output ports"))
        refresh_output_button.clicked.connect(self._refresh_output_ports)

        self._send_type_edit = QLineEdit("note_on")
        self._send_channel_edit = QLineEdit("1")
        self._send_data1_edit = QLineEdit("27")
        self._send_data2_edit = QLineEdit("127")
        self._send_delay_ms_edit = QLineEdit("80")
        for field in (
            self._send_type_edit,
            self._send_channel_edit,
            self._send_data1_edit,
            self._send_data2_edit,
            self._send_delay_ms_edit,
        ):
            field.setMinimumHeight(28)
            # Wide enough for "note_on" on a narrow window, where the io row
            # scrolls instead of squeezing these fields to "on" (issue #318).
            field.setMinimumWidth(80)
        send_once_button = QPushButton(self._get_icon("start"), self.tr("Send once"))
        send_once_button.clicked.connect(self._on_send_output_once_clicked)
        send_double_button = QPushButton(self._get_icon("start"), self.tr("Send double-click (NOTE)"))
        send_double_button.clicked.connect(self._on_send_output_double_clicked)
        send_selected_button = QPushButton(self._get_icon("start"), self.tr("Play selected session row(s)"))
        send_selected_button.clicked.connect(self._on_send_selected_rows_clicked)
        send_all_button = QPushButton(self._get_icon("start"), self.tr("Play all session rows"))
        send_all_button.clicked.connect(self._on_send_all_rows_clicked)
        replay_button = QPushButton(self._get_icon("refresh"), self.tr("Replay recorded session"))
        replay_button.clicked.connect(self._on_replay_recorded_session_clicked)
        sync_set_button = QPushButton(self._get_icon("save"), self.tr("Save as controller sync set"))
        sync_set_button.setToolTip(
            self.tr(
                "Store the recorded session as this controller's initialization set: "
                "the menu bar's Sync button (and Live Monitor's) then sends it to the controller."
            )
        )
        sync_set_button.clicked.connect(self._on_save_sync_set_clicked)

        self._send_status = QLabel(self.tr("No MIDI output sent yet."))

        output_box = QGroupBox(self.tr("MIDI Output"))
        output_box.setStyleSheet("QGroupBox { font-weight: bold; padding-top: 12px; }")
        output_layout = QHBoxLayout(output_box)
        output_layout.setContentsMargins(10, 12, 10, 10)
        output_layout.setSpacing(15)

        output_ports = QVBoxLayout()
        output_ports.setSpacing(6)
        output_ports_label = QLabel(self.tr("Available output ports"))
        output_ports_label.setStyleSheet("QLabel { font-weight: bold; }")
        output_ports.addWidget(output_ports_label)
        self._output_port_list.setMinimumWidth(220)
        self._output_port_list.setMinimumHeight(130)
        output_ports.addWidget(self._output_port_list, 1)
        refresh_output_button.setMinimumHeight(28)
        output_ports.addWidget(refresh_output_button)
        output_layout.addLayout(output_ports, 1)

        output_controls = QVBoxLayout()
        output_controls.setSpacing(8)
        output_controls_label = QLabel(self.tr("Message and playback controls"))
        output_controls_label.setStyleSheet("QLabel { font-weight: bold; }")
        output_controls.addWidget(output_controls_label)

        send_form = QFormLayout()
        send_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        send_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        send_form.setHorizontalSpacing(10)
        send_form.setVerticalSpacing(10)
        send_form.addRow(self.tr("Type"), self._send_type_edit)
        send_form.addRow(self.tr("Channel"), self._send_channel_edit)
        send_form.addRow(self.tr("Data1"), self._send_data1_edit)
        send_form.addRow(self.tr("Value"), self._send_data2_edit)
        send_form.addRow(self.tr("Delay (ms)"), self._send_delay_ms_edit)
        message_column = QVBoxLayout()
        message_column.setSpacing(6)
        message_column.addWidget(self._column_label(self.tr("Send message")))
        message_column.addLayout(send_form)
        message_column.addStretch(1)

        action_grid = QVBoxLayout()
        action_grid.setSpacing(8)
        for button in (
            send_once_button,
            send_double_button,
            send_selected_button,
            send_all_button,
            replay_button,
            sync_set_button,
        ):
            button.setMinimumHeight(28)
            action_grid.addWidget(button)
        action_grid.addStretch(1)
        actions_column = QVBoxLayout()
        actions_column.setSpacing(6)
        actions_column.addWidget(self._column_label(self.tr("Playback")))
        actions_column.addLayout(action_grid)

        # One-click send buttons for the draft's own mode-switch rows (any
        # section containing "MODE", e.g. PAD MODE) -- rebuilt whenever the
        # rows change. Used to be eight hard-coded DDJ-XP2 buttons shown for
        # every controller.
        self._mode_grid = QGridLayout()
        self._mode_grid.setHorizontalSpacing(6)
        self._mode_grid.setVerticalSpacing(6)
        self._mode_hint = QLabel(
            self.tr("Rows whose section contains MODE (e.g. PAD MODE) appear here as one-click send buttons.")
        )
        self._mode_hint.setWordWrap(True)
        self._hint_labels.append(self._mode_hint)
        pads_column = QVBoxLayout()
        pads_column.setSpacing(6)
        pads_column.addWidget(self._column_label(self.tr("Mode buttons")))
        pads_column.addWidget(self._mode_hint)
        pads_column.addLayout(self._mode_grid)
        pads_column.addStretch(1)

        controls_row = QHBoxLayout()
        controls_row.setSpacing(20)
        controls_row.addLayout(message_column, 1)
        controls_row.addLayout(actions_column, 1)
        controls_row.addLayout(pads_column, 1)
        output_controls.addLayout(controls_row)

        output_controls.addSpacing(6)
        self._send_status.setStyleSheet("QLabel { padding: 6px; border-radius: 3px; }")
        output_controls.addWidget(self._send_status)
        output_layout.addLayout(output_controls, 2)

        check_button = QPushButton(self._get_icon("refresh"), self.tr("Check"))
        check_button.setToolTip(self.tr("Check for conflicts"))
        check_button.clicked.connect(self._on_check_conflicts_clicked)
        self._apply_button = QPushButton(self._get_icon("apply"), self.tr("Install"))
        self._apply_button.setToolTip(
            self.tr("Install this profile: saved in your Controllers folder and loaded at every launch")
        )
        self._apply_button.clicked.connect(self._on_apply_clicked)
        export_button = QPushButton(self._get_icon("export"), "")
        export_button.setToolTip(self.tr("For developers: generate a Python catalog module…"))
        export_button.clicked.connect(self._on_export_clicked)
        submit_button = QPushButton(self._get_icon("submit"), self.tr("Share…"))
        submit_button.setToolTip(self.tr("Submit to community catalog…"))
        submit_button.clicked.connect(self._on_submit_clicked)
        apply_help_button = help_button(self, *help_texts.CONTROLLER_SETUP_APPLY)
        simple_mode.expert_only(export_button)  # a Python module: for developers
        # The session file actions in words, behind one button (icons alone said nothing to a new DJ).
        self.session_button = QPushButton(self._get_icon("save"), self.tr("Save or open…"))
        self.session_button.setToolTip(self.tr("Save this work to a file, open a saved one, or start over"))
        session_menu = QMenu(self.session_button)
        for text, slot in (
            (self.tr("Save this work to a file…"), self._on_save_session_clicked),
            (self.tr("Open saved work…"), self._on_load_session_clicked),
            (self.tr("Start a new controller"), self._on_new_session_clicked),
            (self.tr("Clear the learned rows"), self._on_clear_rows_clicked),
        ):
            session_menu.addAction(text).triggered.connect(lambda _checked=False, handler=slot: handler())
        self.session_button.setMenu(session_menu)

        # Session, Import and Apply/Export are merged into one "Draft" panel: a
        # single horizontal toolbar of icon actions with a caption per group.
        tab_help_button = help_button(self, *help_texts.CONTROLLER_SETUP_TAB)
        draft_box, draft_layout = self._titled_panel(self.tr("Your controller profile"), [tab_help_button])
        draft_hint = QLabel(
            self.tr(
                "Three steps: learn the controller's buttons (press them, or read them from a mapping), "
                "name each row in the table below, then install the profile. Your Serato mapping isn't "
                "touched (to edit it: File → Open)."
            )
        )
        draft_hint.setWordWrap(True)
        self._hint_labels.append(draft_hint)
        draft_layout.addWidget(draft_hint)
        # Golden rule: the work reads as numbered steps with worded buttons;
        # the session file actions stay compact icons at the end.
        learn_by_pressing = QPushButton(self._get_icon("start"), self.tr("By pressing its buttons"))
        learn_by_pressing.setToolTip(self.tr("Listens to every input, then press each button once."))
        learn_by_pressing.clicked.connect(self.start_learning_from_hint)
        self._apply_button.setDefault(True)
        draft_layout.addWidget(
            self._steps_row(
                [
                    (
                        self.tr("1 · Learn"),
                        [learn_by_pressing, import_button, start_from_button, import_help_button],
                    ),
                    (self.tr("2 · Name the rows"), [self._attach_image_button]),
                    (
                        self.tr("3 · Use it"),
                        [self._apply_button, check_button, export_button, submit_button, apply_help_button],
                    ),
                    (self.tr("Your work"), [self.session_button]),
                ]
            )
        )
        draft_layout.addWidget(self._image_label)

        # Sending raw MIDI by hand: an expert tool (simple mode hides it).
        simple_mode.expert_only(output_box)
        # "Your controller profile" and "MIDI input" share one row, two
        # columns of matched height (the port list fills "MIDI input"); they
        # stack in a narrow window or a longer language instead of scrolling
        # the whole tab sideways. MIDI Output (expert) sits below.
        self._profile_row = ResponsiveRow([(draft_box, 3), (capture_box, 2)], spacing=12)
        self._profile_row.installEventFilter(self)  # re-fits the port list when the row stacks

        self._table = QTableWidget(0, 7)
        self._table.setHorizontalHeaderLabels(
            [
                self.tr("Section"),
                self.tr("Name"),
                self.tr("Type"),
                self.tr("Channel(s)"),
                self.tr("Data1"),
                self.tr("Source"),
                self.tr("Device"),
            ]
        )
        simple_mode.on_change(self._show_columns_for_mode)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._table.setMinimumHeight(160)
        self._table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setAlternatingRowColors(True)
        self._table.cellChanged.connect(self._on_cell_changed)
        self.table_empty_state = EmptyState(
            self._table,
            "",  # no big glyph: the table can be short in a small window
            self.tr("Nothing learned yet"),
            self.tr(
                "Start learning, then press each button on your controller once: every press becomes a row "
                "here, ready to name."
            ),
            (self.tr("Start learning"), self.start_learning_from_hint),
            is_empty=lambda: self._table.rowCount() == 0,
        )

        delete_button = QPushButton(self._get_icon("delete"), self.tr("Delete selected row(s)"))
        delete_button.setMinimumHeight(28)
        delete_button.clicked.connect(self._on_delete_selected_clicked)
        add_button = QPushButton(self._get_icon("add"), self.tr("Add row"))
        add_button.setMinimumHeight(28)
        add_button.clicked.connect(self._on_add_row_clicked)
        bulk_section_button = QPushButton(self._get_icon("apply"), self.tr("Set section for selected rows…"))
        bulk_section_button.setMinimumHeight(28)
        bulk_section_button.setToolTip(self.tr("Assign one Section name to every selected row"))
        bulk_section_button.clicked.connect(self._on_bulk_set_section_clicked)
        bulk_name_button = QPushButton(self._get_icon("apply"), self.tr("Set name for selected rows…"))
        bulk_name_button.setMinimumHeight(28)
        bulk_name_button.setToolTip(self.tr("Assign a Name to every selected row, optionally auto-numbered (PAD 1, PAD 2, …)"))
        bulk_name_button.clicked.connect(self._on_bulk_set_name_clicked)
        # The four buttons wrap onto a second line when the window is too
        # narrow for them (issue #19); they used to scroll sideways.
        row_buttons = FlowLayout(spacing=8)
        row_buttons.addWidget(delete_button)
        row_buttons.addWidget(add_button)
        row_buttons.addWidget(bulk_section_button)
        row_buttons.addWidget(bulk_name_button)
        self._row_buttons_container = QWidget()
        self._row_buttons_container.setLayout(row_buttons)

        # The name row, "Draft" panel (hint text + Session/Import/Apply
        # toolbar), and "MIDI input"/self.tr("MIDI Output") (io_scroll) previously sat
        # directly in the top-level layout with no scroll protection of their
        # own -- only io_scroll's *inner* row got one, from the original
        # issue #19 fix. Found by widening that audit to more window sizes:
        # at 500x400 (and worse below it) the whole tab's aggregate content
        # height exceeds the window, and Qt compresses every top-level
        # sibling -- including "Draft" -- below its minimumSizeHint to fit,
        # rather than reserving each one's floor. A squeezed QLabel doesn't
        # clip cleanly; it keeps painting its full wrapped text inside a
        # near-zero-height rect, so draft_hint's text visibly overlapped the
        # toolbar row's icon buttons underneath it (confirmed via geometry:
        # the Draft QFrame fell from its 120px minimumSizeHint to 61px at
        # 500x400 and 16px at 320x240).
        #
        # Fixed by wrapping just this *header* region (name row + Draft +
        # MIDI input/Output) in its own QScrollArea -- deliberately NOT the
        # whole tab (self._table and row_buttons stay outside it). A first
        # attempt wrapped everything, matching the Dashboard/MidiRoutingView
        # precedent, but that regressed the common case: self._table has
        # stretch=1 and an Expanding size policy specifically so it can
        # shrink below its own sizeHint to fit whatever room the table row
        # is left -- QVBoxLayout.sizeHint() doesn't know that, it just sums
        # every child's sizeHint, and a widgetResizable QScrollArea keeps its
        # content at that (inflated) sizeHint rather than shrinking it to
        # the viewport whenever the viewport is smaller than the sizeHint --
        # even if it's still well above minimumSizeHint. Verified: nesting
        # the table inside the outer scroll made it trigger a scrollbar (and
        # push row_buttons off-screen) at 1280x820, a size confirmed fine
        # before.
        #
        # A second attempt kept the MIDI input/Output row on its own
        # pre-existing inner QScrollArea (io_scroll, from the original issue
        # #19 fix) and wrapped *that* plus draft_box in a second, outer one.
        # That regressed too, more subtly: a QScrollArea's own sizeHint()
        # doesn't track its resizable content's sizeHint the way a plain
        # widget's does, so nesting one QScrollArea inside another's layout
        # made the outer one request far less height than the inner one
        # actually wanted, forcing an avoidable scrollbar at sizes (e.g.
        # 1280x820) that fit before with room to spare. Fixed by flattening
        # to one scroll level: the profile/input row and MIDI Output join
        # name_row directly inside header_content, and
        # header_scroll is the *only* QScrollArea in this region -- no more
        # nested scroll areas to trip the same sizeHint gap over again.
        header_content = QWidget()
        header_layout = QVBoxLayout(header_content)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)
        header_layout.addLayout(name_row)
        header_layout.addWidget(self._profile_row, 0)
        header_layout.addWidget(output_box, 0)

        header_scroll = AutoSizeScrollArea()
        header_scroll.setWidgetResizable(True)
        header_scroll.setFrameShape(QFrame.Shape.NoFrame)
        header_scroll.setWidget(header_content)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(header_scroll, 0)
        layout.addWidget(self._table, 1)
        layout.addWidget(self._row_buttons_container, 0)

        self._timer = QTimer(self)
        self._timer.setInterval(_POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._poll)

        self._restyle_theme()
        theme_signals.themeChanged.connect(self._restyle_theme)
        self._refresh_ports()
        self._refresh_output_ports()
        name_icon_buttons(self)

    def _restyle_theme(self, *_args: object) -> None:
        """Rebuild every custom-styled element this view registered above
        from the current theme.colors(), instead of the hardcoded dark
        snapshot each used to set at construction time. A persistent
        singleton for the tab's lifetime (like MidiRoutingView, unlike a
        per-reload mapping tree), so a plain themeChanged connection is
        enough -- no stale-QObject risk to guard against."""
        c = theme_colors()
        for frame in self._panel_frames:
            frame.setStyleSheet(_PANEL_FRAME_QSS.substitute(c))
        for label in self._panel_title_labels:
            label.setStyleSheet(_PANEL_TITLE_QSS.substitute(c))
        for label in self._hint_labels:
            label.setStyleSheet(_HINT_LABEL_QSS.substitute(c))
        for label in self._column_labels:
            label.setStyleSheet(_COLUMN_LABEL_QSS.substitute(c))
        self._learn_status.setStyleSheet(_STATUS_PILL_QSS.substitute(c))

    def _get_icon(self, icon_type: str) -> QIcon:
        """The app's line icon for a button type (gui/icons.py): the same
        look as every grouped action button."""
        role = {
            "new": "add", "open": "files", "save": "save", "delete": "delete", "add": "add",
            "refresh": "auto", "start": "play", "stop": "stop", "clear": "clean", "apply": "confirm",
            "export": "export", "import": "import", "help": "help", "image": "image", "submit": "export",
            "template": "list",
        }.get(icon_type, "list")
        return line_icon(role, theme_colors()["icon"])

    def _titled_panel(self, title: str, header_buttons: list[QPushButton]) -> tuple[QFrame, QVBoxLayout]:
        """A QGroupBox-styled panel with icon-only action buttons in its title
        row instead of stacked full-width buttons in its body — QGroupBox's
        native title bar can't host widgets, so this is a plain QFrame styled
        to match (see theme.py's QGroupBox rule)."""
        frame = QFrame()
        self._panel_frames.append(frame)
        outer = QVBoxLayout(frame)
        outer.setContentsMargins(8, 6, 8, 8)
        outer.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(6)
        title_label = QLabel(title)
        self._panel_title_labels.append(title_label)
        header.addWidget(title_label)
        header.addStretch(1)
        for button in header_buttons:
            if button.text():  # a worded button (Learn) keeps its width
                button.setFixedHeight(28)
            else:
                button.setFixedSize(28, 28)
            header.addWidget(button)
        outer.addLayout(header)

        body = QVBoxLayout()
        body.setSpacing(6)
        outer.addLayout(body)
        return frame, body

    def _show_columns_for_mode(self, expert: bool) -> None:
        """Simple mode: plain column names, and how a row was learned hidden."""
        labels = (
            [self.tr("Channel(s)"), self.tr("Data1"), self.tr("Source"), self.tr("Device")]
            if expert
            else [self.tr("Channel"), self.tr("Number"), self.tr("Learned from"), self.tr("Heard from")]
        )
        for offset, label in enumerate(labels):
            self._table.setHorizontalHeaderItem(3 + offset, QTableWidgetItem(label))
        self._table.setColumnHidden(5, not expert)

    @staticmethod
    def _icon_button_grid(buttons: list[QPushButton], columns: int = 2) -> QGridLayout:
        """A compact 2-column grid of 28x28 icon buttons, so the Session,
        Import, and Apply/Export panels all place their actions the same way
        (in the panel body, not crammed into the title bar)."""
        grid = QGridLayout()
        grid.setSpacing(6)
        for index, button in enumerate(buttons):
            button.setFixedSize(28, 28)
            grid.addWidget(button, index // columns, index % columns)
        grid.setColumnStretch(columns, 1)
        return grid

    def _toolbar_row(self, groups: list[tuple[str, list[QPushButton]]]) -> QHBoxLayout:
        """One horizontal strip: each group is a caption followed by its
        28x28 icon buttons, and the groups are spread across the full width
        (first flush left, last flush right)."""
        row = QHBoxLayout()
        row.setSpacing(6)
        for index, (caption, buttons) in enumerate(groups):
            if index:
                row.addStretch(1)
            label = self._column_label(caption)
            row.addWidget(label)
            row.addSpacing(2)
            for button in buttons:
                button.setFixedSize(28, 28)
                row.addWidget(button)
        return row

    def _steps_row(self, groups: list[tuple[str, list[QPushButton]]]) -> QWidget:
        """The profile's steps, each a caption and its buttons, wrapping as
        whole groups when the window is narrow. Worded buttons keep their
        width; icon-only ones stay 28x28."""
        row = QWidget()
        flow = FlowLayout(row, spacing=14)
        for caption, buttons in groups:
            group = QWidget()
            line = QHBoxLayout(group)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(6)
            label = self._column_label(caption)
            label.setObjectName("setupStep")
            line.addWidget(label)
            for button in buttons:
                if not button.text():
                    button.setFixedSize(28, 28)
                line.addWidget(button)
            flow.addWidget(group)
        return row

    def _column_label(self, text: str) -> QLabel:
        label = QLabel(text)
        self._column_labels.append(label)
        return label

    # -- controller name -------------------------------------------------

    def _on_name_changed(self, text: str) -> None:
        self._controller_name = text.strip()
        self._rows = [dataclasses.replace(row, controller=self._controller_name) for row in self._rows]
        self._mark_dirty()

    def _slug(self) -> str:
        return _slugify(self._controller_name)

    # -- dedup / row mutation ---------------------------------------------

    def _existing_keys(self) -> set[tuple[str, str, str]]:
        keys: set[tuple[str, str, str]] = set()
        for entry in self._rows:
            for channel in entry.channels:
                keys.add((channel, entry.note_or_cc, entry.data1))
        return keys

    def _maybe_add_row(
        self, channel: str, kind: str, data1: str, source: str, device: str = "", section: str = "", name: str = ""
    ) -> bool:
        if (channel, kind, data1) in self._existing_keys():
            return False
        typed_kind = cast(NoteOrCC, kind)
        entry = ControlInfo(self._controller_name, section, name, typed_kind, (channel,), data1)
        self._rows.append(entry)
        self._sources.append(source)
        self._devices.append(device)
        self._append_row_to_table(entry, source, device)
        self._mark_dirty()
        return True

    def _mark_dirty(self) -> None:
        self._dirty = True
        self._refresh_mode_buttons()

    def _mode_rows(self) -> list[ControlInfo]:
        """The draft's mode-switch rows, without their SHIFT variants."""
        return [
            row
            for row in self._rows
            if "MODE" in row.section.upper() and row.note_or_cc == "NOTE" and "SHIFT" not in row.name.upper()
        ]

    def _refresh_mode_buttons(self) -> None:
        if not hasattr(self, "_mode_grid"):
            return
        while self._mode_grid.count():
            item = self._mode_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()
        rows = self._mode_rows()
        self._mode_hint.setVisible(not rows)
        for index, row in enumerate(rows):
            button = QPushButton(row.name)
            button.setMinimumHeight(28)
            button.setToolTip(
                self.tr("Send {name}: Note {note} on channel {channel}").format(
                    name=row.name, note=row.data1, channel=row.channels[0]
                )
            )
            button.clicked.connect(lambda _checked=False, r=row: self._on_send_mode_row(r))
            self._mode_grid.addWidget(button, index // 2, index % 2)

    # -- table <-> rows ----------------------------------------------------

    def _rebuild_table(self) -> None:
        self._rebuilding = True
        self._table.setRowCount(0)
        self._rebuilding = False
        for entry, source, device in zip(self._rows, self._sources, self._devices):
            self._append_row_to_table(entry, source, device)
        self._refresh_mode_buttons()

    def _append_row_to_table(self, entry: ControlInfo, source: str, device: str = "") -> None:
        self._rebuilding = True
        row = self._table.rowCount()
        self._table.insertRow(row)
        values = [
            entry.section,
            entry.name,
            entry.note_or_cc,
            ", ".join(entry.channels),
            entry.data1,
            source_label(source),
            device,
        ]
        for col, value in enumerate(values):
            item = QTableWidgetItem(value)
            if col in (5, 6):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(row, col, item)
        self._rebuilding = False
        self._table.setCurrentCell(row, 1)

    def _on_cell_changed(self, row: int, column: int) -> None:
        if self._rebuilding or column in (5, 6) or row >= len(self._rows):
            return
        section = self._table.item(row, 0).text().strip()
        name = self._table.item(row, 1).text().strip()
        note_or_cc = self._table.item(row, 2).text().strip().upper()
        channels = tuple(c.strip() for c in self._table.item(row, 3).text().split(",") if c.strip())
        data1 = self._table.item(row, 4).text().strip()
        typed_kind = cast(NoteOrCC, note_or_cc)
        self._rows[row] = ControlInfo(self._controller_name, section, name, typed_kind, channels, data1)
        self._mark_dirty()

    def _on_delete_selected_clicked(self) -> None:
        rows = sorted({index.row() for index in self._table.selectedIndexes()}, reverse=True)
        if not rows:
            return
        for row in rows:
            del self._rows[row]
            del self._sources[row]
            del self._devices[row]
        self._rebuild_table()
        self._mark_dirty()

    def _on_add_row_clicked(self) -> None:
        entry = ControlInfo(self._controller_name, "", "", "NOTE", ("1",), "0")
        self._rows.append(entry)
        self._sources.append("manual")
        self._devices.append("")
        self._append_row_to_table(entry, "manual", "")
        self._mark_dirty()

    # -- bulk Section / Name assignment -----------------------------------

    def _selected_table_rows(self) -> list[int]:
        """Distinct selected row indices, in ascending order. Unlike
        _selected_row_indices() this does NOT fall back to "all rows" when
        nothing is selected — a bulk edit with no selection is a no-op."""
        return sorted(
            {index.row() for index in self._table.selectedIndexes() if 0 <= index.row() < len(self._rows)}
        )

    def _apply_bulk_edit(self, indices: list[int], mutate) -> None:
        """Replace each selected row with mutate(rank, row) (rank is the 0-based
        position within the selection), then resync the table, mark the draft
        dirty, restore the selection, and re-run the trigger conflict check
        since a bad bulk edit can collide (section, name) pairs."""
        for rank, row_index in enumerate(indices):
            self._rows[row_index] = mutate(rank, self._rows[row_index])
        self._rebuild_table()
        self._mark_dirty()
        selection_model = self._table.selectionModel()
        selection_model.clearSelection()
        flags = (
            QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
        )
        for row_index in indices:
            selection_model.select(self._table.model().index(row_index, 0), flags)
        conflicts = find_trigger_conflicts(self._rows, translator("ControllerSetupView"))
        if conflicts:
            _LOGGER.warning(
                "Bulk edit on %r produced %d trigger conflict(s): %s",
                self._controller_name,
                len(conflicts),
                conflicts,
            )
            QMessageBox.warning(
                self,
                self.tr("Bulk edit created conflicts"),
                self.tr("The bulk edit left colliding triggers:") + "\n\n" + "\n".join(conflicts),
            )

    def _on_bulk_set_section_clicked(self) -> None:
        indices = self._selected_table_rows()
        if not indices:
            QMessageBox.information(self, self.tr("No rows selected"), self.tr("Select one or more rows first."))
            return
        text, ok = QInputDialog.getText(
            self, self.tr("Set section"), self.tr("Section name for {count} selected row(s):").format(count=len(indices))
        )
        section = text.strip()
        if not ok or not section:
            return
        self._apply_bulk_edit(indices, lambda _rank, row: dataclasses.replace(row, section=section))

    def _on_bulk_set_name_clicked(self) -> None:
        indices = self._selected_table_rows()
        if not indices:
            QMessageBox.information(self, self.tr("No rows selected"), self.tr("Select one or more rows first."))
            return
        text, ok = QInputDialog.getText(
            self, self.tr("Set name"), self.tr("Name for {count} selected row(s):").format(count=len(indices))
        )
        base = text.strip()
        if not ok or not base:
            return
        auto_number = False
        if len(indices) > 1:
            reply = QMessageBox.question(
                self,
                self.tr("Auto-number?"),
                self.tr("Number the name across the selected rows ('{base} 1', '{base} 2', …)?").format(base=base),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                return
            auto_number = reply == QMessageBox.StandardButton.Yes

        def mutate(rank: int, row: ControlInfo) -> ControlInfo:
            name = f"{base} {rank + 1}" if auto_number else base
            return dataclasses.replace(row, name=name)

        self._apply_bulk_edit(indices, mutate)

    # -- session lifecycle --------------------------------------------------

    def _confirm(self, text: str) -> bool:
        reply = QMessageBox.question(self, self.tr("Confirm"), text, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        return reply == QMessageBox.StandardButton.Yes

    def _reset(self, *, clear_name: bool) -> None:
        self._stop_replay()
        self._rows = []
        self._recorded_events = []
        self._sources = []
        self._devices = []
        self._reference_image = ""
        self._update_image_label()
        if clear_name:
            self._controller_name = ""
            self._name_edit.setText("")
            # This draft's identity ends here — any name(s) it applied earlier
            # must not grant a future, unrelated draft permission to silently
            # re-replace them (see _on_apply_clicked's hard-block).
            self._applied_names = set()
        self._rebuild_table()
        self._dirty = False

    def _on_new_session_clicked(self) -> None:
        if self._dirty and not self._confirm(self.tr("This will discard the current unsaved draft. Continue?")):
            return
        self._reset(clear_name=True)

    def _on_clear_rows_clicked(self) -> None:
        if self._dirty and not self._confirm(self.tr("This will discard the current unsaved rows (keeping the controller name). Continue?")):
            return
        self._reset(clear_name=False)

    # -- start from a catalog controller / default file ---------------------

    def start_from_controller(self, controller: str) -> None:
        """Replaces the draft with every entry of a registered controller, under
        "<name> (copy)": Apply hard-blocks re-using a built-in's name, so the
        copy stays applicable while the user adapts it (rename at will)."""
        definition = catalog.get_definition(controller)
        name = f"{controller} (copy)"
        self._reset(clear_name=True)
        self._controller_name = name
        self._name_edit.setText(name)
        self._rows = definition_entries(definition, name)
        self._sources = [f"catalog:{controller}"] * len(self._rows)
        self._devices = [""] * len(self._rows)
        self._rebuild_table()
        self._dirty = True
        _LOGGER.info("Controller Setup draft started from %r (%d row(s))", controller, len(self._rows))

    def _on_start_from_controller_clicked(self) -> None:
        names = list(catalog.CONTROLLER_NAMES)
        if not names:
            QMessageBox.information(self, self.tr("No controller"), self.tr("No controller is registered."))
            return
        controller, ok = QInputDialog.getItem(
            self, self.tr("Start from controller"), self.tr("Copy every control of:"), names, 0, False
        )
        if not ok or not controller:
            return
        if self._dirty and not self._confirm(self.tr("This will discard the current unsaved draft. Continue?")):
            return
        self.start_from_controller(controller)

    def set_default_file(self, path: str) -> None:
        """Session JSON, Serato XML, Traktor TSI or rekordbox CSV to load the first time the tab is shown."""
        self._default_file = path.strip()

    def load_file(self, path: str | Path) -> None:
        """Loads a session JSON, or imports a Serato XML's / Traktor TSI's
        triggers (every device) into a fresh draft (no "open as mapping"
        prompt). Raises on an unreadable file."""
        target = Path(path)
        if target.suffix.lower() in (".xml", ".tsi", ".csv"):
            config = read_mapping_file(target)
            self._reset(clear_name=False)
            added = self._import_config(config, target.name)
            _LOGGER.info("Imported %d trigger(s) from %s into Controller Setup", added, target)
        else:
            self._load_session(target)
        self._dirty = False

    def _maybe_load_default_file(self) -> None:
        if self._default_file_loaded:
            return
        self._default_file_loaded = True
        if not self._default_file or self._rows or self._dirty:
            return
        try:
            self.load_file(self._default_file)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError, SyntaxError) as exc:
            _LOGGER.warning("Could not load Controller Setup default file %s: %s", self._default_file, exc)
            return
        _LOGGER.info("Loaded Controller Setup default file %s", self._default_file)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._maybe_load_default_file()

    # -- capture (learn mode) ------------------------------------------------

    def _refresh_ports(self) -> None:
        refresh_checked_port_list(self._port_list, list_input_ports)
        self._fit_port_list()

    def _fit_port_list(self) -> None:
        """Side by side, the port list fills "MIDI input"'s share of the row
        (its 70 px floor only stops a collapse); stacked, nothing lends it a
        height any more, so it asks for up to six ports' rows."""
        ports = self._port_list
        if not self._profile_row.is_stacked():
            ports.setMinimumHeight(70)
            return
        row = ports.sizeHintForRow(0) if ports.count() else ports.fontMetrics().height() + 6
        ports.setMinimumHeight(max(70, min(max(ports.count(), 3), 6) * row + 2 * ports.frameWidth()))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._profile_row and event.type() == QEvent.Type.LayoutRequest:
            self._fit_port_list()
        return super().eventFilter(watched, event)

    def _refresh_output_ports(self) -> None:
        refresh_checked_port_list(self._output_port_list, list_output_ports)
        checked = any(
            self._output_port_list.item(i).checkState() == Qt.CheckState.Checked
            for i in range(self._output_port_list.count())
        )
        if self._output_port_list.count() and not checked:
            # Preserve the old single-output convenience default: the first
            # available port starts pre-selected, unlike a fresh input port
            # list, since sending MIDI (unlike listening) is only useful once
            # at least one output is chosen. Re-applied on every refresh with
            # nothing checked, including a deliberately emptied selection --
            # self.tr("Refresh output ports") restores a sane default rather than
            # leaving every send/replay action unusable.
            self._output_port_list.item(0).setCheckState(Qt.CheckState.Checked)

    def _selected_output_ports(self) -> list[str]:
        ports = [
            self._output_port_list.item(i).text()
            for i in range(self._output_port_list.count())
            if self._output_port_list.item(i).checkState() == Qt.CheckState.Checked
        ]
        if not ports:
            raise ValueError(self.tr("No output port selected"))
        return ports

    def _int(self, text: str, field: str, low: int, high: int) -> int:
        """A number typed in the MIDI Output panel; the error names the
        field in the interface language (issue #326)."""
        return _parse_int(text, self.tr(field), low, high, _number_translate)

    def _send_midi(self, *, output_port_name: str, event_type: str, channel_1_based: int, data1: int, data2: int) -> None:
        """`send_midi_message` with errors worded in the interface language
        (issue #326); the driver's own detail is kept after the colon."""
        if midi_message_type(event_type) is None:
            raise ValueError(
                self.tr("Unsupported message type '{type}': use Note On, Note Off or Control Change.").format(
                    type=event_type
                )
            )
        try:
            send_midi_message(
                output_port_name=output_port_name,
                event_type=event_type,
                channel_1_based=channel_1_based,
                data1=data1,
                data2=data2,
            )
        except Exception as exc:
            raise RuntimeError(
                self.tr("Could not send to the MIDI output '{port}': {error}").format(port=output_port_name, error=exc)
            ) from exc

    def _send_note_click(self, *, note: int, double_click: bool) -> None:
        ports = self._selected_output_ports()
        channel = self._int(self._send_channel_edit.text(), _FIELD_CHANNEL, 1, 16)
        velocity = self._int(self._send_data2_edit.text(), _FIELD_DATA2, 0, 127)
        delay_ms = self._int(self._send_delay_ms_edit.text(), _FIELD_DELAY, 0, 5_000)

        def do_click() -> None:
            for port in ports:
                self._send_midi(
                    output_port_name=port,
                    event_type="note_on",
                    channel_1_based=channel,
                    data1=note,
                    data2=velocity,
                )
                self._send_midi(
                    output_port_name=port,
                    event_type="note_off",
                    channel_1_based=channel,
                    data1=note,
                    data2=0,
                )

        do_click()
        if double_click:
            QTimer.singleShot(delay_ms, do_click)

    def _on_send_output_once_clicked(self) -> None:
        try:
            ports = self._selected_output_ports()
            for port in ports:
                self._send_midi(
                    output_port_name=port,
                    event_type=self._send_type_edit.text(),
                    channel_1_based=self._int(self._send_channel_edit.text(), _FIELD_CHANNEL, 1, 16),
                    data1=self._int(self._send_data1_edit.text(), _FIELD_DATA1, 0, 127),
                    data2=self._int(self._send_data2_edit.text(), _FIELD_DATA2, 0, 127),
                )
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            QMessageBox.critical(self, self.tr("Failed to send MIDI"), str(exc))
            return
        template = (
            self.tr("MIDI message sent to {count} output.")
            if len(ports) == 1
            else self.tr("MIDI message sent to {count} outputs.")
        )
        self._send_status.setText(template.format(count=len(ports)))

    def _on_send_output_double_clicked(self) -> None:
        try:
            note = self._int(self._send_data1_edit.text(), _FIELD_DATA1, 0, 127)
            self._send_note_click(note=note, double_click=True)
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            QMessageBox.critical(self, self.tr("Failed to send MIDI"), str(exc))
            return
        self._send_status.setText(self.tr("Double-click MIDI sequence sent."))

    def _on_send_mode_row(self, row: ControlInfo) -> None:
        """Send one mode-switch row (a Note press + release) on its own
        channel to the checked output ports."""
        try:
            note = self._int(row.data1, _FIELD_DATA1, 0, 127)
            channel = self._int(row.channels[0], _FIELD_CHANNEL, 1, 16)
            self._send_channel_edit.setText(str(channel))
            self._send_data1_edit.setText(str(note))
            self._send_note_click(note=note, double_click=False)
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            QMessageBox.critical(self, self.tr("Failed to send MIDI"), str(exc))
            return
        self._send_status.setText(
            self.tr("Sent {name} (Note {note}, channel {channel}).").format(name=row.name, note=note, channel=channel)
        )

    def _selected_row_indices(self) -> list[int]:
        selected = sorted({index.row() for index in self._table.selectedIndexes()})
        if selected:
            return selected
        return list(range(len(self._rows)))

    def session_rows(self) -> list[ControlInfo]:
        return list(self._rows)

    def recorded_session_events(self) -> list[MidiEvent]:
        return list(self._recorded_events)

    def selected_session_rows(self) -> list[ControlInfo]:
        return [self._rows[i] for i in self._selected_row_indices() if 0 <= i < len(self._rows)]

    def session_controller_name(self) -> str:
        return self._controller_name

    def _play_session_rows_once(self, row_indices: list[int]) -> tuple[int, int]:
        value = self._int(self._send_data2_edit.text(), _FIELD_DATA2, 0, 127)
        entries = [self._rows[i] for i in row_indices if 0 <= i < len(self._rows)]
        skipped = len(row_indices) - len(entries)
        total_sent = 0
        entries_skipped = 0
        for port in self._selected_output_ports():
            stats = play_control_info_entries(port, entries, value, sender=self._send_midi)
            total_sent += stats.sent_messages
            entries_skipped = stats.skipped_entries  # which entries are invalid doesn't depend on the port
        return total_sent, entries_skipped + skipped

    def _on_send_selected_rows_clicked(self) -> None:
        try:
            sent, skipped = self._play_session_rows_once(self._selected_row_indices())
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            QMessageBox.critical(self, self.tr("Failed to play rows"), str(exc))
            return
        self._send_status.setText(
            self.tr("Played selected rows: {sent} MIDI message(s), {skipped} row(s) skipped.").format(
                sent=sent, skipped=skipped
            )
        )

    def _on_send_all_rows_clicked(self) -> None:
        try:
            sent, skipped = self._play_session_rows_once(list(range(len(self._rows))))
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            QMessageBox.critical(self, self.tr("Failed to play rows"), str(exc))
            return
        self._send_status.setText(
            self.tr("Played all rows: {sent} MIDI message(s), {skipped} row(s) skipped.").format(
                sent=sent, skipped=skipped
            )
        )

    def _stop_replay(self) -> None:
        self._replay_generation += 1

    def _on_replay_recorded_session_clicked(self) -> None:
        if not self._recorded_events:
            QMessageBox.warning(self, self.tr("No recording"), self.tr("No MIDI event has been recorded in this session."))
            return
        try:
            ports = self._selected_output_ports()
        except Exception as exc:  # noqa: BLE001 - show user-facing error
            QMessageBox.critical(self, self.tr("Failed to replay session"), str(exc))
            return

        events = list(self._recorded_events)
        self._replay_generation += 1
        generation = self._replay_generation

        def schedule(index: int, previous_timestamp: float) -> None:
            if generation != self._replay_generation:
                return
            if index >= len(events):
                self._send_status.setText(
                    self.tr("Recorded session replayed: {count} event(s).").format(count=len(events))
                )
                return
            event = events[index]
            delay_ms = max(0, int((event.timestamp - previous_timestamp) * 1000))

            def send_and_continue() -> None:
                if generation != self._replay_generation:
                    return
                for port in ports:
                    replay_midi_events(port, [event], sender=self._send_midi)
                schedule(index + 1, event.timestamp)

            QTimer.singleShot(delay_ms, send_and_continue)

        self._send_status.setText(
            self.tr("Replaying recorded session ({count} event(s))…").format(count=len(events))
        )
        schedule(0, events[0].timestamp)

    def build_sync_set(self) -> ControllerSyncSet:
        """The recorded session as a controller sync set (raises ValueError)."""
        name = self._controller_name.strip()
        if not name:
            raise ValueError(self.tr("Enter a controller name first: the sync set is stored per controller."))
        sync_set = sync_set_from_events(name, self._recorded_events)
        if not sync_set.messages:
            raise ValueError(self.tr("No MIDI note/CC event has been recorded in this session."))
        return sync_set

    def _on_save_sync_set_clicked(self) -> None:
        try:
            sync_set = self.build_sync_set()
        except ValueError as exc:
            QMessageBox.warning(self, self.tr("Cannot save sync set"), str(exc))
            return
        self.syncSetSaveRequested.emit(sync_set)

    def _is_checked(self, row: int) -> bool:
        return self._port_list.item(row).checkState() == Qt.CheckState.Checked

    def start_learning_from_hint(self) -> None:
        """The empty table's button: listens to every input when none is
        ticked yet, then starts learning."""
        if not any(self._is_checked(i) for i in range(self._port_list.count())):
            for i in range(self._port_list.count()):
                self._port_list.item(i).setCheckState(Qt.CheckState.Checked)
        if not self._learning:
            self._start_learning()

    def _toggle_learning(self) -> None:
        if self._learning:
            self._stop_learning()
        else:
            self._start_learning()

    def _start_learning(self) -> None:
        selected = [self._port_list.item(i).text() for i in range(self._port_list.count()) if self._is_checked(i)]
        try:
            for name in selected:
                self._monitor.open_input(name)
        except Exception as exc:  # noqa: BLE001 - surface device-open failures without partial learning
            self._monitor.close_all()
            self._learn_status.setText(self.tr("Stopped"))
            self._learn_button.setIcon(self._get_icon("start"))
            self._learn_button.setText(self.tr("Learn"))
            self._learn_button.setToolTip(self.tr("Start learning"))
            QMessageBox.warning(self, self.tr("Cannot start MIDI learning"), str(exc))
            return
        self._learning = True
        self._learn_button.setIcon(self._get_icon("stop"))
        self._learn_button.setText(self.tr("Stop"))
        self._learn_button.setToolTip(self.tr("Stop learning"))
        self._learn_status.setText(self.tr("Listening ({count} input(s))").format(count=len(selected)))
        _LOGGER.info("Controller Setup learning started: inputs=%s", selected)
        self._timer.start()

    def _stop_learning(self) -> None:
        self._timer.stop()
        self._monitor.close_all()
        self._learning = False
        self._learn_button.setIcon(self._get_icon("start"))
        self._learn_button.setText(self.tr("Learn"))
        self._learn_button.setToolTip(self.tr("Start learning"))
        self._learn_status.setText(self.tr("Stopped"))
        _LOGGER.info("Controller Setup learning stopped (%d row(s) captured)", len(self._rows))

    def _poll(self) -> None:
        for event in self._monitor.poll():
            self._recorded_events.append(event)
            kind = _event_kind(event.event_type)
            if kind is None:
                continue
            self._maybe_add_row(event.channel, kind, event.data1, "learned", event.port)

    # -- import from Serato XML ----------------------------------------------

    def _import_config(self, config: MidiConfig, device: str = "", tsi_device: str | None = None) -> int:
        """One row per new trigger of `config`. For a Traktor `.tsi`,
        `tsi_device` limits the import to that device, and each row's Device
        column names the Traktor device it came from."""
        if config.extra_attrs.get("software") == "rekordbox":
            # rekordbox names every control, so these rows arrive named.
            return sum(
                self._maybe_add_row(row.channel, row.kind, row.data1, "rekordbox-import", device, row.section, row.name)
                for row in rekordbox.profile_rows(config)
            )
        labels = tsi_device_labels(config)
        source = "tsi-import" if labels else "xml-import"
        added = 0
        for control in config.controls:
            kind = _event_kind(control.event_type)
            if kind is None:
                continue
            index = control.extra_attrs.get("tsi_device")
            if tsi_device is not None and index != tsi_device:
                continue
            row_device = labels.get(index, device) if labels else device
            if self._maybe_add_row(control.channel, kind, control.control, source, row_device):
                added += 1
        return added

    def _choose_tsi_device(self, config: MidiConfig) -> tuple[bool, str | None]:
        """(ok, device index or None for all). Asks only when the file holds
        more than one device -- a settings export often bundles several
        controllers, and mixing them would merge unrelated triggers."""
        labels = tsi_device_labels(config)
        if len(labels) <= 1:
            return True, None
        choices = [*labels.values(), self.tr(_ALL_TSI_DEVICES)]
        choice, ok = QInputDialog.getItem(
            self,
            self.tr("Choose a Traktor device"),
            self.tr("This TSI holds several devices (usually one per controller).\nImport the triggers of:"),
            choices,
            0,
            False,
        )
        if not ok:
            return False, None
        return True, next((index for index, label in labels.items() if label == choice), None)

    def _on_import_xml_clicked(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            self.tr("Learn triggers from a mapping"),
            "",
            self.tr(
                "MIDI mappings (*.xml *.tsi *.csv);;Serato XML (*.xml);;Mixxx (*.midi.xml);;"
                "Traktor TSI (*.tsi);;rekordbox CSV (*.csv)"
            ),
        )
        if not path_str:
            return
        try:
            config = read_mapping_file(path_str)
        except Exception as exc:
            _LOGGER.exception("Failed to import mapping %s into Controller Setup", path_str)
            QMessageBox.critical(self, self.tr("Failed to import file"), str(exc))
            return
        ok, tsi_device = self._choose_tsi_device(config)
        if not ok:
            return
        added = self._import_config(config, Path(path_str).name, tsi_device)
        _LOGGER.info("Imported %d new trigger(s) from %s into Controller Setup", added, path_str)
        if config.extra_attrs.get("software") == "rekordbox":
            message = self.tr(
                "Added {count} new trigger row(s) to the profile (duplicates skipped), named and grouped "
                "as in rekordbox. Knobs, faders, jogs and LEDs were left out.\n\n"
                "Open this same file as a read-only mapping too "
                "(By Channel / By Deck / By Controller)?"
            ).format(count=added)
        else:
            message = self.tr(
                "Added {count} new trigger row(s) to the profile (duplicates skipped).\n\n"
                "Open this same file as an editable mapping too "
                "(By Channel / By Deck / By Controller)?"
            ).format(count=added)
        reply = QMessageBox.question(
            self,
            self.tr("Import complete"),
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.openMappingRequested.emit(path_str)

    # -- reference image ----------------------------------------------------

    def _update_image_label(self) -> None:
        if self._reference_image:
            self._image_label.setText(
                self.tr("Reference image: {name}").format(name=Path(self._reference_image).name)
            )
        else:
            self._image_label.setText(self.tr("No reference image"))

    def set_reference_image(self, path: str) -> None:
        self._reference_image = path.strip()
        self._update_image_label()
        self._mark_dirty()

    def _on_attach_image_clicked(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self, self.tr("Attach controller reference image"), "", self.tr("Images (*.png *.jpg *.jpeg *.webp)")
        )
        if not path_str:
            # Cancelling with an image already attached is the way to remove it.
            if self._reference_image and self._confirm(self.tr("Remove the attached reference image?")):
                self.set_reference_image("")
            return
        self.set_reference_image(path_str)
        _LOGGER.info("Attached reference image %s to Controller Setup draft %r", path_str, self._controller_name)
        QMessageBox.information(
            self,
            self.tr("Reference image attached"),
            self.tr(
                "The image is referenced by its path on this machine and saved in the session JSON. "
                "Install copies it next to the installed profile, so it keeps showing in Controller "
                "Images even if you move the original. \"Generate catalog module…\" writes "
                "reference_image='custom/<filename>'; place a copy at controllers/custom/<filename> "
                "if you want it bundled (respecting its licence — user-supplied images are your "
                "responsibility)."
            ),
        )

    # -- session save / load --------------------------------------------------

    def _rows_to_session_dict(self) -> dict:
        return {
            "version": 1,
            "controller_name": self._controller_name,
            "reference_image": self._reference_image,
            "recorded_events": [
                {
                    "direction": event.direction,
                    "channel": event.channel,
                    "event_type": event.event_type,
                    "data1": event.data1,
                    "data2": event.data2,
                    "timestamp": event.timestamp,
                    "port": event.port,
                }
                for event in self._recorded_events
            ],
            "rows": [
                {
                    "section": entry.section,
                    "name": entry.name,
                    "note_or_cc": entry.note_or_cc,
                    "channels": list(entry.channels),
                    "data1": entry.data1,
                    "source": source,
                    "device": device,
                }
                for entry, source, device in zip(self._rows, self._sources, self._devices)
            ],
        }

    def _save_session(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self._rows_to_session_dict(), indent=2))
        self._dirty = False

    def _load_session(self, path: str | Path) -> None:
        data = json.loads(Path(path).read_text())
        if data.get("version") != 1:
            raise ValueError(self.tr("Unsupported session version: {version}").format(version=repr(data.get("version"))))
        name = data["controller_name"]
        recorded_events = [MidiEvent(**raw) for raw in data.get("recorded_events", [])]
        rows = []
        sources = []
        devices = []
        for raw in data["rows"]:
            rows.append(
                ControlInfo(name, raw["section"], raw["name"], raw["note_or_cc"], tuple(raw["channels"]), raw["data1"])
            )
            sources.append(raw.get("source", "manual"))
            devices.append(raw.get("device", ""))
        self._stop_replay()
        self._controller_name = name
        self._name_edit.setText(name)
        self._reference_image = data.get("reference_image", "")
        self._update_image_label()
        self._rows = rows
        self._recorded_events = recorded_events
        self._sources = sources
        self._devices = devices
        # A loaded session is a different draft as far as this run is concerned
        # (the JSON format doesn't record what this process previously applied),
        # so it must not inherit another draft's "already applied" permission —
        # see _on_apply_clicked's hard-block and _reset's matching reset.
        self._applied_names = set()
        self._rebuild_table()
        self._dirty = False

    def _on_save_session_clicked(self) -> None:
        default_name = str(user_paths.subfolder(user_paths.DRAFTS) / f"{self._slug() or 'controller'}.json")
        path_str, _ = QFileDialog.getSaveFileName(self, self.tr("Save controller setup session"), default_name, self.tr("JSON files (*.json)"))
        if not path_str:
            return
        try:
            self._save_session(path_str)
        except OSError as exc:
            _LOGGER.exception("Failed to save Controller Setup session to %s", path_str)
            QMessageBox.critical(self, self.tr("Failed to save session"), str(exc))
            return
        _LOGGER.info("Saved Controller Setup session to %s (%d row(s))", path_str, len(self._rows))
        self.draftFileChanged.emit(path_str)

    def _on_load_session_clicked(self) -> None:
        if self._dirty and not self._confirm(self.tr("This will discard the current unsaved draft. Continue?")):
            return
        path_str, _ = QFileDialog.getOpenFileName(
            self, self.tr("Load controller setup session"), str(user_paths.subfolder(user_paths.DRAFTS)), self.tr("JSON files (*.json)")
        )
        if not path_str:
            return
        try:
            self._load_session(path_str)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            _LOGGER.exception("Failed to load Controller Setup session from %s", path_str)
            QMessageBox.critical(self, self.tr("Failed to load session"), str(exc))
            return
        _LOGGER.info("Loaded Controller Setup session from %s (%d row(s))", path_str, len(self._rows))
        self.draftFileChanged.emit(path_str)

    # -- validation / export ---------------------------------------------------

    def _validate(self) -> list[str]:
        errors: list[str] = []
        if not self._slug():
            errors.append(self.tr("Controller name must contain at least one letter or digit."))
        if not self._rows:
            errors.append(self.tr("No rows captured yet."))

        def _bad_rows(predicate) -> list[int]:
            return [i + 1 for i, entry in enumerate(self._rows) if predicate(entry)]

        missing_name = _bad_rows(lambda e: not e.name.strip())
        if missing_name:
            errors.append(self.tr("Rows missing a Name: {rows}").format(rows=missing_name))
        missing_section = _bad_rows(lambda e: not e.section.strip())
        if missing_section:
            errors.append(self.tr("Rows missing a Section: {rows}").format(rows=missing_section))
        bad_kind = _bad_rows(lambda e: e.note_or_cc not in ("NOTE", "CC"))
        if bad_kind:
            errors.append(self.tr("Rows with invalid Type (must be NOTE or CC): {rows}").format(rows=bad_kind))
        bad_channels = _bad_rows(lambda e: not e.channels or any(not c.strip() for c in e.channels))
        if bad_channels:
            errors.append(self.tr("Rows missing a Channel: {rows}").format(rows=bad_channels))

        bad_data1 = []
        for i, entry in enumerate(self._rows):
            try:
                value = int(entry.data1)
            except ValueError:
                bad_data1.append(i + 1)
            else:
                if not 0 <= value <= 127:
                    bad_data1.append(i + 1)
        if bad_data1:
            errors.append(self.tr("Rows with invalid Data1 (must be an integer 0-127): {rows}").format(rows=bad_data1))

        errors.extend(find_trigger_conflicts(self._rows, translator("ControllerSetupView")))
        return errors

    def _build_definition_with_image(self):
        """The ControllerDefinition a draft turns into, with the attached
        reference image reduced to a ``custom/<basename>`` path (see
        `_reference_image`) -- where a manually-copied bundled file would
        resolve, under `controllers/custom/`. Shared by module export and
        community submission; "Apply now" instead registers the raw absolute
        path directly (`_apply`), since it needs no bundled copy to resolve
        within the current session."""
        image_name = f"custom/{Path(self._reference_image).name}" if self._reference_image else None
        return build_definition(self._controller_name, self._rows, image_name)

    def _export_module(self, path: str | Path) -> None:
        definition = self._build_definition_with_image()
        source = generate_module_source(
            self._controller_name, definition.static_entries, definition.reference_image
        )
        Path(path).write_text(source)

    def _show_errors(self, title: str, errors: list[str]) -> None:
        """Every problem of the draft, one per row (a draft can have many)."""
        show_list(
            self,
            title,
            self.tr("{count} problem(s) to fix in this draft:").format(count=len(errors)),
            [self.tr("Problem")],
            errors,
        )

    def _on_submit_clicked(self) -> None:
        errors = self._validate()
        if errors:
            self._show_errors(self.tr("Cannot submit yet"), errors)
            return
        dialog = ControllerSubmissionDialog(summarise_source(self._sources), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        payload = build_submission_payload(self._build_definition_with_image(), dialog.metadata())
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(payload_json(payload))
        url, inlined = submission_issue_url(payload)
        opened = QDesktopServices.openUrl(QUrl(url))
        _LOGGER.info(
            "Controller Setup submission for %r: browser_opened=%s json_inlined=%s entries=%d",
            self._controller_name,
            opened,
            inlined,
            len(payload["static_entries"]),
        )
        if not opened:
            QMessageBox.warning(
                self,
                self.tr("Couldn't open the browser"),
                self.tr(
                    "The submission page couldn't be opened automatically. The profile JSON is on "
                    "your clipboard — open a new issue on the project repository and paste it there."
                ),
            )
            return
        tail = (
            self.tr("The profile JSON is already filled in on that page.")
            if inlined
            else self.tr("The profile JSON was copied to your clipboard — paste it into the code block.")
        )
        QMessageBox.information(
            self,
            self.tr("Submission opened"),
            self.tr("A pre-filled GitHub issue opened in your browser.")
            + " "
            + tail
            + "\n\n"
            + self.tr("Review it before submitting. Reference images are not included in a submission."),
        )

    def _on_check_conflicts_clicked(self) -> None:
        errors = self._validate()
        if errors:
            _LOGGER.warning("Controller Setup conflict check for %r found %d issue(s): %s", self._controller_name, len(errors), errors)
            self._show_errors(self.tr("Conflicts found"), errors)
        else:
            _LOGGER.info("Controller Setup conflict check for %r: no issues", self._controller_name)
            QMessageBox.information(self, self.tr("No conflicts"), self.tr("No missing fields or conflicting triggers found — draft looks stable."))

    def _apply(self) -> Path:
        """Install the draft (issue #175): save it as a JSON profile in the
        user's Controllers folder -- with a copy of its picture -- so it is
        loaded at every launch, and register it now."""
        folder = user_paths.controllers_dir()
        folder.mkdir(parents=True, exist_ok=True)
        slug = self._slug() or "controller"
        image = None
        if self._reference_image and Path(self._reference_image).is_file():
            source = Path(self._reference_image)
            copied = folder / f"{slug}{source.suffix.lower()}"
            if source.resolve() != copied.resolve():
                shutil.copy2(source, copied)
            image = str(copied)
        definition = dataclasses.replace(
            build_definition(self._controller_name, self._rows, image or self._reference_image or None),
            plugin_id=f"{USER_PLUGIN_PREFIX}{slug}",
        )
        path = save_controller_profile(definition, folder / f"{slug}.json")
        register(definition, replace=True)
        self._applied_names.add(self._controller_name)
        self.controllerApplied.emit(self._controller_name)
        return path

    def _on_apply_clicked(self) -> None:
        errors = self._validate()
        if errors:
            self._show_errors(self.tr("Cannot install yet"), errors)
            return
        if (
            self._controller_name in catalog.CONTROLLER_NAMES
            and self._controller_name not in self._applied_names
            and not _is_user_profile(self._controller_name)
        ):
            # Blocks silently clobbering a pre-existing controller (DDJ-XP2, XDJ-XZ, or
            # anything applied by a *different* draft) — this is in-memory only, so the
            # hand-written module on disk is untouched, but a running session that
            # replaces e.g. DDJ-XP2's full ~45-entry definition with a 4-row draft would
            # silently break every other tab that resolves triggers through it until the
            # app is restarted. Only a name this same draft already applied can be re-applied.
            _LOGGER.error(
                "Refused to apply Controller Setup draft %r: name collides with an already-loaded controller",
                self._controller_name,
            )
            QMessageBox.critical(
                self,
                self.tr("Cannot install"),
                self.tr(
                    "'{name}' is already a built-in controller. Installing would replace "
                    "its full definition with this draft's rows in every view. Pick a different controller "
                    "name for this profile."
                ).format(name=self._controller_name),
            )
            return
        if (
            _is_user_profile(self._controller_name)
            and self._controller_name not in self._applied_names
            and not self._confirm(
                self.tr(
                    "'{name}' is already one of your installed controller profiles. Replace it with this draft?"
                ).format(name=self._controller_name)
            )
        ):
            return
        try:
            path = self._apply()
        except Exception as exc:
            _LOGGER.exception("Failed to install Controller Setup draft %r", self._controller_name)
            QMessageBox.critical(self, self.tr("Failed to install"), f"{type(exc).__name__}: {exc}")
            return
        _LOGGER.info("Installed controller profile %r at %s", self._controller_name, path)
        QMessageBox.information(
            self,
            self.tr("Installed"),
            self.tr(
                "'{name}' is installed: it is active now in every view and is loaded "
                "again at every launch.\n\nSaved in {path}"
            ).format(name=self._controller_name, path=path),
        )

    def _on_export_clicked(self) -> None:
        errors = self._validate()
        if errors:
            self._show_errors(self.tr("Cannot export yet"), errors)
            return
        if self._controller_name in catalog.CONTROLLER_NAMES and not self._confirm(
            self.tr("'{name}' is already a registered controller name. Export anyway?").format(
                name=self._controller_name
            )
        ):
            return
        default_path = str(Path("src") / "djmidi" / "catalog" / f"{self._slug()}.py")
        path_str, _ = QFileDialog.getSaveFileName(self, self.tr("Generate catalog module"), default_path, self.tr("Python files (*.py)"))
        if not path_str:
            return
        if Path(path_str).exists() and not self._confirm(self.tr("{path} already exists. Overwrite?").format(path=path_str)):
            return
        try:
            self._export_module(path_str)
        except OSError as exc:
            _LOGGER.exception("Failed to write generated catalog module to %s", path_str)
            QMessageBox.critical(self, self.tr("Failed to write file"), str(exc))
            return
        _LOGGER.info("Generated catalog module for %r at %s", self._controller_name, path_str)
        slug = Path(path_str).stem
        message = self.tr(
            "Wrote {path}.\n\nOne manual step remains: add '{slug}' to the import block in "
            "catalog/__init__.py (kept alphabetical, matching the existing style) so it's picked up."
        ).format(path=path_str, slug=slug)
        if self._reference_image:
            image_name = Path(self._reference_image).name
            message += "\n\n" + self.tr(
                "The module references reference_image='custom/{image}'. Copy your image to "
                "controllers/custom/{image} for it to show in the Controller Images tab on a "
                "future launch (user-supplied images are your responsibility re: licensing)."
            ).format(image=image_name)
        QMessageBox.information(self, self.tr("Catalog module generated"), message)

    # -- lifecycle -------------------------------------------------------------

    def shutdown(self) -> None:
        """Releases MIDI ports and cancels replay when the app is closing."""
        self._stop_replay()
        if self._learning:
            self._stop_learning()


__all__ = ["ControllerSetupView"]
