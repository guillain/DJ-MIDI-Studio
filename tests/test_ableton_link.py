from dataclasses import dataclass, field
from unittest.mock import patch

import pytest

from djmidi.ableton_link import AalinkStateProvider, LinkClockFollower, LinkState


@dataclass
class _FakeLink:
    state: LinkState
    published: list = field(default_factory=list)
    moving: bool = False  # the beat goes on with time, as a real session's does

    def state_at(self, now):
        if self.moving:
            return LinkState(self.state.tempo, self.state.beat + now * self.state.tempo / 60.0, self.state.playing)
        return self.state

    def close(self):
        pass

    def publish_transport(self, is_playing):
        self.published.append(is_playing)


def test_link_follower_emits_start_and_24_ppqn_ticks_from_tempo():
    provider = _FakeLink(LinkState(tempo=120, beat=0, playing=True), moving=True)
    follower = LinkClockFollower(["out"], provider, clock_fn=lambda: 0)
    sent = []
    assert follower.poll(lambda destination, message: sent.append((destination, message.data)), now=0) == 2
    assert sent == [("out", b"\xfa"), ("out", b"\xf8")]
    assert follower.poll(lambda destination, message: sent.append((destination, message.data)), now=0.020) == 0
    assert follower.poll(lambda destination, message: sent.append((destination, message.data)), now=0.021) == 1
    assert sent[-1] == ("out", b"\xf8")


def test_link_follower_emits_stop_without_changing_link_tempo():
    provider = _FakeLink(LinkState(tempo=100, beat=0, playing=True))
    follower = LinkClockFollower(["out"], provider)
    sent = []
    follower.poll(lambda _destination, message: sent.append(message.data), now=1)
    provider.state = LinkState(tempo=100, beat=1, playing=False)
    assert follower.poll(lambda _destination, message: sent.append(message.data), now=1.1) == 1
    assert sent[-1] == b"\xfc"
    assert not follower.running


def test_link_follower_rejects_invalid_tempo():
    provider = _FakeLink(LinkState(tempo=0, beat=0, playing=True))
    follower = LinkClockFollower(["out"], provider)
    try:
        follower.poll(lambda *_: None, now=0)
    except ValueError as exc:
        assert "tempo" in str(exc)
    else:
        raise AssertionError("invalid Link tempo must be rejected")


def test_aalink_provider_uses_modern_async_backend_api():
    class FakeLink:
        enabled = False

        def __init__(self, tempo):
            self.tempo = tempo
            self.beat = 3.5
            self.playing = True

    with patch.dict("sys.modules", {"aalink": type("Module", (), {"Link": FakeLink})}):
        provider = AalinkStateProvider(128.0)
        try:
            assert provider.state_at(0) == LinkState(tempo=128.0, beat=3.5, playing=True)
        finally:
            provider.close()


def test_aalink_provider_enables_start_stop_sync():
    """A peer that hasn't opted into Start Stop Sync neither sends nor
    receives Start/Stop over Link, even if every other peer has it on --
    confirmed on real hardware (Serato, DDJ-XP2, XDJ-XZ, Ableton Live 12).
    Without this, `state_at().playing` could never become True from a real
    remote peer no matter what that peer did."""

    class FakeLink:
        enabled = False
        start_stop_sync_enabled = False

        def __init__(self, tempo):
            self.tempo = tempo
            self.beat = 0.0
            self.playing = False

    with patch.dict("sys.modules", {"aalink": type("Module", (), {"Link": FakeLink})}):
        provider = AalinkStateProvider(120.0)
        try:
            assert provider._link.start_stop_sync_enabled is True
        finally:
            provider.close()


def test_link_follower_publish_transport_forwards_to_provider():
    provider = _FakeLink(LinkState(tempo=120, beat=0, playing=False))
    follower = LinkClockFollower(["out"], provider)
    follower.publish_transport(True)
    follower.publish_transport(False)
    assert provider.published == [True, False]


def test_aalink_provider_publish_transport_calls_the_backend_setter():
    class FakeLink:
        enabled = False

        def __init__(self, tempo):
            self.tempo = tempo
            self.beat = 2.5
            self.playing = False
            self.time = "link-time-sentinel"
            self.calls = []

        def set_is_playing_and_request_beat_at_time(self, is_playing, time, beat):
            self.calls.append((is_playing, time, beat))

    with patch.dict("sys.modules", {"aalink": type("Module", (), {"Link": FakeLink})}):
        provider = AalinkStateProvider(128.0)
        try:
            provider.publish_transport(True)
            assert provider._link.calls == [(True, "link-time-sentinel", 2.5)]
        finally:
            provider.close()


class _RunningLink:
    """Serato's Link: tempo and a moving beat, never a playing transport."""

    def __init__(self, tempo=120.0, beat0=0.0):
        self.tempo, self.beat0, self.published = tempo, beat0, []

    def state_at(self, now):
        return LinkState(tempo=self.tempo, beat=self.beat0 + now * self.tempo / 60.0, playing=False)

    def close(self):
        pass

    def publish_transport(self, is_playing):
        self.published.append(is_playing)


def _run(follower, start, end, step=0.005):
    sent = []
    now = start
    while now <= end + 1e-9:
        follower.poll(lambda destination, message, n=now: sent.append((n, message.data)), now=now)
        now += step
    return sent


def test_start_here_waits_for_the_next_bar_then_ticks_on_the_downbeat():
    provider = _RunningLink(beat0=1.5)  # mid-bar; next bar = beat 4, 1.25 s away
    follower = LinkClockFollower(["out"], provider)
    follower.start_on_next_bar(now=0.0)
    assert follower.waiting_for_bar and provider.published == [True]
    assert _run(follower, 0.0, 1.2) == []
    sent = _run(follower, 1.205, 1.4)
    starts = [t for t, data in sent if data == b"\xfa"]
    ticks = [t for t, data in sent if data == b"\xf8"]
    assert len(starts) == 1 and 1.2 <= starts[0] <= 1.25
    assert not follower.waiting_for_bar
    # First tick on the downbeat (one poll step of jitter), then 24 per beat.
    assert abs(ticks[0] - 1.25) <= 0.005
    assert len(ticks) == pytest.approx((1.4 - 1.25) / (0.5 / 24), abs=2)


def test_stop_here_sends_stop_and_tells_link():
    provider = _RunningLink(beat0=3.99)
    follower = LinkClockFollower(["out"], provider)
    follower.start_on_next_bar(now=0.0)
    _run(follower, 0.0, 0.1)
    follower.stop_here()
    sent = _run(follower, 0.105, 0.2)
    assert sent == [(pytest.approx(0.105), b"\xfc")]
    assert provider.published == [True, False]
    assert not follower.started_here


def test_reset_forgets_a_start_given_here():
    follower = LinkClockFollower(["out"], _RunningLink())
    follower.start_on_next_bar(now=0.0)
    follower.reset()
    assert not follower.started_here and not follower.waiting_for_bar
    assert _run(follower, 0.0, 2.5) == []


def test_the_ticks_follow_a_source_that_drifts_or_jumps():
    """A listening or tapped source moves its beat: the ticks go back onto it (crossroads' idea: re-anchor
    only beyond a small drift), and a jump starts the count again."""
    provider = _FakeLink(LinkState(tempo=120, beat=0, playing=True), moving=True)
    follower = LinkClockFollower(["out"], provider)
    sent = []
    send = lambda _d, message: sent.append(message.data)
    for step in range(200):  # 2 s at 10 ms: 4 beats = 96 ticks + Start
        follower.poll(send, now=step * 0.01)
    assert sent.count(b"\xf8") in (96, 97) and follower.corrections == 0  # steady: never touched
    provider.state = LinkState(tempo=120, beat=0.05, playing=True)  # the source slides 0.05 beat ahead
    for step in range(200, 400):
        follower.poll(send, now=step * 0.01)
    assert follower.corrections == 1
    provider.state = LinkState(tempo=120, beat=10.0, playing=True)  # a jump of several beats
    before = sent.count(b"\xf8")
    for step in range(400, 410):
        follower.poll(send, now=step * 0.01)
    assert follower.corrections == 2 and sent.count(b"\xf8") - before < 8  # no burst of catch-up ticks


def test_tests_never_join_the_real_link_session():
    """conftest's guard: without a test's own fake, opening Link fails like a missing backend."""
    import pytest

    from djmidi.ableton_link import LinkBackendUnavailable

    with pytest.raises(LinkBackendUnavailable):
        AalinkStateProvider(120.0)


def test_aalink_provider_reads_the_beat_in_bars_of_four():
    """aalink's quantum is 1 by default: the beat's place in the bar was then the app's own, about one
    beat off Serato's bar (seen live, 2026-12-18), and the Electribes started their 1 on another beat."""

    class FakeLink:
        enabled = False
        quantum = 1.0

        def __init__(self, tempo):
            self.tempo = tempo
            self.beat = 0.0
            self.playing = False

    with patch.dict("sys.modules", {"aalink": type("Module", (), {"Link": FakeLink})}):
        provider = AalinkStateProvider(120.0)
        try:
            assert provider._link.quantum == 4.0
        finally:
            provider.close()


def test_every_module_shares_the_apps_one_link_session():
    """MIDI Clock routes and Mix Together read the same session (one peer, one way of reading the bar);
    it closes when its last user closes."""
    from djmidi.ableton_link import open_app_session

    made = []

    class Provider:
        closed = False

        def __init__(self):
            made.append(self)

        def state_at(self, _now):
            return LinkState(120.0, 1.0, False)

        def num_peers(self):
            return 1

        def close(self):
            self.closed = True

    clock = open_app_session(Provider)
    mix = open_app_session(Provider)
    assert len(made) == 1 and clock.num_peers() == 1 and mix.state_at(0).beat == 1.0
    clock.close()
    clock.close()  # twice counts once
    assert not made[0].closed
    mix.close()
    assert made[0].closed
    open_app_session(Provider)
    assert len(made) == 2  # a new session after the last one closed
