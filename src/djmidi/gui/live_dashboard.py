"""Live → Live Dashboard: the whole rig at a glance, with catch-up buttons.

Who is master, its tempo and where it is in the bar; each machine the app
drives (its Clock route: sending, waiting for its bar, its beat, catch-up
buttons); each MIDI Clock heard (a machine keeping its own time); each
controller heard lately. One status line on top says whether everything
follows the master, and if not, what to fix first.

Catch-up, per machine, for when the sync slips: one clock tick earlier or
later (`LinkClockFollower.nudge`), or start it again on the master's next 1
(`resync`). The master's own tempo is never changed here: Serato keeps it.
"""

from __future__ import annotations

import html
import json
import logging
import math
import time
from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDockWidget,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from djmidi import live_overview, sync_check
from djmidi.ableton_link import BEATS_PER_BAR
from djmidi.gui import machine
from djmidi.gui.force_tempo import ForceTempoRow
from djmidi.gui.theme import colors as theme_colors
from djmidi.gui.translation import translator
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible

_LOGGER = logging.getLogger(__name__)
POLL_MS = 2
REFRESH_MS = 100
STATE_COLOURS = {sync_check.OK: "#16803c", sync_check.CHECK: "#b26a00", sync_check.OFF: "#b00020"}


def beat_dots(beat_in_bar: int | None) -> str:
    """"● ○ ○ ○" with the beat lit; dim dots when unknown."""
    if beat_in_bar is None:
        return " ".join("·" for _ in range(BEATS_PER_BAR))
    return " ".join("●" if n == beat_in_bar else "○" for n in range(1, BEATS_PER_BAR + 1))


# Which audio input each machine's sound is plugged into (route -> input name), as JSON.
LISTEN_INPUTS_KEY = "live_dashboard/listen_inputs"
AUTO_CATCH_UP_KEY = "live_dashboard/auto_catch_up"


class LiveDashboard(QDialog):
    def __init__(
        self,
        routing,
        *,
        inputs: Callable[[], list[str]] | None = None,
        open_input: Callable[[str], object] | None = None,
        now: Callable[[], float] = time.monotonic,
        audio_backend_factory: Callable[[], object] | None = None,
        decks_for: Callable[[str], tuple[int | None, int | None] | None] = lambda _port: None,
        virtual_controllers: Callable[[], list] = list,
        settings=None,
        open_clock: Callable[[], object] | None = None,
        toggle_attached: Callable[[], object] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._toggle_attached = toggle_attached
        self.setWindowTitle(self.tr("Live Dashboard"))
        # No Clock route yet: the dashboard offers the fix (golden rule) instead of naming a menu.
        self._open_clock = open_clock
        self.routing = routing
        self._now = now
        self._overview_tr = translator("LiveOverview")
        self._seen: dict[str, float] = {}  # controller port -> last event time
        self._last: dict[str, str] = {}  # controller port -> its last message, as shown
        self._channels: dict[str, set[int]] = {}
        self._decks_for = decks_for
        self._virtual_controllers = virtual_controllers
        self._virtual_widgets: dict[str, dict[str, QLabel]] = {}
        self._virtual_keys: list[str] | None = None
        self._controller_widgets: dict[str, dict[str, QLabel]] = {}
        # Listening to one machine's sound at a time: its audio input is remembered per machine.
        self._backend_factory = audio_backend_factory
        self._backend = None
        # QSettings-like (`value`/`setValue`) in the real app, None in tests: kept between sessions.
        self._settings = settings
        self.listen_inputs: dict[str, str] = self._saved_listen_inputs()
        self.listening_to: str | None = None
        self._listening = None
        self._audio_input = None
        self.meters: dict[str, sync_check.ClockMeter] = {}
        if inputs is None or open_input is None:
            from djmidi.midi_io import PolledInput, list_input_ports

            inputs, open_input = list_input_ports, PolledInput
        self._ports: dict[str, object] = {}
        for name in inputs():
            try:
                self._ports[name] = open_input(name)
            except Exception:
                _LOGGER.info("Live dashboard cannot read %s", name, exc_info=True)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        # No Link, no sound, no taps: one click makes the app the clock master at the tempo set here
        self.use_set_tempo_button = QPushButton(self.tr("Use the tempo you set"))
        self.use_set_tempo_button.setToolTip(
            self.tr("No beat to follow: the app becomes the clock master, at the tempo set in MIDI Clock")
        )
        self.use_set_tempo_button.clicked.connect(lambda: (self._use_set_tempo(), self.refresh()))
        self.use_set_tempo_button.setVisible(False)
        self.master_name = QLabel()
        self.master_name.setWordWrap(True)
        self.master_tempo = QLabel()
        self.master_beat = QLabel()
        self.start_button = QPushButton()
        self.start_button.setToolTip(self.tr("Start every machine on the master's next bar, or stop them"))
        self.start_button.clicked.connect(lambda: (self.routing.start_or_stop_clock(), self.refresh()))
        self.resync_all_button = QPushButton(self.tr("↻ All back on the 1"))
        self.resync_all_button.setToolTip(
            self.tr("Stop every machine and start them all together on the master's next bar")
        )
        self.resync_all_button.clicked.connect(lambda: (self._resync_all(), self.refresh()))
        self.tap_button = QPushButton(self.tr("Tap"))
        self.tap_button.setToolTip(self.tr("Tap the tempo when no Link and no sound give it"))
        self.tap_button.clicked.connect(self.routing.tap)
        self.force_row = ForceTempoRow(getattr(self.routing, "force_tempo", lambda _tempo, _glide=None: []), self._master_tempo)
        self.force_row.forced.connect(lambda _tempo: self.refresh())
        self.force_spin, self.force_button, self.force_result = (
            self.force_row.spin,
            self.force_row.button,
            self.force_row.result,
        )
        # the master clock as a machine: its name, tempo and beat on a screen, four beat lights
        master_box = machine.MachineFrame(self.tr("Master"))
        self.master_machine = master_box
        master_layout = QGridLayout(master_box.body)
        _tighten(master_layout)
        from djmidi.gui.action_groups import FlowLayout

        self.master_screen = machine.LcdScreen(bare=True)  # the labels go on it once styled (`_style`)
        self.beat_leds = [machine.Led("#ff5a5a" if n == 1 else "#35e07a", size=11) for n in range(1, BEATS_PER_BAR + 1)]
        leds = QWidget()
        leds_row = QHBoxLayout(leds)
        leds_row.setContentsMargins(0, 2, 0, 0)
        leds_row.setSpacing(6)
        for led in self.beat_leds:
            leds_row.addWidget(led)
        leds_row.addStretch(1)
        master_layout.addWidget(self.master_screen, 0, 0, 2, 2)
        master_layout.setColumnStretch(1, 1)
        # the buttons wrap under the tempo in a narrow panel
        buttons_row = QWidget()
        buttons = FlowLayout(buttons_row)
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.addWidget(self.start_button)
        buttons.addWidget(self.resync_all_button)
        buttons.addWidget(self.tap_button)
        master_layout.addWidget(buttons_row, 2, 0, 1, 2)
        master_layout.addWidget(self.force_row, 3, 0, 1, 2)

        self.routes_box = machine.MachineFrame(self.tr("Machines the app drives"))
        routes_column = QVBoxLayout(self.routes_box.body)
        _tighten(routes_column)
        self.routes_grid = QGridLayout()
        self.routes_grid.setHorizontalSpacing(6)
        self.routes_grid.setVerticalSpacing(2)
        routes_column.addLayout(self.routes_grid)
        self.auto_box = QCheckBox(self.tr("Put the machine I listen to (🎧) back on the beat by itself"))
        self.auto_box.setToolTip(
            self.tr("Every few seconds, moves it by the ticks its sound is off; a whole beat off stays for ◀◀ / ▶▶")
        )
        if self._settings is not None:
            self.auto_box.setChecked(str(self._settings.value(AUTO_CATCH_UP_KEY, False)).lower() == "true")
        self.auto_box.toggled.connect(self._auto_toggled)
        self._auto = live_overview.AutoCatchUp()
        self.auto_label = QLabel()
        self.auto_label.setWordWrap(True)
        routes_column.addWidget(self.auto_box)
        routes_column.addWidget(self.auto_label)
        self.auto_label.hide()  # shown once the machine was moved by itself
        self.clocks_box = machine.MachineFrame(self.tr("Clocks heard (machines keeping their own time)"))
        self.clocks_grid = QGridLayout(self.clocks_box.body)
        _tighten(self.clocks_grid)
        self.clocks_box.hide()  # shown only when a machine keeps its own time
        self.controllers_box = machine.MachineFrame(self.tr("Controllers"))
        self.controllers_grid = QGridLayout(self.controllers_box.body)
        _tighten(self.controllers_grid)
        self.virtual_box = machine.MachineFrame(self.tr("Mix Together: shared controllers"))
        self.virtual_grid = QGridLayout(self.virtual_box.body)
        _tighten(self.virtual_grid)
        self.virtual_box.hide()  # shown only while a controller is shared with other DJs
        self._route_widgets: dict[str, dict[str, QWidget]] = {}
        self._route_keys: list[str] = []
        self._shown_master = None
        self._clock_keys: list[str] = []
        self._controller_keys: list[str] | None = None

        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(6, 6, 6, 6)
        column.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(self.status_label, 1)
        # In the app's window (a dock) or a window of its own, beside Serato: one click either way.
        self.attach_button = QPushButton()
        self.attach_button.clicked.connect(lambda _checked=False: self._toggle_attached and self._toggle_attached())
        self.attach_button.setVisible(toggle_attached is not None)
        top.addWidget(self.attach_button, 0, Qt.AlignmentFlag.AlignTop)
        from djmidi.gui import help_texts
        from djmidi.gui.help_button import help_button

        top.addWidget(help_button(self, *help_texts.LIVE_DASHBOARD), 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(top)
        self.show_attached(False)
        column.addWidget(self.use_set_tempo_button, 0, Qt.AlignmentFlag.AlignLeft)
        column.addWidget(master_box)
        column.addWidget(self.routes_box)
        column.addWidget(self.clocks_box)
        column.addWidget(self.controllers_box)
        column.addWidget(self.virtual_box)
        column.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        scroll.viewport().setStyleSheet("background: transparent;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        # the whole dashboard one machine (while the DJ shows it as hardware), its boxes modules on it
        self.dashboard_machine = machine.enclose(scroll, self.tr("Live Dashboard"), machine.DASHBOARD)
        layout.addWidget(self.dashboard_machine)
        self._style()
        self.master_screen.adopt(self.master_name, 10)
        self.master_screen.adopt(self.master_tempo, 26)
        self.master_screen.adopt(self.master_beat, 11)
        self.master_screen.add_widget(machine.machine_only(leds))
        self._poll_timer = QTimer(self, interval=POLL_MS, timeout=self.poll)
        self._refresh_timer = QTimer(self, interval=REFRESH_MS, timeout=self.refresh)
        self._poll_timer.start()
        self._refresh_timer.start()
        keep_wrapped_text_visible(self)
        fit_to_screen(self, 900, 700)
        self.refresh()

    def show_attached(self, attached: bool) -> None:
        """The button offers the other place: back into a window of its own, or into the app's window."""
        if attached:
            self.attach_button.setText(self.tr("Own window"))
            self.attach_button.setToolTip(self.tr("Detach the dashboard into a window of its own (beside Serato)"))
        else:
            self.attach_button.setText(self.tr("Attach to the app"))
            self.attach_button.setToolTip(self.tr("Put the dashboard inside the app's window, as a panel"))

    def _style(self) -> None:
        big = self.master_tempo.font()
        big.setPointSize(int(big.pointSize() * 2.2))
        big.setBold(True)
        self.master_tempo.setFont(big)
        dots = self.master_beat.font()
        dots.setPointSize(int(dots.pointSize() * 1.5))
        self.master_beat.setFont(dots)
        status = self.status_label.font()
        status.setPointSize(int(status.pointSize() * 1.15))
        status.setBold(True)
        self.status_label.setFont(status)

    # -- what comes in ---------------------------------------------------------------

    def feed_event(self, event) -> None:
        """Every live event (never consumed): a controller heard."""
        if getattr(event, "direction", "in") == "in" and getattr(event, "port", ""):
            self._seen[event.port] = self._now()
            kind = getattr(event, "event_type", "")
            channel = str(getattr(event, "channel", ""))
            self._last[event.port] = self.tr("{kind} · ch {channel} · {number} · {value}").format(
                kind=kind, channel=channel, number=getattr(event, "data1", ""), value=getattr(event, "data2", "")
            )
            if channel.isdigit():
                self._channels.setdefault(event.port, set()).add(int(channel))

    def poll(self) -> None:
        if self._audio_input is not None and self._listening is not None:
            block = self._audio_input.read()
            if len(block):
                self._listening.feed(block)
        for name, port in self._ports.items():
            for message in port.iter_pending():
                if message.type != "clock":
                    continue
                at = self._now()
                master = self.routing.master(at)
                meter = self.meters.setdefault(name, sync_check.ClockMeter())
                meter.tick(at, master.beat if master else None, master.tempo if master else None)

    # -- listening to a machine ------------------------------------------------------------

    def _audio(self):
        if self._backend is None:
            if self._backend_factory is not None:
                self._backend = self._backend_factory()
            else:
                from djmidi.gui.remote_mix_audio import QtAudioBackend

                self._backend = QtAudioBackend()
        return self._backend

    def _ear_clicked(self, route: str, button) -> None:
        if self.listening_to == route:
            self.stop_listening()
            return
        try:
            names = self._audio().inputs()
        except Exception:  # noqa: BLE001 - no sound system
            names = []
        button.setChecked(False)
        if not names:
            button.setToolTip(self.tr("No audio input to listen to"))
            return
        menu = QMenu(button)
        menu.addSection(self.tr("Where is its sound plugged in?"))
        for name in names:
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(self.listen_inputs.get(route) == name)
            action.triggered.connect(lambda _c=False, n=name: self.listen(route, n))
        menu.popup(button.mapToGlobal(button.rect().bottomLeft()))
        self._menu = menu

    def listen(self, route: str, audio_input: str) -> bool:
        """Listen to `route`'s machine on `audio_input` (one machine at a time)."""
        from djmidi.remote_mix import audio
        from djmidi.remote_mix.beat_clock import ListeningClock

        self.stop_listening()
        try:
            self._audio_input = self._audio().open_input(audio_input)
        except Exception as exc:  # noqa: BLE001 - a busy or missing device
            _LOGGER.warning("Live dashboard cannot listen to %s: %s", audio_input, exc)
            return False
        self._listening = ListeningClock(audio.RATE)
        self.listen_inputs[route] = audio_input
        if self._settings is not None:
            self._settings.setValue(LISTEN_INPUTS_KEY, json.dumps(self.listen_inputs))
        self.listening_to = route
        self.refresh()
        return True

    def _saved_listen_inputs(self) -> dict[str, str]:
        if self._settings is None:
            return {}
        try:
            saved = json.loads(self._settings.value(LISTEN_INPUTS_KEY, "{}") or "{}")
        except (TypeError, ValueError):
            return {}
        if not isinstance(saved, dict):
            return {}
        return {str(k): str(v) for k, v in saved.items()}

    def stop_listening(self) -> None:
        self._auto.reset()
        if self._audio_input is not None:
            try:
                self._audio_input.close()
            except Exception:
                _LOGGER.debug("Closing the listened input failed", exc_info=True)
        self._audio_input, self._listening, self.listening_to = None, None, None

    def _heard_ms(self, now: float, master) -> float | None:
        if self._listening is None or master is None:
            return None
        heard = self._listening.snapshot(now)
        if heard is None:
            return None
        return sync_check.beat_offset_ms(heard.beat, master.beat, master.tempo)

    # -- the picture ---------------------------------------------------------------------

    def overview(self) -> live_overview.Overview:
        now = self._now()
        master = self.routing.master(now)
        view = live_overview.Overview(master)
        heard = self._heard_ms(now, master)
        view.routes = [
            live_overview.route_line(f, now, heard if ", ".join(f.destination_port_ids) == self.listening_to else None)
            for f in self.routing.clock_routes
        ]
        for port, meter in self.meters.items():
            reading = meter.reading()
            if reading is not None and now - meter.last_tick <= 2.0:
                view.clocks.append(live_overview.heard_clock(port, reading, master))
        view.controllers = [
            live_overview.ControllerLine(
                port,
                now - seen,
                self._last.get(port, ""),
                tuple(sorted(self._channels.get(port, ()))),
                self._decks_for(port),
            )
            for port, seen in sorted(self._seen.items())
            if port not in self.meters
        ]
        try:
            view.virtual = list(self._virtual_controllers())
        except Exception:
            _LOGGER.debug("Live dashboard: no shared controllers", exc_info=True)
            view.virtual = []
        return view

    def _auto_toggled(self, on: bool) -> None:
        self._auto.reset()
        self.auto_label.clear()
        self.auto_label.hide()
        if self._settings is not None:
            self._settings.setValue(AUTO_CATCH_UP_KEY, on)

    def _catch_up_by_itself(self, view) -> None:
        """While the box is ticked: the machine listened to is moved by the ticks its sound is off."""
        if not self.auto_box.isChecked() or self.listening_to is None or view.master is None:
            return
        route = next((r for r in view.routes if r.name == self.listening_to), None)
        follower = next(
            (f for f in self.routing.clock_routes if ", ".join(f.destination_port_ids) == self.listening_to), None
        )
        if route is None or follower is None or not route.sending:
            return
        ticks = self._auto.feed(self._now(), route.heard_ms, view.master.tempo)
        if ticks:
            follower.nudge(ticks)
            _LOGGER.info("Auto catch-up: %s moved %+d tick(s) (heard %+.0f ms)", route.name, ticks, route.heard_ms or 0)
            self.auto_label.setText(
                self.tr("{name} moved {ticks:+d} tick(s) by itself").format(name=route.name, ticks=ticks)
            )
            self.auto_label.show()

    def _use_set_tempo(self) -> int:
        use = getattr(self.routing, "use_set_tempo", None)
        return int(use()) if use is not None else 0

    def _resync_all(self) -> bool:
        resync = getattr(self.routing, "resync_all", None)
        return bool(resync()) if resync is not None else False

    def force_tempo(self) -> list[str]:
        """Force this tempo everywhere: once, the last one to change the tempo afterwards wins."""
        return self.force_row.force()

    def _master_tempo(self) -> float | None:
        master = getattr(self, "_shown_master", None)
        return master.tempo if master is not None else None

    def refresh(self) -> None:
        view = self.overview()
        state, reason = live_overview.status(view, self._overview_tr)
        colour = STATE_COLOURS.get(state, theme_colors()["disabled_text"])
        self.status_label.setText(reason)
        self.status_label.setStyleSheet(
            f"color: {theme_colors()['text']}; border-left: 6px solid {colour}; padding: 4px 8px;"
            f" background: {theme_colors()['header_bg']};"
        )
        master = view.master
        self._shown_master = master
        self.use_set_tempo_button.setVisible(
            master is not None and not master.ready and bool(view.routes) and hasattr(self.routing, "use_set_tempo")
        )
        if master is None:
            self.master_name.setText(self.tr("No master yet"))
            self.master_tempo.setText("—")
            self.master_beat.setText(beat_dots(None))
            for led in self.beat_leds:
                led.set_on(False)
            self.master_machine.set_power(False)
        else:
            peers = (
                self.tr(" · {count} Link app(s)").format(count=master.peers) if master.peers is not None else ""
            )
            self.master_name.setText(master.name + peers)
            self.master_tempo.setText(self.tr("{tempo:.1f} BPM").format(tempo=master.tempo))
            # starts on the master's tempo until the DJ types one; never while the DJ is in the box
            self.force_row.follow(master.tempo)
            self.master_beat.setText(
                beat_dots(master.beat_in_bar)
                + "   "
                + self.tr("bar {bar} · beat {beat}").format(bar=master.bar, beat=master.beat_in_bar)
            )
        if master is not None:
            for number, led in enumerate(self.beat_leds, start=1):
                led.set_on(master.beat_in_bar == number)
        started = any(route.started or route.waiting for route in view.routes)
        self.master_machine.set_power(started)
        self.start_button.setText(self.tr("■ Stop the clock") if started else self.tr("▶ Start on the next bar"))
        self.start_button.setEnabled(bool(view.routes))
        self.resync_all_button.setEnabled(started)
        self._show_routes(view.routes)
        self._catch_up_by_itself(view)
        self._show_clocks(view.clocks)
        self._show_controllers(view.controllers)
        self._show_virtual(view.virtual)

    def _show_routes(self, routes: list[live_overview.RouteLine]) -> None:
        keys = [route.name for route in routes]
        if keys != self._route_keys:
            _clear(self.routes_grid)
            self._route_widgets = {}
            self._route_keys = keys
            followers = list(self.routing.clock_routes)
            for row, (route, follower) in enumerate(zip(routes, followers, strict=False)):
                widgets = {
                    "light": QLabel("●"),
                    "name": QLabel(route.name),
                    "beat": QLabel(),
                    "offset": QLabel(),
                    "heard": QLabel(),
                }
                ear = QToolButton()
                ear.setText("🎧")
                ear.setCheckable(True)
                ear.setAutoRaise(True)
                ear.setToolTip(self.tr("Listen to this machine's sound: how far it is from the master's beat"))
                ear.clicked.connect(lambda _c=False, name=route.name, button=ear: self._ear_clicked(name, button))
                widgets["ear"] = ear
                widgets["heard"].setToolTip(self.tr("Measured in its sound (+ = late)"))
                earlier = _glyph_button(
                    "◀", self.tr("One clock tick later (it plays ahead of the beat); kept for the next launch")
                )
                earlier.clicked.connect(lambda _c=False, f=follower: (f.nudge(-1), self.refresh()))
                later = _glyph_button(
                    "▶", self.tr("One clock tick earlier (it plays behind the beat); kept for the next launch")
                )
                later.clicked.connect(lambda _c=False, f=follower: (f.nudge(1), self.refresh()))
                beat_earlier = _glyph_button(
                    "◀◀", self.tr("One whole beat later (it plays a beat ahead); kept for the next launch")
                )
                beat_earlier.clicked.connect(lambda _c=False, f=follower: (f.nudge_beats(-1), self.refresh()))
                beat_later = _glyph_button(
                    "▶▶", self.tr("One whole beat earlier (it plays a beat behind); kept for the next launch")
                )
                beat_later.clicked.connect(lambda _c=False, f=follower: (f.nudge_beats(1), self.refresh()))
                again = _glyph_button("↻ 1", self.tr("Stop this machine and start it again on the master's next bar"))
                again.clicked.connect(lambda _c=False, f=follower: (f.resync(), self.refresh()))
                widgets["moves"] = {"◀◀": beat_earlier, "◀": earlier, "▶": later, "▶▶": beat_later, "↻": again}
                moves = QWidget()
                cluster = QHBoxLayout(moves)
                cluster.setContentsMargins(0, 0, 0, 0)
                cluster.setSpacing(2)
                for button in (beat_earlier, earlier, later, beat_later):
                    cluster.addWidget(button)
                cluster.addSpacing(6)
                cluster.addWidget(again)
                for column, widget in enumerate(
                    (
                        widgets["light"], widgets["name"], widgets["beat"], widgets["offset"], widgets["ear"],
                        widgets["heard"], moves,
                    )
                ):
                    self.routes_grid.addWidget(widget, row + 1, column)
                if row == 0:
                    # What the glyph buttons do, once above their column (each also has its tooltip)
                    self.moves_hint = QLabel(self.tr("◀ ▶ one tick · ◀◀ ▶▶ one beat · ↻ 1 back on the 1"))
                    self.moves_hint.setStyleSheet(f"color: {theme_colors()['disabled_text']}; font-size: small;")
                    self.routes_grid.addWidget(self.moves_hint, 0, 6)
                self.routes_grid.setColumnStretch(1, 1)
                self._route_widgets[route.name] = widgets
        if not routes:
            if not self.routes_grid.count():
                self.routes_grid.addWidget(QLabel(self.tr("No Clock route yet: add one in MIDI Clock.")), 0, 0)
                if self._open_clock is not None:
                    self.open_clock_button = QPushButton(self.tr("Open MIDI Clock"))
                    self.open_clock_button.setProperty("primary", True)
                    self.open_clock_button.setToolTip(
                        self.tr("Opens MIDI Clock: add a route there and the machines it drives show here")
                    )
                    self.open_clock_button.clicked.connect(lambda _checked=False: self._open_clock())
                    self.routes_grid.addWidget(self.open_clock_button, 0, 1)
            return
        for route in routes:
            widgets = self._route_widgets.get(route.name)
            if widgets is None:
                continue
            if route.sending:
                colour, tip = STATE_COLOURS[sync_check.OK], self.tr("Sending the clock")
            elif route.waiting:
                colour, tip = STATE_COLOURS[sync_check.CHECK], self.tr("Starts on the next bar")
            else:
                colour, tip = theme_colors()["disabled_text"], self.tr("Stopped")
            widgets["light"].setStyleSheet(f"color: {colour}; font-size: 18px;")
            widgets["light"].setToolTip(tip)
            widgets["beat"].setText(beat_dots(route.beat_in_bar))
            master = self._shown_master
            if route.sending and route.beat is not None and master is not None:
                detail = self.tr("Clock {tempo:.1f} BPM · bar {bar} · beat {beat}").format(
                    tempo=master.tempo, bar=live_overview.bar_of(route.beat), beat=route.beat_in_bar
                )
            elif route.waiting:
                detail = self.tr("Starts on the master's next 1")
            elif route.sending:
                detail = self.tr("Sending the clock")
            else:
                detail = self.tr("Stopped: no clock sent")
            widgets["name"].setText(_two_lines(route.name, detail))
            widgets["ear"].setChecked(self.listening_to == route.name)
            if route.heard_ms is None:
                widgets["heard"].setText("…" if self.listening_to == route.name else "")
                widgets["heard"].setStyleSheet("")
            else:
                widgets["heard"].setText(self.tr("{ms:+.0f} ms").format(ms=route.heard_ms))
                colour = STATE_COLOURS.get(route.heard_state, theme_colors()["text"])
                widgets["heard"].setStyleSheet(f"color: {colour}; font-weight: 600;")
            widgets["offset"].setText(
                self.tr("{ticks:+d} tick(s)").format(ticks=route.offset_ticks) if route.offset_ticks else ""
            )

    def _show_clocks(self, clocks: list[live_overview.HeardClock]) -> None:
        keys = [f"{c.port}|{c.state}|{c.tempo:.1f}|{c.offset_ms:.0f}" for c in clocks]
        if keys == self._clock_keys:
            return
        self._clock_keys = keys
        _clear(self.clocks_grid)
        # Shown only when a machine keeps its own time: nothing to look at otherwise.
        self.clocks_box.setVisible(bool(clocks))
        if not clocks:
            return
        verdicts = translator("SyncCheck")
        for row, clock in enumerate(clocks):
            colour = STATE_COLOURS.get(clock.state, theme_colors()["disabled_text"])
            light = QLabel("●")
            light.setStyleSheet(f"color: {colour}; font-size: 18px;")
            self.clocks_grid.setColumnStretch(1, 1)
            for column, widget in enumerate(
                (
                    light,
                    QLabel(clock.port),
                    QLabel(self.tr("{tempo:.1f} BPM").format(tempo=clock.tempo)),
                    QLabel("" if math.isnan(clock.offset_ms) else self.tr("{ms:+.1f} ms").format(ms=clock.offset_ms)),
                    QLabel(verdicts(sync_check.VERDICT_TEXT[clock.state])),
                )
            ):
                self.clocks_grid.addWidget(widget, row, column)

    def _show_controllers(self, controllers: list[live_overview.ControllerLine]) -> None:
        keys = [c.port for c in controllers]
        if keys != self._controller_keys:
            self._controller_keys = keys
            _clear(self.controllers_grid)
            self._controller_widgets = {}
            if not controllers:
                self.controllers_grid.addWidget(QLabel(self.tr("Touch a controller and it shows here.")), 0, 0)
                return
            self.controllers_grid.setColumnStretch(1, 1)
            for row, controller in enumerate(controllers):
                widgets = {"light": QLabel("●"), "name": QLabel(), "state": QLabel()}
                for column, key in enumerate(("light", "name", "state")):
                    self.controllers_grid.addWidget(widgets[key], row, column)
                self._controller_widgets[controller.port] = widgets
        for controller in controllers:
            widgets = self._controller_widgets[controller.port]
            colour = STATE_COLOURS[sync_check.OK] if controller.active else theme_colors()["disabled_text"]
            widgets["light"].setStyleSheet(f"color: {colour}; font-size: 18px;")
            widgets["state"].setText(self.tr("Playing") if controller.active else self.tr("Idle"))
            parts = []
            if controller.last_message:
                parts.append(
                    self.tr("last: {message}, {seconds:.0f} s ago").format(
                        message=controller.last_message, seconds=controller.seconds_ago
                    )
                )
            if controller.channels:
                parts.append(self.tr("channels {channels}").format(channels=", ".join(map(str, controller.channels))))
            if controller.decks is not None:
                left, right = controller.decks
                parts.append(self.tr("decks {left} | {right}").format(left=left or "?", right=right or "?"))
            widgets["name"].setText(_two_lines(controller.port, " · ".join(parts)))

    def _show_virtual(self, lines: list[live_overview.VirtualControllerLine]) -> None:
        self.virtual_box.setVisible(bool(lines))
        keys = [line.name for line in lines]
        if keys != self._virtual_keys:
            self._virtual_keys = keys
            _clear(self.virtual_grid)
            self._virtual_widgets = {}
            self.virtual_grid.setColumnStretch(1, 1)
            for row, line in enumerate(lines):
                widgets = {"light": QLabel("●"), "name": QLabel(), "state": QLabel()}
                widgets["name"].setWordWrap(True)
                for column, key in enumerate(("light", "name", "state")):
                    self.virtual_grid.addWidget(widgets[key], row, column)
                self._virtual_widgets[line.name] = widgets
        for line in lines:
            widgets = self._virtual_widgets[line.name]
            colour = STATE_COLOURS[sync_check.OK] if line.active else theme_colors()["disabled_text"]
            widgets["light"].setStyleSheet(f"color: {colour}; font-size: 18px;")
            widgets["state"].setText(self.tr("Played") if line.active else self.tr("Idle"))
            title = (
                self.tr("{name}, shared by {dj}").format(name=line.name, dj=line.shared_by)
                if line.shared_by
                else self.tr("{name}, shared by you").format(name=line.name)
            )
            parts = [self.tr("{count} controls").format(count=line.controls)]
            if line.djs:
                parts.append(self.tr("with {djs}").format(djs=", ".join(line.djs)))
            if line.port:
                parts.append(
                    self.tr("plays into {port}, the others' moves too").format(port=line.port)
                    if line.plays_others
                    else self.tr("plays into {port}").format(port=line.port)
                )
            else:
                parts.append(self.tr("no MIDI port to play into"))
            if line.last_move:
                parts.append(
                    self.tr("last: {move}, {seconds:.0f} s ago").format(move=line.last_move, seconds=line.seconds_ago)
                )
            widgets["name"].setText(_two_lines(title, " · ".join(parts)))

    def done(self, result: int) -> None:
        self.stop_listening()
        self._poll_timer.stop()
        self._refresh_timer.stop()
        for port in self._ports.values():
            try:
                port.close()
            except Exception:
                _LOGGER.debug("Closing a dashboard port failed", exc_info=True)
        self._ports.clear()
        super().done(result)


class DashboardDock(QDockWidget):
    """The panel holding the dashboard inside the app's window; closing it asks the app to close the dashboard
    (after the close event, never during it)."""

    closed = Signal()

    def closeEvent(self, event) -> None:
        super().closeEvent(event)
        QTimer.singleShot(0, self.closed.emit)


def _glyph_button(glyph: str, tip: str) -> QToolButton:
    """A small button showing only an arrow glyph; the tooltip says what it does (and names it)."""
    button = QToolButton()
    button.setText(glyph)
    button.setToolTip(tip)
    button.setAccessibleName(tip)
    button.setAutoRaise(False)
    button.setMinimumWidth(30)
    return button


def _tighten(layout) -> None:
    """Less air in a dashboard box: it should fit a small window or a dock."""
    layout.setContentsMargins(8, 4, 8, 6)
    layout.setSpacing(4)


def _two_lines(title: str, detail: str) -> str:
    """The name, and under it in small grey type what it is doing."""
    title, detail = html.escape(title), html.escape(detail)
    if not detail:
        return f"<b>{title}</b>"
    grey = theme_colors()["disabled_text"]
    return f"<b>{title}</b><br><span style='color:{grey}; font-size:small'>{detail}</span>"


def _clear(grid: QGridLayout) -> None:
    while grid.count():
        item = grid.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()  # gone at once: deleteLater waits for the event loop
            widget.deleteLater()


__all__ = ["DashboardDock", "LiveDashboard", "beat_dots"]
