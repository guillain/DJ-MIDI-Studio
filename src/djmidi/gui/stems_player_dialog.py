"""Stems player: a split track's four parts played here, one big button per part to mute it or bring it back.

The parts play on the pad sounds' output (Preferences → Sound), so they reach the same card, or the DJ mixer
channel chosen there. A part is toggled by a click, by the keys 1 to 4, or by a controller button learned with
its Learn button (kept in the app's settings: the same button toggles the same part for every track).
Space plays or pauses. Controller presses come from the Live Monitor (the main window starts it)."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from djmidi import stems_player
from djmidi.gui import help_texts, theme
from djmidi.gui.help_button import help_button
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible
from djmidi.library import stems
from djmidi.stems_player import StemMixer, Trigger

_LOGGER = logging.getLogger(__name__)

PUMP_MS = 10
QUEUE_FRAMES = 2400  # 50 ms ahead: a mute is heard at once, the sound never runs dry
TRIGGERS_KEY = "stems_player/triggers"
PART_COLOURS = {"vocals": "#e0457b", "drums": "#f0a020", "bass": "#3a8ee6", "other": "#3cb371"}

Loader = Callable[[stems.StemSet], StemMixer]


class StemsPlayerDialog(QDialog):
    loaded = Signal()
    """A track's parts are decoded and ready (tests wait on it)."""

    def __init__(
        self,
        sets: list[stems.StemSet],
        parent=None,
        *,
        current: str = "",
        backend_factory: Callable[[], object] | None = None,
        device: str = "",
        first_channel: int = 0,
        loader: Loader | None = None,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Stems player"))
        self.sets = list(sets)
        self.mixer: StemMixer | None = None
        self._loader = loader or stems_player.load_mixer
        self._backend_factory = backend_factory
        self._backend = None
        self._output = None
        self._width = 2
        self.device, self.first_channel = device, first_channel
        self._settings = settings or QSettings()
        self.triggers: list[Trigger | None] = self._read_triggers()
        self.learning: int | None = None
        self._pending: tuple[int, StemMixer | Exception] | None = None
        self._load_lock = threading.Lock()
        self._load_serial = 0
        fit_to_screen(self, 720, 460)

        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        self.track_combo = QComboBox()
        for stem_set in self.sets:
            self.track_combo.addItem(Path(stem_set.source).stem, stem_set.source)
        self.track_combo.setToolTip(self.tr("The split tracks of your Stems folder, newest first."))
        header.addWidget(QLabel(self.tr("Track:")))
        header.addWidget(self.track_combo, 1)
        header.addWidget(help_button(self, *help_texts.STEMS), 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        grid = QGridLayout()
        self.part_buttons: list[QPushButton] = []
        self.learn_buttons: list[QPushButton] = []
        for column, name in enumerate(stems.STEMS):
            button = QPushButton(QCoreApplication.translate("Stems", stems.LABELS[name]))
            button.setCheckable(True)
            button.setChecked(True)
            button.setMinimumHeight(96)
            button.setToolTip(self.tr("Mutes this part, or brings it back (key {key}).").format(key=column + 1))
            button.clicked.connect(lambda _checked=False, index=column: self.toggle(index))
            learn = QPushButton()
            learn.setToolTip(self.tr("Press it, then a button of your controller: that button toggles this part."))
            learn.clicked.connect(lambda _checked=False, index=column: self.learn(index))
            grid.addWidget(button, 0, column)
            grid.addWidget(learn, 1, column)
            self.part_buttons.append(button)
            self.learn_buttons.append(learn)
            key = QShortcut(QKeySequence(str(column + 1)), self)
            key.activated.connect(lambda index=column: self.toggle(index))
        layout.addLayout(grid, 1)

        transport = QHBoxLayout()
        self.play_button = QPushButton(self.tr("Play"))
        self.play_button.setDefault(True)
        self.play_button.setToolTip(self.tr("Plays or pauses the four parts together (Space)."))
        self.play_button.clicked.connect(self.toggle_play)
        space = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        space.activated.connect(self.toggle_play)
        self.restart_button = QPushButton(self.tr("Back to start"))
        self.restart_button.setToolTip(self.tr("Goes back to the beginning of the track."))
        self.restart_button.clicked.connect(lambda: self.seek(0.0))
        self.timeline = QSlider(Qt.Orientation.Horizontal)
        self.timeline.setToolTip(self.tr("Drag to move in the track."))
        self.timeline.sliderMoved.connect(lambda value: self.seek(value / 10))
        self.time_label = QLabel("0:00 / 0:00")
        transport.addWidget(self.play_button)
        transport.addWidget(self.restart_button)
        transport.addWidget(self.timeline, 1)
        transport.addWidget(self.time_label)
        layout.addLayout(transport)

        self._timer = QTimer(self, interval=PUMP_MS, timeout=self._pump)
        self._load_timer = QTimer(self, interval=50, timeout=self._take_loaded)
        self.track_combo.currentIndexChanged.connect(self._on_track_changed)
        theme.signals.themeChanged.connect(self._restyle)
        self._restyle()
        self._update_learn_buttons()
        index = max(0, self.track_combo.findData(current)) if current else 0
        self.track_combo.setCurrentIndex(index)
        if self.sets:
            self._on_track_changed(index)
        else:
            self.status.setText(self.tr("No split track yet: use Split into stems… in Music → Tracks."))
        self._update_transport()
        keep_wrapped_text_visible(self)

    # -- tracks ---------------------------------------------------------------------------------

    def _on_track_changed(self, index: int) -> None:
        if not 0 <= index < len(self.sets):
            return
        self.pause()
        self.mixer = None
        self._update_transport()
        self.status.setText(self.tr("Loading the parts…"))
        self._load_serial += 1
        serial, stem_set = self._load_serial, self.sets[index]

        def load() -> None:
            try:
                result: StemMixer | Exception = self._loader(stem_set)
            except Exception as error:  # noqa: BLE001 - shown in the window
                result = error
            with self._load_lock:
                self._pending = (serial, result)

        threading.Thread(target=load, name="stems-load", daemon=True).start()
        self._load_timer.start()

    def _take_loaded(self) -> None:
        with self._load_lock:
            pending, self._pending = self._pending, None
        if pending is None:
            return
        serial, result = pending
        if serial != self._load_serial:
            return  # another track was chosen meanwhile
        self._load_timer.stop()
        if isinstance(result, Exception):
            self.status.setText(self.tr("These parts can't be read: {reason}").format(reason=result))
            return
        self.mixer = result
        for index, name in enumerate(stems.STEMS):
            self.part_buttons[index].setChecked(result.on(name))
        self.timeline.setRange(0, int(result.duration_s * 10))
        self.status.setText(
            self.tr("Click a part, press 1 to 4 or a learned controller button to mute it or bring it back.")
        )
        self._update_transport()
        self.loaded.emit()

    def wait_loaded(self, timeout_ms: int = 5000) -> None:
        """Tests: until the parts are decoded."""
        from PySide6.QtCore import QCoreApplication, QElapsedTimer

        clock = QElapsedTimer()
        clock.start()
        while self.mixer is None and clock.elapsed() < timeout_ms:
            QCoreApplication.processEvents()
            self._take_loaded()

    # -- parts ----------------------------------------------------------------------------------

    def toggle(self, index: int) -> None:
        if self.mixer is None:
            self.part_buttons[index].setChecked(True)
            return
        on = self.mixer.toggle(stems.STEMS[index])
        self.part_buttons[index].setChecked(on)

    def learn(self, index: int) -> None:
        self.learning = None if self.learning == index else index
        self._update_learn_buttons()

    def handle_event(self, event: object) -> None:
        """A controller message (Live Monitor): learns it, or toggles the part it was learned for."""
        trigger = stems_player.trigger_of(event)
        if trigger is None or not stems_player.is_press(event):
            return
        if self.learning is not None:
            self.triggers = [None if known == trigger else known for known in self.triggers]
            self.triggers[self.learning] = trigger
            self.learning = None
            self._save_triggers()
            self._update_learn_buttons()
            return
        if trigger in self.triggers:
            self.toggle(self.triggers.index(trigger))

    def _update_learn_buttons(self) -> None:
        for index, button in enumerate(self.learn_buttons):
            if self.learning == index:
                button.setText(self.tr("Press a controller button…"))
            elif self.triggers[index] is not None:
                button.setText(self.tr("Learned: {trigger}").format(trigger=self.triggers[index].text()))
            else:
                button.setText(self.tr("Learn"))

    def _read_triggers(self) -> list[Trigger | None]:
        try:
            values = json.loads(str(self._settings.value(TRIGGERS_KEY, "[]")))
        except ValueError:
            values = []
        found = [Trigger.from_json(value) for value in values] if isinstance(values, list) else []
        return (found + [None] * len(stems.STEMS))[: len(stems.STEMS)]

    def _save_triggers(self) -> None:
        values = [trigger.to_json() if trigger else None for trigger in self.triggers]
        self._settings.setValue(TRIGGERS_KEY, json.dumps(values))

    # -- transport ------------------------------------------------------------------------------

    def toggle_play(self) -> None:
        if self.mixer is not None and self.mixer.playing:
            self.pause()
        else:
            self.play()

    def play(self) -> None:
        if self.mixer is None:
            return
        problem = self._open()
        if problem:
            self.status.setText(self.tr("The sound output can't open: {reason}").format(reason=problem))
            return
        self.mixer.play()
        self._timer.start()
        self._pump()
        self._update_transport()

    def pause(self) -> None:
        if self.mixer is not None:
            self.mixer.pause()
        self._update_transport()

    def seek(self, seconds: float) -> None:
        if self.mixer is not None:
            self.mixer.seek(seconds)
            self._update_transport()

    def _update_transport(self) -> None:
        mixer = self.mixer
        playing = mixer is not None and mixer.playing
        self.play_button.setText(self.tr("Pause") if playing else self.tr("Play"))
        for widget in (self.play_button, self.restart_button, self.timeline, *self.part_buttons):
            widget.setEnabled(mixer is not None)
        if mixer is not None:
            if not self.timeline.isSliderDown():
                self.timeline.setValue(int(mixer.position_s * 10))
            self.time_label.setText(
                f"{stems_player.clock_text(mixer.position_s)} / {stems_player.clock_text(mixer.duration_s)}"
            )

    # -- sound card -----------------------------------------------------------------------------

    def _backend_(self):
        if self._backend is None:
            if self._backend_factory is not None:
                self._backend = self._backend_factory()
            else:
                from djmidi.gui.remote_mix_audio import QtAudioBackend

                self._backend = QtAudioBackend()
        return self._backend

    def _open(self) -> str | None:
        if self._output is not None:
            return None
        backend = self._backend_()
        if getattr(backend, "unavailable", None):
            return self.tr("This computer has no sound output for the app.")
        try:
            count = getattr(backend, "output_channels", None)
            self._width = int(count(self.device)) if count is not None else 2
            if self._width > 2:
                self._output = backend.open_output(self.device, channels=self._width)
            else:
                self._width = 2
                self._output = backend.open_output(self.device)
        except Exception as error:  # noqa: BLE001 - shown, not raised
            _LOGGER.warning("Stems player: cannot open %r: %s", self.device or "default output", error)
            return str(error)
        return None

    def _pump(self) -> None:
        mixer, output = self.mixer, self._output
        if mixer is None or output is None:
            self._timer.stop()
            return
        frames = min(output.free_frames(), max(0, QUEUE_FRAMES - output.queued_frames()))
        if frames > 0:
            block = mixer.render(frames)
            if self._width > 2:
                import numpy as np

                wide = np.zeros((frames, self._width), dtype=np.float32)
                first = self.first_channel if self.first_channel + 2 <= self._width else 0
                wide[:, first : first + 2] = block
                block = wide
            output.write(block)
        if not mixer.playing:
            self._timer.stop()
        self._update_transport()

    def _close_output(self) -> None:
        self._timer.stop()
        if self._output is not None:
            try:
                self._output.close()
            except Exception as error:  # noqa: BLE001 - a device that went away
                _LOGGER.debug("Stems player: closing the output failed: %s", error)
            self._output = None

    def closeEvent(self, event) -> None:
        self.pause()
        self._close_output()
        self._load_timer.stop()
        super().closeEvent(event)

    # -- look -----------------------------------------------------------------------------------

    def _restyle(self) -> None:
        colours = theme.colors()
        for index, name in enumerate(stems.STEMS):
            colour = PART_COLOURS[name]
            self.part_buttons[index].setStyleSheet(
                f"QPushButton {{ font-size: 20px; font-weight: 600; border-radius: 14px; "
                f"border: 2px solid {colour}; color: {colours['button_text']}; background: {colours['button_bg']}; }}"
                f"QPushButton:checked {{ background: {colour}; color: white; }}"
                f"QPushButton:disabled {{ color: {colours['disabled_text']}; border-color: {colours['disabled_border']}; }}"
            )
