"""Live dashboard: the master, the machines with their catch-up buttons, clocks heard, controllers."""

from types import SimpleNamespace

from djmidi import live_overview, sync_check
from djmidi.ableton_link import LinkClockFollower, LinkState
from djmidi.live_overview import Master, Overview, RouteLine


class _Link:
    def state_at(self, now):
        return LinkState(120.0, now * 2.0, False)

    def publish_transport(self, _playing):
        pass

    def close(self):
        pass


def test_catch_up_moves_one_route_by_a_tick_and_resync_restarts_it_on_the_one():
    follower = LinkClockFollower(["Electribe"], _Link())
    sent = []
    follower.start_on_next_bar(now=0.0)
    for step in range(300):
        follower.poll(lambda _d, m: sent.append(m.data), now=step * 0.01)
    assert sent[0] == b"\xfa"
    tempo, beat = follower.sent_position(now=3.0)
    assert tempo == 120.0 and abs(beat - 6.0) < 0.05  # its ticks stand for the master's beat
    assert abs(follower.nudge(1) - 1 / 24) < 1e-9
    follower.resync(now=3.0)
    assert follower.beat_offset == 0 and follower.waiting_for_bar
    sent.clear()
    for step in range(300, 500):
        follower.poll(lambda _d, m: sent.append(m.data), now=step * 0.01)
    assert sent[0] == b"\xfc" and b"\xfa" in sent  # Stop now, Start on the next 1


def test_the_rig_status_says_the_worst_first():
    master = Master("Ableton Link", 124.0, 4.5, peers=2)
    assert master.beat_in_bar == 1
    assert live_overview.status(Overview(None))[0] == sync_check.NONE
    idle = RouteLine("Electribe", sending=False, started=False, waiting=False, beat=None, offset_ticks=0, corrections=0)
    assert live_overview.status(Overview(master, routes=[idle]))[0] == sync_check.CHECK  # ready, not started
    playing = RouteLine("Electribe", True, True, False, 6.0, 0, 0)
    assert live_overview.status(Overview(master, routes=[playing])) == (sync_check.OK, "Everything follows the master")
    own = live_overview.HeardClock("MIDI4x4 Midi In 1", 173.3, 0.0, sync_check.OFF)
    state, reason = live_overview.status(Overview(master, routes=[playing], clocks=[own]))
    assert state == sync_check.OFF and "keeps its own time at 173.3 BPM" in reason


def test_the_dashboard_window_shows_the_rig_and_its_buttons_act():
    from djmidi.gui.live_dashboard import LiveDashboard, beat_dots

    assert beat_dots(2) == "○ ● ○ ○" and beat_dots(None) == "· · · ·"
    clock = {"t": 0.0}
    follower = LinkClockFollower(["MIDI4x4 Midi Out 1"], _Link(), clock_fn=lambda: clock["t"])
    started = []
    routing = SimpleNamespace(
        master=lambda now: Master("Ableton Link", 120.0, now * 2.0, 2),
        clock_routes=[follower],
        start_or_stop_clock=lambda: started.append(True),
        tap=lambda: None,
    )
    port = SimpleNamespace(pending=[], close=lambda: None)
    port.iter_pending = lambda: iter(port.pending)
    dashboard = LiveDashboard(routing, inputs=lambda: ["Drum machine"], open_input=lambda _n: port, now=lambda: clock["t"])
    assert dashboard.master_tempo.text() == "120.0 BPM" and "2 Link app(s)" in dashboard.master_name.text()
    assert dashboard.status_label.text().startswith("Ready")
    dashboard.start_button.click()
    assert started
    dashboard.feed_event(SimpleNamespace(direction="in", port="XDJ-XZ (1)"))
    dashboard.refresh()
    assert dashboard.controllers_grid.count() == 3  # light, name, state
    later = next(iter(dashboard._route_widgets.values()))["moves"]["▶"]
    assert later.text() == "▶" and "One clock tick earlier" in later.toolTip()
    later.click()
    assert abs(follower.beat_offset - 1 / 24) < 1e-9
    dashboard.close()


def test_a_machine_heard_late_gets_the_button_to_press():
    master = Master("Ableton Link", 125.0, 8.0)  # a tick = 20 ms at 125 BPM
    late = RouteLine("MIDI4x4 Midi Out 2", True, True, False, 8.0, 0, 0, heard_ms=40.0)
    state, reason = live_overview.status(Overview(master, routes=[late]))
    assert state == sync_check.OFF and reason == "MIDI4x4 Midi Out 2 sounds 40 ms late: press ▶ (one tick) 2 time(s)"
    early = RouteLine("MIDI4x4 Midi Out 2", True, True, False, 8.0, 0, 0, heard_ms=-8.0)
    assert "early: press ◀ (one tick) 1 time(s)" in live_overview.status(Overview(master, routes=[early]))[1]
    fine = RouteLine("MIDI4x4 Midi Out 2", True, True, False, 8.0, 0, 0, heard_ms=2.0)
    assert live_overview.status(Overview(master, routes=[fine]))[0] == sync_check.OK


def test_the_dashboard_listens_to_one_machine_at_a_time():
    import numpy as np

    from djmidi.gui.live_dashboard import LiveDashboard

    follower = LinkClockFollower(["MIDI4x4 Midi Out 1"], _Link())
    routing = SimpleNamespace(
        master=lambda now: Master("Ableton Link", 120.0, now * 2.0, 2),
        clock_routes=[follower],
        start_or_stop_clock=lambda: None,
        tap=lambda: None,
    )
    opened, closed = [], []

    class Backend:
        def inputs(self):
            return ["Sound card in 1", "Sound card in 2"]

        def open_input(self, name):
            opened.append(name)
            return SimpleNamespace(read=lambda: np.zeros((0, 2), dtype=np.float32), close=lambda: closed.append(name))

    dashboard = LiveDashboard(routing, inputs=list, open_input=lambda _n: None, audio_backend_factory=Backend)
    ear = dashboard._route_widgets["MIDI4x4 Midi Out 1"]["ear"]
    assert ear.toolTip().startswith("Listen")
    assert dashboard.listen("MIDI4x4 Midi Out 1", "Sound card in 2")
    dashboard.poll()
    dashboard.refresh()
    assert ear.isChecked() and dashboard._route_widgets["MIDI4x4 Midi Out 1"]["heard"].text() == "…"  # not heard yet
    assert dashboard.listen_inputs == {"MIDI4x4 Midi Out 1": "Sound card in 2"}
    dashboard._ear_clicked("MIDI4x4 Midi Out 1", ear)  # click again: stops
    assert closed == ["Sound card in 2"] and dashboard.listening_to is None
    dashboard.close()


def test_the_dashboard_remembers_each_machines_audio_input_between_sessions():
    import numpy as np

    from djmidi.gui.live_dashboard import LISTEN_INPUTS_KEY, LiveDashboard

    follower = LinkClockFollower(["MIDI4x4 Midi Out 1"], _Link())
    routing = SimpleNamespace(
        master=lambda now: Master("Ableton Link", 120.0, now * 2.0, 2),
        clock_routes=[follower],
        start_or_stop_clock=lambda: None,
        tap=lambda: None,
    )

    class Backend:
        def inputs(self):
            return ["Sound card in 1", "Sound card in 2"]

        def open_input(self, _name):
            return SimpleNamespace(read=lambda: np.zeros((0, 2), dtype=np.float32), close=lambda: None)

    class Settings(dict):
        def value(self, key, default=None):
            return self.get(key, default)

        def setValue(self, key, value):
            self[key] = value

    settings = Settings()
    first = LiveDashboard(routing, inputs=list, open_input=lambda _n: None, audio_backend_factory=Backend, settings=settings)
    assert first.listen("MIDI4x4 Midi Out 1", "Sound card in 2")
    first.stop_listening()
    first.close()
    again = LiveDashboard(routing, inputs=list, open_input=lambda _n: None, audio_backend_factory=Backend, settings=settings)
    assert again.listen_inputs == {"MIDI4x4 Midi Out 1": "Sound card in 2"}
    again.close()
    settings[LISTEN_INPUTS_KEY] = "not json"
    broken = LiveDashboard(routing, inputs=list, open_input=lambda _n: None, audio_backend_factory=Backend, settings=settings)
    assert broken.listen_inputs == {}
    broken.close()


def test_each_line_says_what_it_does_clock_bar_beat_channels_decks():
    from djmidi.gui.live_dashboard import LiveDashboard

    clock = {"t": 0.0}
    follower = LinkClockFollower(["MIDI4x4 Midi Out 1"], _Link(), clock_fn=lambda: clock["t"])
    follower.start_on_next_bar(now=0.0)
    for step in range(1000):
        clock["t"] = step * 0.01
        follower.poll(lambda _d, _m: None, now=clock["t"])
    routing = SimpleNamespace(
        master=lambda now: Master("Ableton Link", 120.0, now * 2.0, 2),
        clock_routes=[follower],
        start_or_stop_clock=lambda: None,
        tap=lambda: None,
    )
    dashboard = LiveDashboard(
        routing, inputs=list, open_input=lambda _n: None, now=lambda: clock["t"],
        decks_for=lambda port: (1, 4) if port == "XDJ-XZ (1)" else None,
    )
    assert "bar 5 · beat 4" in dashboard.master_beat.text()  # 9.99 s at 120 BPM = beat 19.98
    route_text = dashboard._route_widgets["MIDI4x4 Midi Out 1"]["name"].text()
    assert "Clock 120.0 BPM · bar 5 · beat 4" in route_text
    dashboard.feed_event(
        SimpleNamespace(direction="in", port="XDJ-XZ (1)", event_type="Note On", channel="1", data1="12", data2="127")
    )
    dashboard.feed_event(
        SimpleNamespace(direction="in", port="XDJ-XZ (1)", event_type="Control Change", channel="4", data1="7", data2="64")
    )
    dashboard.refresh()
    text = dashboard._controller_widgets["XDJ-XZ (1)"]["name"].text()
    assert "Control Change · ch 4 · 7 · 64" in text and "channels 1, 4" in text and "decks 1 | 4" in text
    dashboard.close()


def test_mix_together_shared_controllers_show_only_when_shared():
    from djmidi.gui.live_dashboard import LiveDashboard
    from djmidi.live_overview import VirtualControllerLine

    shared: list = []
    routing = SimpleNamespace(
        master=lambda now: None, clock_routes=[], start_or_stop_clock=lambda: None, tap=lambda: None
    )
    dashboard = LiveDashboard(routing, inputs=list, open_input=lambda _n: None, virtual_controllers=lambda: shared)
    assert dashboard.virtual_box.isHidden()
    shared.append(
        VirtualControllerLine(
            "Party pads", "Alex", 16, ("Alex",), "IAC Driver Bus 1", True, "PAD 1 · 127 · Alex", 1.0
        )
    )
    dashboard.refresh()
    assert not dashboard.virtual_box.isHidden()
    widgets = dashboard._virtual_widgets["Party pads"]
    text = widgets["name"].text()
    assert "Party pads, shared by Alex" in text and "16 controls" in text and "with Alex" in text
    assert "the others&#x27; moves too" in text or "the others' moves too" in text
    assert "last: PAD 1 · 127 · Alex, 1 s ago" in text and widgets["state"].text() == "Played"
    shared.clear()
    dashboard.refresh()
    assert dashboard.virtual_box.isHidden()
    dashboard.close()


def test_force_this_tempo_everywhere_sends_it_once_and_says_where():
    from djmidi.gui.live_dashboard import LiveDashboard

    forced = []
    routing = SimpleNamespace(
        master=lambda now: Master("Ableton Link", 179.9, now * 2.0, 2),
        clock_routes=[],
        start_or_stop_clock=lambda: None,
        tap=lambda: None,
        force_tempo=lambda tempo, glide=None: forced.append((tempo, glide)) or ["link", "machines"],
    )
    dashboard = LiveDashboard(routing, inputs=list, open_input=lambda _n: None, now=lambda: 0.0)
    assert dashboard.force_row.glide.value() == 2.0  # the pitch-fader glide, changeable
    dashboard.force_row.glide.setValue(8.0)
    assert dashboard.force_spin.value() == 179.9  # starts on the master's tempo
    dashboard.force_spin.lineEdit().selectAll()
    dashboard.force_spin.lineEdit().insert("16")  # half typed: a refresh must not overwrite it
    dashboard.force_spin.lineEdit().textEdited.emit("16")
    dashboard.refresh()
    assert dashboard.force_spin.lineEdit().text().startswith("16")
    dashboard.force_spin.setValue(174.0)
    dashboard.refresh()
    assert dashboard.force_spin.value() == 174.0  # the DJ's value is kept
    dashboard.force_button.click()
    assert forced == [(174.0, 8.0)]
    assert dashboard.force_result.text().startswith("✓ 174.0 BPM sent to Ableton Link")
    dashboard.close()


def test_the_routing_forces_the_tempo_on_link_and_the_set_tempo_clock(monkeypatch):
    """It glides from the session's tempo to the new one (an instant jump made Serato's decks lose their phase)."""
    from djmidi.gui import midi_routing_view
    from djmidi.tempo_source import RAMP_SECONDS, RAMP_STEP_SECONDS, tempo_ramp

    proposed = []

    class Provider:
        def state_at(self, _now):
            return LinkState(120.0, 0.0, False)

        def set_tempo(self, tempo):
            proposed.append(tempo)

        def close(self):
            pass

    monkeypatch.setattr(midi_routing_view, "AalinkStateProvider", Provider)
    view = midi_routing_view.MidiRoutingView()
    assert view.force_tempo(128.0) == ["link"]
    assert view._ramp_timer.isActive() and len(proposed) == 1 and 120.0 < proposed[0] < 121.0
    while view._ramp:
        view._ramp_step()
    assert not view._ramp_timer.isActive()
    assert proposed == tempo_ramp(120.0, 128.0) and len(proposed) == round(RAMP_SECONDS / RAMP_STEP_SECONDS)
    assert proposed == sorted(proposed) and view.tempo_spin.value() == 128.0
    proposed.clear()
    view.force_tempo(130.0, 1.0)  # a shorter glide, asked in the row
    assert len(view._ramp) + 1 == round(1.0 / RAMP_STEP_SECONDS)
    assert tempo_ramp(128.0, 128.0) == [128.0]
    view.close()


def test_the_midi_clock_panel_forces_the_tempo_too(monkeypatch):
    from djmidi.gui import main_window as main_window_module
    from djmidi.gui import midi_routing_view

    proposed = []

    class Provider:
        def state_at(self, _now):
            return LinkState(120.0, 0.0, False)

        def set_tempo(self, tempo):
            proposed.append(tempo)

        def close(self):
            pass

    monkeypatch.setattr(midi_routing_view, "AalinkStateProvider", Provider)
    window = main_window_module.MainWindow()
    routing = window.midi_routing_view
    routing.force_row.spin.setValue(126.0)
    assert routing.force_row.force() == ["link"]
    assert routing.force_row.result.text().startswith("✓ 126.0 BPM sent to Ableton Link")
    while routing._ramp:
        routing._ramp_step()
    assert proposed[-1] == 126.0
    assert not hasattr(window, "_force_tempo_action")  # the Dashboard and the Clock panel have it
    window.close()


class _ShiftingLink(_Link):
    """Publishing Start moves the session's beat count back a bar, as seen live on 2026-12-28 (the first
    route read beat 125.5, the three others 121.5 at the same moment)."""

    def __init__(self):
        self.shift = 0.0

    def state_at(self, now):
        return LinkState(120.0, now * 2.0 + self.shift, False)

    def publish_transport(self, playing):
        if playing:
            self.shift -= 4.0


def test_every_route_of_one_source_starts_on_the_same_bar():
    from djmidi.gui.midi_routing_view import MidiRoutingView
    from djmidi.tempo_source import SharedProvider

    link = _ShiftingLink()
    followers = [LinkClockFollower([f"MIDI4x4 Midi Out {n}"], SharedProvider(link)) for n in (1, 2, 3)]
    view = SimpleNamespace(_link_followers=followers)
    bars = MidiRoutingView._common_bars(view, 61.0)
    for follower in followers:
        follower.start_on_next_bar(now=61.0, at_beat=MidiRoutingView._bar_for(view, follower, bars))
    assert {follower._start_at_beat for follower in followers} == {124.0}


def test_a_route_a_whole_beat_off_moves_by_a_beat():
    follower = LinkClockFollower(["ER-1"], _Link())
    assert follower.nudge_beats(1) == 1.0
    assert follower.nudge_beats(-2) == -1.0


def test_the_clock_ticks_while_stopped_then_starts_on_the_bar():
    follower = LinkClockFollower(["ER-1"], _Link())  # beat = 2 × seconds, 120 BPM
    follower.clock_while_stopped = True
    sent = []
    for step in range(100):  # one second stopped: 2 beats
        follower.poll(lambda _d, m: sent.append(m.data), now=step * 0.01)
    assert b"\xfa" not in sent and 40 <= sent.count(b"\xf8") <= 49  # ticks, no Start
    follower.start_on_next_bar(now=1.0)
    sent.clear()
    for step in range(100, 300):
        follower.poll(lambda _d, m: sent.append(m.data), now=step * 0.01)
    start = sent.index(b"\xfa")
    assert sent[start + 1] == b"\xf8"  # the tick on the bar comes right after Start
    assert 40 <= sent[:start].count(b"\xf8") <= 48  # ticking until then


def test_without_the_box_a_stopped_clock_stays_silent():
    follower = LinkClockFollower(["ER-1"], _Link())
    sent = []
    for step in range(100):
        follower.poll(lambda _d, m: sent.append(m.data), now=step * 0.01)
    assert sent == []


def test_auto_catch_up_waits_for_steady_readings_then_moves_by_the_ticks_heard():
    auto = live_overview.AutoCatchUp()
    tick_ms = 60_000 / 120 / 24  # ~20.8 ms
    assert auto.feed(0.0, 3 * tick_ms, 120.0) == 0  # one reading is not enough
    assert auto.feed(1.0, 3 * tick_ms, 120.0) == 0
    assert auto.feed(2.0, 3 * tick_ms, 120.0) == 3  # late: 3 ticks earlier
    assert auto.feed(3.0, 3 * tick_ms, 120.0) == 0  # quiet while the listener hears the change
    for t in (5.5, 6.5):
        assert auto.feed(t, -40 * tick_ms, 120.0) == 0
    assert auto.feed(7.5, -40 * tick_ms, 120.0) == -auto.MAX_TICKS  # capped: a beat off stays for the buttons
    auto.reset()
    for t in (0.0, 1.0, 2.0):
        assert auto.feed(t, 1.0, 120.0) == 0  # on the beat: nothing to do


def test_the_dashboard_moves_the_listened_machine_by_itself_when_ticked():
    from djmidi.gui.live_dashboard import LiveDashboard

    clock = {"t": 0.0}
    follower = LinkClockFollower(["ER-1"], _Link(), clock_fn=lambda: clock["t"])
    follower.start_on_next_bar(now=0.0)
    for step in range(300):
        follower.poll(lambda _d, _m: None, now=step * 0.01)
    clock["t"] = 3.0
    routing = SimpleNamespace(
        master=lambda now: Master("Ableton Link", 120.0, now * 2.0, 1), clock_routes=[follower],
        start_or_stop_clock=lambda: None, tap=lambda: None,
    )
    port = SimpleNamespace(pending=[], close=lambda: None)
    port.iter_pending = lambda: iter([])
    dashboard = LiveDashboard(routing, inputs=list, open_input=lambda _n: port, now=lambda: clock["t"])
    dashboard.listening_to = "ER-1"
    dashboard._heard_ms = lambda _now, _master: 62.5  # 3 ticks late
    dashboard.auto_box.setChecked(True)
    for t in (3.0, 4.0, 5.0):
        clock["t"] = t
        follower.poll(lambda _d, _m: None, now=t)
        dashboard.refresh()
    assert abs(follower.beat_offset - 3 / 24) < 1e-9
    assert "moved +3 tick(s)" in dashboard.auto_label.text()
    dashboard.close()


def test_no_beat_to_follow_is_said_before_anything_else():
    master = Master("Waiting for a beat", 120.0, 0.0, ready=False)
    route = RouteLine("ER-1", sending=False, started=True, waiting=True, beat=None, offset_ticks=0, corrections=0)
    state, reason = live_overview.status(Overview(master, routes=[route]))
    assert state == sync_check.OFF and reason.startswith("No beat to follow: turn Link on in Serato")


def test_link_still_at_its_opening_tempo_is_pointed_out():
    """The 2026-12-28 set: Serato joined Link but the session stayed at 120 BPM for 1 h 50."""
    route = RouteLine("ER-1", sending=True, started=True, waiting=False, beat=8.0, offset_ticks=0, corrections=0)
    state, reason = live_overview.status(Overview(Master("Ableton Link", 120.0, 8.0, peers=1), routes=[route]))
    assert state == sync_check.CHECK and reason.startswith("Link is still at 120 BPM")
    for master in (Master("Ableton Link", 124.0, 8.0, peers=1), Master("Ableton Link", 120.0, 8.0, peers=0)):
        assert live_overview.status(Overview(master, routes=[route]))[0] == sync_check.OK


def test_no_beat_to_follow_offers_the_tempo_set_here():
    from djmidi.gui.live_dashboard import LiveDashboard

    used = []
    follower = LinkClockFollower(["MIDI4x4 Midi Out 1"], _Link(), clock_fn=lambda: 0.0)
    follower.start_on_next_bar(now=0.0)
    routing = SimpleNamespace(
        master=lambda now: Master("Waiting for a beat", 120.0, 0.0, ready=False),
        clock_routes=[follower],
        start_or_stop_clock=lambda: None,
        tap=lambda: None,
        use_set_tempo=lambda: used.append(True) or 1,
    )
    dashboard = LiveDashboard(routing, inputs=list, now=lambda: 0.0)
    dashboard.refresh()
    assert dashboard.status_label.text().startswith("No beat to follow")
    assert not dashboard.use_set_tempo_button.isHidden()
    dashboard.use_set_tempo_button.click()
    assert used == [True]
    dashboard.close()


def test_the_dashboard_attaches_to_the_app_and_detaches_into_its_own_window():
    from PySide6.QtWidgets import QApplication

    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    dashboard = window.open_live_dashboard()
    assert dashboard.isWindow() and dashboard.attach_button.text() == "Attach to the app"
    dashboard.attach_button.click()
    dock = window._live_dashboard_dock
    assert dock.widget() is dashboard and not dashboard.isWindow() and dock.isVisibleTo(window)
    assert dashboard.attach_button.text() == "Own window"
    assert window.open_live_dashboard() is dashboard  # brought forward where it is
    dashboard.attach_button.click()
    assert dashboard.isWindow() and not dock.isVisibleTo(window) and dashboard.attach_button.text() == "Attach to the app"
    dashboard.attach_button.click()
    dock.close()  # closing the panel closes the dashboard
    for _ in range(3):
        QApplication.processEvents()
    assert window._live_dashboard is None
    window.close()
