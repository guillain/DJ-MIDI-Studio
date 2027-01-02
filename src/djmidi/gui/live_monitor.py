"""Live Monitor tab: watches real MIDI traffic (polled, see midi_io.py) and
shows it as a log, resolving each event through the same catalog.py lookup
used everywhere else, plus the loaded config's Serato function if one
matches. An input whose trigger fires two or more different functions on the
same deck of the loaded mapping (validator.find_deck_conflicts) is flagged in
its log row and counted. Doesn't have its own Layout view — it drives the three existing
ControllerLayoutViews via MainWindow.highlight_live_event()."""

from __future__ import annotations

import csv
import dataclasses
import json
import logging
import queue
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import mido
from PySide6.QtCore import QT_TRANSLATE_NOOP, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog, live_dataset, midi_io, system_usb_log, user_paths
from djmidi.deck_follow import FOLLOW_PORT_NAME
from djmidi.deck_layers import DeckLayers
from djmidi.gui import help_texts, machine, simple_mode
from djmidi.gui.action_groups import CheckBoxLabel
from djmidi.gui.compact import button_flow, compact_box, fit_list_to_rows
from djmidi.gui.empty_state import EmptyState
from djmidi.gui.help_button import help_button
from djmidi.gui.jog import jog_cell_keys_for_event
from djmidi.gui.mapping_group import build_mapping_groups
from djmidi.gui.port_list_utils import refresh_checked_port_list
from djmidi.gui.scroll_utils import AutoSizeScrollArea
from djmidi.gui.set_analysis_dialog import SetAnalysisDialog
from djmidi.gui.translation import translator
from djmidi.gui.window_size import ResponsiveRow
from djmidi.live_dataset import LiveDataset
from djmidi.live_filter import BEND, CC, NOTES, LogFilter
from djmidi.midi_export import write_midi_file
from djmidi.midi_io import MidiEvent, MidiMonitor, list_input_ports
from djmidi.model import MidiConfig
from djmidi.noisy_ports import NoiseMeter
from djmidi.pad_latency import FAST_POLL_MS, POLL_MS
from djmidi.session_recorder import SessionRecorder, companion
from djmidi.set_analysis import analyse, load_set, load_tracks
from djmidi.validator import DeckConflict, TriggerKey, find_deck_conflicts

_MAX_ROWS = 500
# How often a live set recording looks for newly plugged inputs.
PORT_CHECK_MS = 500
MACHINE_ALERT_MS = 20_000  # how long the big "disconnected" warning stays over every app
_POLL_INTERVAL_MS = POLL_MS
# A read whose events take longer than this to handle is logged as a warning:
# the GUI thread is busy that long (issue: freezes under MIDI bursts).
SLOW_BATCH_MS = 250
# A read this large is logged (info) even when fast: what floods the input
# (a jog, a fader sweep, LED feedback, a MIDI loop) is worth knowing.
BURST_EVENTS = 200


def describe_burst(events) -> str:
    """'XDJ-XZ (1) Control Change ch1 #34 ×580, …': the five commonest
    (port, type, channel, number) of a batch, for the log."""
    from collections import Counter

    counts = Counter((e.port or "?", e.direction, e.event_type, e.channel, e.data1) for e in events)
    parts = [
        f"{port} {'out ' if direction == 'out' else ''}{kind} ch{channel} #{data1} ×{count}"
        for (port, direction, kind, channel, data1), count in counts.most_common(5)
    ]
    if len(counts) > 5:
        parts.append(f"… {len(counts) - 5} other message(s)")
    return ", ".join(parts)
# Amber, readable on both light and dark themes behind default text.
_CONFLICT_BRUSH = QBrush(QColor(255, 176, 32, 90))

_VIRTUAL_MONITOR_HELP = QT_TRANSLATE_NOOP(
    "LiveMonitorView",
    "Creates a virtual MIDI destination named '{name}'. CoreMIDI won't let this app silently see what "
    "Serato sends to a real hardware output, so to monitor that direction you must "
    "manually add this virtual port as an *additional* MIDI output in Serato's own "
    "MIDI setup (alongside your real controller).",
)

_LOGGER = logging.getLogger(__name__)


class LiveMonitorView(QWidget):
    eventReceived = Signal(object)  # MidiEvent
    # The short "controllers on different decks" warning, "" once they agree (#550).
    deckAlertChanged = Signal(str)
    followRequested = Signal()  # the DJ asked for the DDJ-XP2 to follow the XDJ-XZ's decks
    # A machine went away during a recorded set ("" once back or after MACHINE_ALERT_MS).
    machineAlertChanged = Signal(str)
    # Around every read's events (one MIDI poll), so views redraw once.
    batchStarted = Signal()
    batchFinished = Signal()
    # Where Analyse a set looks for the tracks of a set recorded without them ({source: folder}; None = usual folders).
    history_dirs: dict | None = None
    portNamesChanged = Signal(list)
    # self.tr("Sync controllers") clicked; MainWindow owns the stored sync sets.
    syncRequested = Signal()

    def __init__(self, on_event: Callable[[MidiEvent], None] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._monitor = MidiMonitor()
        self._config: MidiConfig | None = None
        self._function_lookup: dict[tuple[str, str, str], list[str]] = {}
        self._conflicts: dict[TriggerKey, list[DeckConflict]] = {}
        self._conflict_hits = 0
        self._conflict_triggers: set[TriggerKey] = set()
        self._events: list[MidiEvent] = []
        self._running = False
        # Unlimited recording of a live set, streamed to Logs/ (the log above
        # keeps the last _MAX_ROWS events only).
        self._recorder: SessionRecorder | None = None
        self._sent: queue.SimpleQueue = queue.SimpleQueue()
        self._unwatch_sent: Callable[[], None] = lambda: None
        # Tests → Machines Power-On: what each machine sends as it starts.
        self.power_on = None  # power_on.PowerOnSession while that window is open
        # "Record all": the DJ software's history, read while recording.
        self._history_watcher = None
        self._history_timer = QTimer(self)
        self._history_timer.setInterval(5000)
        self._history_timer.timeout.connect(self._poll_history)
        # ... and every MIDI input plugged in while recording, from its first
        # message (a controller's power-on handshake).
        self._ports_timer = QTimer(self)
        self._ports_timer.setInterval(PORT_CHECK_MS)
        self._ports_timer.timeout.connect(self._open_new_inputs)
        # extra manifest values from the main window (mapping file, …)
        self.manifest_provider: Callable[[], dict[str, object]] | None = None
        # the active sync scene, kept with a set saved as a dataset
        self.active_scene_provider: Callable[[], str | None] | None = None
        self.last_recording: Path | None = None
        # macOS: the system's USB and MIDI-driver lines beside the recording (real app only).
        self.capture_system_log = False
        # True when a recording should also open the virtual monitor (what the DJ software sends).
        self.output_monitor_provider: Callable[[], bool] | None = None
        self._system_log: subprocess.Popen | None = None
        # Set while the menu bar's ● Rec records (issue #307): Start/Stop and
        # the port choice are frozen, and an auto-start is deferred to unlock.
        self._lock_reason: str | None = None
        self._auto_start_pending = False

        if on_event is not None:
            self.eventReceived.connect(on_event)

        self._port_list = QListWidget()
        self._port_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        refresh_button = QPushButton(self.tr("Refresh ports"))
        refresh_button.clicked.connect(self._refresh_ports)
        select_all_button = QPushButton(self.tr("Select all sources"))
        select_all_button.clicked.connect(self._select_all_sources)
        self._ports_box = ports_box = QGroupBox(self.tr("Input sources (check to monitor)"))
        ports_layout = QVBoxLayout(ports_box)
        compact_box(ports_layout)
        ports_layout.addWidget(self._port_list)
        ports_layout.addWidget(button_flow([refresh_button, select_all_button]))
        ports_layout.addStretch(1)

        self._virtual_checkbox = QCheckBox()
        self._virtual_label = CheckBoxLabel(
            self.tr("Create virtual monitor destination (for Serato output)"), self._virtual_checkbox
        )
        virtual_row = QHBoxLayout()
        virtual_row.addWidget(self._virtual_checkbox, 0, Qt.AlignmentFlag.AlignTop)
        virtual_row.addWidget(self._virtual_label, 1)
        virtual_help = QLabel(self.tr(_VIRTUAL_MONITOR_HELP).format(name=MidiMonitor.VIRTUAL_MONITOR_NAME))
        virtual_help.setWordWrap(True)
        self._start_button = QPushButton(self.tr("Start monitoring"))
        self._start_button.clicked.connect(self._toggle_running)
        self._start_button.setDefault(True)
        self._start_button.setObjectName("primaryAction")
        self._start_button.setProperty("primary", True)
        self._status_label = QLabel(self.tr("Stopped"))
        self._conflict_label = QLabel()
        self._conflict_label.setWordWrap(True)
        self._conflict_label.setToolTip(
            self.tr(
                "Live inputs that fire two or more different functions on the same deck "
                "in the loaded mapping. Serato's identical repeated triggers are not conflicts."
            )
        )
        self._update_conflict_label()
        clear_button = QPushButton(self.tr("Clear log"))
        clear_button.clicked.connect(self._clear_log)
        save_button = QPushButton(self.tr("Save log…"))
        save_button.clicked.connect(self._save_log)
        self._record_button = QPushButton(self.tr("Record live set"))
        self._record_button.setToolTip(
            self.tr(
                "Records every MIDI event from now on, with no limit, to a file in the Logs folder "
                "(the log above keeps the last 500 only). Starts monitoring every MIDI input if it isn't running."
            )
        )
        self._record_button.clicked.connect(self._toggle_recording)
        self._analyse_button = QPushButton(self.tr("Analyse a set…"))
        self._analyse_button.setToolTip(
            self.tr("Opens a recorded live set and shows which controls you used, how often and in which order.")
        )
        self._analyse_button.clicked.connect(self.choose_set_to_analyse)
        self.analyse_last_button = QPushButton(self.tr("Analyse this set"))
        self.analyse_last_button.setToolTip(
            self.tr("The set you just recorded: the machines, the clocks, the controls you used. Save it as a dataset from there.")
        )
        self.analyse_last_button.clicked.connect(self.analyse_last)
        self.analyse_last_button.hide()  # shown once a recording stopped
        # Which deck each controller side is on, and when two differ (golden rule).
        self.deck_layers = DeckLayers()
        self.noise = NoiseMeter()  # inputs that keep sending by themselves (Test Center)
        self.deck_alert = ""  # the short warning while two controllers differ
        self.lost_inputs: dict[str, float] = {}  # recorded inputs gone during the set → when (Unix)
        self.machine_alert = ""
        self._machine_alert_timer = QTimer(self)
        self._machine_alert_timer.setSingleShot(True)
        self._machine_alert_timer.setInterval(MACHINE_ALERT_MS)
        self._machine_alert_timer.timeout.connect(lambda: self._set_machine_alert(""))
        self.decks_label = QLabel()
        self.decks_label.setWordWrap(True)
        self.decks_label.setToolTip(
            self.tr(
                "Each controller switches between decks 1/3 and 2/4 on its own, and Serato follows each one. "
                "This line says where they stand and warns when two of them play different decks."
            )
        )
        self.decks_label.hide()  # shown once a controller switched decks
        # offered while the XDJ-XZ and the DDJ-XP2 disagree: one click and the XP2 plays the XZ's decks
        self.follow_button = QPushButton(self.tr("Let the DDJ-XP2 follow the XDJ-XZ"))
        self.follow_button.setToolTip(
            self.tr("Switch decks on the XDJ-XZ only: the app moves the DDJ-XP2's pads to the same deck")
        )
        self.follow_button.clicked.connect(self.followRequested)
        self.follow_button.hide()
        self._recording_label = QLabel()
        self._recording_label.setWordWrap(True)
        self._recording_label.hide()  # shown once there's something to say
        self._recording_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._sync_button = QPushButton(self.tr("Sync controllers"))
        self._sync_button.setToolTip(
            self.tr(
                "Send each controller its recorded initialization set "
                "(recorded with ● Rec or in Controller Setup, listed in Preferences → Controller sync)."
            )
        )
        self._sync_button.clicked.connect(self.syncRequested)

        controls_box = QGroupBox(self.tr("Monitor"))
        controls_layout = QVBoxLayout(controls_box)
        compact_box(controls_layout)
        # the help button shares the status line instead of a row of its own
        status_row = QHBoxLayout()
        status_row.setContentsMargins(0, 0, 0, 0)
        status_row.addWidget(self._status_label, 1)
        status_row.addWidget(help_button(self, *help_texts.LIVE_MONITOR), 0, Qt.AlignmentFlag.AlignTop)
        controls_layout.addLayout(status_row)
        self._build_monitor_machine()
        controls_layout.addLayout(virtual_row)
        # Golden rule: the CoreMIDI explanation is reference, not a step --
        # it moves to the tooltip of the option it explains.
        virtual_help.hide()
        self._virtual_checkbox.setToolTip(virtual_help.text())
        self._virtual_label.setToolTip(virtual_help.text())
        controls_layout.addWidget(self._conflict_label)
        # buttons side by side, wrapping in a narrow dock (not one full-width row each)
        controls_layout.addWidget(button_flow([self._start_button, self._record_button, clear_button, save_button]))
        controls_layout.addWidget(self._recording_label)
        controls_layout.addWidget(self.analyse_last_button)
        controls_layout.addWidget(self.decks_label)
        controls_layout.addWidget(self.follow_button)
        controls_layout.addWidget(button_flow([self._analyse_button, self._sync_button]))
        controls_layout.addStretch(1)

        # Side by side when wide, one under the other in a narrow dock: nothing cut (tool-window audit).
        top_row = ResponsiveRow([(ports_box, 1), (controls_box, 1)])

        self._log = QTableWidget(0, 8)
        self._log.setMinimumHeight(140)  # its empty state (title, text, button) stays readable
        self.log_empty_state = EmptyState(
            self._log,
            "",
            self.tr("Nothing received yet"),
            self.tr("Start monitoring, then press a button on a ticked controller: every message shows here, named."),
            (self.tr("Start monitoring"), self.ensure_monitoring_started),
            is_empty=lambda: self._log.rowCount() == 0,
        )
        self._log.setHorizontalHeaderLabels(
            [
                self.tr("Time"),
                self.tr("Dir"),
                self.tr("Source device"),
                self.tr("Channel"),
                self.tr("Type"),
                self.tr("Data1"),
                self.tr("Data2"),
                self.tr("Physical / Serato"),
            ]
        )
        self._log.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._log.setColumnWidth(2, 180)
        self._log.horizontalHeader().setStretchLastSection(True)

        # top_row ("Input sources" + self.tr("Monitor")) had no scroll protection --
        # found while widening the issue #19 clipping audit: at a narrow
        # enough docked width, this dock's real minimum width exceeds the
        # window, and QMainWindow lets this dock's geometry extend past the
        # window's right edge rather than shrink below its floor, silently
        # clipping this dock's own title bar (Undock/Close) along with it.
        # Same fix as Controller Setup's header region: wrap only top_row,
        # not self._log too -- a QTableWidget is already its own
        # QAbstractScrollArea (internal scrollbars handle any column
        # overflow on its own), so it doesn't need -- and, per the Draft
        # panel fix's own lesson, must NOT get -- a second, outer
        # QScrollArea: nesting one changes how the layout negotiates space
        # and can make things worse, not better. AutoSizeScrollArea (not a
        # plain QScrollArea) for the same reason as that fix: self._log has
        # stretch=1 below, so a plain QScrollArea's sizeHint (which doesn't
        # track its content) would starve top_row of room even on a window
        # plenty tall enough for both.
        top_row_container = QWidget()
        top_column = QVBoxLayout(top_row_container)
        top_column.setContentsMargins(0, 0, 0, 0)
        top_column.addWidget(top_row)
        # Issue #447: the log filters scroll with the rest of the top area.
        top_column.addWidget(self._build_filter_row())
        top_scroll = AutoSizeScrollArea()
        top_scroll.setWidgetResizable(True)
        top_scroll.setFrameShape(QFrame.Shape.NoFrame)
        top_scroll.setStyleSheet("QScrollArea { background: transparent; }")
        top_scroll.viewport().setAutoFillBackground(False)
        top_scroll.viewport().setStyleSheet("background: transparent;")
        top_scroll.setWidget(top_row_container)

        # The DJ drags the line between the controls and the log to give either the room
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(8)
        self.splitter.addWidget(top_scroll)
        self.splitter.addWidget(self._log)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        # the whole monitor on the machine's faceplate: its screen on top, the sources, controls and log under it
        body = QVBoxLayout(self.monitor_machine.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.addWidget(self.monitor_screen)
        body.addWidget(self.splitter, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self.monitor_machine)
        self._top_fitted = False

        # Simple mode (golden rule): the log names what was pressed; the raw
        # MIDI columns, the virtual port and the fine filters are Expert tools.
        simple_mode.expert_only(self._virtual_checkbox)
        simple_mode.expert_only(self._virtual_label)
        simple_mode.expert_only(save_button)
        self.save_log_button = save_button
        simple_mode.on_change(self._show_for_mode)

        self._timer = QTimer(self)
        self._in_batch = False
        self._timer.setInterval(_POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._poll)

        self._refresh_ports()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._top_fitted:
            self._top_fitted = True
            QTimer.singleShot(0, self.fit_controls_height)

    def fit_controls_height(self) -> None:
        """The controls start at the height they need at this width; the log gets the rest (the DJ can then drag
        the line between them)."""
        top = self.splitter.widget(0)
        content = top.widget()
        width = top.viewport().width() or self.width()
        needed = content.heightForWidth(width) if content.hasHeightForWidth() else -1
        if needed <= 0:
            needed = content.minimumSizeHint().height()
        total = sum(self.splitter.sizes())
        top_height = min(needed + 4, max(total - self._log.minimumHeight(), 0))
        self.splitter.setSizes([top_height, max(total - top_height, 0)])

    def set_config(self, config: MidiConfig | None) -> None:
        self._config = config
        self._function_lookup = {}
        self._conflicts = find_deck_conflicts(config) if config is not None else {}
        self._reset_conflict_count()
        if config is not None:
            for group in build_mapping_groups(config):
                key = (group.channel, group.event_type, group.control_no)
                self._function_lookup.setdefault(key, []).append(
                    self.tr("deck {deck} slot {slot}: {tag} [{event}]").format(
                        deck=group.deck_id, slot=group.slot_id, tag=group.tag, event=group.event
                    )
                )

    def _refresh_ports(self) -> None:
        refresh_checked_port_list(self._port_list, list_input_ports)
        fit_list_to_rows(self._port_list)
        self.portNamesChanged.emit(self.input_port_names())

    def input_port_names(self) -> list[str]:
        return [
            self._port_list.item(row).text()
            for row in range(self._port_list.count())
        ]

    def _select_all_sources(self) -> None:
        """Checks every currently available MIDI input source."""
        for row in range(self._port_list.count()):
            self._port_list.item(row).setCheckState(Qt.CheckState.Checked)

    def _is_checked(self, row: int) -> bool:
        return self._port_list.item(row).checkState() == Qt.CheckState.Checked

    def _toggle_running(self) -> None:
        if self._lock_reason is not None:
            return
        if self._running:
            self._stop()
        else:
            self._start()

    def _start(self) -> None:
        selected = [self._port_list.item(i).text() for i in range(self._port_list.count()) if self._is_checked(i)]
        try:
            for name in selected:
                self._monitor.open_input(name)
            if self._virtual_checkbox.isChecked():
                self._monitor.open_virtual_monitor()
        except Exception as exc:  # noqa: BLE001 - surface device-open failures without a partial monitor
            self._monitor.close_all()
            self._status_label.setText(self.tr("Stopped"))
            self._set_start_label(False)
            QMessageBox.warning(self, self.tr("Cannot start monitoring"), str(exc))
            return
        self._running = True
        self._set_start_label(True)
        status = (
            self.tr("Running ({count} input(s), virtual monitor)")
            if self._virtual_checkbox.isChecked()
            else self.tr("Running ({count} input(s))")
        )
        self._status_label.setText(status.format(count=len(selected)))
        _LOGGER.info(
            "Live Monitor started: inputs=%s, virtual_monitor=%s", selected, self._virtual_checkbox.isChecked()
        )
        self._timer.start()

    def _build_monitor_machine(self) -> QWidget:
        """The monitor as a machine (machines look only): the newest message on its screen, how many came in,
        a power light while it listens. Classic shows the panel exactly as before."""
        self.monitor_machine = machine.MachineFrame(self.tr("Monitor"), classic="plain", component=machine.MONITOR)
        self.monitor_screen = machine.LcdScreen()
        self.monitor_screen_event = self.monitor_screen.add_line(14)
        self.monitor_screen_detail = self.monitor_screen.add_line(10)
        self.monitor_screen_event.setText(self.tr("WAITING FOR MIDI"))
        self._screen_count = 0
        machine.machine_only(self.monitor_screen)  # its Start keeps the accent colour: the next step stays obvious
        return self.monitor_machine

    def _show_on_screen(self, event: MidiEvent, detail: str) -> None:
        """The newest message shown on the monitor machine's screen, in plain words first."""
        self._screen_count += 1
        arrow = "→" if event.direction == "out" else "←"
        self.monitor_screen_event.setText(
            self.tr("{arrow} {kind} · CH {channel} · {number} · {value}").format(
                arrow=arrow, kind=event.event_type.upper(), channel=event.channel, number=event.data1, value=event.data2
            )
        )
        self.monitor_screen_detail.setText(
            self.tr("Total {count} · {port} · {detail}").format(
                count=self._screen_count, port=event.port or self.tr("(unknown)"), detail=detail
            )
        )

    def _set_start_label(self, running: bool) -> None:
        """Start is the next step (accent colour) while stopped; Stop is a plain button."""
        if hasattr(self, "monitor_machine"):
            self.monitor_machine.set_power(running)
        self._start_button.setText(self.tr("Stop monitoring") if running else self.tr("Start monitoring"))
        self._start_button.setProperty("primary", not running)
        # the empty log never offers to start what already runs
        if self.log_empty_state.button is not None:
            self.log_empty_state.button.setVisible(not running)
        self.log_empty_state.set_hint(
            self.tr("Monitoring: press a button on a ticked controller and it shows here, named.")
            if running
            else self.tr("Start monitoring, then press a button on a ticked controller: every message shows here, named.")
        )
        self._start_button.style().unpolish(self._start_button)
        self._start_button.style().polish(self._start_button)

    def _stop(self) -> None:
        self.stop_recording()
        self._timer.stop()
        self._monitor.close_all()
        self._running = False
        self._set_start_label(False)
        self._status_label.setText(self.tr("Stopped"))
        _LOGGER.info("Live Monitor stopped")

    def set_fast_poll(self, fast: bool) -> None:
        """Read MIDI more often while pads carry sounds: a press waits half a read interval on average."""
        self._timer.setInterval(FAST_POLL_MS if fast else POLL_MS)

    def _poll(self) -> None:
        self._record_sent()
        events = self._monitor.poll()
        if not events:
            return
        started = time.monotonic()
        # One batch per read: the controller drawings coalesce every change
        # of the batch into a single redraw (see gui/deferred_rebuild.py).
        self.batchStarted.emit()
        self._in_batch = True
        try:
            for event in events:
                self._events.append(event)
                if self._recorder is not None:
                    self._recorder.record(event)
                if event.direction == "in" and event.port:
                    self.noise.feed(event.port, time.monotonic())
                if self.power_on is not None and event.direction == "in":
                    self.power_on.feed(event.port, event.event_type, None, time.monotonic())
                while len(self._events) > _MAX_ROWS:
                    self._events.pop(0)
                self._append_event(event)
                self.eventReceived.emit(event)
        finally:
            self._in_batch = False
            self._log.scrollToBottom()
            if self.is_recording:
                self._update_recording_label()
            self._update_filter_count()
            self.batchFinished.emit()
        elapsed_ms = (time.monotonic() - started) * 1000
        if elapsed_ms >= SLOW_BATCH_MS:
            _LOGGER.warning(
                "Live MIDI: %d event(s) took %.0f ms to process (the window doesn't respond meanwhile): %s",
                len(events), elapsed_ms, describe_burst(events),
            )
        elif len(events) >= BURST_EVENTS:
            _LOGGER.info("Live MIDI burst: %d event(s) in %.0f ms: %s", len(events), elapsed_ms, describe_burst(events))

    # -- log filters (issue #447): display only --------------------------

    def _build_filter_row(self) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        show_label = QLabel(self.tr("Show"))
        layout.addWidget(show_label)
        self.filter_port = QComboBox()
        self.filter_port.addItem(self.tr("All ports"), "")
        self.filter_port.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.filter_direction = QComboBox()
        for label, directions in (
            (self.tr("In and out"), ("in", "out")),
            (self.tr("In only"), ("in",)),
            (self.tr("Out only"), ("out",)),
        ):
            self.filter_direction.addItem(label, directions)
        self.filter_kinds = {}
        layout.addWidget(self.filter_port)
        layout.addWidget(self.filter_direction)
        for kind, label in ((NOTES, self.tr("Notes")), (CC, self.tr("CC")), (BEND, self.tr("Pitch bend"))):
            box = QCheckBox(label)
            box.setChecked(True)
            box.toggled.connect(lambda _on: self._apply_filter())
            self.filter_kinds[kind] = box
            layout.addWidget(box)
        self._expert_filters = [show_label, self.filter_port, self.filter_direction, *self.filter_kinds.values()]
        self.filter_hide_jogs = QCheckBox(self.tr("Hide jog wheels"))
        self.filter_hide_jogs.setToolTip(self.tr("Jog wheels send dozens of messages per turn."))
        self.filter_hide_jogs.toggled.connect(lambda _on: self._apply_filter())
        layout.addWidget(self.filter_hide_jogs)
        layout.addStretch(1)
        self.filter_count = QLabel()
        layout.addWidget(self.filter_count)
        self.filter_port.currentIndexChanged.connect(lambda _i: self._apply_filter())
        self.filter_direction.currentIndexChanged.connect(lambda _i: self._apply_filter())
        row.setToolTip(self.tr("Only hides log rows: monitoring, captures and Save log… keep every message."))
        return row

    _RAW_COLUMNS = (1, 3, 4, 5, 6)  # Dir, Channel, Type, Data1, Data2

    def _show_for_mode(self, expert: bool) -> None:
        """Simple mode shows time, device and name; Expert adds the raw MIDI."""
        for column in self._RAW_COLUMNS:
            self._log.setColumnHidden(column, not expert)
        if not expert:  # no hidden filter may keep rows hidden
            self.filter_port.setCurrentIndex(0)
            self.filter_direction.setCurrentIndex(0)
            for box in self.filter_kinds.values():
                box.setChecked(True)
        for widget in self._expert_filters:
            widget.setVisible(expert)

    def log_filter(self) -> LogFilter:
        return LogFilter(
            port=self.filter_port.currentData() or "",
            kinds=frozenset(kind for kind, box in self.filter_kinds.items() if box.isChecked()),
            directions=frozenset(self.filter_direction.currentData() or ("in", "out")),
            hide_jogs=self.filter_hide_jogs.isChecked(),
        )

    def _shown(self, event: MidiEvent, log_filter: LogFilter | None = None) -> bool:
        log_filter = log_filter or self.log_filter()
        is_jog = log_filter.hide_jogs and bool(jog_cell_keys_for_event(event.channel, event.event_type, event.data1))
        return log_filter.accepts(event, is_jog)

    def _remember_port(self, port: str) -> None:
        if port and self.filter_port.findData(port) < 0:
            self.filter_port.addItem(port, port)

    def _apply_filter(self) -> None:
        log_filter = self.log_filter()
        hidden = 0
        for row in range(self._log.rowCount()):
            item = self._log.item(row, 0)
            event = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
            hide = event is not None and not self._shown(event, log_filter)
            self._log.setRowHidden(row, hide)
            hidden += hide
        self._update_filter_count(hidden)

    def _update_filter_count(self, hidden: int | None = None) -> None:
        if hidden is None:
            hidden = sum(self._log.isRowHidden(row) for row in range(self._log.rowCount()))
        self.filter_count.setText(
            self.tr("{hidden} of {total} hidden").format(hidden=hidden, total=self._log.rowCount()) if hidden else ""
        )

    def visible_rows(self) -> int:
        return sum(not self._log.isRowHidden(row) for row in range(self._log.rowCount()))

    def set_following(self, controllers: set[str]) -> None:
        """Controllers the app makes follow another's decks: their own deck layer no longer warns."""
        self.deck_layers.set_following(controllers)
        alert = self.deck_layers.alert(translator("DeckLayers"))
        if alert != self.deck_alert:
            self.deck_alert = alert
            self.deckAlertChanged.emit(alert)
        self._refresh_follow_offer()

    def _refresh_follow_offer(self) -> None:
        layers = self.deck_layers
        both = {"XDJ-XZ", "DDJ-XP2"} <= (layers.present | set(layers.decks))
        self.follow_button.setVisible(bool(self.deck_alert) and both and "DDJ-XP2" not in layers.following)

    def _update_decks(self, event: MidiEvent) -> None:
        if self.deck_layers.feed(
            event.port, event.direction, event.event_type, event.channel, event.data1, event.data2
        ):
            translate = translator("DeckLayers")
            self.decks_label.setText(self.deck_layers.summary(translate))
            self.decks_label.show()
            alert = self.deck_layers.alert(translate)
            self.note_event("deck", port=event.port, decks={k: dict(v) for k, v in self.deck_layers.decks.items()})
            if alert != self.deck_alert:
                self.deck_alert = alert
                self.note_event("deck_alert", text=self.deck_layers.alert())  # English, whatever the UI language
                self.deckAlertChanged.emit(alert)
                self._refresh_follow_offer()

    def _append_event(self, event: MidiEvent) -> None:
        self._update_decks(event)
        hits = catalog.lookup(event.channel, event.event_type, event.data1)
        if event.port:
            # catalog.lookup() is intentionally controller-agnostic because a
            # config does not identify the hardware that sent an event.  The
            # live monitor does know the source port, so avoid showing a
            # matching control from another controller (e.g. DDJ-1000 when a
            # DDJ-XP2 sent the event).
            source = event.port.casefold()
            hits = [hit for hit in hits if hit.controller.casefold() in source]
        physical = "; ".join(h.name for h in hits)
        trigger = (event.channel, event.event_type, event.data1)
        functions = self._function_lookup.get(trigger, [])
        conflicts = self._conflicts.get(trigger, []) if event.direction == "in" else []
        conflict_text = ""
        if conflicts:
            conflict_text = self.tr("CONFLICT ") + "; ".join(c.describe(translator("Validator")) for c in conflicts)
            self._count_conflict(event, trigger)
        detail = " | ".join(part for part in (conflict_text, physical, "; ".join(functions)) if part) or self.tr("(unknown)")

        row = self._log.rowCount()
        self._log.insertRow(row)
        values = [
            time.strftime("%H:%M:%S", time.localtime()),
            event.direction.upper(),
            event.port or self.tr("(unknown)"),
            event.channel,
            event.event_type,
            event.data1,
            event.data2,
            detail,
        ]
        for col, value in enumerate(values):
            item = QTableWidgetItem(value)
            if conflicts:
                item.setBackground(_CONFLICT_BRUSH)
                item.setToolTip(conflict_text)
            self._log.setItem(row, col, item)
        self._log.item(row, 0).setData(Qt.ItemDataRole.UserRole, event)
        self._remember_port(event.port)
        if not self._shown(event):
            self._log.setRowHidden(row, True)
        elif machine.plated_at(self.monitor_machine):
            self._show_on_screen(event, detail)
        if not self._in_batch:
            self._log.scrollToBottom()

        while self._log.rowCount() > _MAX_ROWS:
            self._log.removeRow(0)
        if not self._in_batch:
            self._update_filter_count()

    def _count_conflict(self, event: MidiEvent, trigger: TriggerKey) -> None:
        # A Note On with velocity 0 is a release: still flagged in its row, but
        # not counted again, so one press = one conflict hit.
        if event.event_type == "Note On" and event.data2 == "0":
            return
        self._conflict_hits += 1
        self._conflict_triggers.add(trigger)
        self._update_conflict_label()

    def _reset_conflict_count(self) -> None:
        self._conflict_hits = 0
        self._conflict_triggers = set()
        self._update_conflict_label()

    def _update_conflict_label(self) -> None:
        if not self._conflicts:
            self._conflict_label.setText(self.tr("Conflicts: none in the loaded mapping"))
            return
        self._conflict_label.setText(
            self.tr(
                "Conflicts: {hits} live hit(s) on {triggers} trigger(s) "
                "({conflicts} conflicting trigger(s) in the mapping)"
            ).format(hits=self._conflict_hits, triggers=len(self._conflict_triggers), conflicts=len(self._conflicts))
        )

    def conflict_counts(self) -> tuple[int, int]:
        """(live conflicting hits, distinct conflicting triggers hit) since the
        last Clear log or mapping load."""
        return self._conflict_hits, len(self._conflict_triggers)

    # -- live set recording ---------------------------------------------

    @property
    def is_recording(self) -> bool:
        return self._recorder is not None and self._recorder.is_recording

    @property
    def recording_path(self) -> Path | None:
        """The live set recording going on, None when none is."""
        return self._recorder.path if self.is_recording else None

    def _toggle_recording(self) -> None:
        if self.is_recording:
            self.stop_recording()
        else:
            self.start_recording()

    def start_recording(self) -> Path | None:
        """Starts monitoring every source if needed, then records every event to a new
        file in Logs/; None when monitoring or the file can't start."""
        if self.is_recording:
            return self._recorder.path
        if not self._running:
            if self._lock_reason is not None:
                return None
            self.ensure_monitoring_started()
            if not self._running:
                self._show_recording_text(self.tr("No MIDI input to record: plug in a controller first."))
                return None
        if self.output_monitor_provider is not None and self.output_monitor_provider():
            try:
                self._monitor.open_virtual_monitor()
            except Exception:  # the recording goes on without the output side
                _LOGGER.warning("Could not open the virtual monitor for the recording", exc_info=True)
        recorder = SessionRecorder(user_paths.subfolder(user_paths.LOGS))
        try:
            path = recorder.start(self._recording_manifest())
        except OSError as exc:
            _LOGGER.exception("Failed to start the live set recording")
            self._show_recording_text(self.tr("Couldn't start recording: {error}").format(error=exc))
            return None
        self._recorder = recorder
        self._monitor.raw_sink = self._on_raw
        self._sent = queue.SimpleQueue()
        self._unwatch_sent = midi_io.watch_sent(
            lambda port, data, at, direction="app": self._sent.put((port, data, at, direction))
        )
        self._start_system_log(path)
        self._start_history_watch()
        self._ports_timer.start()
        self._record_button.setText(self.tr("Stop recording"))
        self._update_recording_label()
        return path

    def _start_system_log(self, path: Path) -> None:
        """macOS's log of USB devices arriving and leaving, and of its MIDI driver, while recording."""
        if not self.capture_system_log or not system_usb_log.available():
            return
        # A plain child process, not a QProcess: nothing of it reaches Qt's event loop, so its end can't
        # land on a destroyed Qt object while the app quits (segfaults when the app was stopped, 2026-12-29).
        try:
            with open(companion(path, system_usb_log.SYSTEM_LOG_SUFFIX), "wb") as output:
                self._system_log = subprocess.Popen(
                    [str(system_usb_log.LOG_TOOL), *system_usb_log.stream_arguments()],
                    stdout=output,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                )
        except OSError:
            _LOGGER.warning("Cannot capture the system log while recording", exc_info=True)

    def _stop_system_log(self) -> None:
        process, self._system_log = self._system_log, None
        if process is not None:
            process.terminate()
            try:
                process.wait(2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(1)

    def _record_sent(self) -> None:
        """What the app itself sent (sync sets, macros, pad lights, the deck follow), as "app" rows, and what the
        DJ software sent through a relay, as "software" rows: the recording then shows what lit the controllers,
        not only what they sent."""
        if self._recorder is None:
            return
        while True:
            try:
                port, data, at, direction = self._sent.get_nowait()
            except queue.Empty:
                return
            try:
                event = midi_io.mido_message_to_event(mido.Message.from_bytes(data), "out", at, port)
            except ValueError:
                event = None
            if event is None:
                self._recorder.record_raw(port, direction, "raw", data, at)
            else:
                self._recorder.record(dataclasses.replace(event, direction=direction))

    def _on_raw(self, port: str, direction: str, kind: str, data: list[int], timestamp: float) -> None:
        if self._recorder is not None:
            self._recorder.record_raw(port, direction, kind, data, timestamp)
        if self.power_on is not None and direction == "in":
            self.power_on.feed(port, kind, data, timestamp)

    def _recording_manifest(self) -> dict[str, object]:
        """What was plugged in and running, for the dataset (plain values)."""
        import platform
        from datetime import datetime

        from djmidi.update_check import current_version

        manifest: dict[str, object] = {
            "app_version": current_version(),
            "system": f"{platform.system()} {platform.release()}",
            "timezone": datetime.now().astimezone().tzname(),
            "inputs": self._monitor.input_names,
            "software_output_monitor": self._monitor._virtual_port is not None,
        }
        if self.manifest_provider is not None:
            try:
                manifest.update(self.manifest_provider())
            except Exception:  # a manifest detail never blocks recording
                _LOGGER.exception("Live set manifest details failed")
        return manifest

    def _start_history_watch(self) -> None:
        from datetime import UTC, datetime

        from djmidi.library import history
        from djmidi.remote_mix.tracklist import HistoryWatcher, watchable_folder

        folders = dict(
            found for folder in history.default_history_dirs().values() if (found := watchable_folder(folder))
        )
        self._history_watcher = HistoryWatcher(folders, since=datetime.now(UTC)) if folders else None
        if self._history_watcher is not None:
            self._history_timer.start()

    def _poll_history(self) -> None:
        recorder, watcher = self._recorder, self._history_watcher
        if recorder is None or watcher is None:
            return
        from djmidi.remote_mix.tracklist import entry_texts

        for entry in watcher.poll():
            title, artist = entry_texts(entry)
            recorder.add_track(
                entry.played_at.timestamp(), entry.source, title, artist, entry.path, entry.deck, entry.duration
            )
        self._update_recording_label()

    def _open_new_inputs(self) -> None:
        if self._recorder is None:
            return
        try:
            names = list_input_ports()
        except Exception:  # a port list failure never stops the recording
            _LOGGER.exception("MIDI input list failed while recording")
            return
        opened = set(self._monitor.input_names)
        for name in names:
            if name in opened or name in (MidiMonitor.VIRTUAL_MONITOR_NAME, FOLLOW_PORT_NAME):
                continue
            try:
                self._monitor.open_input(name)
            except Exception:  # noqa: BLE001 -- a port that won't open is retried next time
                _LOGGER.warning("Recording: MIDI input %r not opened", name)
                continue
            _LOGGER.info("Recording: new MIDI input %r", name)
            self.note_event("port_added", port=name)
            if self.lost_inputs.pop(name, None) is not None:
                self._machine_lost_changed()
            if self.power_on is not None:
                self.power_on.port_seen(name, time.monotonic())
        for name in opened - set(names):
            self.note_event("port_gone", port=name)
            self._monitor.close_input(name)
            if self.power_on is None:  # while machines power on, ports come and go on purpose
                self.lost_inputs[name] = time.time()
                self._machine_lost_changed()

    def _machine_lost_changed(self) -> None:
        """A recorded input went away or came back: the big warning and the recording line follow."""
        lost = list(self.lost_inputs)
        self._set_machine_alert(
            self.tr("⚠ {machines} disconnected: check the cable").format(machines=", ".join(lost)) if lost else ""
        )
        if self._recorder is not None:
            self._update_recording_label()

    def _set_machine_alert(self, text: str) -> None:
        if text:
            self._machine_alert_timer.start()
        else:
            self._machine_alert_timer.stop()
        if text != self.machine_alert:
            self.machine_alert = text
            self.machineAlertChanged.emit(text)

    def set_port_check_interval(self, milliseconds: int | None) -> None:
        """How often a recording looks for new inputs; None = the usual."""
        self._ports_timer.setInterval(milliseconds or PORT_CHECK_MS)

    def note_event(self, kind: str, **data: object) -> None:
        """Something worth keeping in the live set recording (a macro played, …)."""
        if self._recorder is not None:
            self._recorder.note(kind, **data)

    def stop_recording(self) -> Path | None:
        if not self.is_recording:
            return None
        recorder = self._recorder
        self._record_sent()
        self._unwatch_sent()
        self._unwatch_sent = lambda: None
        self._poll_history()  # the last track
        self._history_timer.stop()
        self._ports_timer.stop()
        self._history_watcher = None
        self._monitor.raw_sink = None
        self._stop_system_log()
        self.lost_inputs.clear()
        self._set_machine_alert("")
        path = recorder.stop()
        self._recorder = None
        self._record_button.setText(self.tr("Record live set"))
        self.last_recording = path
        self.analyse_last_button.setVisible(path is not None)
        self._show_recording_text(
            self.tr("Recorded {count} event(s) to {file}").format(count=recorder.count, file=str(path))
        )
        return path

    def choose_set_to_analyse(self) -> None:
        logs = user_paths.subfolder(user_paths.LOGS)
        path_str, _filter = QFileDialog.getOpenFileName(
            self, self.tr("Analyse a live set"), str(logs), self.tr("Live set recordings (*.jsonl)")
        )
        if path_str:
            self.analyse_set(Path(path_str))

    def analyse_last(self) -> SetAnalysisDialog | None:
        """The recording going on (read as it stands), else the last one stopped."""
        if self._recorder is not None and self._recorder.path is not None:
            self._recorder.flush()
            return self.analyse_set(self._recorder.path)
        if self.last_recording is not None:
            return self.analyse_set(self.last_recording)
        self.choose_set_to_analyse()
        return None

    def _active_scene(self) -> str | None:
        try:
            return self.active_scene_provider() if self.active_scene_provider is not None else None
        except Exception:  # noqa: BLE001 -- the scene name is a detail
            return None

    def save_dataset(self, path: Path, analysis, dataset: LiveDataset) -> Path:
        """Copies the set, the sync scenes and its written analysis into Datasets/<set>/."""
        scene = self._active_scene()
        text = live_dataset.report(
            path.name.removesuffix(".jsonl"), dataset, analysis, scene, translator("LiveDataset")
        )
        return live_dataset.create_dataset(
            path,
            user_paths.subfolder(user_paths.DATASETS),
            text,
            sync_folder=user_paths.subfolder(user_paths.SYNC),
            scene=scene,
        )

    # Where the DJ software's recordings are looked for; None: Serato's own folders (tests point elsewhere).
    audio_folders: list[Path] | None = None

    def _audio_of(self, path: Path, analysis):
        """The DJ software's audio recording of this set, measured (None: none overlaps it, or no clock)."""
        from djmidi import set_audio
        from djmidi.session_recorder import MANIFEST_SUFFIX, companion

        if not analysis.events:
            return None
        try:
            offset = float(json.loads(companion(path, MANIFEST_SUFFIX).read_text(encoding="utf-8"))["wall_offset"])
        except (OSError, ValueError, KeyError, TypeError):
            return None
        start = analysis.start_t + offset
        return set_audio.cross(start, start + analysis.duration_s, self.audio_folders)

    def analyse_set(self, path: Path) -> SetAnalysisDialog | None:
        """Opens the analysis of the recording at ``path`` (non-modal)."""
        try:
            tracks, source = load_tracks(path, self.history_dirs)
            events = load_set(path)
            analysis = analyse(events, tracks=tracks)
            analysis.tracks_source = source
            dataset = live_dataset.read_dataset(path)
            audio = self._audio_of(path, analysis)
        except OSError as exc:
            self._show_recording_text(self.tr("Couldn't read {file}: {error}").format(file=path.name, error=exc))
            return None
        if not analysis.events and not dataset.machines:
            self._show_recording_text(self.tr("{file} holds no MIDI event to analyse.").format(file=path.name))
            return None
        dialog = SetAnalysisDialog(
            analysis, path, parent=self, dataset=dataset, audio=audio, events=events,
            save_dataset=lambda: self.save_dataset(path, analysis, dataset),
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()
        return dialog

    def _show_recording_text(self, text: str) -> None:
        self._recording_label.setText(text)
        self._recording_label.setVisible(bool(text))

    def _update_recording_label(self) -> None:
        recorder = self._recorder
        text = self.tr("● Recording: {count} event(s) to {file}").format(count=recorder.count, file=recorder.path.name)
        if recorder.track_count:
            text += " · " + self.tr("{count} track(s) played").format(count=recorder.track_count)
        for port, at in self.lost_inputs.items():
            text += "\n" + self.tr("⚠ {port} disconnected at {time}").format(
                port=port, time=time.strftime("%H:%M:%S", time.localtime(at))
            )
        self._show_recording_text(text)

    def _clear_log(self) -> None:
        self._events.clear()
        self._log.setRowCount(0)
        self._reset_conflict_count()
        self._update_filter_count(0)

    def _save_log(self) -> None:
        if not self._events:
            self._status_label.setText(self.tr("No MIDI events to save."))
            return
        csv_filter = self.tr("CSV files (*.csv)")
        midi_filter = self.tr("MIDI files (*.mid)")
        path_str, chosen = QFileDialog.getSaveFileName(
            self,
            self.tr("Save Live Monitor log"),
            str(user_paths.subfolder(user_paths.LOGS) / "midi-monitor-log.csv"),
            f"{csv_filter};;{midi_filter}",
        )
        if path_str:
            self.save_log(path_str, as_midi=chosen == midi_filter)

    def save_log(self, path: str | Path, as_midi: bool | None = None) -> bool:
        """Writes the log to `path`: a Standard MIDI File when `as_midi` (by
        default when the name ends in .mid/.midi), else CSV."""
        path = Path(path)
        if as_midi is None:
            as_midi = path.suffix.lower() in (".mid", ".midi")
        if as_midi and path.suffix.lower() not in (".mid", ".midi"):
            path = path.with_suffix(".mid")
        try:
            if as_midi:
                count = write_midi_file(self._events, path)
            else:
                count = len(self._events)
                with path.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.writer(handle)
                    writer.writerow(["Timestamp", "Direction", "Port", "Channel", "Type", "Data1", "Data2"])
                    for event in self._events:
                        writer.writerow([
                            event.timestamp,
                            event.direction,
                            event.port,
                            event.channel,
                            event.event_type,
                            event.data1,
                            event.data2,
                        ])
        except OSError as exc:
            _LOGGER.exception("Failed to save Live Monitor log")
            self._status_label.setText(self.tr("Failed to save log: {error}").format(error=exc))
            return False
        _LOGGER.info("Saved %d MIDI event(s) to %s", count, path)
        self._status_label.setText(self.tr("Saved {count} MIDI event(s).").format(count=count))
        return True

    @property
    def is_running(self) -> bool:
        return self._running

    def listening_input_ports(self) -> list[str]:
        """Input ports this monitor holds open right now (none when stopped).
        Another listener (the menu bar's ● Rec) reads these through
        ``eventReceived`` instead of opening them a second time, which
        Windows refuses: a MIDI input there has one client only."""
        return self._monitor.input_names if self._running else []

    def ensure_monitoring_started(self) -> None:
        """Best-effort auto-start used when a mapping is loaded, so the By
        Channel/Deck/Controller layouts reflect live controller presses
        without a manual self.tr("Start monitoring") click (View menu -> "Auto-start
        Live Monitor on load", see MainWindow._load_tree).

        Never overrides an already-running session (a user who already
        picked specific ports here keeps that selection), and never pops a
        dialog for a busy/unavailable port the way the self.tr("Start monitoring")
        button does -- this runs silently in the background, so one port
        that fails to open (e.g. already claimed by another app) is just
        skipped and logged, instead of aborting monitoring on every port."""
        if self._running:
            return
        if self._lock_reason is not None:
            self._auto_start_pending = True
            return
        self._refresh_ports()
        self._select_all_sources()
        opened: list[str] = []
        for i in range(self._port_list.count()):
            if not self._is_checked(i):
                continue
            name = self._port_list.item(i).text()
            try:
                self._monitor.open_input(name)
                opened.append(name)
            except Exception:  # best-effort: one busy port shouldn't block the rest
                _LOGGER.warning("Live Monitor auto-start: could not open MIDI input %r", name, exc_info=True)
        if not opened:
            return
        self._running = True
        self._set_start_label(True)
        self._status_label.setText(self.tr("Running ({count} input(s), auto-started)").format(count=len(opened)))
        _LOGGER.info("Live Monitor auto-started on mapping load: inputs=%s", opened)
        self._timer.start()

    @property
    def is_locked(self) -> bool:
        return self._lock_reason is not None

    def set_locked(self, reason: str | None) -> None:
        """Freezes Start/Stop and the input choice while another listener
        depends on the ports this monitor holds (issue #307: ● Rec reads the
        Live Monitor's ports from its stream and opens the others itself, so
        stopping it would silently drop those ports from the recording and
        starting it would try to open ports ● Rec holds -- refused on Windows).
        ``reason`` becomes the controls' tooltip; ``None`` unlocks, running
        any auto-start (mapping load) requested meanwhile."""
        self._lock_reason = reason
        locked = reason is not None
        for widget in (self._start_button, self._ports_box, self._virtual_checkbox, self._virtual_label):
            widget.setEnabled(not locked)
            widget.setToolTip(reason or "")
        if not locked and self._auto_start_pending:
            self._auto_start_pending = False
            self.ensure_monitoring_started()

    def shutdown(self) -> None:
        """Releases MIDI ports; call when the app is closing."""
        self.stop_recording()
        if self._running:
            self._stop()


__all__ = ["LiveMonitorView"]
