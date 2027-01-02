from __future__ import annotations

import json
import logging
import sys
import time
from dataclasses import asdict, replace

from PySide6.QtCore import QCoreApplication, QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi.ableton_link import (
    ABLETON_LINK_CLOCK_SOURCE_NAME,
    AalinkStateProvider,
    LinkBackendUnavailable,
    LinkClockFollower,
    next_bar_of,
    open_app_session,
)
from djmidi.click_track import CLICK, PULSE, ClickTrack
from djmidi.gui import help_texts, machine, simple_mode
from djmidi.gui.action_groups import FlowLayout, check_row
from djmidi.gui.help_button import help_row
from djmidi.gui.midi_route_transform_dialog import MidiRouteTransformDialog
from djmidi.gui.patchbay import Cable, Patchbay
from djmidi.gui.theme import colors as theme_colors
from djmidi.gui.theme import midi_tools_stylesheet
from djmidi.gui.theme import signals as theme_signals
from djmidi.midi_clock import MidiClockMirror
from djmidi.midi_io import list_input_ports, list_output_ports
from djmidi.midi_router import MidiRoute, MidiRouter, MidiValueTransform, RemapRule
from djmidi.midi_routing_session import SERATO_CLOCK_INPUT_NAME, MidiRoutingSession
from djmidi.tempo_source import (
    AUTO_CLOCK_SOURCE_NAME,
    LISTENING_CLOCK_SOURCE_NAME,
    MAX_SET_BPM,
    MIN_SET_BPM,
    SET_TEMPO_CLOCK_SOURCE_NAME,
    SOURCE_NAMES,
    TAP_CLOCK_SOURCE_NAME,
    AutoSource,
    LinkSource,
    ListeningSource,
    SetTempoSource,
    SharedProvider,
    TapSource,
)
from djmidi.top_depart import TopDepart

_LOGGER = logging.getLogger(__name__)
CLOCK_PORT_POLL_MS = 2000  # how often a clock waiting for its machines looks at the outputs


def _load_json_list(raw: object) -> list:
    """Best-effort JSON decode of a saved settings value into a list.

    QSettings can hand back `""`/`None` for a never-written key, or (on some
    platforms/backends) an already-decoded value; treat anything that isn't
    a valid JSON list as "nothing saved" rather than raising.
    """
    if not raw:
        return []
    if isinstance(raw, list):
        return raw
    try:
        decoded = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return decoded if isinstance(decoded, list) else []


# The output this app creates for a remapped controller (issue #368): pick
# it in the DJ software instead of the controller. Virtual ports need
# CoreMIDI or ALSA; Windows has none (loopMIDI is a separate install).
REMAP_PORT_NAME = "DJ MIDI Studio Remap"
VIRTUAL_OUTPUTS_SUPPORTED = sys.platform != "win32"


def _transform_to_dict(transform: MidiValueTransform | None) -> dict | None:
    return asdict(transform) if transform is not None else None


def _transform_from_dict(data: object) -> MidiValueTransform | None:
    if not isinstance(data, dict):
        return None
    remaps = []
    for raw in data.get("remaps") or ():
        try:
            remaps.append(RemapRule(**raw))
        except (TypeError, ValueError):
            _LOGGER.warning("Ignoring an unreadable remap rule: %r", raw)
    return MidiValueTransform(
        channel_override=data.get("channel_override"),
        data1_offset=int(data.get("data1_offset", 0) or 0),
        invert_data2=bool(data.get("invert_data2", False)),
        remaps=tuple(remaps),
    )


def _route_to_dict(route: MidiRoute) -> dict:
    return {
        "source": route.source_port_id,
        "destination": route.destination_port_id,
        "channels": sorted(route.channels),
        "status_nibbles": sorted(route.status_nibbles),
        "allow_sysex": route.allow_sysex,
        "enabled": route.enabled,
        "transform": _transform_to_dict(route.transform),
    }


def _route_from_dict(data: dict) -> MidiRoute:
    return MidiRoute(
        source_port_id=data["source"],
        destination_port_id=data["destination"],
        channels=frozenset(data.get("channels") or ()),
        status_nibbles=frozenset(data.get("status_nibbles") or ()),
        allow_sysex=bool(data.get("allow_sysex", False)),
        enabled=bool(data.get("enabled", True)),
        transform=_transform_from_dict(data.get("transform")),
    )


class MidiRoutingView(QWidget):
    """Safe configuration surface for the MIDI router and Clock mirror."""

    routesChanged = Signal()
    # The "Routing is off" banner's button: MainWindow turns the preference on.
    enableRoutingRequested = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._router = MidiRouter()
        self._clock: MidiClockMirror | None = None
        self._clocks: list[MidiClockMirror] = []
        self._link_followers: list[LinkClockFollower] = []
        # The ticks each machine was moved by (◀ Tick / Tick ▶ in the Live Dashboard), by destination
        # port: kept across launches and given back to a route made again for that machine.
        self._clock_offsets: dict[str, float] = {}
        # MIDI Clock without Ableton Link (tempo_source): taps, and the sound heard on an audio input.
        self._tap_source = TapSource()
        self._set_tempo_source = SetTempoSource()  # the app is the master: the tempo the DJ types
        self._listening_source: ListeningSource | None = None
        self._audio_input = None
        self.audio_backend_factory = None  # tests inject one; else Qt Multimedia's, made on first use
        self._audio_backend = None
        self._listen_timer = QTimer(self, interval=20, timeout=self._feed_listening)
        self._shared_link = None  # one Link session for every route (tempo_source.SharedProvider)
        self._ramp: list[float] = []  # a forced tempo's glide, one step per tick of _ramp_timer
        self._ramp_to_link = False
        self._ramp_timer: QTimer | None = None
        self._auto_source: AutoSource | None = None
        self._clock_port_timer: QTimer | None = None
        # The click (click_track): heard on an audio output, on the beat of the clock's source.
        self._click_track: ClickTrack | None = None
        self._click_output = None
        self._click_timer = QTimer(self, interval=10, timeout=self._pump_click)
        self._routing_enabled = False
        self._clock_status_category: str | None = None
        self._clock_inactive_since: float | None = None
        self._clock_inactive_escalated = False
        self._routing_session = MidiRoutingSession(self._router)
        # MIDI Learn in the transform dialog (issue #368): the main window
        # sets `ensure_listening` and feeds live events to the open dialog.
        self.ensure_listening = None
        self.active_transform_dialog: MidiRouteTransformDialog | None = None
        self._routing_timer = QTimer(self)
        self._routing_timer.setInterval(10)
        self._routing_timer.timeout.connect(self._poll_routing)

        self._source_combo = QComboBox()
        self._destination_combo = QComboBox()
        self._routing_refresh_button = QPushButton(self.tr("Refresh MIDI ports"))
        self._routing_refresh_button.clicked.connect(self.refresh_ports)
        add_button = QPushButton(self.tr("Add route"))
        add_button.clicked.connect(self._add_route)
        remove_button = QPushButton(self.tr("Remove selected"))
        remove_button.clicked.connect(self._remove_selected)
        self._edit_transform_button = QPushButton(self.tr("Edit transform…"))
        self._edit_transform_button.setEnabled(False)
        self._edit_transform_button.clicked.connect(self._edit_selected_transform)
        self._routing_button = QPushButton(self.tr("Start routing"))
        self._routing_button.clicked.connect(self._toggle_routing)
        self._routing_button.setEnabled(False)

        # Source and destination one under the other, the buttons wrapping: nothing cut off in a narrow dock.
        route_controls = QVBoxLayout()
        pickers = QGridLayout()
        pickers.addWidget(QLabel(self.tr("Source (MIDI in)")), 0, 0)
        pickers.addWidget(self._source_combo, 0, 1)
        pickers.addWidget(QLabel(self.tr("Destination (MIDI out)")), 1, 0)
        pickers.addWidget(self._destination_combo, 1, 1)
        pickers.setColumnStretch(1, 1)
        route_controls.addLayout(pickers)
        route_controls.addWidget(
            _flow_row(add_button, remove_button, self._edit_transform_button, self._routing_refresh_button, self._routing_button)
        )
        for combo in (self._source_combo, self._destination_combo):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)

        self._routes_table = QTableWidget(0, 4)
        self._routes_table.setHorizontalHeaderLabels(
            [self.tr("Source"), self.tr("Destination"), self.tr("Transform"), self.tr("State")]
        )
        self._routes_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._routes_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._routes_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._routes_table.setMinimumWidth(340)  # wide enough for every title: the dock grows rather than cut one
        for column in (2, 3):  # State / Transform: as wide as their title, the ports share the rest
            self._routes_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        # in a narrow dock a heading is cut on its right ("Destinat…"), not on both sides
        self._routes_table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._routes_table.itemSelectionChanged.connect(self._on_route_selection_changed)

        routes_box = QGroupBox(self.tr("One-way MIDI routes"))
        routes_box.setObjectName("routingCard")
        routes_layout = QVBoxLayout(routes_box)
        routes_layout.addLayout(help_row(self, *help_texts.MIDI_ROUTING))
        routes_layout.addWidget(self._build_patchbay())
        routes_layout.addLayout(route_controls)
        routes_layout.addWidget(self._routes_table)

        self._clock_source = QComboBox()
        self._clock_destination = QComboBox()
        self._clock_enabled = QCheckBox()
        self._clock_enabled.toggled.connect(self._update_clock_policy)
        self._serato_virtual_checkbox = QCheckBox()
        self._serato_virtual_checkbox.toggled.connect(self._toggle_serato_virtual_input)
        self._clock_status = QLabel(self.tr("Clock mirror disabled"))
        self._clock_status.setStyleSheet(f"color: {theme_colors()['disabled_text']};")
        # _refresh_clock_status() recolors this label live while the 10ms
        # routing-poll timer runs, but that timer only runs once routing has
        # actually started -- every other state it can show (disabled,
        # unconfigured, routing-disabled-in-Preferences, waiting-to-start)
        # is otherwise static and would only catch up on the next explicit
        # clock action (a checkbox toggle, a route add/remove), not
        # immediately on a theme switch. Reconnected below, once the method
        # (and everything it reads) actually exists.
        add_clock_button = QPushButton(self.tr("Add Clock route"))
        add_clock_button.clicked.connect(self._add_clock_route)
        remove_clock_button = QPushButton(self.tr("Remove selected"))
        remove_clock_button.clicked.connect(self._remove_clock_route)
        self._clock_refresh_button = QPushButton(self.tr("Refresh MIDI ports"))
        self._clock_refresh_button.clicked.connect(self.refresh_ports)
        self._clock_routing_button = QPushButton(self.tr("Start routing"))
        self._clock_routing_button.clicked.connect(self._toggle_routing)
        self._clock_routing_button.setEnabled(False)
        # Serato's Link shares tempo and phase only, never Start/Stop: this
        # gives the Start ourselves, on its next bar (no Ableton Live needed).
        self.clock_start_button = QPushButton(self.tr("Start the clock on the next bar"))
        self.clock_start_button.setToolTip(
            self.tr(
                "Serato shares only its tempo over Link. This starts the MIDI Clock "
                "on its next bar, so your gear counts bar 1 on Serato's downbeat."
            )
        )
        self.clock_start_button.clicked.connect(self._toggle_clock_start)
        machine.hardware_key(self.clock_start_button)
        self.clock_start_button.setEnabled(False)
        clock_controls = QGridLayout()
        clock_controls.addWidget(_wrapped_label(self.tr("Clock source")), 0, 0)
        clock_controls.addWidget(self._clock_source, 0, 1)
        clock_controls.addWidget(_wrapped_label(self.tr("Destination (MIDI out)")), 1, 0)
        clock_controls.addWidget(self._clock_destination, 1, 1)
        clock_controls.addWidget(check_row(self._clock_enabled, self.tr("Enable Clock mirror policy")), 2, 0, 1, 2)
        clock_controls.addWidget(
            check_row(self._serato_virtual_checkbox, self.tr("Create virtual input for Serato Clock")), 3, 0, 1, 2
        )
        clock_controls.addWidget(_flow_row(add_clock_button, remove_clock_button, self._clock_refresh_button, self._clock_routing_button), 4, 0, 1, 2)
        # Force this tempo everywhere, as in the Live Dashboard: once, to Link (Serato) and the machines.
        from djmidi.gui.force_tempo import ForceTempoRow

        self.force_row = ForceTempoRow(self.force_tempo, self._master_tempo)
        clock_controls.addWidget(self.force_row, 5, 0, 1, 2)
        clock_controls.addWidget(_flow_row(self.clock_start_button), 6, 0, 1, 2)
        # The app as clock master: the tempo typed here (shown when that source is picked).
        self.tempo_label = _wrapped_label(self.tr("Tempo (BPM)"))
        self.tempo_spin = QDoubleSpinBox()
        self.tempo_spin.setRange(MIN_SET_BPM, MAX_SET_BPM)
        self.tempo_spin.setDecimals(2)
        self.tempo_spin.setSingleStep(0.1)
        self.tempo_spin.setValue(self._set_tempo_source.tempo)
        self.tempo_spin.setKeyboardTracking(False)
        self.tempo_spin.setToolTip(
            self.tr("The tempo the clock sends: type it, use the arrows (0.1 BPM), or tap it with Tap")
        )
        self.tempo_spin.valueChanged.connect(self.set_tempo)
        clock_controls.addWidget(self.tempo_label, 7, 0)
        clock_controls.addWidget(self.tempo_spin, 7, 1)
        # Without Link: the beat from the sound or from taps (shown when one of those sources is picked).
        self.sound_label = _wrapped_label(self.tr("Sound to listen to"))
        self.sound_combo = QComboBox()
        self.sound_combo.setToolTip(
            self.tr("The audio input that hears your mix (a mixer's booth or record output, a sound card loop)")
        )
        self.sound_combo.activated.connect(lambda _index: self._reopen_listening())
        self.tap_button = QPushButton(self.tr("Tap"))
        self.tap_button.setToolTip(self.tr("Tap the beat: the first tap after a pause is the 1 of the bar"))
        self.tap_button.clicked.connect(self.tap)
        self.one_button = QPushButton(self.tr("This is the 1"))
        self.one_button.setToolTip(self.tr("Click on the first beat of a bar: the clock's bars start there"))
        self.one_button.clicked.connect(self.mark_one)
        self.beat_label = QLabel()
        self.beat_label.setWordWrap(True)
        clock_controls.addWidget(self.sound_label, 8, 0)
        clock_controls.addWidget(self.sound_combo, 8, 1)
        clock_controls.addWidget(_flow_row(self.tap_button, self.one_button), 9, 0, 1, 2)
        clock_controls.addWidget(self.beat_label, 10, 0, 1, 2)
        self.click_box = QCheckBox()
        self.click_box.setToolTip(
            self.tr("A click on an audio output, on the beat the clock follows: to hear it, or as a sync pulse")
        )
        self.click_box.toggled.connect(self._toggle_click)
        self.click_output_combo = QComboBox()
        self.click_output_combo.setToolTip(self.tr("Where the click plays: headphones, a mixer channel, a sync input"))
        self.click_sound_combo = QComboBox()
        self.click_sound_combo.addItem(self.tr("Click to hear"), CLICK)
        self.click_sound_combo.addItem(self.tr("Sync pulse (analogue sync input)"), PULSE)
        self.click_pulses_spin = QSpinBox()
        self.click_pulses_spin.setRange(1, 4)
        self.click_pulses_spin.setToolTip(
            self.tr("Clicks per beat; for a sync input, what your gear's manual says it steps on")
        )
        self.click_offset_spin = QSpinBox()
        self.click_offset_spin.setRange(-200, 200)
        self.click_offset_spin.setSuffix(self.tr(" ms"))
        self.click_offset_spin.setToolTip(self.tr("Moves the click earlier (+) to make up for the sound's delay"))
        for widget in (self.click_output_combo, self.click_sound_combo, self.click_pulses_spin, self.click_offset_spin):
            signal = widget.currentIndexChanged if isinstance(widget, QComboBox) else widget.valueChanged
            signal.connect(lambda _value: self._restart_click())
        clock_controls.addWidget(check_row(self.click_box, self.tr("Click on the beat")), 11, 0)
        clock_controls.addWidget(self.click_output_combo, 11, 1)
        clock_controls.addWidget(_wrapped_label(self.tr("Click sound")), 12, 0)
        clock_controls.addWidget(self.click_sound_combo, 12, 1)
        clock_controls.addWidget(_wrapped_label(self.tr("Clicks per beat")), 13, 0)
        clock_controls.addWidget(self.click_pulses_spin, 13, 1)
        clock_controls.addWidget(_wrapped_label(self.tr("Click ahead by")), 14, 0)
        clock_controls.addWidget(self.click_offset_spin, 14, 1)
        # Top départ: a learned press (a CUE on the DJ's controller) starts every Clock route on the next bar.
        self.top_depart = TopDepart()
        self.top_depart_box = QCheckBox()
        self.top_depart_box.setToolTip(
            self.tr("Top départ: press a learned control (a CUE on your controller) and all your gear starts on the next bar")
        )
        self.top_depart_box.toggled.connect(lambda _on: self._refresh_top_depart())
        self.top_learn_button = QPushButton(self.tr("Learn a start control"))
        self.top_learn_button.setToolTip(self.tr("Then press the control on your controller, for example a CUE"))
        self.top_learn_button.clicked.connect(self.learn_start_control)
        self.top_clear_button = QPushButton(self.tr("Forget the start controls"))
        self.top_clear_button.clicked.connect(self._forget_start_controls)
        self.top_label = QLabel()
        self.top_label.setWordWrap(True)
        clock_controls.addWidget(
            check_row(self.top_depart_box, self.tr("Start the clock when I press a learned control")), 15, 0, 1, 2
        )
        clock_controls.addWidget(_flow_row(self.top_learn_button, self.top_clear_button), 16, 0, 1, 2)
        clock_controls.addWidget(self.top_label, 17, 0, 1, 2)
        # The clock keeps ticking while stopped: the machines measure the tempo before the Start.
        self.clock_while_stopped_box = QCheckBox()
        self.clock_while_stopped_box.setChecked(True)
        self.clock_while_stopped_box.setToolTip(
            self.tr(
                "Your machines get the tempo before the Start, so their first beat is in time. "
                "Untick it for a machine that starts playing on the clock alone."
            )
        )
        self.clock_while_stopped_box.toggled.connect(self._apply_clock_while_stopped)
        clock_controls.addWidget(
            check_row(self.clock_while_stopped_box, self.tr("Send the clock while stopped")), 18, 0, 1, 2
        )
        self._clock_source.currentTextChanged.connect(lambda _text: self._refresh_beat_controls())
        clock_controls.setColumnStretch(1, 1)
        for combo in (
            self._clock_source, self._clock_destination, self.sound_combo, self.click_output_combo, self.click_sound_combo
        ):
            # long port and source names shrink with the panel instead of widening it
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)
        self._clock_panel = QGroupBox(self.tr("MIDI Clock"))
        self._clock_panel.setObjectName("clockCard")
        self._clock_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        panel_layout = QVBoxLayout(self._clock_panel)
        panel_layout.addWidget(self._build_clock_machine())  # the whole panel on the machine's faceplate
        clock_layout = QVBoxLayout(self.clock_machine.body)
        clock_layout.setContentsMargins(0, 0, 0, 0)
        clock_layout.addLayout(help_row(self._clock_panel, *help_texts.MIDI_CLOCK))
        clock_layout.addWidget(self.clock_screen)
        machine.follow_look(self._clock_panel, self._dress_clock_panel)
        self._clock_intro = QLabel(
            self.tr("Build a Clock route, then start routing to send transport and 24 PPQN ticks.")
        )
        self._clock_intro.setWordWrap(True)
        clock_layout.addWidget(self._clock_intro)
        clock_layout.addLayout(clock_controls)
        self._clock_table = QTableWidget(0, 3)
        self._clock_table.setHorizontalHeaderLabels([self.tr("Source"), self.tr("Destination"), self.tr("State")])
        self._clock_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._clock_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._clock_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._clock_table.setMinimumWidth(240)  # wide enough for every title: the dock grows rather than cut one
        for column in (2,):  # State / Transform: as wide as their title, the ports share the rest
            self._clock_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        # in a narrow dock a heading is cut on its right ("Destinat…"), not on both sides
        self._clock_table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        clock_layout.addWidget(self._clock_table)
        clock_layout.addWidget(self._clock_status)

        help_label = QLabel(
            self.tr(
                "Clock synchronization is intentionally opt-in and must be validated per software/version. "
                "Serato DJ Pro does not emit standard MIDI Clock directly. Enable Ableton Link in Serato "
                "and choose '{link}' to follow Link and generate MIDI Clock here. Without Link, choose "
                "'{auto}': the clock follows Link when it is there, else the sound it hears, else your taps."
            ).format(link=ABLETON_LINK_CLOCK_SOURCE_NAME, auto=AUTO_CLOCK_SOURCE_NAME)
        )
        help_label.setWordWrap(True)
        simple_mode.expert_only(help_label)
        # Golden rule: the switch that makes routes play is here, not only in
        # Preferences.
        self.routing_off_banner = QFrame()
        self.routing_off_banner.setObjectName("routingOffBanner")
        banner_row = QVBoxLayout(self.routing_off_banner)
        banner_row.setContentsMargins(10, 6, 10, 6)
        banner_text = QLabel(self.tr("Routing is off: the routes below are kept but don't play yet."))
        banner_text.setWordWrap(True)
        banner_row.addWidget(banner_text)
        self.enable_routing_button = QPushButton(self.tr("Turn routing on"))
        self.enable_routing_button.clicked.connect(self.enableRoutingRequested)
        banner_row.addWidget(self.enable_routing_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.routing_off_banner.setStyleSheet(
            "QFrame#routingOffBanner { border: 1px solid #f5a524; border-radius: 8px; }"
            " QFrame#routingOffBanner QLabel { background: transparent; border: none; }"
        )

        # The route-controls row puts 5 buttons side by side; when this
        # view is *docked* (rather than floated) at a narrow width the last
        # one (self.tr("Start routing")) clipped off the right edge (issue #19). Wrap
        # the content in a scroll area so it shows a scrollbar instead --
        # same fix as the Dashboard / Controller Setup. _clock_panel is
        # reparented out via take_clock_panel() and is not in this layout,
        # so it's unaffected.
        content = QWidget()
        content.setObjectName("midiToolsSurface")  # keep the scoped theme
        layout = QVBoxLayout(content)
        layout.addWidget(self.routing_off_banner)
        layout.addWidget(help_label)
        layout.addWidget(routes_box)
        layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setWidget(content)
        scroll.viewport().setAutoFillBackground(False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        # the whole routing window on a faceplate while the DJ shows it as hardware
        self.routing_machine = machine.enclose(scroll, self.tr("MIDI Routing"), machine.ROUTING)
        outer.addWidget(self.routing_machine)

        machine.follow_look(self, self._apply_dj_style)  # the theme, the look, and once put on its faceplate
        theme_signals.themeChanged.connect(self._refresh_clock_status)
        self.refresh_ports()
        self._refresh_beat_controls()
        self._refresh_top_depart()

    def _apply_dj_style(self, *_args: object) -> None:
        """Give the routing tools a compact DJ-booth visual identity, and
        keep it in sync with a live Settings -> Preferences theme switch.

        This used to set a literal hardcoded copy of the dark palette's
        colors, so this dock (and the MIDI Clock panel reparented from it,
        below) stayed dark even after picking Light -- theme
        .midi_tools_stylesheet() builds this from the same tokens theme.py
        substitutes its own app-wide QSS from. Connected directly to
        theme.signals.themeChanged (accepting and ignoring the emitted mode
        via *_args) rather than a closure: unlike the per-reload mapping
        trees, this view is a persistent singleton for the app's lifetime,
        so there's no stale-QObject risk to guard against here."""
        self.setObjectName("midiToolsSurface")
        # The Clock card is reparented into its own dock after construction;
        # give it the same visual root so the scoped theme follows it.
        self._clock_panel.setObjectName("midiToolsSurface")
        self._routing_button.setObjectName("primaryAction")
        self._clock_routing_button.setObjectName("clockAction")
        self._clock_status.setObjectName("clockStatus")
        sheet = midi_tools_stylesheet()
        # on its faceplate (shown as hardware) the machine's parts win over the booth style: written after it
        plated = machine.plated_at(self.routing_machine) if hasattr(self, "routing_machine") else False
        self.setStyleSheet(sheet + (machine.panel_stylesheet("QWidget#midiToolsSurface QWidget#machineBody") if plated else ""))
        clock_plated = machine.plated_at(self.clock_machine)
        self._clock_panel.setStyleSheet(
            sheet
            + (
                machine.panel_stylesheet("QWidget#midiToolsSurface QWidget#machineBody")
                + "QGroupBox#midiToolsSurface { border: none; margin-top: 0; padding-top: 0; }"
                "QGroupBox#midiToolsSurface::title { color: transparent; }"
                if clock_plated
                else ""
            )
        )
        # A per-widget inline stylesheet (set once, for the muted "hint"
        # shade) overrides the #midiToolsSurface QLabel cascade above for
        # this one label, so it needs its own explicit refresh here too.
        hint = machine.look_colours()['engrave'] if machine.plated_at(self.clock_machine) else theme_colors()['hint_text']
        self._clock_intro.setStyleSheet(f"color: {hint}; padding-bottom: 4px;")

    def _build_clock_machine(self) -> QWidget:
        """The clock as a machine (machines look only): the master's tempo in big digits, where it is, a light
        per beat, a power light while it runs. Classic shows the panel exactly as before."""
        self.clock_machine = machine.MachineFrame(self.tr("Clock"), classic="plain", component=machine.CLOCK)
        self.clock_screen = machine.LcdScreen()
        self.clock_screen_tempo = self.clock_screen.add_line(24)
        self.clock_screen_state = self.clock_screen.add_line(10)
        leds = QWidget()
        row = QHBoxLayout(leds)
        row.setContentsMargins(0, 0, 0, 0)
        self.clock_leds = [machine.Led("#ff5a5a" if n == 1 else "#35e07a", size=11) for n in range(1, 5)]
        for led in self.clock_leds:
            row.addWidget(led)
        row.addStretch(1)
        self.clock_screen.add_widget(leds)
        machine.machine_only(self.clock_screen)
        self._clock_screen_timer = QTimer(self)
        self._clock_screen_timer.setInterval(100)
        self._clock_screen_timer.timeout.connect(self.show_clock_screen)
        self._clock_screen_timer.start()
        self.show_clock_screen()
        return self.clock_machine

    def _dress_clock_panel(self) -> None:
        """On a faceplate the machine is the panel: no frame around it (the dock names it already)."""
        plate = machine.plated_at(self.clock_machine)
        self._clock_panel.layout().setContentsMargins(*((0, 0, 0, 0) if plate else (9, 9, 9, 9)))
        if hasattr(self, "routing_machine"):  # built: the panel's style follows
            self._apply_dj_style()

    def show_clock_screen(self, now: float | None = None) -> None:
        """What the clock machine's screen shows now (only when it can be seen)."""
        if not machine.plated_at(self.clock_machine) or (now is None and not self.clock_screen.isVisible()):
            return
        master = self.master(now)
        followers = self._link_followers
        started = any(f.started_here for f in followers)
        waiting = any(f.waiting_for_bar for f in followers)
        self.clock_screen_tempo.setText(
            self.tr("{tempo:.1f} BPM").format(tempo=master.tempo) if master is not None else self.tr("— BPM")
        )
        if not followers:
            state = self.tr("NO CLOCK ROUTE YET")
        elif started and master is not None:
            state = self.tr("RUNNING · BAR {bar}").format(bar=master.bar)
        elif waiting:
            state = self.tr("WAITING FOR THE 1")
        else:
            state = self.tr("STOPPED")
        self.clock_screen_state.setText(state)
        beat = master.beat_in_bar if master is not None else 0
        for number, led in enumerate(self.clock_leds, start=1):
            led.set_on(beat == number)
        self.clock_machine.set_power(started)

    def take_clock_panel(self) -> QWidget:
        """Detach and return the Clock controls for the independent Clock dock."""
        self._clock_panel.setParent(None)
        return self._clock_panel

    def set_routing_enabled(self, enabled: bool) -> None:
        """Apply the Preferences safety gate for physical route execution."""
        self._routing_enabled = enabled
        self.routing_off_banner.setVisible(not enabled)
        if not enabled:
            self._stop_routing()
        self._routing_button.setEnabled(enabled)
        self._routing_button.setVisible(enabled)  # the banner's Turn routing on is the one action
        self._clock_routing_button.setEnabled(enabled)
        if not enabled:
            self._routing_button.setToolTip(self.tr("Enable MIDI routing in Preferences first"))
        else:
            self._routing_button.setToolTip("")
        self._refresh_clock_status()

    def start_clock_at_launch(self) -> bool:
        """Starts routing when MIDI Clock routes were saved (Preferences → Send the MIDI Clock to my machines at
        launch). Quiet: a failure is logged and shown in the Clock status, never in a dialog at startup."""
        if not self._routing_enabled or self._routing_session.running:
            return self._routing_session.running
        if not self._clocks and not self._link_followers:
            _LOGGER.info("No MIDI Clock route saved: nothing to start at launch")
            return False
        missing = self._clock_destinations() - set(list_output_ports())
        if missing:
            _LOGGER.info("MIDI Clock waits for its outputs: %s", ", ".join(sorted(missing)))
            self._wait_for_clock_ports()
            return False
        try:
            self._start_routing_session()
        except Exception:
            _LOGGER.exception("Cannot start the MIDI Clock at launch")
            self._wait_for_clock_ports()
            return False
        _LOGGER.info("MIDI Clock routes started at launch")
        return True

    def _clock_destinations(self) -> set[str]:
        ports = {port for follower in self._link_followers for port in follower.destination_port_ids}
        return ports | {port for clock in self._clocks for port in getattr(clock, "destination_port_ids", ())}

    def _wait_for_clock_ports(self) -> None:
        """The machines were off at launch (the MIDI interface not plugged yet): the clock starts by itself as
        soon as every output its routes send to is there."""
        if self._clock_port_timer is None:
            self._clock_port_timer = QTimer(self, interval=CLOCK_PORT_POLL_MS, timeout=self._retry_clock_start)
        self._clock_port_timer.start()

    def _retry_clock_start(self) -> None:
        if self._routing_session.running or not self._routing_enabled:
            self._clock_port_timer.stop()
            return
        missing = self._clock_destinations() - set(list_output_ports())
        if missing:
            return
        self._clock_port_timer.stop()
        if self.start_clock_at_launch():
            _LOGGER.info("MIDI Clock started: its machines' outputs appeared")

    def _start_routing_session(self) -> None:
        self._routing_session.set_virtual_output_ids({REMAP_PORT_NAME} if VIRTUAL_OUTPUTS_SUPPORTED else set())
        self._routing_session.start()
        self._routing_button.setText(self.tr("Stop routing"))
        self._clock_routing_button.setText(self.tr("Stop routing"))
        self._show_patchbay()
        self._routing_timer.start()
        self._refresh_clock_status()

    def _toggle_routing(self) -> None:
        if not self._routing_enabled:
            return
        if self._routing_session.running:
            self._stop_routing()
            return
        try:
            self._start_routing_session()
        except Exception as exc:
            _LOGGER.exception("Cannot start MIDI routing")
            QMessageBox.warning(self, self.tr("Cannot start MIDI routing"), str(exc))
            return

    def _stop_routing(self) -> None:
        self._routing_timer.stop()
        self._routing_session.stop()
        self._routing_button.setText(self.tr("Start routing"))
        self._clock_routing_button.setText(self.tr("Start routing"))
        self._show_patchbay()
        self._refresh_clock_status()

    def _toggle_clock_start(self) -> None:
        if not self._routing_session.running or not self._link_followers:
            return
        if any(follower.started_here for follower in self._link_followers):
            for follower in self._link_followers:
                follower.stop_here()
        else:
            self._start_all_on_next_bar()
        self._refresh_clock_status()

    def _common_bars(self, now: float) -> dict[int, float]:
        """The next bar line of each beat the routes follow, read once: every route of one source starts on
        the same bar (each reading it on its own made them aim at different bars)."""
        bars: dict[int, float] = {}
        for follower in self._link_followers:
            provider = getattr(follower, "provider", None)
            inner = provider.provider if isinstance(provider, SharedProvider) else provider
            if inner is None or id(inner) in bars:
                continue
            try:
                bars[id(inner)] = next_bar_of(provider.state_at(now).beat)
            except Exception:
                _LOGGER.debug("Cannot read the beat of %s", follower.destination_port_ids, exc_info=True)
        return bars

    def _bar_for(self, follower, bars: dict[int, float]) -> float | None:
        provider = getattr(follower, "provider", None)
        inner = provider.provider if isinstance(provider, SharedProvider) else provider
        return bars.get(id(inner))

    def _start_all_on_next_bar(self) -> None:
        now = time.monotonic()
        bars = self._common_bars(now)
        for follower in self._link_followers:
            try:
                follower.start_on_next_bar(now=now, at_beat=self._bar_for(follower, bars))
            except Exception:
                _LOGGER.exception("Cannot start the clock on %s", follower.destination_port_ids)

    def use_set_tempo(self) -> int:
        """Every route waiting on the automatic source (no Link, no sound, no taps) follows the tempo set here
        instead: the app becomes the clock master. Routes already started start again together on its next bar.
        Returns how many routes moved."""
        moved = [
            follower
            for follower in self._link_followers
            if getattr(follower, "source_port_id", "") == AUTO_CLOCK_SOURCE_NAME
        ]
        if not moved:
            return 0
        restart = any(follower.started_here or follower.waiting_for_bar for follower in moved)
        for follower in moved:
            follower.provider = self._set_tempo_source
            follower.source_port_id = SET_TEMPO_CLOCK_SOURCE_NAME
        _LOGGER.info("%d Clock route(s) now follow the tempo set here (%.1f BPM)", len(moved), self._set_tempo_source.tempo)
        if restart and self._routing_session.running:
            self.resync_all()  # the beat count changed: Stop, then Start together on the new source's next bar
        self._refresh_clock_table()
        self._refresh_beat_controls()
        self._refresh_clock_status()
        return len(moved)

    def resync_all(self) -> bool:
        """Every machine back on the 1: Stop, then Start together on the master's next bar (catch-up offsets
        cleared). False without a running Clock route."""
        if not self._link_followers or not self._routing_session.running:
            return False
        now = time.monotonic()
        bars = self._common_bars(now)
        for follower in self._link_followers:
            try:
                follower.resync(now=now, at_beat=self._bar_for(follower, bars))
            except Exception:
                _LOGGER.exception("Cannot start the clock again on %s", follower.destination_port_ids)
        _LOGGER.info("Every Clock route back on the 1 (%d route(s))", len(self._link_followers))
        self._refresh_clock_status()
        return True

    def _refresh_clock_start_button(self) -> None:
        usable = bool(self._link_followers) and self._routing_session.running
        self.clock_start_button.setEnabled(usable)
        started = usable and any(follower.started_here for follower in self._link_followers)
        text = self.tr("Stop the clock") if started else self.tr("Start the clock on the next bar")
        if self.clock_start_button.text() != text:
            self.clock_start_button.setText(text)

    def _poll_routing(self) -> None:
        try:
            self._routing_session.poll()
            self._refresh_clock_status()
            self._refresh_beat_label()
        except Exception as exc:
            _LOGGER.exception("MIDI routing stopped after a poll failure")
            self._stop_routing()
            QMessageBox.warning(self, self.tr("MIDI routing stopped"), str(exc))

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)

    def shutdown(self) -> None:
        self._stop_routing()
        for follower in self._link_followers:
            follower.close()
        self._link_followers.clear()
        self._close_listening()
        self._stop_click()
        self._auto_source = None
        if self._shared_link is not None:
            self._shared_link.close()
            self._shared_link = None

    # -- the beat without Link ------------------------------------------------

    def _tempo_source(self, name: str):
        """The provider a Clock route from `name` (one of `tempo_source.SOURCE_NAMES`) follows."""
        if name == TAP_CLOCK_SOURCE_NAME:
            return self._tap_source
        if name == SET_TEMPO_CLOCK_SOURCE_NAME:
            return self._set_tempo_source
        if name == LISTENING_CLOCK_SOURCE_NAME:
            return self._ensure_listening()
        if self._auto_source is not None:
            return SharedProvider(self._auto_source)
        sources, names = [], []
        try:
            sources.append(LinkSource(self._link_provider()))
            names.append(ABLETON_LINK_CLOCK_SOURCE_NAME)
        except LinkBackendUnavailable as exc:
            _LOGGER.info("Automatic clock source without Link: %s", exc)
        sources += [self._ensure_listening(), self._tap_source]
        names += [LISTENING_CLOCK_SOURCE_NAME, TAP_CLOCK_SOURCE_NAME]
        self._auto_source = AutoSource(sources, names)
        return SharedProvider(self._auto_source)

    # -- top départ ---------------------------------------------------------------

    def learn_start_control(self) -> None:
        self.top_depart.learn()
        if callable(self.ensure_listening):
            self.ensure_listening()
        self.top_depart_box.setChecked(True)
        self.top_label.setText(self.tr("Press the control that starts everything, for example a CUE on your controller."))

    def _forget_start_controls(self) -> None:
        self.top_depart.clear()
        self._refresh_top_depart()

    def _refresh_top_depart(self) -> None:
        if self.top_depart.learning:
            return
        if not self.top_depart.triggers:
            self.top_label.setText(self.tr("No start control yet: click Learn a start control."))
        else:
            controls = "; ".join(trigger.label() for trigger in self.top_depart.triggers)
            self.top_label.setText(self.tr("Starts on: {controls}").format(controls=controls))
        if self.top_depart_box.isChecked() and self.top_depart.triggers and callable(self.ensure_listening):
            self.ensure_listening()

    def feed_event(self, event) -> bool:
        """A live event: learns a start control (consumed), or starts the clock on a learned one (not
        consumed: the press still does what it does in the DJ software and the app)."""
        if not self.top_depart.learning and not self.top_depart_box.isChecked():
            return False
        result = self.top_depart.feed(event)
        if result == "learned":
            _LOGGER.info("Top départ control learned: %s", self.top_depart.triggers[-1].label())
            self._refresh_top_depart()
            return True
        if result == "start":
            self.top_start()
        return False

    def top_start(self) -> bool:
        """Start every Clock route on the next bar (routing started if needed); False when there is none
        or they already run."""
        if not self._link_followers or any(f.started_here or f.waiting_for_bar for f in self._link_followers):
            return False
        if not self._routing_session.running:
            self._toggle_routing()
            if not self._routing_session.running:
                return False
        self._start_all_on_next_bar()
        _LOGGER.info("Top départ: %d Clock route(s) start on the next bar", len(self._link_followers))
        self.top_label.setText(self.tr("Top départ! Your gear starts on the next bar."))
        self._refresh_clock_status()
        return True

    def clock_reference(self) -> tuple[str, object] | None:
        """(name, provider) of the beat the Clock routes follow (the first route's), for the Sync console."""
        follower = next(iter(self._link_followers), None)
        if follower is None or not hasattr(follower, "provider"):
            return None
        return follower.source_port_id, follower.provider

    def master(self, now: float | None = None):
        """The master the Clock routes follow, as `live_overview.Master`, or None without a route."""
        from djmidi.live_overview import Master

        found = self.clock_reference()
        if found is None:
            return None
        name, provider = found
        now = time.monotonic() if now is None else now
        try:
            state = provider.state_at(now)
        except Exception:  # noqa: BLE001 - a source gone away
            return None
        inner = provider.provider if isinstance(provider, SharedProvider) else provider
        peers = None
        ready = True
        if isinstance(inner, AutoSource):  # its description already says Link and its apps
            name = inner.describe(now, lambda text: QCoreApplication.translate("TempoSource", text))
            ready = inner.ready(now)
        elif self._shared_link is not None:
            try:
                peers = self._shared_link.num_peers()
            except Exception:  # noqa: BLE001
                peers = None
        return Master(name, state.tempo, state.beat, peers, ready)

    def start_or_stop_clock(self) -> None:
        """The Live dashboard's big button: same as Start the clock on the next bar / Stop the clock."""
        if not self._routing_session.running and self._link_followers:
            self._toggle_routing()
        self._toggle_clock_start()

    @property
    def clock_routes(self) -> list:
        return list(self._link_followers)

    def click_output_name(self) -> str:
        """The audio output the click plays on, "" when it is off."""
        return self.click_output_combo.currentText() if self._click_track is not None else ""

    def _link_provider(self) -> SharedProvider:
        """The one Ableton Link session every Clock route shares (made on first use)."""
        if self._shared_link is None:
            self._shared_link = open_app_session(AalinkStateProvider)
        return SharedProvider(self._shared_link)

    def _backend(self):
        if self._audio_backend is None:
            if self.audio_backend_factory is not None:
                self._audio_backend = self.audio_backend_factory()
            else:
                from djmidi.gui.remote_mix_audio import QtAudioBackend

                self._audio_backend = QtAudioBackend()
        return self._audio_backend

    def _ensure_listening(self) -> ListeningSource:
        if self._listening_source is None:
            from djmidi.remote_mix import audio
            from djmidi.remote_mix.beat_clock import ListeningClock

            self._listening_source = ListeningSource(ListeningClock(audio.RATE))
            self._refresh_sound_inputs()
            self._reopen_listening()
        return self._listening_source

    def _refresh_sound_inputs(self) -> None:
        current = self.sound_combo.currentText()
        try:
            names = self._backend().inputs()
        except Exception:
            _LOGGER.warning("No audio inputs for the listening clock", exc_info=True)
            names = []
        self.sound_combo.clear()
        self.sound_combo.addItems(names)
        if current in names:
            self.sound_combo.setCurrentText(current)

    def _reopen_listening(self) -> None:
        if self._listening_source is None:
            return
        self._close_listening(keep_source=True)
        name = self.sound_combo.currentText()
        if not name:
            self.beat_label.setText(self.tr("No audio input to listen to: tap the tempo instead."))
            return
        try:
            self._audio_input = self._backend().open_input(name)
        except Exception as exc:  # noqa: BLE001 - a busy or missing device
            _LOGGER.warning("Cannot listen to %s: %s", name, exc)
            self.beat_label.setText(self.tr("Cannot listen to {name}: {error}").format(name=name, error=exc))
            return
        _LOGGER.info("Listening clock on %s", name)
        self._listen_timer.start()

    def _close_listening(self, keep_source: bool = False) -> None:
        self._listen_timer.stop()
        if self._audio_input is not None:
            try:
                self._audio_input.close()
            except Exception:
                _LOGGER.debug("Closing the listening input failed", exc_info=True)
            self._audio_input = None
        if not keep_source:
            self._listening_source = None

    def _feed_listening(self) -> None:
        if self._audio_input is None or self._listening_source is None:
            return
        block = self._audio_input.read()
        if len(block):
            self._listening_source.clock.feed(block)
        self._refresh_beat_label()

    # -- the click --------------------------------------------------------------

    def _click_provider(self):
        """What the click follows: the first Clock route's source, else the automatic one."""
        follower = next(iter(self._link_followers), None)
        provider = getattr(follower, "provider", None)
        if provider is None:
            if self._click_auto is None:
                self._click_auto = self._tempo_source(AUTO_CLOCK_SOURCE_NAME)
            provider = self._click_auto
        return provider

    _click_auto = None

    def _toggle_click(self, on: bool) -> None:
        if on:
            if not self.click_output_combo.count():
                try:
                    self.click_output_combo.addItems(self._backend().outputs())
                except Exception:
                    _LOGGER.warning("No audio outputs for the click", exc_info=True)
            self._restart_click()
        else:
            self._stop_click()

    def _restart_click(self) -> None:
        self._stop_click()
        if not self.click_box.isChecked():
            return
        from djmidi.click_track import ClickTrack
        from djmidi.remote_mix import audio

        name = self.click_output_combo.currentText()
        if not name:
            self.beat_label.setText(self.tr("No audio output for the click."))
            return
        try:
            self._click_output = self._backend().open_output(name)
        except Exception as exc:  # noqa: BLE001 - a busy or missing device
            _LOGGER.warning("Cannot play the click on %s: %s", name, exc)
            self.beat_label.setText(self.tr("Cannot play the click on {name}: {error}").format(name=name, error=exc))
            return
        self._click_track = ClickTrack(
            self._click_provider(),
            audio.RATE,
            pulses_per_beat=self.click_pulses_spin.value(),
            sound=self.click_sound_combo.currentData() or CLICK,
            offset_ms=self.click_offset_spin.value(),
        )
        _LOGGER.info("Click on %s (%s, %d per beat)", name, self._click_track.sound, self._click_track.pulses_per_beat)
        self._click_timer.start()

    def _stop_click(self) -> None:
        self._click_timer.stop()
        if self._click_output is not None:
            try:
                self._click_output.close()
            except Exception:
                _LOGGER.debug("Closing the click output failed", exc_info=True)
        self._click_output, self._click_track = None, None

    CLICK_QUEUE_FRAMES = 2880  # 60 ms queued ahead at 48 kHz

    def _pump_click(self) -> None:
        if self._click_output is None or self._click_track is None:
            return
        from djmidi.click_track import stereo
        from djmidi.remote_mix import audio

        queued = self._click_output.queued_frames()
        frames = min(self._click_output.free_frames(), self.CLICK_QUEUE_FRAMES - queued)
        if frames <= 0:
            return
        now = time.monotonic()
        at = now + queued / audio.RATE
        provider = self._click_track.provider
        block = self._click_track.render(at, frames, ready=provider.ready(now) if hasattr(provider, "ready") else True)
        self._click_output.write(stereo(block))

    def tap(self) -> None:
        self._tap_source.tap()
        if self._setting_tempo() and self._tap_source.tempo is not None:
            self.tempo_spin.setValue(round(self._tap_source.tempo, 1))  # taps set the tempo you send
        self._refresh_beat_label()

    def set_tempo(self, tempo: float) -> None:
        """The clock master's tempo: the beat goes on from where it is, at the new tempo."""
        self._set_tempo_source.set_tempo(tempo)
        if abs(self.tempo_spin.value() - tempo) > 1e-6:
            self.tempo_spin.setValue(tempo)
        self._refresh_beat_label()

    def _master_tempo(self) -> float | None:
        master = self.master()
        return master.tempo if master is not None else None

    def force_tempo(self, tempo: float, glide: float | None = None) -> list[str]:
        """Impose a tempo once on everything the app can reach: the tempo the app sends (the machines on a
        "Tempo you set" clock) and the Ableton Link session (Serato and every Link app; machines following
        Link follow too). It glides there over `glide` seconds (`RAMP_SECONDS` by default) like a pitch fader (an instant jump made
        Serato's decks lose their phase). Whoever changes the tempo afterwards wins. Returns what is reached:
        "machines", "link"."""
        from djmidi.tempo_source import RAMP_STEP_SECONDS, tempo_ramp

        reached = ["machines"] if self._setting_tempo() else []
        start = self._set_tempo_source.tempo
        try:
            if self._shared_link is None:
                self._shared_link = open_app_session(AalinkStateProvider)
            start = self._shared_link.state_at(time.monotonic()).tempo
            reached.append("link")
            if "machines" not in reached and self._link_followers:
                reached.append("machines")  # their routes follow Link, at this tempo
        except LinkBackendUnavailable:
            _LOGGER.warning("Force tempo: Ableton Link is unavailable", exc_info=True)
        self._ramp = tempo_ramp(start, tempo) if glide is None else tempo_ramp(start, tempo, glide)
        self._ramp_to_link = "link" in reached
        if self._ramp_timer is None:
            self._ramp_timer = QTimer(self, interval=round(RAMP_STEP_SECONDS * 1000), timeout=self._ramp_step)
        self._ramp_step()
        if self._ramp:
            self._ramp_timer.start()
        _LOGGER.info("Tempo forced %.2f -> %.2f BPM: %s", start, tempo, ", ".join(reached) or "nothing reached")
        return reached

    def _ramp_step(self) -> None:
        """One step of a forced tempo's glide."""
        if not self._ramp:
            if self._ramp_timer is not None:
                self._ramp_timer.stop()
            return
        tempo = self._ramp.pop(0)
        self.set_tempo(tempo)
        if self._ramp_to_link and self._shared_link is not None:
            try:
                self._shared_link.set_tempo(tempo)
            except LinkBackendUnavailable:
                self._ramp_to_link = False
        if not self._ramp and self._ramp_timer is not None:
            self._ramp_timer.stop()

    def _setting_tempo(self) -> bool:
        return self._clock_source.currentText() == SET_TEMPO_CLOCK_SOURCE_NAME or any(
            getattr(follower, "source_port_id", "") == SET_TEMPO_CLOCK_SOURCE_NAME for follower in self._link_followers
        )

    def mark_one(self) -> bool:
        """"This is the 1": the bars of the sound start on the beat heard now (the taps' 1 is their first tap)."""
        if self._setting_tempo():
            self._set_tempo_source.restart_bar()
            self.beat_label.setText(self.tr("Bar lines set on this beat."))
            return True
        marked = self._listening_source is not None and self._listening_source.mark_one()
        self.beat_label.setText(
            self.tr("Bar lines set on this beat.") if marked else self.tr("No beat heard yet: play some music.")
        )
        return marked

    def _own_sources_in_use(self) -> bool:
        return self._clock_source.currentText() in SOURCE_NAMES or any(
            getattr(follower, "source_port_id", "") in SOURCE_NAMES for follower in self._link_followers
        )

    def _refresh_beat_controls(self) -> None:
        shown = self._own_sources_in_use()
        listening = shown and (
            self._clock_source.currentText() in (AUTO_CLOCK_SOURCE_NAME, LISTENING_CLOCK_SOURCE_NAME)
            or self._listening_source is not None
        )
        for widget in (self.tap_button, self.beat_label):
            widget.setVisible(shown)
        setting = self._setting_tempo()
        for widget in (self.tempo_label, self.tempo_spin):
            widget.setVisible(setting)
        for widget in (self.sound_label, self.sound_combo):
            widget.setVisible(listening)
        self.one_button.setVisible(listening or setting)
        if listening and not self.sound_combo.count():
            self._refresh_sound_inputs()
        self._refresh_beat_label()

    def _refresh_beat_label(self) -> None:
        if not self._own_sources_in_use():
            return
        now = time.monotonic()
        follower = next((f for f in self._link_followers if getattr(f, "source_port_id", "") in SOURCE_NAMES), None)
        provider = follower.provider if follower is not None else None
        if isinstance(provider, SharedProvider):
            provider = provider.provider
        if isinstance(provider, AutoSource):
            text = provider.describe(now, lambda source: QCoreApplication.translate("TempoSource", source))
        else:
            source = provider or self._tap_source
            text = (
                self.tr("Beat found: {tempo:.1f} BPM").format(tempo=source.state_at(now).tempo)
                if source.ready(now)
                else self.tr("Waiting for a beat: play some music or tap the tempo")
            )
        if self.beat_label.text() != text:
            self.beat_label.setText(text)

    @property
    def router(self) -> MidiRouter:
        return self._router

    @property
    def clock_mirror(self) -> MidiClockMirror | None:
        return self._clock

    def _apply_clock_while_stopped(self, on: bool) -> None:
        for follower in self._link_followers:
            follower.clock_while_stopped = on

    def _remembered_offset(self, follower: LinkClockFollower) -> LinkClockFollower:
        """Gives `follower` the ticks its machine was last moved by (and the clock while stopped); returns it."""
        box = getattr(self, "clock_while_stopped_box", None)
        follower.clock_while_stopped = box.isChecked() if box is not None else False
        for destination in follower.destination_port_ids:
            if destination in self._clock_offsets:
                follower.beat_offset = self._clock_offsets[destination]
                break
        return follower

    def clock_offsets(self) -> dict[str, float]:
        """Destination port -> beats its machine is moved by (the routes' own values win)."""
        offsets = dict(self._clock_offsets)
        for follower in self._link_followers:
            for destination in follower.destination_port_ids:
                offsets[destination] = getattr(follower, "beat_offset", 0.0)
        return {port: offset for port, offset in offsets.items() if offset}

    def save_state(self, settings: QSettings) -> None:
        """Persist routes, Clock configuration, and port selections.

        Nothing here was previously saved: routes/Clock mirrors/Link
        followers only ever lived in memory, so every restart reset the
        MIDI Routing and MIDI Clock docks to empty.
        """
        settings.beginGroup("midiRouting")
        try:
            settings.setValue("sourcePort", self._source_combo.currentText())
            settings.setValue("destinationPort", self._destination_combo.currentText())
            settings.setValue("routes", json.dumps([_route_to_dict(route) for route in self._router.routes]))
            settings.setValue("clockSourcePort", self._clock_source.currentText())
            settings.setValue("clockDestinationPort", self._clock_destination.currentText())
            settings.setValue("clockEnabled", self._clock_enabled.isChecked())
            settings.setValue("serotoVirtualInput", self._serato_virtual_checkbox.isChecked())
            settings.setValue("topDepart", json.dumps(self.top_depart.to_json()))
            settings.setValue("clockOffsets", json.dumps(self.clock_offsets()))
            settings.setValue("topDepartOn", self.top_depart_box.isChecked())
            settings.setValue("clockWhileStopped", self.clock_while_stopped_box.isChecked())
            settings.setValue("setTempo", self.tempo_spin.value())
            settings.setValue(
                "clocks",
                json.dumps(
                    [
                        {"source": clock.source_port_id, "destinations": list(clock.destination_port_ids)}
                        for clock in self._clocks
                    ]
                ),
            )
            settings.setValue(
                "linkFollowers",
                json.dumps(
                    [
                        {
                            "source": getattr(follower, "source_port_id", ABLETON_LINK_CLOCK_SOURCE_NAME),
                            "destinations": list(follower.destination_port_ids),
                        }
                        for follower in self._link_followers
                    ]
                ),
            )
        finally:
            settings.endGroup()

    def restore_state(self, settings: QSettings) -> None:
        """Reload routes/Clock configuration saved by `save_state`.

        Called once at startup, after `refresh_ports()` has already
        populated the combos so a saved selection can actually be found.
        Every saved entry is applied best-effort: a port that no longer
        exists or a Link backend that is no longer available is skipped
        with a warning rather than aborting the whole restore.
        """
        settings.beginGroup("midiRouting")
        try:
            source_port = settings.value("sourcePort", "")
            if source_port:
                self._source_combo.setCurrentText(source_port)
            destination_port = settings.value("destinationPort", "")
            if destination_port:
                self._destination_combo.setCurrentText(destination_port)

            for entry in _load_json_list(settings.value("routes", "")):
                try:
                    self._router.add_route(_route_from_dict(entry))
                except (KeyError, TypeError, ValueError) as exc:
                    _LOGGER.warning("Skipped a saved MIDI route on restore: %s", exc)
            self._refresh_routes_table()

            self._serato_virtual_checkbox.setChecked(
                bool(settings.value("serotoVirtualInput", False, type=bool))
            )

            clock_source = settings.value("clockSourcePort", "")
            if clock_source:
                self._clock_source.setCurrentText(clock_source)
            clock_destination = settings.value("clockDestinationPort", "")
            if clock_destination:
                self._clock_destination.setCurrentText(clock_destination)

            for entry in _load_json_list(settings.value("clocks", "")):
                try:
                    self._clocks.append(MidiClockMirror(entry["source"], list(entry["destinations"])))
                except (KeyError, TypeError, ValueError) as exc:
                    _LOGGER.warning("Skipped a saved Clock route on restore: %s", exc)
            if self._clocks:
                self._clock = self._clocks[0]

            try:
                offsets = json.loads(str(settings.value("clockOffsets", "") or "{}"))
            except ValueError:
                offsets = {}
            if isinstance(offsets, dict):
                self._clock_offsets = {
                    str(port): float(offset)
                    for port, offset in offsets.items()
                    if isinstance(offset, int | float) and not isinstance(offset, bool)
                }
            for entry in _load_json_list(settings.value("linkFollowers", "")):
                # older settings: a plain list of destinations, always Link
                source = entry.get("source", "") if isinstance(entry, dict) else ABLETON_LINK_CLOCK_SOURCE_NAME
                destinations = entry.get("destinations", []) if isinstance(entry, dict) else entry
                try:
                    if source in SOURCE_NAMES:
                        provider = self._tempo_source(source)
                        self._link_followers.append(
                            self._remembered_offset(
                                LinkClockFollower(list(destinations), provider, source_port_id=source)
                            )
                        )
                        continue
                    self._link_followers.append(
                        self._remembered_offset(LinkClockFollower(list(destinations), self._link_provider()))
                    )
                except LinkBackendUnavailable as exc:
                    _LOGGER.info("Skipped a saved Ableton Link Clock route on restore: %s", exc)

            self._refresh_clock_table()
            self._update_clock_session()

            self._clock_enabled.blockSignals(True)
            self._clock_enabled.setChecked(bool(settings.value("clockEnabled", False, type=bool)))
            self.top_depart = TopDepart.from_json(_load_json_list(settings.value("topDepart", "")))
            self.top_depart_box.setChecked(bool(settings.value("topDepartOn", False, type=bool)))
            self.clock_while_stopped_box.setChecked(bool(settings.value("clockWhileStopped", True, type=bool)))
            self._apply_clock_while_stopped(self.clock_while_stopped_box.isChecked())
            self._refresh_top_depart()
            try:
                self.set_tempo(float(settings.value("setTempo", self._set_tempo_source.tempo)))
            except (TypeError, ValueError):
                pass
            self._clock_enabled.blockSignals(False)
            self._refresh_clock_status()
        finally:
            settings.endGroup()

    def refresh_ports(self) -> None:
        input_names = sorted(set(list_input_ports()))
        output_names = sorted(set(list_output_ports()))
        self._replace_port_combo(self._source_combo, input_names)
        destinations = [*output_names, REMAP_PORT_NAME] if VIRTUAL_OUTPUTS_SUPPORTED else output_names
        self._replace_port_combo(self._destination_combo, destinations)
        clock_inputs = [*input_names, ABLETON_LINK_CLOCK_SOURCE_NAME, *SOURCE_NAMES]
        if self._serato_virtual_checkbox.isChecked():
            clock_inputs = [*clock_inputs, SERATO_CLOCK_INPUT_NAME]
        self._replace_port_combo(self._clock_source, clock_inputs)
        self._replace_port_combo(self._clock_destination, output_names)

    @staticmethod
    def _replace_port_combo(combo: QComboBox, names: list[str]) -> None:
        current = combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(names)
        combo.setCurrentText(current)
        combo.blockSignals(False)

    def _add_route(self) -> None:
        source = self._source_combo.currentText()
        destination = self._destination_combo.currentText()
        try:
            self._router.add_route(MidiRoute(source, destination))
        except ValueError as exc:
            QMessageBox.warning(self, self.tr("Cannot add route"), str(exc))
            return
        self._refresh_routes_table()
        self.routesChanged.emit()

    def _remove_selected(self) -> None:
        row = self._routes_table.currentRow()
        if row < 0 or row >= len(self._router.routes):
            return
        self._router.remove_route(self._router.routes[row])
        self._refresh_routes_table()
        self.routesChanged.emit()

    def _on_route_selection_changed(self) -> None:
        self._edit_transform_button.setEnabled(self._routes_table.currentRow() >= 0)
        if hasattr(self, "patchbay"):
            self.patchbay.selected = self._routes_table.currentRow()
            self.patchbay.update()

    def _edit_selected_transform(self) -> None:
        row = self._routes_table.currentRow()
        if row < 0 or row >= len(self._router.routes):
            return
        route = self._router.routes[row]
        dialog = MidiRouteTransformDialog(route.transform, self, ensure_listening=self.ensure_listening)
        self.active_transform_dialog = dialog
        try:
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
        finally:
            self.active_transform_dialog = None
        if not accepted:
            return
        self._router.replace_route(route, replace(route, transform=dialog.result_transform()))
        self._refresh_routes_table()
        self._routes_table.setCurrentCell(row, 0)
        self.routesChanged.emit()

    # -- used by the Atelier's remap panel (issue #413, step 6) ----------

    def route_labels(self) -> list[str]:
        """"source → destination" for every route, in table order."""
        return [f"{route.source_port_id} → {route.destination_port_id}" for route in self._router.routes]

    def route_transform(self, index: int) -> MidiValueTransform | None:
        routes = self._router.routes
        return routes[index].transform if 0 <= index < len(routes) else None

    def set_route_transform(self, index: int, transform: MidiValueTransform | None) -> bool:
        """Replaces route `index`'s transform the way the transform dialog
        does (a running routing session follows it at once)."""
        routes = self._router.routes
        if not 0 <= index < len(routes):
            return False
        route = routes[index]
        self._router.replace_route(route, replace(route, transform=transform))
        self._refresh_routes_table()
        self.routesChanged.emit()
        return True

    def _transform_summary(self, transform: MidiValueTransform | None) -> str:
        if transform is None:
            return "—"
        parts = []
        if transform.channel_override is not None:
            parts.append(self.tr("Ch {channel}").format(channel=transform.channel_override))
        if transform.data1_offset:
            parts.append(f"{transform.data1_offset:+d}")
        if transform.invert_data2:
            parts.append(self.tr("invert"))
        if transform.remaps:
            parts.append(self.tr("{count} remap(s)").format(count=len(transform.remaps)))
        return ", ".join(parts) or "—"

    def _build_patchbay(self) -> QWidget:
        """The routes as a patchbay (machines look only): a cable per route, a light by each output while
        routing plays; a click on a cable selects its route below."""
        self.patchbay_machine = machine.MachineFrame(self.tr("Patchbay"), classic="plain")
        box = QVBoxLayout(self.patchbay_machine.body)
        box.setContentsMargins(0, 0, 0, 0)
        self.patchbay = Patchbay()
        self.patchbay.empty_text = self.tr("NO ROUTE YET: ADD ONE BELOW")
        self.patchbay.cableClicked.connect(lambda row: self._routes_table.setCurrentCell(row, 0))
        box.addWidget(self.patchbay)
        return machine.machine_only(self.patchbay_machine)

    def _show_patchbay(self) -> None:
        if not hasattr(self, "patchbay"):
            return
        running = self._routing_session.running
        cables = [Cable(r.source_port_id, r.destination_port_id, r.enabled) for r in self._router.routes]
        self.patchbay.set_routes(cables, running, self._routes_table.currentRow())
        self.patchbay_machine.set_power(running and any(cable.enabled for cable in cables))

    def _refresh_routes_table(self) -> None:
        self._routes_table.setRowCount(0)
        for route in self._router.routes:
            row = self._routes_table.rowCount()
            self._routes_table.insertRow(row)
            values = [
                route.source_port_id,
                route.destination_port_id,
                self._transform_summary(route.transform),
                self.tr("Enabled") if route.enabled else self.tr("Disabled"),
            ]
            for column, value in enumerate(values):
                self._routes_table.setItem(row, column, QTableWidgetItem(value))
        self._edit_transform_button.setEnabled(self._routes_table.currentRow() >= 0)
        self._show_patchbay()

    def _update_clock_policy(self, enabled: bool) -> None:
        if self._routing_session.running:
            self._stop_routing()
        if not enabled:
            self._clock = None
            self._clocks.clear()
            for follower in self._link_followers:
                follower.close()
            self._link_followers.clear()
            self._refresh_clock_table()
            self._routing_session.set_clock_mirrors(())
            self._clock_status.setText(self.tr("Clock mirror disabled"))
            self._refresh_clock_status()
            return
        if self._clocks:
            self._update_clock_session()
            return
        self._add_clock_route()

    def _toggle_serato_virtual_input(self, enabled: bool) -> None:
        if self._routing_session.running:
            self._stop_routing()
        if enabled:
            if self._clock_source.findText(SERATO_CLOCK_INPUT_NAME) < 0:
                self._clock_source.addItem(SERATO_CLOCK_INPUT_NAME)
            self._clock_source.setCurrentText(SERATO_CLOCK_INPUT_NAME)
            self._clock_status.setText(
                self.tr("Virtual input ready; Serato alone will not emit MIDI Clock — use a Link/Clock bridge")
            )
        else:
            for index in range(self._clock_source.count() - 1, -1, -1):
                if self._clock_source.itemText(index) == SERATO_CLOCK_INPUT_NAME:
                    self._clock_source.removeItem(index)
            self._clocks[:] = [
                clock for clock in self._clocks if clock.source_port_id != SERATO_CLOCK_INPUT_NAME
            ]
            self._clock = self._clocks[0] if self._clocks else None
            self._refresh_clock_table()
        self._update_clock_session()

    def _add_clock_route(self) -> None:
        if not self._clock_enabled.isChecked():
            return
        source = self._clock_source.currentText()
        destination = self._clock_destination.currentText()
        if not source or not destination or source == destination:
            self._clock_enabled.blockSignals(True)
            self._clock_enabled.setChecked(False)
            self._clock_enabled.blockSignals(False)
            self._clock_status.setText(self.tr("Select different Clock source and destination ports"))
            return
        if any(
            clock.source_port_id == source and destination in clock.destination_port_ids
            for clock in (*self._clocks, *self._link_followers)
        ):
            self._clock_status.setText(self.tr("This Clock route is already configured"))
            return
        if self._routing_session.running:
            self._stop_routing()
        if source in SOURCE_NAMES:
            follower = self._remembered_offset(
                LinkClockFollower([destination], self._tempo_source(source), source_port_id=source)
            )
            _LOGGER.info("Clock route without Link added: %s -> %s", source, destination)
            self._link_followers.append(follower)
        elif source == ABLETON_LINK_CLOCK_SOURCE_NAME:
            try:
                follower = self._remembered_offset(LinkClockFollower([destination], self._link_provider()))
            except LinkBackendUnavailable as exc:
                _LOGGER.exception("Cannot add Ableton Link Clock route to %s", destination)
                self._clock_status.setText(str(exc))
                return
            _LOGGER.info("Ableton Link Clock route added: %s -> %s", source, destination)
            self._link_followers.append(follower)
        else:
            self._clocks.append(MidiClockMirror(source, [destination]))
            self._clock = self._clocks[0]
        self._refresh_clock_table()
        self._update_clock_session()
        self._refresh_beat_controls()
        if self.click_box.isChecked():
            self._restart_click()  # the click follows the new route's source

    def _remove_clock_route(self) -> None:
        row = self._clock_table.currentRow()
        if row < 0 or row >= len(self._clocks) + len(self._link_followers):
            return
        if self._routing_session.running:
            self._stop_routing()
        if row < len(self._clocks):
            self._clocks.pop(row)
        else:
            follower = self._link_followers.pop(row - len(self._clocks))
            for destination in follower.destination_port_ids:  # a route made again keeps its ticks
                self._clock_offsets[destination] = getattr(follower, "beat_offset", 0.0)
            follower.close()
        self._clock = self._clocks[0] if self._clocks else None
        self._refresh_clock_table()
        self._update_clock_session()

    def _refresh_clock_table(self) -> None:
        self._clock_table.setRowCount(0)
        for clock in self._clocks:
            for destination in clock.destination_port_ids:
                row = self._clock_table.rowCount()
                self._clock_table.insertRow(row)
                for column, value in enumerate((clock.source_port_id, destination, self.tr("Enabled"))):
                    self._clock_table.setItem(row, column, QTableWidgetItem(value))
        for follower in self._link_followers:
            for destination in follower.destination_port_ids:
                row = self._clock_table.rowCount()
                self._clock_table.insertRow(row)
                for column, value in enumerate((follower.source_port_id, destination, self.tr("Enabled"))):
                    self._clock_table.setItem(row, column, QTableWidgetItem(value))

    def _update_clock_session(self) -> None:
        virtual_ids = (
            (SERATO_CLOCK_INPUT_NAME,)
            if self._serato_virtual_checkbox.isChecked()
            else ()
        )
        self._routing_session.set_virtual_input_ids(virtual_ids)
        self._routing_session.set_clock_mirrors(self._clocks)
        self._routing_session.set_link_followers(self._link_followers)
        if self._clocks:
            self._refresh_clock_status()
        else:
            self._refresh_clock_status()

    # Sustained Clock inactivity (no ticks despite routing being started) is
    # escalated from WARNING to ERROR after this many seconds so a real
    # troubleshooting session ends up with at least one ERROR line, not just
    # a GUI label nobody was watching at the time.
    _CLOCK_INACTIVE_ERROR_AFTER_S = 8.0

    def _refresh_clock_status(self, *_args: object) -> None:
        """Show configured, waiting, active, or stopped Clock state.

        Also reconnected to theme.signals.themeChanged (accepting and
        ignoring the emitted mode via *_args): the 10ms routing-poll timer
        that otherwise keeps this label's background/color current only
        runs once routing has actually started, so every other status this
        can show (disabled, unconfigured, routing-disabled-in-Preferences,
        waiting-to-start) would otherwise only catch up on the next
        explicit clock action, not immediately on a live theme switch."""
        self._clock_status.setToolTip("")
        self._refresh_clock_start_button()
        category = "disabled"
        if not self._clock_enabled.isChecked():
            text, color = self.tr("Clock mirror disabled"), theme_colors()["disabled_text"]
        else:
            configured = (*self._clocks, *self._link_followers)
            if not configured:
                text, color = self.tr("Clock policy enabled; add a source and destination"), "#b26a00"
                category = "unconfigured"
            elif not self._routing_enabled:
                text, color = self.tr("Clock configured but routing is disabled in Preferences"), "#b26a00"
                category = "routing_disabled"
            elif not self._routing_session.running:
                text, color = self.tr("Clock configured; press Start routing"), "#b26a00"
                category = "waiting_start"
            else:
                now = time.monotonic()
                active = [clock for clock in self._clocks if clock.clock_active(now)]
                active_link = [follower for follower in self._link_followers if follower.clock_active(now)]
                inactive_clocks = [clock for clock in self._clocks if clock not in active]
                inactive_links = [follower for follower in self._link_followers if follower not in active_link]
                # A follower nobody started yet is ready, not broken: Serato's Link never says Play,
                # so the clock waits for "Start the clock on the next bar" (seen live, 2026-12-09).
                idle = [
                    follower
                    for follower in inactive_links
                    if not getattr(follower, "started_here", False) and not getattr(follower, "waiting_for_bar", False)
                ]
                if not inactive_clocks and inactive_links and idle == inactive_links and not active and not active_link:
                    unheard = [
                        follower
                        for follower in idle
                        if hasattr(getattr(follower, "provider", None), "ready") and not follower.provider.ready(now)
                    ]
                    if unheard:
                        text = self.tr("WAITING FOR A BEAT — play some music, turn Link on, or tap the tempo")
                    else:
                        text = self.tr("READY — click 'Start the clock on the next bar' to start your gear")
                        self._clock_status.setToolTip(
                            self.tr(
                                "Ableton Link is connected but no playing Link transport was detected. "
                                "Serato's own Link integration only publishes tempo, never transport: "
                                "press 'Start the clock on the next bar', or start "
                                "playback in another Link app with Start Stop Sync."
                            )
                        )
                    color = "#b26a00"
                    category = "ready"
                elif not inactive_clocks and not inactive_links:
                    sources = ", ".join(sorted({clock.source_port_id for clock in configured}))
                    text = self.tr("CLOCK ACTIVE — receiving ticks from {sources}").format(sources=sources)
                    color = "#16803c"
                    category = "active"
                else:
                    # Each configured route (a plain Clock mirror, e.g. Serato's virtual
                    # port, and a Link follower) is diagnosed independently -- a Link
                    # follower being configured must never hide a genuinely unrelated
                    # problem with the Serato route (or vice versa), which previously
                    # collapsed into a single "no Link beats" message even when the
                    # Serato route itself had never received anything.
                    clauses = []
                    tooltip_parts = []
                    if active or active_link:
                        active_sources = ", ".join(sorted({clock.source_port_id for clock in (*active, *active_link)}))
                        clauses.append(self.tr("ACTIVE: {sources}").format(sources=active_sources))
                    for clock in inactive_clocks:
                        if clock.message_active(now):
                            clauses.append(
                                self.tr("{source}: transport received, no Clock ticks").format(source=clock.source_port_id)
                            )
                        elif clock.source_port_id in self._routing_session.input_port_ids:
                            clauses.append(
                                self.tr("{source}: source port open, no ticks received").format(source=clock.source_port_id)
                            )
                        else:
                            clauses.append(self.tr("{source}: source port not open").format(source=clock.source_port_id))
                        if clock.source_port_id == SERATO_CLOCK_INPUT_NAME:
                            tooltip_parts.append(
                                self.tr(
                                    "Serato diagnostic: start routing, then select this virtual port as "
                                    "Serato's MIDI Clock output destination and enable Clock/Sync -- this "
                                    "has to be re-selected after every app restart, since the virtual port "
                                    "is a new CoreMIDI endpoint each time."
                                )
                            )
                    for follower in inactive_links:
                        if follower.waiting_for_bar:
                            clauses.append(
                                self.tr("{source}: starting on the next bar").format(source=follower.source_port_id)
                            )
                            continue
                        clauses.append(self.tr("{source}: no Link beats received").format(source=follower.source_port_id))
                        if any(clock.source_port_id == SERATO_CLOCK_INPUT_NAME for clock in self._clocks):
                            tooltip_parts.append(
                                self.tr(
                                    "Ableton Link is connected, but no playing transport was detected yet. "
                                    "This app bridges Serato's own Start/Stop onto Link once the Serato "
                                    "Clock source above is itself receiving ticks -- press Play in Serato."
                                )
                            )
                        else:
                            tooltip_parts.append(
                                self.tr(
                                    "Ableton Link is connected but no playing Link transport was detected. "
                                    "Serato's own Link integration only publishes tempo, never transport: "
                                    "press 'Start the clock on the next bar', or start "
                                    "playback in another Link app with Start Stop Sync."
                                )
                            )
                    text = self.tr("CLOCK INACTIVE — {details}").format(details="; ".join(clauses))
                    color = "#b00020"
                    category = "inactive_mixed" if (active or active_link) else "inactive"
                    self._clock_status.setToolTip(" ".join(tooltip_parts))
        self._log_clock_status_transition(category, text)
        self._clock_status.setText(text)
        self._clock_status.setStyleSheet(
            f"color: {color}; font-weight: 600; background: {theme_colors()['header_bg']}; "
            f"border-left: 4px solid {color}; border-radius: 5px; padding: 9px;"
        )

    def _log_clock_status_transition(self, category: str, text: str) -> None:
        """Log Clock status changes (not every poll) so a troubleshooting
        session ends up with a readable trail instead of either silence or a
        flood of one line per 10ms poll tick."""
        now = time.monotonic()
        if category.startswith("inactive"):
            if self._clock_inactive_since is None:
                self._clock_inactive_since = now
                self._clock_inactive_escalated = False
            elapsed = now - self._clock_inactive_since
            if elapsed >= self._CLOCK_INACTIVE_ERROR_AFTER_S and not self._clock_inactive_escalated:
                self._clock_inactive_escalated = True
                _LOGGER.error(
                    "Clock still inactive after %.1fs (%s): %s",
                    elapsed,
                    category,
                    text,
                )
            elif category != self._clock_status_category:
                _LOGGER.warning("Clock status: %s", text)
        else:
            self._clock_inactive_since = None
            self._clock_inactive_escalated = False
            if category != self._clock_status_category:
                if category == "active":
                    _LOGGER.info("Clock status: %s", text)
                else:
                    _LOGGER.debug("Clock status: %s", text)
        self._clock_status_category = category


__all__ = ["MidiRoutingView"]


def _wrapped_label(text: str) -> QLabel:
    """A form label that wraps instead of widening a narrow dock."""
    label = QLabel(text)
    label.setWordWrap(True)
    return label


def _flow_row(*buttons: QWidget) -> QWidget:
    """Buttons as wide as their text, wrapping when the panel is narrow (never stretched across it)."""
    row = QWidget()
    flow = FlowLayout(row)
    for button in buttons:
        button.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        flow.addWidget(button)
    return row

