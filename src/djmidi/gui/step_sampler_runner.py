"""Plays the pad matrices set as samplers (`djmidi.step_sampler`): keeps time, plays each step's sounds on
the pad sounds' output and runs the light along the real pads.

Time: the app's tempo when it has one (`tempo()`: the MIDI Clock master — Ableton Link, the sound, taps or
the tempo set in the MIDI Clock panel), else its own tempo (`own`, set in the Designer), started on the
1 when Play is pressed. A 5 ms timer reads the beat; a step plays when the beat reaches it.

Lights: only the LEDs that changed are sent, through one port held open per controller while a sampler
runs (opening a port per message was too slow for a light that runs).
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from contextlib import ExitStack

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from djmidi import audio_looper, step_sampler
from djmidi.atelier import surface as model
from djmidi.atelier.features import Feature, feature_for_message
from djmidi.tempo_source import SetTempoSource

_LOGGER = logging.getLogger(__name__)

TICK_MS = 5
# A sound pressed now is heard once the output's queue ahead of it has played (gui.sampler_output: 30 ms): the
# steps' sounds and the looper go that much ahead of the beat so they land on it; the lights stay on the beat.
LOOKAHEAD_S = 1440 / 48_000
LOOP_LIGHT_MS = 125  # the looper's button: fast enough for its blinking (4 a second)

Key = tuple[str, str]  # (surface name, matrix id)


class StepSamplerRunner(QObject):
    stepped = Signal(str, str, int)  # surface, matrix, step (-1: stopped)
    runningChanged = Signal()
    patternSwitched = Signal(str, str, int)  # surface, matrix, pattern: a queued pattern began its pass
    loopChanged = Signal()  # the DJ pressed a looper button (its state also moves by itself: poll it)

    def __init__(
        self,
        output,
        lighter,
        load: Callable[[], list[model.Surface]] = list,
        tempo: Callable[[], tuple[float, float] | None] = lambda: None,
        now: Callable[[], float] = time.monotonic,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.output = output  # gui.sampler_output.SamplerOutput
        self.lighter = lighter  # gui.pad_light.PadLighter
        self._load = load
        self.tempo = tempo  # (tempo, beat) of the app's master, None without one
        self._now = now
        self.own = SetTempoSource(now=now)
        self.problem = ""  # why the last step was not heard ("" = fine)
        self.lookahead = LOOKAHEAD_S  # seconds the sounds go ahead of the beat (the output's queue)
        self._light_steps: dict[Key, int] = {}  # the step each running sampler's light is on (on the beat)
        self._players: dict[Key, step_sampler.StepPlayer] = {}
        self._recording: set[Key] = set()  # samplers whose pads record hits on the steps (live loops)
        self._boards: dict[str, step_sampler.LightBoard] = {}  # controller -> LEDs sent
        self._held = ExitStack()
        self._senders: dict[str, Callable[..., None] | None] = {}
        self._timer = QTimer(self, interval=TICK_MS, timeout=self._tick)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._loop_buttons: list[tuple[model.Surface, model.SurfaceControl]] = []  # each sampler's Loop with
        self._loop_timer = QTimer(self, interval=LOOP_LIGHT_MS, timeout=self._loop_tick)

    # -- time ------------------------------------------------------------------
    def beat(self) -> tuple[float, float, bool]:
        """(tempo, beat, following the app's master)."""
        try:
            master = self.tempo()
        except Exception:  # noqa: BLE001 - a source gone away: our own tempo goes on
            master = None
        if master is not None and master[0] > 0:
            return master[0], master[1], True
        state = self.own.state_at(self._now())
        return state.tempo, state.beat, False

    def sound_beat(self) -> tuple[float, float]:
        """(tempo, beat) for what is heard: the beat `lookahead` from now, so a sound pressed now lands on it."""
        tempo, beat, _following = self.beat()
        return tempo, beat + self.lookahead * tempo / 60.0

    def set_tempo(self, tempo: float) -> None:
        self.own.set_tempo(tempo)

    # -- running ---------------------------------------------------------------
    def running(self, surface: str | None = None, panel: str | None = None) -> bool:
        if surface is None:
            return bool(self._players)
        return (surface, panel or "") in self._players

    def running_keys(self) -> list[Key]:
        return list(self._players)

    def start(self, surface: model.Surface, panel_id: str) -> bool:
        panel = surface.panel(panel_id)
        if panel.sampler is None or not surface.name:
            return False
        if not self._players:
            if self.tempo() is None:
                self.own.restart_bar()  # our own time: Play is the 1
            self._timer.start()
        self._players[(surface.name, panel_id)] = step_sampler.StepPlayer(surface, panel)
        self.runningChanged.emit()
        self._tick()
        return True

    def recording(self, surface: str, panel_id: str) -> bool:
        return (surface, panel_id) in self._recording

    def set_recording(self, surface: str, panel_id: str, on: bool) -> None:
        """● Rec: while it runs, a pad played sounds at once and goes on the nearest step (each pass adds)."""
        (self._recording.add if on else self._recording.discard)((surface, panel_id))
        self.runningChanged.emit()

    def record(self, surface: str, panel_id: str, column: int, row: int) -> tuple[int, int] | None:
        """A pad played while recording: its sound now; the cell to switch on, None when it isn't recording."""
        player = self._players.get((surface, panel_id))
        if player is None or (surface, panel_id) not in self._recording:
            return None
        _tempo, beat, _following = self.beat()
        target, hit = player.record(beat, column, row)
        if hit is not None:
            self.problem = self.output.press(hit.key, hit.sound) or ""
        return target

    def stop(self, surface: str, panel_id: str) -> None:
        self._recording.discard((surface, panel_id))
        player = self._players.pop((surface, panel_id), None)
        self._light_steps.pop((surface, panel_id), None)
        if player is None:
            return
        self.stepped.emit(surface, panel_id, -1)
        self._light(player.surface, player.panel, None)
        if not self._players:
            self._timer.stop()
            self._release_ports()
        self.runningChanged.emit()

    def toggle(self, surface: model.Surface, panel_id: str) -> bool:
        """Start it, or stop it when it runs; True when it runs now."""
        if self.running(surface.name, panel_id):
            self.stop(surface.name, panel_id)
            return False
        return self.start(surface, panel_id)

    def stop_all(self) -> None:
        for surface, panel in list(self._players):
            self.stop(surface, panel)

    def queue_pattern(self, surface: str, panel_id: str, index: int) -> bool:
        """While it runs, pattern `index` plays from the next pass (so it stays in time); False when it is
        stopped (switch it at once). Asking for the playing pattern cancels a queued one."""
        player = self._players.get((surface, panel_id))
        if player is None:
            return False
        grid = player.panel.sampler
        player.queued = None if grid is not None and grid.pattern == index else index
        self.runningChanged.emit()
        return True

    def set_roll(self, surface: str, panel_id: str, on: bool) -> bool:
        """A roll held (on) or let go; False when that sampler isn't running (nothing to roll)."""
        player = self._players.get((surface, panel_id))
        if player is None:
            return False
        if on:
            player.start_roll()
        else:
            player.end_roll()
        self.runningChanged.emit()
        return True

    def rolling(self, surface: str, panel_id: str) -> bool:
        player = self._players.get((surface, panel_id))
        return player is not None and player.rolling is not None

    def queued_pattern(self, surface: str, panel_id: str) -> int | None:
        player = self._players.get((surface, panel_id))
        return player.queued if player is not None else None

    def song_link(self, surface: str, panel_id: str) -> int:
        """Where its song is (0 = the first pass) while it plays one."""
        player = self._players.get((surface, panel_id))
        return player.link if player is not None else 0

    def step_of(self, surface: str, panel_id: str) -> int | None:
        """The step the light is on (on the beat; its sounds went a little ahead)."""
        return self._light_steps.get((surface, panel_id))

    def reload(self, relight_all: bool = False) -> None:
        """The surfaces changed on disk (a step switched, a sound dropped): the running ones go on with them,
        a matrix no longer a sampler stops; every sampler's pads show their steps (only the LEDs that changed,
        unless `relight_all`: another lighting went over the pads)."""
        surfaces = self._load()
        by_key = {(s.name, p.id): (s, p) for s, p in step_sampler.sampler_panels(surfaces)}
        for key in list(self._players):
            if key not in by_key:
                self._players.pop(key)
                self._light_steps.pop(key, None)
                self._recording.discard(key)
                self.stepped.emit(key[0], key[1], -1)
        for key, player in self._players.items():
            player.rebind(*by_key[key])
        if not self._players:
            self._timer.stop()
            self._release_ports()
        self.runningChanged.emit()
        if relight_all:
            for board in self._boards.values():
                board.forget()
        for (surface, panel) in by_key.values():
            self._light(surface, panel, self._light_steps.get((surface.name, panel.id)))
        self._loop_buttons = step_sampler.loop_buttons(surfaces)
        self._loop_tick()

    def _loop_tick(self) -> None:
        """The looper's timer: the loop kept in time with the clock, its button lit. It runs while the looper
        has something going or a sampler has a looper's button."""
        looper = getattr(self.output, "looper", None)
        if looper is not None and looper.active() and self.keeps_time():
            tempo, beat = self.sound_beat()
            looper.follow(tempo)  # a tempo change: the loop speeds up or slows down with it
            looper.sync(beat)
        self._light_loop_buttons()
        if self._loop_buttons or (looper is not None and looper.active()):
            if not self._loop_timer.isActive():
                self._loop_timer.start()
        else:
            self._loop_timer.stop()

    def _light_loop_buttons(self) -> None:
        """Each looper's button shows where the looper is (`step_sampler.loop_light`); only changes are sent."""
        looper = getattr(self.output, "looper", None)
        if looper is None:
            return
        from djmidi.gui.colour_names import LIT

        seconds = self._now()
        for surface, control in self._loop_buttons:
            if not surface.controller:
                continue
            light = step_sampler.loop_light(control, looper.state, seconds, self._feature(surface))
            if light is None:
                continue
            board = self._boards.setdefault(surface.controller, step_sampler.LightBoard())
            for change in board.changes([light]):
                shown = change.colour or (LIT if change.value != change.feature.led.off_value else None)
                # a port held open only while a sampler runs (its light runs too); else sent the usual way
                send = self._sender(surface.controller) if self._players else None
                self.lighter.light(change.feature, change.value, shown, send=send)

    def _tick(self) -> None:
        if not self._players:
            self._timer.stop()
            return
        tempo, beat, _following = self.beat()
        ahead = beat + self.lookahead * tempo / 60.0
        for key, player in list(self._players.items()):
            for hit in player.advance(ahead) or []:  # the sounds: ahead of the beat by the output's queue
                problem = self.output.press(hit.key, hit.sound)
                if problem:
                    self.problem = problem
            if player.switched is not None:  # its queued pattern began: saved by the Designer
                switched, player.switched = player.switched, None
                self.patternSwitched.emit(key[0], key[1], switched)
            panel = player.panel
            step = player.shown(step_sampler.step_at(
                beat, step_sampler.step_count(panel), step_sampler.per_beat(panel), step_sampler.swing(panel)
            ))
            if self._light_steps.get(key) != step:  # the light: on the beat, as it is seen at once
                self._light_steps[key] = step
                self._light(player.surface, panel, step)
                self.stepped.emit(key[0], key[1], step)

    # -- the looper (audio_looper: what plays, recorded and looped) ---------------
    def loop_bars(self, surface: model.Surface | None = None, panel_id: str = "") -> int:
        """The loop's length in bars: the sampler's own choice, else one run of it (whole bars)."""
        panel = next((p for p in surface.panels if p.id == panel_id), None) if surface is not None else None
        if panel is not None and panel.sampler is not None:
            return panel.sampler.loop_bars or audio_looper.bars_of_run(step_sampler.bars(panel))
        return 1

    def keeps_time(self) -> bool:
        """Something the DJ hears keeps time: a sampler runs, or the MIDI Clock has a master."""
        return bool(self._players) or self.beat()[2]

    def _loop_timing(self, bars: int) -> tuple[int, int, float, float | None]:
        """(length, wait, tempo, anchor): `bars` in frames at the tempo now, starting on the next bar when
        something keeps time (its beat there = the anchor), else at once (no anchor)."""
        tempo, beat = self.sound_beat()  # what the loop records is heard that much later
        if not self.keeps_time():
            return audio_looper.frames_for(bars, tempo), 0, tempo, None
        wait = audio_looper.frames_to_bar(beat, tempo)
        bar = audio_looper.BEATS_PER_BAR
        anchor = float(round(beat / bar) * bar) if wait == 0 else float(math.ceil(beat / bar) * bar)
        return audio_looper.frames_for(bars, tempo), wait, tempo, anchor

    def record_loop(self, bars: int) -> str:
        """● Record a new loop of `bars` bars (the old one goes); the looper's state."""
        length, wait, tempo, anchor = self._loop_timing(bars)
        self.output.looper.record(length, wait, tempo, bars, anchor)
        self._wake_looper()
        return self.output.looper.state

    def loop_press(self, bars: int) -> str:
        """The looper's button: record when empty, a layer while it plays, end the layer, play when stopped."""
        length, wait, tempo, anchor = self._loop_timing(bars)
        state = self.output.looper.press(length, wait, tempo, bars, anchor)
        self._wake_looper()
        return state

    def loop_layer(self) -> bool:
        started = self.output.looper.layer()
        self._wake_looper()
        return started

    def loop_play(self) -> bool:
        played = self.output.looper.play()
        self._wake_looper()
        return played

    def _wake_looper(self) -> None:
        self._loop_tick()  # the button answers the press at once, not at the next blink
        problem = self.output.wake()
        if problem:
            self.problem = problem
        self.loopChanged.emit()

    # -- what a press does -----------------------------------------------------
    def audition(self, surface: model.Surface, panel: model.Panel, column: int, row: int) -> None:
        """A step switched on while its sampler is stopped: its sound plays once, so the DJ hears the lane."""
        hit = step_sampler.StepPlayer(surface, panel).lane_hit(column, row)
        if hit is not None:
            self.problem = self.output.press(hit.key, hit.sound) or ""

    # -- lights ----------------------------------------------------------------
    def _feature(self, surface: model.Surface) -> Callable[[model.SurfaceControl], Feature | None]:
        def find(control: model.SurfaceControl) -> Feature | None:
            if not surface.controller:
                return None
            return feature_for_message(surface.controller, *control.message())

        return find

    def _sender(self, controller: str):
        if controller not in self._senders:
            sender = None
            port = self.lighter.port_for(controller) if self._players else None
            if port:
                from djmidi import midi_io

                try:
                    sender = self._held.enter_context(midi_io.open_midi_output(port))
                except Exception:
                    _LOGGER.info("Sampler: cannot hold %r open", port, exc_info=True)
            self._senders[controller] = sender
        return self._senders[controller]

    def _release_ports(self) -> None:
        self._held.close()
        self._held = ExitStack()
        self._senders.clear()

    def _light(self, surface: model.Surface, panel: model.Panel, step: int | None) -> None:
        if not surface.controller:
            return
        from djmidi.gui.colour_names import LIT

        board = self._boards.setdefault(surface.controller, step_sampler.LightBoard())
        lights = step_sampler.step_lights(surface, panel, step, self._feature(surface))
        sender = self._sender(surface.controller)
        for light in board.changes(lights):
            shown = light.colour or (LIT if light.value != light.feature.led.off_value else None)
            self.lighter.light(light.feature, light.value, shown, send=sender)

    def close(self) -> None:
        self._timer.stop()
        self._loop_timer.stop()
        self._players.clear()
        self._light_steps.clear()
        self._release_ports()
