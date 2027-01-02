"""MainWindow, part: Live MIDI from the Live Monitor: batching redraws, routing each event to the layouts, emulators, captures, MIDI Learn and macro triggers, and output-direction LED feedback.

A mixin of `djmidi.gui.main_window.MainWindow` (issue #429); its strings keep the
"MainWindow" translation context."""

from __future__ import annotations

import time

from PySide6.QtCore import QCoreApplication, QTimer

from djmidi import (
    catalog,
)
from djmidi.gui import jog as jog_mod
from djmidi.gui import layout as layout_mod
from djmidi.gui import live_values
from djmidi.gui.geometry import (
    CONTROL_GEOMETRY,
    resolve_geometry_label,
)
from djmidi.midi_io import PITCH_BEND, MidiEvent


class LiveMidiMixin:
    def _begin_live_batch(self) -> None:
        """One Live Monitor read starts: the drawings that follow live MIDI
        only record changes until it ends, then redraw once. Without this, a
        burst (a jog turned, LED feedback) redrew every view per event and
        froze the window."""
        self._end_live_batch()
        self._live_batch_views = [
            self.layout_view, self.deck_layout_view, self.controller_layout_view, *self._emulator_views()
        ]
        for view in self._live_batch_views:
            view.begin_batch()

    def _end_live_batch(self) -> None:
        views, self._live_batch_views = self._live_batch_views, []
        for view in views:
            try:
                view.end_batch()
            except RuntimeError:  # an emulator closed during the batch
                continue

    def _ensure_learn_listening(self) -> bool:
        """MIDI Learn listens through the Live Monitor: start it on every
        input if it isn't running yet, and report whether anything is open."""
        self.live_monitor_view.ensure_monitoring_started()
        return self.live_monitor_view.is_running

    def _pad_sound_map_now(self):
        """The pads that carry a sound, read from the Designer's surfaces when they changed."""
        from djmidi import pad_sounds

        if self._pad_sound_map is None:
            self._pad_sound_map = pad_sounds.build(
                str(self.surface_designer.directory()), scene=self.preferences.active_sync_scene
            )
            if self._pad_sound_map:
                self.sampler_output.sampler.preload(self._pad_sound_map.sounds())
            self.live_monitor_view.set_fast_poll(bool(self._pad_sound_map))  # a press waits less to be heard
        return self._pad_sound_map

    def light_sound_pads(self, controllers: set[str] | None = None) -> int:
        """Light the real pads that carry a sound (and put out the ones whose sound was removed), so
        a controller used without DJ software still shows which pads play. ``controllers`` limits it
        to those just plugged in. Returns how many pads were lit."""
        if self.automations_paused:
            return 0  # clean test mode
        from djmidi.gui.colour_names import light_colour

        lights = [
            light
            for light in self._pad_sound_map_now().lights()
            if controllers is None or light.feature.controller in controllers
        ]
        ids = {light.feature.id for light in lights}
        for light in lights:
            self.pad_lighter.light(light.feature, light.value, light_colour(light.colour or None))
        for feature_id, feature in list(self._lit_sound_pads.items()):
            if feature_id not in ids and (controllers is None or feature.controller in controllers):
                self.pad_lighter.light(feature, feature.led.off_value, None)
                del self._lit_sound_pads[feature_id]
        self._lit_sound_pads.update({light.feature.id: light.feature for light in lights})
        self._light_rings(controllers)
        self.step_sampler.reload(relight_all=True)  # the samplers' pads show their steps (the lines above may have put them out)
        return len(lights)

    def _step_presses_now(self):
        """The pads of the matrices played as samplers, and their start/stop buttons."""
        from djmidi import step_sampler
        from djmidi.atelier import surface as surface_model

        if self._step_press_map is None:
            self._step_press_map = step_sampler.StepPressMap(surface_model.load_all(self.surface_designer.directory()))
        return self._step_press_map

    def _press_samplers(self, event: MidiEvent, controller: str | None) -> bool:
        """A press on a sampler's pad switches its step (heard once when the sampler is stopped); a press on
        its start/stop button starts or stops it, on its looper's button works the looper. True when the event
        was a sampler's."""
        from djmidi import pad_sounds

        presses = self._step_presses_now()
        if not presses:
            return False
        try:
            channel, number, value = int(event.channel), int(event.data1), int(event.data2)
        except ValueError:
            return False
        from djmidi.atelier.describe import controller_for_port

        found = presses.match(event.event_type, channel, number, controller or controller_for_port(event.port))
        if not found:
            return False
        gesture = pad_sounds.gesture(event.event_type, value)
        for press in found:
            if press.roll and gesture in (pad_sounds.PRESS, pad_sounds.RELEASE):  # held = a roll, let go = back
                self.surface_designer.roll(press.surface, press.panel, gesture == pad_sounds.PRESS)
        if gesture != pad_sounds.PRESS:
            return True  # its release does nothing
        for press in found:
            if press.roll:
                continue
            if press.loop:  # the looper's button: record, layer, end the layer, play
                surface = self.surface_designer.surface_named(press.surface)
                self.step_sampler.loop_press(self.step_sampler.loop_bars(surface, press.panel))
                continue
            if press.next_pattern:  # its next pattern: from the next pass while it plays
                self.surface_designer.next_pattern(press.surface, press.panel)
                continue
            if press.song:  # the song on or off, from the next pass
                self.surface_designer.toggle_song(press.surface, press.panel)
                continue
            if press.mute_lane is not None:  # a lane silenced or brought back, at once
                self.surface_designer.mute_lane(press.surface, press.panel, press.mute_lane)
                continue
            if press.cell is None:
                surface = self.surface_designer.surface_named(press.surface)
                if surface is not None:
                    self.step_sampler.toggle(surface, press.panel)
                continue
            target = self.step_sampler.record(press.surface, press.panel, *press.cell)
            if target is not None:  # ● Rec: played live, on the nearest step
                self.surface_designer.set_step(press.surface, press.panel, *target)
                continue
            self.surface_designer.toggle_step(press.surface, press.panel, *press.cell)
        return True

    def _ring_records(self, controller: str) -> list:
        """The rings of LEDs recorded for `controller` (Rings of LEDs…), read once per lighting."""
        from djmidi.atelier import led_data

        cache = self.__dict__.setdefault("_ring_record_cache", {})
        if controller not in cache:
            cache[controller] = led_data.rings(controller)
        return cache[controller]

    def _light_rings(self, controllers: set[str] | None = None) -> None:
        """The rings of LEDs at rest: the LED chosen in the Designer, else where the knob's sound stands."""
        from djmidi import pad_sounds

        self.__dict__["_ring_record_cache"] = {}  # LED data may have been saved since
        for ring in self._pad_sound_map_now().rings(self._ring_records):
            if controllers is not None and ring.controller not in controllers:
                continue
            value = ring.value
            if value is None and ring.knob is not None:
                value = pad_sounds.ring_led(ring.record, self.sampler_output.sampler.knob_amount(ring.knob.scope, ring.knob.job))
            if value is not None:
                self.pad_lighter.ring(ring.controller, ring.record, value)
                self.__dict__.setdefault("_ring_shown", {})[ring.record.feature_id] = value

    def _show_knob_ring(self, knob) -> None:
        """A sound knob was turned: its ring of LEDs (when recorded) shows where it stands now."""
        from djmidi import pad_sounds

        if not knob.controller:
            return
        record = pad_sounds.ring_for(self._ring_records(knob.controller), knob.channel, knob.number)
        if record is not None:
            amount = self.sampler_output.sampler.knob_amount(knob.scope, knob.job)
            led = pad_sounds.ring_led(record, amount)
            shown = self.__dict__.setdefault("_ring_shown", {})
            if shown.get(record.feature_id) != led:  # an encoder spun fast: one message per LED, not per step
                shown[record.feature_id] = led
                self.pad_lighter.ring(knob.controller, record, led)

    def sound_pad_controllers(self) -> set[str]:
        return {light.feature.controller for light in self._pad_sound_map_now().lights()}

    def _play_pad_sounds(self, event: MidiEvent, controller: str | None = None) -> None:
        """A press on a pad that has a sound in the Designer plays it (a release stops a "while held" one);
        a knob given a job there turns the volume or the filter of the sounds."""
        from djmidi import pad_sounds, sampler
        from djmidi.atelier import surface as surface_model
        from djmidi.atelier.describe import controller_for_port

        if event.direction != "in" or not event.channel or event.event_type not in ("Note On", "Note Off", "Control Change"):
            return
        if self.automations_paused:
            return  # clean test mode
        if self._press_samplers(event, controller):
            return
        if not self._pad_sound_map_now():
            return
        try:
            channel, number, value = int(event.channel), int(event.data1), int(event.data2)
        except ValueError:
            return
        port_controller = controller or controller_for_port(event.port)  # `controller`: a Designer try
        for knob in self._pad_sound_map.knobs(event.event_type, channel, number, port_controller):
            player = self.sampler_output.sampler
            if knob.relative:  # an encoder: a step each message
                steps = sampler.encoder_steps(value)
                if knob.job == surface_model.VOLUME:
                    player.turn_level(knob.scope, steps)
                elif knob.job == surface_model.ECHO:
                    player.turn_echo(knob.scope, steps)
                else:  # the filter, or a band of the equaliser
                    player.turn_filter(knob.scope, steps, knob.job)
            elif knob.job == surface_model.VOLUME:
                self.sampler_output.sampler.set_level(knob.scope, sampler.knob_level(value))
            elif knob.job == surface_model.ECHO:
                self.sampler_output.sampler.set_echo(knob.scope, sampler.knob_level(value))
            else:
                self.sampler_output.sampler.set_filter(knob.scope, sampler.knob_filter(value), knob.job)
            self._show_knob_ring(knob)
        what = pad_sounds.gesture(event.event_type, value)
        if what is None:
            return
        for throw in self._pad_sound_map.throws(event.event_type, channel, number, port_controller):
            if throw.job == surface_model.DRY_CUT:
                self.sampler_output.sampler.cut_dry(throw.scope, what == pad_sounds.PRESS)
            elif throw.job == surface_model.MUTE:
                self.sampler_output.sampler.mute(throw.scope, what == pad_sounds.PRESS)
            elif throw.job == surface_model.FILTER_OFF:
                self.sampler_output.sampler.bypass_filter(throw.scope, what == pad_sounds.PRESS)
            elif throw.job in surface_model.KILLS:
                self.sampler_output.sampler.kill_band(throw.scope, surface_model.KILLS[throw.job], what == pad_sounds.PRESS)
            else:
                self.sampler_output.sampler.throw_echo(throw.scope, what == pad_sounds.PRESS)
        for entry in self._pad_sound_map.match(event.event_type, channel, number, port_controller):
            key = entry.key
            if entry.sound is None:
                pass  # it only lights
            elif what == pad_sounds.PRESS:
                problem = self.sampler_output.press(key, entry.sound)
                if problem:
                    self.statusBar().showMessage(
                        QCoreApplication.translate("MainWindow", "Pad sound not played: {problem}").format(problem=problem), 8000
                    )
            else:
                self.sampler_output.release(key, entry.sound)
            self._light_pressed_pad(entry, what)

    def stop_pad_sounds(self) -> None:
        """Every pad sound stops (the On air lamp's ♪ Stop), the samplers too; pads lit by a loop go back to
        their colour at rest."""
        self.step_sampler.stop_all()
        self.sampler_output.stop_all()
        lights = getattr(self, "_press_lights", None)
        if lights is not None and self._pad_sound_map is not None:
            from djmidi.gui.colour_names import LIT

            for entry in self._pad_sound_map.entries():
                if lights.is_on(entry):
                    rest = lights.rest(entry)
                    if rest is not None:
                        shown = rest.colour or (LIT if rest.value != rest.feature.led.off_value else None)
                        self.pad_lighter.light(rest.feature, rest.value, shown)
        self.refresh_on_air()

    def try_pad_press(self, event_type: str, channel: int, number: int, value: int, controller: str | None) -> None:
        """The Designer's Try it: a press of one of its pads, as if from the controller (sound and lights)."""
        event = MidiEvent("in", str(channel), event_type, str(number), str(value), 0.0, "")
        self._play_pad_sounds(event, controller)

    def _light_pressed_pad(self, entry, what: str) -> None:
        """The pad's colour when pressed (Designer), as its press mode says: once, until pressed again, while held."""
        from djmidi import pad_sounds, sampler

        if getattr(self, "_press_lights", None) is None:
            self._press_lights = pad_sounds.PressLights()
            self._press_light_turn: dict[str, int] = {}
        playing = sound_ms = None
        if entry.sound is not None:
            if entry.sound.mode == sampler.LOOP:
                playing = self.sampler_output.sampler.playing(entry.key)
            elif entry.sound.mode == sampler.ONE_SHOT:
                try:
                    sound_ms = int(entry.sound.seconds(self.sampler_output.sampler.data_for(entry.sound.path)) * 1000)
                except sampler.SoundError:
                    sound_ms = None
        change = self._press_lights.change(entry, what, playing, sound_ms)
        if change is None:
            return
        from djmidi.gui.colour_names import LIT

        def shown(light) -> str | None:  # the emulators: its colour, amber when lit without one, None when off
            return light.colour or (LIT if light.value != light.feature.led.off_value else None)

        self.pad_lighter.light(change.feature, change.value, shown(change))
        turn = self._press_light_turn.get(change.feature.id, 0) + 1
        self._press_light_turn[change.feature.id] = turn
        if change.back_after_ms:

            def back() -> None:
                if self._press_light_turn.get(change.feature.id) != turn:
                    return  # pressed again meanwhile
                rest = self._press_lights.rest(entry)
                if rest is not None:
                    self.pad_lighter.light(rest.feature, rest.value, shown(rest))

            QTimer.singleShot(change.back_after_ms, back)

    def _on_live_midi_event(self, event: MidiEvent) -> None:
        self.twins.feed_event(event, time.monotonic())  # the controller twin (#802, never consumed)
        # The Studio follows the controller on screen live (#805), warned when another one plays another deck.
        self.atelier_view.follow_twin(self.twins.by_port.get(event.port), list(self.twins.by_port.values()))
        if event.direction == "in" and event.port in self._record_shared_ports:
            self._record_events.append(event)
        if (dashboard := getattr(self, "_live_dashboard", None)) is not None:
            dashboard.feed_event(event)  # a controller heard (never consumed)
        self._play_pad_sounds(event)  # the sound files put on pads (never consumed)
        # An active MIDI Learn consumes the press it learns; the layouts still
        # react to it below like any other live hit. Otherwise a press bound
        # to a macro (issue #252) plays it -- never while the macro editor is
        # open, whose own Learn may be waiting for exactly that press. While
        # ● Rec records (issue #296) neither happens: the presses are meant
        # for the sync set, not for a macro or a pending Learn.
        if self._record_button.isChecked():
            pass
        elif self.midi_routing_view.feed_event(event):
            pass  # a start control being learned (top départ); a learned one starts the clock and goes on
        elif self._profile_check_dialog is not None and self._profile_check_dialog.feed_event(event):
            pass  # a press being verified (issue #364) is neither a macro nor a Learn
        elif self._hardware_session_dialog is not None and self._hardware_session_dialog.feed_event(event):
            pass  # captured for a hardware session check (issue #426)
        elif (learn := getattr(self, "_serato_learn_dialog", None)) is not None and learn.feed_event(event):
            pass  # a Serato MIDI Learn note coming back on the bus
        elif (
            self.midi_routing_view.active_transform_dialog is not None
            and self.midi_routing_view.active_transform_dialog.feed_learn_event(event)
        ):
            pass  # a remap Learn (issue #368)
        elif (remote_mix := getattr(self, "_remote_mix_dialog", None)) is not None and remote_mix.feed_midi_event(
            event
        ):
            pass  # Mix Together's mixer: a Learn, or a fader assigned to it
        elif self.surface_designer.feed_event(event):
            pass  # the Designer on screen: Learn, select or add the control touched
        elif self.atelier_view.feed_event(event):
            pass  # the Studio on screen: the control pressed is picked, as a click on its photo
        elif self._macro_dialog is not None:
            self._macro_dialog.feed_learn_event(event)
        elif not self.edit_panel.feed_learn_event(event):
            self._play_triggered_macros(event)
        try:
            value = int(event.data2)
        except (TypeError, ValueError):
            value = None

        # Stage Mode's compact monitor gets every event except jog-wheel
        # ticks: a platter turn sends dozens per second, which would push
        # every meaningful press off its few large lines.
        if self._stage_window is not None and not jog_mod.jog_cell_keys_for_event(
            event.channel, event.event_type, event.data1
        ):
            lookup_type = "Note On" if event.event_type == "Note Off" else event.event_type
            stage_hits = (
                catalog.lookup(event.channel, lookup_type, event.data1)
                if event.channel and event.data1
                else []
            )
            self._stage_window.add_event(event, stage_hits)

        # Output-direction traffic (Serato -> controller LED feedback, seen on
        # the virtual monitor port) drives a *latched* LED highlight, kept
        # separate from the input-direction momentary "held" state so an
        # input release can't clear an LED the software is still driving. We
        # assume the LED note number equals the input trigger note (Serato's
        # own convention for almost every mapping; there's no per-control
        # led_note field in the catalog). No flash, no selection change --
        # this is passive state, not a user gesture.
        if event.direction == "out":
            self._on_output_led_event(event, value)
            return

        # A fader or knob documented in continuous_controls (a Control Change, or
        # the CMD Studio 4a's Pitch Bend pitch faders) moves its marker on the
        # emulators and layouts (issue #442). It goes on to the lookup below:
        # a CC may also be a catalog control.
        if event.port and event.event_type in (PITCH_BEND, "Control Change"):
            for key, live_value in live_values.value_keys_for_event(
                catalog.controllers_on_port(event.port), event.channel, event.event_type, event.data1, event.data2
            ):
                for lv in (self.layout_view, self.deck_layout_view, self.controller_layout_view):
                    lv.set_value(key, live_value)
                for view in self._emulator_views():
                    view.set_value_from_key(key, live_value)

        # Pitch bend (issue #436) has no catalog entry and streams like a
        # jog: it reaches the log, Stage Mode and captures above, but must
        # not clear the layouts' selection or flash anything.
        if event.event_type == PITCH_BEND:
            return

        # A jog-wheel turn is a stream of relative Control Change ticks that
        # deliberately have no catalog entry (continuous controls are out of
        # catalog scope), so it can't flow through the lookup path below.
        # Resolve it against gui/jog.py's small per-controller table instead
        # and integrate the ticks into each jog glyph's notch angle. Handled
        # before _update_layout_selection so a jog turn never clears the
        # cross-tab selection -- it isn't a "the user picked this control"
        # gesture, just motion feedback.
        jog_keys = jog_mod.jog_cell_keys_for_event(
            event.channel, event.event_type, event.data1
        )
        if jog_keys and event.port:  # a jog turns only on its own controller's port
            jog_keys = [key for key in jog_keys if key[0] in catalog.controllers_on_port(event.port)]
            if not jog_keys:
                return
        if jog_keys:
            # Each controller decodes its own relative encoding (the
            # Inpulse 500 is two's complement, the rest 0x40-centred).
            image_controller = self.controller_image_view.current_controller_name()
            for key in jog_keys:
                delta = jog_mod.decode_jog_delta_for_key(key, value)
                if not delta:
                    continue
                for lv in (
                    self.layout_view,
                    self.deck_layout_view,
                    self.controller_layout_view,
                ):
                    lv.spin_jog(key, delta)
                for view in self._emulator_views():
                    view.spin_jog_from_key(key, delta)
                # Spin the Controller Images overlay's own marker when this
                # tab shows that controller: the right-hand "Jog wheel (R)"
                # when the controller's geometry has one (DDJ-REV5, XDJ-XZ),
                # else its single "Jog wheel".
                if key[0] == image_controller:
                    label = key[2]
                    if label not in CONTROL_GEOMETRY.get(image_controller, {}):
                        label = label.removesuffix(layout_mod._RIGHT_GRID_SUFFIX)
                    self.controller_image_view.spin_jog(label, delta)
            return

        # A note release arrives as "Note Off" or as "Note On" with velocity
        # 0 (running status). Catalog entries are all stored as "Note On", so
        # resolve a release against "Note On" too -- the selection/highlight
        # should track the control that was just let go, not vanish.
        is_release = event.event_type == "Note Off" or (
            event.event_type == "Note On" and value == 0
        )
        is_press = event.event_type == "Note On" and (value or 0) > 0
        lookup_type = "Note On" if event.event_type == "Note Off" else event.event_type

        if event.port and not catalog.controllers_on_port(event.port):
            return  # a machine on a MIDI interface, not a controller: its notes light no control
        hits = catalog.hits_heard_on(event.port, catalog.lookup(event.channel, lookup_type, event.data1))
        hits = catalog.on_channel_heard(event.channel, hits)  # its deck (left 1/3, right 2/4) known
        self._update_layout_selection(event.channel, lookup_type, event.data1, hits=hits)
        if not (event.channel and event.event_type and event.data1):
            return
        # Same reasoning as _update_layout_selection(): flash/value/hold only
        # the physical marker the live hit's own deck actually belongs to,
        # not both sides of a split cell.
        keys = {layout_mod.presentation_key_for_hit(hit) for hit in hits}
        layouts = (self.layout_view, self.deck_layout_view, self.controller_layout_view)
        for key in keys:
            # Persistent "held down" amber highlight first -- lit on press,
            # cleared on release; a plain CC (neither) leaves it be -- so the
            # 220ms white flash_key() pulse below always paints on top of it
            # for a press (Controller Images mutates its marker in place;
            # order matters there).
            if is_press or is_release:
                for lv in layouts:
                    lv.set_active(key, is_press)
            if not is_release:
                for lv in layouts:
                    lv.flash_key(key)
            if value is not None:
                for lv in layouts:
                    lv.set_value(key, value)

        # The Controller Images tab's real-photo overlay, for whichever
        # controller it currently shows (gui/geometry.py).
        image_controller = self.controller_image_view.current_controller_name()
        for hit in hits:
            if hit.controller != image_controller:
                continue
            right = layout_mod.is_definitively_right_side(hit.controller, hit.section, hit)
            label = resolve_geometry_label(hit.controller, hit.name, right)
            if label is None:
                continue
            if is_press or is_release:
                self.controller_image_view.set_active(label, is_press)
            if not is_release:
                self.controller_image_view.flash_key(label)

        # Every open Controller Emulator dock -- the flash_live_hit /
        # set_live_active_from_hit calls self-filter to the controller each
        # instance shows, so this can run unconditionally over all of them.
        for view in self._emulator_views():
            for hit in hits:
                if is_press or is_release:
                    view.set_live_active_from_hit(hit, is_press)
                if not is_release:
                    view.flash_live_hit(hit)

    def _on_output_led_event(self, event: MidiEvent, value: int | None) -> None:
        """Latch/clear the amber LED highlight from an output-direction MIDI
        note. Only note events count -- a CC on the output port (rare, e.g. a
        motorised fader) has no LED meaning here and is ignored."""
        led_on = event.event_type == "Note On" and (value or 0) > 0
        led_off = event.event_type == "Note Off" or (
            event.event_type == "Note On" and value == 0
        )
        if not (led_on or led_off):
            return
        if not (event.channel and event.data1):
            return
        hits = catalog.on_channel_heard(event.channel, catalog.lookup(event.channel, "Note On", event.data1))
        keys = {layout_mod.presentation_key_for_hit(hit) for hit in hits}
        layouts = (self.layout_view, self.deck_layout_view, self.controller_layout_view)
        for key in keys:
            for lv in layouts:
                lv.set_led(key, led_on)

        image_controller = self.controller_image_view.current_controller_name()
        for hit in hits:
            if hit.controller == image_controller:
                right = layout_mod.is_definitively_right_side(hit.controller, hit.section, hit)
                label = resolve_geometry_label(hit.controller, hit.name, right)
                if label is not None:
                    self.controller_image_view.set_led(label, led_on)

        for view in self._emulator_views():
            for hit in hits:
                view.set_led_from_hit(hit, led_on)
