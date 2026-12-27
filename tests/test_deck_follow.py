"""The DDJ-XP2 follows the XDJ-XZ's decks (2026-12-21): neither can be switched from outside, so the app moves the
XP2's messages to the XZ's deck and passes them on through a virtual port."""

import mido

from djmidi.deck_follow import FOLLOW_PORT_NAME, DeckFollow
from djmidi.deck_layers import DeckLayers


def test_the_xp2_pads_play_the_deck_the_xz_is_on_side_by_side():
    follow = DeckFollow()
    pad = [0x97, 0, 127]  # Note On, channel 8 = deck 1 pads
    assert follow.rewrite(pad) == pad  # the XZ on decks 1 and 2: unchanged
    assert follow.feed_leader("Control Change", 3, 102, 127)  # XZ left side to deck 3
    assert not follow.feed_leader("Control Change", 1, 102, 0)  # the "old deck" message changes nothing
    assert follow.rewrite(pad) == [0x9B, 0, 127]  # channel 12: deck 3 pads
    assert follow.rewrite([0x98, 5, 127]) == [0x9C, 5, 127]  # SHIFT pads 9 → 13
    assert follow.rewrite([0x99, 0, 127]) == [0x99, 0, 127]  # right side (deck 2 pads, ch 10) still on deck 2
    follow.feed_leader("Control Change", 4, 102, 127)
    assert follow.rewrite([0x99, 0, 127]) == [0x9D, 0, 127]  # deck 4 pads (ch 14)
    assert follow.rewrite([0xF0, 0, 0x20, 0x7F, 0xF7]) == [0xF0, 0, 0x20, 0x7F, 0xF7]  # SysEx untouched
    assert follow.rewrite([0x94, 3, 127]) == [0x94, 3, 127]  # not a deck channel (5): untouched
    follow.feed_leader("Control Change", 1, 102, 127)  # back to deck 1
    assert follow.rewrite([0x9B, 0, 127]) == [0x97, 0, 127]  # even the XP2's own deck 3 goes to the XZ's deck 1


def test_a_followed_controller_warns_only_while_its_lights_show_another_deck():
    layers = DeckLayers()
    layers.feed("XDJ-XZ (1)", "in", "Control Change", "3", "102", "127")
    layers.feed("DDJ-XP2", "in", "Note On", "1", "60", "127")
    layers.set_following({"DDJ-XP2"})
    assert "DDJ-XP2" not in layers.decks and not layers.differences()
    # Serato still lights the XP2 for its own deck 1 while its pads play the XZ's deck 3
    assert layers.lights_elsewhere() == [("left", "DDJ-XP2", 1, 3)]
    assert layers.alert() == "⚠ DDJ-XP2 plays deck 3 · its lights show deck 1\n→ switch DDJ-XP2 to deck 3"
    assert "lights (hot cue colours, pad modes) show deck 1" in layers.summary()
    # SHIFT + INT on the XP2 (captured 2026-12-27): Note 60 = 127 on the new deck's channel
    assert layers.feed("DDJ-XP2", "in", "Note On", "3", "60", "127")
    assert not layers.alert() and not layers.lights_elsewhere()
    layers.set_following(set())  # follow off: its own deck counts again
    assert layers.decks["DDJ-XP2"] == {"left": 3} and "DDJ-XP2" in layers.present


def test_a_follower_never_heard_switching_gives_no_lights_warning():
    layers = DeckLayers()
    layers.set_following({"DDJ-XP2"})
    layers.feed("XDJ-XZ (1)", "in", "Control Change", "3", "102", "127")
    layers.feed("DDJ-XP2", "in", "Note On", "8", "0", "127")  # a pad: no switch
    assert not layers.alert()


class _Input:
    def __init__(self, messages):
        self.messages = messages
        self.closed = False

    def iter_pending(self):
        pending, self.messages = self.messages, []
        return iter(pending)

    def close(self):
        self.closed = True


class _Output:
    def __init__(self):
        self.sent = []
        self.closed = False

    def send(self, message):
        self.sent.append(message.bytes())

    def close(self):
        self.closed = True


def test_the_follower_service_reads_both_and_sends_through_its_virtual_port():
    from djmidi.gui.deck_follower import DeckFollower

    xz = _Input([mido.Message("control_change", channel=2, control=102, value=127)])
    xp2 = _Input([mido.Message("note_on", channel=7, note=0, velocity=127)])
    out = _Output()
    opened = {}
    follower = DeckFollower(
        open_input=lambda name: opened.setdefault(name, {"XDJ-XZ (1)": xz, "DDJ-XP2": xp2}[name]),
        open_output=lambda name: opened.setdefault(name, out),
        input_names=lambda: ["XDJ-XZ (1)", "DDJ-XP2", FOLLOW_PORT_NAME, "CMD LC-1"],
        threaded=False,
        open_software_input=lambda name: _Input([]),
        output_names=list,
    )
    decks = []
    follower.decksChanged.connect(decks.append)
    follower.start()
    assert set(opened) == {FOLLOW_PORT_NAME, "XDJ-XZ (1)", "DDJ-XP2"}  # never its own port, never other controllers
    follower.poll()
    assert decks == [{"left": 3, "right": 2}]
    assert out.sent == [[0x9B, 0, 127]]  # the XP2 pad went to deck 3
    follower.stop()
    assert out.closed and xz.closed and xp2.closed and not follower.running


def test_the_preference_starts_and_stops_the_follow(monkeypatch):
    from djmidi.gui import deck_follower as module
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    started = []
    monkeypatch.setattr(module.DeckFollower, "start", lambda self: started.append(self))
    monkeypatch.setattr(module.DeckFollower, "stop", lambda self: started.remove(self))
    window.preferences.xp2_follows_xz = True
    window.apply_deck_follow(force=True)
    assert window.deck_follower is not None and started
    assert "DDJ-XP2" in window.live_monitor_view.deck_layers.following
    window.preferences.xp2_follows_xz = False
    window.apply_deck_follow(force=True)
    assert window.deck_follower is None and not started
    assert not window.live_monitor_view.deck_layers.following


def test_the_deck_alert_offers_to_let_the_xp2_follow_and_one_yes_turns_it_on(monkeypatch):
    from djmidi.gui import main_window as module
    from djmidi.gui.live_monitor import LiveMonitorView
    from djmidi.gui.main_window import MainWindow
    from djmidi.midi_io import MidiEvent

    window = MainWindow()
    view = window.live_monitor_view
    assert isinstance(view, LiveMonitorView) and view.follow_button.isHidden()
    view._update_decks(MidiEvent("in", "1", "Note On", "60", "127", 0.0, "DDJ-XP2"))
    view._update_decks(MidiEvent("in", "3", "Control Change", "102", "127", 0.0, "XDJ-XZ (1)"))
    assert view.deck_alert and not view.follow_button.isHidden()  # the fix, next to the warning
    monkeypatch.setattr(module.QMessageBox, "question", lambda *_args, **_kw: module.QMessageBox.StandardButton.Yes)
    applied = []
    monkeypatch.setattr(window, "apply_deck_follow", lambda: applied.append(True) or view.set_following({"DDJ-XP2"}))
    view.follow_button.click()
    assert window.preferences.xp2_follows_xz and applied
    assert view.follow_button.isHidden()
    assert view.deck_alert.startswith("⚠ DDJ-XP2 plays deck 3 · its lights show deck 1")  # what's left to do


def test_the_follower_reads_on_its_own_thread_so_a_busy_window_never_holds_a_pad_back():
    import time

    from djmidi.gui.deck_follower import DeckFollower

    xp2 = _Input([mido.Message("note_on", channel=7, note=0, velocity=127)])
    out = _Output()
    follower = DeckFollower(
        open_input=lambda name: xp2,
        open_output=lambda name: out,
        input_names=lambda: ["DDJ-XP2"],
        open_software_input=lambda name: _Input([]),
        output_names=list,
    )
    follower.start()
    deadline = time.monotonic() + 2
    while not out.sent and time.monotonic() < deadline:  # the window's loop never runs here
        time.sleep(0.005)
    follower.stop()
    assert out.sent == [[0x97, 0, 127]]  # deck 1 pad, the XZ still on decks 1/2


def test_serato_lights_come_back_to_the_xp2_and_a_sync_presses_in_serato():
    from djmidi.gui.deck_follower import DeckFollower

    xz = _Input([mido.Message("control_change", channel=2, control=102, value=127)])  # left side on deck 3
    serato = _Input([mido.Message("note_on", channel=11, note=64, velocity=127)])  # Serato lights deck 3's pad
    to_serato, to_xp2 = _Output(), _Output()
    follower = DeckFollower(
        open_input=lambda name: xz,
        open_output=lambda name: to_serato,
        input_names=lambda: ["XDJ-XZ (1)"],
        threaded=False,
        open_software_input=lambda name: serato,
        output_names=lambda: ["DDJ-XP2", FOLLOW_PORT_NAME],
        open_controller_output=lambda name: to_xp2,
    )
    follower.start()
    follower.poll()
    assert to_xp2.sent == [[0x97, 64, 127]]  # on the XP2's own pad
    assert follower.press_in_software([[0x97, 64, 127], [0x97, 65, 127]]) == 2  # 64 is lit: only 65, pressed
    assert to_serato.sent == [[0x9B, 65, 127], [0x9B, 65, 0]]
    follower.stop()
    assert serato.closed and to_xp2.closed


def test_a_sync_of_the_following_xp2_presses_in_serato_and_other_controllers_still_get_their_lights(monkeypatch):
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    pressed = []

    class _Follower:
        follow = DeckFollow()

        def press_in_software(self, messages):
            pressed.extend(messages)
            return len(messages)

    window.deck_follower = _Follower()
    lit = []
    monkeypatch.setattr(
        "djmidi.midi_io.open_midi_output",
        lambda port: __import__("contextlib").nullcontext(lambda **kw: lit.append((port, kw["data1"]))),
    )
    xp2 = ControllerSyncSet("DDJ-XP2", "DDJ-XP2", (SyncMessage.create("Note On", 5, 112, 127),))
    lc1 = ControllerSyncSet("CMD LC-1", "CMD LC-1", (SyncMessage.create("Note On", 8, 16, 1),))
    window._run_sync([xp2, lc1], ["DDJ-XP2", "CMD LC-1"])
    assert pressed == [[0x94, 112, 127]]  # to Serato, which turns EFFECT 1 on and lights it
    assert lit == [("CMD LC-1", 16)]  # the LC-1 isn't relayed: its light as before
    window.deck_follower = None
    window.close()


def test_a_sync_of_the_xz_lights_it_and_presses_sync_in_serato_too(monkeypatch, tmp_path):
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    to_serato = []

    class _Follower:
        follow = DeckFollow()

        def send_to_software(self, messages):
            to_serato.extend(messages)
            return len(messages)

    window.deck_follower = _Follower()
    lit = []
    monkeypatch.setattr(
        "djmidi.midi_io.open_midi_output",
        lambda port: __import__("contextlib").nullcontext(lambda **kw: lit.append((port, kw["data1"], kw["data2"]))),
    )
    xz = ControllerSyncSet(
        "XDJ-XZ",
        "XDJ-XZ (1)",
        (SyncMessage.create("Note On", 1, 31, 127), SyncMessage.create("Note On", 1, 31, 0)),
    )
    window._run_sync([xz], ["XDJ-XZ (1)"])
    assert lit == [("XDJ-XZ (1)", 31, 127), ("XDJ-XZ (1)", 31, 0)]
    assert to_serato == [[0x9F, 96, 127]]  # SYNC deck 1 on, in Serato

    (tmp_path / "mine.xml").write_text('<midi app=" 5.1.0.25">\n</midi>\n', encoding="utf-8")
    monkeypatch.setattr("djmidi.gui.main_window.QMessageBox.information", lambda *args: None)
    path = window.add_serato_presses("mine", tmp_path)
    assert path is not None and path.name == "mine + DJ MIDI Studio.xml"
    window.deck_follower = None
    window.close()
