"""The app between the DJ software and a controller: both ways, lights kept per deck, syncs that press."""

from __future__ import annotations

from djmidi.controller_relay import ControllerRelay, is_relay_port, relay_port_name
from djmidi.deck_follow import FOLLOW_PORT_NAME, DeckFollow


def _xp2():
    return ControllerRelay("DDJ-XP2", DeckFollow())


def test_the_xp2_keeps_the_port_serato_already_plays_and_relay_ports_are_never_controllers():
    assert relay_port_name("DDJ-XP2") == FOLLOW_PORT_NAME
    assert relay_port_name("CMD LC-1") == "DJ MIDI Studio CMD LC-1"
    assert is_relay_port(relay_port_name("CMD LC-1")) and not is_relay_port("DDJ-XP2")


def test_a_pad_goes_to_the_leaders_deck_and_serato_lights_come_back_on_the_xp2s_own_layer():
    relay = _xp2()
    relay.follow.feed_leader("Control Change", 3, 102, 127)  # the XZ's left side on deck 3
    assert relay.to_software([0x97, 64, 127]) == [0x9B, 64, 127]  # deck 1 pad channel 8 -> deck 3's 12
    assert relay.from_software([0x9B, 64, 127]) == [0x97, 64, 127]  # deck 3's light shown on the XP2's own pad
    assert relay.from_software([0x97, 65, 127]) is None  # deck 1's light: kept for later, not shown


def test_switching_back_shows_the_lights_serato_sent_for_that_deck_meanwhile():
    relay = _xp2()
    relay.from_software([0x97, 65, 127])  # deck 1 hot cue lit
    relay.follow.feed_leader("Control Change", 3, 102, 127)
    relay.from_software([0x9B, 64, 127])
    assert [0x97, 64, 127] in relay.shown_again()  # deck 3's light on the XP2's pad
    relay.follow.feed_leader("Control Change", 1, 102, 127)
    shown = relay.shown_again()
    assert [0x97, 65, 127] in shown and [0x97, 64, 127] not in shown


def test_a_sync_presses_in_serato_only_what_is_off_so_an_effect_on_stays_on():
    relay = ControllerRelay("DDJ-XP2")
    relay.from_software([0x95, 112, 127])  # Serato shows EFFECT 1 on
    recorded = [[0x95, 112, 127], [0x95, 112, 0], [0x90, 27, 127], [0x90, 27, 0], [0xB5, 87, 64]]
    assert relay.presses_for(recorded) == [[0x90, 27, 127], [0x90, 27, 0], [0xB5, 87, 64]]
    assert relay.presses_for([[0x96, 112, 127]]) == [[0x96, 112, 127], [0x96, 112, 0]]  # kept lit only: released


def test_serato_echoing_the_apps_own_sync_triggers_never_lights_the_xp2():
    from djmidi import serato_sync_presses
    from djmidi.controller_relay import SOFTWARE_ONLY_CHANNEL, ControllerRelay

    assert SOFTWARE_ONLY_CHANNEL == serato_sync_presses.CHANNEL
    relay = ControllerRelay("DDJ-XP2")
    assert relay.from_software([0x9F, 96, 127]) is None  # live 2026-12-27: it reached the XP2 on a deck switch
    assert relay.shown_again() == []


def test_only_lights_the_controller_has_reach_it_everything_else_is_dropped_and_counted():
    relay = ControllerRelay("DDJ-XP2", DeckFollow())
    assert relay.from_software([0xB2, 99, 0]) is None  # Serato's channel 3 CC 99 (2026-12-27): no XP2 control
    assert relay.from_software([0xF0, 0, 0x20, 0x7F, 0xF7]) is None  # SysEx: a preset never outputs it
    assert relay.from_software([0x97, 64, 127]) == [0x97, 64, 127]  # deck 1 pad 1 (PAD MODE 5): its light
    assert relay.from_software([0x94, 112, 127]) == [0x94, 112, 127]  # EFFECT 1
    assert relay.dropped == {(0xB0, 3, 99): 1}
    assert (0xB0, 3, 99) not in relay.lights and [0x97, 64, 127] in relay.shown_again()


def test_a_deck_3_light_is_known_through_the_xp2s_own_deck_1_pad():
    follow = DeckFollow()
    relay = ControllerRelay("DDJ-XP2", follow, knows=lambda _c, key: key == (0x90, 8, 64))
    assert relay.from_software([0x9B, 64, 127]) is None  # deck 3 not shown, but kept
    assert (0x90, 12, 64) in relay.lights
    assert relay.from_software([0x9B, 65, 127]) is None and (0x90, 12, 65) not in relay.lights


def test_the_lights_go_to_the_layer_the_xp2_really_shows():
    follow = DeckFollow()
    relay = ControllerRelay("DDJ-XP2", follow)
    follow.feed_leader("Control Change", 3, 102, 127)  # XZ left on deck 3
    assert relay.from_software([0x9B, 64, 127]) == [0x97, 64, 127]  # XP2 still on deck 1: on its deck 1 layer
    # SHIFT + INT on the XP2 (captured 2026-12-27): it shows deck 3 itself now
    assert follow.feed_follower("Note On", 3, 60, 127) and follow.in_step("left")
    assert relay.shown_again() == [[0x9B, 64, 127]]  # deck 3's light, on the deck 3 layer it shows
    assert relay.from_software([0x9B, 65, 127]) == [0x9B, 65, 127]  # nothing moved any more
    assert follow.rewrite([0x9B, 0, 127]) == [0x9B, 0, 127]  # its deck 3 pads play deck 3
    assert not follow.feed_follower("Note On", 3, 60, 127)  # already there
    assert not follow.feed_follower("Note On", 8, 64, 127)  # a pad, not a switch
