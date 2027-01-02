"""The Stems player's mixer: four parts together, mutes that fade, learned controller buttons."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from djmidi import stems_player
from djmidi.stems_player import RAMP_FRAMES, StemMixer, Trigger


def _parts(seconds: float = 1.0) -> dict[str, np.ndarray]:
    frames = int(seconds * stems_player.RATE)
    return {name: np.full((frames, 2), level, dtype=np.float32)
            for name, level in (("vocals", 0.1), ("drums", 0.2), ("bass", 0.3), ("other", 0.05))}


def test_the_parts_play_together_and_sum_to_the_track() -> None:
    mixer = StemMixer(_parts())
    assert mixer.render(100).max() == 0.0  # paused: silence
    mixer.play()
    block = mixer.render(1000)
    assert block.shape == (1000, 2)
    assert block[0, 0] == pytest.approx(0.65, abs=1e-3)
    assert mixer.position == 1000


def test_a_muted_part_fades_out_without_a_click_and_comes_back() -> None:
    mixer = StemMixer(_parts())
    mixer.play()
    mixer.render(10)
    assert mixer.toggle("vocals") is False
    block = mixer.render(RAMP_FRAMES * 2)[:, 0]
    steps = np.abs(np.diff(block))
    assert steps.max() < 0.001  # a ramp, no jump
    assert block[-1] == pytest.approx(0.55, abs=1e-3)
    mixer.toggle("vocals")
    assert mixer.render(RAMP_FRAMES * 2)[-1, 0] == pytest.approx(0.65, abs=1e-3)


def test_solo_keeps_one_part_then_brings_all_back() -> None:
    mixer = StemMixer(_parts())
    mixer.solo("drums")
    assert [mixer.on(name) for name in mixer.names] == [False, True, False, False]
    mixer.solo("drums")
    assert all(mixer.on(name) for name in mixer.names)


def test_the_end_pauses_and_play_starts_over() -> None:
    mixer = StemMixer(_parts(0.01))
    mixer.play()
    mixer.render(mixer.length + 50)
    assert not mixer.playing
    mixer.play()
    assert mixer.position == 0 and mixer.playing
    mixer.seek(99)
    assert mixer.position == mixer.length


def test_parts_of_different_lengths_are_padded_and_kept_in_deck_order() -> None:
    parts = _parts()
    parts["bass"] = parts["bass"][:100]
    mixer = StemMixer(dict(reversed(parts.items())))
    assert mixer.names == ["vocals", "drums", "bass", "other"]
    assert mixer.length == stems_player.RATE


def _event(kind: str, number: int, value: int, port: str = "XDJ-XZ", channel: str = "7"):
    return SimpleNamespace(event_type=kind, data1=str(number), data2=str(value), port=port, channel=channel)


def test_a_learned_button_is_its_press_not_its_release() -> None:
    press, release = _event("Note On", 54, 127), _event("Note On", 54, 0)
    assert stems_player.is_press(press) and not stems_player.is_press(release)
    assert stems_player.trigger_of(press) == stems_player.trigger_of(release) == Trigger("XDJ-XZ", "7", "Note", "54")
    assert stems_player.is_press(_event("Control Change", 3, 127)) and not stems_player.is_press(_event("Control Change", 3, 0))
    assert stems_player.trigger_of(_event("Pitch Bend", 0, 8192)) is None
    trigger = Trigger("XDJ-XZ", "7", "Note", "54")
    assert Trigger.from_json(trigger.to_json()) == trigger and Trigger.from_json("junk") is None
