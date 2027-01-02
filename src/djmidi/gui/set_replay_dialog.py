"""Replay a recorded set on the controllers' schematics (Studio phase 4, #806): Play / Pause, a speed, a timeline to
jump anywhere, and the track that was playing. Only the screen moves: nothing is sent to a controller or to the DJ
software."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog
from djmidi.gui import help_texts, live_values
from djmidi.gui import jog as jog_mod
from djmidi.gui import layout as layout_mod
from djmidi.gui.controller_emulator import EmulatorLayoutView
from djmidi.gui.help_button import help_button
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible
from djmidi.midi_io import PITCH_BEND
from djmidi.set_analysis import BEND, CC, NOTE, SetEvent, TrackPlay
from djmidi.set_replay import SPEEDS, SetReplay, clock_text

TICK_MS = 40
_EVENT_TYPES = {NOTE: "Note On", CC: "Control Change", BEND: PITCH_BEND}


class SetReplayDialog(QDialog):
    def __init__(
        self,
        events: list[SetEvent],
        tracks: list[TrackPlay] | None = None,
        parent: QWidget | None = None,
        title: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Replay the set") + (f" — {title}" if title else ""))
        fit_to_screen(self, 1000, 700)
        self.replay = SetReplay(events)
        self._tracks = sorted(tracks or [], key=lambda play: play.t)
        self._last_tick = 0.0
        box = QVBoxLayout(self)

        intro = QLabel(
            self.tr("Your set played again on screen: every press, knob and jog at its moment. "
                    "Nothing is sent to your controllers or to your DJ software.")
        )
        intro.setWordWrap(True)
        header = QHBoxLayout()
        header.addWidget(intro, 1)
        header.addWidget(help_button(self, *help_texts.SET_ANALYSIS), 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(header)

        controls = QHBoxLayout()
        self.play_button = QPushButton(self.tr("Play"))
        self.play_button.setToolTip(self.tr("Plays the set from the moment shown, or pauses it."))
        self.play_button.clicked.connect(self.toggle_play)
        controls.addWidget(self.play_button)
        self.speed_combo = QComboBox()
        for speed in SPEEDS:
            self.speed_combo.addItem(self.tr("{speed}× speed").format(speed=speed), speed)
        self.speed_combo.setToolTip(self.tr("How fast the set plays back."))
        self.speed_combo.currentIndexChanged.connect(self._on_speed)
        controls.addWidget(self.speed_combo)
        self.timeline = QSlider(Qt.Orientation.Horizontal)
        self.timeline.setRange(0, max(int(self.replay.duration_s), 1))
        self.timeline.setToolTip(self.tr("Drag to jump to any moment of the set."))
        self.timeline.sliderMoved.connect(self._on_seek)
        self.timeline.actionTriggered.connect(lambda _action: self._on_seek(self.timeline.sliderPosition()))
        controls.addWidget(self.timeline, 1)
        self.time_label = QLabel()
        controls.addWidget(self.time_label)
        box.addLayout(controls)

        self.track_label = QLabel()
        self.track_label.setWordWrap(True)
        box.addWidget(self.track_label)

        self.views: dict[str, EmulatorLayoutView] = {}
        controllers = [name for name in self.replay.controllers() if name in catalog.active_controller_names()]
        if controllers:
            self.tabs = QTabWidget()
            for name in controllers:
                view = EmulatorLayoutView(name)
                self.views[name] = view
                self.tabs.addTab(view, name)
            box.addWidget(self.tabs, 1)
        else:
            self.tabs = None
            self.play_button.setEnabled(False)
            empty = QLabel(
                self.tr("No known controller in this set: the recording holds no press from a controller of the "
                        "catalog, there is nothing to show.")
            )
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.addWidget(empty, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

        self._timer = QTimer(self, interval=TICK_MS, timeout=self._tick)
        self._refresh_labels()
        keep_wrapped_text_visible(self)

    def toggle_play(self) -> None:
        if self.replay.playing:
            self.pause()
            return
        if self.replay.position >= self.replay.duration_s:
            self.replay.seek(0)
        self.replay.playing = True
        self._last_tick = time.monotonic()
        self._timer.start()
        self.play_button.setText(self.tr("Pause"))

    def pause(self) -> None:
        self.replay.playing = False
        self._timer.stop()
        self.play_button.setText(self.tr("Play"))

    def _on_speed(self, _index: int) -> None:
        self.replay.speed = int(self.speed_combo.currentData() or 1)

    def _on_seek(self, seconds: int) -> None:
        self.replay.seek(float(seconds))
        self._refresh_labels()

    def _tick(self) -> None:
        now = time.monotonic()
        self.play(self.replay.advance(now - self._last_tick))
        self._last_tick = now
        if not self.replay.playing:
            self.pause()
        self._refresh_labels()

    def play(self, events: list[SetEvent]) -> None:
        """Shows each event on its controller's schematic, as the Live Monitor would have."""
        for view in self.views.values():
            view.begin_batch()
        try:
            for event in events:
                self._show(event)
        finally:
            for view in self.views.values():
                view.end_batch()

    def _show(self, event: SetEvent) -> None:
        event_type = _EVENT_TYPES.get(event.kind)
        if event_type is None:
            return
        on_port = catalog.controllers_on_port(event.port)
        channel, number, value = str(event.channel), str(event.number), str(event.value)
        if event.kind in (CC, BEND):
            for key, level in live_values.value_keys_for_event(on_port, channel, event_type, number, value):
                if (view := self.views.get(key[0])) is not None:
                    view.set_value(key, level)
        if event.kind == CC:
            for key in jog_mod.jog_cell_keys_for_event(channel, event_type, number):
                view = self.views.get(key[0]) if key[0] in on_port else None
                if view is not None and (delta := jog_mod.decode_jog_delta_for_key(key, value)):
                    view.spin_jog(key, delta)
        if event.kind != NOTE:
            return
        hits = catalog.on_channel_heard(channel, catalog.hits_heard_on(event.port, catalog.lookup(channel, event_type, number)))
        for hit in hits:
            if (view := self.views.get(hit.controller)) is not None:
                view.flash_key(layout_mod.presentation_key_for_hit(hit))

    def track_at(self, position: float) -> str:
        current = ""
        for play in self._tracks:
            if play.t - self.replay.start_t > position:
                break
            current = f"{play.artist} – {play.title}" if play.artist else play.title
        return current

    def _refresh_labels(self) -> None:
        self.time_label.setText(f"{clock_text(self.replay.position)} / {clock_text(self.replay.duration_s)}")
        if not self.timeline.isSliderDown():
            self.timeline.setValue(int(self.replay.position))
        track = self.track_at(self.replay.position)
        self.track_label.setText(self.tr("Playing: {track}").format(track=track) if track else "")
        self.track_label.setVisible(bool(track))

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)
