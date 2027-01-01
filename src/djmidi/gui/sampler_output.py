"""The sound card side of pad samples (`djmidi.sampler`).

`SamplerOutput` owns a `Sampler` and a 10 ms timer that fills the chosen
audio output while something plays. The device is opened on the first press
(never at start-up, so building the app and every test touches no sound
card) and closed again after `IDLE_CLOSE_MS` of silence. A device that
cannot open turns into a plain sentence the caller can show, never a crash.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from PySide6.QtCore import QCoreApplication, QObject, QTimer

from djmidi import sampler as sampler_module
from djmidi.pad_latency import FAST_POLL_MS, Delay
from djmidi.sampler import PadSound, Sampler, SoundError

_LOGGER = logging.getLogger(__name__)

IDLE_CLOSE_MS = 30_000  # kept open through a set's pauses: opening the card costs 10-40 ms on a press
QUEUE_FRAMES = 1440  # 30 ms queued ahead: short enough to feel instant on a pad
PUMP_MS = 10


class SamplerOutput(QObject):
    def __init__(self, backend_factory: Callable[[], object] | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.sampler = Sampler()
        self.device = ""  # "" = the computer's default output
        self.first_channel = 0  # its outputs first_channel+1 and +2: a DJ mixer's channel (0 = outputs 1-2)
        self._width = 2  # the outputs the device was opened with
        self._backend_factory = backend_factory
        self._backend = None
        self._output = None
        self._idle_since: float | None = None
        self._timer = QTimer(self, interval=PUMP_MS, timeout=self._pump)

    # -- devices -------------------------------------------------------------
    def backend(self):
        if self._backend is None:
            if self._backend_factory is not None:
                self._backend = self._backend_factory()
            else:
                from djmidi.gui.remote_mix_audio import QtAudioBackend

                self._backend = QtAudioBackend()
        return self._backend

    def outputs(self) -> list[str]:
        try:
            return list(self.backend().outputs())
        except Exception:  # noqa: BLE001 - no sound system: an empty list says so
            return []

    def set_device(self, name: str, first_channel: int = 0) -> None:
        if (name, first_channel) != (self.device, self.first_channel):
            self.device, self.first_channel = name, first_channel
            self._close()

    def output_channels(self, name: str) -> int:
        """How many outputs the device has (2 when the sound system can't tell)."""
        count = getattr(self.backend(), "output_channels", None)
        try:
            return int(count(name)) if count is not None else 2
        except Exception:  # noqa: BLE001 - a device that went away: one stereo pair
            return 2

    def _open(self) -> str | None:
        """Open the chosen output; ``None`` when it works, else why not (a sentence)."""
        if self._output is not None:
            return None
        backend = self.backend()
        unavailable = getattr(backend, "unavailable", None)
        if unavailable:
            return QCoreApplication.translate("SamplerOutput", "This computer has no sound output for the app.")
        try:
            self._width = self.output_channels(self.device)
            if self._width > 2:  # every output of a DJ mixer's card: pads can play on different channels
                self._output = backend.open_output(self.device, channels=self._width)
            else:
                self._width = 2
                self._output = backend.open_output(self.device)
        except Exception as error:  # noqa: BLE001 - shown, not raised
            _LOGGER.warning("Pad sounds: cannot open %r: %s", self.device or "default output", error)
            return str(error)
        return None

    def _close(self) -> None:
        self._timer.stop()
        if self._output is not None:
            try:
                self._output.close()
            except Exception as error:  # noqa: BLE001 - closing a device that went away
                _LOGGER.debug("Pad sounds: closing the output failed: %s", error)
            self._output = None

    # -- playing ---------------------------------------------------------------
    def _start(self) -> str | None:
        problem = self._open()
        if problem is None:
            self._idle_since = None
            if not self._timer.isActive():
                self._timer.start()
            self._pump()  # the first block goes now, not at the next tick
        return problem

    def press(self, key: object, sound: PadSound) -> str | None:
        """A pad press: the sentence that says why nothing plays, or ``None``."""
        try:
            started = self.sampler.press(key, sound)
        except SoundError as error:
            return str(error)
        return self._start() if started else None

    def release(self, key: object, sound: PadSound) -> None:
        self.sampler.release(key, sound)

    def stop_all(self) -> None:
        """Every pad quiet, the echo's repeats too, and the loop (kept: Play brings it back)."""
        self.sampler.stop()
        self.sampler.echo.clear()
        self.sampler.looper.stop()

    # -- the looper (djmidi.audio_looper) -----------------------------------------
    @property
    def looper(self):
        return self.sampler.looper

    def wake(self) -> str | None:
        """The looper has something to do (wait for the bar, record, play): the output runs."""
        return self._start() if self.sampler.looper.active() else None

    def play_test(self) -> str | None:
        """The beep of the Preferences test button on the chosen output."""
        self.sampler.play_array("test", sampler_module.test_beep())
        return self._start()

    def measure_delay(self, poll_ms: float = FAST_POLL_MS) -> Delay | str:
        """Open the output afresh and time it, with a short beep: the `Delay` of what the app adds to a
        press (card opening, first block taken), else the sentence that says why it cannot."""
        self._close()
        started = time.perf_counter()
        problem = self._open()
        if problem is not None:
            return problem
        opened = time.perf_counter()
        beep = sampler_module.test_beep(0.25)
        self._output.write(beep[:1200])
        consumed = getattr(self._output, "consumed", None)
        waited = opened
        if consumed is not None:
            while not consumed() and time.perf_counter() - opened < 1.0:
                QCoreApplication.processEvents()
            waited = time.perf_counter()
        self._close()
        return Delay(poll_ms, (opened - started) * 1000, (waited - opened) * 1000)

    def is_open(self) -> bool:
        return self._output is not None

    def _pump(self) -> None:
        if self._output is None:
            self._timer.stop()
            return
        if not self.sampler.playing():
            now = time.monotonic()
            self._idle_since = self._idle_since or now
            if (now - self._idle_since) * 1000 >= IDLE_CLOSE_MS:
                self._close()
            return
        self._idle_since = None
        frames = min(self._output.free_frames(), max(0, QUEUE_FRAMES - self._output.queued_frames()))
        if frames > 0:
            self._output.write(self.sampler.render(frames, self._width, self.first_channel))

    def close(self) -> None:
        self.sampler.stop()
        self._close()
