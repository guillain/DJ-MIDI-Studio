from types import SimpleNamespace

from djmidi.top_depart import StartTrigger, TopDepart, press_of


def _event(kind="Note On", velocity="100", port="XDJ-XZ (1)", direction="in"):
    return SimpleNamespace(direction=direction, event_type=kind, channel="1", data1="12", data2=velocity, port=port)


def test_only_presses_from_a_controller_count_and_triggers_round_trip():
    assert press_of(_event()) == StartTrigger("XDJ-XZ (1)", 1, 12)
    assert press_of(_event(velocity="0")) is None and press_of(_event(kind="Control Change")) is None
    assert press_of(_event(direction="out")) is None
    top = TopDepart()
    assert top.feed(_event()) is None  # nothing learned
    top.learn()
    assert top.feed(_event()) == "learned" and top.feed(_event()) == "start"
    assert top.feed(_event(port="DDJ-XP2")) is None  # same note, another controller
    again = TopDepart.from_json(top.to_json() + [{"port": "x"}])  # a broken entry is skipped
    assert again.triggers == top.triggers
