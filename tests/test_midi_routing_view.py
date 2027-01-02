import json
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QSizePolicy

from djmidi.ableton_link import ABLETON_LINK_CLOCK_SOURCE_NAME, LinkBackendUnavailable
from djmidi.gui import theme
from djmidi.gui.midi_routing_view import (
    MidiRoutingView,
    _load_json_list,
    _route_from_dict,
    _route_to_dict,
    _transform_from_dict,
    _transform_to_dict,
)
from djmidi.midi_clock import MidiClockMirror
from djmidi.midi_router import MidiRoute, MidiValueTransform
from djmidi.midi_routing_session import SERATO_CLOCK_INPUT_NAME


def _ini_settings(tmp_path):
    """A throwaway file-backed QSettings, isolated from the user's real one."""
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


def test_routing_view_configures_one_way_route_without_hardware():
    view = MidiRoutingView()
    view._source_combo.addItem("in")
    view._destination_combo.addItem("out")
    view._source_combo.setCurrentText("in")
    view._destination_combo.setCurrentText("out")
    view._add_route()
    assert len(view.router.routes) == 1
    assert view._routes_table.item(0, 0).text() == "in"


def test_routing_view_exposes_clock_panel_for_independent_dock():
    view = MidiRoutingView()
    panel = view.take_clock_panel()
    assert panel.title() == "MIDI Clock"
    assert panel.parent() is None
    assert view.layout().indexOf(panel) == -1


def test_routing_view_content_is_wrapped_in_a_scroll_area():
    """Issue #19: docked at a narrow width the 5-button route-controls row
    clipped 'Start routing' off the right edge. The content is now inside a
    QScrollArea so it scrolls instead."""
    from PySide6.QtWidgets import QPushButton, QScrollArea

    view = MidiRoutingView()
    scrolls = view.findChildren(QScrollArea)
    assert scrolls, "routing view is not scrollable"
    scroll = scrolls[0]
    assert scroll.widgetResizable() is True
    start_button = next(
        b for b in view.findChildren(QPushButton) if b.text() == "Start routing"
    )
    assert scroll.widget().isAncestorOf(start_button)
    # take_clock_panel() still works -- _clock_panel was never in the scroll.
    panel = view.take_clock_panel()
    assert not scroll.widget().isAncestorOf(panel)


def test_refresh_ports_separates_midi_inputs_and_outputs():
    view = MidiRoutingView()
    with (
        patch("djmidi.gui.midi_routing_view.list_input_ports", return_value=["MIDI4x4 Midi In 1"]),
        patch("djmidi.gui.midi_routing_view.list_output_ports", return_value=["MIDI4x4 Midi Out 1"]),
    ):
        view.refresh_ports()
    assert view._source_combo.itemText(0) == "MIDI4x4 Midi In 1"
    assert view._destination_combo.itemText(0) == "MIDI4x4 Midi Out 1"
    assert view._clock_source.itemText(0) == "MIDI4x4 Midi In 1"
    assert view._clock_destination.itemText(0) == "MIDI4x4 Midi Out 1"
    assert view._destination_combo.findText("MIDI4x4 Midi In 1") < 0


def test_routing_and_clock_ports_are_loaded_when_view_opens():
    with (
        patch("djmidi.gui.midi_routing_view.list_input_ports", return_value=["Input at startup"]),
        patch("djmidi.gui.midi_routing_view.list_output_ports", return_value=["Output at startup"]),
    ):
        view = MidiRoutingView()
    assert view._source_combo.currentText() == "Input at startup"
    assert view._destination_combo.currentText() == "Output at startup"
    assert view._clock_source.currentText() == "Input at startup"
    assert view._clock_destination.currentText() == "Output at startup"
    assert view._routing_refresh_button.text() == "Refresh MIDI ports"
    assert view._clock_refresh_button.text() == "Refresh MIDI ports"


def test_clock_start_stop_controls_share_routing_session_state():
    view = MidiRoutingView()
    view.set_routing_enabled(True)
    assert view._routing_button.isEnabled()
    assert view._clock_routing_button.isEnabled()
    assert view._clock_routing_button.text() == "Start routing"
    view._routing_session.running = True
    view._stop_routing()
    assert view._routing_button.text() == "Start routing"
    assert view._clock_routing_button.text() == "Start routing"


def test_routing_view_rejects_same_clock_source_and_destination():
    view = MidiRoutingView()
    view._clock_source.addItem("same")
    view._clock_destination.addItem("same")
    view._clock_source.setCurrentText("same")
    view._clock_destination.setCurrentText("same")
    view._clock_enabled.setChecked(True)
    assert view.clock_mirror is None
    assert "different" in view._clock_status.text()


def test_routing_view_supports_multiple_clock_lines():
    view = MidiRoutingView()
    view._clock_source.addItems(["clock-in", "other-in"])
    view._clock_destination.addItems(["clock-out", "other-out"])
    view._clock_source.setCurrentText("clock-in")
    view._clock_destination.setCurrentText("clock-out")
    view._clock_enabled.setChecked(True)
    assert len(view._clocks) == 1
    view._clock_source.setCurrentText("other-in")
    view._clock_destination.setCurrentText("other-out")
    view._add_clock_route()
    assert len(view._clocks) == 2
    assert view._clock_table.rowCount() == 2


def test_routing_view_exposes_virtual_serato_clock_source():
    view = MidiRoutingView()
    view._serato_virtual_checkbox.setChecked(True)
    assert view._clock_source.currentText() == SERATO_CLOCK_INPUT_NAME
    assert view._routing_session._virtual_input_ids == frozenset({SERATO_CLOCK_INPUT_NAME})
    assert any("does not emit standard MIDI Clock" in label.text() for label in view.findChildren(QLabel))
    view._serato_virtual_checkbox.setChecked(False)
    assert view._clock_source.findText(SERATO_CLOCK_INPUT_NAME) < 0


def test_routing_view_exposes_clock_waiting_indicator_when_not_started():
    view = MidiRoutingView()
    view._clock_source.addItem(SERATO_CLOCK_INPUT_NAME)
    view._clock_destination.addItem("MIDI4x4 Midi Out 1")
    view._clock_source.setCurrentText(SERATO_CLOCK_INPUT_NAME)
    view._clock_destination.setCurrentText("MIDI4x4 Midi Out 1")
    view._clock_enabled.setChecked(True)
    view._refresh_clock_status()
    assert "disabled in Preferences" in view._clock_status.text()


def test_routing_view_reports_clock_inactive_after_session_starts_without_ticks():
    view = MidiRoutingView()
    view._clock_source.addItem("clock-in")
    view._clock_destination.addItem("clock-out")
    view._clock_source.setCurrentText("clock-in")
    view._clock_destination.setCurrentText("clock-out")
    view._clock_enabled.setChecked(True)
    view.set_routing_enabled(True)
    view._routing_session.running = True
    view._refresh_clock_status()
    assert "CLOCK INACTIVE" in view._clock_status.text()


def test_routing_view_reports_link_clock_configuration_when_link_is_selected():
    class FakeLinkFollower:
        started_here = False
        waiting_for_bar = False
        source_port_id = ABLETON_LINK_CLOCK_SOURCE_NAME
        destination_port_ids = ("MIDI4x4 Midi Out 1",)

        def clock_active(self, _now):
            return False

    view = MidiRoutingView()
    view._clock_enabled.blockSignals(True)
    view._clock_enabled.setChecked(True)
    view._clock_enabled.blockSignals(False)
    view.set_routing_enabled(True)
    view._link_followers = [FakeLinkFollower()]
    view._routing_session.running = True
    view._refresh_clock_status()
    assert view._clock_status.text().startswith("READY")  # not started yet: ready, not broken
    assert "source port not open" not in view._clock_status.text()
    assert "start playback" in view._clock_status.toolTip()


def test_routing_view_diagnoses_serato_and_link_routes_independently():
    """A Link follower being configured must not swallow an unrelated, genuine
    problem with a separately-configured Serato Clock route (regression for a
    real hardware session where the combined status only ever said "no Link
    beats", hiding that Serato's virtual Clock port was never opened)."""

    class FakeLinkFollower:
        started_here = False
        waiting_for_bar = False
        source_port_id = ABLETON_LINK_CLOCK_SOURCE_NAME
        destination_port_ids = ("MIDI4x4 Midi Out 1",)

        def clock_active(self, _now):
            return False

    view = MidiRoutingView()
    view._clock_enabled.blockSignals(True)
    view._clock_enabled.setChecked(True)
    view._clock_enabled.blockSignals(False)
    view.set_routing_enabled(True)
    view._clocks = [MidiClockMirror(SERATO_CLOCK_INPUT_NAME, ["MIDI4x4 Midi Out 2"])]
    view._link_followers = [FakeLinkFollower()]
    view._routing_session.running = True
    view._refresh_clock_status()
    text = view._clock_status.text()
    assert "CLOCK INACTIVE" in text
    assert SERATO_CLOCK_INPUT_NAME in text
    assert "source port not open" in text  # the Serato route's own diagnosis
    assert ABLETON_LINK_CLOCK_SOURCE_NAME in text
    assert "no Link beats received" in text
    assert "Serato diagnostic" in view._clock_status.toolTip()
    assert "press Play in Serato" in view._clock_status.toolTip()


def _view_with_one_route():
    view = MidiRoutingView()
    view._source_combo.addItem("in")
    view._destination_combo.addItem("out")
    view._source_combo.setCurrentText("in")
    view._destination_combo.setCurrentText("out")
    view._add_route()
    return view


def test_edit_transform_button_disabled_without_selection():
    view = _view_with_one_route()
    assert not view._edit_transform_button.isEnabled()
    view._routes_table.setCurrentCell(0, 0)
    assert view._edit_transform_button.isEnabled()


class _FakeTransformDialog:
    """Plain stand-in for MidiRouteTransformDialog — avoids MagicMock's
    auto-generated attribute graph, which was observed to outlive the test
    and crash native Qt cleanup when combined with many later widget
    creations (e.g. the full test_main_window.py suite)."""

    def __init__(self, exec_result, transform=None):
        self._exec_result = exec_result
        self._transform = transform

    def __call__(self, _current_transform, _parent=None, ensure_listening=None):
        return self

    def exec(self):
        return self._exec_result

    def result_transform(self):
        return self._transform


def test_edit_transform_updates_route_and_table():
    view = _view_with_one_route()
    view._routes_table.setCurrentCell(0, 0)
    transform = MidiValueTransform(channel_override=3, invert_data2=True)
    fake_dialog = _FakeTransformDialog(QDialog.DialogCode.Accepted, transform)
    with patch("djmidi.gui.midi_routing_view.MidiRouteTransformDialog", fake_dialog):
        view._edit_selected_transform()
    assert view.router.routes[0].transform == transform
    assert view._routes_table.item(0, 2).text() == "Ch 3, invert"
    assert view._edit_transform_button.isEnabled()


def test_edit_transform_cancelled_leaves_route_unchanged():
    view = _view_with_one_route()
    view._routes_table.setCurrentCell(0, 0)
    fake_dialog = _FakeTransformDialog(QDialog.DialogCode.Rejected)
    with patch("djmidi.gui.midi_routing_view.MidiRouteTransformDialog", fake_dialog):
        view._edit_selected_transform()
    assert view.router.routes[0].transform is None
    assert view._routes_table.item(0, 2).text() == "—"


def test_route_dict_round_trips_with_and_without_transform():
    plain = MidiRoute("in", "out")
    assert _route_from_dict(_route_to_dict(plain)) == plain
    transformed = MidiRoute(
        "in", "out", transform=MidiValueTransform(channel_override=2, data1_offset=-3, invert_data2=True)
    )
    assert _route_from_dict(_route_to_dict(transformed)) == transformed


def test_load_json_list_tolerates_missing_or_malformed_values():
    assert _load_json_list("") == []
    assert _load_json_list(None) == []
    assert _load_json_list("not json") == []
    assert _load_json_list(json.dumps({"a": 1})) == []
    assert _load_json_list(json.dumps([1, 2])) == [1, 2]


def test_transform_dict_helpers_reject_non_dict_and_none():
    assert _transform_from_dict(None) is None
    assert _transform_from_dict("nope") is None
    assert _transform_to_dict(None) is None


def test_save_state_and_restore_state_round_trip_routes_and_ports(tmp_path):
    settings = _ini_settings(tmp_path)
    view = MidiRoutingView()
    view._source_combo.addItem("in")
    view._destination_combo.addItem("out")
    view._source_combo.setCurrentText("in")
    view._destination_combo.setCurrentText("out")
    transform = MidiValueTransform(channel_override=4)
    view._router.add_route(MidiRoute("in", "out", transform=transform))
    view._refresh_routes_table()
    view.save_state(settings)

    restored = MidiRoutingView()
    restored._source_combo.addItem("in")
    restored._destination_combo.addItem("out")
    restored.restore_state(settings)

    assert restored._source_combo.currentText() == "in"
    assert restored._destination_combo.currentText() == "out"
    assert restored.router.routes == (MidiRoute("in", "out", transform=transform),)
    assert restored._routes_table.rowCount() == 1


def test_save_state_and_restore_state_round_trip_clock_configuration(tmp_path):
    settings = _ini_settings(tmp_path)
    view = MidiRoutingView()
    view._clock_source.addItem("clock-in")
    view._clock_destination.addItem("clock-out")
    view._clock_source.setCurrentText("clock-in")
    view._clock_destination.setCurrentText("clock-out")
    view._clock_enabled.setChecked(True)
    assert len(view._clocks) == 1
    view.save_state(settings)

    restored = MidiRoutingView()
    restored._clock_source.addItem("clock-in")
    restored._clock_destination.addItem("clock-out")
    restored.restore_state(settings)

    assert restored._clock_enabled.isChecked() is True
    assert [(c.source_port_id, c.destination_port_ids) for c in restored._clocks] == [
        ("clock-in", ("clock-out",))
    ]
    assert restored._clock_source.currentText() == "clock-in"
    assert restored._clock_destination.currentText() == "clock-out"
    assert restored._clock_table.rowCount() == 1


def test_save_state_and_restore_state_round_trip_serato_virtual_input(tmp_path):
    settings = _ini_settings(tmp_path)
    view = MidiRoutingView()
    view._serato_virtual_checkbox.setChecked(True)
    view.save_state(settings)

    restored = MidiRoutingView()
    restored.restore_state(settings)
    assert restored._serato_virtual_checkbox.isChecked() is True
    assert restored._clock_source.currentText() == SERATO_CLOCK_INPUT_NAME


def test_save_state_and_restore_state_round_trip_link_followers(tmp_path):
    settings = _ini_settings(tmp_path)
    view = MidiRoutingView()
    view._clock_enabled.blockSignals(True)
    view._clock_enabled.setChecked(True)
    view._clock_enabled.blockSignals(False)
    view._link_followers = [SimpleNamespace(destination_port_ids=("out-a", "out-b"))]
    view.save_state(settings)

    class FakeFollower:
        started_here = False
        waiting_for_bar = False
        def __init__(self, destinations, _provider):
            self.destination_port_ids = tuple(destinations)
            self.source_port_id = ABLETON_LINK_CLOCK_SOURCE_NAME

    with (
        patch("djmidi.gui.midi_routing_view.LinkClockFollower", FakeFollower),
        patch("djmidi.gui.midi_routing_view.AalinkStateProvider"),
    ):
        restored = MidiRoutingView()
        restored.restore_state(settings)
    assert len(restored._link_followers) == 1
    assert restored._link_followers[0].destination_port_ids == ("out-a", "out-b")


def test_restore_state_skips_link_follower_when_backend_unavailable(tmp_path):
    settings = _ini_settings(tmp_path)
    view = MidiRoutingView()
    view._clock_enabled.blockSignals(True)
    view._clock_enabled.setChecked(True)
    view._clock_enabled.blockSignals(False)
    view._link_followers = [SimpleNamespace(destination_port_ids=("out-a",))]
    view.save_state(settings)

    with patch(
        "djmidi.gui.midi_routing_view.AalinkStateProvider",
        side_effect=LinkBackendUnavailable("nope"),
    ):
        restored = MidiRoutingView()
        restored.restore_state(settings)
    assert restored._link_followers == []


def test_restore_state_skips_invalid_saved_route_and_clock_entries(tmp_path):
    settings = _ini_settings(tmp_path)
    settings.beginGroup("midiRouting")
    settings.setValue("routes", json.dumps([{"source": "in"}]))
    settings.setValue("clocks", json.dumps([{"source": "same", "destinations": ["same"]}]))
    settings.endGroup()

    view = MidiRoutingView()
    view.restore_state(settings)
    assert view.router.routes == ()
    assert view._clocks == []


# ─── theme ──────────────────────────────────────────────────────────────────


def test_routing_view_and_clock_panel_restyle_live_on_a_theme_switch():
    """_apply_dj_style used to set a literal hardcoded copy of the dark
    palette, so this dock (and the MIDI Clock panel reparented from it)
    stayed dark even after picking Light in Preferences."""
    view = MidiRoutingView()
    try:
        theme.apply_theme(QApplication.instance(), "light")
        assert theme.colors("light")["window_bg"] in view.styleSheet()
        assert theme.colors("light")["window_bg"] in view._clock_panel.styleSheet()
        assert theme.colors("dark")["window_bg"] not in view.styleSheet()

        theme.apply_theme(QApplication.instance(), "dark")
        assert theme.colors("dark")["window_bg"] in view.styleSheet()
        assert theme.colors("dark")["window_bg"] in view._clock_panel.styleSheet()
    finally:
        theme.apply_theme(QApplication.instance(), "dark")


def test_clock_intro_hint_label_restyles_live_on_a_theme_switch():
    """A per-widget inline stylesheet (the muted 'hint' shade) overrides the
    #midiToolsSurface QLabel cascade for this one label, so it needs its own
    explicit refresh -- not just whatever _apply_dj_style's cascade does."""
    from djmidi.gui import machine

    view = MidiRoutingView()
    assert machine.look_colours()["engrave"] in view._clock_intro.styleSheet()  # engraved on its faceplate
    machine.set_as_hardware(machine.CLOCK, False)  # shown as usual: the app's hint shade
    try:
        theme.apply_theme(QApplication.instance(), "light")
        assert theme.colors("light")["hint_text"] in view._clock_intro.styleSheet()

        theme.apply_theme(QApplication.instance(), "dark")
        assert theme.colors("dark")["hint_text"] in view._clock_intro.styleSheet()
    finally:
        theme.apply_theme(QApplication.instance(), "dark")


def test_idle_clock_status_restyles_live_on_a_theme_switch():
    """The 10ms routing-poll timer that normally recolors _clock_status only
    runs once routing has actually started, so the idle "Clock mirror
    disabled" state (the default) would otherwise only catch up on the next
    explicit clock action, not a theme switch -- _refresh_clock_status is
    reconnected to theme.signals.themeChanged directly to cover this and
    every other non-actively-polled status (see test below)."""
    view = MidiRoutingView()
    assert not view._clock_enabled.isChecked()
    try:
        theme.apply_theme(QApplication.instance(), "light")
        assert theme.colors("light")["disabled_text"] in view._clock_status.styleSheet()

        theme.apply_theme(QApplication.instance(), "dark")
        assert theme.colors("dark")["disabled_text"] in view._clock_status.styleSheet()
    finally:
        theme.apply_theme(QApplication.instance(), "dark")


def test_unconfigured_clock_status_background_restyles_live_on_a_theme_switch():
    """"Clock configured but routing is disabled in Preferences" is also not
    covered by the routing-poll timer (routing hasn't started yet) -- its
    semantic warning color must survive a live theme switch unchanged, but
    its background token must still update."""
    theme.apply_theme(QApplication.instance(), "dark")  # whatever an earlier test left
    view = MidiRoutingView()
    view._clock_source.addItem("clock-in")
    view._clock_destination.addItem("clock-out")
    view._clock_source.setCurrentText("clock-in")
    view._clock_destination.setCurrentText("clock-out")
    view._clock_enabled.setChecked(True)
    view._refresh_clock_status()
    warning_color = "#b26a00"
    assert warning_color in view._clock_status.styleSheet()
    assert theme.colors("dark")["header_bg"] in view._clock_status.styleSheet()

    try:
        theme.apply_theme(QApplication.instance(), "light")
        assert warning_color in view._clock_status.styleSheet()
        assert theme.colors("light")["header_bg"] in view._clock_status.styleSheet()
        assert theme.colors("dark")["header_bg"] not in view._clock_status.styleSheet()
    finally:
        theme.apply_theme(QApplication.instance(), "dark")


def test_clock_start_button_starts_and_stops_a_link_clock_on_the_next_bar():
    from djmidi.ableton_link import LinkClockFollower, LinkState

    class SeratoLink:
        def __init__(self):
            self.published = []

        def state_at(self, now):
            return LinkState(tempo=120.0, beat=1.0, playing=False)

        def publish_transport(self, is_playing):
            self.published.append(is_playing)

        def close(self):
            pass

    view = MidiRoutingView()
    view._clock_enabled.blockSignals(True)
    view._clock_enabled.setChecked(True)
    view._clock_enabled.blockSignals(False)
    view.set_routing_enabled(True)
    follower = LinkClockFollower(["MIDI4x4 Midi Out 1"], SeratoLink())
    view._link_followers = [follower]
    view._refresh_clock_status()
    assert not view.clock_start_button.isEnabled()  # routing not started
    view._routing_session.running = True
    view._refresh_clock_status()
    assert view.clock_start_button.isEnabled()
    view.clock_start_button.click()
    assert follower.waiting_for_bar
    assert "starting on the next bar" in view._clock_status.text()
    assert view.clock_start_button.text() == "Stop the clock"
    view.clock_start_button.click()
    assert not follower.started_here
    assert view.clock_start_button.text() == "Start the clock on the next bar"
    view._routing_session.running = False


def test_a_clock_route_without_link_follows_taps_or_the_sound(tmp_path):
    """MIDI Clock without Ableton Link: tap the tempo or let the app hear it; the route is kept on restart."""
    import numpy as np

    from djmidi.tempo_source import (
        AUTO_CLOCK_SOURCE_NAME,
        LISTENING_CLOCK_SOURCE_NAME,
        TAP_CLOCK_SOURCE_NAME,
    )

    class FakeInput:
        closed = False

        def read(self):
            return np.zeros((960, 2), dtype=np.float32)

        def close(self):
            self.closed = True

    class FakeBackend:
        def __init__(self):
            self.opened = []

        def inputs(self):
            return ["Booth out"]

        def open_input(self, name):
            self.opened.append(name)
            return FakeInput()

    backend = FakeBackend()
    view = MidiRoutingView()
    view.audio_backend_factory = lambda: backend
    assert view._clock_source.findText(AUTO_CLOCK_SOURCE_NAME) >= 0
    assert view.tap_button.isHidden()  # only for the sources without Link
    view._clock_destination.addItem("Synth")
    view._clock_destination.setCurrentText("Synth")
    view._clock_source.setCurrentText(TAP_CLOCK_SOURCE_NAME)
    assert not view.tap_button.isHidden() and view.sound_combo.isHidden()
    view._clock_enabled.setChecked(True)
    view._add_clock_route()
    [follower] = view._link_followers
    assert follower.source_port_id == TAP_CLOCK_SOURCE_NAME and follower.provider is view._tap_source
    for beat in range(3):
        view._tap_source.tap(100.0 + beat * 0.5)
    assert abs(view._tap_source.tempo - 120.0) < 1e-6

    view._clock_source.setCurrentText(LISTENING_CLOCK_SOURCE_NAME)
    assert not view.sound_combo.isHidden() and not view.one_button.isHidden()
    view._add_clock_route()
    assert backend.opened == ["Booth out"] and view._listening_source is not None
    view._feed_listening()  # the sound goes to the listening clock
    assert not view.mark_one()  # silence: no beat heard yet
    settings = _ini_settings(tmp_path)
    view.save_state(settings)
    view.shutdown()
    restored = MidiRoutingView()
    restored.audio_backend_factory = lambda: FakeBackend()
    restored.restore_state(settings)
    assert [f.source_port_id for f in restored._link_followers] == [TAP_CLOCK_SOURCE_NAME, LISTENING_CLOCK_SOURCE_NAME]
    restored.shutdown()


def test_the_app_as_clock_master_sends_the_tempo_you_set(tmp_path):
    """Clock master: pick "Tempo you set", type the BPM (or tap it); kept on restart."""
    from djmidi.tempo_source import SET_TEMPO_CLOCK_SOURCE_NAME

    view = MidiRoutingView()
    assert view.tempo_spin.isHidden()
    view._clock_destination.addItem("Synth")
    view._clock_destination.setCurrentText("Synth")
    view._clock_source.setCurrentText(SET_TEMPO_CLOCK_SOURCE_NAME)
    assert not view.tempo_spin.isHidden() and not view.one_button.isHidden() and view.sound_combo.isHidden()
    view._clock_enabled.setChecked(True)
    view._add_clock_route()
    [follower] = view._link_followers
    assert follower.source_port_id == SET_TEMPO_CLOCK_SOURCE_NAME and follower.provider is view._set_tempo_source
    view.tempo_spin.setValue(126.5)
    assert view._set_tempo_source.tempo == 126.5
    import time

    start = time.monotonic() - 60.0  # a minute before the real tap below, whatever the machine's uptime
    for beat in range(3):
        view._tap_source.tap(start + beat * 0.5)
    view.tap()  # a fourth tap long after: a new run, no tempo yet
    assert view.tempo_spin.value() == 126.5
    view._tap_source.tap()
    assert view.mark_one()
    settings = _ini_settings(tmp_path)
    view.save_state(settings)
    view.shutdown()
    restored = MidiRoutingView()
    restored.restore_state(settings)
    assert restored.tempo_spin.value() == 126.5
    assert [f.source_port_id for f in restored._link_followers] == [SET_TEMPO_CLOCK_SOURCE_NAME]
    restored.shutdown()


def test_the_click_plays_on_the_beat_of_the_clock_source():
    import numpy as np

    from djmidi.click_track import PULSE
    from djmidi.tempo_source import TAP_CLOCK_SOURCE_NAME

    class FakeOutput:
        def __init__(self):
            self.written = []
            self.closed = False

        def free_frames(self):
            return 4800

        def queued_frames(self):
            return 0

        def write(self, samples):
            self.written.append(np.asarray(samples))

        def close(self):
            self.closed = True

    output = FakeOutput()

    class FakeBackend:
        def inputs(self):
            return []

        def outputs(self):
            return ["Headphones"]

        def open_output(self, name):
            assert name == "Headphones"
            return output

    view = MidiRoutingView()
    view.audio_backend_factory = FakeBackend
    view._clock_destination.addItem("Synth")
    view._clock_destination.setCurrentText("Synth")
    view._clock_source.setCurrentText(TAP_CLOCK_SOURCE_NAME)
    view._clock_enabled.setChecked(True)
    view._add_clock_route()
    view.click_sound_combo.setCurrentIndex(view.click_sound_combo.findData(PULSE))
    view.click_box.setChecked(True)
    assert view._click_track is not None and view._click_track.provider is view._tap_source
    view._pump_click()
    assert output.written and not output.written[-1].any()  # no tempo yet: silence, not a guess
    view._tap_source.tap()
    view._tap_source.tap()  # ready from now on
    view._pump_click()
    assert output.written[-1].shape[1] == 2
    view.click_box.setChecked(False)
    assert output.closed and view._click_track is None
    view.shutdown()


def test_a_clock_nobody_started_says_ready_not_inactive():
    """Seen live: routing on, Link followed, but the red 'no Link beats received' hid the missing click
    on 'Start the clock on the next bar' (Serato's Link never says Play)."""

    class Provider:
        heard = True

        def ready(self, _now):
            return self.heard

    class Follower:
        started_here = False
        waiting_for_bar = False
        source_port_id = ABLETON_LINK_CLOCK_SOURCE_NAME
        destination_port_ids = ("MIDI4x4 Midi Out 1",)
        provider = Provider()

        def clock_active(self, _now):
            return False

    view = MidiRoutingView()
    view._clock_enabled.blockSignals(True)
    view._clock_enabled.setChecked(True)
    view._clock_enabled.blockSignals(False)
    view.set_routing_enabled(True)
    view._link_followers = [Follower()]
    view._routing_session.running = True
    view._refresh_clock_status()
    assert view._clock_status.text().startswith("READY") and "Start the clock on the next bar" in view._clock_status.text()
    Follower.provider.heard = False
    view._refresh_clock_status()
    assert view._clock_status.text().startswith("WAITING FOR A BEAT")


def test_every_clock_route_shares_one_link_session():
    """Four Electribes = four routes: they used to open four Link sessions whose Start/Stop reached each
    other, so the machines kept restarting (seen live, 2026-12-09)."""
    from djmidi.tempo_source import AUTO_CLOCK_SOURCE_NAME

    made = []

    class FakeProvider:
        closed = False

        def __init__(self):
            made.append(self)

        def num_peers(self):
            return 0

        def close(self):
            self.closed = True

    with patch("djmidi.gui.midi_routing_view.AalinkStateProvider", FakeProvider):
        view = MidiRoutingView()
        view._clock_enabled.blockSignals(True)
        view._clock_enabled.setChecked(True)
        view._clock_enabled.blockSignals(False)
        for out in ("MIDI4x4 Midi Out 1", "MIDI4x4 Midi Out 2", "MIDI4x4 Midi Out 3"):
            view._clock_destination.addItem(out)
            view._clock_destination.setCurrentText(out)
            view._clock_source.setCurrentText(AUTO_CLOCK_SOURCE_NAME if out.endswith("1") else ABLETON_LINK_CLOCK_SOURCE_NAME)
            view._add_clock_route()
        assert len(view._link_followers) == 3 and len(made) == 1  # one Link session for all
        view._link_followers[0].close()
        assert not made[0].closed  # closing a route keeps the shared session
        view.shutdown()
        assert made[0].closed


def test_top_depart_a_learned_cue_starts_every_clock_route_on_the_next_bar(tmp_path):
    from djmidi.midi_io import MidiEvent

    started = []

    class Follower:
        def __init__(self, port):
            self.destination_port_ids = (port,)
            self.source_port_id = ABLETON_LINK_CLOCK_SOURCE_NAME
            self.started_here = False
            self.waiting_for_bar = False

        def start_on_next_bar(self, **_kwargs):
            self.waiting_for_bar = True
            started.append(self.destination_port_ids[0])

        def clock_active(self, _now):
            return False

    def cue(port, velocity="127", note="12"):
        return MidiEvent("in", "1", "Note On", note, velocity, 0.0, port)

    view = MidiRoutingView()
    view.set_routing_enabled(True)
    listened = []
    view.ensure_listening = lambda: listened.append(True)
    view._link_followers = [Follower(f"MIDI4x4 Midi Out {n}") for n in (1, 2, 3, 4)]
    view._routing_session.running = True
    assert not view.feed_event(cue("XDJ-XZ (1)"))  # off: nothing learned, nothing started
    view.learn_start_control()
    assert listened and view.top_depart_box.isChecked()
    assert view.feed_event(cue("XDJ-XZ (1)"))  # learned: the press is taken
    assert "XDJ-XZ (1)" in view.top_label.text()
    view.learn_start_control()
    view.feed_event(cue("DDJ-XP2", note="20"))
    assert not view.feed_event(cue("XDJ-XZ (1)", velocity="0"))  # a release starts nothing
    assert not started
    assert not view.feed_event(cue("DDJ-XP2", note="20"))  # a learned press: not taken, but...
    assert started == [f"MIDI4x4 Midi Out {n}" for n in (1, 2, 3, 4)]  # ...every Electribe starts
    view.feed_event(cue("XDJ-XZ (1)"))
    assert len(started) == 4  # already starting: a second CUE doesn't restart them
    settings = _ini_settings(tmp_path)
    view.save_state(settings)
    restored = MidiRoutingView()
    restored.restore_state(settings)
    assert len(restored.top_depart.triggers) == 2 and restored.top_depart_box.isChecked()


def test_the_clock_panel_buttons_fit_a_narrow_dock():
    """Buttons as wide as their text, wrapping; long names shrink: the dock needs no sideways scroll."""
    view = MidiRoutingView()
    panel = view.take_clock_panel()
    assert panel.minimumSizeHint().width() <= 380
    assert view.tap_button.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Maximum
    view.shutdown()


def test_routing_off_shows_one_action_and_simple_mode_hides_clock_notes():
    from djmidi.gui import simple_mode
    from djmidi.gui.midi_routing_view import MidiRoutingView

    view = MidiRoutingView()
    view.set_routing_enabled(False)
    assert view._routing_button.isHidden() and not view.routing_off_banner.isHidden()
    view.set_routing_enabled(True)
    assert not view._routing_button.isHidden()
    simple_mode.apply(False)
    assert not any("Clock synchronization" in label.text() and not label.isHidden()
                   for label in view.findChildren(QLabel))


def test_saved_clock_routes_start_at_launch_only_when_asked_and_allowed(monkeypatch):
    """2026-12-19: the Electribes ran on their own tempos because nobody clicked Start routing."""
    from djmidi.gui.main_window import MainWindow
    from djmidi.plugins.preferences import PluginPreferences

    assert PluginPreferences().clock_at_launch is False
    assert PluginPreferences.from_json(PluginPreferences(clock_at_launch=True).to_json()).clock_at_launch is True

    from djmidi.gui import midi_routing_view as module

    view = MidiRoutingView()
    started = []
    monkeypatch.setattr(view._routing_session, "start", lambda: started.append(True))
    monkeypatch.setattr(view._routing_session, "set_virtual_output_ids", lambda ids: None)
    monkeypatch.setattr(module, "list_output_ports", lambda: ["MIDI4x4 Midi Out 2"])
    view.set_routing_enabled(True)
    assert view.start_clock_at_launch() is False and started == []  # no clock route saved
    view._clocks.append(MidiClockMirror("clock-in", ["MIDI4x4 Midi Out 2"]))
    view.set_routing_enabled(False)
    assert view.start_clock_at_launch() is False and started == []  # routing off in Preferences
    view.set_routing_enabled(True)
    assert view.start_clock_at_launch() is True and started == [True]
    assert view._clock_routing_button.text() == "Stop routing"
    view._routing_timer.stop()

    window = MainWindow()
    calls = []
    monkeypatch.setattr(window.midi_routing_view, "start_clock_at_launch", lambda: calls.append(True) or True)
    window.preferences.auto_sync_on_startup = False
    window._start_controller_sync()
    assert calls == []
    window.preferences.clock_at_launch = True
    window._start_controller_sync()
    assert calls == [True] and "MIDI Clock sent" in window.statusBar().currentMessage()
    window.close()


def test_the_ticks_a_machine_was_moved_by_are_kept_across_launches_and_routes(tmp_path):
    from djmidi.tempo_source import SET_TEMPO_CLOCK_SOURCE_NAME

    settings = _ini_settings(tmp_path)
    settings.beginGroup("midiRouting")
    settings.setValue("linkFollowers", json.dumps([{"source": SET_TEMPO_CLOCK_SOURCE_NAME, "destinations": ["electribe"]}]))
    settings.endGroup()
    view = MidiRoutingView()
    view.restore_state(settings)
    [follower] = view._link_followers
    assert follower.beat_offset == 0
    follower.nudge(2)  # ◀/▶ Tick in the Live Dashboard
    view.save_state(settings)

    again = MidiRoutingView()
    again.restore_state(settings)
    [follower] = again._link_followers
    assert follower.beat_offset == 2 / 24 and again.clock_offsets() == {"electribe": 2 / 24}
    # the route removed and made again for the same machine keeps its ticks
    again._clock_table.setCurrentCell(0, 0)
    again._remove_clock_route()
    assert again._link_followers == [] and again.clock_offsets() == {"electribe": 2 / 24}
    assert again._remembered_offset(
        SimpleNamespace(destination_port_ids=("electribe",), beat_offset=0.0)
    ).beat_offset == 2 / 24
    # ↻ Back on the 1 clears it
    third = MidiRoutingView()
    third.restore_state(settings)
    third._link_followers[0].resync()
    assert third.clock_offsets() == {}


def test_a_clock_whose_machines_were_off_at_launch_starts_when_they_appear(monkeypatch):
    """Seen live on 2026-12-28: the app launched before the MIDI4x4, the clock failed and never came back."""
    from djmidi.gui import midi_routing_view as module

    view = MidiRoutingView()
    view._clocks.append(MidiClockMirror("clock-in", ["MIDI4x4 Midi Out 2"]))
    view.set_routing_enabled(True)
    started = []

    def start():
        assert "MIDI4x4 Midi Out 2" in outputs  # 2027-01-01: no failed open (and its traceback) while it is off
        started.append(True)

    outputs: list[str] = []
    monkeypatch.setattr(view._routing_session, "start", start)
    monkeypatch.setattr(view._routing_session, "set_virtual_output_ids", lambda ids: None)
    monkeypatch.setattr(module, "list_output_ports", lambda: list(outputs))
    assert view.start_clock_at_launch() is False
    assert view._clock_port_timer.isActive()
    view._retry_clock_start()
    assert started == []  # still off
    outputs.append("MIDI4x4 Midi Out 2")
    view._retry_clock_start()
    assert started == [True] and not view._clock_port_timer.isActive()
    view._routing_timer.stop()


def test_routes_waiting_on_no_beat_can_follow_the_tempo_set_here():
    """2026-12-29: Link turned off before any beat was kept, the routes waited for ever on "Start on beat 3536"."""
    from djmidi.ableton_link import LinkClockFollower
    from djmidi.tempo_source import AUTO_CLOCK_SOURCE_NAME, SET_TEMPO_CLOCK_SOURCE_NAME

    view = MidiRoutingView()
    follower = LinkClockFollower(["MIDI4x4 Midi Out 1"], view._tempo_source(AUTO_CLOCK_SOURCE_NAME), source_port_id=AUTO_CLOCK_SOURCE_NAME)
    view._link_followers.append(follower)
    assert view.use_set_tempo() == 1
    assert follower.source_port_id == SET_TEMPO_CLOCK_SOURCE_NAME and follower.provider is view._set_tempo_source
    assert view.use_set_tempo() == 0  # nothing left to move
