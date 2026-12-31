"""MIDI Clock without Ableton Link: the beat from the sound, from taps, or the first one ready."""

from dataclasses import dataclass

import numpy as np

from djmidi.ableton_link import LinkClockFollower
from djmidi.remote_mix.beat_clock import ListeningClock
from djmidi.tempo_source import AutoSource, LinkSource, ListeningSource, TapSource


@dataclass
class _Heard:
    tempo: float
    beat: float


class _FakeListening:
    """A ListeningClock that hears 120 BPM from t = 0 once `locked`."""

    def __init__(self):
        self.locked = False
        self.reading = None

    def snapshot(self, now):
        return _Heard(120.0, 0.3 + now * 2.0) if self.locked else None


def test_taps_give_the_tempo_and_the_first_tap_is_the_one():
    taps = TapSource()
    assert not taps.ready(0.0) and taps.state_at(0.0).tempo > 0  # the follower always needs a tempo
    for beat in range(4):
        taps.tap(10.0 + beat * 0.5)  # 120 BPM
    assert abs(taps.tempo - 120.0) < 1e-6 and taps.ready(12.0)
    assert abs(taps.state_at(11.5).beat - 3.0) < 1e-9  # the 4th tap is beat 3: the first was the "1"
    assert abs(taps.state_at(12.0).beat - 4.0) < 1e-9  # next bar line, one beat later
    taps.tap(20.0)  # after a pause: a new run, this tap is the "1"
    assert taps.tempo is None and not taps.ready(20.0)
    taps.tap(20.6)
    assert abs(taps.tempo - 100.0) < 1e-6 and abs(taps.state_at(20.6).beat - 1.0) < 1e-9


def test_the_sound_gives_the_beat_and_the_dj_says_where_the_one_is():
    heard = _FakeListening()
    source = ListeningSource(heard)
    assert not source.ready(1.0) and not source.mark_one(1.0)
    heard.locked = True
    assert source.ready(1.0) and abs(source.state_at(1.0).beat - 2.3) < 1e-9
    assert source.mark_one(1.0)  # the nearest beat (2) becomes a bar line
    assert abs(source.state_at(1.0).beat - 0.3) < 1e-9 and abs(source.state_at(1.85).beat - 2.0) < 1e-9
    assert not source.state_at(1.0).playing  # never says Play: the clock starts with its button


def test_a_real_listening_clock_locks_on_a_click_track():
    rate = 48_000
    clock = ListeningClock(rate, clock=lambda: 0.0)
    samples = np.zeros(rate * 6, dtype=np.float32)
    for beat in range(12):  # 120 BPM, a short low thump each beat
        start = int(beat * 0.5 * rate)
        samples[start : start + 2400] = np.sin(np.arange(2400) * 2 * np.pi * 60 / rate) * np.linspace(1, 0, 2400)
    clock.feed(samples, at=6.0)
    source = ListeningSource(clock)
    assert source.ready(6.0) and abs(source.state_at(6.0).tempo - 120.0) < 2.0


def test_auto_takes_link_first_then_the_sound_then_taps_and_keeps_counting():
    class _Link:
        peers = 0

        def num_peers(self):
            return self.peers

        def state_at(self, now):
            from djmidi.ableton_link import LinkState

            return LinkState(128.0, 100.0 + now * 128 / 60, False)

        def publish_transport(self, is_playing):
            pass

        def close(self):
            pass

    link, heard, taps = _Link(), _FakeListening(), TapSource()
    auto = AutoSource([LinkSource(link), ListeningSource(heard), taps])
    assert not auto.ready(0.0) and "Waiting" in auto.describe(0.0)
    taps.tap(0.0)
    taps.tap(0.5)
    assert auto.ready(0.5) and "taps" in auto.describe(0.5)
    tapped = auto.state_at(0.5).beat
    heard.locked = True  # the sound is heard: it takes over, the count goes on (no jump back)
    assert "sound" in auto.describe(0.5)
    assert abs(auto.state_at(0.5).beat - tapped) < 0.5
    link.peers = 1  # Serato's Link appears: Link wins
    assert "Link" in auto.describe(0.6) and auto.state_at(0.6).tempo == 128.0

    follower = LinkClockFollower(["out"], auto)
    sent = []
    follower.start_on_next_bar(now=0.6)
    for step in range(60, 300):
        follower.poll(lambda _d, message: sent.append(message.data), now=step * 0.01)
    assert sent[0] == b"\xfa" and sent.count(b"\xf8") > 40  # MIDI Clock from the auto source


def test_the_tempo_you_set_keeps_the_beat_when_it_changes():
    from djmidi.tempo_source import SetTempoSource

    source = SetTempoSource(120.0, now=lambda: 0.0)
    assert source.ready(0.0) and source.state_at(1.0).beat == 2.0
    source.set_tempo(60.0, now=1.0)  # beat 2 stays beat 2
    assert source.state_at(1.0).beat == 2.0 and source.state_at(2.0).beat == 3.0
    source.restart_bar(now=2.0)
    assert source.state_at(2.0).beat == 0.0
    source.set_tempo(999.0, now=2.0)
    assert source.tempo == 300.0


def test_auto_keeps_the_last_tempo_when_link_goes():
    """2026-12-29: Link turned off in Serato, the clock stopped and the Electribes fell back on their own tempo."""
    from djmidi.ableton_link import LinkState

    class _Link:
        peers = 1

        def num_peers(self):
            return self.peers

        def state_at(self, now):
            return LinkState(124.0, now * 124 / 60, True)

        def publish_transport(self, is_playing):
            pass

        def close(self):
            pass

    link = _Link()
    auto = AutoSource([LinkSource(link), TapSource()])
    assert not auto.ready(0.0) or link.peers  # Link is there
    before = auto.state_at(10.0)
    link.peers = 0  # Link turned off
    assert auto.ready(11.0) and auto.holding is False  # not yet noticed until a state is asked
    held = auto.state_at(11.0)
    assert auto.holding and held.tempo == 124.0 and held.playing
    assert abs(held.beat - (before.beat + 124 / 60)) < 1e-6  # the beat goes on at the same tempo
    assert "keeping 124.0 BPM" in auto.describe(11.0)
    link.peers = 1  # Link back: it leads again, the count goes on
    back = auto.state_at(12.0)
    assert not auto.holding and abs(back.beat - (held.beat + 124 / 60)) < 0.6


def test_auto_without_any_beat_yet_still_waits():
    auto = AutoSource([TapSource()])
    assert not auto.ready(0.0) and not auto.holding and "Waiting" in auto.describe(0.0)


def test_started_with_no_other_link_app_the_clock_runs_on_its_own_tempo():
    """2026-12-31: tempo forced to 180, Start pressed, no Link peer yet: the machines waited 13 s for Serato."""
    from djmidi.ableton_link import LinkState

    class _Link:
        peers = 0

        def num_peers(self):
            return self.peers

        def state_at(self, now):
            return LinkState(180.0, now * 3.0, False)

        def publish_transport(self, is_playing):
            pass

        def close(self):
            pass

    link = _Link()
    auto = AutoSource([LinkSource(link), TapSource()])
    assert not auto.ready(0.0) and "Waiting" in auto.describe(0.0)  # nothing pressed: still waits

    follower = LinkClockFollower(["out"], auto)
    follower.start_on_next_bar(now=1.0)  # Start: the app's own session gives the beat
    assert auto.ready(1.0) and "180.0" in auto.describe(1.0)
    assert auto.state_at(2.0).beat > auto.state_at(1.0).beat  # it counts: the bar comes
    assert not follower.waiting_for_bar or follower._start_at_beat <= auto.state_at(3.0).beat
    link.peers = 1  # Serato joins: Link, the count goes on
    before = auto.state_at(3.0).beat
    assert "Link" in auto.describe(3.0) and abs(auto.state_at(3.0).beat - before) < 0.01
    follower.stop_here()
    link.peers = 0
    auto.current, auto._held, auto._last_beat = None, None, None
    assert not auto.ready(4.0)  # stopped: waiting again
